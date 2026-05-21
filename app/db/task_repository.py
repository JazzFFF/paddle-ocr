"""Image task persistence (upload list + OCR linkage)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.core.layout_utils import attach_layout
from app.core.ocr_service import OcrLine, OcrResultData

from .connection import get_connection
from .repository import HistoryRepository


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


_STATUS_LABELS = {
    "pending": "待识别",
    "running": "识别中",
    "success": "已完成",
    "failed": "失败",
    "cancelled": "已取消",
}


@dataclass
class ImageTaskRecord:
    id: int
    uuid: str
    original_path: str | None
    stored_path: str
    file_name: str
    file_size: int | None
    status: str
    error_message: str | None
    ocr_record_id: int | None
    sort_order: int
    created_at: str
    updated_at: str

    @property
    def status_label(self) -> str:
        return _STATUS_LABELS.get(self.status, self.status)


class ImageTaskRepository:
    def __init__(self, history_repo: HistoryRepository | None = None) -> None:
        self._history = history_repo or HistoryRepository()

    def create_task(
        self,
        *,
        task_uuid: str,
        stored_path: str,
        file_name: str,
        original_path: str | None = None,
        file_size: int | None = None,
        file_hash: str | None = None,
    ) -> ImageTaskRecord:
        conn = get_connection()
        now = _now_iso()
        max_order = conn.execute(
            "SELECT COALESCE(MAX(sort_order), -1) FROM image_tasks"
        ).fetchone()[0]
        sort_order = int(max_order) + 1

        cursor = conn.execute(
            """
            INSERT INTO image_tasks (
                uuid, original_path, stored_path, file_name, file_size,
                status, sort_order, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?)
            """,
            (
                task_uuid,
                original_path,
                stored_path,
                file_name,
                file_size,
                sort_order,
                now,
                now,
            ),
        )
        conn.commit()
        return self.get_task(int(cursor.lastrowid))

    def get_task(self, task_id: int) -> ImageTaskRecord | None:
        row = get_connection().execute(
            "SELECT * FROM image_tasks WHERE id = ?", (task_id,)
        ).fetchone()
        return self._row_to_task(row) if row else None

    def list_tasks(self, limit: int = 500) -> list[ImageTaskRecord]:
        rows = get_connection().execute(
            """
            SELECT * FROM image_tasks
            ORDER BY sort_order ASC, id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [self._row_to_task(row) for row in rows]

    def reset_stale_running(self) -> int:
        """Reset tasks stuck in 'running' after app crash."""
        conn = get_connection()
        now = _now_iso()
        cursor = conn.execute(
            """
            UPDATE image_tasks
            SET status = 'pending', error_message = NULL, updated_at = ?
            WHERE status = 'running'
            """,
            (now,),
        )
        conn.commit()
        return int(cursor.rowcount)

    def list_by_status(self, status: str) -> list[ImageTaskRecord]:
        rows = get_connection().execute(
            """
            SELECT * FROM image_tasks
            WHERE status = ?
            ORDER BY sort_order ASC, id ASC
            """,
            (status,),
        ).fetchall()
        return [self._row_to_task(row) for row in rows]

    def update_status(
        self,
        task_id: int,
        status: str,
        *,
        error_message: str | None = None,
        ocr_record_id: int | None = None,
    ) -> None:
        conn = get_connection()
        fields = ["status = ?", "updated_at = ?"]
        values: list[Any] = [status, _now_iso()]
        if error_message is not None:
            fields.append("error_message = ?")
            values.append(error_message)
        if ocr_record_id is not None:
            fields.append("ocr_record_id = ?")
            values.append(ocr_record_id)
        values.append(task_id)
        conn.execute(
            f"UPDATE image_tasks SET {', '.join(fields)} WHERE id = ?",
            values,
        )
        conn.commit()

    def complete_with_result(
        self, task_id: int, result: OcrResultData
    ) -> int | None:
        """Save OCR result and link to task. Returns ocr_record_id."""
        task = self.get_task(task_id)
        if task is None:
            return None
        result.source_path = task.stored_path
        if result.status == "success":
            record_id = self._history.insert_result(result)
            self.update_status(
                task_id, "success", ocr_record_id=record_id, error_message=None
            )
            return record_id
        self.update_status(
            task_id, "failed", error_message=result.error_message or "识别失败"
        )
        return None

    def load_ocr_result(self, task: ImageTaskRecord) -> OcrResultData | None:
        if task.ocr_record_id is None:
            return None
        record = self._history.get_record(task.ocr_record_id)
        if record is None:
            return None
        result = self._history.record_to_ocr_result(record)
        result.task_id = task.id
        result.source_path = task.stored_path
        return result

    def delete_task(self, task_id: int, *, remove_file: bool = False) -> None:
        task = self.get_task(task_id)
        if task is None:
            return
        if remove_file:
            from pathlib import Path

            try:
                Path(task.stored_path).unlink(missing_ok=True)
            except OSError:
                pass
        get_connection().execute("DELETE FROM image_tasks WHERE id = ?", (task_id,))
        get_connection().commit()

    def reset_pending(self, task_ids: list[int]) -> None:
        for tid in task_ids:
            self.update_status(tid, "pending", error_message=None)

    @staticmethod
    def _row_to_task(row) -> ImageTaskRecord:
        data = dict(row)
        return ImageTaskRecord(
            id=int(data["id"]),
            uuid=data["uuid"],
            original_path=data.get("original_path"),
            stored_path=data["stored_path"],
            file_name=data["file_name"],
            file_size=data.get("file_size"),
            status=data["status"],
            error_message=data.get("error_message"),
            ocr_record_id=data.get("ocr_record_id"),
            sort_order=int(data.get("sort_order") or 0),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
        )
