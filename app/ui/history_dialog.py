"""History records browser."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from app.db.repository import HistoryRepository


class HistoryDialog(QDialog):
    def __init__(self, history_repo: HistoryRepository, on_open_record, parent=None) -> None:
        super().__init__(parent)
        self._repo = history_repo
        self._on_open_record = on_open_record
        self.setWindowTitle("识别历史")
        self.resize(720, 420)

        self._search = QLineEdit()
        self._search.setPlaceholderText("搜索文件名或文本内容…")
        search_btn = QPushButton("搜索")
        search_btn.clicked.connect(self._reload)
        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self._reload)

        search_row = QHBoxLayout()
        search_row.addWidget(self._search)
        search_row.addWidget(search_btn)
        search_row.addWidget(refresh_btn)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["时间", "文件", "状态", "行数", "耗时(ms)", "预览"]
        )
        self._table.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeMode.Stretch
        )
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.doubleClicked.connect(self._open_selected)

        open_btn = QPushButton("打开")
        open_btn.clicked.connect(self._open_selected)
        delete_btn = QPushButton("删除")
        delete_btn.clicked.connect(self._delete_selected)
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)

        btn_row = QHBoxLayout()
        btn_row.addWidget(open_btn)
        btn_row.addWidget(delete_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addLayout(search_row)
        layout.addWidget(QLabel("双击记录可在主窗口查看详情"))
        layout.addWidget(self._table)
        layout.addLayout(btn_row)

        self._reload()

    def _reload(self) -> None:
        keyword = self._search.text().strip() or None
        rows = self._repo.list_recent(limit=200, keyword=keyword)
        self._table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            self._table.setItem(i, 0, QTableWidgetItem(row.get("created_at", "")))
            self._table.setItem(i, 1, QTableWidgetItem(row.get("source_name", "")))
            self._table.setItem(i, 2, QTableWidgetItem(row.get("status", "")))
            self._table.setItem(
                i, 3, QTableWidgetItem(str(row.get("line_count", 0)))
            )
            self._table.setItem(
                i, 4, QTableWidgetItem(str(row.get("duration_ms") or ""))
            )
            self._table.setItem(i, 5, QTableWidgetItem(row.get("preview") or ""))
            self._table.item(i, 0).setData(Qt.ItemDataRole.UserRole, row["id"])

    def _selected_id(self) -> int | None:
        items = self._table.selectedItems()
        if not items:
            return None
        row = items[0].row()
        item = self._table.item(row, 0)
        if item is None:
            return None
        record_id = item.data(Qt.ItemDataRole.UserRole)
        return int(record_id) if record_id is not None else None

    def _open_selected(self) -> None:
        record_id = self._selected_id()
        if record_id is None:
            QMessageBox.information(self, "提示", "请先选择一条记录")
            return
        record = self._repo.get_record(record_id)
        if record is None:
            QMessageBox.warning(self, "错误", "记录不存在")
            return
        self._on_open_record(record)
        self.accept()

    def _delete_selected(self) -> None:
        record_id = self._selected_id()
        if record_id is None:
            QMessageBox.information(self, "提示", "请先选择一条记录")
            return
        reply = QMessageBox.question(
            self,
            "确认删除",
            "确定删除该条历史记录？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._repo.delete_record(record_id)
            self._reload()
