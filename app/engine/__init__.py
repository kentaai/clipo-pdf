"""Clipo PDF engine: every tool is a function tool(params, progress) -> {"files": [...], ...}."""
import os

from . import compare as _compare
from . import convert as _convert
from . import ocr as _ocr
from . import optimize as _optimize
from . import organize as _organize
from . import pdfa as _pdfa
from . import redact as _redact
from . import scan as _scan
from . import sign as _sign
from . import stamp as _stamp
from .common import UserError, Cancelled, Progress, out_file, write_pdf


def scan_to_pdf(p, progress):
    files = p.get("files") or []
    if not files:
        raise UserError("err_no_scans")
    mode = p.get("enhance", "auto")
    cleaned = []
    for k, f in enumerate(files):
        cleaned.append({"path": _scan.enhance(f["path"], mode)})
        progress(k / float(len(files)) * 0.3)
    q = dict(p)
    q["files"] = cleaned
    q["separate"] = False
    q.setdefault("page_size", "a4")
    q.setdefault("margin", "none")
    q.setdefault("out_dir", os.path.dirname(files[0]["path"]))
    res = _convert.img_to_pdf(q, lambda fr, *a, **k: progress(0.3 + fr * 0.3))
    from .common import unique_path, out_dir
    out = unique_path(out_dir(q), p.get("name") or "Scan", ".pdf")
    os.replace(res["files"][0], out)
    if p.get("ocr"):
        w, _ = _ocr.add_text_layer(out, None, p.get("langs"), list(range(len(files))),
                                   lambda fr, *a, **k: progress(0.6 + fr * 0.4), skip_text=False)
        write_pdf(w, out)
    for c in cleaned:
        if c["path"] not in [f["path"] for f in files]:
            try:
                os.remove(c["path"])
            except OSError:
                pass
    progress(1)
    return {"files": [out]}


def word_to_pdf(p, progress):
    p["kind"] = "word"
    return _convert.office_to_pdf(p, progress)


def excel_to_pdf(p, progress):
    p["kind"] = "excel"
    return _convert.office_to_pdf(p, progress)


def ppt_to_pdf(p, progress):
    p["kind"] = "ppt"
    return _convert.office_to_pdf(p, progress)


TOOLS = {
    "merge": _organize.merge,
    "split": _organize.split,
    "extract": _organize.extract,
    "remove": _organize.remove,
    "organize": _organize.organize,
    "rotate": _organize.rotate,
    "compress": _optimize.compress,
    "repair": _optimize.repair,
    "ocr": _ocr.ocr,
    "jpg_to_pdf": _convert.img_to_pdf,
    "word_to_pdf": word_to_pdf,
    "ppt_to_pdf": ppt_to_pdf,
    "excel_to_pdf": excel_to_pdf,
    "html_to_pdf": _convert.html_to_pdf,
    "scan_to_pdf": scan_to_pdf,
    "pdf_to_jpg": _convert.pdf_to_img,
    "pdf_to_word": _convert.pdf_to_word,
    "pdf_to_ppt": _convert.pdf_to_ppt,
    "pdf_to_excel": _convert.pdf_to_excel,
    "pdf_to_pdfa": _pdfa.pdfa,
    "page_numbers": _stamp.page_numbers,
    "watermark": _stamp.watermark,
    "crop": _stamp.crop,
    "edit": _stamp.edit,
    "unlock": _optimize.unlock,
    "protect": _optimize.protect,
    "sign": _sign.sign,
    "redact": _redact.redact,
    "compare": _compare.compare,
}


def run(tool, params, progress=None):
    fn = TOOLS.get(tool)
    if fn is None:
        raise UserError("err_generic")
    return fn(params, progress or Progress())
