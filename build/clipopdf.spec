# PyInstaller spec for Clipo PDF (one-folder build). Run: build.bat
import os

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
APP = os.path.join(ROOT, "app")
SITE = os.path.join(ROOT, ".venv", "Lib", "site-packages")

binaries = []
libs = os.path.join(SITE, "tesserocr.libs")
if os.path.isdir(libs):
    binaries += [(os.path.join(libs, f), "tesserocr.libs") for f in os.listdir(libs)]

datas = [(os.path.join(APP, "ui"), "ui"), (os.path.join(APP, "tessdata"), "tessdata"),
         (os.path.join(ROOT, "LICENSE"), "."), (os.path.join(ROOT, "THIRD-PARTY-NOTICES.md"), ".")]
datas += collect_data_files("pyhanko") + collect_data_files("pyhanko_certvalidator") + collect_data_files("reportlab")

hidden = collect_submodules("pyhanko") + collect_submodules("engine") + [
    "webview.platforms.winforms", "webview.platforms.edgechromium", "clr", "win32com.client", "pythoncom",
    "pywintypes", "tesserocr", "pdfplumber", "docx", "pptx", "openpyxl", "PIL.ImageCms"]

a = Analysis([os.path.join(APP, "main.py")], pathex=[APP], binaries=binaries, datas=datas, hiddenimports=hidden,
             excludes=["tkinter", "matplotlib", "IPython", "pytest"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ClipoPDF", icon=os.path.join(SPECPATH, "icon.ico"),
          console=False, version=os.path.join(SPECPATH, "version.txt"), upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="ClipoPDF", upx=False)
