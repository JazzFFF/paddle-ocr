"""OCR background thread (one task per worker instance)."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from app.core.ocr_service import OcrResultData, OcrService


class OcrWorker(QThread):
    progress = Signal(int, str)
    finished_ok = Signal(int, object)
    failed = Signal(int, str)

    def __init__(self, task_id: int, image_path: str, parent=None) -> None:
        super().__init__(parent)
        self._task_id = task_id
        self._image_path = image_path

    @property
    def task_id(self) -> int:
        return self._task_id

    def run(self) -> None:
        if self.isInterruptionRequested():
            return
        try:
            service = OcrService.instance()
            if not service.is_loaded:
                self.progress.emit(self._task_id, "正在加载模型（首次约 10–30 秒）…")
            else:
                self.progress.emit(self._task_id, "正在识别…")
            service.ensure_loaded()
            self.progress.emit(self._task_id, "正在检测并识别文字…")
            if self.isInterruptionRequested():
                return
            result: OcrResultData = service.predict(
                self._image_path, task_id=self._task_id
            )
            result.task_id = self._task_id
            if self.isInterruptionRequested():
                return
            if result.status == "success":
                self.finished_ok.emit(self._task_id, result)
            else:
                self.failed.emit(
                    self._task_id, result.error_message or "识别失败"
                )
        except Exception as exc:
            self.failed.emit(self._task_id, str(exc))
