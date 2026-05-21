PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY
);

INSERT OR IGNORE INTO schema_version (version) VALUES (1);

CREATE TABLE IF NOT EXISTS ocr_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT NOT NULL UNIQUE,
    source_path TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_hash TEXT,
    status TEXT NOT NULL CHECK (status IN ('success', 'failed', 'cancelled')),
    error_message TEXT,
    full_text TEXT,
    line_count INTEGER NOT NULL DEFAULT 0,
    avg_score REAL,
    device TEXT,
    duration_ms INTEGER,
    json_path TEXT,
    image_path TEXT,
    thumbnail_path TEXT,
    batch_item_id INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ocr_records_created_at ON ocr_records(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ocr_records_status ON ocr_records(status);

CREATE TABLE IF NOT EXISTS ocr_result_lines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id INTEGER NOT NULL,
    line_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    score REAL,
    box_json TEXT,
    FOREIGN KEY (record_id) REFERENCES ocr_records(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_ocr_result_lines_record_id ON ocr_result_lines(record_id);

CREATE TABLE IF NOT EXISTS batch_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT NOT NULL UNIQUE,
    folder_path TEXT NOT NULL,
    total_count INTEGER NOT NULL DEFAULT 0,
    success_count INTEGER NOT NULL DEFAULT 0,
    failed_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL CHECK (status IN ('pending', 'running', 'completed', 'cancelled')),
    started_at TEXT,
    finished_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS batch_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    sort_order INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'running', 'success', 'failed', 'skipped')),
    record_id INTEGER,
    error_message TEXT,
    duration_ms INTEGER,
    FOREIGN KEY (job_id) REFERENCES batch_jobs(id) ON DELETE CASCADE,
    FOREIGN KEY (record_id) REFERENCES ocr_records(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_batch_items_job_id ON batch_items(job_id, sort_order);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
