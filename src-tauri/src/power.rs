use super::{db_err, Database};
use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use std::{fs, io::Read, path::Path};
use tauri::State;
#[derive(Serialize)]
pub struct Extras {
    companions: Vec<(i64, String, String)>,
    versions: Vec<(i64, String, String)>,
}
#[tauri::command]
pub fn model_extras(id: i64, db: State<'_, Database>) -> Result<Extras, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c
        .prepare("SELECT id,path,label FROM companions WHERE asset_id=?1 ORDER BY id")
        .map_err(db_err)?;
    let companions = s
        .query_map([id], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    let mut s=c.prepare("SELECT related_id,display_name,label FROM model_versions JOIN assets ON assets.id=related_id WHERE asset_id=?1").map_err(db_err)?;
    let versions = s
        .query_map([id], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(Extras {
        companions,
        versions,
    })
}
#[tauri::command]
pub fn add_companion(
    id: i64,
    path: String,
    label: String,
    db: State<'_, Database>,
) -> Result<(), String> {
    let p = Path::new(&path);
    if !p.is_absolute()
        || !p.is_file()
        || label.len() > 200
        || !matches!(
            p.extension()
                .and_then(|x| x.to_str())
                .unwrap_or("")
                .to_ascii_lowercase()
                .as_str(),
            "pdf" | "txt" | "md" | "png" | "jpg" | "jpeg" | "webp"
        )
    {
        return Err("Select an absolute document or image path".into());
    }
    let p = fs::canonicalize(p).map_err(db_err)?;
    db.0.lock()
        .map_err(db_err)?
        .execute(
            "INSERT INTO companions(asset_id,path,label) VALUES(?1,?2,?3)",
            params![id, p.to_string_lossy(), label],
        )
        .map_err(db_err)?;
    Ok(())
}

fn unlink_companion(
    connection: &rusqlite::Connection,
    asset_id: i64,
    companion_id: i64,
) -> Result<(), String> {
    let removed = connection
        .execute(
            "DELETE FROM companions WHERE id=?1 AND asset_id=?2",
            params![companion_id, asset_id],
        )
        .map_err(db_err)?;
    if removed == 0 {
        return Err("Companion link not found for this model".into());
    }
    Ok(())
}

fn rename_companion(
    connection: &rusqlite::Connection,
    asset_id: i64,
    companion_id: i64,
    label: &str,
) -> Result<(), String> {
    if label.len() > 200 {
        return Err("Companion label exceeds 200 bytes".into());
    }
    let updated = connection
        .execute(
            "UPDATE companions SET label=?1 WHERE id=?2 AND asset_id=?3",
            params![label, companion_id, asset_id],
        )
        .map_err(db_err)?;
    if updated == 0 {
        return Err("Companion link not found for this model".into());
    }
    Ok(())
}

#[tauri::command]
pub fn remove_companion(
    asset_id: i64,
    companion_id: i64,
    db: State<'_, Database>,
) -> Result<(), String> {
    let connection = db.0.lock().map_err(db_err)?;
    unlink_companion(&connection, asset_id, companion_id)
}

#[tauri::command]
pub fn rename_companion_label(
    asset_id: i64,
    companion_id: i64,
    label: String,
    db: State<'_, Database>,
) -> Result<(), String> {
    let connection = db.0.lock().map_err(db_err)?;
    rename_companion(&connection, asset_id, companion_id, &label)
}
#[tauri::command]
pub fn link_version(
    id: i64,
    related: i64,
    label: String,
    db: State<'_, Database>,
) -> Result<(), String> {
    let connection = db.0.lock().map_err(db_err)?;
    link_version_inner(&connection, id, related, &label)
}

fn link_version_inner(
    connection: &rusqlite::Connection,
    id: i64,
    related: i64,
    label: &str,
) -> Result<(), String> {
    if label.len() > 200 || id == related {
        return Err("Invalid version link".into());
    }
    connection
        .execute("INSERT INTO model_versions VALUES(?1,?2,?3) ON CONFLICT(asset_id,related_id) DO UPDATE SET label=excluded.label",params![id,related,label])
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn unlink_version(id: i64, related: i64, db: State<'_, Database>) -> Result<(), String> {
    let connection = db.0.lock().map_err(db_err)?;
    unlink_version_inner(&connection, id, related)
}

fn unlink_version_inner(
    connection: &rusqlite::Connection,
    id: i64,
    related: i64,
) -> Result<(), String> {
    connection
        .execute(
            "DELETE FROM model_versions WHERE asset_id=?1 AND related_id=?2",
            params![id, related],
        )
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn set_custom_thumbnail(id: i64, path: String, db: State<'_, Database>) -> Result<(), String> {
    let mut data = Vec::new();
    fs::File::open(path)
        .map_err(db_err)?
        .take(4 * 1024 * 1024 + 1)
        .read_to_end(&mut data)
        .map_err(db_err)?;
    if data.len() > 4 * 1024 * 1024 {
        return Err("Thumbnail exceeds 4 MiB".into());
    }
    let mime = if data.starts_with(b"\x89PNG\r\n\x1a\n") {
        "image/png"
    } else if data.starts_with(&[255, 216, 255]) {
        "image/jpeg"
    } else {
        return Err("Use PNG or JPEG".into());
    };
    db.0.lock().map_err(db_err)?.execute("INSERT INTO custom_thumbnails VALUES(?1,?2,?3) ON CONFLICT(asset_id) DO UPDATE SET mime=excluded.mime,data=excluded.data",params![id,mime,data]).map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn custom_thumbnail(
    id: i64,
    db: State<'_, Database>,
) -> Result<Option<(String, Vec<u8>)>, String> {
    db.0.lock()
        .map_err(db_err)?
        .query_row(
            "SELECT mime,data FROM custom_thumbnails WHERE asset_id=?1",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .optional()
        .map_err(db_err)
}
#[tauri::command]
pub fn clear_custom_thumbnail(id: i64, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock()
        .map_err(db_err)?
        .execute("DELETE FROM custom_thumbnails WHERE asset_id=?1", [id])
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn batch_metadata(
    ids: Vec<i64>,
    favorite: Option<bool>,
    tag: Option<i64>,
    collection: Option<i64>,
    db: State<'_, Database>,
) -> Result<(), String> {
    let mut c = db.0.lock().map_err(db_err)?;
    batch_metadata_with(&mut c, &ids, favorite, tag, collection)
}
fn batch_metadata_with(
    c: &mut Connection,
    ids: &[i64],
    favorite: Option<bool>,
    tag: Option<i64>,
    collection: Option<i64>,
) -> Result<(), String> {
    if ids.is_empty() || ids.len() > 1000 {
        return Err("Select 1–1000 models".into());
    }
    if favorite.is_none() && tag.is_none() && collection.is_none() {
        return Err("Choose at least one metadata change".into());
    }
    let mut unique = std::collections::HashSet::with_capacity(ids.len());
    if ids.iter().any(|id| *id <= 0 || !unique.insert(*id)) {
        return Err("Model selection contains an invalid or repeated ID".into());
    }
    let tx = c.transaction().map_err(db_err)?;
    for id in ids {
        let exists: bool = tx
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM assets WHERE id=?1)",
                [id],
                |row| row.get(0),
            )
            .map_err(db_err)?;
        if !exists {
            return Err("One or more selected models no longer exist".into());
        }
    }
    if let Some(tag_id) = tag {
        let exists: bool = tx
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM tags WHERE id=?1)",
                [tag_id],
                |row| row.get(0),
            )
            .map_err(db_err)?;
        if !exists {
            return Err("Selected tag no longer exists".into());
        }
    }
    if let Some(collection_id) = collection {
        let exists: bool = tx
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM collections WHERE id=?1)",
                [collection_id],
                |row| row.get(0),
            )
            .map_err(db_err)?;
        if !exists {
            return Err("Selected collection no longer exists".into());
        }
    }
    for id in ids {
        if let Some(v) = favorite {
            tx.execute("UPDATE assets SET favorite=?1 WHERE id=?2", params![v, id])
                .map_err(db_err)?;
        }
        if let Some(v) = tag {
            tx.execute(
                "INSERT OR IGNORE INTO asset_tags VALUES(?1,?2)",
                params![id, v],
            )
            .map_err(db_err)?;
        }
        if let Some(v) = collection {
            tx.execute(
                "INSERT OR IGNORE INTO collection_items VALUES(?1,?2)",
                params![v, id],
            )
            .map_err(db_err)?;
        }
    }
    tx.commit().map_err(db_err)
}

#[cfg(test)]
mod batch_metadata_tests {
    use super::batch_metadata_with;
    use rusqlite::Connection;

    fn connection() -> Connection {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch(
            "PRAGMA foreign_keys=ON;
             CREATE TABLE assets(id INTEGER PRIMARY KEY, favorite INTEGER NOT NULL DEFAULT 0);
             CREATE TABLE tags(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
             CREATE TABLE asset_tags(asset_id INTEGER NOT NULL REFERENCES assets(id), tag_id INTEGER NOT NULL REFERENCES tags(id), PRIMARY KEY(asset_id,tag_id));
             CREATE TABLE collections(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
             CREATE TABLE collection_items(collection_id INTEGER NOT NULL REFERENCES collections(id), asset_id INTEGER NOT NULL REFERENCES assets(id), PRIMARY KEY(collection_id,asset_id));
             INSERT INTO assets(id) VALUES(1),(2);
             INSERT INTO tags(id,name) VALUES(5,'tag');
             INSERT INTO collections(id,name) VALUES(7,'collection');",
        )
        .unwrap();
        c
    }

    #[test]
    fn applies_favorite_tag_and_collection_to_all_selected_models() {
        let mut c = connection();
        batch_metadata_with(&mut c, &[1, 2], Some(true), Some(5), Some(7)).unwrap();

        let favorites: i64 = c
            .query_row("SELECT count(*) FROM assets WHERE favorite=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        let tags: i64 = c
            .query_row("SELECT count(*) FROM asset_tags", [], |row| row.get(0))
            .unwrap();
        let collection_items: i64 = c
            .query_row("SELECT count(*) FROM collection_items", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!((favorites, tags, collection_items), (2, 2, 2));
    }

    #[test]
    fn missing_selected_model_rolls_back_the_whole_batch() {
        let mut c = connection();
        let error = batch_metadata_with(&mut c, &[1, 99], Some(true), None, None).unwrap_err();

        let favorites: i64 = c
            .query_row("SELECT count(*) FROM assets WHERE favorite=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(error, "One or more selected models no longer exist");
        assert_eq!(favorites, 0);
    }

    #[test]
    fn stale_group_reference_or_invalid_selection_makes_no_changes() {
        let mut c = connection();
        let error = batch_metadata_with(&mut c, &[1, 2], Some(true), Some(404), None).unwrap_err();
        assert_eq!(error, "Selected tag no longer exists");

        let duplicate_error =
            batch_metadata_with(&mut c, &[1, 1], Some(true), None, None).unwrap_err();
        assert_eq!(
            duplicate_error,
            "Model selection contains an invalid or repeated ID"
        );

        let favorites: i64 = c
            .query_row("SELECT count(*) FROM assets WHERE favorite=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(favorites, 0);
    }
}

#[tauri::command]
pub fn library_statistics(db: State<'_, Database>) -> Result<Vec<(String, i64, i64)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT format,count(*),coalesce(sum(size_bytes),0) FROM file_locations WHERE available=1 AND source_id IS NOT NULL GROUP BY format ORDER BY count(*) DESC").map_err(db_err)?;
    let rows = s
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn backup_catalog(path: String, db: State<'_, Database>) -> Result<(), String> {
    let p = Path::new(&path);
    if !p.is_absolute() || p.exists() || p.extension().and_then(|x| x.to_str()) != Some("db") {
        return Err("Choose a new absolute .db backup path".into());
    }
    db.0.lock()
        .map_err(db_err)?
        .execute("VACUUM INTO ?1", [path])
        .map_err(db_err)?;
    Ok(())
}
#[derive(Serialize, Deserialize)]
struct Metadata {
    id: i64,
    name: String,
    description: String,
    notes: String,
    favorite: bool,
}
#[tauri::command]
pub fn export_metadata(path: String, db: State<'_, Database>) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c
        .prepare("SELECT id,display_name,description,notes,favorite FROM assets ORDER BY id")
        .map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(Metadata {
                id: r.get(0)?,
                name: r.get(1)?,
                description: r.get(2)?,
                notes: r.get(3)?,
                favorite: r.get(4)?,
            })
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    let bytes = serde_json::to_vec_pretty(&rows).map_err(db_err)?;
    super::file_safety::write_new_file(Path::new(&path), &bytes)
}

#[cfg(test)]
mod companion_relationship_tests {
    use super::{rename_companion, unlink_companion};
    use rusqlite::Connection;
    use std::{
        fs,
        io::Write,
        path::PathBuf,
        time::{SystemTime, UNIX_EPOCH},
    };

    struct CompanionFixture(PathBuf);

    impl CompanionFixture {
        fn create() -> Self {
            let stamp = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos();
            let path = std::env::temp_dir().join(format!(
                "modelvault-companion-fixture-{}-{stamp}.txt",
                std::process::id()
            ));
            let mut file = fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(&path)
                .unwrap();
            file.write_all(b"disposable companion bytes").unwrap();
            Self(path)
        }

        fn path(&self) -> &std::path::Path {
            &self.0
        }
    }

    impl Drop for CompanionFixture {
        fn drop(&mut self) {
            let _ = fs::remove_file(&self.0);
        }
    }

    fn catalog() -> Connection {
        let connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch(
                "CREATE TABLE companions(
                    id INTEGER PRIMARY KEY,
                    asset_id INTEGER NOT NULL,
                    path TEXT NOT NULL,
                    label TEXT NOT NULL
                 );
                 INSERT INTO companions VALUES(10,1,'/fixture/guide.pdf','Guide');
                 INSERT INTO companions VALUES(11,2,'/fixture/notes.txt','Notes');",
            )
            .unwrap();
        connection
    }

    #[test]
    fn companion_unlink_is_scoped_to_its_model() {
        let connection = catalog();
        assert!(unlink_companion(&connection, 2, 10).is_err());

        let count: i64 = connection
            .query_row("SELECT count(*) FROM companions WHERE id=10", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(count, 1);

        unlink_companion(&connection, 1, 10).unwrap();
        let remaining: i64 = connection
            .query_row("SELECT count(*) FROM companions", [], |row| row.get(0))
            .unwrap();
        assert_eq!(remaining, 1);
    }

    #[test]
    fn companion_unlink_preserves_the_underlying_file() {
        let connection = catalog();
        let fixture = CompanionFixture::create();
        let path = fixture.path().to_string_lossy().into_owned();
        connection
            .execute("INSERT INTO companions VALUES(12,1,?1,'Fixture')", [&path])
            .unwrap();

        assert!(unlink_companion(&connection, 2, 12).is_err());
        assert_eq!(
            fs::read(fixture.path()).unwrap(),
            b"disposable companion bytes"
        );
        unlink_companion(&connection, 1, 12).unwrap();
        assert_eq!(
            fs::read(fixture.path()).unwrap(),
            b"disposable companion bytes"
        );
        let remaining: i64 = connection
            .query_row("SELECT count(*) FROM companions WHERE id=12", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(remaining, 0);
    }

    #[test]
    fn companion_label_edit_is_scoped_and_bounded() {
        let connection = catalog();
        assert!(rename_companion(&connection, 2, 10, "Changed").is_err());
        assert!(rename_companion(&connection, 1, 10, &"x".repeat(201)).is_err());

        rename_companion(&connection, 1, 10, "Assembly guide").unwrap();
        let label: String = connection
            .query_row("SELECT label FROM companions WHERE id=10", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(label, "Assembly guide");
    }
}

#[cfg(test)]
mod version_relationship_tests {
    use super::{link_version_inner, unlink_version_inner};
    use rusqlite::Connection;

    fn catalog() -> Connection {
        let connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch(
                "PRAGMA foreign_keys=ON;
                 CREATE TABLE assets(id INTEGER PRIMARY KEY, display_name TEXT NOT NULL);
                 INSERT INTO assets VALUES(1,'Model A'),(2,'Model B'),(3,'Model C');
                 CREATE TABLE model_versions(
                    asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
                    related_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,
                    label TEXT NOT NULL,
                    PRIMARY KEY(asset_id,related_id),
                    CHECK(asset_id<>related_id)
                 );",
            )
            .unwrap();
        connection
    }

    #[test]
    fn version_links_reject_self_and_oversized_labels_and_update_labels() {
        let connection = catalog();
        assert!(link_version_inner(&connection, 1, 1, "Self").is_err());
        assert!(link_version_inner(&connection, 1, 2, &"x".repeat(201)).is_err());
        assert!(link_version_inner(&connection, 99, 2, "Missing asset").is_err());

        link_version_inner(&connection, 1, 2, "Revision").unwrap();
        link_version_inner(&connection, 1, 2, "Updated revision").unwrap();
        let (count, label): (i64, String) = connection
            .query_row(
                "SELECT count(*),max(label) FROM model_versions WHERE asset_id=1 AND related_id=2",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!(count, 1);
        assert_eq!(label, "Updated revision");
    }

    #[test]
    fn unlink_removes_only_the_selected_direction_and_asset_delete_cascades() {
        let connection = catalog();
        link_version_inner(&connection, 1, 2, "A to B").unwrap();
        link_version_inner(&connection, 2, 1, "B to A").unwrap();
        link_version_inner(&connection, 1, 3, "A to C").unwrap();

        unlink_version_inner(&connection, 1, 2).unwrap();
        let remaining: Vec<(i64, i64)> = connection
            .prepare("SELECT asset_id,related_id FROM model_versions ORDER BY asset_id,related_id")
            .unwrap()
            .query_map([], |row| Ok((row.get(0)?, row.get(1)?)))
            .unwrap()
            .collect::<Result<_, _>>()
            .unwrap();
        assert_eq!(remaining, vec![(1, 3), (2, 1)]);

        connection
            .execute("DELETE FROM assets WHERE id=1", [])
            .unwrap();
        let left: i64 = connection
            .query_row("SELECT count(*) FROM model_versions", [], |row| row.get(0))
            .unwrap();
        assert_eq!(left, 0);
    }
}
