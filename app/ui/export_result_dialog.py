"""Dialog to pick export format and scope for OCR results."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
)

from app.core.result_editor import ExportMode

_FORMATS: list[tuple[str, str]] = [
    ("csv", "CSV"),
    ("pdf", "PDF"),
    ("doc", "Word 文档（.docx）"),
    ("md", "Markdown"),
]

_VIEW_HINTS: dict[ExportMode, str] = {
    "layout": (
        "当前为【排版视图】：导出按视觉行排版（同屏一行，列间以制表符分隔）。\n"
        "勾选状态仅来自排版视图，与列表视图无关。"
    ),
    "list": (
        "当前为【列表视图】：导出按 OCR 文字块明细（序号、文本、置信度）。\n"
        "勾选状态仅来自列表视图，与排版视图无关。"
    ),
}


class ExportResultDialog(QDialog):
    def __init__(
        self,
        parent=None,
        *,
        export_mode: ExportMode = "list",
        checked_count: int = 0,
        total_count: int = 0,
    ) -> None:
        super().__init__(parent)
        self._export_mode = export_mode
        self.setWindowTitle("导出识别结果")
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        unit = "视觉行" if export_mode == "layout" else "文字块"
        layout.addWidget(
            QLabel(f"导出范围由当前标签页的勾选决定（{unit}），两视图互不共用勾选。")
        )

        form = QFormLayout()
        self._format_combo = QComboBox()
        for key, label in _FORMATS:
            self._format_combo.addItem(label, key)
        form.addRow("格式", self._format_combo)

        self._only_checked = QCheckBox("仅导出勾选的行")
        has_checked = checked_count > 0
        self._only_checked.setEnabled(has_checked)
        if has_checked:
            self._only_checked.setText(
                f"仅导出勾选的行（已勾选 {checked_count} / {total_count} {unit}）"
            )
            self._only_checked.setChecked(True)
        else:
            self._only_checked.setText(
                f"仅导出勾选的行（请先在当前视图勾选，共 {total_count} {unit}）"
            )
            self._only_checked.setChecked(False)

        form.addRow("范围", self._only_checked)
        layout.addLayout(form)

        hint = QLabel(_VIEW_HINTS.get(export_mode, ""))
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def selected_format(self) -> str:
        return self._format_combo.currentData()

    @property
    def export_only_checked(self) -> bool:
        return self._only_checked.isChecked() and self._only_checked.isEnabled()

    @property
    def export_mode(self) -> ExportMode:
        return self._export_mode
