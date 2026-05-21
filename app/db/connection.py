"""SQLite connection and schema initialization."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.core.paths import get_db_path

_SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"
_MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
_connection: sqlite3.Connection | None = None


def get_connection() -> sqlite3.Connection:
    global _connection
    if _connection is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    return _connection


def init_database(db_path: Path | None = None) -> sqlite3.Connection:
    global _connection
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")

    schema_sql = _SCHEMA_FILE.read_text(encoding="utf-8")
    conn.executescript(schema_sql)
    conn.commit()
    _run_migrations(conn)

    _connection = conn
    return conn


def _schema_version(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
    if row is None or row[0] is None:
        return 0
    return int(row[0])


def _run_migrations(conn: sqlite3.Connection) -> None:
    version = _schema_version(conn)
    migrations = [
        (2, _MIGRATIONS_DIR / "v2_image_tasks.sql"),
    ]
    for target, sql_file in migrations:
        if version >= target:
            continue
        if sql_file.is_file():
            conn.executescript(sql_file.read_text(encoding="utf-8"))
            conn.commit()
            version = _schema_version(conn)


def close_database() -> None:
    global _connection
    if _connection is not None:
        _connection.close()
        _connection = None
