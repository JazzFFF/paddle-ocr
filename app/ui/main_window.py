"""Main application window."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.amount_parser import summarize_batch
from app.core.config_bridge import app_config_summary
from app.core.image_storage import is_supported_image, save_uploaded_image
from app.core.layout_utils import attach_layout
from app.core.ocr_service import OcrResultData, OcrService
from app.core.result_editor import remove_lines_by_index
from app.core.result_export import default_extension, export_result, format_filter
from app.db.repository import HistoryRepository, SettingsRepository
from app.db.task_repository import ImageTaskRepository
from app.ui.amount_stats_dialog import AmountStatsDialog
from app.ui.export_result_dialog import ExportResultDialog
from app.ui.history_dialog import HistoryDialog
from app.ui.ocr_result_list import OcrResultListWidget
from app.ui.image_preview import ImagePreviewLabel
from app.ui.image_task_list import ImageTaskListWidget
from app.ui.layout_result_view import LayoutResultView
from app.workers.preload_worker import ModelPreloadWorker
from app.workers.task_queue import OcrTaskQueue

logger = logging.getLogger(__name__)

_IMAGE_FILTERS = "图片 (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff);;所有文件 (*.*)"


class MainWindow(QMainWindow):
    def __init__(
        self,
        settings_repo: SettingsRepository,
        history_repo: HistoryRepository,
        task_repo: ImageTaskRepository,
    ) -> None:
        super().__init__()
        self._settings = settings_repo
        self._history = history_repo
        self._tasks = task_repo
        self._current_task_id: int | None = None
        self._current_result: OcrResultData | None = None
        self._result_cache: dict[int, OcrResultData] = {}

        OcrService.instance().set_settings_getter(self._settings.get)
        self._queue = OcrTaskQueue(self._tasks, self)
        self._connect_queue()
        self._preload_worker: ModelPreloadWorker | None = None

        self.setWindowTitle("PaddleOCR 桌面工具")
        self.resize(1200, 760)
        self._build_ui()
        self._build_menu()
        n = self._tasks.reset_stale_running()
        if n:
            logger.info("Reset %s stale running tasks to pending", n)
        self._reload_task_list()
        self.statusBar().showMessage("就绪 — 正在后台加载模型…")
        self._start_model_preload()

    def _start_model_preload(self) -> None:
        self._preload_worker = ModelPreloadWorker(self)
        self._preload_worker.finished_ok.connect(self._on_preload_ok)
        self._preload_worker.failed.connect(self._on_preload_failed)
        self._preload_worker.start()

    def _on_preload_ok(self) -> None:
        self.statusBar().showMessage(
            "模型已就绪（PP-OCRv4 mobile）— 添加图片后点击识别", 8000
        )

    def _on_preload_failed(self, message: str) -> None:
        self.statusBar().showMessage(f"模型加载失败: {message}", 10000)

    def _connect_queue(self) -> None:
        self._queue.task_progress.connect(self._on_queue_progress)
        self._queue.task_status_changed.connect(self._on_task_status)
        self._queue.task_finished.connect(self._on_task_finished)
        self._queue.task_failed.connect(self._on_task_failed)
        self._queue.queue_started.connect(self._on_queue_started)
        self._queue.queue_finished.connect(self._on_queue_finished)
        self._queue.queue_stats.connect(self._on_queue_stats)

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("文件(&F)")
        add_act = QAction("添加图片(&A)…", self)
        add_act.triggered.connect(self._add_images)
        file_menu.addAction(add_act)
        file_menu.addSeparator()
        exit_act = QAction("退出(&X)", self)
        exit_act.triggered.connect(self.close)
        file_menu.addAction(exit_act)

        tools_menu = self.menuBar().addMenu("工具(&T)")
        stats_act = QAction("金额统计(&S)…", self)
        stats_act.triggered.connect(self._show_amount_stats)
        tools_menu.addAction(stats_act)
        history_act = QAction("识别历史(&H)…", self)
        history_act.triggered.connect(self._show_history)
        tools_menu.addAction(history_act)

        help_menu = self.menuBar().addMenu("帮助(&H)")
        about_act = QAction("关于(&A)", self)
        about_act.triggered.connect(self._show_about)
        help_menu.addAction(about_act)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        toolbar = QHBoxLayout()
        self._btn_add = QPushButton("添加图片")
        self._btn_add.clicked.connect(self._add_images)
        self._btn_run_all = QPushButton("识别全部")
        self._btn_run_all.clicked.connect(self._run_all_pending)
        self._btn_run_sel = QPushButton("识别选中")
        self._btn_run_sel.clicked.connect(self._run_selected)
        self._btn_stop = QPushButton("停止队列")
        self._btn_stop.setEnabled(False)
        self._btn_stop.clicked.connect(self._stop_queue)
        self._btn_remove = QPushButton("删除选中")
        self._btn_remove.clicked.connect(self._remove_selected)
        self._btn_copy = QPushButton("复制全文")
        self._btn_copy.clicked.connect(self._copy_text)
        self._btn_export = QPushButton("导出结果")
        self._btn_export.clicked.connect(self._export_result)
        self._btn_stats = QPushButton("金额统计")
        self._btn_stats.clicked.connect(self._show_amount_stats)
        for w in (
            self._btn_add,
            self._btn_run_all,
            self._btn_run_sel,
            self._btn_stop,
            self._btn_remove,
        ):
            toolbar.addWidget(w)
        toolbar.addStretch()
        toolbar.addWidget(self._btn_stats)
        toolbar.addWidget(self._btn_copy)
        toolbar.addWidget(self._btn_export)
        root.addLayout(toolbar)

        main_split = QSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("图片列表（已保存到本地）"))
        self._task_list = ImageTaskListWidget()
        self._task_list.selection_changed.connect(self._on_task_selected)
        left_layout.addWidget(self._task_list)
        main_split.addWidget(left)
        main_split.setStretchFactor(0, 1)

        content_split = QSplitter(Qt.Orientation.Horizontal)
        self._preview = ImagePreviewLabel()
        content_split.addWidget(self._preview)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(
            QLabel("识别结果（与当前选中图片一一对应，排版便于审核）")
        )
        self._result_tabs = QTabWidget()
        self._layout_view = LayoutResultView()
        self._layout_view.lines_delete_requested.connect(self._delete_checked_lines)
        self._line_list = OcrResultListWidget()
        self._line_list.lines_delete_requested.connect(self._delete_checked_lines)
        self._result_tabs.addTab(self._layout_view, "排版视图")
        self._result_tabs.addTab(self._line_list, "列表视图")
        right_layout.addWidget(self._result_tabs)
        content_split.addWidget(right)
        content_split.setStretchFactor(0, 3)
        content_split.setStretchFactor(1, 2)

        main_split.addWidget(content_split)
        main_split.setStretchFactor(0, 0)
        main_split.setStretchFactor(1, 4)
        root.addWidget(main_split, stretch=1)

        self.setStatusBar(QStatusBar())

    def _reload_task_list(self) -> None:
        self._task_list.set_tasks(self._tasks.list_tasks())

    def _add_images(self) -> None:
        last_dir = self._settings.get("ui.last_open_dir") or ""
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择图片（可多选）", last_dir, _IMAGE_FILTERS
        )
        if not paths:
            return
        self._settings.set("ui.last_open_dir", str(Path(paths[0]).parent))

        added = 0
        errors: list[str] = []
        for path in paths:
            try:
                src = Path(path)
                if not is_supported_image(src):
                    errors.append(f"{src.name}: 格式不支持")
                    continue
                task_uuid, stored, size, _hash = save_uploaded_image(src)
                task = self._tasks.create_task(
                    task_uuid=task_uuid,
                    stored_path=stored,
                    file_name=src.name,
                    original_path=str(src),
                    file_size=size,
                )
                self._task_list.add_task(task)
                added += 1
            except Exception as exc:
                errors.append(f"{Path(path).name}: {exc}")

        if added:
            self.statusBar().showMessage(f"已添加 {added} 张图片（已保存到 data/uploads）")
            last_id = self._task_list.current_task_id()
            if last_id is None and paths:
                tasks = self._tasks.list_tasks()
                if tasks:
                    self._task_list.select_task(tasks[-1].id)
        if errors:
            QMessageBox.warning(
                self,
                "部分文件未添加",
                "\n".join(errors[:10]) + ("\n…" if len(errors) > 10 else ""),
            )

    def _run_all_pending(self) -> None:
        n = self._queue.enqueue_all_pending()
        if n == 0:
            QMessageBox.information(self, "提示", "没有待识别的图片")
        else:
            self.statusBar().showMessage(f"已加入队列 {n} 张，依次识别中…")

    def _run_selected(self) -> None:
        ids = self._task_list.selected_task_ids()
        if not ids:
            tid = self._task_list.current_task_id()
            if tid is not None:
                ids = [tid]
        if not ids:
            QMessageBox.information(self, "提示", "请先选择要识别的图片")
            return
        n = self._queue.enqueue(ids)
        if n == 0:
            QMessageBox.information(
                self, "提示", "选中项均已在队列中或已完成，无需重复识别"
            )
        else:
            self.statusBar().showMessage(f"已加入队列 {n} 张")

    def _stop_queue(self) -> None:
        self._queue.stop()
        self.statusBar().showMessage("已停止队列")

    def _remove_selected(self) -> None:
        ids = self._task_list.selected_task_ids()
        if not ids:
            QMessageBox.information(self, "提示", "请先选择要删除的图片")
            return
        if self._queue.is_running:
            QMessageBox.warning(self, "提示", "请先停止识别队列再删除")
            return
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"删除选中的 {len(ids)} 项？\n将同时删除本地保存的图片文件。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        for tid in ids:
            self._result_cache.pop(tid, None)
            if self._current_task_id == tid:
                self._current_task_id = None
                self._current_result = None
                self._preview.reset_placeholder()
                self._layout_view.reset_placeholder()
                self._line_list.clear()
            self._tasks.delete_task(tid, remove_file=True)
        self._reload_task_list()
        self.statusBar().showMessage(f"已删除 {len(ids)} 项")

    def _on_task_selected(self, task_id: int) -> None:
        self._current_task_id = task_id
        task = self._tasks.get_task(task_id)
        if task is None:
            return
        self._preview.show_image(task.stored_path)

        result = self._result_cache.get(task_id)
        if result is None and task.status == "success":
            result = self._tasks.load_ocr_result(task)
            if result is not None:
                self._result_cache[task_id] = result

        if result is not None:
            self._current_result = result
            self._display_result(result)
            self._btn_copy.setEnabled(True)
            self._btn_export.setEnabled(True)
        else:
            self._current_result = None
            self._layout_view.reset_placeholder()
            self._line_list.clear()
            self._btn_copy.setEnabled(False)
            self._btn_export.setEnabled(False)
            if task.status == "pending":
                hint = "待识别 — 点击「识别选中」或「识别全部」"
            elif task.status == "running":
                hint = "识别进行中…"
            elif task.status == "failed":
                hint = f"识别失败: {task.error_message or ''}"
            else:
                hint = task.status_label
            self._layout_view.show_message(hint)

        self.statusBar().showMessage(f"当前: {task.file_name} — {task.status_label}")

    def _on_queue_started(self) -> None:
        self._set_queue_busy(True)

    def _on_queue_finished(self) -> None:
        self._set_queue_busy(False)
        self.statusBar().showMessage("队列已全部处理完成", 5000)

    def _on_queue_stats(self, done: int, total: int) -> None:
        if self._queue.is_running and total > 0:
            self.statusBar().showMessage(f"队列进度: {done}/{total}")

    def _on_queue_progress(self, task_id: int, message: str) -> None:
        if self._current_task_id == task_id:
            self.statusBar().showMessage(f"[{task_id}] {message}")

    def _on_task_status(self, task_id: int, status: str) -> None:
        task = self._tasks.get_task(task_id)
        if task:
            self._task_list.update_task(task)

    def _on_task_finished(self, task_id: int, result: OcrResultData) -> None:
        self._result_cache[task_id] = result
        task = self._tasks.get_task(task_id)
        if task:
            self._task_list.update_task(task)
        if self._current_task_id == task_id:
            self._current_result = result
            self._display_result(result)
            self._btn_copy.setEnabled(True)
            self._btn_export.setEnabled(True)

    def _on_task_failed(self, task_id: int, message: str) -> None:
        self._result_cache.pop(task_id, None)
        task = self._tasks.get_task(task_id)
        if task:
            self._task_list.update_task(task)
        if self._current_task_id == task_id:
            self.statusBar().showMessage(f"失败: {message}")

    def _set_queue_busy(self, busy: bool) -> None:
        self._btn_add.setEnabled(not busy)
        self._btn_run_all.setEnabled(not busy)
        self._btn_run_sel.setEnabled(not busy)
        self._btn_stop.setEnabled(busy)
        self._btn_remove.setEnabled(not busy)

    def _display_result(self, result: OcrResultData) -> None:
        if not result.layout_rows:
            attach_layout(result)

        self._layout_view.show_result(result)
        self._line_list.show_result(result)
        self._result_tabs.setCurrentIndex(0)

        vis_path = result.image_path or result.source_path
        if vis_path:
            self._preview.show_image(vis_path, result.lines)

    def _copy_text(self) -> None:
        if not self._current_result or not self._current_result.display_text():
            QMessageBox.information(self, "提示", "没有可复制的内容")
            return
        QGuiApplication.clipboard().setText(self._current_result.display_text())
        self.statusBar().showMessage("已复制到剪贴板（按排版分行）", 3000)

    def _delete_checked_lines(self, line_indices: set[int]) -> None:
        if not self._current_result or not line_indices:
            return
        if len(line_indices) >= len(self._current_result.lines):
            return

        remove_lines_by_index(self._current_result, line_indices)
        if self._current_task_id is not None:
            self._result_cache[self._current_task_id] = self._current_result
            task = self._tasks.get_task(self._current_task_id)
            if task and task.ocr_record_id:
                self._history.update_result(task.ocr_record_id, self._current_result)

        self._display_result(self._current_result)
        self.statusBar().showMessage(f"已删除 {len(line_indices)} 行并保存", 5000)

    def _is_layout_result_tab(self) -> bool:
        return self._result_tabs.currentIndex() == 0

    def _export_result(self) -> None:
        if not self._current_result or not self._current_result.lines:
            QMessageBox.information(self, "提示", "没有可导出的内容")
            return

        is_layout = self._is_layout_result_tab()
        if is_layout:
            checked = self._layout_view.checked_line_indices()
            checked_count = self._layout_view.checked_row_count()
            total_count = self._layout_view.total_row_count()
            export_mode = "layout"
        else:
            checked = self._line_list.checked_line_indices()
            checked_count = len(checked)
            total_count = len(self._current_result.lines)
            export_mode = "list"

        dialog = ExportResultDialog(
            self,
            export_mode=export_mode,
            checked_count=checked_count,
            total_count=total_count,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        fmt = dialog.selected_format

        line_indices: set[int] | None = None
        if dialog.export_only_checked:
            if not checked:
                view_name = "排版视图" if is_layout else "列表视图"
                QMessageBox.information(
                    self,
                    "提示",
                    f"请先在【{view_name}】中勾选要导出的行。",
                )
                return
            line_indices = checked

        task = (
            self._tasks.get_task(self._current_task_id)
            if self._current_task_id
            else None
        )
        suffix = default_extension(fmt)
        base = (task.file_name.rsplit(".", 1)[0] + "_ocr") if task else "ocr_result"
        if is_layout:
            base += "_排版"
        else:
            base += "_列表"
        if line_indices is not None:
            n = (
                self._layout_view.checked_row_count()
                if is_layout
                else len(line_indices)
            )
            base += f"_{n}行"
        default_name = base + suffix
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出识别结果",
            default_name,
            format_filter(fmt),
        )
        if not path:
            return
        out = Path(path)
        if out.suffix.lower() != suffix:
            out = out.with_suffix(suffix)

        try:
            export_result(
                self._current_result,
                out,
                fmt,
                export_mode=export_mode,
                source_name=task.file_name if task else "",
                line_indices=line_indices,
            )
        except Exception as exc:
            logger.exception("Export failed")
            QMessageBox.critical(self, "导出失败", str(exc))
            return
        unit = "视觉行" if is_layout else "文字块"
        scope = (
            f"已勾选 {self._layout_view.checked_row_count() if is_layout else len(line_indices)} {unit}"
            if line_indices is not None
            else f"全部 {unit}"
        )
        self.statusBar().showMessage(f"已导出（{scope}）: {out}", 5000)

    def _collect_text_for_stats(self, task_ids: list[int] | None = None) -> list[tuple[int, str, str]]:
        """(task_id, file_name, ocr_text) for completed tasks."""
        entries: list[tuple[int, str, str]] = []
        if task_ids is None:
            tasks = self._tasks.list_tasks()
        else:
            tasks = [
                self._tasks.get_task(tid) for tid in task_ids if self._tasks.get_task(tid)
            ]
        for task in tasks:
            if task is None or task.status != "success":
                continue
            text = ""
            result = self._result_cache.get(task.id)
            if result is None:
                result = self._tasks.load_ocr_result(task)
                if result is not None:
                    self._result_cache[task.id] = result
            if result is not None:
                text = result.display_text()
            if not text:
                record = (
                    self._history.get_record(task.ocr_record_id)
                    if task.ocr_record_id
                    else None
                )
                if record:
                    text = record.get("full_text") or ""
            if text.strip():
                entries.append((task.id, task.file_name, text))
        return entries

    def _show_amount_stats(self) -> None:
        selected = self._task_list.selected_task_ids()
        if len(selected) > 1:
            entries = self._collect_text_for_stats(selected)
            scope = f"选中的 {len(selected)} 张图片"
        elif len(selected) == 1:
            entries = self._collect_text_for_stats(selected)
            scope = "当前选中图片"
        else:
            entries = self._collect_text_for_stats(None)
            success = [t for t in self._tasks.list_tasks() if t.status == "success"]
            scope = f"全部已完成（{len(success)} 张）"

        if not entries:
            QMessageBox.information(
                self,
                "金额统计",
                "没有可用的识别结果。\n请先完成图片识别（状态为「已完成」）。",
            )
            return

        summary = summarize_batch(entries)
        dialog = AmountStatsDialog(summary, self)
        dialog.setWindowTitle(f"金额统计 — {scope}")
        dialog.exec()

    def _show_history(self) -> None:
        dialog = HistoryDialog(self._history, self._open_history_record, self)
        dialog.exec()

    def _open_history_record(self, record: dict) -> None:
        result = self._history.record_to_ocr_result(record)
        path = record.get("source_path")
        if path and Path(path).is_file():
            self._preview.show_image(path)
        self._current_result = result
        self._current_task_id = None
        self._display_result(result)

    def _show_about(self) -> None:
        from app import __version__

        QMessageBox.about(
            self,
            "关于 PaddleOCR 桌面工具",
            f"版本 {__version__}\n\n"
            "多图队列识别 · 图片本地保存 · 结果一一对应\n"
            "基于 PaddleOCR 3.x / PP-OCRv5 · PySide6\n\n"
            f"{app_config_summary()}",
        )

    def closeEvent(self, event) -> None:
        if self._queue.is_running:
            self._queue.stop()
        super().closeEvent(event)
