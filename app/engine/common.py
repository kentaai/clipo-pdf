"""Shared helpers for every tool: opening documents, rendering pages, page ranges, output names."""
import base64
import io
import os
import re
import tempfile
import threading

import pikepdf
import pypdfium2 as pdfium
from PIL import Image
from pypdf import PdfReader, PdfWriter

# PDFium is not thread-safe: every call into it goes through this lock.
PDFIUM_LOCK = threading.RLock()


class UserError(Exception):
    """An error the user can act on. `key` is looked up in the UI translations, `args` fill its placeholders."""

    def __init__(self, key, **args):
        super().__init__(key)
        self.key = key
        self.args = args


class Cancelled(Exception):
    pass


class Progress:
    """Progress reporter handed to every tool. Raises Cancelled when the user presses Cancel."""

    def __init__(self, callback=None):
        self.callback = callback
        self.cancelled = False

    def __call__(self, fraction, message=None, **args):
        if self.cancelled:
            raise Cancelled()
        if self.callback:
            self.callback(max(0.0, min(1.0, fraction)), message, args)

    def check(self):
        if self.cancelled:
            raise Cancelled()


# ───────────── files and names ─────────────

def stem(path):
    return os.path.splitext(os.path.basename(path))[0]


def unique_path(folder, name, ext):
    os.makedirs(folder, exist_ok=True)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .") or "file"
    path = os.path.join(folder, name + ext)
    i = 2
    while os.path.exists(path):
        path = os.path.join(folder, "%s (%d)%s" % (name, i, ext))
        i += 1
    return path


def out_dir(params, src=None):
    d = params.get("out_dir")
    if not d:
        d = os.path.dirname(src) if src else os.path.join(os.path.expanduser("~"), "Documents", "Clipo PDF")
    os.makedirs(d, exist_ok=True)
    return d


def out_file(params, src, suffix, ext=".pdf"):
    return unique_path(out_dir(params, src), "%s_%s" % (stem(src), suffix) if suffix else stem(src), ext)


def out_folder(params, src, suffix):
    base = out_dir(params, src)
    path = unique_path(base, "%s_%s" % (stem(src), suffix), "")
    os.makedirs(path, exist_ok=True)
    return path


def temp_path(ext):
    fd, p = tempfile.mkstemp(suffix=ext, prefix="clipopdf_")
    os.close(fd)
    return p


# ───────────── page ranges ─────────────

def parse_ranges(text, count):
    """'1-3, 5, 8-' → [(0, 2), (4, 4), (7, count-1)] (0-based, inclusive)."""
    text = (text or "").replace(" ", "").replace("—", "-").replace("–", "-")
    if not text:
        raise UserError("err_range_empty")
    out = []
    for part in text.split(","):
        if not part:
            continue
        m = re.fullmatch(r"(\d*)-(\d*)|(\d+)", part)
        if not m:
            raise UserError("err_range", part=part)
        if m.group(3):
            a = b = int(m.group(3))
        else:
            a = int(m.group(1)) if m.group(1) else 1
            b = int(m.group(2)) if m.group(2) else count
        if a < 1 or b < 1 or a > count or b > count:
            raise UserError("err_range_out", part=part, count=count)
        if a > b:
            a, b = b, a
        out.append((a - 1, b - 1))
    if not out:
        raise UserError("err_range_empty")
    return out


def range_pages(text, count):
    pages = []
    for a, b in parse_ranges(text, count):
        pages.extend(range(a, b + 1))
    return pages


def select_pages(params, count, key="pages"):
    """Pages chosen by the user: a list of indices, a range string or everything."""
    sel = params.get(key)
    if sel is None or sel == "all" or sel == "":
        return list(range(count))
    if isinstance(sel, list):
        return [int(i) for i in sel if 0 <= int(i) < count]
    return range_pages(str(sel), count)


# ───────────── opening documents ─────────────

def open_reader(path, password=None):
    if not os.path.exists(path):
        raise UserError("err_missing", name=os.path.basename(path))
    try:
        r = PdfReader(path, strict=False)
    except Exception:
        raise UserError("err_not_pdf", name=os.path.basename(path))
    if r.is_encrypted:
        ok = False
        for pw in ([password] if password else []) + [""]:
            try:
                if r.decrypt(pw):
                    ok = True
                    break
            except Exception:
                pass
        if not ok:
            raise UserError("err_password", name=os.path.basename(path))
    return r


def open_pike(path, password=None, recover=True):
    if not os.path.exists(path):
        raise UserError("err_missing", name=os.path.basename(path))
    try:
        return pikepdf.open(path, password=password or "", attempt_recovery=recover)
    except pikepdf.PasswordError:
        raise UserError("err_password", name=os.path.basename(path))
    except Exception:
        raise UserError("err_not_pdf", name=os.path.basename(path))


def needs_password(path):
    try:
        with pikepdf.open(path):
            return False
    except pikepdf.PasswordError:
        return True
    except Exception:
        return False


def decrypted_copy(path, password=None):
    """A temporary unencrypted copy, for tools (Word, PDFium) that cannot read protected files."""
    with open_pike(path, password) as pdf:
        if not pdf.is_encrypted:
            return path, False
        tmp = temp_path(".pdf")
        pdf.save(tmp)
        return tmp, True


def write_pdf(writer, path):
    with open(path, "wb") as f:
        writer.write(f)
    return path


# ───────────── rendering ─────────────

_doc_cache = {}


def _pdfium_doc(path, password=None):
    key = (path, password or "")
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        raise UserError("err_missing", name=os.path.basename(path))
    hit = _doc_cache.get(key)
    if hit and hit[0] == mtime:
        return hit[1]
    try:
        doc = pdfium.PdfDocument(path, password=password or None)
    except pdfium.PdfiumError as e:
        if "password" in str(e).lower():
            raise UserError("err_password", name=os.path.basename(path))
        raise UserError("err_not_pdf", name=os.path.basename(path))
    if len(_doc_cache) > 12:
        for k in list(_doc_cache)[:6]:
            try:
                _doc_cache.pop(k)[1].close()
            except Exception:
                pass
    _doc_cache[key] = (mtime, doc)
    return doc


def forget(path):
    with PDFIUM_LOCK:
        for k in [k for k in _doc_cache if k[0] == path]:
            try:
                _doc_cache.pop(k)[1].close()
            except Exception:
                pass


def page_count(path, password=None):
    with PDFIUM_LOCK:
        return len(_pdfium_doc(path, password))


def page_sizes(path, password=None):
    """Visible size of every page in points, rotation applied."""
    with PDFIUM_LOCK:
        doc = _pdfium_doc(path, password)
        out = []
        for i in range(len(doc)):
            p = doc[i]
            w, h = p.get_size()
            if p.get_rotation() in (90, 270):
                w, h = h, w
            out.append([round(w, 2), round(h, 2)])
        return out


def render_page(path, index, width=None, dpi=None, password=None, grayscale=False):
    with PDFIUM_LOCK:
        doc = _pdfium_doc(path, password)
        page = doc[index]
        w, h = page.get_size()
        if page.get_rotation() in (90, 270):
            w, h = h, w
        scale = (width / w) if width else (dpi or 96) / 72.0
        bitmap = page.render(scale=scale, may_draw_forms=True, grayscale=grayscale)
        return bitmap.to_pil().convert("RGB")


def data_url(img, fmt="JPEG", quality=82):
    buf = io.BytesIO()
    if fmt == "JPEG":
        img.convert("RGB").save(buf, "JPEG", quality=quality, optimize=True)
        mime = "image/jpeg"
    else:
        img.save(buf, "PNG", optimize=True)
        mime = "image/png"
    return "data:%s;base64,%s" % (mime, base64.b64encode(buf.getvalue()).decode())


def data_url_to_image(url):
    head, b64 = url.split(",", 1)
    return Image.open(io.BytesIO(base64.b64decode(b64)))


def page_text(path, index, password=None):
    with PDFIUM_LOCK:
        doc = _pdfium_doc(path, password)
        tp = doc[index].get_textpage()
        try:
            return tp.get_text_bounded()
        finally:
            tp.close()


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return ("%.0f %s" if unit == "B" else "%.1f %s") % (n, unit)
        n /= 1024.0


def normalized_writer(reader, indices=None):
    """Writer with the given pages, each page's /Rotate moved into its content so coordinates are 'as seen'."""
    w = PdfWriter()
    for i in (indices if indices is not None else range(len(reader.pages))):
        w.add_page(reader.pages[i])
    for p in w.pages:
        if p.get("/Rotate", 0) % 360:
            p.transfer_rotation_to_content()
    return w


def visible_box(page):
    """(x0, y0, width, height) of the visible area of a pypdf page (cropbox)."""
    b = page.cropbox
    return float(b.left), float(b.bottom), float(b.width), float(b.height)
