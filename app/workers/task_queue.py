"""Serial OCR task queue — one predict at a time, isolated results per task."""

from __future__ import annotations

import logging
from collections import deque

from PySide6.QtCore import QObject, Signal

from app.core.ocr_service import OcrResultData
from app.db.task_repository import ImageTaskRepository
from app.workers.ocr_worker import OcrWorker

logger = logging.getLogger(__name__)


class OcrTaskQueue(QObject):
    """Process image tasks asynchronously without overlapping OCR calls."""

    task_progress = Signal(int, str)
    task_status_changed = Signal(int, str)
    task_finished = Signal(int, object)
    task_failed = Signal(int, str)
    queue_started = Signal()
    queue_finished = Signal()
    queue_stats = Signal(int, int)

    def __init__(
        self,
        task_repo: ImageTaskRepository,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._task_repo = task_repo
        self._pending: deque[int] = deque()
        self._worker: OcrWorker | None = None
        self._running = False
        self._stop_after_current = False
        self._total_in_batch = 0
        self._done_in_batch = 0

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def pending_count(self) -> int:
        return len(self._pending) + (1 if self._worker and self._worker.isRunning() else 0)

    def enqueue(self, task_ids: list[int], *, only_pending: bool = True) -> int:
        added = 0
        for tid in task_ids:
            task = self._task_repo.get_task(tid)
            if task is None:
                continue
            if only_pending and task.status not in ("pending", "failed"):
                continue
            if task.status == "failed":
                self._task_repo.update_status(tid, "pending", error_message=None)
            if tid not in self._pending:
                self._pending.append(tid)
                added += 1
        if added and not self._running:
            self._total_in_batch = added
            self._done_in_batch = 0
        elif added:
            self._total_in_batch += added
        self._emit_stats()
        if added and not self._running:
            self.start()
        return added

    def enqueue_all_pending(self) -> int:
        tasks = self._task_repo.list_by_status("pending")
        failed = self._task_repo.list_by_status("failed")
        ids = [t.id for t in tasks] + [t.id for t in failed]
        return self.enqueue(ids, only_pending=False)

    def start(self) -> None:
        if self._running:
            return
        if not self._pending:
            return
        self._running = True
        self._stop_after_current = False
        if self._total_in_batch == 0:
            self._total_in_batch = len(self._pending)
        self.queue_started.emit()
        self._process_next()

    def stop(self) -> None:
        self._stop_after_current = True
        self._pending.clear()
        if self._worker and self._worker.isRunning():
            self._worker.requestInterruption()
        else:
            self._finish_queue()

    def _process_next(self) -> None:
        if self._stop_after_current:
            self._finish_queue()
            return
        while self._pending:
            task_id = self._pending.popleft()
            task = self._task_repo.get_task(task_id)
            if task is None:
                continue
            if task.status not in ("pending", "failed", "running"):
                continue
            self._task_repo.update_status(task_id, "running")
            self.task_status_changed.emit(task_id, "running")
            self._start_worker(task_id, task.stored_path)
            return
        self._finish_queue()

    def _start_worker(self, task_id: int, image_path: str) -> None:
        self._worker = OcrWorker(task_id, image_path, self)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_ok.connect(self._on_success)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished.connect(self._on_worker_done)
        self._worker.start()

    def _on_progress(self, task_id: int, message: str) -> None:
        self.task_progress.emit(task_id, message)

    def _on_success(self, task_id: int, result: OcrResultData) -> None:
        try:
            self._task_repo.complete_with_result(task_id, result)
        except Exception:
            logger.exception("Failed to persist result for task %s", task_id)
            self._task_repo.update_status(
                task_id, "failed", error_message="保存结果失败"
            )
            self.task_failed.emit(task_id, "保存结果失败")
            return
        self.task_status_changed.emit(task_id, "success")
        self.task_finished.emit(task_id, result)
        self._done_in_batch += 1
        self._emit_stats()

    def _on_failed(self, task_id: int, message: str) -> None:
        self._task_repo.update_status(task_id, "failed", error_message=message)
        self.task_status_changed.emit(task_id, "failed")
        self.task_failed.emit(task_id, message)
        self._done_in_batch += 1
        self._emit_stats()

    def _on_worker_done(self) -> None:
        self._worker = None
        if self._stop_after_current:
            self._finish_queue()
            return
        self._process_next()

    def _finish_queue(self) -> None:
        was_running = self._running
        self._running = False
        self._stop_after_current = False
        self._pending.clear()
        self._total_in_batch = 0
        self._done_in_batch = 0
        self._emit_stats()
        if was_running:
            self.queue_finished.emit()

    def _emit_stats(self) -> None:
        pending = len(self._pending) + (
            1 if self._worker and self._worker.isRunning() else 0
        )
        self.queue_stats.emit(self._done_in_batch, self._total_in_batch)
