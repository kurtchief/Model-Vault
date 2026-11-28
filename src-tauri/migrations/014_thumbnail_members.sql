ALTER TABLE generated_thumbnails RENAME TO generated_thumbnails_old;
CREATE TABLE generated_thumbnails(asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,cache_key TEXT NOT NULL,data TEXT NOT NULL,accessed INTEGER NOT NULL,PRIMARY KEY(asset_id,cache_key));
INSERT INTO generated_thumbnails SELECT asset_id,cache_key,data,accessed FROM generated_thumbnails_old;
DROP TABLE generated_thumbnails_old;
CREATE INDEX generated_thumbnail_access ON generated_thumbnails(accessed);
