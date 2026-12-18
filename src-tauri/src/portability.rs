use super::{db_err, Database};
use rusqlite::{params, Connection, OpenFlags};
use serde::{Deserialize, Serialize};
use std::{
    fs,
    io::Read,
    path::{Path, PathBuf},
};
use tauri::State;
#[derive(Serialize, Deserialize, Clone)]
struct Record {
    path: String,
    name: String,
    description: String,
    notes: String,
    favorite: bool,
    tags: Vec<String>,
    collections: Vec<String>,
}
fn names(c: &Connection, sql: &str, id: i64) -> Result<Vec<String>, String> {
    let mut s = c.prepare(sql).map_err(db_err)?;
    let rows = s.query_map([id], |r| r.get(0)).map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn export_portable(path: String, db: State<'_, Database>) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT a.id,l.path,a.display_name,a.description,a.notes,a.favorite FROM assets a JOIN file_locations l ON l.asset_id=a.id WHERE l.id=(SELECT min(id) FROM file_locations WHERE asset_id=a.id) ORDER BY a.id").map_err(db_err)?;
    let mut rows = s.query([]).map_err(db_err)?;
    let mut out = vec![];
    while let Some(r) = rows.next().map_err(db_err)? {
        let id = r.get(0).map_err(db_err)?;
        out.push(Record{path:r.get(1).map_err(db_err)?,name:r.get(2).map_err(db_err)?,description:r.get(3).map_err(db_err)?,notes:r.get(4).map_err(db_err)?,favorite:r.get(5).map_err(db_err)?,tags:names(&c,"SELECT name FROM tags JOIN asset_tags ON tags.id=tag_id WHERE asset_id=?1",id)?,collections:names(&c,"SELECT name FROM collections JOIN collection_items ON collections.id=collection_id WHERE asset_id=?1",id)?});
    }
    let bytes = serde_json::to_vec_pretty(&out).map_err(db_err)?;
    if bytes.len() > 64 * 1024 * 1024 {
        return Err("Export exceeds 64 MiB".into());
    }
    super::file_safety::write_new_file(Path::new(&path), &bytes)
}
#[tauri::command]
pub fn import_portable(
    path: String,
    apply: bool,
    from_prefix: Option<String>,
    to_prefix: Option<String>,
    db: State<'_, Database>,
) -> Result<(usize, usize), String> {
    let mut bytes = vec![];
    fs::File::open(path)
        .map_err(db_err)?
        .take(64 * 1024 * 1024 + 1)
        .read_to_end(&mut bytes)
        .map_err(db_err)?;
    if bytes.len() > 64 * 1024 * 1024 {
        return Err("Import too large".into());
    }
    let records: Vec<Record> = serde_json::from_slice(&bytes).map_err(db_err)?;
    let mut c = db.0.lock().map_err(db_err)?;
    import_portable_records(
        &mut c,
        records,
        apply,
        from_prefix.as_deref(),
        to_prefix.as_deref(),
    )
}

fn import_portable_records(
    c: &mut Connection,
    mut records: Vec<Record>,
    apply: bool,
    from_prefix: Option<&str>,
    to_prefix: Option<&str>,
) -> Result<(usize, usize), String> {
    let mut seen = std::collections::HashSet::new();
    for r in &mut records {
        r.path = remap_portable_path(&r.path, from_prefix, to_prefix)?;
        if !seen.insert(portable_path_key(&r.path))
            || r.description.len() > 16384
            || r.notes.len() > 65536
            || r.tags.len() + r.collections.len() > 1000
            || r.tags
                .iter()
                .chain(&r.collections)
                .any(|n| n.trim().is_empty() || n.len() > 200)
        {
            return Err("Invalid or duplicate metadata record".into());
        }
    }

    let paths = records
        .iter()
        .map(|record| record.path.clone())
        .collect::<Vec<_>>();
    let asset_ids = resolve_catalog_paths(c, &paths)?;
    let tx = c.transaction().map_err(db_err)?;
    let mut matched = 0;
    let mut missing = 0;
    for (r, id) in records.into_iter().zip(asset_ids) {
        let Some(id) = id else {
            missing += 1;
            continue;
        };
        matched += 1;
        if apply {
            tx.execute(
                "UPDATE assets SET description=?1,notes=?2,favorite=?3 WHERE id=?4",
                params![r.description, r.notes, r.favorite, id],
            )
            .map_err(db_err)?;
            for n in r.tags {
                tx.execute("INSERT OR IGNORE INTO tags(name) VALUES(?1)", [&n])
                    .map_err(db_err)?;
                tx.execute(
                    "INSERT OR IGNORE INTO asset_tags SELECT ?1,id FROM tags WHERE name=?2",
                    params![id, n],
                )
                .map_err(db_err)?;
            }
            for n in r.collections {
                tx.execute("INSERT OR IGNORE INTO collections(name) VALUES(?1)", [&n])
                    .map_err(db_err)?;
                tx.execute("INSERT OR IGNORE INTO collection_items SELECT id,?1 FROM collections WHERE name=?2",params![id,n]).map_err(db_err)?;
            }
        }
    }
    tx.commit().map_err(db_err)?;
    Ok((matched, missing))
}

fn resolve_catalog_paths(
    connection: &Connection,
    paths: &[String],
) -> Result<Vec<Option<i64>>, String> {
    use rusqlite::OptionalExtension;

    let mut resolved = vec![None; paths.len()];
    {
        let mut statement = connection
            .prepare("SELECT asset_id FROM file_locations WHERE path=?1")
            .map_err(db_err)?;
        for (index, path) in paths.iter().enumerate() {
            resolved[index] = statement
                .query_row([path], |row| row.get(0))
                .optional()
                .map_err(db_err)?;
        }
    }

    #[cfg(windows)]
    {
        let mut unresolved = std::collections::HashMap::<String, Vec<usize>>::new();
        for (index, asset_id) in resolved.iter().enumerate() {
            if asset_id.is_none() && Path::new(&paths[index]).is_absolute() {
                unresolved
                    .entry(portable_path_key(&paths[index]))
                    .or_default()
                    .push(index);
            }
        }
        if unresolved.is_empty() {
            return Ok(resolved);
        }

        let mut candidates =
            std::collections::HashMap::<String, std::collections::HashSet<i64>>::new();
        let mut statement = connection
            .prepare("SELECT path,asset_id FROM file_locations")
            .map_err(db_err)?;
        let mut rows = statement.query([]).map_err(db_err)?;
        while let Some(row) = rows.next().map_err(db_err)? {
            let catalog_path: String = row.get(0).map_err(db_err)?;
            let key = portable_path_key(&catalog_path);
            if !unresolved.contains_key(&key) {
                continue;
            }
            let asset_id: i64 = row.get(1).map_err(db_err)?;
            candidates.entry(key).or_default().insert(asset_id);
        }

        for (key, indices) in unresolved {
            let asset_ids = candidates.remove(&key).unwrap_or_default();
            if asset_ids.len() > 1 {
                return Err("Portable path matches multiple catalog models on this system".into());
            }
            if let Some(asset_id) = asset_ids.into_iter().next() {
                for index in indices {
                    resolved[index] = Some(asset_id);
                }
            }
        }
    }

    Ok(resolved)
}

#[cfg(windows)]
fn portable_path_key(path: &str) -> String {
    let mut key = String::new();
    for component in Path::new(path).components() {
        for character in component.as_os_str().to_string_lossy().chars() {
            let mut lowercase = character.to_lowercase();
            match (lowercase.next(), lowercase.next()) {
                (Some(single), None) => key.push(single),
                _ => key.push(character),
            }
        }
        key.push('\0');
    }
    key
}

#[cfg(not(windows))]
fn portable_path_key(path: &str) -> String {
    path.to_owned()
}

fn remap_portable_path(
    path: &str,
    from_prefix: Option<&str>,
    to_prefix: Option<&str>,
) -> Result<String, String> {
    use std::path::Component;

    match (
        from_prefix.filter(|p| !p.is_empty()),
        to_prefix.filter(|p| !p.is_empty()),
    ) {
        (None, None) => Ok(path.to_owned()),
        (Some(from), Some(to)) => {
            let source = Path::new(path);
            let from = Path::new(from);
            let to = Path::new(to);
            if !source.is_absolute() || !from.is_absolute() || !to.is_absolute() {
                return Err("Path remapping requires absolute paths".into());
            }
            let Some(suffix) = matching_path_suffix(source, from) else {
                return Ok(path.to_owned());
            };
            if suffix.components().any(|component| {
                matches!(
                    component,
                    Component::ParentDir | Component::RootDir | Component::Prefix(_)
                )
            }) {
                return Err("Remapped path escapes its selected source folder".into());
            }
            Ok(to.join(suffix).to_string_lossy().into_owned())
        }
        _ => Err("Both source and destination path prefixes are required".into()),
    }
}

fn matching_path_suffix(source: &Path, prefix: &Path) -> Option<std::path::PathBuf> {
    let source_components = source.components().collect::<Vec<_>>();
    let prefix_components = prefix.components().collect::<Vec<_>>();
    if prefix_components.len() > source_components.len()
        || !source_components
            .iter()
            .zip(&prefix_components)
            .all(|(source, prefix)| path_components_match(source, prefix))
    {
        return None;
    }

    let mut suffix = std::path::PathBuf::new();
    for component in source_components.iter().skip(prefix_components.len()) {
        suffix.push(component.as_os_str());
    }
    Some(suffix)
}

#[cfg(windows)]
fn path_components_match(
    left: &std::path::Component<'_>,
    right: &std::path::Component<'_>,
) -> bool {
    fn simple_lowercase(character: char) -> Option<char> {
        let mut lowercase = character.to_lowercase();
        let first = lowercase.next()?;
        lowercase.next().is_none().then_some(first)
    }

    let left = left.as_os_str().to_string_lossy();
    let right = right.as_os_str().to_string_lossy();
    let mut left = left.chars();
    let mut right = right.chars();
    loop {
        match (left.next(), right.next()) {
            (None, None) => return true,
            (Some(left), Some(right)) if left == right => {}
            (Some(left), Some(right)) => {
                if simple_lowercase(left) != simple_lowercase(right)
                    || simple_lowercase(left).is_none()
                {
                    return false;
                }
            }
            _ => return false,
        }
    }
}

#[cfg(not(windows))]
fn path_components_match(
    left: &std::path::Component<'_>,
    right: &std::path::Component<'_>,
) -> bool {
    left == right
}

#[cfg(test)]
mod path_remapping_tests {
    use super::remap_portable_path;
    use std::path::Path;

    #[test]
    fn remaps_an_absolute_path_beneath_the_selected_source_folder() {
        let root = std::env::temp_dir()
            .join("modelvault-portable-source")
            .to_string_lossy()
            .into_owned();
        let destination = std::env::temp_dir()
            .join("modelvault-portable-target")
            .to_string_lossy()
            .into_owned();
        let path = Path::new(&root).join("Project A").join("part.stl");
        let result =
            remap_portable_path(&path.to_string_lossy(), Some(&root), Some(&destination)).unwrap();
        let expected = Path::new(&destination)
            .join("Project A")
            .join("part.stl")
            .to_string_lossy()
            .into_owned();
        assert_eq!(result, expected);
    }

    #[test]
    fn rejects_parent_escape_and_unpaired_or_relative_prefixes() {
        let root = std::env::temp_dir()
            .join("modelvault-portable-source")
            .to_string_lossy()
            .into_owned();
        let destination = std::env::temp_dir()
            .join("modelvault-portable-target")
            .to_string_lossy()
            .into_owned();
        let escaping = Path::new(&root).join("..").join("outside.stl");
        assert!(
            remap_portable_path(&escaping.to_string_lossy(), Some(&root), Some(&destination),)
                .is_err()
        );
        assert!(remap_portable_path("part.stl", Some("source"), Some("target")).is_err());
        assert!(remap_portable_path("part.stl", Some("source"), None).is_err());
    }

    #[test]
    fn does_not_match_a_similarly_named_sibling_folder() {
        let root = std::env::temp_dir()
            .join("modelvault-portable-source")
            .to_string_lossy()
            .into_owned();
        let sibling = format!("{root}-archive{}part.stl", std::path::MAIN_SEPARATOR);
        let target = std::env::temp_dir()
            .join("modelvault-portable-target")
            .to_string_lossy()
            .into_owned();
        assert_eq!(
            remap_portable_path(&sibling, Some(&root), Some(&target)).unwrap(),
            sibling
        );
    }

    #[cfg(windows)]
    #[test]
    fn remaps_windows_drive_and_directory_prefixes_without_case_sensitivity() {
        let mapped = remap_portable_path(
            r"C:\MÜVEKS\Projects\Robot\Part.STL",
            Some(r"c:\müveks\projects"),
            Some(r"D:\Model Vault"),
        )
        .unwrap();
        assert_eq!(mapped, r"D:\Model Vault\Robot\Part.STL");
    }
}

#[cfg(test)]
mod portable_import_tests {
    use super::{import_portable_records, Record};
    use rusqlite::Connection;
    use std::path::Path;

    fn database(destination_root: &str) -> Connection {
        let connection = Connection::open_in_memory().unwrap();
        connection.execute_batch("PRAGMA foreign_keys=ON;").unwrap();
        for migration in [
            include_str!("../migrations/001_initial.sql"),
            include_str!("../migrations/002_scan.sql"),
            include_str!("../migrations/003_organization.sql"),
        ] {
            connection.execute_batch(migration).unwrap();
        }
        connection
            .execute_batch(
                "INSERT INTO sources(id,path) VALUES(1,'library');
                 INSERT INTO assets(id,display_name,description,notes,favorite)
                    VALUES(1,'Part','old description','old notes',0);
                 INSERT INTO tags(id,name) VALUES(1,'Existing tag');
                 INSERT INTO asset_tags(asset_id,tag_id) VALUES(1,1);
                 INSERT INTO collections(id,name) VALUES(1,'Existing collection');
                 INSERT INTO collection_items(collection_id,asset_id) VALUES(1,1);",
            )
            .unwrap();
        let location = Path::new(destination_root).join("Project").join("part.stl");
        connection
            .execute(
                "INSERT INTO file_locations(asset_id,source_id,path,format,available)
                 VALUES(1,1,?1,'stl',1)",
                [location.to_string_lossy().as_ref()],
            )
            .unwrap();
        connection
    }

    fn record(path: String, description: &str) -> Record {
        Record {
            path,
            name: "Portable name is informational".into(),
            description: description.into(),
            notes: "imported notes".into(),
            favorite: true,
            tags: vec!["Imported tag".into()],
            collections: vec!["Imported collection".into()],
        }
    }

    #[cfg(windows)]
    #[test]
    fn applies_portable_metadata_when_stored_path_suffix_case_differs() {
        let source_root = std::env::temp_dir()
            .join("portable-import-source")
            .to_string_lossy()
            .into_owned();
        let destination_root = std::env::temp_dir()
            .join("portable-import-destination")
            .to_string_lossy()
            .into_owned();
        let mut connection = database(&destination_root);
        let source_path = Path::new(&source_root)
            .join("project")
            .join("PART.STL")
            .to_string_lossy()
            .into_owned();

        let result = import_portable_records(
            &mut connection,
            vec![record(source_path, "matched ignoring path case")],
            true,
            Some(&source_root),
            Some(&destination_root),
        )
        .unwrap();

        assert_eq!(result, (1, 0));
        let description: String = connection
            .query_row("SELECT description FROM assets WHERE id=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(description, "matched ignoring path case");
    }

    #[cfg(windows)]
    #[test]
    fn rejects_ambiguous_case_insensitive_catalog_paths() {
        let source_root = std::env::temp_dir()
            .join("portable-import-source")
            .to_string_lossy()
            .into_owned();
        let destination_root = std::env::temp_dir()
            .join("portable-import-destination")
            .to_string_lossy()
            .into_owned();
        let mut connection = database(&destination_root);
        let alternate = Path::new(&destination_root)
            .join("project")
            .join("PART.STL")
            .to_string_lossy()
            .into_owned();
        connection
            .execute(
                "INSERT INTO assets(id,display_name,description,notes,favorite)
                 VALUES(2,'Other part','keep','keep',0)",
                [],
            )
            .unwrap();
        connection
            .execute(
                "INSERT INTO file_locations(asset_id,source_id,path,format,available)
                 VALUES(2,1,?1,'stl',1)",
                [&alternate],
            )
            .unwrap();
        let source_path = Path::new(&source_root)
            .join("PROJECT")
            .join("part.stl")
            .to_string_lossy()
            .into_owned();

        let result = import_portable_records(
            &mut connection,
            vec![record(source_path, "must remain unchanged")],
            true,
            Some(&source_root),
            Some(&destination_root),
        );

        assert!(result.unwrap_err().contains("multiple catalog models"));
        let description: String = connection
            .query_row("SELECT description FROM assets WHERE id=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(description, "old description");
    }

    #[cfg(windows)]
    #[test]
    fn duplicate_portable_paths_that_differ_only_by_case_are_rejected() {
        let source_root = std::env::temp_dir()
            .join("portable-import-source")
            .to_string_lossy()
            .into_owned();
        let destination_root = std::env::temp_dir()
            .join("portable-import-destination")
            .to_string_lossy()
            .into_owned();
        let mut connection = database(&destination_root);
        let first = Path::new(&source_root)
            .join("Project")
            .join("part.stl")
            .to_string_lossy()
            .into_owned();
        let second = Path::new(&source_root)
            .join("project")
            .join("PART.STL")
            .to_string_lossy()
            .into_owned();

        let result = import_portable_records(
            &mut connection,
            vec![record(first, "first"), record(second, "duplicate")],
            true,
            Some(&source_root),
            Some(&destination_root),
        );

        assert!(result.unwrap_err().contains("Invalid or duplicate"));
        let description: String = connection
            .query_row("SELECT description FROM assets WHERE id=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(description, "old description");
    }

    #[test]
    fn preview_is_read_only_and_apply_merges_tags_and_collections() {
        let source_root = std::env::temp_dir()
            .join("portable-import-source")
            .to_string_lossy()
            .into_owned();
        let destination_root = std::env::temp_dir()
            .join("portable-import-destination")
            .to_string_lossy()
            .into_owned();
        let mut connection = database(&destination_root);
        let source_path = Path::new(&source_root)
            .join("Project")
            .join("part.stl")
            .to_string_lossy()
            .into_owned();
        let outside_path = std::env::temp_dir()
            .join("outside-library.stl")
            .to_string_lossy()
            .into_owned();
        let records = vec![
            record(source_path.clone(), "imported description"),
            record(outside_path, "missing model"),
        ];

        let preview = import_portable_records(
            &mut connection,
            records.clone(),
            false,
            Some(&source_root),
            Some(&destination_root),
        )
        .unwrap();
        assert_eq!(preview, (1, 1));
        let before: (String, String, i64, i64, i64) = connection
            .query_row(
                "SELECT description,notes,favorite,
                        (SELECT count(*) FROM asset_tags WHERE asset_id=assets.id),
                        (SELECT count(*) FROM collection_items WHERE asset_id=assets.id)
                 FROM assets WHERE id=1",
                [],
                |row| {
                    Ok((
                        row.get(0)?,
                        row.get(1)?,
                        row.get(2)?,
                        row.get(3)?,
                        row.get(4)?,
                    ))
                },
            )
            .unwrap();
        assert_eq!(
            before,
            ("old description".into(), "old notes".into(), 0, 1, 1)
        );

        let applied = import_portable_records(
            &mut connection,
            records,
            true,
            Some(&source_root),
            Some(&destination_root),
        )
        .unwrap();
        assert_eq!(applied, (1, 1));
        let after: (String, String, i64, i64, i64) = connection
            .query_row(
                "SELECT description,notes,favorite,
                        (SELECT count(*) FROM asset_tags WHERE asset_id=assets.id),
                        (SELECT count(*) FROM collection_items WHERE asset_id=assets.id)
                 FROM assets WHERE id=1",
                [],
                |row| {
                    Ok((
                        row.get(0)?,
                        row.get(1)?,
                        row.get(2)?,
                        row.get(3)?,
                        row.get(4)?,
                    ))
                },
            )
            .unwrap();
        assert_eq!(
            after,
            (
                "imported description".into(),
                "imported notes".into(),
                1,
                2,
                2
            )
        );
    }

    #[test]
    fn invalid_remapped_record_rolls_back_prior_metadata_updates() {
        let source_root = std::env::temp_dir()
            .join("portable-import-source")
            .to_string_lossy()
            .into_owned();
        let destination_root = std::env::temp_dir()
            .join("portable-import-destination")
            .to_string_lossy()
            .into_owned();
        let mut connection = database(&destination_root);
        let valid_path = Path::new(&source_root)
            .join("Project")
            .join("part.stl")
            .to_string_lossy()
            .into_owned();
        let escaping_path = Path::new(&source_root)
            .join("..")
            .join("outside.stl")
            .to_string_lossy()
            .into_owned();
        let result = import_portable_records(
            &mut connection,
            vec![
                record(valid_path, "must roll back"),
                record(escaping_path, "rejected"),
            ],
            true,
            Some(&source_root),
            Some(&destination_root),
        );
        assert!(result.is_err());
        let description: String = connection
            .query_row("SELECT description FROM assets WHERE id=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(description, "old description");
    }
}
fn validate(c: &Connection) -> Result<(), String> {
    c.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA query_only=ON;")
        .map_err(db_err)?;
    let version: i64 = c
        .query_row("PRAGMA user_version", [], |r| r.get(0))
        .map_err(db_err)?;
    let integrity: String = c
        .query_row("PRAGMA integrity_check", [], |r| r.get(0))
        .map_err(db_err)?;
    if !(7..=30).contains(&version) || integrity != "ok" {
        return Err("Backup must be an intact schema version 7–30 catalog".into());
    }
    for table in [
        "assets",
        "file_locations",
        "sources",
        "schema_migrations",
        "print_history",
        "custom_thumbnails",
        "companions",
        "model_versions",
    ] {
        c.query_row(&format!("SELECT count(*) FROM {table}"), [], |r| {
            r.get::<_, i64>(0)
        })
        .map_err(db_err)?;
    }
    let mut s = c.prepare("PRAGMA foreign_key_check").map_err(db_err)?;
    if s.exists([]).map_err(db_err)? {
        return Err("Backup contains broken relationships".into());
    }
    Ok(())
}
#[tauri::command]
pub fn restore_catalog(
    path: String,
    app: tauri::AppHandle,
    db: State<'_, Database>,
) -> Result<String, String> {
    use tauri::Manager;
    let p = Path::new(&path);
    if !p.is_absolute() || !p.is_file() {
        return Err("Choose an existing absolute backup path".into());
    }
    let source =
        Connection::open_with_flags(p, OpenFlags::SQLITE_OPEN_READ_ONLY).map_err(db_err)?;
    validate(&source)?;
    let dir = app.path().app_data_dir().map_err(db_err)?;
    let _guard = RESTORE_LOCK.lock().map_err(db_err)?;
    let pending = dir.join("restore-pending.db");
    if pending.exists() {
        return Err("A restore is already staged".into());
    }
    let c = db.0.lock().map_err(db_err)?;
    let active: i64 = c
        .query_row(
            "SELECT count(*) FROM scan_jobs WHERE status IN ('running','cancelling')",
            [],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    if active > 0 {
        return Err("Finish or cancel scanning before staging restore".into());
    }
    let safety = dir.join(format!(
        "pre-restore-{}.db",
        chrono::Utc::now().timestamp_millis()
    ));
    c.execute("VACUUM INTO ?1", [safety.to_string_lossy().as_ref()])
        .map_err(db_err)?;
    let staging = dir.join("restore-staging.db");
    if staging.exists() {
        return Err("Remove incomplete restore staging file before retrying".into());
    }
    let cleanup = super::file_safety::RemoveOnDrop::new(staging.clone());
    source
        .execute("VACUUM INTO ?1", [staging.to_string_lossy().as_ref()])
        .map_err(db_err)?;
    validate(
        &Connection::open_with_flags(&staging, OpenFlags::SQLITE_OPEN_READ_ONLY).map_err(db_err)?,
    )?;
    fs::rename(&staging, pending).map_err(db_err)?;
    cleanup.disarm();
    Ok(format!(
        "Restore staged. Close and reopen ModelVault. Safety snapshot: {}",
        safety.display()
    ))
}
static RESTORE_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

#[cfg(test)]
mod restore_tests {
    use super::*;
    struct Directory(std::path::PathBuf);
    impl Directory {
        fn new() -> Self {
            let path = std::env::temp_dir().join(format!(
                "modelvault-restore-test-{}-{}",
                std::process::id(),
                chrono::Utc::now().timestamp_nanos_opt().unwrap()
            ));
            fs::create_dir(&path).unwrap();
            Self(path)
        }
        fn catalog(&self, name: &str, asset: &str) -> std::path::PathBuf {
            let path = self.0.join(name);
            let c = crate::initialize_db(&path).unwrap();
            c.execute("INSERT INTO assets(display_name) VALUES(?1)", [asset])
                .unwrap();
            path
        }
    }
    impl Drop for Directory {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }
    fn asset(path: &Path) -> String {
        Connection::open(path)
            .unwrap()
            .query_row("SELECT display_name FROM assets LIMIT 1", [], |r| r.get(0))
            .unwrap()
    }
    #[test]
    fn failed_restore_recovers_original_catalog() {
        let dir = Directory::new();
        let current = dir.catalog("catalog.db", "original");
        dir.catalog("restore-pending.db", "replacement");
        let result = apply_pending_with(&current, |_, dest| {
            dest.execute("DELETE FROM assets", []).unwrap();
            Err("injected restore failure".into())
        })
        .unwrap()
        .unwrap();
        assert!(result.contains("original catalog recovered"));
        assert_eq!(asset(&current), "original");
        assert!(fs::read_dir(&dir.0).unwrap().any(|e| e
            .unwrap()
            .file_name()
            .to_string_lossy()
            .starts_with("restore-failed-")));
    }

    #[test]
    fn failed_first_restore_removes_partial_catalog_and_retains_staged_backup() {
        let dir = Directory::new();
        let current = dir.0.join("catalog.db");
        let pending = dir.catalog("restore-pending.db", "replacement");

        let result = apply_pending_with(&current, |_, dest| {
            dest.execute_batch(
                "CREATE TABLE partial_restore(value TEXT); INSERT INTO partial_restore VALUES('partial');",
            )
            .unwrap();
            for suffix in ["-wal", "-shm", "-journal"] {
                fs::write(database_sidecar(&current, suffix), b"partial restore state").unwrap();
            }
            Err("injected first-restore failure".into())
        });

        let error = result.unwrap_err();
        assert!(error.contains("injected first-restore failure"));
        assert!(error.contains("staged backup retained"));
        assert!(!current.exists());
        assert!(pending.exists());
        assert_eq!(asset(&pending), "replacement");
        for suffix in ["-wal", "-shm", "-journal"] {
            assert!(!database_sidecar(&current, suffix).exists());
        }
    }

    #[test]
    fn interrupted_first_restore_recovers_from_staged_backup_on_next_start() {
        const CHILD_CATALOG_ENV: &str = "MODELVAULT_RESTORE_CRASH_TEST_CATALOG";

        if let Some(path) = std::env::var_os(CHILD_CATALOG_ENV) {
            let current = PathBuf::from(path);
            let _ = apply_pending_with(&current, |_, dest| {
                dest.pragma_update(None, "journal_mode", "DELETE")
                    .map_err(db_err)?;
                dest.execute_batch(
                    "BEGIN IMMEDIATE; CREATE TABLE interrupted_restore(value TEXT); INSERT INTO interrupted_restore VALUES('partial');",
                )
                .map_err(db_err)?;
                std::process::exit(86);
            });
            panic!("child restore process should have exited during the transaction");
        }

        let dir = Directory::new();
        let current = dir.0.join("catalog.db");
        let pending = dir.catalog("restore-pending.db", "replacement");
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "portability::restore_tests::interrupted_first_restore_recovers_from_staged_backup_on_next_start",
                "--nocapture",
            ])
            .env(CHILD_CATALOG_ENV, &current)
            .output()
            .unwrap();

        assert_eq!(
            output.status.code(),
            Some(86),
            "child did not exit at the injected interruption: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        assert!(current.exists());
        assert!(database_sidecar(&current, "-journal").exists());
        assert!(pending.exists());
        assert_eq!(asset(&pending), "replacement");

        let recovered = apply_pending(&current).unwrap().unwrap();
        assert!(recovered.contains("successfully"));
        assert_eq!(asset(&current), "replacement");
        validate(&Connection::open_with_flags(&current, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap())
            .unwrap();
        assert!(!pending.exists());
        assert!(!database_sidecar(&current, "-journal").exists());
        assert!(fs::read_dir(&dir.0)
            .unwrap()
            .map(Result::unwrap)
            .any(|entry| entry
                .file_name()
                .to_string_lossy()
                .starts_with("restore-applied-")));
    }

    #[test]
    fn missing_catalog_with_orphaned_sidecar_is_left_for_manual_recovery() {
        let dir = Directory::new();
        let current = dir.0.join("catalog.db");
        let pending = dir.catalog("restore-pending.db", "replacement");
        let wal = database_sidecar(&current, "-wal");
        fs::write(&wal, b"preserve recovery material").unwrap();

        let result = apply_pending_with(&current, copy_database);

        let error = result.unwrap_err();
        assert!(error.contains("preserve them for review"));
        assert!(!current.exists());
        assert!(pending.exists());
        assert_eq!(fs::read(wal).unwrap(), b"preserve recovery material");
    }

    #[test]
    fn failed_restore_rollback_retains_valid_safety_copy_and_staged_backup() {
        let dir = Directory::new();
        let current = dir.catalog("catalog.db", "original");
        dir.catalog("restore-pending.db", "replacement");
        let result = apply_pending_with_recovery(
            &current,
            |_, dest| {
                dest.execute("DELETE FROM assets", []).unwrap();
                Err("injected restore failure".into())
            },
            |_, dest| {
                dest.execute_batch("DROP TABLE assets").map_err(db_err)?;
                Err("injected rollback failure".into())
            },
        );

        let error = result.unwrap_err();
        assert!(error.contains("injected rollback failure"));
        assert!(error.contains("startup-pre-restore-"));
        assert!(error.contains("staged restore is retained"));
        assert!(dir.0.join("restore-pending.db").exists());
        let safety = fs::read_dir(&dir.0)
            .unwrap()
            .map(Result::unwrap)
            .map(|entry| entry.path())
            .find(|path| {
                path.file_name()
                    .and_then(|name| name.to_str())
                    .is_some_and(|name| name.starts_with("startup-pre-restore-"))
            })
            .unwrap();
        let safety_catalog =
            Connection::open_with_flags(&safety, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        validate(&safety_catalog).unwrap();
        assert_eq!(asset(&safety), "original");
    }
    #[test]
    fn invalid_catalog_after_rollback_retains_safety_copy_and_staged_backup() {
        let dir = Directory::new();
        let current = dir.catalog("catalog.db", "original");
        dir.catalog("restore-pending.db", "replacement");
        let result = apply_pending_with_recovery(
            &current,
            |_, dest| {
                dest.execute("DELETE FROM assets", []).unwrap();
                Err("injected restore failure".into())
            },
            |_, dest| dest.execute_batch("DROP TABLE assets").map_err(db_err),
        );

        let error = result.unwrap_err();
        assert!(error.contains("no such table"));
        assert!(error.contains("startup-pre-restore-"));
        assert!(error.contains("staged restore is retained"));
        assert!(dir.0.join("restore-pending.db").exists());
        let safety = fs::read_dir(&dir.0)
            .unwrap()
            .map(Result::unwrap)
            .map(|entry| entry.path())
            .find(|path| {
                path.file_name()
                    .and_then(|name| name.to_str())
                    .is_some_and(|name| name.starts_with("startup-pre-restore-"))
            })
            .unwrap();
        let safety_catalog =
            Connection::open_with_flags(&safety, OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
        validate(&safety_catalog).unwrap();
        assert_eq!(asset(&safety), "original");
    }
    #[test]
    fn invalid_staged_restore_is_quarantined() {
        let dir = Directory::new();
        let current = dir.catalog("catalog.db", "original");
        fs::write(dir.0.join("restore-pending.db"), b"invalid database").unwrap();
        let result = apply_pending(&current).unwrap().unwrap();
        assert!(result.contains("quarantined"));
        assert_eq!(asset(&current), "original");
    }
    #[test]
    fn successful_restore_retains_safety_copies_and_catalog_relationships() {
        let dir = Directory::new();
        let current = dir.catalog("catalog.db", "original");
        let pending = dir.catalog("restore-pending.db", "replacement");
        let restored = Connection::open(&pending).unwrap();
        restored
            .execute(
                "INSERT INTO assets(display_name) VALUES('replacement version')",
                [],
            )
            .unwrap();
        restored
            .execute(
                "INSERT INTO companions(asset_id,path,label) VALUES(1,'/fixture/guide.pdf','Guide')",
                [],
            )
            .unwrap();
        restored
            .execute(
                "INSERT INTO model_versions(asset_id,related_id,label) VALUES(1,2,'Revision')",
                [],
            )
            .unwrap();
        drop(restored);
        assert!(apply_pending(&current)
            .unwrap()
            .unwrap()
            .contains("successfully"));
        assert_eq!(asset(&current), "replacement");
        let restored = Connection::open(&current).unwrap();
        let relationships: (i64, String, i64, String) = restored
            .query_row(
                "SELECT
                    (SELECT count(*) FROM companions WHERE asset_id=1),
                    (SELECT label FROM companions WHERE asset_id=1),
                    (SELECT count(*) FROM model_versions WHERE asset_id=1 AND related_id=2),
                    (SELECT label FROM model_versions WHERE asset_id=1 AND related_id=2)",
                [],
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
            )
            .unwrap();
        assert_eq!(relationships, (1, "Guide".into(), 1, "Revision".into()));
        let names: Vec<_> = fs::read_dir(&dir.0)
            .unwrap()
            .map(|e| e.unwrap().file_name().to_string_lossy().into_owned())
            .collect();
        assert!(names.iter().any(|n| n.starts_with("startup-pre-restore-")));
        assert!(names.iter().any(|n| n.starts_with("restore-applied-")));
    }
}
fn copy_database(source: &Connection, dest: &mut Connection) -> Result<(), String> {
    let backup = rusqlite::backup::Backup::new(source, dest).map_err(db_err)?;
    backup
        .run_to_completion(128, std::time::Duration::from_millis(20), None)
        .map_err(db_err)
}

struct NewDatabaseCleanup {
    path: PathBuf,
    active: bool,
}

impl NewDatabaseCleanup {
    fn new(path: PathBuf) -> Self {
        Self { path, active: true }
    }

    fn disarm(&mut self) {
        self.active = false;
    }
}

impl Drop for NewDatabaseCleanup {
    fn drop(&mut self) {
        if !self.active {
            return;
        }
        let _ = fs::remove_file(&self.path);
        for suffix in ["-wal", "-shm", "-journal"] {
            let _ = fs::remove_file(database_sidecar(&self.path, suffix));
        }
    }
}

fn database_sidecar(path: &Path, suffix: &str) -> PathBuf {
    let mut sidecar = path.as_os_str().to_os_string();
    sidecar.push(suffix);
    PathBuf::from(sidecar)
}

pub fn apply_pending(path: &Path) -> Result<Option<String>, String> {
    apply_pending_with(path, copy_database)
}

fn apply_pending_with(
    path: &Path,
    restore: impl FnOnce(&Connection, &mut Connection) -> Result<(), String>,
) -> Result<Option<String>, String> {
    apply_pending_with_recovery(path, restore, copy_database)
}

fn apply_pending_with_recovery(
    path: &Path,
    restore: impl FnOnce(&Connection, &mut Connection) -> Result<(), String>,
    recover: impl FnOnce(&Connection, &mut Connection) -> Result<(), String>,
) -> Result<Option<String>, String> {
    let pending = path.with_file_name("restore-pending.db");
    if !pending.exists() {
        return Ok(None);
    }
    let stamp = chrono::Utc::now().timestamp_millis();
    let failed = path.with_file_name(format!("restore-failed-{stamp}.db"));
    let source = match Connection::open_with_flags(&pending, OpenFlags::SQLITE_OPEN_READ_ONLY)
        .map_err(db_err)
        .and_then(|c| {
            validate(&c)?;
            Ok(c)
        }) {
        Ok(c) => c,
        Err(e) => {
            if !path.exists() {
                return Err(e);
            }
            let current = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY)
                .map_err(db_err)?;
            validate(&current)?;
            fs::rename(&pending, &failed).map_err(db_err)?;
            return Ok(Some(format!("Invalid staged restore quarantined: {e}")));
        }
    };
    let existed = path.exists();
    let mut new_database_cleanup = if existed {
        None
    } else {
        if ["-wal", "-shm", "-journal"]
            .iter()
            .any(|suffix| database_sidecar(path, suffix).exists())
        {
            return Err(
                "Catalog recovery sidecars exist without the catalog; preserve them for review"
                    .into(),
            );
        }
        // Claim the absent catalog path exclusively. A concurrent file creation
        // must not be mistaken for a database created by this restore attempt.
        fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .map_err(|error| {
                if error.kind() == std::io::ErrorKind::AlreadyExists {
                    "Catalog appeared while restore was being prepared".to_string()
                } else {
                    db_err(error)
                }
            })?;
        Some(NewDatabaseCleanup::new(path.to_path_buf()))
    };
    let mut dest = Connection::open(path).map_err(db_err)?;
    dest.busy_timeout(std::time::Duration::from_secs(5))
        .map_err(db_err)?;
    let safety = path.with_file_name(format!("startup-pre-restore-{stamp}.db"));
    if existed {
        dest.execute("VACUUM INTO ?1", [safety.to_string_lossy().as_ref()])
            .map_err(db_err)?;
    }
    let result = restore(&source, &mut dest).and_then(|_| validate(&dest));
    drop(dest);
    drop(source);
    if let Err(e) = result {
        if !existed {
            return Err(format!("Restore failed; staged backup retained: {e}"));
        }
        let original = Connection::open_with_flags(&safety, OpenFlags::SQLITE_OPEN_READ_ONLY)
            .map_err(db_err)?;
        validate(&original)?;
        let mut dest = Connection::open(path).map_err(db_err)?;
        let recovery_result = recover(&original, &mut dest).and_then(|_| validate(&dest));
        if let Err(recovery_error) = recovery_result {
            let safety_name = safety
                .file_name()
                .and_then(|name| name.to_str())
                .unwrap_or("startup safety copy");
            return Err(format!(
                "Restore rollback failed: {recovery_error}. The original catalog remains in safety copy {safety_name}, and the staged restore is retained"
            ));
        }
        drop(dest);
        fs::rename(&pending, &failed).map_err(db_err)?;
        return Ok(Some(format!(
            "Restore failed; original catalog recovered: {e}"
        )));
    }
    if let Some(cleanup) = new_database_cleanup.as_mut() {
        cleanup.disarm();
    }
    let applied = path.with_file_name(format!("restore-applied-{stamp}.db"));
    fs::rename(pending, applied).map_err(db_err)?;
    Ok(Some("Staged catalog restored successfully".into()))
}
fn companion_path_for_asset(
    connection: &Connection,
    asset_id: i64,
    companion_id: i64,
) -> Result<String, String> {
    connection
        .query_row(
            "SELECT path FROM companions WHERE id=?1 AND asset_id=?2",
            params![companion_id, asset_id],
            |row| row.get(0),
        )
        .map_err(db_err)
}

#[tauri::command]
pub fn companion_bytes(
    asset_id: i64,
    companion_id: i64,
    db: State<'_, Database>,
) -> Result<(String, Vec<u8>), String> {
    let connection = db.0.lock().map_err(db_err)?;
    let path = companion_path_for_asset(&connection, asset_id, companion_id)?;
    super::file_safety::regular(Path::new(&path))?;
    let mut bytes = vec![];
    fs::File::open(&path)
        .map_err(db_err)?
        .take(16 * 1024 * 1024 + 1)
        .read_to_end(&mut bytes)
        .map_err(db_err)?;
    if bytes.len() > 16 * 1024 * 1024 {
        return Err("Companion exceeds 16 MiB".into());
    }
    let mime = match Path::new(&path)
        .extension()
        .and_then(|v| v.to_str())
        .unwrap_or("")
        .to_ascii_lowercase()
        .as_str()
    {
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "webp" => "image/webp",
        "pdf" => "application/pdf",
        "txt" | "md" => "text/plain",
        _ => return Err("Unsupported companion".into()),
    };
    Ok((mime.into(), bytes))
}

#[cfg(test)]
mod companion_access_tests {
    use super::companion_path_for_asset;
    use rusqlite::Connection;

    #[test]
    fn companion_access_is_scoped_to_its_model() {
        let connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch(
                "CREATE TABLE companions(
                    id INTEGER PRIMARY KEY,
                    asset_id INTEGER NOT NULL,
                    path TEXT NOT NULL
                );
                INSERT INTO companions(id,asset_id,path)
                VALUES(10,1,'C:/fixture/guide.pdf');",
            )
            .unwrap();

        assert!(companion_path_for_asset(&connection, 2, 10).is_err());
        assert_eq!(
            companion_path_for_asset(&connection, 1, 10).unwrap(),
            "C:/fixture/guide.pdf"
        );
    }
}

#[tauri::command]
pub fn find_versions(query: String, db: State<'_, Database>) -> Result<Vec<(i64, String)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c.prepare(VERSION_SEARCH_SQL).map_err(db_err)?;
    let rows = s
        .query_map([query], |r| Ok((r.get(0)?, r.get(1)?)))
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

const VERSION_SEARCH_SQL: &str = "SELECT id,display_name FROM assets WHERE instr(unicode_lower(display_name),unicode_lower(?1))>0 ORDER BY display_name LIMIT 100";

#[cfg(test)]
mod version_search_tests {
    use super::VERSION_SEARCH_SQL;
    use rusqlite::Connection;

    #[test]
    fn version_search_matches_unicode_case() {
        let connection = Connection::open_in_memory().unwrap();
        crate::organization::register_search_functions(&connection).unwrap();
        connection
            .execute_batch(
                "CREATE TABLE assets(id INTEGER,display_name TEXT);
                 INSERT INTO assets VALUES(7,'Étagère Δοκιμή');",
            )
            .unwrap();
        for query in ["éTAGÈRE", "ΔΟΚΙΜΉ"] {
            let count: i64 = connection
                .query_row(
                    &format!("SELECT count(*) FROM ({VERSION_SEARCH_SQL})"),
                    [query],
                    |row| row.get(0),
                )
                .unwrap();
            assert_eq!(count, 1, "{query}");
        }
        let count: i64 = connection
            .query_row(
                &format!("SELECT count(*) FROM ({VERSION_SEARCH_SQL})"),
                ["unrelated"],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(count, 0);
    }
}

#[tauri::command]
pub fn cancel_restore(app: tauri::AppHandle) -> Result<(), String> {
    use tauri::Manager;
    let _guard = RESTORE_LOCK.lock().map_err(db_err)?;
    let p = app
        .path()
        .app_data_dir()
        .map_err(db_err)?
        .join("restore-pending.db");
    if p.exists() {
        fs::remove_file(p).map_err(db_err)?
    }
    Ok(())
}
#[tauri::command]
pub fn batch_text(
    ids: Vec<i64>,
    description: Option<String>,
    notes: Option<String>,
    append: bool,
    db: State<'_, Database>,
) -> Result<(), String> {
    let mut c = db.0.lock().map_err(db_err)?;
    batch_text_with(
        &mut c,
        &ids,
        description.as_deref(),
        notes.as_deref(),
        append,
    )
}
fn batch_text_with(
    c: &mut Connection,
    ids: &[i64],
    description: Option<&str>,
    notes: Option<&str>,
    append: bool,
) -> Result<(), String> {
    if ids.is_empty()
        || ids.len() > 1000
        || description.is_some_and(|s| s.len() > 16384)
        || notes.is_some_and(|s| s.len() > 65536)
    {
        return Err("Invalid batch".into());
    }
    if description.is_none() && notes.is_none() {
        return Err("Choose a description or notes change".into());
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
    for id in ids {
        let (d, n): (String, String) = tx
            .query_row(
                "SELECT description,notes FROM assets WHERE id=?1",
                [id],
                |r| Ok((r.get(0)?, r.get(1)?)),
            )
            .map_err(db_err)?;
        let merge = |old: String, new: Option<&str>| match new {
            None => old,
            Some(v) if append && !old.is_empty() => format!("{old}\n{v}"),
            Some(v) => v.to_string(),
        };
        let d = merge(d, description);
        let n = merge(n, notes);
        if d.len() > 16384 || n.len() > 65536 {
            return Err("Result exceeds metadata limits".into());
        }
        tx.execute(
            "UPDATE assets SET description=?1,notes=?2 WHERE id=?3",
            params![d, n, id],
        )
        .map_err(db_err)?;
    }
    tx.commit().map_err(db_err)
}

#[cfg(test)]
mod batch_text_tests {
    use super::batch_text_with;
    use rusqlite::Connection;

    fn connection() -> Connection {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch(
            "CREATE TABLE assets(id INTEGER PRIMARY KEY, description TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '');
             INSERT INTO assets(id,description,notes) VALUES(1,'intro','first note'),(2,'','second note');",
        )
        .unwrap();
        c
    }

    #[test]
    fn appends_or_replaces_batch_text_for_every_selected_model() {
        let mut c = connection();
        batch_text_with(&mut c, &[1, 2], Some("added"), Some("reviewed"), true).unwrap();
        let first: (String, String) = c
            .query_row(
                "SELECT description,notes FROM assets WHERE id=1",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        let second: (String, String) = c
            .query_row(
                "SELECT description,notes FROM assets WHERE id=2",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!(
            first,
            ("intro\nadded".into(), "first note\nreviewed".into())
        );
        assert_eq!(second, ("added".into(), "second note\nreviewed".into()));

        batch_text_with(&mut c, &[1, 2], Some("replacement"), None, false).unwrap();
        let descriptions: Vec<String> = c
            .prepare("SELECT description FROM assets ORDER BY id")
            .unwrap()
            .query_map([], |row| row.get(0))
            .unwrap()
            .collect::<Result<_, _>>()
            .unwrap();
        assert_eq!(descriptions, vec!["replacement", "replacement"]);
    }

    #[test]
    fn missing_model_rejects_the_batch_before_any_update() {
        let mut c = connection();
        let error = batch_text_with(&mut c, &[1, 99], Some("partial"), None, false).unwrap_err();
        let description: String = c
            .query_row("SELECT description FROM assets WHERE id=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(error, "One or more selected models no longer exist");
        assert_eq!(description, "intro");
    }

    #[test]
    fn metadata_limit_failure_rolls_back_prior_rows_and_duplicate_ids_are_rejected() {
        let mut c = connection();
        let oversized = "x".repeat(16_384);
        c.execute(
            "UPDATE assets SET description=?1 WHERE id=2",
            [oversized.as_str()],
        )
        .unwrap();

        let error = batch_text_with(&mut c, &[1, 2], Some("tail"), None, true).unwrap_err();
        let first: String = c
            .query_row("SELECT description FROM assets WHERE id=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(error, "Result exceeds metadata limits");
        assert_eq!(first, "intro");

        let duplicate_error =
            batch_text_with(&mut c, &[1, 1], Some("change"), None, false).unwrap_err();
        assert_eq!(
            duplicate_error,
            "Model selection contains an invalid or repeated ID"
        );
    }
}

#[tauri::command]
pub fn catalog_counts(db: State<'_, Database>) -> Result<Vec<(String, i64)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut out = vec![];
    for (label, sql) in [
        ("Models", "SELECT count(*) FROM assets"),
        ("Favorites", "SELECT count(*) FROM assets WHERE favorite=1"),
        (
            "Missing locations",
            "SELECT count(*) FROM file_locations WHERE available=0",
        ),
        ("Tags", "SELECT count(*) FROM tags"),
        ("Collections", "SELECT count(*) FROM collections"),
        ("Companions", "SELECT count(*) FROM companions"),
        (
            "Custom thumbnails",
            "SELECT count(*) FROM custom_thumbnails",
        ),
        (
            "Indexed embeddings (may need refresh)",
            "SELECT count(*) FROM semantic_embeddings",
        ),
        ("Print jobs", "SELECT count(*) FROM print_history"),
    ] {
        out.push((
            label.into(),
            c.query_row(sql, [], |r| r.get(0)).map_err(db_err)?,
        ));
    }
    Ok(out)
}
