"""PaddleOCR wrapper for desktop app."""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config_bridge import (
    build_paddleocr_kwargs,
    get_output_dir,
    should_save_inference_artifacts,
)

logger = logging.getLogger(__name__)


@dataclass
class OcrLine:
    line_index: int
    text: str
    score: float | None
    box: list[list[float]] | None = None


@dataclass
class OcrResultData:
    source_path: str
    status: str
    task_id: int | None = None
    lines: list[OcrLine] = field(default_factory=list)
    full_text: str = ""
    layout_rows: list[list[OcrLine]] = field(default_factory=list)
    orphan_lines: list[OcrLine] = field(default_factory=list)
    layout_full_text: str = ""
    image_size: tuple[int, int] = (1, 1)
    avg_score: float | None = None
    device: str = "cpu"
    duration_ms: int = 0
    json_path: str | None = None
    image_path: str | None = None
    error_message: str | None = None

    def display_text(self) -> str:
        """Text for copy/export: layout-preserving when available."""
        if self.layout_full_text.strip():
            return self.layout_full_text
        return self.full_text


class OcrService:
    _instance: OcrService | None = None
    _predict_lock = threading.Lock()

    def __init__(self) -> None:
        self._ocr = None
        self._device = "cpu"
        self._settings_getter = None

    @classmethod
    def instance(cls) -> OcrService:
        if cls._instance is None:
            cls._instance = OcrService()
        return cls._instance

    def set_settings_getter(self, getter) -> None:
        self._settings_getter = getter

    @property
    def is_loaded(self) -> bool:
        return self._ocr is not None

    def ensure_loaded(self) -> None:
        if self._ocr is not None:
            return
        from paddleocr import PaddleOCR

        kwargs, device = build_paddleocr_kwargs(self._settings_getter)
        self._device = device
        logger.info("Loading PaddleOCR device=%s", device)
        self._ocr = PaddleOCR(device=device, **kwargs)
        logger.info("PaddleOCR ready")

    def predict(
        self, image_path: str | Path, *, task_id: int | None = None
    ) -> OcrResultData:
        with self._predict_lock:
            return self._predict_unlocked(image_path, task_id=task_id)

    def _predict_unlocked(
        self, image_path: str | Path, *, task_id: int | None = None
    ) -> OcrResultData:
        self.ensure_loaded()
        raw = str(image_path)
        is_url = raw.startswith("http://") or raw.startswith("https://")
        path = Path(image_path)
        if not is_url:
            path = path.resolve()
            if not path.is_file():
                return OcrResultData(
                    source_path=str(path),
                    status="failed",
                    error_message=f"文件不存在: {path}",
                    task_id=task_id,
                )

        started = time.perf_counter()
        try:
            output_dir = Path(get_output_dir(self._settings_getter))
            save_artifacts = should_save_inference_artifacts(self._settings_getter)
            last_res = None
            predict_input = raw if is_url else str(path)
            for res in self._ocr.predict(predict_input):
                last_res = res
                if save_artifacts:
                    res.save_to_json(str(output_dir))
                    res.save_to_img(str(output_dir))

            if last_res is None:
                return OcrResultData(
                    source_path=str(path),
                    status="failed",
                    error_message="未获得识别结果",
                    device=self._device,
                    task_id=task_id,
                )

            duration_ms = int((time.perf_counter() - started) * 1000)
            parse_path = path if not is_url else Path(str(last_res.get("input_path", raw)))
            return self._parse_result(
                parse_path, last_res, output_dir, duration_ms, task_id=task_id
            )
        except Exception as exc:
            logger.exception("OCR failed for %s", path)
            duration_ms = int((time.perf_counter() - started) * 1000)
            return OcrResultData(
                source_path=raw,
                status="failed",
                error_message=str(exc),
                device=self._device,
                duration_ms=duration_ms,
                task_id=task_id,
            )

    def _parse_result(
        self,
        path: Path,
        res: Any,
        output_dir: Path,
        duration_ms: int,
        *,
        task_id: int | None = None,
    ) -> OcrResultData:
        texts = list(res.get("rec_texts") or [])
        scores_raw = res.get("rec_scores")
        scores: list[float] = []
        if scores_raw is not None:
            try:
                scores = [float(s) for s in scores_raw]
            except TypeError:
                scores = []

        polys = res.get("rec_polys")
        boxes = res.get("rec_boxes")
        lines: list[OcrLine] = []
        for i, text in enumerate(texts):
            score = scores[i] if i < len(scores) else None
            box = None
            if polys is not None and i < len(polys):
                try:
                    box = polys[i].tolist() if hasattr(polys[i], "tolist") else list(polys[i])
                except (TypeError, ValueError):
                    box = None
            if box is None and boxes is not None and i < len(boxes):
                try:
                    box = boxes[i].tolist() if hasattr(boxes[i], "tolist") else list(boxes[i])
                except (TypeError, ValueError):
                    box = None
            lines.append(OcrLine(line_index=i, text=str(text), score=score, box=box))

        full_text = "\n".join(texts)
        avg_score = None
        if scores:
            avg_score = sum(scores) / len(scores)

        result = OcrResultData(
            source_path=str(path),
            status="success",
            lines=lines,
            full_text=full_text,
            avg_score=avg_score,
            device=self._device,
            duration_ms=duration_ms,
            task_id=task_id,
        )
        from .layout_utils import attach_layout, infer_image_size

        try:
            from PIL import Image

            with Image.open(path) as img:
                result.image_size = img.size
        except OSError:
            result.image_size = infer_image_size(lines)
        attach_layout(result)

        stem = path.stem
        json_path = output_dir / f"{stem}_res.json"
        img_candidates = list(output_dir.glob(f"{stem}*"))
        image_path = None
        for candidate in img_candidates:
            if candidate.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                image_path = candidate
                break

        result.json_path = str(json_path) if json_path.exists() else None
        result.image_path = str(image_path) if image_path else None
        return result

    @staticmethod
    def export_result_json(result: OcrResultData, dest: Path) -> None:
        payload = {
            "source_path": result.source_path,
            "status": result.status,
            "full_text": result.full_text,
            "lines": [
                {
                    "line_index": ln.line_index,
                    "text": ln.text,
                    "score": ln.score,
                    "box": ln.box,
                }
                for ln in result.lines
            ],
            "avg_score": result.avg_score,
            "device": result.device,
            "duration_ms": result.duration_ms,
        }
        dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
