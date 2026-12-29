ALTER TABLE scan_schedules ADD COLUMN retry_attempt INTEGER NOT NULL DEFAULT 0
    CHECK(retry_attempt BETWEEN 0 AND 3);

CREATE TABLE scheduled_scan_jobs(
    job_id INTEGER PRIMARY KEY REFERENCES scan_jobs(id) ON DELETE CASCADE
);
