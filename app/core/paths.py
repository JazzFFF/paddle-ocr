"""Application path resolution."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def get_app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # app/core/paths.py -> repo root
    return Path(__file__).resolve().parents[2]


def get_config_path() -> Path:
    return get_app_root() / "paddleocr.local.yaml"


def get_data_dir() -> Path:
    path = get_app_root() / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_uploads_dir() -> Path:
    path = get_data_dir() / "uploads"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_thumbs_dir() -> Path:
    path = get_data_dir() / "thumbs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_db_path() -> Path:
    return get_data_dir() / "app.db"


def get_logs_dir() -> Path:
    path = get_app_root() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_log_file() -> Path:
    return get_logs_dir() / "app.log"


def resolve_output_dir(relative_or_absolute: str) -> Path:
    base = get_app_root()
    path = Path(relative_or_absolute).expanduser()
    if not path.is_absolute():
        path = (base / path).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path
