CREATE TABLE scheduled_scan_work (
    job_id INTEGER PRIMARY KEY REFERENCES scan_jobs(id) ON DELETE CASCADE
);

-- Preserve which jobs originated from the scheduler after the active-run marker
-- is removed, so bounded retries can resume saved work after an interruption.
INSERT OR IGNORE INTO scheduled_scan_work(job_id)
SELECT job_id FROM scheduled_scan_jobs;

CREATE INDEX idx_scan_jobs_scheduled_resume
    ON scan_jobs(source_id, status, id DESC);
