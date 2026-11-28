<div align="center">

<img src="build/icon.png" width="96" alt="Clipo PDF icon">

# Clipo PDF

**Every PDF tool on your own computer — free, offline and private.**

Merge, split, compress, convert, edit, sign, protect, OCR and more. No uploads, no file-size limits, no account.
English · Русский · 中文

<img src="docs/home.png" width="860" alt="Clipo PDF — all tools">

</div>

## Why

Online PDF services upload your documents to someone else's server and limit how much you can do for free.
Clipo PDF does the same jobs locally: your contracts, IDs and invoices never leave your PC, and there are no daily limits.

## Tools

| Organize | Optimize | Convert to PDF | Convert from PDF | Edit & review | Sign & security |
|---|---|---|---|---|---|
| Merge PDF | Compress PDF | Images to PDF | PDF to images | Edit PDF | Sign PDF |
| Split PDF | Repair PDF | Word to PDF | PDF to Word | Page numbers | Protect PDF |
| Remove pages | OCR PDF | PowerPoint to PDF | PDF to PowerPoint | Watermark | Unlock PDF |
| Extract pages | | Excel to PDF | PDF to Excel | Crop PDF | Redact PDF |
| Organize PDF | | HTML to PDF | PDF to PDF/A | Compare PDF | |
| Rotate PDF | | Scan to PDF | | | |

Highlights:

- **Edit PDF**: add text, images, rectangles, ellipses, lines, arrows, freehand drawing, highlights and white-out, then copy any item to every page.
- **Sign PDF**: draw, type or upload a signature and keep a small library of saved ones. Add initials, dates and stamps. Optionally sign with a `.p12`/`.pfx` certificate (PAdES).
- **Redact PDF**: mark areas or search for words. Redacted pages are rebuilt as images, so the hidden text is really gone.
- **OCR**: makes scans searchable in English, Russian, Kazakh and Chinese, and keeps the original page images untouched.
- **Organize**: drag pages between several documents, rotate, delete and insert blank pages.
- **Compare**: shows a word-by-word diff and gives you two highlighted copies.
- **PDF to PowerPoint**: slides keep the page look, and the text stays editable.
- **Scan to PDF**: scan from any WIA scanner, or clean up phone photos of documents.
- **Watermark and page numbers** come with a live preview that updates while you change the settings.
- Every result screen offers “Continue with…”, so you can chain tools: compress → protect → sign.
- Color themes: pick any color on a color wheel, in light or dark mode.

<div align="center">
<img src="docs/edit.png" width="430" alt="Edit PDF">
<img src="docs/organize.png" width="430" alt="Organize PDF">
<img src="docs/sign.png" width="430" alt="Sign PDF">
<img src="docs/watermark.png" width="430" alt="Watermark with live preview">
<img src="docs/compare.png" width="430" alt="Compare PDF">
</div>

## Install

Download **ClipoPDF-Setup.exe** from [Releases](../../releases) and run it. No admin rights are needed: it installs to `%LOCALAPPDATA%\Programs\Clipo PDF`, adds Start menu and desktop shortcuts, and adds **Open in Clipo PDF** to the right-click menu of PDF, Office and image files. To uninstall, use Settings → Apps.

Prefer a portable app? Download **ClipoPDF-portable.zip**, unpack it anywhere and run `ClipoPDF.exe`.

> The executables are not code-signed, so Windows SmartScreen may warn you. Click **More info → Run anyway**.

**Requirements:** Windows 10 or 11 (64-bit) with the Microsoft Edge WebView2 runtime, which is built into Windows 11 and installed with Edge on Windows 10.
Word / Excel / PowerPoint → PDF needs Microsoft Office or LibreOffice. PDF → Word gives the best layout when Microsoft Word is installed and falls back to plain text without it. HTML → PDF uses Microsoft Edge or Google Chrome.

## Build from source

```bat
py -3.13 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
build.bat
```

The output is `dist\ClipoPDF\` (the app), `dist\ClipoPDF-Setup.exe` (the installer, built with the C# compiler that ships with Windows) and `dist\ClipoPDF-portable.zip`.

Run it without building: `.venv\Scripts\python app\main.py`. Engine self-test: `.venv\Scripts\python tests\run_engine_tests.py`.

## How it works

- `app/engine/` — the PDF engine in Python (pypdf, pikepdf/qpdf, PDFium, ReportLab, pdfplumber, Tesseract, pyHanko).
- `app/ui/` — the interface (HTML/CSS/JS) shown in a native window through WebView2 (pywebview).
- `installer/` — the setup wizard (C#/WPF).

Settings and saved signatures are kept in `%APPDATA%\Clipo PDF`. Results go to `Documents\Clipo PDF`, or next to the original if you choose that in Settings.

## License

[MIT](LICENSE). Third-party components and their licenses are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
