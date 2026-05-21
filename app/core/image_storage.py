"""Persist uploaded images under data/uploads."""

from __future__ import annotations

import hashlib
import shutil
import uuid
from pathlib import Path

from app.core.paths import get_uploads_dir

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


def is_supported_image(path: Path) -> bool:
    return path.suffix.lower() in _IMAGE_SUFFIXES


def save_uploaded_image(source: str | Path) -> tuple[str, str, int, str]:
    """
    Copy image into data/uploads.

    Returns (uuid, stored_path, file_size, file_hash_prefix).
    """
    src = Path(source).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"文件不存在: {src}")
    if not is_supported_image(src):
        raise ValueError(f"不支持的图片格式: {src.suffix}")

    uploads_dir = get_uploads_dir()
    task_uuid = str(uuid.uuid4())
    dest = uploads_dir / f"{task_uuid}{src.suffix.lower()}"
    shutil.copy2(src, dest)

    data = dest.read_bytes()
    file_hash = hashlib.sha256(data).hexdigest()[:16]
    return task_uuid, str(dest), len(data), file_hash
