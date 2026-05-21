# Copyright (c) 2025 PaddlePaddle Authors. All Rights Reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Load paddleocr.local.yaml and apply PaddleX runtime settings before import."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import yaml

_CONFIG_FILENAME = "paddleocr.local.yaml"
_loaded: dict[str, Any] | None = None
_config_path: Path | None = None


def _executable_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path.cwd()


def find_config_path(explicit: str | Path | None = None) -> Path | None:
    """Resolve config file path (first existing file wins)."""
    if explicit is not None:
        path = Path(explicit).expanduser()
        return path.resolve() if path.is_file() else None

    candidates: list[Path] = [
        Path.cwd() / _CONFIG_FILENAME,
        _executable_dir() / _CONFIG_FILENAME,
    ]
    cur = Path.cwd().resolve()
    for _ in range(6):
        candidates.append(cur / _CONFIG_FILENAME)
        if cur.parent == cur:
            break
        cur = cur.parent

    seen: set[Path] = set()
    for path in candidates:
        path = path.resolve()
        if path in seen:
            continue
        seen.add(path)
        if path.is_file():
            return path
    return None


def load_local_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load YAML config; returns empty dict if file is missing."""
    global _loaded, _config_path

    path = find_config_path(config_path)
    if path is None:
        _loaded = {}
        _config_path = None
        return _loaded

    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    if not isinstance(data, dict):
        raise ValueError(f"Invalid config root in {path}: expected mapping")

    _loaded = data
    _config_path = path
    return _loaded


def get_config() -> dict[str, Any]:
    if _loaded is None:
        load_local_config()
    return _loaded or {}


def get_config_path() -> Path | None:
    if _loaded is None:
        load_local_config()
    return _config_path


def _resolve_path(value: str, base_dir: Path) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = (base_dir / path).resolve()
    return path


def apply_local_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """
    Apply paddlex.* settings from config.

    Must be called before ``import paddlex`` (handled in paddleocr __init__ / __main__).
    """
    cfg = load_local_config(config_path)
    if not cfg:
        return cfg

    base_dir = get_config_path().parent if get_config_path() else Path.cwd()
    paddlex_cfg = cfg.get("paddlex") or {}
    if not isinstance(paddlex_cfg, dict):
        raise ValueError("'paddlex' section must be a mapping")

    cache_home = paddlex_cfg.get("cache_home")
    if cache_home:
        os.environ["PADDLE_PDX_CACHE_HOME"] = str(_resolve_path(str(cache_home), base_dir))

    if paddlex_cfg.get("disable_model_source_check"):
        os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"

    model_source = paddlex_cfg.get("model_source")
    if model_source:
        os.environ["PADDLE_PDX_MODEL_SOURCE"] = str(model_source)

    cpu_threads = paddlex_cfg.get("cpu_num_threads")
    if cpu_threads is not None:
        os.environ["PADDLE_PDX_CPU_NUM_THREADS"] = str(int(cpu_threads))

    return cfg


def get_section(name: str) -> dict[str, Any]:
    section = get_config().get(name) or {}
    if not isinstance(section, dict):
        raise ValueError(f"'{name}' section must be a mapping")
    return section


def get_ocr_defaults() -> dict[str, Any]:
    """OCR-related defaults from config (for scripts / wrappers)."""
    return dict(get_section("ocr"))
