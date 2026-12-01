CREATE TABLE geometry_fingerprints (
 location_id INTEGER NOT NULL REFERENCES file_locations(id) ON DELETE CASCADE,
 algorithm INTEGER NOT NULL,
 size_bytes INTEGER NOT NULL,
 modified_at TEXT NOT NULL,
 format TEXT NOT NULL,
 triangle_count INTEGER NOT NULL CHECK(triangle_count > 0),
 fingerprint TEXT NOT NULL,
 descriptor TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(location_id,algorithm)
);
CREATE INDEX geometry_fingerprint_match ON geometry_fingerprints(algorithm,fingerprint);
CREATE TABLE geometry_analysis_failures (
 location_id INTEGER NOT NULL REFERENCES file_locations(id) ON DELETE CASCADE,
 algorithm INTEGER NOT NULL,
 size_bytes INTEGER NOT NULL,
 modified_at TEXT NOT NULL,
 message TEXT NOT NULL,
 PRIMARY KEY(location_id,algorithm)
);
