ALTER TABLE file_copy_items ADD COLUMN undo_recovery_path TEXT;
ALTER TABLE file_copy_items ADD COLUMN undo_phase TEXT
    CHECK(undo_phase IS NULL OR undo_phase IN ('prepared','verified'));
