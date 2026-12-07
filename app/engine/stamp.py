"""Everything drawn on top of pages: page numbers, watermarks, crop, the page editor and visible signatures."""
import io
import math
import os

from pypdf import PdfReader
from pypdf.generic import RectangleObject
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .common import (UserError, data_url_to_image, normalized_writer, open_reader, out_file, select_pages,
                     visible_box, write_pdf)

FONTS_DIR = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
FAMILIES = {
    "Arial": ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
    "Times New Roman": ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"),
    "Courier New": ("cour.ttf", "courbd.ttf", "couri.ttf", "courbi.ttf"),
    "Verdana": ("verdana.ttf", "verdanab.ttf", "verdanai.ttf", "verdanaz.ttf"),
    "Georgia": ("georgia.ttf", "georgiab.ttf", "georgiai.ttf", "georgiaz.ttf"),
    "Segoe Script": ("segoesc.ttf", "segoescb.ttf", "segoesc.ttf", "segoescb.ttf"),
}
CJK_FONTS = (("msyh.ttc", 0), ("msyhbd.ttc", 0), ("simsun.ttc", 0), ("simhei.ttf", 0))
_registered = {}


def _register(name, file, index=0):
    if name in _registered:
        return _registered[name]
    path = os.path.join(FONTS_DIR, file)
    if not os.path.exists(path):
        _registered[name] = None
        return None
    try:
        pdfmetrics.registerFont(TTFont(name, path, subfontIndex=index) if file.endswith(".ttc") else TTFont(name, path))
        _registered[name] = name
    except Exception:
        _registered[name] = None
    return _registered[name]


def has_cjk(text):
    return any(ord(ch) >= 0x2E80 for ch in text or "")


def font_for(text, family="Arial", bold=False, italic=False):
    """A registered font able to show `text` (Latin, Cyrillic or Chinese)."""
    if has_cjk(text):
        for f, idx in CJK_FONTS:
            name = _register("cjk_" + f, f, idx)
            if name:
                return name
    files = FAMILIES.get(family) or FAMILIES["Arial"]
    style = (1 if bold else 0) + (2 if italic else 0)
    for f in (files[style], files[0], FAMILIES["Arial"][0]):
        name = _register("%s_%s" % (family, f), f)
        if name:
            return name
    return "Helvetica"


def color(hexstr, default="#000000"):
    try:
        return HexColor(hexstr or default)
    except Exception:
        return HexColor(default)


def overlay(writer, indices, draw, over=True):
    """Draw on the given pages. draw(c, index, vx, vy, vw, vh) gets a reportlab canvas in page coordinates."""
    for i in indices:
        page = writer.pages[i]
        mb = page.mediabox
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(float(mb.right) + 1, float(mb.top) + 1))
        vx, vy, vw, vh = visible_box(page)
        draw(c, i, vx, vy, vw, vh)
        c.showPage()
        c.save()
        buf.seek(0)
        page.merge_page(PdfReader(buf).pages[0], over=over)


# ───────────── page numbers ─────────────

MARGINS = {"small": 18, "recommended": 30, "big": 48}


def page_numbers(p, progress):
    f = p["files"][0]
    r = open_reader(f["path"], f.get("password"))
    w = normalized_writer(r)
    pages = select_pages(p, len(w.pages))
    first = int(p.get("first") or 1)
    total = first - 1 + len(pages)
    tmpl = p.get("template") or "{n}"
    pos = p.get("position", "bc")
    size = float(p.get("size") or 11)
    col = color(p.get("color"), "#333333")
    margin = MARGINS.get(p.get("margin"), 30)
    order = {idx: k for k, idx in enumerate(pages)}

    def draw(c, i, vx, vy, vw, vh):
        text = tmpl.replace("{n}", str(first + order[i])).replace("{total}", str(total))
        font = font_for(text, p.get("font", "Arial"), p.get("bold"))
        c.setFont(font, size)
        c.setFillColor(col)
        y = vy + margin if pos[0] == "b" else vy + vh - margin - size * 0.75
        mirrored = p.get("facing") and order[i] % 2 == 1
        h = pos[1]
        if mirrored and h in "lr":
            h = "r" if h == "l" else "l"
        if h == "l":
            c.drawString(vx + margin, y, text)
        elif h == "r":
            c.drawRightString(vx + vw - margin, y, text)
        else:
            c.drawCentredString(vx + vw / 2, y, text)

    overlay(w, pages, draw)
    out = out_file(p, f["path"], "numbered")
    write_pdf(w, out)
    progress(1)
    return {"files": [out]}


# ───────────── watermark ─────────────

def _anchor(pos, vx, vy, vw, vh, bw, bh, m):
    col = {"l": vx + m + bw / 2, "c": vx + vw / 2, "r": vx + vw - m - bw / 2}[pos[1]]
    row = {"t": vy + vh - m - bh / 2, "m": vy + vh / 2, "b": vy + m + bh / 2}[pos[0]]
    return col, row


def watermark(p, progress):
    f = p["files"][0]
    r = open_reader(f["path"], f.get("password"))
    w = normalized_writer(r)
    pages = select_pages(p, len(w.pages))
    kind = p.get("kind", "text")
    opacity = float(p.get("opacity", 0.35))
    rot = float(p.get("rotation", 45))
    pos = p.get("position", "mc")
    mosaic = bool(p.get("mosaic"))
    text = p.get("text") or ""
    img = None
    if kind == "image":
        src = p.get("image")
        if not src:
            raise UserError("err_need_image")
        img = data_url_to_image(src) if src.startswith("data:") else __import__("PIL.Image", fromlist=["Image"]).open(src)
        img.load()
        img_reader = ImageReader(img.convert("RGBA"))
    elif not text.strip():
        raise UserError("err_need_text")
    size = float(p.get("size") or 48)
    col = color(p.get("color"), "#E5484D")

    def draw_one(c, cx, cy, vw):
        c.saveState()
        c.translate(cx, cy)
        c.rotate(rot)
        if img is not None:
            iw = vw * float(p.get("scale", 40)) / 100.0
            ih = iw * img.size[1] / float(img.size[0])
            c.drawImage(img_reader, -iw / 2, -ih / 2, iw, ih, mask="auto")
        else:
            c.setFont(font_for(text, p.get("font", "Arial"), p.get("bold"), p.get("italic")), size)
            c.setFillColor(col)
            lines = text.split("\n")
            for k, line in enumerate(lines):
                c.drawCentredString(0, -size * 0.35 + (len(lines) / 2.0 - k - 0.5) * size * 1.2, line)
        c.restoreState()

    def draw(c, i, vx, vy, vw, vh):
        c.saveState()
        c.setFillAlpha(opacity)
        c.setStrokeAlpha(opacity)
        if img is not None:
            bw = vw * float(p.get("scale", 40)) / 100.0
            bh = bw * img.size[1] / float(img.size[0])
        else:
            fn = font_for(text, p.get("font", "Arial"), p.get("bold"), p.get("italic"))
            bw = max(pdfmetrics.stringWidth(l, fn, size) for l in text.split("\n"))
            bh = size * 1.2 * len(text.split("\n"))
        if mosaic:
            step_x, step_y = max(bw, 40) * 1.6, max(bh, 20) * 3.2
            y = vy + step_y / 2
            row = 0
            while y < vy + vh + step_y:
                x = vx + (step_x / 2 if row % 2 else 0)
                while x < vx + vw + step_x:
                    draw_one(c, x, y, vw)
                    x += step_x
                y += step_y
                row += 1
        else:
            rad = math.radians(rot)
            ew = abs(bw * math.cos(rad)) + abs(bh * math.sin(rad))
            eh = abs(bw * math.sin(rad)) + abs(bh * math.cos(rad))
            cx, cy = _anchor(pos, vx, vy, vw, vh, ew, eh, min(vw, vh) * 0.06)
            draw_one(c, cx, cy, vw)
        c.restoreState()

    for k in range(0, len(pages), 20):
        overlay(w, pages[k:k + 20], draw, over=p.get("layer", "over") != "under")
        progress(min(1.0, (k + 20) / float(len(pages))) * 0.95)
    out = out_file(p, f["path"], "watermarked")
    write_pdf(w, out)
    progress(1)
    return {"files": [out]}


# ───────────── crop ─────────────

def crop(p, progress):
    f = p["files"][0]
    r = open_reader(f["path"], f.get("password"))
    w = normalized_writer(r)
    box = p.get("box") or {}
    x, y, bw, bh = (float(box.get(k, d)) for k, d in (("x", 0), ("y", 0), ("w", 1), ("h", 1)))
    if bw <= 0.01 or bh <= 0.01:
        raise UserError("err_crop_box")
    pages = select_pages(p, len(w.pages))
    for i in pages:
        page = w.pages[i]
        vx, vy, vw, vh = visible_box(page)
        rect = RectangleObject([vx + x * vw, vy + (1 - y - bh) * vh, vx + (x + bw) * vw, vy + (1 - y) * vh])
        page.mediabox = rect
        page.cropbox = rect
        page.trimbox = rect
    out = out_file(p, f["path"], "cropped")
    write_pdf(w, out)
    progress(1)
    return {"files": [out]}


# ───────────── page editor / visible signature ─────────────

def _image_of(src):
    from PIL import Image
    im = data_url_to_image(src) if str(src).startswith("data:") else Image.open(src)
    im.load()
    return im


def _item_centre(it, X, Y):
    """Centre of an item's box in PDF coordinates (a text box is as wide as its longest line)."""
    if it.get("type") == "text":
        text = it.get("text") or ""
        size = float(it.get("size") or 14)
        fn = font_for(text, it.get("font", "Arial"), it.get("bold"), it.get("italic"))
        lines = text.split("\n")
        w_ = float(it.get("w") or 0) or max(pdfmetrics.stringWidth(l, fn, size) for l in lines)
        h_ = len(lines) * size * 1.25
    else:
        w_, h_ = float(it.get("w") or 0), float(it.get("h") or 0)
    return X(float(it["x"]) + w_ / 2), Y(float(it["y"]) + h_ / 2)


def draw_items(c, items, vx, vy, vw, vh):
    """Items use points from the visible top-left corner of the page (the way the UI sees it)."""
    def X(v):
        return vx + float(v)

    def Y(v):
        return vy + vh - float(v)

    for it in items:
        t = it.get("type")
        c.saveState()
        op = float(it.get("opacity", 1))
        c.setFillAlpha(op)
        c.setStrokeAlpha(op)
        rot = float(it.get("rot") or 0) % 360
        if rot and t not in ("line", "arrow", "pen"):
            # turn around the item's centre; the UI angle is clockwise with y down, PDF y goes up
            cx, cy = _item_centre(it, X, Y)
            c.translate(cx, cy)
            c.rotate(-rot)
            c.translate(-cx, -cy)
        if t == "text":
            text = it.get("text") or ""
            size = float(it.get("size") or 14)
            fn = font_for(text, it.get("font", "Arial"), it.get("bold"), it.get("italic"))
            c.setFont(fn, size)
            c.setFillColor(color(it.get("color")))
            lines = text.split("\n")
            x0 = X(it["x"])
            boxw = float(it.get("w") or 0)
            for k, line in enumerate(lines):
                yy = Y(float(it["y"]) + size * 0.9 + k * size * 1.25)
                align = it.get("align", "left")
                if align == "center" and boxw:
                    c.drawCentredString(x0 + boxw / 2, yy, line)
                elif align == "right" and boxw:
                    c.drawRightString(x0 + boxw, yy, line)
                else:
                    c.drawString(x0, yy, line)
                if it.get("underline"):
                    lw = pdfmetrics.stringWidth(line, fn, size)
                    c.setStrokeColor(color(it.get("color")))
                    c.setLineWidth(max(0.5, size / 16))
                    c.line(x0, yy - size * 0.12, x0 + lw, yy - size * 0.12)
        elif t == "image":
            im = _image_of(it["src"])
            c.drawImage(ImageReader(im.convert("RGBA")), X(it["x"]), Y(float(it["y"]) + float(it["h"])),
                        float(it["w"]), float(it["h"]), mask="auto")
        elif t in ("rect", "ellipse", "whiteout", "highlight"):
            x, y, w_, h_ = X(it["x"]), Y(float(it["y"]) + float(it["h"])), float(it["w"]), float(it["h"])
            fill = it.get("fill")
            stroke = it.get("stroke")
            if t == "whiteout":
                fill, stroke = "#FFFFFF", None
            if t == "highlight":
                fill, stroke = it.get("color", "#FFE14D"), None
                c.setFillAlpha(float(it.get("opacity", 0.4)))
            if fill:
                c.setFillColor(color(fill))
            if stroke:
                c.setStrokeColor(color(stroke))
                c.setLineWidth(float(it.get("width", 2)))
            if t == "ellipse":
                c.ellipse(x, y, x + w_, y + h_, stroke=1 if stroke else 0, fill=1 if fill else 0)
            else:
                c.rect(x, y, w_, h_, stroke=1 if stroke else 0, fill=1 if fill else 0)
        elif t in ("line", "arrow"):
            c.setStrokeColor(color(it.get("stroke") or it.get("color")))
            lw = float(it.get("width", 2))
            c.setLineWidth(lw)
            c.setLineCap(1)
            x1, y1, x2, y2 = X(it["x1"]), Y(it["y1"]), X(it["x2"]), Y(it["y2"])
            c.line(x1, y1, x2, y2)
            if t == "arrow":
                a = math.atan2(y2 - y1, x2 - x1)
                L = max(8, lw * 4)
                path = c.beginPath()
                path.moveTo(x2, y2)
                path.lineTo(x2 - L * math.cos(a - 0.45), y2 - L * math.sin(a - 0.45))
                path.lineTo(x2 - L * math.cos(a + 0.45), y2 - L * math.sin(a + 0.45))
                path.close()
                c.setFillColor(color(it.get("stroke") or it.get("color")))
                c.drawPath(path, stroke=0, fill=1)
        elif t == "pen":
            pts = it.get("points") or []
            if len(pts) > 1:
                c.setStrokeColor(color(it.get("stroke") or it.get("color")))
                c.setLineWidth(float(it.get("width", 2)))
                c.setLineCap(1)
                c.setLineJoin(1)
                path = c.beginPath()
                path.moveTo(X(pts[0][0]), Y(pts[0][1]))
                for q in pts[1:]:
                    path.lineTo(X(q[0]), Y(q[1]))
                c.drawPath(path, stroke=1, fill=0)
        c.restoreState()


def apply_items(src, password, items, out):
    """Flatten editor items (each with a 'page' index) into a copy of the document."""
    r = open_reader(src, password)
    w = normalized_writer(r)
    by_page = {}
    for it in items:
        pg = int(it.get("page", 0))
        if 0 <= pg < len(w.pages):
            by_page.setdefault(pg, []).append(it)
    overlay(w, sorted(by_page), lambda c, i, vx, vy, vw, vh: draw_items(c, by_page[i], vx, vy, vw, vh))
    write_pdf(w, out)
    return out


def edit(p, progress):
    f = p["files"][0]
    items = p.get("items") or []
    if not items:
        raise UserError("err_nothing_to_apply")
    out = out_file(p, f["path"], "edited")
    apply_items(f["path"], f.get("password"), items, out)
    progress(1)
    return {"files": [out]}
