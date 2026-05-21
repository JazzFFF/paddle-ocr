"""Background model preload."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from app.core.ocr_service import OcrService


class ModelPreloadWorker(QThread):
    finished_ok = Signal()
    failed = Signal(str)

    def run(self) -> None:
        try:
            OcrService.instance().ensure_loaded()
            self.finished_ok.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
