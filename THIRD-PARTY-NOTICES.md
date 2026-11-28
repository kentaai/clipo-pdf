# Third-party components

Clipo PDF is MIT-licensed. The distributed program bundles the following open-source components, each under its own license:

| Component | License | Used for |
|---|---|---|
| [Python](https://www.python.org/) | PSF License | runtime |
| [pypdf](https://github.com/py-pdf/pypdf) | BSD-3-Clause | reading and writing PDF pages |
| [pikepdf](https://github.com/pikepdf/pikepdf) / [qpdf](https://github.com/qpdf/qpdf) | MPL-2.0 / Apache-2.0 | compression, repair, encryption, PDF/A |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) / [PDFium](https://pdfium.googlesource.com/pdfium/) | Apache-2.0 or BSD-3-Clause / BSD-3-Clause | rendering, text search |
| [Pillow](https://python-pillow.org/) | MIT-CMU | images |
| [ReportLab](https://www.reportlab.com/opensource/) | BSD-3-Clause | page numbers, watermarks, editor output |
| [pdfplumber](https://github.com/jsvine/pdfplumber) / [pdfminer.six](https://github.com/pdfminer/pdfminer.six) | MIT | table extraction |
| [python-docx](https://github.com/python-openxml/python-docx), [python-pptx](https://github.com/scanny/python-pptx) | MIT | Word and PowerPoint output |
| [openpyxl](https://foss.heptapod.net/openpyxl/openpyxl) | MIT | Excel output |
| [pyHanko](https://github.com/MatthiasValvekens/pyHanko) | MIT | digital signatures |
| [cryptography](https://github.com/pyca/cryptography) | Apache-2.0 or BSD-3-Clause | encryption |
| [tesserocr](https://github.com/sirfz/tesserocr) / [Tesseract](https://github.com/tesseract-ocr/tesseract) / [Leptonica](http://leptonica.org/) | MIT / Apache-2.0 / BSD-2-Clause | OCR |
| [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) (eng, rus, kaz, chi_sim, osd) | Apache-2.0 | OCR language models |
| [pywebview](https://github.com/r0x0r/pywebview) / [pythonnet](https://github.com/pythonnet/pythonnet) | BSD-3-Clause / MIT | application window |
| [pywin32](https://github.com/mhammond/pywin32) | PSF | Microsoft Office automation, scanner (WIA) |
| [PyInstaller](https://pyinstaller.org/) bootloader | GPL-2.0 with bootloader exception | packaging |

Microsoft Office, Microsoft Edge / WebView2, Windows fonts and Windows Image Acquisition are parts of Windows or separate products; they are used when present and are not distributed with Clipo PDF.
