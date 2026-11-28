"""Merge, split, extract, remove, rotate and organize pages."""
import io
import os

from pypdf import PdfWriter
from pypdf.generic import RectangleObject

from .common import (UserError, open_reader, out_file, out_folder, parse_ranges, select_pages,
                     stem, unique_path, write_pdf, out_dir)


def merge(p, progress):
    files = p["files"]
    if len(files) < 2:
        raise UserError("err_need_two")
    w = PdfWriter()
    for i, f in enumerate(files):
        r = open_reader(f["path"], f.get("password"))
        pages = f.get("pages")
        if pages:
            for idx in pages:
                w.add_page(r.pages[int(idx)])
        else:
            w.append(r, import_outline=True)
        progress((i + 1) / len(files) * 0.9)
    out = out_file(p, files[0]["path"], "merged")
    write_pdf(w, out)
    progress(1)
    return {"files": [out]}


def _write_pages(reader, indices, path):
    w = PdfWriter()
    for i in indices:
        w.add_page(reader.pages[i])
    return write_pdf(w, path)


def split(p, progress):
    f = p["files"][0]
    r = open_reader(f["path"], f.get("password"))
    n = len(r.pages)
    mode = p.get("mode", "ranges")
    name = stem(f["path"])
    groups = []  # list of (label, [indices])
    if mode == "ranges":
        for a, b in parse_ranges(p.get("ranges"), n):
            groups.append(("%d-%d" % (a + 1, b + 1) if a != b else str(a + 1), list(range(a, b + 1))))
        if p.get("merge_ranges"):
            allp = [i for _, g in groups for i in g]
            out = out_file(p, f["path"], "split")
            _write_pages(r, allp, out)
            progress(1)
            return {"files": [out]}
    elif mode == "every":
        k = max(1, int(p.get("every") or 1))
        for a in range(0, n, k):
            b = min(n, a + k) - 1
            groups.append(("%d-%d" % (a + 1, b + 1) if a != b else str(a + 1), list(range(a, b + 1))))
    elif mode == "size":
        return _split_by_size(r, f, p, progress)
    else:
        raise UserError("err_generic")
    if len(groups) == 1 and len(groups[0][1]) == n:
        raise UserError("err_split_nothing")
    folder = out_folder(p, f["path"], "split")
    outs = []
    for gi, (label, idx) in enumerate(groups):
        outs.append(_write_pages(r, idx, unique_path(folder, "%s_%s" % (name, label), ".pdf")))
        progress((gi + 1) / len(groups))
    return {"files": outs, "folder": folder}


def _split_by_size(r, f, p, progress):
    limit = float(p.get("max_mb") or 5) * 1024 * 1024
    n = len(r.pages)
    folder = out_folder(p, f["path"], "split")
    outs, cur = [], []

    def size_of(indices):
        w = PdfWriter()
        for i in indices:
            w.add_page(r.pages[i])
        buf = io.BytesIO()
        w.write(buf)
        return buf.tell()

    def flush():
        if cur:
            label = "%d-%d" % (cur[0] + 1, cur[-1] + 1) if len(cur) > 1 else str(cur[0] + 1)
            outs.append(_write_pages(r, cur, unique_path(folder, "%s_%s" % (stem(f["path"]), label), ".pdf")))

    for i in range(n):
        if cur and size_of(cur + [i]) > limit:
            flush()
            cur = []
        cur.append(i)
        progress((i + 1) / n * 0.95)
    flush()
    progress(1)
    return {"files": outs, "folder": folder}


def extract(p, progress):
    f = p["files"][0]
    r = open_reader(f["path"], f.get("password"))
    pages = select_pages(p, len(r.pages))
    if not pages:
        raise UserError("err_no_pages")
    if p.get("separate"):
        folder = out_folder(p, f["path"], "pages")
        outs = []
        for k, i in enumerate(pages):
            outs.append(_write_pages(r, [i], unique_path(folder, "%s_page_%d" % (stem(f["path"]), i + 1), ".pdf")))
            progress((k + 1) / len(pages))
        return {"files": outs, "folder": folder}
    out = out_file(p, f["path"], "extracted")
    _write_pages(r, pages, out)
    progress(1)
    return {"files": [out]}


def remove(p, progress):
    f = p["files"][0]
    r = open_reader(f["path"], f.get("password"))
    drop = set(select_pages(p, len(r.pages)))
    keep = [i for i in range(len(r.pages)) if i not in drop]
    if not drop:
        raise UserError("err_no_pages")
    if not keep:
        raise UserError("err_remove_all")
    out = out_file(p, f["path"], "removed")
    _write_pages(r, keep, out)
    progress(1)
    return {"files": [out]}


def rotate(p, progress):
    angle = int(p.get("angle", 90)) % 360
    outs = []
    files = p["files"]
    for fi, f in enumerate(files):
        r = open_reader(f["path"], f.get("password"))
        w = PdfWriter()
        w.append(r, import_outline=True)
        targets = set(select_pages(f, len(w.pages))) if f.get("pages") else set(range(len(w.pages)))
        for i, page in enumerate(w.pages):
            per = (f.get("rotations") or {}).get(str(i))
            a = int(per) if per is not None else (angle if i in targets else 0)
            if a % 360:
                page.rotate(a % 360)
        out = out_file(p, f["path"], "rotated")
        outs.append(write_pdf(w, out))
        progress((fi + 1) / len(files))
    return {"files": outs}


def organize(p, progress):
    """p['items']: [{path, page, rotate} | {blank: true}] in the final order."""
    items = p["items"]
    if not items:
        raise UserError("err_no_pages")
    readers = {}
    for f in p.get("files", []):
        readers[f["path"]] = open_reader(f["path"], f.get("password"))
    w = PdfWriter()
    last_size = (595.28, 841.89)
    for k, it in enumerate(items):
        if it.get("blank"):
            w.add_blank_page(width=last_size[0], height=last_size[1])
        else:
            r = readers.get(it["path"])
            if r is None:
                r = readers[it["path"]] = open_reader(it["path"], it.get("password"))
            page = w.add_page(r.pages[int(it["page"])])
            rot = int(it.get("rotate") or 0) % 360
            if rot:
                page.rotate(rot)
            last_size = (float(page.mediabox.width), float(page.mediabox.height))
        progress((k + 1) / len(items) * 0.95)
    src = items[0].get("path") or p["files"][0]["path"]
    out = out_file(p, src, "organized")
    write_pdf(w, out)
    progress(1)
    return {"files": [out]}
