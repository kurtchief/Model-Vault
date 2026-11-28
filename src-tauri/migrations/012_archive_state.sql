CREATE TABLE archive_index_state(asset_id INTEGER PRIMARY KEY REFERENCES assets(id) ON DELETE CASCADE,size_bytes INTEGER,modified_at TEXT);
