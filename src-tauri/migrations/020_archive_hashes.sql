CREATE TABLE archive_member_hashes (
 location_id INTEGER NOT NULL REFERENCES file_locations(id) ON DELETE CASCADE,
 entry_index INTEGER NOT NULL,
 archive_size INTEGER NOT NULL,
 archive_modified TEXT NOT NULL,
 name TEXT NOT NULL,
 size_bytes INTEGER NOT NULL,
 sha256 TEXT NOT NULL,
 PRIMARY KEY(location_id,entry_index)
);
CREATE INDEX archive_member_hash_lookup ON archive_member_hashes(sha256,size_bytes);
