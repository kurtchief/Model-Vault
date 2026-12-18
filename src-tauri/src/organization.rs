use super::{db_err, Database};
use icu_casemap::CaseMapper;
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};
use tauri::State;
use unicode_normalization::UnicodeNormalization;

pub fn normalize_search_text(text: &str) -> String {
    if text.is_ascii() {
        return text.to_ascii_lowercase();
    }
    let canonical: String = text.nfc().collect();
    let folded = CaseMapper::new().fold_string(&canonical);
    folded.nfc().collect()
}

pub fn register_search_functions(conn: &Connection) -> Result<(), String> {
    use rusqlite::functions::FunctionFlags;
    conn.create_scalar_function(
        "unicode_lower",
        1,
        FunctionFlags::SQLITE_UTF8
            | FunctionFlags::SQLITE_DETERMINISTIC
            | FunctionFlags::SQLITE_INNOCUOUS,
        |context| {
            let value: Option<String> = context.get(0)?;
            Ok(value.map(|text| normalize_search_text(&text)))
        },
    )
    .map_err(db_err)
}

const SEARCH_TEXT: &str = "(?1='' OR instr(unicode_lower(a.display_name),unicode_lower(?1))>0 OR instr(unicode_lower(f.path),unicode_lower(?1))>0 OR instr(unicode_lower(a.notes),unicode_lower(?1))>0 OR instr(unicode_lower(a.description),unicode_lower(?1))>0 OR EXISTS(SELECT 1 FROM asset_tags at JOIN tags t ON t.id=at.tag_id WHERE at.asset_id=a.id AND instr(unicode_lower(t.name),unicode_lower(?1))>0))";
#[derive(Deserialize, Serialize, Default)]
#[serde(default)]
pub struct Filters {
    query: String,
    format: String,
    source_id: Option<i64>,
    availability: String,
    min_bytes: Option<i64>,
    max_bytes: Option<i64>,
    favorite: bool,
    tag_id: Option<i64>,
    collection_id: Option<i64>,
    sort: String,
    archives: String,
    folder: String,
    set_id: Option<i64>,
}
#[derive(Serialize)]
pub struct Model {
    id: i64,
    name: String,
    path: String,
    format: String,
    size_bytes: Option<i64>,
    modified_at: Option<String>,
    available: bool,
    favorite: bool,
    location_id: i64,
    thumbnail_revision: i64,
    archive_source_hash: Option<String>,
}
#[derive(Serialize)]
pub struct Page {
    total: i64,
    models: Vec<Model>,
}
#[tauri::command]
pub fn search_library(
    filters: Filters,
    offset: u32,
    page_size: Option<u32>,
    db: State<'_, Database>,
) -> Result<Page, String> {
    let c = db.0.lock().map_err(db_err)?;
    search_library_query(&c, filters, offset, page_size)
}

fn search_library_query(
    c: &Connection,
    filters: Filters,
    offset: u32,
    page_size: Option<u32>,
) -> Result<Page, String> {
    let predicate = format!(" FROM file_locations f JOIN assets a ON a.id=f.asset_id WHERE f.source_id IS NOT NULL AND {SEARCH_TEXT} AND (?2='' OR f.format=?2) AND (?3 IS NULL OR f.source_id=?3) AND (?4='' OR (?4='available' AND f.available=1) OR (?4='missing' AND f.available=0)) AND (?5 IS NULL OR f.size_bytes>=?5) AND (?6 IS NULL OR f.size_bytes<=?6) AND (?7=0 OR a.favorite=1) AND (?8 IS NULL OR EXISTS(SELECT 1 FROM asset_tags WHERE asset_id=a.id AND tag_id=?8)) AND (?9 IS NULL OR EXISTS(SELECT 1 FROM collection_items WHERE asset_id=a.id AND collection_id=?9)) AND (?10='all' OR (f.format NOT IN ('zip','7z','rar')) OR (?10<>'hide' AND (NOT EXISTS(SELECT 1 FROM archive_index_state s WHERE s.asset_id=a.id AND s.size_bytes IS f.size_bytes AND s.modified_at IS f.modified_at) OR EXISTS(SELECT 1 FROM archive_members m WHERE m.archive_id=a.id AND m.model=1))))");
    let predicate=format!("{predicate} AND (?11=\'\' OR substr(unicode_lower(replace(f.path,char(92),\'/\')),1,length(unicode_lower(?11)))=unicode_lower(?11))");
    let predicate=format!("{predicate} AND (?12 IS NULL OR EXISTS(SELECT 1 FROM model_set_items i WHERE i.asset_id=a.id AND i.set_id=?12))");
    let args = params![
        filters.query,
        filters.format,
        filters.source_id,
        filters.availability,
        filters.min_bytes,
        filters.max_bytes,
        filters.favorite,
        filters.tag_id,
        filters.collection_id,
        filters.archives,
        filters.folder,
        filters.set_id
    ];
    let total = c
        .query_row(&format!("SELECT count(*){predicate}"), args, |r| r.get(0))
        .map_err(db_err)?;
    let order = match filters.sort.as_str() {
        "name_desc" => "a.display_name COLLATE NOCASE DESC",
        "size_desc" => "f.size_bytes DESC",
        "size_asc" => "f.size_bytes ASC",
        "modified" => "f.modified_at DESC",
        _ => "a.display_name COLLATE NOCASE ASC",
    };
    let limit = page_size.unwrap_or(100).clamp(25, 200);
    let sql=format!("SELECT a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at,f.available,a.favorite,f.id,f.thumbnail_revision,(SELECT s.source_sha256 FROM archive_index_state s WHERE s.asset_id=a.id AND s.size_bytes IS f.size_bytes AND s.modified_at IS f.modified_at){predicate} ORDER BY {order},f.id LIMIT {limit} OFFSET {offset}");
    let mut s = c.prepare(&sql).map_err(db_err)?;
    let models = s
        .query_map(args, |r| {
            Ok(Model {
                id: r.get(0)?,
                name: r.get(1)?,
                path: r.get(2)?,
                format: r.get(3)?,
                size_bytes: r.get(4)?,
                modified_at: r.get(5)?,
                available: r.get(6)?,
                favorite: r.get(7)?,
                location_id: r.get(8)?,
                thumbnail_revision: r.get(9)?,
                archive_source_hash: r.get(10)?,
            })
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(Page { total, models })
}
#[derive(Serialize)]
pub struct Named {
    id: i64,
    name: String,
}
#[derive(Serialize)]
pub struct Saved {
    id: i64,
    name: String,
    filters: Filters,
}
#[derive(Serialize)]
pub struct Options {
    tags: Vec<Named>,
    collections: Vec<Named>,
    searches: Vec<Saved>,
}
fn names(c: &Connection, sql: &str) -> Result<Vec<Named>, String> {
    let mut s = c.prepare(sql).map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(Named {
                id: r.get(0)?,
                name: r.get(1)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn organization_options(db: State<'_, Database>) -> Result<Options, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c
        .prepare("SELECT id,name,filters FROM saved_searches ORDER BY name")
        .map_err(db_err)?;
    let raw = s
        .query_map([], |r| {
            Ok((
                r.get::<_, i64>(0)?,
                r.get::<_, String>(1)?,
                r.get::<_, String>(2)?,
            ))
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    let searches = raw
        .into_iter()
        .map(|(id, name, f)| {
            Ok(Saved {
                id,
                name,
                filters: serde_json::from_str(&f).map_err(db_err)?,
            })
        })
        .collect::<Result<Vec<_>, String>>()?;
    Ok(Options {
        tags: names(&c, "SELECT id,name FROM tags ORDER BY name")?,
        collections: names(&c, "SELECT id,name FROM collections ORDER BY name")?,
        searches,
    })
}
#[derive(Serialize, Deserialize)]
pub struct Metadata {
    favorite: bool,
    description: String,
    notes: String,
    tags: Vec<i64>,
    collections: Vec<i64>,
}
fn ids(c: &Connection, sql: &str, id: i64) -> Result<Vec<i64>, String> {
    let mut s = c.prepare(sql).map_err(db_err)?;
    let rows = s.query_map([id], |r| r.get(0)).map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn asset_metadata(id: i64, db: State<'_, Database>) -> Result<Metadata, String> {
    let c = db.0.lock().map_err(db_err)?;
    let (favorite, description, notes) = c
        .query_row(
            "SELECT favorite,description,notes FROM assets WHERE id=?1",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
        )
        .map_err(db_err)?;
    Ok(Metadata {
        favorite,
        description,
        notes,
        tags: ids(&c, "SELECT tag_id FROM asset_tags WHERE asset_id=?1", id)?,
        collections: ids(
            &c,
            "SELECT collection_id FROM collection_items WHERE asset_id=?1",
            id,
        )?,
    })
}
#[tauri::command]
pub fn set_favorite(id: i64, favorite: bool, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock()
        .map_err(db_err)?
        .execute(
            "UPDATE assets SET favorite=?1 WHERE id=?2",
            params![favorite, id],
        )
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn save_metadata(id: i64, metadata: Metadata, db: State<'_, Database>) -> Result<(), String> {
    if metadata.description.len() > 16384 || metadata.notes.len() > 65536 {
        return Err("Metadata exceeds length limit".into());
    }
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    if tx.execute("UPDATE assets SET favorite=?1,description=?2,notes=?3,updated_at=CURRENT_TIMESTAMP WHERE id=?4",params![metadata.favorite,metadata.description,metadata.notes,id]).map_err(db_err)?==0{return Err("Model not found".into());}
    tx.execute("DELETE FROM asset_tags WHERE asset_id=?1", [id])
        .map_err(db_err)?;
    tx.execute("DELETE FROM collection_items WHERE asset_id=?1", [id])
        .map_err(db_err)?;
    for t in metadata.tags {
        tx.execute(
            "INSERT OR IGNORE INTO asset_tags(asset_id,tag_id) VALUES(?1,?2)",
            params![id, t],
        )
        .map_err(db_err)?;
    }
    for t in metadata.collections {
        tx.execute(
            "INSERT OR IGNORE INTO collection_items(asset_id,collection_id) VALUES(?1,?2)",
            params![id, t],
        )
        .map_err(db_err)?;
    }
    tx.commit().map_err(db_err)
}
fn valid_name(name: &str) -> Result<&str, String> {
    let n = name.trim();
    if n.is_empty() || n.len() > 200 {
        Err("Name must contain 1–200 bytes".into())
    } else {
        Ok(n)
    }
}
#[tauri::command]
pub fn create_group(kind: String, name: String, db: State<'_, Database>) -> Result<(), String> {
    let sql = match kind.as_str() {
        "tag" => "INSERT INTO tags(name) VALUES(?1)",
        "collection" => "INSERT INTO collections(name) VALUES(?1)",
        _ => return Err("Invalid group type".into()),
    };
    db.0.lock()
        .map_err(db_err)?
        .execute(sql, [valid_name(&name)?])
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn delete_group(kind: String, id: i64, db: State<'_, Database>) -> Result<(), String> {
    let sql = match kind.as_str() {
        "tag" => "DELETE FROM tags WHERE id=?1",
        "collection" => "DELETE FROM collections WHERE id=?1",
        "search" => "DELETE FROM saved_searches WHERE id=?1",
        _ => return Err("Invalid group type".into()),
    };
    db.0.lock()
        .map_err(db_err)?
        .execute(sql, [id])
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn save_search(name: String, filters: Filters, db: State<'_, Database>) -> Result<(), String> {
    let json = serde_json::to_string(&filters).map_err(db_err)?;
    db.0.lock().map_err(db_err)?.execute("INSERT INTO saved_searches(name,filters) VALUES(?1,?2) ON CONFLICT(name) DO UPDATE SET filters=excluded.filters",params![valid_name(&name)?,json]).map_err(db_err)?;
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    use std::time::SystemTime;
    #[test]
    fn search_matches_unicode_names_paths_and_tags() {
        let c = Connection::open_in_memory().unwrap();
        register_search_functions(&c).unwrap();
        c.execute_batch(
            "CREATE TABLE assets(id INTEGER,display_name TEXT,notes TEXT,description TEXT);
             CREATE TABLE file_locations(asset_id INTEGER,path TEXT);
             CREATE TABLE tags(id INTEGER,name TEXT);
             CREATE TABLE asset_tags(asset_id INTEGER,tag_id INTEGER);
             INSERT INTO assets VALUES(1,'Éclairage','декор','');
             INSERT INTO file_locations VALUES(1,'C:/模型/Éclairage.stl');
             INSERT INTO tags VALUES(1,'Δοκιμή');
             INSERT INTO asset_tags VALUES(1,1);",
        )
        .unwrap();
        let sql = format!("SELECT count(*) FROM assets a JOIN file_locations f ON f.asset_id=a.id WHERE {SEARCH_TEXT}");
        for query in ["éCLAIRAGE", "ДЕКОР", "模型", "δοκιμή", ""] {
            let count: i64 = c.query_row(&sql, [query], |r| r.get(0)).unwrap();
            assert_eq!(count, 1, "{query}");
        }
        let count: i64 = c.query_row(&sql, ["unrelated"], |r| r.get(0)).unwrap();
        assert_eq!(count, 0);
    }

    #[test]
    fn text_search_matches_canonically_equivalent_unicode() {
        let c = Connection::open_in_memory().unwrap();
        register_search_functions(&c).unwrap();
        c.execute_batch(
            "CREATE TABLE assets(id INTEGER,display_name TEXT,notes TEXT,description TEXT);
             CREATE TABLE file_locations(asset_id INTEGER,path TEXT);
             CREATE TABLE tags(id INTEGER,name TEXT);
             CREATE TABLE asset_tags(asset_id INTEGER,tag_id INTEGER);",
        )
        .unwrap();
        c.execute(
            "INSERT INTO assets VALUES(1,?1,'','')",
            ["Cafe\u{301} sculpture"],
        )
        .unwrap();
        c.execute(
            "INSERT INTO file_locations VALUES(1,'C:/models/part.stl')",
            [],
        )
        .unwrap();
        let sql = format!("SELECT count(*) FROM assets a JOIN file_locations f ON f.asset_id=a.id WHERE {SEARCH_TEXT}");

        for query in ["CAFÉ", "cafe\u{301}"] {
            let count: i64 = c.query_row(&sql, [query], |row| row.get(0)).unwrap();
            assert_eq!(count, 1, "{query}");
        }
    }

    #[test]
    fn search_normalization_uses_full_unicode_case_folding() {
        for (left, right) in [
            ("Straße", "STRASSE"),
            ("Σίσυφος", "σίσυφοσ"),
            ("ﬃ model", "FFI MODEL"),
        ] {
            assert_eq!(normalize_search_text(left), normalize_search_text(right));
        }
        assert_eq!(normalize_search_text("Iİıi"), "ii\u{307}ıi");
    }

    #[test]
    fn sqlite_search_matches_full_unicode_casefold_expansions() {
        let c = Connection::open_in_memory().unwrap();
        register_search_functions(&c).unwrap();
        c.execute_batch(
            "CREATE TABLE assets(id INTEGER,display_name TEXT,notes TEXT,description TEXT);
             CREATE TABLE file_locations(asset_id INTEGER,path TEXT);
             CREATE TABLE tags(id INTEGER,name TEXT);
             CREATE TABLE asset_tags(asset_id INTEGER,tag_id INTEGER);
             INSERT INTO assets VALUES(1,'Straße sculpture','','');
             INSERT INTO file_locations VALUES(1,'C:/models/Straße.stl');",
        )
        .unwrap();
        let sql = format!(
            "SELECT count(*) FROM assets a JOIN file_locations f ON f.asset_id=a.id WHERE {SEARCH_TEXT}"
        );
        let count: i64 = c.query_row(&sql, ["STRASSE"], |row| row.get(0)).unwrap();
        assert_eq!(count, 1);
    }
    #[test]
    fn migration_preserves_assets() {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch(include_str!("../migrations/001_initial.sql"))
            .unwrap();
        c.execute("INSERT INTO assets(display_name) VALUES('part')", [])
            .unwrap();
        c.execute_batch(include_str!("../migrations/003_organization.sql"))
            .unwrap();
        assert_eq!(
            c.query_row("SELECT favorite FROM assets", [], |r| r.get::<_, i64>(0))
                .unwrap(),
            0
        );
    }
    #[test]
    fn search_library_includes_file_location_and_thumbnail_revision() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-library-thumbnail-revision-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(SystemTime::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        std::fs::create_dir_all(&root).unwrap();
        let c = crate::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute(
            "INSERT INTO assets(id,display_name) VALUES(1,'fixture')",
            [],
        )
        .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,format,size_bytes,modified_at,available,thumbnail_revision) VALUES(41,1,1,?1,'stl',42,'stamp',1,9)", [root.join("fixture.stl").to_string_lossy().as_ref()])
            .unwrap();

        c.execute(
            "INSERT INTO assets(id,display_name) VALUES(2,'archive')",
            [],
        )
        .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,format,size_bytes,modified_at,available,thumbnail_revision) VALUES(42,2,1,?1,'zip',128,'archive-stamp',1,0)", [root.join("fixture.zip").to_string_lossy().as_ref()])
            .unwrap();
        let archive_hash = "a".repeat(64);
        c.execute(
            "INSERT INTO archive_index_state(asset_id,size_bytes,modified_at,source_sha256) VALUES(2,128,'archive-stamp',?1)",
            [&archive_hash],
        )
        .unwrap();
        c.execute(
            "INSERT INTO archive_members(archive_id,entry_index,name,size_bytes,safe,model) VALUES(2,0,'part.stl',4,1,1)",
            [],
        )
        .unwrap();

        let page = search_library_query(&c, Filters::default(), 0, Some(100)).unwrap();
        assert_eq!(page.total, 2);
        let filesystem = page.models.iter().find(|model| model.id == 1).unwrap();
        assert_eq!(filesystem.location_id, 41);
        assert_eq!(filesystem.thumbnail_revision, 9);
        assert_eq!(filesystem.archive_source_hash, None);
        let archive = page.models.iter().find(|model| model.id == 2).unwrap();
        assert_eq!(archive.location_id, 42);
        assert_eq!(
            archive.archive_source_hash.as_deref(),
            Some(archive_hash.as_str())
        );

        let changed_hash = "b".repeat(64);
        c.execute(
            "UPDATE archive_index_state SET source_sha256=?1 WHERE asset_id=2",
            [&changed_hash],
        )
        .unwrap();
        let refreshed = search_library_query(&c, Filters::default(), 0, Some(100)).unwrap();
        let archive = refreshed.models.iter().find(|model| model.id == 2).unwrap();
        assert_eq!(
            archive.archive_source_hash.as_deref(),
            Some(changed_hash.as_str())
        );

        c.execute(
            "UPDATE archive_index_state SET modified_at='stale' WHERE asset_id=2",
            [],
        )
        .unwrap();
        let stale = search_library_query(&c, Filters::default(), 0, Some(100)).unwrap();
        let archive = stale.models.iter().find(|model| model.id == 2).unwrap();
        assert_eq!(archive.archive_source_hash, None);

        drop(c);
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn library_folder_filter_normalizes_unicode_and_keeps_component_boundary() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-library-unicode-folder-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(SystemTime::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        std::fs::create_dir_all(&root).unwrap();
        let c = crate::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        for (id, name, folder) in [(1, "inside", "Café"), (2, "sibling", "Café2")] {
            c.execute(
                "INSERT INTO assets(id,display_name) VALUES(?1,?2)",
                params![id, name],
            )
            .unwrap();
            let path = root.join(folder).join(format!("{name}.stl"));
            c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,format,available) VALUES(?1,?1,1,?2,'stl',1)",params![id,path.to_string_lossy()]).unwrap();
        }
        let root_path = root.to_string_lossy().replace('\\', "/");
        let filters = Filters {
            source_id: Some(1),
            folder: format!("{root_path}/cafe\u{301}/"),
            ..Filters::default()
        };

        let page = search_library_query(&c, filters, 0, Some(100)).unwrap();
        assert_eq!(page.total, 1);
        assert_eq!(page.models[0].name, "inside");

        drop(c);
        std::fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn name_validation() {
        assert!(valid_name(" ").is_err());
        assert_eq!(valid_name(" tag ").unwrap(), "tag");
    }
}

#[tauri::command]
pub fn folder_children(
    source_id: i64,
    parent: Option<String>,
    db: State<'_, Database>,
) -> Result<Vec<String>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let root: String = c
        .query_row("SELECT path FROM sources WHERE id=?1", [source_id], |r| {
            r.get(0)
        })
        .map_err(db_err)?;
    let root = format!("{}/", root.replace('\\', "/").trim_end_matches('/'));
    let prefix = parent.unwrap_or_else(|| root.clone());
    if !prefix.ends_with('/') || !prefix.to_lowercase().starts_with(&root.to_lowercase()) {
        return Err("Invalid folder prefix".into());
    }
    let mut s=c.prepare("WITH paths AS (SELECT substr(replace(path,char(92),'/'),length(?2)+1) AS rest FROM file_locations WHERE source_id=?1 AND substr(replace(path,char(92),'/'),1,length(?2))=?2 COLLATE NOCASE) SELECT DISTINCT substr(rest,1,instr(rest,'/')) FROM paths WHERE instr(rest,'/')>0 ORDER BY 1 COLLATE NOCASE LIMIT 2000").map_err(db_err)?;
    let rows = s
        .query_map(params![source_id, prefix], |r| r.get::<_, String>(0))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(rows.into_iter().map(|r| format!("{prefix}{r}")).collect())
}
