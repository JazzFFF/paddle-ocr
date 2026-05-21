"""Amount statistics dialog for OCR results."""

from __future__ import annotations

from dataclasses import dataclass
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from app.core.amount_parser import (
    AmountItem,
    BatchAmountSummary,
    DocumentAmountSummary,
    format_money,
)


@dataclass
class _TableRow:
    doc: DocumentAmountSummary
    item: AmountItem | None


class AmountStatsDialog(QDialog):
    def __init__(self, summary: BatchAmountSummary, parent=None) -> None:
        super().__init__(parent)
        self._summary = summary
        self._rows: list[_TableRow] = []
        self._populating = False
        self.setWindowTitle("金额统计")
        self.resize(960, 600)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        if self._summary.amount_count == 0:
            layout.addWidget(
                QLabel(
                    "未在识别文本中找到金额。\n"
                    "请确认图片已识别完成，且内容包含 ¥、元、金额、合计、转账等字样。"
                )
            )
            close_btn = QPushButton("关闭")
            close_btn.clicked.connect(self.accept)
            layout.addWidget(close_btn)
            return

        hint = QLabel("勾选需要计入汇总的行；取消勾选后合计会实时更新。")
        hint.setStyleSheet("color: #666;")
        layout.addWidget(hint)

        self._summary_box = QGroupBox("汇总（已勾选）")
        self._form = QFormLayout(self._summary_box)
        self._lbl_doc_count = QLabel()
        self._lbl_amount_count = QLabel()
        self._lbl_sum_all = QLabel()
        self._lbl_sum_income = QLabel()
        self._lbl_sum_expense = QLabel()
        self._lbl_net = QLabel()
        self._lbl_transfer = QLabel()
        self._lbl_invoice = QLabel()
        self._lbl_other = QLabel()
        self._form.addRow("文档数", self._lbl_doc_count)
        self._form.addRow("金额条数", self._lbl_amount_count)
        self._form.addRow("金额合计", self._lbl_sum_all)
        self._form.addRow("收入合计", self._lbl_sum_income)
        self._form.addRow("支出合计", self._lbl_sum_expense)
        self._form.addRow("净额（收入-支出）", self._lbl_net)
        self._form.addRow("转账类小计", self._lbl_transfer)
        self._form.addRow("发票类小计", self._lbl_invoice)
        self._form.addRow("其他小计", self._lbl_other)
        layout.addWidget(self._summary_box)

        select_row = QHBoxLayout()
        select_all_btn = QPushButton("全选")
        select_all_btn.clicked.connect(lambda: self._set_all_checked(True))
        select_none_btn = QPushButton("全不选")
        select_none_btn.clicked.connect(lambda: self._set_all_checked(False))
        invert_btn = QPushButton("反选")
        invert_btn.clicked.connect(self._invert_checked)
        select_row.addWidget(select_all_btn)
        select_row.addWidget(select_none_btn)
        select_row.addWidget(invert_btn)
        select_row.addStretch()
        layout.addLayout(select_row)

        self._table = QTableWidget(0, 7)
        self._table.setHorizontalHeaderLabels(
            ["统计", "文件", "类型", "收支", "金额", "原文片段", "所在行"]
        )
        self._table.horizontalHeader().setSectionResizeMode(
            6, QHeaderView.ResizeMode.Stretch
        )
        self._table.setColumnWidth(0, 48)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.itemChanged.connect(self._on_item_changed)

        self._populate_table()
        layout.addWidget(self._table)

        btn_row = QHBoxLayout()
        copy_btn = QPushButton("复制汇总")
        copy_btn.clicked.connect(self._copy_summary)
        export_btn = QPushButton("导出 CSV")
        export_btn.clicked.connect(self._export_csv)
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(copy_btn)
        btn_row.addWidget(export_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self._refresh_summary_labels()

    def _populate_table(self) -> None:
        self._populating = True
        self._table.setRowCount(0)
        self._rows.clear()

        for doc in self._summary.documents:
            if not doc.items:
                row = self._table.rowCount()
                self._table.insertRow(row)
                self._rows.append(_TableRow(doc=doc, item=None))
                self._set_check_cell(row, False, enabled=False)
                self._table.setItem(row, 1, QTableWidgetItem(doc.file_name))
                self._table.setItem(row, 2, QTableWidgetItem(_cat_label(doc.category)))
                self._table.setItem(row, 3, QTableWidgetItem("-"))
                self._table.setItem(row, 4, QTableWidgetItem("未识别到金额"))
                continue

            for item in doc.items:
                row = self._table.rowCount()
                self._table.insertRow(row)
                self._rows.append(_TableRow(doc=doc, item=item))
                self._set_check_cell(row, True, enabled=True)
                self._table.setItem(row, 1, QTableWidgetItem(doc.file_name))
                self._table.setItem(row, 2, QTableWidgetItem(_cat_label(doc.category)))
                self._table.setItem(row, 3, QTableWidgetItem(_kind_label(item.kind)))
                self._table.setItem(row, 4, QTableWidgetItem(format_money(item.value)))
                self._table.setItem(row, 5, QTableWidgetItem(item.raw))
                self._table.setItem(row, 6, QTableWidgetItem(item.source_line))

        self._populating = False

    def _set_check_cell(self, row: int, checked: bool, *, enabled: bool) -> None:
        item = QTableWidgetItem()
        flags = Qt.ItemFlag.ItemIsUserCheckable
        if enabled:
            flags |= Qt.ItemFlag.ItemIsEnabled
        else:
            flags |= Qt.ItemFlag.ItemIsEnabled
            item.setForeground(Qt.GlobalColor.gray)
        item.setFlags(flags)
        item.setCheckState(
            Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        )
        self._table.setItem(row, 0, item)

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._populating or item.column() != 0:
            return
        self._refresh_summary_labels()

    def _is_row_checked(self, row: int) -> bool:
        cell = self._table.item(row, 0)
        return cell is not None and cell.checkState() == Qt.CheckState.Checked

    def _set_all_checked(self, checked: bool) -> None:
        self._populating = True
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for row in range(self._table.rowCount()):
            cell = self._table.item(row, 0)
            if cell is None or not (cell.flags() & Qt.ItemFlag.ItemIsUserCheckable):
                continue
            if self._rows[row].item is None:
                continue
            cell.setCheckState(state)
        self._populating = False
        self._refresh_summary_labels()

    def _invert_checked(self) -> None:
        self._populating = True
        for row in range(self._table.rowCount()):
            cell = self._table.item(row, 0)
            if cell is None or self._rows[row].item is None:
                continue
            cell.setCheckState(
                Qt.CheckState.Unchecked
                if cell.checkState() == Qt.CheckState.Checked
                else Qt.CheckState.Checked
            )
        self._populating = False
        self._refresh_summary_labels()

    def _selected_summary(self) -> BatchAmountSummary:
        doc_items: dict[tuple[int | None, str], list[AmountItem]] = {}
        doc_meta: dict[tuple[int | None, str], DocumentAmountSummary] = {}

        for row, meta in enumerate(self._rows):
            if not self._is_row_checked(row) or meta.item is None:
                continue
            key = (meta.doc.task_id, meta.doc.file_name)
            doc_items.setdefault(key, []).append(meta.item)
            doc_meta[key] = meta.doc

        documents: list[DocumentAmountSummary] = []
        for key, items in doc_items.items():
            base = doc_meta[key]
            documents.append(
                DocumentAmountSummary(
                    task_id=base.task_id,
                    file_name=base.file_name,
                    category=base.category,
                    items=items,
                )
            )
        return BatchAmountSummary(documents=documents)

    def _refresh_summary_labels(self) -> None:
        s = self._selected_summary()
        by_cat = s.by_category()
        self._lbl_doc_count.setText(str(s.doc_count))
        self._lbl_amount_count.setText(str(s.amount_count))
        self._lbl_sum_all.setText(format_money(s.sum_all))
        self._lbl_sum_income.setText(format_money(s.sum_income))
        self._lbl_sum_expense.setText(format_money(s.sum_expense))
        self._lbl_net.setText(format_money(s.net))
        self._lbl_transfer.setText(format_money(by_cat["transfer"]))
        self._lbl_invoice.setText(format_money(by_cat["invoice"]))
        self._lbl_other.setText(format_money(by_cat["other"]))

    def _copy_summary(self) -> None:
        s = self._selected_summary()
        if s.amount_count == 0:
            QMessageBox.information(self, "提示", "请至少勾选一条金额记录。")
            return
        by_cat = s.by_category()
        lines = [
            f"文档数: {s.doc_count}",
            f"金额条数: {s.amount_count}",
            f"金额合计: {format_money(s.sum_all)}",
            f"收入合计: {format_money(s.sum_income)}",
            f"支出合计: {format_money(s.sum_expense)}",
            f"净额: {format_money(s.net)}",
            f"转账类: {format_money(by_cat['transfer'])}",
            f"发票类: {format_money(by_cat['invoice'])}",
            f"其他: {format_money(by_cat['other'])}",
        ]
        QGuiApplication.clipboard().setText("\n".join(lines))
        QMessageBox.information(self, "已复制", "已勾选记录的汇总已复制到剪贴板")

    def _export_csv(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        if self._selected_summary().amount_count == 0:
            QMessageBox.information(self, "提示", "请至少勾选一条金额记录。")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "导出统计", "amount_stats.csv", "CSV (*.csv)"
        )
        if not path:
            return
        import csv

        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                ["统计", "文件", "类型", "收支", "金额", "原文片段", "所在行"]
            )
            for row, meta in enumerate(self._rows):
                if not self._is_row_checked(row) or meta.item is None:
                    continue
                item = meta.item
                writer.writerow(
                    [
                        "是",
                        meta.doc.file_name,
                        _cat_label(meta.doc.category),
                        _kind_label(item.kind),
                        str(item.value),
                        item.raw,
                        item.source_line,
                    ]
                )
        QMessageBox.information(self, "导出完成", path)


def _cat_label(cat: str) -> str:
    return {"transfer": "转账", "invoice": "发票", "other": "其他"}.get(cat, cat)


def _kind_label(kind: str) -> str:
    return {"income": "收入", "expense": "支出", "neutral": "金额"}.get(kind, kind)
