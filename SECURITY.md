# Security Policy

## Supported versions

Security fixes are best-effort on the `main` branch of https://gitee.com/huazesec/paddle-ocr.

## Reporting

If you discover a security issue, please **do not** open a public issue with exploit details.

Contact the maintainer via Gitee private message or issue with title `[Security]` and minimal reproduction.

## Sensitive data

- Do not commit `paddleocr.local.yaml`, `data/`, databases, uploaded images, or API keys.
- OCR results may contain PII; handle exports and logs responsibly on your machine.

## Dependencies

Keep PaddleOCR, PySide6, and python-docx updated from official sources (`pip`).
