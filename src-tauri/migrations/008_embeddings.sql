CREATE TABLE semantic_embeddings(asset_id INTEGER PRIMARY KEY REFERENCES assets(id) ON DELETE CASCADE,profile TEXT NOT NULL,fingerprint TEXT NOT NULL,vector TEXT NOT NULL);
