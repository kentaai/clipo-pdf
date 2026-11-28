"""PDF/A-2b conversion (best effort): sRGB output intent, XMP identification, no encryption/JavaScript/attachments.
Pages that use fonts which are not embedded are rebuilt as images, because PDF/A requires every font
to be embedded (run OCR afterwards to make such pages searchable again)."""
import io
import os

import pikepdf
from PIL import ImageCms

from .common import UserError, open_pike, out_file, render_page, temp_path, decrypted_copy


def _srgb_icc():
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def _font_missing(font):
    try:
        if font.get("/Subtype") == "/Type3":
            return False
        if font.get("/Subtype") == "/Type0":
            font = font.DescendantFonts[0]
        fd = font.get("/FontDescriptor")
        if fd is None:
            return True
        return not any(k in fd for k in ("/FontFile", "/FontFile2", "/FontFile3"))
    except Exception:
        return True


def _page_needs_raster(page):
    try:
        res = page.Resources
        fonts = res.get("/Font") or {}
        for _, font in fonts.items():
            if _font_missing(font):
                return True
        xobjs = res.get("/XObject") or {}
        for _, xo in xobjs.items():
            if xo.get("/Subtype") == "/Form" and "/Resources" in xo:
                for _, font in (xo.Resources.get("/Font") or {}).items():
                    if _font_missing(font):
                        return True
    except Exception:
        return False
    return False


def pdfa(p, progress):
    f = p["files"][0]
    plain, tmp = decrypted_copy(f["path"], f.get("password"))
    out = out_file(p, f["path"], "pdfa")
    try:
        with open_pike(plain) as pdf:
            raster = [i for i, pg in enumerate(pdf.pages) if _page_needs_raster(pg)]
            for k, i in enumerate(raster):
                progress(k / float(max(1, len(raster))) * 0.6, "pdfa_raster", page=i + 1)
                _rebuild_as_image(pdf, i, plain, p.get("langs"))
            progress(0.7)
            root = pdf.Root
            for key in ("/Names", "/OpenAction", "/AA"):
                if key == "/Names" and key in root:
                    for sub in ("/JavaScript", "/EmbeddedFiles"):
                        if sub in root.Names:
                            del root.Names[sub]
                elif key in root:
                    del root[key]
            for pg in pdf.pages:
                if "/AA" in pg:
                    del pg["/AA"]
                for annot in pg.get("/Annots") or []:
                    try:
                        annot.F = 4  # print flag, required by PDF/A
                        if "/A" in annot and annot.A.get("/S") in ("/JavaScript", "/Launch"):
                            del annot["/A"]
                    except Exception:
                        pass
            icc = pikepdf.Stream(pdf, _srgb_icc())
            icc.N = 3
            root.OutputIntents = pikepdf.Array([pikepdf.Dictionary(
                Type=pikepdf.Name.OutputIntent, S=pikepdf.Name.GTS_PDFA1,
                OutputConditionIdentifier=pikepdf.String("sRGB"), Info=pikepdf.String("sRGB IEC61966-2.1"),
                DestOutputProfile=icc)])
            with pdf.open_metadata(set_pikepdf_as_editor=False) as meta:
                meta["pdfaid:part"] = "2"
                meta["pdfaid:conformance"] = "B"
                meta["xmp:CreatorTool"] = "Clipo PDF"
            progress(0.9)
            pdf.save(out, fix_metadata_version=True)
    finally:
        if tmp:
            os.remove(plain)
    progress(1)
    return {"files": [out]}


def _rebuild_as_image(pdf, index, plain, langs):
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    from pypdf import PdfReader
    page = pdf.pages[index]
    box = [float(v) for v in page.mediabox]
    w, h = box[2] - box[0], box[3] - box[1]
    img = render_page(plain, index, dpi=200)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))
    jpg = io.BytesIO()
    img.save(jpg, "JPEG", quality=88)
    jpg.seek(0)
    c.drawImage(ImageReader(jpg), 0, 0, w, h)
    c.showPage()
    c.save()
    buf.seek(0)
    with pikepdf.open(buf) as tmp_pdf:
        pdf.pages.insert(index, tmp_pdf.pages[0])
        del pdf.pages[index + 1]
