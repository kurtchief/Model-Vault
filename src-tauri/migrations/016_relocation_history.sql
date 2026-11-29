CREATE TABLE relocation_history(id INTEGER PRIMARY KEY,asset_id INTEGER NOT NULL,location_id INTEGER NOT NULL,old_path TEXT NOT NULL,new_path TEXT NOT NULL,old_source_id INTEGER,new_source_id INTEGER,sha256 TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX relocation_history_asset ON relocation_history(asset_id,id);
CREATE INDEX file_relocation_hash ON file_locations(sha256,size_bytes,format);
