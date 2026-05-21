"""Merge paddleocr.local.yaml with SQLite app_settings overrides."""

from __future__ import annotations

from typing import Any

from paddleocr._utils.local_config import get_config, get_ocr_defaults, get_section

from .paths import get_app_root, get_config_path, resolve_output_dir


def get_paddlex_config() -> dict[str, Any]:
    return dict(get_section("paddlex"))


def get_merged_ocr_config(settings_getter=None) -> dict[str, Any]:
    """
    Effective OCR settings: yaml defaults, optional DB overrides via settings_getter(key)->str|None.
    """
    cfg = get_ocr_defaults()
    if settings_getter is None:
        return cfg

    overrides = {
        "device": "ocr.device",
        "save_path": "ocr.save_path",
    }
    for field, setting_key in overrides.items():
        value = settings_getter(setting_key)
        if value is not None and value != "":
            cfg[field] = value
    return cfg


def get_output_dir(settings_getter=None) -> str:
    cfg = get_merged_ocr_config(settings_getter)
    save_path = cfg.get("save_path", "./output")
    return str(resolve_output_dir(str(save_path)))


def build_paddleocr_kwargs(settings_getter=None) -> tuple[dict[str, Any], str]:
    cfg = get_merged_ocr_config(settings_getter)
    device = str(cfg.get("device", "cpu"))
    kwargs: dict[str, Any] = {
        "use_doc_orientation_classify": bool(
            cfg.get("use_doc_orientation_classify", False)
        ),
        "use_doc_unwarping": bool(cfg.get("use_doc_unwarping", False)),
        "use_textline_orientation": bool(
            cfg.get("use_textline_orientation", False)
        ),
    }
    for key in (
        "text_detection_model_name",
        "text_recognition_model_name",
        "text_detection_model_dir",
        "text_recognition_model_dir",
        "lang",
        "ocr_version",
        "text_det_limit_side_len",
        "text_det_limit_type",
        "text_det_thresh",
        "text_det_box_thresh",
    ):
        if cfg.get(key) is not None:
            kwargs[key] = cfg[key]
    return kwargs, device


def should_save_inference_artifacts(settings_getter=None) -> bool:
    cfg = get_merged_ocr_config(settings_getter)
    return bool(cfg.get("save_inference_artifacts", False))


def app_config_summary() -> str:
    root = get_app_root()
    cfg_path = get_config_path()
    loaded = "已加载" if cfg_path.is_file() else "未找到"
    paddlex = get_paddlex_config()
    cache = paddlex.get("cache_home", "~/.paddlex")
    return f"根目录: {root}\n配置: {cfg_path} ({loaded})\n模型缓存: {cache}"
