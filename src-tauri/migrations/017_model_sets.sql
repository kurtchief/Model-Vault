CREATE TABLE model_sets(id INTEGER PRIMARY KEY,name TEXT NOT NULL UNIQUE,description TEXT NOT NULL DEFAULT '',instructions TEXT NOT NULL DEFAULT '',source_url TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'planned');
CREATE TABLE model_set_items(set_id INTEGER NOT NULL REFERENCES model_sets(id) ON DELETE CASCADE,asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,quantity INTEGER NOT NULL DEFAULT 1 CHECK(quantity BETWEEN 1 AND 999),PRIMARY KEY(set_id,asset_id));
CREATE INDEX model_set_asset ON model_set_items(asset_id);
