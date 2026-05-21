# PaddleOCR Desktop (Open Source)

<p align="center">
  <strong>Offline OCR desktop app on PaddleOCR · batch queue · layout review · amount stats · multi-format export</strong>
</p>

<p align="center">
  <a href="./README_desktop_cn.md">简体中文</a> ·
  <a href="../docs/desktop_app/">Design docs</a> ·
  <a href="https://gitee.com/huazesec/paddle-ocr">Gitee Repository</a>
</p>

---

## Overview

**PaddleOCR Desktop** is a **fully open-source** desktop application built on [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) for Windows, Linux, and macOS. It helps you OCR screenshots, transfer records, invoices, and other images with layout-aware review and export.

| Attribute | Details |
|-----------|---------|
| **Language** | Python 3.8–3.12 |
| **GUI** | PySide6 (Qt6, LGPL) |
| **OCR Engine** | PaddleOCR / PaddleX (e.g. PP-OCRv4 mobile) |
| **Storage** | SQLite |
| **License** | Apache License 2.0 |
| **Repository** | https://gitee.com/huazesec/paddle-ocr |

## Features

- **Multi-image workflow**: upload many images, persist under `data/uploads/`, track task status
- **Async OCR queue**: serial processing without freezing the UI; run all / run selected / stop
- **Layout view**: display text by visual rows; checkbox per row for delete/export
- **List view**: per OCR text-box detail; **independent** checkboxes from layout view
- **Amount statistics**: extract amounts from transfer/invoice-like text; optional row selection; CSV export
- **Export**: CSV, PDF, Word (.docx), Markdown — layout mode (tab-separated rows) vs list mode (line detail); export checked rows only
- **History**: SQLite-backed records with search and delete
- **Local config**: auto-load `paddleocr.local.yaml`; ship `paddleocr.local.yaml.example` as template

## Tech Stack

- **Frontend**: PySide6 (`app/ui/`)
- **Application**: `app/core/`, `app/workers/`
- **Database**: SQLite (`app/db/`)
- **OCR**: PaddleOCR Python package (`paddleocr/`)
- **Models**: local `paddlex_models/` (not included in Git; download separately)

## Quick Start

### Requirements

- Python 3.8–3.12
- PaddleOCR dependencies (see upstream docs)

### Install

```bash
git clone https://gitee.com/huazesec/paddle-ocr.git
cd paddle-ocr

python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install -e .
pip install -r requirements-desktop.txt
```

### Configuration

```bash
cp paddleocr.local.yaml.example paddleocr.local.yaml
```

Edit `paddleocr.local.yaml` locally — **do not commit files with personal paths or secrets**.

### Models

Place inference models under `paddlex_models/official_models/`. See [paddlex_models/README.md](../paddlex_models/README.md).

### Run

```bash
# Windows
run_desktop.bat

# Linux / macOS
./scripts/run_desktop.sh

# Any platform
python -m app.main
```

## Project Layout (desktop)

| Path | Description |
|------|-------------|
| `app/` | Desktop application source |
| `docs/desktop_app/` | Product & architecture docs |
| `paddleocr.local.yaml.example` | Config template |
| `requirements-desktop.txt` | PySide6, python-docx, etc. |

**Ignored at runtime** (see `.gitignore`): `data/`, `logs/`, `output/`, `.venv/`, `paddleocr.local.yaml`, model weights.

## FAQ

**Slow OCR?** Use PP-OCRv4 mobile models and tune `text_det_limit_side_len` in local yaml.

**Word export fails?** `pip install python-docx`

**Layout vs list checkboxes differ?** By design; export uses the **active tab** only.

## Contributing

Issues and PRs are welcome. See [CONTRIBUTING.md](../CONTRIBUTING.md).

## License

Apache License 2.0 — see [LICENSE](../LICENSE).

## Keywords

PaddleOCR, desktop OCR, PySide6, Qt, Python OCR, offline OCR, invoice OCR, open source, Gitee, batch OCR, SQLite, amount extraction
