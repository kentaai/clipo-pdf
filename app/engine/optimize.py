"""Compress, repair, protect and unlock."""
import io
import os

import pikepdf
from PIL import Image
from pypdf import PdfReader, PdfWriter

from .common import UserError, open_pike, out_file, human_size

# level -> (max DPI for images, JPEG quality)
LEVELS = {"extreme": (72, 45), "recommended": (150, 65), "low": (220, 82)}


def compress(p, progress):
    f = p["files"][0]
    dpi, quality = LEVELS.get(p.get("level", "recommended"), LEVELS["recommended"])
    before = os.path.getsize(f["path"])
    with open_pike(f["path"], f.get("password")) as pdf:
        longest = max((max(float(pg.mediabox[2]) - float(pg.mediabox[0]), float(pg.mediabox[3]) - float(pg.mediabox[1]))
                       for pg in pdf.pages), default=842) / 72.0
        max_px = int(longest * dpi)
        images = [o for o in pdf.objects if isinstance(o, pikepdf.Stream) and o.get("/Subtype") == "/Image"]
        for k, obj in enumerate(images):
            progress((k + 1) / max(1, len(images)) * 0.85)
            try:
                if obj.get("/ImageMask") or int(obj.get("/BitsPerComponent", 8)) < 8:
                    continue
                img = pikepdf.PdfImage(obj).as_pil_image()
                if img.mode not in ("RGB", "L"):
                    img = img.convert("RGB")
                w, h = img.size
                if max(w, h) > max_px:
                    s = max_px / float(max(w, h))
                    img = img.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, "JPEG", quality=quality, optimize=True)
                data = buf.getvalue()
                if len(data) >= len(obj.read_raw_bytes()):
                    continue
                obj.write(data, filter=pikepdf.Name.DCTDecode)
                obj.Width, obj.Height = img.size[0], img.size[1]
                obj.ColorSpace = pikepdf.Name.DeviceGray if img.mode == "L" else pikepdf.Name.DeviceRGB
                obj.BitsPerComponent = 8
                for key in ("/DecodeParms", "/Decode"):
                    if key in obj:
                        del obj[key]
            except Exception:
                continue  # exotic image formats are left untouched
        pdf.remove_unreferenced_resources()
        out = out_file(p, f["path"], "compressed")
        pdf.save(out, compress_streams=True, recompress_flate=True,
                 object_stream_mode=pikepdf.ObjectStreamMode.generate)
    after = os.path.getsize(out)
    progress(1)
    return {"files": [out], "before": before, "after": after,
            "note": "compressed_stats", "args": {"before": human_size(before), "after": human_size(after),
                                                 "pct": max(0, round(100 - after * 100.0 / max(1, before)))}}


def repair(p, progress):
    f = p["files"][0]
    out = out_file(p, f["path"], "repaired")
    try:
        with pikepdf.open(f["path"], password=f.get("password") or "", attempt_recovery=True) as pdf:
            pdf.save(out)
    except pikepdf.PasswordError:
        raise UserError("err_password", name=os.path.basename(f["path"]))
    except Exception:
        try:  # second chance: a tolerant parser that rebuilds the file page by page
            r = PdfReader(f["path"], strict=False)
            w = PdfWriter()
            for page in r.pages:
                w.add_page(page)
            with open(out, "wb") as fh:
                w.write(fh)
        except Exception:
            raise UserError("err_repair")
    progress(1)
    return {"files": [out]}


def protect(p, progress):
    f = p["files"][0]
    pw = p.get("password") or ""
    if len(pw) < 1:
        raise UserError("err_password_empty")
    allow = pikepdf.Permissions(
        print_lowres=p.get("allow_print", True), print_highres=p.get("allow_print", True),
        extract=p.get("allow_copy", True), modify_other=p.get("allow_edit", False),
        modify_annotation=p.get("allow_edit", False), modify_form=p.get("allow_edit", False),
        modify_assembly=p.get("allow_edit", False))
    with open_pike(f["path"], f.get("password")) as pdf:
        out = out_file(p, f["path"], "protected")
        pdf.save(out, encryption=pikepdf.Encryption(owner=p.get("owner_password") or pw, user=pw, R=6, allow=allow))
    progress(1)
    return {"files": [out]}


def unlock(p, progress):
    f = p["files"][0]
    with open_pike(f["path"], p.get("password") or f.get("password")) as pdf:
        out = out_file(p, f["path"], "unlocked")
        pdf.save(out)
    progress(1)
    return {"files": [out]}
