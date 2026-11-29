CREATE TABLE thumbnail_failures(location_id INTEGER PRIMARY KEY REFERENCES file_locations(id) ON DELETE CASCADE, cache_key TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 1, error TEXT NOT NULL, retry_at INTEGER NOT NULL);
CREATE INDEX thumbnail_retry ON thumbnail_failures(retry_at);
