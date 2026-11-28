"""OCR: adds an invisible, searchable text layer on top of scanned pages (the original images stay untouched)."""
import os
import shutil
import sys
import tempfile

from pypdf import PdfReader, Transformation

from .common import (UserError, normalized_writer, open_reader, out_file, page_text, render_page, select_pages,
                     write_pdf, decrypted_copy)

LANGS = ("eng", "rus", "kaz", "chi_sim")


def tessdata_dir():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for d in (os.path.join(base, "tessdata"), os.path.join(os.path.dirname(sys.executable), "tessdata")):
        if os.path.exists(os.path.join(d, "eng.traineddata")):
            return d
    raise UserError("err_ocr_data")


def lang_string(langs):
    langs = [l for l in (langs or ["eng", "rus"]) if l in LANGS] or ["eng"]
    return "+".join(langs)


def ocr_image_text(img, langs):
    import tesserocr
    with tesserocr.PyTessBaseAPI(path=tessdata_dir(), lang=lang_string(langs)) as api:
        api.SetImage(img)
        return api.GetUTF8Text()


def text_layer_pdf(img, langs, dpi, workdir, name):
    """Runs Tesseract on one page image and returns the path of a text-only PDF page."""
    import tesserocr
    png = os.path.join(workdir, name + ".png")
    img.save(png, dpi=(dpi, dpi))
    base = os.path.join(workdir, name)
    with tesserocr.PyTessBaseAPI(path=tessdata_dir(), lang=lang_string(langs)) as api:
        api.SetVariable("tessedit_create_pdf", "1")
        api.SetVariable("textonly_pdf", "1")
        api.SetVariable("user_defined_dpi", str(dpi))
        ok = api.ProcessPages(base, png)
    if not ok or not os.path.exists(base + ".pdf"):
        raise UserError("err_ocr_failed")
    return base + ".pdf"


def add_text_layer(src, password, langs, pages, progress, skip_text=True, dpi=300):
    """Returns a writer with OCR text layers merged into the given pages."""
    r = open_reader(src, password)
    w = normalized_writer(r)
    plain, tmp = decrypted_copy(src, password)
    work = tempfile.mkdtemp(prefix="clipopdf_ocr_")
    done = 0
    try:
        for k, i in enumerate(pages):
            progress(k / float(max(1, len(pages))) * 0.95, "ocr_page", page=i + 1, total=len(w.pages))
            if skip_text and len((page_text(plain, i) or "").strip()) > 20:
                continue
            img = render_page(plain, i, dpi=dpi)
            layer = text_layer_pdf(img, langs, dpi, work, "p%d" % i)
            lp = PdfReader(layer).pages[0]
            page = w.pages[i]
            vx, vy = float(page.cropbox.left), float(page.cropbox.bottom)
            sx = float(page.cropbox.width) / float(lp.mediabox.width)
            sy = float(page.cropbox.height) / float(lp.mediabox.height)
            page.merge_transformed_page(lp, Transformation().scale(sx, sy).translate(vx, vy), over=True)
            done += 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
        if tmp:
            os.remove(plain)
    return w, done


def ocr(p, progress):
    f = p["files"][0]
    n = len(open_reader(f["path"], f.get("password")).pages)
    pages = select_pages(p, n)
    w, done = add_text_layer(f["path"], f.get("password"), p.get("langs"), pages, progress,
                             skip_text=p.get("skip_text", True), dpi=int(p.get("dpi") or 300))
    out = out_file(p, f["path"], "ocr")
    write_pdf(w, out)
    progress(1)
    return {"files": [out], "note": "ocr_done" if done else "ocr_nothing", "args": {"pages": done}}
