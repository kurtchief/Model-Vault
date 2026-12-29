CREATE TABLE scan_work_items (
    job_id INTEGER NOT NULL REFERENCES scan_jobs(id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('directory', 'file')),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending', 'done', 'failed', 'missing')),
    size_bytes INTEGER,
    modified_at TEXT,
    PRIMARY KEY(job_id, path)
);
CREATE INDEX idx_scan_work_pending
    ON scan_work_items(job_id, kind, status, path);
