"""Data access for OCR history and settings."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from app.core.layout_utils import attach_layout
from app.core.ocr_service import OcrLine, OcrResultData

from .connection import get_connection


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class SettingsRepository:
    def get(self, key: str) -> str | None:
        row = get_connection().execute(
            "SELECT value FROM app_settings WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else None

    def set(self, key: str, value: str) -> None:
        now = _now_iso()
        get_connection().execute(
            """
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (key, value, now),
        )
        get_connection().commit()


class HistoryRepository:
    def insert_result(self, result: OcrResultData) -> int:
        conn = get_connection()
        now = _now_iso()
        record_uuid = str(uuid.uuid4())
        path = result.source_path
        name = path.rsplit("\\", 1)[-1].rsplit("/", 1)[-1]
        full_text = result.display_text() if result.display_text() else result.full_text

        cursor = conn.execute(
            """
            INSERT INTO ocr_records (
                uuid, source_path, source_name, status, error_message,
                full_text, line_count, avg_score, device, duration_ms,
                json_path, image_path, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_uuid,
                path,
                name,
                result.status,
                result.error_message,
                full_text,
                len(result.lines),
                result.avg_score,
                result.device,
                result.duration_ms,
                result.json_path,
                result.image_path,
                now,
                now,
            ),
        )
        record_id = cursor.lastrowid

        for line in result.lines:
            box_json = json.dumps(line.box, ensure_ascii=False) if line.box else None
            conn.execute(
                """
                INSERT INTO ocr_result_lines (record_id, line_index, text, score, box_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (record_id, line.line_index, line.text, line.score, box_json),
            )

        conn.commit()
        return int(record_id)

    def update_result(self, record_id: int, result: OcrResultData) -> None:
        """Replace stored lines and full_text after user edits."""
        conn = get_connection()
        now = _now_iso()
        full_text = result.display_text() if result.display_text() else result.full_text
        conn.execute(
            """
            UPDATE ocr_records SET
                full_text = ?, line_count = ?, avg_score = ?, updated_at = ?
            WHERE id = ?
            """,
            (full_text, len(result.lines), result.avg_score, now, record_id),
        )
        conn.execute(
            "DELETE FROM ocr_result_lines WHERE record_id = ?", (record_id,)
        )
        for line in result.lines:
            box_json = json.dumps(line.box, ensure_ascii=False) if line.box else None
            conn.execute(
                """
                INSERT INTO ocr_result_lines (record_id, line_index, text, score, box_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (record_id, line.line_index, line.text, line.score, box_json),
            )
        conn.commit()

    def list_recent(self, limit: int = 50, keyword: str | None = None) -> list[dict[str, Any]]:
        conn = get_connection()
        if keyword:
            pattern = f"%{keyword}%"
            rows = conn.execute(
                """
                SELECT id, uuid, source_name, status, line_count, duration_ms, created_at,
                       substr(full_text, 1, 80) AS preview
                FROM ocr_records
                WHERE full_text LIKE ? OR source_name LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (pattern, pattern, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, uuid, source_name, status, line_count, duration_ms, created_at,
                       substr(full_text, 1, 80) AS preview
                FROM ocr_records
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_record(self, record_id: int) -> dict[str, Any] | None:
        conn = get_connection()
        row = conn.execute(
            "SELECT * FROM ocr_records WHERE id = ?", (record_id,)
        ).fetchone()
        if row is None:
            return None
        record = dict(row)
        lines = conn.execute(
            """
            SELECT line_index, text, score, box_json
            FROM ocr_result_lines
            WHERE record_id = ?
            ORDER BY line_index
            """,
            (record_id,),
        ).fetchall()
        record["lines"] = []
        for ln in lines:
            box = None
            if ln["box_json"]:
                try:
                    box = json.loads(ln["box_json"])
                except json.JSONDecodeError:
                    box = None
            record["lines"].append(
                {
                    "line_index": ln["line_index"],
                    "text": ln["text"],
                    "score": ln["score"],
                    "box": box,
                }
            )
        return record

    def delete_record(self, record_id: int) -> None:
        get_connection().execute("DELETE FROM ocr_records WHERE id = ?", (record_id,))
        get_connection().commit()

    def record_to_ocr_result(self, record: dict[str, Any]) -> OcrResultData:
        lines = [
            OcrLine(
                line_index=ln["line_index"],
                text=ln["text"],
                score=ln["score"],
                box=ln.get("box"),
            )
            for ln in record.get("lines", [])
        ]
        result = OcrResultData(
            source_path=record["source_path"],
            status=record["status"],
            lines=lines,
            full_text=record.get("full_text") or "",
            avg_score=record.get("avg_score"),
            device=record.get("device") or "cpu",
            duration_ms=record.get("duration_ms") or 0,
            json_path=record.get("json_path"),
            image_path=record.get("image_path"),
            error_message=record.get("error_message"),
        )
        attach_layout(result)
        return result
