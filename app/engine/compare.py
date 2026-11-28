"""Compare two PDFs word by word: a side-by-side diff for the UI plus two highlighted copies."""
import difflib

import pypdfium2 as pdfium
from pypdf import PdfWriter

from .common import PDFIUM_LOCK, decrypted_copy, open_reader, out_file, write_pdf
from .stamp import overlay, color


def words(path, password=None):
    """[(word, page, (x0, y0, x1, y1) in PDF user space)]"""
    plain, tmp = decrypted_copy(path, password)
    out = []
    with PDFIUM_LOCK:
        doc = pdfium.PdfDocument(plain)
        try:
            for pi in range(len(doc)):
                tp = doc[pi].get_textpage()
                n = tp.count_chars()
                text = tp.get_text_range(0, n) if n else ""
                cur, box = [], None
                for ci in range(min(n, len(text))):
                    ch = text[ci]
                    if ch.isspace():
                        if cur:
                            out.append(("".join(cur), pi, box))
                        cur, box = [], None
                        continue
                    try:
                        l, b, r, t = tp.get_charbox(ci)
                    except Exception:
                        continue
                    cur.append(ch)
                    box = (l, b, r, t) if box is None else (min(box[0], l), min(box[1], b), max(box[2], r), max(box[3], t))
                if cur:
                    out.append(("".join(cur), pi, box))
                tp.close()
        finally:
            doc.close()
    if tmp:
        import os
        os.remove(plain)
    return out


def _highlight(path, password, marks, hexcol, out):
    r = open_reader(path, password)
    w = PdfWriter()
    w.append(r)
    by_page = {}
    for pg, box in marks:
        by_page.setdefault(pg, []).append(box)

    def draw(c, i, vx, vy, vw, vh):
        c.setFillColor(color(hexcol))
        c.setFillAlpha(0.35)
        for l, b, r_, t in by_page[i]:
            c.rect(l - 1, b - 1, r_ - l + 2, t - b + 2, stroke=0, fill=1)

    overlay(w, sorted(by_page), draw)
    write_pdf(w, out)


def compare(p, progress):
    fa, fb = p["files"][0], p["files"][1]
    wa = words(fa["path"], fa.get("password"))
    progress(0.25)
    wb = words(fb["path"], fb.get("password"))
    progress(0.5)
    sm = difflib.SequenceMatcher(None, [w[0] for w in wa], [w[0] for w in wb], autojunk=False)
    segments, del_marks, ins_marks = [], [], []
    stats = {"deleted": 0, "inserted": 0, "changed": 0}
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        a_txt = " ".join(w[0] for w in wa[i1:i2])
        b_txt = " ".join(w[0] for w in wb[j1:j2])
        if tag == "equal":
            if len(a_txt) > 400:
                a_txt = a_txt[:180] + " … " + a_txt[-180:]
            segments.append({"t": "eq", "a": a_txt, "b": a_txt})
            continue
        del_marks += [(w[1], w[2]) for w in wa[i1:i2] if w[2]]
        ins_marks += [(w[1], w[2]) for w in wb[j1:j2] if w[2]]
        pa = wa[i1][1] + 1 if i2 > i1 else None
        pb = wb[j1][1] + 1 if j2 > j1 else None
        key = {"replace": "changed", "delete": "deleted", "insert": "inserted"}[tag]
        stats[key] += 1
        segments.append({"t": {"replace": "chg", "delete": "del", "insert": "ins"}[tag], "a": a_txt, "b": b_txt,
                         "pa": pa, "pb": pb})
    progress(0.7)
    outs = []
    oa = out_file(p, fa["path"], "compared")
    _highlight(fa["path"], fa.get("password"), del_marks, "#FF4D5E", oa)
    outs.append(oa)
    progress(0.85)
    ob = out_file(p, fb["path"], "compared")
    _highlight(fb["path"], fb.get("password"), ins_marks, "#2FD47A", ob)
    outs.append(ob)
    progress(1)
    same = stats["deleted"] + stats["inserted"] + stats["changed"] == 0
    return {"files": outs, "diff": segments[:3000], "stats": stats,
            "note": "compare_same" if same else "compare_stats", "args": stats}
