ALTER TABLE sources ADD COLUMN include_subfolders INTEGER NOT NULL DEFAULT 1 CHECK(include_subfolders IN (0,1));
