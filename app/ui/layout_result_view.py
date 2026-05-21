"""Layout-preserving OCR result display with per-row checkboxes."""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core.layout_utils import bounds_from_box, group_lines_into_rows
from app.core.ocr_service import OcrLine, OcrResultData


@dataclass
class _LayoutRowEntry:
    line_indices: set[int] = field(default_factory=set)
    checkbox: QCheckBox | None = None


class LayoutResultView(QWidget):
    """Show recognized text in horizontal rows; check rows to delete."""

    lines_delete_requested = Signal(set)  # line_index values to remove

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._result: OcrResultData | None = None
        self._row_entries: list[_LayoutRowEntry] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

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
        root.addLayout(bar)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._content = QWidget()
        self._layout = QVBoxLayout(self._content)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._layout.setSpacing(6)
        self._layout.setContentsMargins(8, 8, 8, 8)
        self._scroll.setWidget(self._content)
        root.addWidget(self._scroll)

        self._delete_btn.setEnabled(False)
        self.reset_placeholder()

    def show_message(self, text: str) -> None:
        self._clear_content()
        label = QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet("color: #888; padding: 12px;")
        self._layout.addWidget(label)
        self._layout.addStretch()
        self._delete_btn.setEnabled(False)

    def reset_placeholder(self) -> None:
        self.show_message(
            "识别完成后，将按图片排版显示文本。\n"
            "勾选左侧复选框可删除整行（含该行内所有文字块）。"
        )

    def _clear_content(self) -> None:
        self._row_entries.clear()
        self._result = None
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def clear(self) -> None:
        self._clear_content()

    def show_result(self, result: OcrResultData) -> None:
        self._clear_content()
        self._result = result
        if not result.lines:
            label = QLabel("无识别结果")
            label.setStyleSheet("color: #888;")
            self._layout.addWidget(label)
            self._layout.addStretch()
            self._delete_btn.setEnabled(False)
            return

        self._delete_btn.setEnabled(True)
        layout_rows = result.layout_rows
        orphans = result.orphan_lines
        if not layout_rows:
            layout_rows, orphans = group_lines_into_rows(result.lines)

        img_w = max(result.image_size[0], 1)

        for row_index, row in enumerate(layout_rows):
            entry = _LayoutRowEntry(
                line_indices={ln.line_index for ln in row},
            )
            row_widget = self._build_row_widget(row, img_w, row_index, entry)
            self._row_entries.append(entry)
            self._layout.addWidget(row_widget)

        if orphans:
            sep = QLabel("— 无坐标文本 —")
            sep.setStyleSheet("color: #999; font-size: 11px; margin-top: 8px;")
            self._layout.addWidget(sep)
            for line in orphans:
                entry = _LayoutRowEntry(line_indices={line.line_index})
                orphan_widget = self._build_orphan_widget(line, entry)
                self._row_entries.append(entry)
                self._layout.addWidget(orphan_widget)

        self._layout.addStretch()

    def _build_row_widget(
        self,
        row: list[OcrLine],
        image_width: int,
        row_index: int,
        entry: _LayoutRowEntry,
    ) -> QWidget:
        container = QFrame()
        container.setFrameShape(QFrame.Shape.StyledPanel)
        container.setStyleSheet(
            "QFrame { background: #fafafa; border: 1px solid #e0e0e0; border-radius: 4px; }"
        )
        hbox = QHBoxLayout(container)
        hbox.setContentsMargins(6, 4, 6, 4)
        hbox.setSpacing(4)
        hbox.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        checkbox = QCheckBox()
        checkbox.setToolTip("勾选后点击「删除勾选行」可删除本视觉行")
        entry.checkbox = checkbox
        hbox.addWidget(checkbox, 0, Qt.AlignmentFlag.AlignTop)

        prev_xmax = 0.0
        for cell in row:
            bounds = bounds_from_box(cell.box)
            if bounds:
                gap = bounds.xmin - prev_xmax
                if gap > 2:
                    spacer_w = max(int(gap / image_width * 480), 4)
                    hbox.addSpacing(spacer_w)
                prev_xmax = bounds.xmax

            label = QLabel(cell.text)
            label.setStyleSheet(self._cell_style(cell))
            label.setToolTip(self._tooltip(cell))
            label.setSizePolicy(
                QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Preferred
            )
            hbox.addWidget(label, 0, Qt.AlignmentFlag.AlignLeft)

            if bounds:
                gap_after = 12
                hbox.addSpacing(gap_after)
                prev_xmax = bounds.xmax + gap_after

        row_tag = QLabel(f"行{row_index + 1}")
        row_tag.setStyleSheet(
            "color: #aaa; font-size: 10px; padding-left: 8px; border: none;"
        )
        row_tag.setFixedWidth(36)
        hbox.addStretch()
        hbox.addWidget(
            row_tag, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop
        )
        return container

    def _build_orphan_widget(self, line: OcrLine, entry: _LayoutRowEntry) -> QWidget:
        container = QFrame()
        container.setFrameShape(QFrame.Shape.StyledPanel)
        container.setStyleSheet(
            "QFrame { background: #f8f8f8; border: 1px dashed #ddd; border-radius: 4px; }"
        )
        hbox = QHBoxLayout(container)
        hbox.setContentsMargins(6, 4, 6, 4)

        checkbox = QCheckBox()
        checkbox.setToolTip("勾选后删除本条无坐标文本")
        entry.checkbox = checkbox
        hbox.addWidget(checkbox, 0, Qt.AlignmentFlag.AlignTop)

        lbl = QLabel(line.text)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(self._cell_style(line))
        lbl.setToolTip(self._tooltip(line))
        hbox.addWidget(lbl, 1)
        return container

    def checked_line_indices(self) -> set[int]:
        indices: set[int] = set()
        for entry in self._row_entries:
            if entry.checkbox and entry.checkbox.isChecked():
                indices.update(entry.line_indices)
        return indices

    def _set_all_checked(self, checked: bool) -> None:
        for entry in self._row_entries:
            if entry.checkbox:
                entry.checkbox.setChecked(checked)

    def _request_delete(self) -> None:
        indices = self.checked_line_indices()
        if not indices:
            QMessageBox.information(self, "提示", "请先勾选要删除的行。")
            return
        if self._result and len(indices) >= len(self._result.lines):
            QMessageBox.warning(self, "提示", "不能删除全部行，请至少保留一行。")
            return
        checked_rows = sum(
            1 for e in self._row_entries if e.checkbox and e.checkbox.isChecked()
        )
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除勾选的 {checked_rows} 个视觉行"
            f"（共 {len(indices)} 个文字块）吗？\n"
            "删除后会更新列表视图并保存。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.lines_delete_requested.emit(indices)

    def has_checked_lines(self) -> bool:
        return bool(self.checked_line_indices())

    def checked_row_count(self) -> int:
        return sum(
            1
            for entry in self._row_entries
            if entry.checkbox and entry.checkbox.isChecked()
        )

    def total_row_count(self) -> int:
        return len(self._row_entries)

    @staticmethod
    def _cell_style(line: OcrLine) -> str:
        score = line.score
        if score is not None and score < 0.85:
            return (
                "color: #8a6d00; background: #fff8e6; "
                "padding: 2px 6px; border-radius: 3px; font-size: 13px;"
            )
        return "color: #222; padding: 2px 6px; font-size: 13px;"

    @staticmethod
    def _tooltip(line: OcrLine) -> str:
        parts = [line.text]
        if line.score is not None:
            parts.append(f"置信度: {line.score:.4f}")
        b = bounds_from_box(line.box)
        if b:
            parts.append(f"位置: ({int(b.xmin)}, {int(b.ymin)})")
        return "\n".join(parts)
