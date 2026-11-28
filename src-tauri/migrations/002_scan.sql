ALTER TABLE file_locations ADD COLUMN available INTEGER NOT NULL DEFAULT 1;
ALTER TABLE file_locations ADD COLUMN seen_job INTEGER;
ALTER TABLE file_locations ADD COLUMN format TEXT NOT NULL DEFAULT '';
ALTER TABLE scan_jobs ADD COLUMN finished_at TEXT;
ALTER TABLE scan_jobs ADD COLUMN discovered INTEGER NOT NULL DEFAULT 0;
ALTER TABLE scan_jobs ADD COLUMN errors INTEGER NOT NULL DEFAULT 0;
CREATE TABLE scan_errors(id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL REFERENCES scan_jobs(id), path TEXT NOT NULL, message TEXT NOT NULL);
CREATE INDEX idx_scan_source ON file_locations(source_id,seen_job);
CREATE UNIQUE INDEX idx_active_scan ON scan_jobs(source_id) WHERE status IN ('running','cancelling');
