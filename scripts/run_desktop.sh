#!/usr/bin/env bash
# Launch PaddleOCR desktop GUI (reads paddleocr.local.yaml automatically).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -x "${PROJECT_ROOT}/.venv/bin/python" ]]; then
    PYTHON="${PROJECT_ROOT}/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON="python"
else
    echo "[错误] 未找到 Python，请先创建虚拟环境: python -m venv .venv" >&2
    exit 1
fi

cd "${PROJECT_ROOT}"
exec "${PYTHON}" -m app.main
