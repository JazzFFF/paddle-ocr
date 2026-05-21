"""Image preview with optional detection boxes."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel, QSizePolicy

from app.core.ocr_service import OcrLine


class ImagePreviewLabel(QLabel):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(320, 240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setStyleSheet("background-color: #2b2b2b; color: #aaa;")
        self.setText("选择图片后在此预览")
        self._source_path: str | None = None
        self._lines: list[OcrLine] | None = None

    def reset_placeholder(self) -> None:
        self._source_path = None
        self._lines = None
        self.setText("选择图片后在此预览")
        self.setPixmap(QPixmap())

    def show_image(self, path: str, lines: list[OcrLine] | None = None) -> None:
        self._source_path = path
        self._lines = lines
        pixmap = self._build_pixmap(path, lines)
        if pixmap is None:
            self.setText("无法加载图片")
            return
        self.setPixmap(
            pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._source_path:
            pixmap = self._build_pixmap(self._source_path, self._lines)
            if pixmap is not None:
                self.setPixmap(
                    pixmap.scaled(
                        self.size(),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )

    def _build_pixmap(self, path: str, lines: list[OcrLine] | None) -> QPixmap | None:
        file_path = Path(path)
        if not file_path.is_file():
            return None
        try:
            image = Image.open(file_path).convert("RGB")
        except OSError:
            return None

        if lines:
            draw = ImageDraw.Draw(image)
            for line in lines:
                if not line.box:
                    continue
                try:
                    pts = [(float(p[0]), float(p[1])) for p in line.box]
                    if len(pts) >= 2:
                        draw.polygon(pts, outline=(0, 200, 80), width=2)
                except (TypeError, ValueError, IndexError):
                    continue

        data = image.tobytes("raw", "RGB")
        qimage = QImage(
            data, image.width, image.height, image.width * 3, QImage.Format.Format_RGB888
        )
        return QPixmap.fromImage(qimage.copy())
