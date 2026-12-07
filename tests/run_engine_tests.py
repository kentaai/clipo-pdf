"""Smoke tests for every engine tool. Usage: .venv\\Scripts\\python tests\\run_engine_tests.py [tool ...]"""
import io
import json
import os
import shutil
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from reportlab.lib.utils import ImageReader  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

import engine  # noqa: E402
from engine.common import Progress, UserError  # noqa: E402
from engine.stamp import font_for  # noqa: E402

WORK = os.path.join(ROOT, "tests", "work")
OUT = os.path.join(WORK, "out")


def make_samples():
    os.makedirs(OUT, exist_ok=True)
    # 1) text document: 4 pages, Latin + Cyrillic + Chinese, a table and an image; page 3 rotated
    a = os.path.join(WORK, "sample.pdf")
    c = canvas.Canvas(a, pagesize=(595, 842))
    img = Image.new("RGB", (1200, 800))
    d = ImageDraw.Draw(img)
    for x in range(1200):
        d.line([(x, 0), (x, 800)], fill=(x % 256, 120, 255 - x % 256))
    for i in range(4):
        fn = font_for("Привет 你好")
        c.setFont(fn, 20)
        c.drawString(60, 780, "Page %d — Страница %d — 第%d页" % (i + 1, i + 1, i + 1))
        c.setFont(fn, 12)
        for k in range(12):
            c.drawString(60, 740 - k * 18, "Line %d: The quick brown fox. Быстрая коричневая лиса. 敏捷的狐狸 %d" % (k, k * i))
        if i == 1:
            y = 450
            for r in range(5):
                for col in range(4):
                    c.rect(60 + col * 110, y - r * 22, 110, 22)
                    c.drawString(66 + col * 110, y - r * 22 + 7, ("Item %d" % r) if col == 0 else str((r + 1) * (col + 3) * 10))
        if i == 0:
            c.drawImage(ImageReader(img), 60, 300, 400, 266)
        if i == 2:
            c.setPageRotation(90)
        c.showPage()
    c.save()
    # 2) second version for compare
    b = os.path.join(WORK, "sample_v2.pdf")
    c = canvas.Canvas(b, pagesize=(595, 842))
    fn = font_for("Привет")
    for i in range(2):
        c.setFont(fn, 12)
        for k in range(12):
            t = "Line %d: The quick brown fox. Быстрая коричневая лиса." % k
            if i == 0 and k == 3:
                t = "Line 3: The quick RED fox jumps. Быстрая коричневая лиса."
            c.drawString(60, 740 - k * 18, t)
        c.showPage()
    c.save()
    # 3) "scanned" page: text drawn into an image
    scan = Image.new("RGB", (1654, 2339), "white")
    d = ImageDraw.Draw(scan)
    f = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 52)
    for k, line in enumerate(["Scanned invoice number 4521", "Счёт на оплату № 4521", "Total amount: 125 000 KZT",
                              "Date: 28.11.2026"]):
        d.text((150, 200 + k * 110), line, fill="black", font=f)
    scan_png = os.path.join(WORK, "scan.png")
    scan.save(scan_png, dpi=(200, 200))
    s = os.path.join(WORK, "scanned.pdf")
    c = canvas.Canvas(s, pagesize=(595, 842))
    c.drawImage(ImageReader(scan), 0, 0, 595, 842)
    c.showPage()
    c.save()
    # 4) a simple HTML page
    html = os.path.join(WORK, "page.html")
    with open(html, "w", encoding="utf-8") as fh:
        fh.write("<html><body style='font-family:Segoe UI'><h1>Hello from HTML</h1><p>Привет, это проверка.</p></body></html>")
    # 5) Office documents
    from docx import Document
    from openpyxl import Workbook
    from pptx import Presentation
    d = Document()
    d.add_heading("Отчёт / Report", 0)
    d.add_paragraph("Тестовый документ Word. Test Word document.")
    d.save(os.path.join(WORK, "doc.docx"))
    wb = Workbook()
    ws = wb.active
    for r in range(1, 6):
        ws.append(["Row %d" % r, r * 10, r * 2.5])
    wb.save(os.path.join(WORK, "book.xlsx"))
    pr = Presentation()
    sl = pr.slides.add_slide(pr.slide_layouts[1])
    sl.shapes.title.text = "Слайд / Slide"
    pr.save(os.path.join(WORK, "deck.pptx"))
    return a, b, s, scan_png, html


def cases(a, b, s, scan_png, html):
    office = lambda n: os.path.join(WORK, n)  # noqa: E731
    F = lambda p, **k: dict({"path": p}, **k)  # noqa: E731
    sig = Image.new("RGBA", (300, 100), (0, 0, 0, 0))
    ImageDraw.Draw(sig).line([(10, 80), (80, 20), (150, 70), (290, 30)], fill=(20, 40, 160, 255), width=6)
    sig_png = os.path.join(WORK, "sig.png")
    sig.save(sig_png)
    return [
        ("merge", {"files": [F(a), F(b)]}),
        ("split", {"files": [F(a)], "mode": "ranges", "ranges": "1-2, 4"}),
        ("split", {"files": [F(a)], "mode": "every", "every": 1}),
        ("split", {"files": [F(a)], "mode": "size", "max_mb": 0.05}),
        ("extract", {"files": [F(a)], "pages": "2-3"}),
        ("remove", {"files": [F(a)], "pages": "1"}),
        ("rotate", {"files": [F(a)], "angle": 90}),
        ("organize", {"files": [F(a), F(b)], "items": [{"path": a, "page": 3}, {"blank": True},
                                                        {"path": b, "page": 0, "rotate": 180}, {"path": a, "page": 0}]}),
        ("compress", {"files": [F(a)], "level": "extreme"}),
        ("repair", {"files": [F(a)]}),
        ("protect", {"files": [F(a)], "password": "secret", "allow_copy": False}),
        ("page_numbers", {"files": [F(a)], "template": "Страница {n} из {total}", "position": "br"}),
        ("watermark", {"files": [F(a)], "text": "CONFIDENTIAL\nКонфиденциально", "mosaic": False}),
        ("watermark", {"files": [F(a)], "text": "DRAFT 草稿", "mosaic": True, "opacity": 0.2, "size": 28}),
        ("watermark", {"files": [F(a)], "kind": "image", "image": sig_png, "scale": 30, "position": "br", "rotation": 0}),
        ("crop", {"files": [F(a)], "box": {"x": 0.05, "y": 0.05, "w": 0.9, "h": 0.5}}),
        ("edit", {"files": [F(a)], "items": [
            {"page": 0, "type": "text", "x": 60, "y": 100, "text": "Added text\nДобавленный текст", "size": 18, "color": "#D0021B", "bold": True},
            {"page": 0, "type": "rect", "x": 50, "y": 90, "w": 300, "h": 60, "stroke": "#0055FF", "width": 2},
            {"page": 0, "type": "highlight", "x": 58, "y": 60, "w": 200, "h": 22},
            {"page": 1, "type": "arrow", "x1": 100, "y1": 600, "x2": 300, "y2": 500, "stroke": "#00A86B", "width": 3},
            {"page": 1, "type": "pen", "points": [[100, 700], [150, 720], [200, 690], [260, 730]], "stroke": "#000000", "width": 2},
            {"page": 1, "type": "whiteout", "x": 55, "y": 60, "w": 300, "h": 30},
            {"page": 2, "type": "image", "x": 40, "y": 40, "w": 150, "h": 50, "src": sig_png},
        ]}),
        ("sign", {"files": [F(a)], "items": [{"page": 3, "type": "image", "x": 380, "y": 700, "w": 150, "h": 50, "src": sig_png}]}),
        ("edit", {"files": [F(a)], "items": [
            {"page": 0, "type": "text", "x": 200, "y": 300, "text": "Rotated 30°\nПовёрнутый", "size": 20, "color": "#D0021B", "rot": 30},
            {"page": 0, "type": "rect", "x": 100, "y": 500, "w": 200, "h": 60, "stroke": "#0055FF", "width": 2, "rot": 90},
            {"page": 0, "type": "image", "x": 320, "y": 600, "w": 150, "h": 50, "src": sig_png, "rot": 315},
        ]}),
        ("sign", {"files": [F(a)], "items": [{"page": 3, "type": "image", "x": 380, "y": 700, "w": 150, "h": 50, "src": sig_png, "rot": -15},
                                             {"page": 3, "type": "text", "x": 380, "y": 760, "text": "07.12.2026", "size": 13, "rot": 45}]}),
        ("redact", {"files": [F(a)], "terms": ["brown fox"], "areas": [{"page": 0, "x": 55, "y": 270, "w": 420, "h": 280}]}),
        ("compare", {"files": [F(a), F(b)]}),
        ("ocr", {"files": [F(s)], "langs": ["eng", "rus"]}),
        ("pdf_to_pdfa", {"files": [F(a)]}),
        ("pdf_to_jpg", {"files": [F(a)], "dpi": 100}),
        ("pdf_to_jpg", {"files": [F(a)], "mode": "extract", "format": "png"}),
        ("jpg_to_pdf", {"files": [F(scan_png), F(sig_png)], "page_size": "a4", "margin": "small"}),
        ("scan_to_pdf", {"files": [F(scan_png)], "enhance": "bw", "ocr": True, "langs": ["eng", "rus"]}),
        ("pdf_to_excel", {"files": [F(a)]}),
        ("pdf_to_ppt", {"files": [F(a)]}),
        ("pdf_to_word", {"files": [F(a)]}),
        ("html_to_pdf", {"files": [F(html)]}),
        ("word_to_pdf", {"files": [F(office("doc.docx"))]}),
        ("excel_to_pdf", {"files": [F(office("book.xlsx"))]}),
        ("ppt_to_pdf", {"files": [F(office("deck.pptx"))]}),
    ]


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    a, b, s, scan_png, html = make_samples()
    only = set(sys.argv[1:])
    ok = fail = 0
    for tool, params in cases(a, b, s, scan_png, html):
        if only and tool not in only:
            continue
        params["out_dir"] = OUT
        t0 = time.time()
        try:
            res = engine.run(tool, params, Progress())
            files = res.get("files", [])
            sizes = [os.path.getsize(f) for f in files if os.path.isfile(f)]
            extra = {k: v for k, v in res.items() if k in ("note", "args", "stats")}
            print("OK   %-13s %5.1fs  %d file(s) %s %s" % (tool, time.time() - t0, len(files),
                  [os.path.basename(f) for f in files[:3]], json.dumps(extra, ensure_ascii=False)[:160]))
            ok += 1
        except UserError as e:
            print("USER %-13s %s %s" % (tool, e.key, e.args))
            fail += 1
        except Exception:
            print("FAIL %-13s" % tool)
            traceback.print_exc()
            fail += 1
    print("\n%d ok, %d failed" % (ok, fail))


if __name__ == "__main__":
    main()
