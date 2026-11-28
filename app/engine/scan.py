"""Scanner support through Windows Image Acquisition (WIA), plus simple clean-up of photographed pages."""
import os

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from .common import UserError, temp_path

WIA_FORMAT_JPEG = "{B96B3CAE-0728-11D3-9D7B-0000F81EF32E}"


def scan_page():
    """Shows the standard Windows scan dialog and returns the path of the scanned image (or None if cancelled)."""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        try:
            dlg = win32com.client.Dispatch("WIA.CommonDialog")
        except Exception:
            raise UserError("err_wia")
        try:
            # DeviceType 1 = scanner, Intent 1 = color, Bias 131072 = max quality
            img = dlg.ShowAcquireImage(1, 1, 131072, WIA_FORMAT_JPEG, False, True, False)
        except Exception as e:
            msg = str(e)
            if "0x80210015" in msg or "-2145320939" in msg:
                raise UserError("err_no_scanner")
            raise UserError("err_scan", detail=msg[:200])
        if img is None:
            return None
        path = temp_path(".jpg")
        os.remove(path)
        img.SaveFile(path)
        return path
    finally:
        pythoncom.CoUninitialize()


def enhance(path, mode="auto"):
    """'auto' — straighten colors and contrast; 'bw' — crisp black and white document; 'none' — as is."""
    if mode == "none":
        return path
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    if mode == "bw":
        g = ImageOps.autocontrast(im.convert("L"), cutoff=2)
        g = g.filter(ImageFilter.SHARPEN)
        im = g.point(lambda v: 255 if v > 165 else (0 if v < 90 else v))
    else:
        im = ImageOps.autocontrast(im, cutoff=1)
        im = ImageEnhance.Sharpness(im).enhance(1.4)
    out = temp_path(".jpg")
    im.save(out, "JPEG", quality=90)
    return out
