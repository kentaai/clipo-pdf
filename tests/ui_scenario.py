"""Drives the real UI through its JavaScript API and saves screenshots of every step.
Usage: .venv\\Scripts\\python tests\\ui_scenario.py <out_dir> [lang] [step ...]"""
import ctypes
import json
import os
import sys
import threading
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
ctypes.windll.shcore.SetProcessDpiAwareness(2)

import webview  # noqa: E402
from PIL import ImageGrab  # noqa: E402

import main as appmain  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "tests", "work", "ui")
LANG = sys.argv[2] if len(sys.argv) > 2 else "en"
ONLY = set(sys.argv[3:])
W = os.path.join(ROOT, "tests", "work")
A, B, S = [os.path.join(W, n) for n in ("sample.pdf", "sample_v2.pdf", "scanned.pdf")]
os.makedirs(OUT, exist_ok=True)


class R(ctypes.Structure):
    _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]


def main():
    api = appmain.Api()
    api._settings.update({"lang": LANG, "out_mode": "folder", "out_dir": os.path.join(W, "ui_out"), "open_after": False})
    ww, wh = int(os.environ.get("UI_W", 1280)), int(os.environ.get("UI_H", 820))
    win = webview.create_window("Clipo PDF", os.path.join(ROOT, "app", "ui", "index.html"), js_api=api, width=ww, height=wh,
                                background_color="#16151D", x=10, y=10)
    api._window = win

    def js(code):
        return win.evaluate_js(code)

    def shot(name):
        time.sleep(0.6)
        hwnd = win.native.Handle.ToInt32()
        r = R()
        ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r))
        ImageGrab.grab(bbox=(r.l, r.t, r.r, r.b), all_screens=True).save(os.path.join(OUT, name + ".png"))
        print("shot", name, flush=True)

    def wait(expr, timeout=120):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if js(expr):
                    return True
            except Exception:
                pass
            time.sleep(0.4)
        print("TIMEOUT waiting for", expr, flush=True)
        return False

    def open_tool(tid, files=None):
        js("App.closeModal(); App.openTool(%s, %s)" % (json.dumps(tid), json.dumps(files) if files else "null"))
        if files:
            wait("App.files.length >= 1 && !document.querySelector('.drop .spinner')", 30)
        time.sleep(1.2)

    def run_and_wait(name):
        js("App.run()")
        time.sleep(0.8)
        wait("App.job === null", 300)
        err = js("document.querySelector('#toast.err:not(.hidden)') ? document.querySelector('#toast').textContent : ''")
        if err:
            print("ERROR in", name, ":", err, flush=True)
        shot(name)

    steps = []

    def step(fn):
        steps.append(fn)
        return fn

    @step
    def home():
        shot("01_home")

    @step
    def merge():
        open_tool("merge", [A, B])
        shot("02_merge")
        run_and_wait("03_merge_done")

    @step
    def split():
        open_tool("split", [A])
        js("App.opts.ranges='1-2, 3-4'; Opts.rerender()")
        shot("04_split")

    @step
    def organize():
        open_tool("organize", [A, B])
        shot("05_organize")
        run_and_wait("05b_organize_done")

    @step
    def compress():
        open_tool("compress", [A])
        shot("06_compress")
        run_and_wait("07_compress_done")

    @step
    def edit():
        open_tool("edit", [A])
        time.sleep(1.5)
        js("""Items.add({type:'text',page:0,x:72,y:618,text:'APPROVED',size:34,color:'#D0021B',font:'Arial',bold:true,w:0,h:42});
              Items.add({type:'rect',page:0,x:58,y:606,w:212,h:58,stroke:'#D0021B',width:3});
              Items.add({type:'arrow',page:0,x1:330,y1:690,x2:280,y2:648,stroke:'#1F4FD8',width:3});
              Items.add({type:'text',page:0,x:336,y:684,text:'Checked 28.11',size:16,color:'#1F4FD8',font:'Arial',w:0,h:20});
              Items.add({type:'highlight',page:0,x:58,y:143,w:330,h:15,color:'#FFE14D',opacity:0.45});
              Items.add({type:'ellipse',page:0,x:420,y:600,w:110,h:70,stroke:'#00A86B',width:3});
              Items.add({type:'pen',page:0,points:[[80,740],[110,722],[140,748],[175,716],[210,744],[250,720],[300,738]],stroke:'#8B5CF6',width:3});
              Items.sel=null; WS.editor.ed.paint(); App.renderSide();""")
        shot("08_edit")
        run_and_wait("09_edit_done")

    @step
    def sign():
        open_tool("sign", [A])
        time.sleep(1.5)
        js("""(()=>{const cv=document.createElement('canvas');cv.width=900;cv.height=260;const c=cv.getContext('2d');
              c.font="120px 'Segoe Script'";c.fillStyle='#1F3FBF';c.textBaseline='middle';c.fillText('Kentaai',30,130);
              const url=trimCanvas(cv);const im=new Image();im.onload=()=>{const w=170,h=w*im.height/im.width;
              Items.add({type:'image',page:0,x:360,y:650,w,h,src:url});
              Items.add({type:'text',page:0,x:372,y:712,text:'28.11.2026',size:11,color:'#111111',font:'Arial',w:0,h:14});
              Items.sel=null;WS.sign.ed.paint();App.renderSide();};im.src=url;})()""")
        time.sleep(1)
        shot("10_sign")
        run_and_wait("10b_sign_done")

    @step
    def rotate():
        # real mouse drags on the rotation and corner handles of placed items
        u32 = ctypes.windll.user32
        hwnd = win.native.Handle.ToInt32()

        def at(sel, dx=0.5, dy=0.5):
            r = json.loads(js("JSON.stringify((()=>{const b=document.querySelector(%s).getBoundingClientRect();"
                              "return [b.left+b.width*%f, b.top+b.height*%f, devicePixelRatio]})())" % (json.dumps(sel), dx, dy)))
            pt = R()
            u32.ClientToScreen(hwnd, ctypes.byref(pt))
            return int(pt.l + r[0] * r[2]), int(pt.t + r[1] * r[2])

        def drag(a, b, name=None):
            u32.SetCursorPos(*a)
            u32.mouse_event(2, 0, 0, 0, 0)
            for k in range(1, 13):
                u32.SetCursorPos(a[0] + (b[0] - a[0]) * k // 12, a[1] + (b[1] - a[1]) * k // 12)
                time.sleep(0.03)
            if name:
                shot(name)
            u32.mouse_event(4, 0, 0, 0, 0)
            time.sleep(0.3)

        open_tool("sign", [A])
        time.sleep(1.5)
        js("""(()=>{const cv=document.createElement('canvas');cv.width=900;cv.height=260;const c=cv.getContext('2d');
              c.font="120px 'Segoe Script'";c.fillStyle='#1F3FBF';c.textBaseline='middle';c.fillText('Kentaai',30,130);
              const url=trimCanvas(cv);const im=new Image();im.onload=()=>{const w=170,h=w*im.height/im.width;
              const t=Items.add({type:'text',page:0,x:120,y:520,text:'07.12.2026',size:16,color:'#111111',font:'Arial',w:0,h:20});
              const s=Items.add({type:'image',page:0,x:300,y:380,w,h,src:url});
              window._rt=[s.id,t.id];WS.sign.ed.paint();App.renderSide();};im.src=url;})()""")
        time.sleep(1)
        shot("r01_selected")
        sig, txt = json.loads(js("JSON.stringify(window._rt)"))
        h = at('.vitem[data-id="%s"] .h.rot' % sig)
        c = at('.vitem[data-id="%s"]' % sig)
        # handle is straight below the centre; moving it to the right-hand side turns the item by about -90°+...
        drag(h, (c[0] + (h[1] - c[1]), c[1] + (h[1] - c[1]) // 3), "r02_turning")
        print("sig rot:", js("Items.get(%s).rot" % json.dumps(sig)), flush=True)
        shot("r03_turned")
        se = at('.vitem[data-id="%s"] .h.se' % sig)
        drag(se, (se[0] + 40, se[1] + 40))
        print("sig after resize:", js("JSON.stringify((({x,y,w,h,rot})=>({x,y,w,h,rot}))(Items.get(%s)))" % json.dumps(sig)), flush=True)
        js("Items.sel=%s; WS.sign.ed.paint(); App.renderSide()" % json.dumps(txt))
        time.sleep(0.3)
        js("document.querySelector('#rright').click()")
        js("document.querySelector('#rdeg').value='45'; document.querySelector('#rdeg').dispatchEvent(new Event('change'))")
        drag(at('.vitem[data-id="%s"] .h.se' % txt), tuple(v + 25 for v in at('.vitem[data-id="%s"] .h.se' % txt)))
        print("text:", js("JSON.stringify((({x,y,size,rot})=>({x,y,size,rot}))(Items.get(%s)))" % json.dumps(txt)), flush=True)
        shot("r04_text")
        run_and_wait("r05_done")

    @step
    def sigpad():
        js("SigPad.open('sig')")
        time.sleep(1)
        js("""(()=>{const cv=document.querySelector('.sig-pad');const ctx=cv.getContext('2d');ctx.strokeStyle='#111';ctx.lineWidth=6;ctx.lineCap='round';
              ctx.beginPath();ctx.moveTo(80,260);ctx.bezierCurveTo(200,40,260,330,380,160);ctx.bezierCurveTo(470,40,560,320,700,170);ctx.lineTo(900,150);ctx.stroke();})()""")
        shot("11_sigpad")
        js("App.closeModal()")

    @step
    def crop():
        open_tool("crop", [A])
        time.sleep(1.5)
        shot("12_crop")

    @step
    def redact():
        open_tool("redact", [A])
        time.sleep(1.5)
        js("WS.redact.terms=['brown fox']; WS.redact.areas=[{page:0,x:60,y:300,w:400,h:260}]; WS.redact.search()")
        time.sleep(1.5)
        shot("13_redact")
        run_and_wait("13b_redact_done")

    @step
    def compare():
        js("App.closeModal(); App.openTool('compare')")
        time.sleep(1)
        js("WS.compare.set(0, %s); WS.compare.set(1, %s)" % (json.dumps(A), json.dumps(B)))
        time.sleep(2.5)
        shot("14_compare")
        run_and_wait("15_compare_done")

    @step
    def watermark():
        open_tool("watermark", [A])
        js("App.opts.text='CONFIDENTIAL'; Opts.rerender()")
        wait("document.querySelector('#pv') && document.querySelector('#pv').src.length > 100", 30)
        shot("16_watermark")
        run_and_wait("16b_watermark_done")

    @step
    def page_numbers():
        open_tool("page_numbers", [A])
        js("App.opts.template='num_page_n_of_total'; Opts.rerender()")
        shot("17_numbers")
        run_and_wait("17b_numbers_done")

    @step
    def ocr():
        open_tool("ocr", [S])
        shot("18_ocr")
        run_and_wait("19_ocr_done")

    @step
    def to_word():
        open_tool("pdf_to_word", [A])
        run_and_wait("20_word_done")

    @step
    def jpg():
        open_tool("jpg_to_pdf", [os.path.join(W, "scan.png"), os.path.join(W, "sig.png")])
        shot("21_jpg")

    @step
    def protect():
        open_tool("protect", [A])
        js("App.opts.password='123'; App.opts.password2='123'; Opts.rerender()")
        run_and_wait("22_protect_done")

    @step
    def html():
        js("App.closeModal(); App.openTool('html_to_pdf')")
        time.sleep(1)
        js("WS.html.url='%s'; App.renderWork()" % ("file:///" + os.path.join(W, "page.html").replace("\\", "/")))
        shot("23_html")

    @step
    def scan():
        js("App.closeModal(); App.openTool('scan_to_pdf')")
        time.sleep(1)
        shot("24_scan")

    @step
    def settings():
        js("App.home(); App.settings()")
        time.sleep(1)
        shot("25_settings")
        js("App.closeModal()")

    @step
    def light():
        js("App.s.light=true; App.s.hue=178; App.s.sat=0.7; App.applyTheme(); App.home()")
        shot("26_home_light")
        open_tool("organize", [A])
        shot("27_organize_light")
        js("App.s.light=false; App.s.hue=246; App.s.sat=0.58; App.applyTheme(); App.home()")

    def scenario():
        try:
            wait("window.App && App.env", 40)
            time.sleep(1.5)
            for fn in steps:
                if ONLY and fn.__name__ not in ONLY:
                    continue
                try:
                    fn()
                except Exception:
                    traceback.print_exc()
        finally:
            print("SCENARIO DONE", flush=True)
            win.destroy()

    def started(w):
        threading.Thread(target=scenario, daemon=True).start()

    webview.start(started, win, private_mode=True, storage_path=os.path.join(W, "wv"))


if __name__ == "__main__":
    main()
