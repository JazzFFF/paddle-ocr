# Contributing

Thank you for contributing to PaddleOCR Desktop.

## Getting started

1. Fork https://gitee.com/huazesec/paddle-ocr
2. Clone your fork and create a branch
3. Use Python 3.10+ and a virtual environment
4. Install: `pip install -e .` and `pip install -r requirements-desktop.txt`
5. Copy `paddleocr.local.yaml.example` → `paddleocr.local.yaml` (do not commit the latter)

## Pull requests

- Keep changes focused; match existing code style in `app/`
- Do not include `data/`, `logs/`, models, or local config files
- Update `readme/README_desktop_cn.md` / `README_desktop_en.md` if user-facing behavior changes
- Test desktop app: `python -m app.main`

## Issues

Please include OS, Python version, and steps to reproduce. Redact personal paths and images.

## License

By contributing, you agree that your contributions are licensed under the Apache License 2.0.
