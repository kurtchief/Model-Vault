CREATE TABLE file_copy_plans (
    id INTEGER PRIMARY KEY,
    destination_root TEXT NOT NULL,
    project TEXT,
    folder_rule TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('prepared','running','complete','review','undone')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE file_copy_items (
    plan_id INTEGER NOT NULL REFERENCES file_copy_plans(id) ON DELETE CASCADE,
    asset_id INTEGER NOT NULL REFERENCES assets(id),
    source_path TEXT NOT NULL,
    destination_path TEXT NOT NULL,
    source_sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('pending','copying','complete','review','failed','undoing','undone')),
    error TEXT,
    PRIMARY KEY(plan_id,asset_id)
);
