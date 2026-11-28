"""Redaction that really removes content: affected pages are rebuilt as images with black boxes."""
import io

import pypdfium2 as pdfium
from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from .common import (PDFIUM_LOCK, UserError, normalized_writer, open_reader, out_file, temp_path, write_pdf)


def find_text(path, terms, password=None, match_case=False, whole_word=False):
    """Boxes of every occurrence: {page: [(x, y, w, h), ...]} in points from the visible top-left corner."""
    hits = {}
    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(path, password=password or None)
        try:
            for i in range(len(doc)):
                page = doc[i]
                l, b, r, t = page.get_cropbox()
                tp = page.get_textpage()
                for term in terms:
                    term = (term or "").strip()
                    if not term:
                        continue
                    s = tp.search(term, match_case=match_case, match_whole_word=whole_word)
                    while True:
                        m = s.get_next()
                        if not m:
                            break
                        idx, cnt = m
                        for k in range(tp.count_rects(idx, cnt)):
                            x0, y0, x1, y1 = tp.get_rect(k)
                            hits.setdefault(i, []).append((x0 - l, t - y1, x1 - x0, y1 - y0))
                    s.close()
                tp.close()
        finally:
            doc.close()
    return hits


def redact(p, progress):
    f = p["files"][0]
    r = open_reader(f["path"], f.get("password"))
    # work on a copy with page rotation baked in, so UI coordinates match page coordinates
    norm = temp_path(".pdf")
    write_pdf(normalized_writer(r), norm)
    boxes = {}
    for a in p.get("areas") or []:
        boxes.setdefault(int(a["page"]), []).append((float(a["x"]), float(a["y"]), float(a["w"]), float(a["h"])))
    terms = [t for t in (p.get("terms") or []) if t and t.strip()]
    if terms:
        for pg, lst in find_text(norm, terms, match_case=bool(p.get("match_case"))).items():
            pad = 1.0
            boxes.setdefault(pg, []).extend((x - pad, y - pad, w + 2 * pad, h + 2 * pad) for x, y, w, h in lst)
    if not boxes:
        raise UserError("err_redact_nothing")
    dpi = int(p.get("dpi") or 200)
    fill = p.get("fill", "#000000")
    src = PdfReader(norm)
    w = PdfWriter()
    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(norm)
    try:
        for i, page in enumerate(src.pages):
            progress(i / float(len(src.pages)) * 0.95)
            if i not in boxes:
                w.add_page(page)
                continue
            with PDFIUM_LOCK:
                pg = doc[i]
                pw, ph = pg.get_size()
                img = pg.render(scale=dpi / 72.0).to_pil().convert("RGB")
            sx, sy = img.size[0] / pw, img.size[1] / ph
            d = ImageDraw.Draw(img)
            for x, y, bw, bh in boxes[i]:
                d.rectangle([x * sx, y * sy, (x + bw) * sx, (y + bh) * sy], fill=fill)
            buf = io.BytesIO()
            c = canvas.Canvas(buf, pagesize=(pw, ph))
            jpg = io.BytesIO()
            img.save(jpg, "JPEG", quality=88)
            jpg.seek(0)
            from reportlab.lib.utils import ImageReader
            c.drawImage(ImageReader(jpg), 0, 0, pw, ph)
            c.showPage()
            c.save()
            buf.seek(0)
            w.add_page(PdfReader(buf).pages[0])
    finally:
        with PDFIUM_LOCK:
            doc.close()
    w.metadata = {"/Producer": "Clipo PDF"}
    out = out_file(p, f["path"], "redacted")
    write_pdf(w, out)
    progress(1)
    return {"files": [out], "note": "redacted_count", "args": {"pages": len(boxes)}}
