# Agent Guide — PaddleOCR Desktop

This repository extends [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) with a PySide6 desktop app under `app/`.

## Quick context

| Item | Value |
|------|--------|
| Language | Python 3.8–3.12 |
| UI | PySide6 |
| DB | SQLite in `data/app.db` (gitignored) |
| Config | `paddleocr.local.yaml` (gitignored), template: `paddleocr.local.yaml.example` |
| Run desktop | `python -m app.main` or `run_desktop.bat` |

## Important paths

- `app/ui/main_window.py` — main window, export, delete lines
- `app/core/ocr_service.py` — PaddleOCR wrapper
- `app/core/result_export.py` — CSV/PDF/DOC/MD export (`layout` vs `list` mode)
- `app/core/amount_parser.py` — amount extraction for stats dialog
- `app/workers/task_queue.py` — serial OCR queue
- `docs/desktop_app/` — product specs (Chinese)

## Conventions

- Layout view and list view maintain **separate** checkbox state.
- Never commit `paddleocr.local.yaml`, `data/`, model weights, or user uploads.
- Prefer `paddleocr.local.yaml` over environment variables for local paths.

## User-facing docs

- `readme/README_desktop_cn.md`
- `readme/README_desktop_en.md`
- `llms.txt`
