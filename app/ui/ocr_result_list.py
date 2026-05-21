"""Checkable line list for OCR results with bulk delete."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.ocr_service import OcrResultData


class OcrResultListWidget(QWidget):
    """Table of OCR lines with checkboxes and delete-selected."""

    lines_delete_requested = Signal(set)  # line_index values to remove

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._populating = False
        self._result: OcrResultData | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        bar = QHBoxLayout()
        select_all_btn = QPushButton("全选")
        select_all_btn.clicked.connect(lambda: self._set_all_checked(True))
        select_none_btn = QPushButton("全不选")
        select_none_btn.clicked.connect(lambda: self._set_all_checked(False))
        self._delete_btn = QPushButton("删除勾选行")
        self._delete_btn.clicked.connect(self._request_delete)
        bar.addWidget(select_all_btn)
        bar.addWidget(select_none_btn)
        bar.addWidget(self._delete_btn)
        bar.addStretch()
        layout.addLayout(bar)

        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["勾选", "序号", "文本", "置信度"])
        self._table.setColumnWidth(0, 44)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self._table)

    def show_result(self, result: OcrResultData | None) -> None:
        self._result = result
        self._populating = True
        self._table.setRowCount(0)
        if result is None or not result.lines:
            self._delete_btn.setEnabled(False)
            self._populating = False
            return

        self._delete_btn.setEnabled(True)
        for line in result.lines:
            row = self._table.rowCount()
            self._table.insertRow(row)

            check = QTableWidgetItem()
            check.setFlags(
                Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
            )
            check.setCheckState(Qt.CheckState.Unchecked)
            check.setData(Qt.ItemDataRole.UserRole, line.line_index)
            self._table.setItem(row, 0, check)

            self._table.setItem(row, 1, QTableWidgetItem(str(line.line_index + 1)))
            self._table.setItem(row, 2, QTableWidgetItem(line.text))
            score_text = f"{line.score:.4f}" if line.score is not None else ""
            self._table.setItem(row, 3, QTableWidgetItem(score_text))

        self._populating = False

    def clear(self) -> None:
        self.show_result(None)

    def checked_line_indices(self) -> set[int]:
        indices: set[int] = set()
        for row in range(self._table.rowCount()):
            cell = self._table.item(row, 0)
            if cell and cell.checkState() == Qt.CheckState.Checked:
                idx = cell.data(Qt.ItemDataRole.UserRole)
                if idx is not None:
                    indices.add(int(idx))
        return indices

    def _set_all_checked(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for row in range(self._table.rowCount()):
            cell = self._table.item(row, 0)
            if cell:
                cell.setCheckState(state)

    def _request_delete(self) -> None:
        indices = self.checked_line_indices()
        if not indices:
            QMessageBox.information(self, "提示", "请先勾选要删除的行。")
            return
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除勾选的 {len(indices)} 行吗？\n删除后会更新排版视图并保存到数据库。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.lines_delete_requested.emit(indices)

    def has_checked_lines(self) -> bool:
        return bool(self.checked_line_indices())
