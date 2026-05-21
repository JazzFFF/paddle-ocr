-- v2: uploaded image tasks with stored files and OCR linkage

CREATE TABLE IF NOT EXISTS image_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uuid TEXT NOT NULL UNIQUE,
    original_path TEXT,
    stored_path TEXT NOT NULL,
    file_name TEXT NOT NULL,
    file_size INTEGER,
    status TEXT NOT NULL CHECK (
        status IN ('pending', 'running', 'success', 'failed', 'cancelled')
    ),
    error_message TEXT,
    ocr_record_id INTEGER,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (ocr_record_id) REFERENCES ocr_records(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_image_tasks_status ON image_tasks(status);
CREATE INDEX IF NOT EXISTS idx_image_tasks_created_at ON image_tasks(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_image_tasks_sort ON image_tasks(sort_order, id);

INSERT OR REPLACE INTO schema_version (version) VALUES (2);
