ALTER TABLE geometry_fingerprints ADD COLUMN source_sha256 TEXT NOT NULL DEFAULT '';
ALTER TABLE geometry_analysis_failures ADD COLUMN format TEXT NOT NULL DEFAULT '';
ALTER TABLE geometry_analysis_failures ADD COLUMN source_sha256 TEXT NOT NULL DEFAULT '';

-- Older results have no content identity, so force a safe reanalysis once.
DELETE FROM geometry_fingerprints;
DELETE FROM geometry_analysis_failures;
