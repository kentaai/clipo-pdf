@echo off
rem Builds dist\ClipoPDF (the app), dist\ClipoPDF-Setup.exe (installer) and dist\ClipoPDF-portable.zip
setlocal
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe
if not exist %PY% (
  echo Create the virtual environment first:  py -3.13 -m venv .venv  and  .venv\Scripts\pip install -r requirements.txt
  exit /b 1
)
%PY% build\make_icon.py || exit /b 1
%PY% -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyi build\clipopdf.spec || exit /b 1
%PY% -c "import shutil; shutil.make_archive(r'build\app', 'zip', r'dist\ClipoPDF')" || exit /b 1
%PY% -c "import shutil; shutil.make_archive(r'dist\ClipoPDF-portable', 'zip', r'dist', 'ClipoPDF')" || exit /b 1
copy /y LICENSE build\LICENSE.txt >nul
type THIRD-PARTY-NOTICES.md >> build\LICENSE.txt

set FW=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319
set REFS=/r:"%FW%\WPF\PresentationFramework.dll" /r:"%FW%\WPF\PresentationCore.dll" /r:"%FW%\WPF\WindowsBase.dll" /r:"%FW%\System.Xaml.dll" /r:System.Xml.dll /r:System.Core.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll
set CSC="%FW%\csc.exe" /nologo /target:winexe /optimize+ /codepage:65001 /win32manifest:installer\setup.manifest /win32icon:build\icon.ico
set RES=/resource:build\LICENSE.txt,LICENSE.txt /resource:build\icon.ico,icon.ico /resource:build\icon.png,icon.png

rem small uninstaller (no payload) first, then the installer that carries the app and the uninstaller
%CSC% /out:build\uninstall.exe %REFS% %RES% installer\Setup.cs || exit /b 1
%CSC% /out:dist\ClipoPDF-Setup.exe %REFS% %RES% /resource:build\app.zip,app.zip /resource:build\uninstall.exe,uninstall.exe installer\Setup.cs || exit /b 1
echo Done: dist\ClipoPDF-Setup.exe and dist\ClipoPDF-portable.zip
