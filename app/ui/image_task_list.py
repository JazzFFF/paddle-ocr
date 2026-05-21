"""Sidebar list for uploaded image tasks."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.db.task_repository import ImageTaskRecord

_ROLE_TASK_ID = Qt.ItemDataRole.UserRole
_STATUS_COLORS = {
    "pending": "#888",
    "running": "#1976d2",
    "success": "#2e7d32",
    "failed": "#c62828",
    "cancelled": "#999",
}


class ImageTaskListWidget(QWidget):
    selection_changed = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._list = QListWidget()
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._list.currentItemChanged.connect(self._on_current_changed)
        layout.addWidget(self._list)
        self._task_map: dict[int, ImageTaskRecord] = {}

    def clear_all(self) -> None:
        self._list.clear()
        self._task_map.clear()

    def set_tasks(self, tasks: list[ImageTaskRecord]) -> None:
        current_id = self.current_task_id()
        self._list.clear()
        self._task_map.clear()
        for task in tasks:
            self._add_task_item(task)
        if current_id is not None:
            self.select_task(current_id)

    def add_task(self, task: ImageTaskRecord) -> None:
        self._task_map[task.id] = task
        self._add_task_item(task)

    def update_task(self, task: ImageTaskRecord) -> None:
        self._task_map[task.id] = task
        for i in range(self._list.count()):
            item = self._list.item(i)
            if item.data(_ROLE_TASK_ID) == task.id:
                item.setText(self._format_label(task))
                item.setToolTip(self._tooltip(task))
                thumb = self._load_thumbnail(task.stored_path)
                if thumb is not None:
                    item.setIcon(QIcon(thumb))
                break

    def select_task(self, task_id: int) -> None:
        for i in range(self._list.count()):
            item = self._list.item(i)
            if item.data(_ROLE_TASK_ID) == task_id:
                self._list.setCurrentItem(item)
                return

    def current_task_id(self) -> int | None:
        item = self._list.currentItem()
        if item is None:
            return None
        tid = item.data(_ROLE_TASK_ID)
        return int(tid) if tid is not None else None

    def selected_task_ids(self) -> list[int]:
        ids = []
        for item in self._list.selectedItems():
            tid = item.data(_ROLE_TASK_ID)
            if tid is not None:
                ids.append(int(tid))
        return ids

    def _add_task_item(self, task: ImageTaskRecord) -> None:
        item = QListWidgetItem(self._format_label(task))
        item.setData(_ROLE_TASK_ID, task.id)
        item.setToolTip(self._tooltip(task))
        thumb = self._load_thumbnail(task.stored_path)
        if thumb is not None:
            item.setIcon(QIcon(thumb))
        self._list.addItem(item)
        self._task_map[task.id] = task

    @staticmethod
    def _format_label(task: ImageTaskRecord) -> str:
        return f"[{task.status_label}] {task.file_name}"

    @staticmethod
    def _tooltip(task: ImageTaskRecord) -> str:
        lines = [
            task.file_name,
            f"状态: {task.status_label}",
            f"保存: {task.stored_path}",
        ]
        if task.error_message:
            lines.append(f"错误: {task.error_message}")
        return "\n".join(lines)

    @staticmethod
    def _load_thumbnail(path: str, size: int = 48) -> QPixmap | None:
        try:
            from pathlib import Path

            from PIL import Image
            from PIL.ImageQt import ImageQt

            p = Path(path)
            if not p.is_file():
                return None
            with Image.open(p) as img:
                img.thumbnail((size, size))
                return QPixmap.fromImage(ImageQt(img.convert("RGB")))
        except Exception:
            return None

    def _on_current_changed(self, current: QListWidgetItem | None, _previous) -> None:
        if current is None:
            return
        tid = current.data(_ROLE_TASK_ID)
        if tid is not None:
            self.selection_changed.emit(int(tid))
