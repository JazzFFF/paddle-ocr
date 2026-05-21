"""Apply paddleocr.local.yaml (for standalone scripts). Prefer: import paddleocr after this."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from paddleocr._utils.local_config import apply_local_config, get_config_path

apply_local_config()

if __name__ == "__main__":
    path = get_config_path()
    print(f"Loaded config: {path or '(none)'}")
