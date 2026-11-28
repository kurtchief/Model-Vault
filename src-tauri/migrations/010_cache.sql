CREATE TABLE generated_thumbnails(asset_id INTEGER PRIMARY KEY REFERENCES assets(id) ON DELETE CASCADE,cache_key TEXT NOT NULL,data TEXT NOT NULL,accessed INTEGER NOT NULL);
CREATE INDEX idx_generated_access ON generated_thumbnails(accessed);
