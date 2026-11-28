CREATE INDEX IF NOT EXISTS idx_locations_source_seen ON file_locations(source_id,seen_job);
CREATE INDEX IF NOT EXISTS idx_locations_source_available_format ON file_locations(source_id,available,format);
CREATE INDEX IF NOT EXISTS idx_assets_name ON assets(display_name COLLATE NOCASE,id);
CREATE INDEX IF NOT EXISTS idx_scan_jobs_source ON scan_jobs(source_id,id DESC);
CREATE INDEX IF NOT EXISTS idx_scan_errors_job ON scan_errors(job_id);
CREATE INDEX IF NOT EXISTS idx_embeddings_profile ON semantic_embeddings(profile,asset_id);
