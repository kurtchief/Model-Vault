CREATE TABLE archive_members(archive_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,entry_index INTEGER NOT NULL,name TEXT NOT NULL,size_bytes INTEGER NOT NULL,safe INTEGER NOT NULL,model INTEGER NOT NULL,PRIMARY KEY(archive_id,entry_index));
CREATE INDEX idx_archive_member_name ON archive_members(name);
