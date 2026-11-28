ALTER TABLE filament ADD COLUMN low_stock REAL NOT NULL DEFAULT 100 CHECK(low_stock>=0);
ALTER TABLE print_history ADD COLUMN estimated_grams REAL NOT NULL DEFAULT 0;
ALTER TABLE print_history ADD COLUMN estimated_minutes REAL NOT NULL DEFAULT 0;
CREATE TABLE print_materials(job_id INTEGER NOT NULL REFERENCES print_history(id) ON DELETE CASCADE,spool_id INTEGER REFERENCES filament(id) ON DELETE SET NULL,spool_name TEXT NOT NULL,grams REAL NOT NULL CHECK(grams>=0),rate REAL NOT NULL CHECK(rate>=0),PRIMARY KEY(job_id,spool_name,spool_id));
CREATE TABLE print_corrections(id INTEGER PRIMARY KEY,job_id INTEGER NOT NULL REFERENCES print_history(id),old_values TEXT NOT NULL,new_values TEXT NOT NULL,reason TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
INSERT INTO print_materials(job_id,spool_id,spool_name,grams,rate) SELECT id,filament_id,filament_name,grams,CASE WHEN grams>0 THEN cost*1000/grams ELSE 0 END FROM print_history WHERE status IN ('completed','failed','cancelled') AND filament_id IS NOT NULL;
