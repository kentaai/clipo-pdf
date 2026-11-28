"""Conversions: PDF <-> images, PDF -> Word / Excel / PowerPoint, Office -> PDF, HTML -> PDF."""
import io
import os
import shutil
import subprocess
import tempfile
import zipfile

import pikepdf
from PIL import Image, ImageOps

from .common import (PDFIUM_LOCK, UserError, decrypted_copy, open_reader, out_dir, out_file, out_folder, page_count,
                     page_sizes, render_page, select_pages, stem, temp_path, unique_path)

PAGE_SIZES = {"a4": (595.28, 841.89), "letter": (612, 792), "a3": (841.89, 1190.55), "a5": (419.53, 595.28)}
MARGINS = {"none": 0, "small": 20, "big": 40}
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".jfif")


# ───────────── PDF -> images ─────────────

def pdf_to_img(p, progress):
    f = p["files"][0]
    fmt = (p.get("format") or "jpg").lower()
    ext = ".png" if fmt == "png" else ".jpg"
    plain, tmp = decrypted_copy(f["path"], f.get("password"))
    try:
        folder = out_folder(p, f["path"], "images")
        outs = []
        if p.get("mode") == "extract":
            with pikepdf.open(plain) as pdf:
                k = 0
                for pi, page in enumerate(pdf.pages):
                    for name, raw in page.images.items():
                        try:
                            im = pikepdf.PdfImage(raw).as_pil_image()
                        except Exception:
                            continue
                        k += 1
                        path = unique_path(folder, "%s_p%d_%d" % (stem(f["path"]), pi + 1, k), ext)
                        _save_image(im, path, fmt, p)
                        outs.append(path)
                    progress((pi + 1) / float(len(pdf.pages)))
            if not outs:
                shutil.rmtree(folder, ignore_errors=True)
                raise UserError("err_no_images")
        else:
            n = page_count(plain)
            pages = select_pages(p, n)
            dpi = int(p.get("dpi") or 150)
            for k, i in enumerate(pages):
                im = render_page(plain, i, dpi=dpi)
                path = unique_path(folder, "%s_page_%d" % (stem(f["path"]), i + 1), ext)
                _save_image(im, path, fmt, p)
                outs.append(path)
                progress((k + 1) / float(len(pages)))
        return {"files": outs, "folder": folder}
    finally:
        if tmp:
            os.remove(plain)


def _save_image(im, path, fmt, p):
    if fmt == "png":
        im.save(path, "PNG", optimize=True)
    else:
        if im.mode not in ("RGB", "L"):
            bg = Image.new("RGB", im.size, "white")
            if im.mode in ("RGBA", "LA", "P"):
                im = im.convert("RGBA")
                bg.paste(im, mask=im.split()[-1])
            else:
                bg.paste(im.convert("RGB"))
            im = bg
        im.save(path, "JPEG", quality=int(p.get("quality") or 90), optimize=True)


# ───────────── images -> PDF ─────────────

def img_to_pdf(p, progress):
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    files = p["files"]
    size_key = p.get("page_size", "fit")
    orient = p.get("orientation", "auto")
    margin = MARGINS.get(p.get("margin", "none"), 0)
    separate = bool(p.get("separate"))

    def draw(c, path):
        im = Image.open(path)
        im = ImageOps.exif_transpose(im)
        if im.mode not in ("RGB", "L"):
            bg = Image.new("RGB", im.size, "white")
            rgba = im.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[-1])
            im = bg
        iw, ih = im.size
        if size_key == "fit":
            pw, ph = iw * 72.0 / 96 + 2 * margin, ih * 72.0 / 96 + 2 * margin
        else:
            pw, ph = PAGE_SIZES.get(size_key, PAGE_SIZES["a4"])
            landscape = orient == "landscape" or (orient == "auto" and iw > ih)
            if landscape:
                pw, ph = max(pw, ph), min(pw, ph)
        c.setPageSize((pw, ph))
        aw, ah = pw - 2 * margin, ph - 2 * margin
        s = min(aw / iw, ah / ih)
        dw, dh = iw * s, ih * s
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=92) if im.mode == "RGB" or im.mode == "L" else im.save(buf, "PNG")
        buf.seek(0)
        c.drawImage(ImageReader(buf), (pw - dw) / 2, (ph - dh) / 2, dw, dh)
        c.showPage()

    outs = []
    if separate:
        for k, f in enumerate(files):
            out = out_file(p, f["path"], "", ".pdf")
            c = canvas.Canvas(out)
            draw(c, f["path"])
            c.save()
            outs.append(out)
            progress((k + 1) / float(len(files)))
    else:
        out = out_file(p, files[0]["path"], "images" if len(files) > 1 else "", ".pdf")
        c = canvas.Canvas(out)
        for k, f in enumerate(files):
            draw(c, f["path"])
            progress((k + 1) / float(len(files)) * 0.95)
        c.save()
        outs.append(out)
    progress(1)
    return {"files": outs}


# ───────────── Office automation ─────────────

def _com():
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    return win32com.client


def _word_quiet():
    """Word asks 'Word will now convert your PDF…' in a hidden window and waits forever — switch that prompt off."""
    import winreg
    try:
        k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Office\16.0\Word\Options")
        winreg.SetValueEx(k, "DisableConvertPdfWarning", 0, winreg.REG_DWORD, 1)
        winreg.CloseKey(k)
    except OSError:
        pass


def _pids(image):
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq " + image, "/FO", "CSV", "/NH"], capture_output=True,
                             text=True, creationflags=0x08000000).stdout
        return {int(line.split('","')[1]) for line in out.splitlines() if line.startswith('"')}
    except Exception:
        return set()


def _watchdog(fn, image, timeout=180):
    """Runs an Office automation call; if the app hangs, kills the instance we started and reports a timeout."""
    import threading
    before = _pids(image)
    box = {}

    def target():
        try:
            box["result"] = fn()
        except BaseException as e:  # noqa: B902 — re-raised in the caller thread
            box["error"] = e

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        for pid in _pids(image) - before:
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, creationflags=0x08000000)
        raise UserError("err_office_timeout")
    if "error" in box:
        raise box["error"]
    return box.get("result")


def office_available():
    import winreg
    out = {}
    for key, prog in (("word", "Word.Application"), ("excel", "Excel.Application"), ("ppt", "PowerPoint.Application")):
        try:
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, prog + "\\CLSID"))
            out[key] = True
        except OSError:
            out[key] = False
    out["libreoffice"] = bool(_soffice())
    return out


def _soffice():
    for d in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        path = os.path.join(d, "LibreOffice", "program", "soffice.exe")
        if os.path.exists(path):
            return path
    return shutil.which("soffice")


def _libreoffice(src, out, target="pdf"):
    exe = _soffice()
    if not exe:
        return False
    work = tempfile.mkdtemp(prefix="clipopdf_lo_")
    try:
        subprocess.run([exe, "--headless", "--norestore", "--convert-to", target, "--outdir", work, src],
                       timeout=300, capture_output=True, creationflags=0x08000000)
        produced = os.path.join(work, stem(src) + "." + target.split(":")[0])
        if os.path.exists(produced):
            shutil.move(produced, out)
            return True
        return False
    finally:
        shutil.rmtree(work, ignore_errors=True)


def office_to_pdf(p, progress):
    kind = p.get("kind", "word")
    outs = []
    files = p["files"]
    avail = office_available()
    for k, f in enumerate(files):
        src = os.path.abspath(f["path"])
        out = out_file(p, src, "", ".pdf")
        progress(k / float(len(files)), "converting", name=os.path.basename(src))
        ok = False
        if avail.get(kind):
            try:
                image = {"word": "WINWORD.EXE", "excel": "EXCEL.EXE", "ppt": "POWERPNT.EXE"}[kind]
                _watchdog(lambda: _office_export(kind, src, out), image)
                ok = os.path.exists(out)
            except UserError:
                raise
            except Exception:
                ok = False
        if not ok and _libreoffice(src, out):
            ok = True
        if not ok:
            raise UserError("err_office_missing" if not avail.get(kind) and not avail["libreoffice"] else "err_office_failed",
                            name=os.path.basename(src))
        outs.append(out)
    progress(1)
    return {"files": outs}


def _office_export(kind, src, out):
    client = _com()
    if kind == "word":
        app = client.DispatchEx("Word.Application")
        app.Visible = False
        app.DisplayAlerts = 0
        try:
            doc = app.Documents.Open(src, ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False,
                                     PasswordDocument="", Visible=False)
            doc.ExportAsFixedFormat(out, 17)
            doc.Close(False)
        finally:
            app.Quit()
    elif kind == "excel":
        app = client.DispatchEx("Excel.Application")
        app.Visible = False
        app.DisplayAlerts = False
        try:
            wb = app.Workbooks.Open(src, UpdateLinks=0, ReadOnly=True, Password="")
            wb.ExportAsFixedFormat(0, out)
            wb.Close(False)
        finally:
            app.Quit()
    else:
        app = client.DispatchEx("PowerPoint.Application")
        try:
            pres = app.Presentations.Open(src, True, False, False)  # ReadOnly, Untitled, WithWindow
            pres.SaveAs(out, 32)
            pres.Close()
        finally:
            app.Quit()


# ───────────── PDF -> Word ─────────────

def pdf_to_word(p, progress):
    f = p["files"][0]
    plain, tmp = decrypted_copy(f["path"], f.get("password"))
    out = out_file(p, f["path"], "", ".docx")
    try:
        if p.get("ocr"):
            return _pdf_to_word_text(plain, out, p, progress, use_ocr=True)
        if office_available().get("word"):
            progress(0.1, "converting", name=os.path.basename(f["path"]))
            _word_quiet()

            def word_convert():
                client = _com()
                app = client.DispatchEx("Word.Application")
                app.Visible = False
                app.DisplayAlerts = 0
                try:
                    doc = app.Documents.Open(os.path.abspath(plain), ConfirmConversions=False, ReadOnly=True,
                                             AddToRecentFiles=False, Visible=False)
                    doc.SaveAs2(out, 16)
                    doc.Close(False)
                finally:
                    app.Quit()

            try:
                _watchdog(word_convert, "WINWORD.EXE", timeout=240)
                if os.path.exists(out):
                    progress(1)
                    return {"files": [out]}
            except Exception:
                pass
        return _pdf_to_word_text(plain, out, p, progress, use_ocr=False)
    finally:
        if tmp:
            os.remove(plain)


def _pdf_to_word_text(plain, out, p, progress, use_ocr):
    """Fallback without Word: paragraphs from the text layer (or OCR), one page per section."""
    import pdfplumber
    from docx import Document
    from docx.enum.text import WD_BREAK
    from docx.shared import Pt
    doc = Document()
    with pdfplumber.open(plain) as pdf:
        n = len(pdf.pages)
        for i, page in enumerate(pdf.pages):
            progress(i / float(n), "converting_page", page=i + 1, total=n)
            text = page.extract_text(layout=False) or ""
            if use_ocr or not text.strip():
                from .ocr import ocr_image_text
                text = ocr_image_text(render_page(plain, i, dpi=300), p.get("langs"))
            paras = [para for para in text.replace("\r", "").split("\n")]
            for line in paras:
                para = doc.add_paragraph(line)
                para.paragraph_format.space_after = Pt(2)
            if i < n - 1:
                doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    doc.save(out)
    progress(1)
    return {"files": [out], "note": "word_text_only"}


# ───────────── PDF -> Excel ─────────────

def pdf_to_excel(p, progress):
    import pdfplumber
    from openpyxl import Workbook
    from openpyxl.utils import get_column_letter
    f = p["files"][0]
    plain, tmp = decrypted_copy(f["path"], f.get("password"))
    out = out_file(p, f["path"], "", ".xlsx")
    wb = Workbook()
    wb.remove(wb.active)
    found = 0
    try:
        with pdfplumber.open(plain) as pdf:
            n = len(pdf.pages)
            for i, page in enumerate(pdf.pages):
                progress(i / float(n), "converting_page", page=i + 1, total=n)
                tables = page.extract_tables() or []
                if not tables:
                    tables = page.extract_tables({"vertical_strategy": "text", "horizontal_strategy": "text"}) or []
                    tables = [t for t in tables if t and len(t) > 1 and max(len(r) for r in t) > 1]
                for ti, table in enumerate(tables):
                    found += 1
                    ws = wb.create_sheet(("Page %d" % (i + 1)) + ((" (%d)" % (ti + 1)) if len(tables) > 1 else ""))
                    _fill_sheet(ws, table)
            if not found:  # no tables: one sheet with the text, split into columns on wide gaps
                ws = wb.create_sheet("Text")
                import re
                rows = []
                for i, page in enumerate(pdf.pages):
                    for line in (page.extract_text(layout=True) or "").split("\n"):
                        if line.strip():
                            rows.append([c.strip() for c in re.split(r"\s{2,}", line.strip())])
                _fill_sheet(ws, rows)
    finally:
        if tmp:
            os.remove(plain)
    wb.save(out)
    progress(1)
    return {"files": [out], "note": "excel_tables" if found else "excel_no_tables", "args": {"count": found}}


def _fill_sheet(ws, rows):
    from openpyxl.utils import get_column_letter
    widths = {}
    for r, row in enumerate(rows, 1):
        for c, val in enumerate(row, 1):
            v = (val or "").replace("\n", " ").strip() if isinstance(val, str) or val is None else val
            num = _number(v)
            ws.cell(row=r, column=c, value=num if num is not None else v)
            widths[c] = min(60, max(widths.get(c, 8), len(str(v)) + 2))
    for c, wdt in widths.items():
        ws.column_dimensions[get_column_letter(c)].width = wdt


def _number(v):
    if not isinstance(v, str) or not v:
        return None
    s = v.replace("\u00a0", "").replace(" ", "")
    if s.count(",") == 1 and "." not in s:
        s = s.replace(",", ".")
    try:
        return int(s) if s.lstrip("-").isdigit() and not (len(s) > 1 and s.lstrip("-")[0] == "0") else float(s)
    except ValueError:
        return None


# ───────────── PDF -> PowerPoint ─────────────

def pdf_to_ppt(p, progress):
    """Each page becomes a slide: the page without its text as the background, the text as editable boxes."""
    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_c
    from pptx import Presentation
    from pptx.util import Emu, Pt
    f = p["files"][0]
    plain, tmp = decrypted_copy(f["path"], f.get("password"))
    out = out_file(p, f["path"], "", ".pptx")
    sizes = page_sizes(plain)
    prs = Presentation()
    w0, h0 = sizes[0]
    prs.slide_width, prs.slide_height = Emu(int(w0 * 12700)), Emu(int(h0 * 12700))
    blank = prs.slide_layouts[6]
    editable = p.get("mode", "editable") == "editable"
    try:
        n = len(sizes)
        for i in range(n):
            progress(i / float(n), "converting_page", page=i + 1, total=n)
            slide = prs.slides.add_slide(blank)
            lines = []
            with PDFIUM_LOCK:
                doc = pdfium.PdfDocument(plain)
                try:
                    page = doc[i]
                    pw, ph = page.get_size()
                    if editable:
                        lines = _text_lines(page)
                        if lines:
                            for obj in list(page.get_objects()):
                                if obj.type == pdfium_c.FPDF_PAGEOBJ_TEXT:
                                    page.remove_obj(obj)
                            page.gen_content()
                    img = page.render(scale=200 / 72.0).to_pil().convert("RGB")
                finally:
                    doc.close()
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=88)
            buf.seek(0)
            sx = prs.slide_width / float(pw)
            sy = prs.slide_height / float(ph)
            slide.shapes.add_picture(buf, 0, 0, prs.slide_width, prs.slide_height)
            for text, x0, top, x1, bottom, size in lines:
                box = slide.shapes.add_textbox(Emu(int(x0 * sx)), Emu(int(top * sy)),
                                               Emu(int(max(10, x1 - x0 + 6) * sx)), Emu(int(max(8, bottom - top) * sy)))
                tf = box.text_frame
                tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
                tf.word_wrap = False
                run = tf.paragraphs[0].add_run()
                run.text = text
                run.font.size = Pt(max(4, size * sy / 12700.0 * 1.0))
    finally:
        if tmp:
            os.remove(plain)
    prs.save(out)
    progress(1)
    return {"files": [out]}


def _text_lines(page):
    """Lines of text with their boxes (points from the top-left) from a PDFium page."""
    tp = page.get_textpage()
    try:
        l, b, r, t = page.get_cropbox()
        n = tp.count_rects()
        out = []
        for k in range(n):
            x0, y0, x1, y1 = tp.get_rect(k)
            text = tp.get_text_bounded(x0, y0, x1, y1).strip()
            if text:
                out.append((text, x0 - l, t - y1, x1 - l, t - y0, (y1 - y0) * 0.92))
        return out
    finally:
        tp.close()


# ───────────── HTML -> PDF ─────────────

def _browser():
    for d in (os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), os.environ.get("ProgramFiles", r"C:\Program Files")):
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            path = os.path.join(d, rel)
            if os.path.exists(path):
                return path
    local = os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe")
    return local if os.path.exists(local) else None


def html_to_pdf(p, progress):
    src = (p.get("url") or "").strip()
    if not src and p.get("files"):
        src = p["files"][0]["path"]
    if not src:
        raise UserError("err_need_url")
    exe = _browser()
    if not exe:
        raise UserError("err_no_browser")
    if os.path.exists(src):
        url = "file:///" + os.path.abspath(src).replace("\\", "/")
        name = stem(src)
    else:
        url = src if "://" in src else "https://" + src
        import re
        name = re.sub(r"^https?://(www\.)?", "", url).split("/")[0] or "page"
    out = unique_path(out_dir(p, src if os.path.exists(src) else None), name, ".pdf")
    profile = tempfile.mkdtemp(prefix="clipopdf_edge_")
    progress(0.2, "loading_page")
    args = [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
            "--user-data-dir=" + profile, "--virtual-time-budget=8000", "--run-all-compositor-stages-before-draw",
            "--print-to-pdf=" + out]
    if not p.get("header_footer"):
        args.append("--no-pdf-header-footer")
    args.append(url)
    try:
        subprocess.run(args, timeout=120, capture_output=True, creationflags=0x08000000)
    except subprocess.TimeoutExpired:
        raise UserError("err_html_timeout")
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not os.path.exists(out) or os.path.getsize(out) < 200:
        raise UserError("err_html_failed")
    progress(1)
    return {"files": [out]}
