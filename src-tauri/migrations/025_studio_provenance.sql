CREATE TABLE studio_runs (
    job_id TEXT PRIMARY KEY,
    source_asset_id INTEGER REFERENCES assets(id) ON DELETE SET NULL,
    source_sha256 TEXT NOT NULL,
    operation TEXT NOT NULL,
    parameters TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE studio_derivations (
    derived_asset_id INTEGER PRIMARY KEY REFERENCES assets(id) ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES studio_runs(job_id),
    sha256 TEXT NOT NULL
);
CREATE INDEX idx_studio_runs_source ON studio_runs(source_asset_id);
