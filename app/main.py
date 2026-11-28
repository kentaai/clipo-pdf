"""Clipo PDF — desktop window (WebView2) and the bridge between the HTML UI and the PDF engine."""
import ctypes
import json
import locale
import os
import subprocess
import sys
import threading
import traceback
import uuid

import webview
from webview.dom import DOMEventHandler

import engine
from engine import convert, redact, scan
from engine.common import (Cancelled, PDFIUM_LOCK, Progress, UserError, data_url, forget, human_size, needs_password,
                           normalized_writer, open_reader, page_count, page_sizes, render_page, temp_path, write_pdf)

APP_NAME = "Clipo PDF"
VERSION = "1.0.0"
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Clipo PDF")
SETTINGS = os.path.join(DATA_DIR, "settings.json")
SIGN_DIR = os.path.join(DATA_DIR, "signatures")
DEFAULT_OUT = os.path.join(os.path.expanduser("~"), "Documents", "Clipo PDF")

KINDS = {
    "pdf": (".pdf",),
    "image": (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".jfif"),
    "word": (".doc", ".docx", ".odt", ".rtf", ".txt", ".dot", ".dotx", ".docm"),
    "excel": (".xls", ".xlsx", ".xlsm", ".ods", ".csv"),
    "ppt": (".ppt", ".pptx", ".pps", ".ppsx", ".odp"),
    "html": (".html", ".htm", ".mht", ".mhtml", ".svg"),
    "cert": (".p12", ".pfx"),
}
FILTER_NAMES = {"pdf": "PDF", "image": "Images", "word": "Word", "excel": "Excel", "ppt": "PowerPoint",
                "html": "HTML", "cert": "Certificate"}


def kind_of(path):
    ext = os.path.splitext(path)[1].lower()
    for k, exts in KINDS.items():
        if ext in exts:
            return k
    return "other"


def detect_lang():
    try:
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        primary = lid & 0x3FF
        return {0x19: "ru", 0x04: "zh", 0x3F: "ru"}.get(primary, "en")  # Kazakh UI → Russian
    except Exception:
        loc = (locale.getdefaultlocale()[0] or "en").lower()
        return "ru" if loc.startswith(("ru", "kk")) else "zh" if loc.startswith("zh") else "en"


def load_settings():
    s = {"lang": None, "hue": 246, "sat": 0.58, "val": 1.0, "light": False, "out_mode": "folder",
         "out_dir": DEFAULT_OUT, "open_after": False}
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    if not s.get("lang"):
        s["lang"] = detect_lang()
    return s


def save_settings(s):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(SETTINGS, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)


class Api:
    def __init__(self):
        self._window = None
        self._jobs = {}
        self._settings = load_settings()

    # ───── events to the page ─────
    def _push(self, payload):
        try:
            self._window.evaluate_js("window.App && App.onEvent(%s)" % json.dumps(payload, ensure_ascii=False))
        except Exception:
            pass

    # ───── settings / environment ─────
    def init(self):
        office = convert.office_available()
        files = [os.path.abspath(a) for a in sys.argv[1:] if not a.startswith("--") and os.path.isfile(a)]
        return {"settings": self._settings, "version": VERSION, "office": office,
                "browser": bool(convert._browser()), "default_out": DEFAULT_OUT, "files": files}

    def save_settings(self, s):
        self._settings.update(s or {})
        save_settings(self._settings)
        if "light" in (s or {}):
            set_dark_titlebar(self._window, not self._settings.get("light"))
        return self._settings

    # ───── files ─────
    def pick_files(self, accept="pdf", multiple=True):
        kinds = accept if isinstance(accept, list) else [accept]
        exts = [e for k in kinds for e in KINDS.get(k, ())]
        label = " / ".join(FILTER_NAMES.get(k, k) for k in kinds)
        types = ("%s (%s)" % (label, ";".join("*" + e for e in exts)), "All files (*.*)")
        res = self._window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=bool(multiple), file_types=types)
        return list(res or [])

    def pick_folder(self, start=None):
        res = self._window.create_file_dialog(webview.FileDialog.FOLDER, directory=start or "")
        return res[0] if res else None

    def file_info(self, path, password=None):
        info = {"path": path, "name": os.path.basename(path), "kind": kind_of(path)}
        try:
            info["size"] = os.path.getsize(path)
            info["size_h"] = human_size(info["size"])
        except OSError:
            info["error"] = "err_missing"
            return info
        try:
            if info["kind"] == "pdf":
                if needs_password(path) and not password:
                    info["locked"] = True
                    return info
                info["pages"] = page_count(path, password)
                info["sizes"] = page_sizes(path, password)
                info["thumb"] = data_url(render_page(path, 0, width=240, password=password), quality=78)
            elif info["kind"] == "image":
                from PIL import Image, ImageOps
                im = ImageOps.exif_transpose(Image.open(path))
                info["dims"] = list(im.size)
                im.thumbnail((240, 320))
                info["thumb"] = data_url(im.convert("RGB"), quality=80)
        except UserError as e:
            info["error"] = e.key
            if e.key == "err_password":
                info["locked"] = True
        except Exception:
            info["error"] = "err_not_pdf"
        return info

    def thumbs(self, path, start=0, count=12, width=180, password=None):
        out = []
        try:
            n = page_count(path, password)
            for i in range(int(start), min(n, int(start) + int(count))):
                out.append({"i": i, "url": data_url(render_page(path, i, width=int(width), password=password), quality=74)})
        except UserError:
            pass
        return out

    def page_image(self, path, index, width=1000, password=None):
        return data_url(render_page(path, int(index), width=int(width), password=password), quality=86)

    def image_data(self, path, max_side=900):
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(path))
        im.thumbnail((max_side, max_side))
        has_alpha = im.mode in ("RGBA", "LA", "P")
        return data_url(im.convert("RGBA") if has_alpha else im.convert("RGB"), fmt="PNG" if has_alpha else "JPEG")

    def find_text(self, path, terms, password=None, match_case=False):
        tmp = None
        try:
            r = open_reader(path, password)
            src = path
            if any(p.get("/Rotate", 0) % 360 for p in r.pages) or r.is_encrypted:
                tmp = temp_path(".pdf")
                write_pdf(normalized_writer(r), tmp)
                src = tmp
            hits = redact.find_text(src, terms, match_case=match_case)
            return {str(k): v for k, v in hits.items()}
        except UserError as e:
            return {"error": e.key}
        finally:
            if tmp:
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    def open_path(self, path):
        try:
            os.startfile(path)
            return True
        except Exception:
            return False

    def reveal(self, path):
        try:
            if os.path.isdir(path):
                subprocess.Popen(["explorer.exe", path])
            else:
                subprocess.Popen('explorer.exe /select,"%s"' % path)
        except Exception:
            pass

    def default_out(self):
        return DEFAULT_OUT

    # ───── signatures library ─────
    def list_signatures(self):
        os.makedirs(SIGN_DIR, exist_ok=True)
        out = []
        for name in sorted(os.listdir(SIGN_DIR), reverse=True):
            if name.lower().endswith(".png"):
                with open(os.path.join(SIGN_DIR, name), "rb") as f:
                    import base64
                    out.append({"id": name, "url": "data:image/png;base64," + base64.b64encode(f.read()).decode()})
        return out[:12]

    def save_signature(self, dataurl):
        import base64
        import time
        os.makedirs(SIGN_DIR, exist_ok=True)
        name = "sig_%d.png" % int(time.time() * 1000)
        with open(os.path.join(SIGN_DIR, name), "wb") as f:
            f.write(base64.b64decode(dataurl.split(",", 1)[1]))
        return name

    def delete_signature(self, name):
        try:
            os.remove(os.path.join(SIGN_DIR, os.path.basename(name)))
        except OSError:
            pass

    # ───── scanner ─────
    def scan(self):
        try:
            path = scan.scan_page()
            if not path:
                return {"cancelled": True}
            return self.file_info(path)
        except UserError as e:
            return {"error": e.key, "args": e.args}

    # ───── jobs ─────
    def run(self, tool, params, jid=None):
        jid = jid or uuid.uuid4().hex[:10]
        prog = Progress(lambda fr, msg, args: self._push({"type": "progress", "job": jid, "value": fr, "msg": msg, "args": args}))
        self._jobs[jid] = prog
        params = dict(params or {})
        if not params.get("out_dir"):
            mode = self._settings.get("out_mode", "folder")
            params["out_dir"] = None if mode == "same" else (self._settings.get("out_dir") or DEFAULT_OUT)

        def work():
            try:
                res = engine.run(tool, params, prog)
                res["files_info"] = []
                for f in res.get("files", []):
                    try:
                        res["files_info"].append({"path": f, "name": os.path.basename(f), "size_h": human_size(os.path.getsize(f)),
                                                  "kind": kind_of(f)})
                    except OSError:
                        pass
                self._push({"type": "done", "job": jid, "result": res})
                if self._settings.get("open_after") and res.get("files"):
                    self.open_path(res["files"][0] if len(res["files"]) == 1 else res.get("folder") or os.path.dirname(res["files"][0]))
            except Cancelled:
                self._push({"type": "cancelled", "job": jid})
            except UserError as e:
                self._push({"type": "error", "job": jid, "key": e.key, "args": e.args})
            except Exception as e:
                traceback.print_exc()
                self._push({"type": "error", "job": jid, "key": "err_generic", "args": {"detail": str(e)[:300]}})
            finally:
                self._jobs.pop(jid, None)
                for f in params.get("files", []) or []:
                    forget(f.get("path", ""))

        threading.Thread(target=work, daemon=True).start()
        return jid

    def preview(self, tool, params, page=0, width=720):
        """Runs a quick tool (watermark, page numbers) into a temp folder and returns the first page as an image."""
        import shutil
        import tempfile
        tmp = tempfile.mkdtemp(prefix="clipopdf_pv_")
        try:
            params = dict(params or {})
            params["out_dir"] = tmp
            res = engine.run(tool, params, Progress())
            out = res["files"][0]
            url = data_url(render_page(out, int(page), width=int(width)), quality=84)
            forget(out)
            return {"url": url}
        except UserError as e:
            return {"error": e.key, "args": e.args}
        except Exception as e:
            return {"error": "err_generic", "args": {"detail": str(e)[:200]}}
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def cancel(self, jid):
        p = self._jobs.get(jid)
        if p:
            p.cancelled = True
        return True


def set_dark_titlebar(window, dark=True):
    try:
        hwnd = window.native.Handle.ToInt32()
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new / old builds)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
    except Exception:
        pass


def selftest(folder):
    """ClipoPDF.exe --selftest <folder>: runs the main engine tools inside the packaged app and writes selftest.json."""
    import json
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    from engine.stamp import font_for
    os.makedirs(folder, exist_ok=True)
    src = os.path.join(folder, "st_source.pdf")
    c = canvas.Canvas(src, pagesize=(595, 842))
    fn = font_for("Привет 你好")
    for i in range(3):
        c.setFont(fn, 14)
        c.drawString(60, 780, "Self-test page %d — Страница — 页 %d" % (i + 1, i + 1))
        c.showPage()
    img = Image.new("RGB", (1240, 1754), "white")
    ImageDraw.Draw(img).text((120, 200), "Scanned text for OCR 12345", fill="black",
                             font=ImageFont.truetype(os.path.join(os.environ["WINDIR"], "Fonts", "arial.ttf"), 48))
    c.drawImage(ImageReader(img), 0, 0, 595, 842)
    c.showPage()
    c.save()
    cases = [("compress", {}), ("watermark", {"text": "SELF TEST"}), ("page_numbers", {}), ("ocr", {"langs": ["eng", "rus"]}),
             ("pdf_to_jpg", {"dpi": 72}), ("pdf_to_excel", {}), ("pdf_to_ppt", {}), ("protect", {"password": "x"}),
             ("redact", {"terms": ["Self-test"]}), ("pdf_to_pdfa", {}), ("compare", {"files": [{"path": src}, {"path": src}]})]
    out = {}
    for tool, extra in cases:
        p = {"files": [{"path": src}], "out_dir": os.path.join(folder, "out")}
        p.update(extra)
        try:
            res = engine.run(tool, p, Progress())
            out[tool] = "ok %d file(s)" % len(res.get("files", []))
        except Exception as e:
            out[tool] = "FAIL %s: %s" % (type(e).__name__, getattr(e, "key", str(e))[:200])
    try:
        import tesserocr
        out["tesseract"] = tesserocr.tesseract_version().splitlines()[0]
    except Exception as e:
        out["tesseract"] = "FAIL " + str(e)
    with open(os.path.join(folder, "selftest.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


def main():
    if "--selftest" in sys.argv:
        i = sys.argv.index("--selftest")
        selftest(sys.argv[i + 1] if len(sys.argv) > i + 1 else os.path.join(DATA_DIR, "selftest"))
        return
    api = Api()
    light = api._settings.get("light")
    try:
        scr = webview.screens[0]
        w, h = int(min(1320, scr.width * 0.88)), int(min(880, scr.height * 0.86))
    except Exception:
        w, h = 1200, 780
    window = webview.create_window(APP_NAME, os.path.join(BASE, "ui", "index.html"), js_api=api,
                                   width=w, height=h, min_size=(900, 600),
                                   background_color="#F4F3F8" if light else "#16151D", text_select=False)
    api._window = window

    def on_drop(e):
        files = (e.get("dataTransfer") or {}).get("files") or []
        paths = [f.get("pywebviewFullPath") for f in files if f.get("pywebviewFullPath")]
        if paths:
            api._push({"type": "drop", "paths": paths})

    def started(win):
        set_dark_titlebar(win, not light)
        win.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, True)
        win.dom.document.events.drop += DOMEventHandler(on_drop, True, True)

    window.events.shown += lambda: set_dark_titlebar(window, not light)
    webview.start(started, window, debug="--debug" in sys.argv, private_mode=True,
                  storage_path=os.path.join(DATA_DIR, "webview"))


if __name__ == "__main__":
    main()
