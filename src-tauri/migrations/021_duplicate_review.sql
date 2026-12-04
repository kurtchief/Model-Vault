CREATE TABLE duplicate_review_decisions (
 left_location INTEGER NOT NULL REFERENCES file_locations(id) ON DELETE CASCADE,
 right_location INTEGER NOT NULL REFERENCES file_locations(id) ON DELETE CASCADE,
 left_identity TEXT NOT NULL,
 right_identity TEXT NOT NULL,
 decision TEXT NOT NULL CHECK(decision IN ('reviewed','keep_both')),
 PRIMARY KEY(left_location,right_location)
);
CREATE TABLE duplicate_metadata_operations (
 id INTEGER PRIMARY KEY,
 target_asset INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
 source_asset INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
 before_json TEXT NOT NULL,
 after_json TEXT NOT NULL,
 undone INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
