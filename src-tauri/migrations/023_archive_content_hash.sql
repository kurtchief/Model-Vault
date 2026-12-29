ALTER TABLE archive_index_state ADD COLUMN source_sha256 TEXT NOT NULL DEFAULT '';
ALTER TABLE archive_member_hashes ADD COLUMN archive_sha256 TEXT NOT NULL DEFAULT '';

-- Legacy archive caches have no content identity.
DELETE FROM archive_index_state;
DELETE FROM archive_members;
DELETE FROM archive_member_hashes;
DELETE FROM generated_thumbnails WHERE asset_id IN (
    SELECT asset_id FROM file_locations WHERE format IN ('zip','7z','rar')
);
DELETE FROM thumbnail_failures WHERE location_id IN (
    SELECT id FROM file_locations WHERE format IN ('zip','7z','rar')
);
