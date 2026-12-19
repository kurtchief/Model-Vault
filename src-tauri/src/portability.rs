use super::{db_err, Database};
use base64::engine::general_purpose::STANDARD as BASE64;
use base64::Engine;
use rusqlite::{params, Connection, OpenFlags, OptionalExtension};
use serde::{Deserialize, Serialize};
use std::{
    fs,
    io::Read,
    path::{Path, PathBuf},
};
use tauri::State;

const MAX_PORTABLE_THUMBNAIL_BYTES: usize = 4 * 1024 * 1024;
const MAX_PORTABLE_THUMBNAILS_TOTAL_BYTES: usize = 24 * 1024 * 1024;
const MAX_PORTABLE_THUMBNAIL_BASE64_BYTES: usize = 4 * MAX_PORTABLE_THUMBNAIL_BYTES.div_ceil(3);

#[derive(Serialize, Deserialize, Clone)]
struct Record {
    path: String,
    name: String,
    description: String,
    notes: String,
    favorite: bool,
    tags: Vec<String>,
    collections: Vec<String>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    companions: Vec<PortableCompanion>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    versions: Vec<PortableVersion>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    thumbnail: Option<PortableThumbnail>,
}
#[derive(Serialize, Deserialize, Clone)]
struct PortableCompanion {
    file_name: String,
    label: String,
}
#[derive(Serialize, Deserialize, Clone)]
struct PortableVersion {
    path: String,
    label: String,
}
#[derive(Serialize, Deserialize, Clone)]
struct PortableThumbnail {
    mime: String,
    data: String,
}
#[derive(Serialize, Debug, PartialEq, Eq)]
pub struct PortableImportSummary {
    matched: usize,
    missing: usize,
    thumbnail_updates: usize,
    companion_label_updates: usize,
    version_links: usize,
}

fn validate_thumbnail_data(mime: &str, data: &[u8]) -> Result<(), String> {
    if data.is_empty() || data.len() > MAX_PORTABLE_THUMBNAIL_BYTES {
        return Err("Portable thumbnail must be non-empty and no larger than 4 MiB".into());
    }
    match mime {
        "image/png" if data.starts_with(b"\x89PNG\r\n\x1a\n") => Ok(()),
        "image/jpeg" if data.starts_with(&[255, 216, 255]) => Ok(()),
        _ => Err("Portable thumbnail type does not match supported PNG/JPEG bytes".into()),
    }
}

fn decode_portable_thumbnail(thumbnail: &PortableThumbnail) -> Result<Vec<u8>, String> {
    if thumbnail.data.len() > MAX_PORTABLE_THUMBNAIL_BASE64_BYTES {
        return Err("Portable thumbnail exceeds 4 MiB".into());
    }
    let bytes = BASE64
        .decode(&thumbnail.data)
        .map_err(|_| "Invalid portable thumbnail encoding")?;
    validate_thumbnail_data(&thumbnail.mime, &bytes)?;
    Ok(bytes)
}

fn account_portable_thumbnail_bytes(total: &mut usize, bytes: usize) -> Result<(), String> {
    *total = total
        .checked_add(bytes)
        .ok_or("Portable thumbnails exceed the 24 MiB total limit")?;
    if *total > MAX_PORTABLE_THUMBNAILS_TOTAL_BYTES {
        return Err("Portable thumbnails exceed the 24 MiB total limit".into());
    }
    Ok(())
}

fn names(statement: &mut rusqlite::Statement<'_>, id: i64) -> Result<Vec<String>, String> {
    let rows = statement.query_map([id], |r| r.get(0)).map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn export_portable(path: String, db: State<'_, Database>) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    let out = export_portable_records(&c)?;
    let bytes = serde_json::to_vec_pretty(&out).map_err(db_err)?;
    if bytes.len() > 64 * 1024 * 1024 {
        return Err("Export exceeds 64 MiB".into());
    }
    super::file_safety::write_new_file(Path::new(&path), &bytes)
}

fn export_portable_records(c: &Connection) -> Result<Vec<Record>, String> {
    let mut s=c.prepare("SELECT a.id,l.path,a.display_name,a.description,a.notes,a.favorite FROM assets a JOIN file_locations l ON l.asset_id=a.id WHERE l.id=(SELECT min(id) FROM file_locations WHERE asset_id=a.id) ORDER BY a.id").map_err(db_err)?;
    let mut tag_statement = c
        .prepare("SELECT name FROM tags JOIN asset_tags ON tags.id=tag_id WHERE asset_id=?1")
        .map_err(db_err)?;
    let mut collection_statement = c
        .prepare("SELECT name FROM collections JOIN collection_items ON collections.id=collection_id WHERE asset_id=?1")
        .map_err(db_err)?;
    let mut companion_statement = c
        .prepare("SELECT path,label FROM companions WHERE asset_id=?1 ORDER BY id")
        .map_err(db_err)?;
    let mut version_statement = c
        .prepare("SELECT f.path,v.label FROM model_versions v JOIN file_locations f ON f.id=(SELECT min(id) FROM file_locations WHERE asset_id=v.related_id) WHERE v.asset_id=?1 ORDER BY v.related_id")
        .map_err(db_err)?;
    let mut thumbnail_statement = c
        .prepare("SELECT mime,data FROM custom_thumbnails WHERE asset_id=?1")
        .map_err(db_err)?;
    let mut rows = s.query([]).map_err(db_err)?;
    let mut out = vec![];
    let mut thumbnail_total = 0usize;
    while let Some(r) = rows.next().map_err(db_err)? {
        let id = r.get(0).map_err(db_err)?;
        let companion_rows = companion_statement
            .query_map([id], |row| {
                Ok((row.get::<_, String>(0)?, row.get::<_, String>(1)?))
            })
            .map_err(db_err)?;
        let mut companions = Vec::new();
        for row in companion_rows {
            let (path, label) = row.map_err(db_err)?;
            let file_name = Path::new(&path)
                .file_name()
                .and_then(|name| name.to_str())
                .ok_or("Companion path has no portable file name")?;
            companions.push(PortableCompanion {
                file_name: file_name.to_owned(),
                label,
            });
        }
        let version_rows = version_statement
            .query_map([id], |row| {
                Ok(PortableVersion {
                    path: row.get(0)?,
                    label: row.get(1)?,
                })
            })
            .map_err(db_err)?;
        let versions = version_rows
            .collect::<Result<Vec<_>, _>>()
            .map_err(db_err)?;
        let thumbnail_row = thumbnail_statement
            .query_row([id], |row| {
                Ok((row.get::<_, String>(0)?, row.get::<_, Vec<u8>>(1)?))
            })
            .optional()
            .map_err(db_err)?;
        let thumbnail = if let Some((mime, data)) = thumbnail_row {
            validate_thumbnail_data(&mime, &data)?;
            account_portable_thumbnail_bytes(&mut thumbnail_total, data.len())?;
            Some(PortableThumbnail {
                mime,
                data: BASE64.encode(data),
            })
        } else {
            None
        };
        out.push(Record {
            path: r.get(1).map_err(db_err)?,
            name: r.get(2).map_err(db_err)?,
            description: r.get(3).map_err(db_err)?,
            notes: r.get(4).map_err(db_err)?,
            favorite: r.get(5).map_err(db_err)?,
            tags: names(&mut tag_statement, id)?,
            collections: names(&mut collection_statement, id)?,
            companions,
            versions,
            thumbnail,
        });
    }
    Ok(out)
}
#[tauri::command]
pub fn import_portable(
    path: String,
    apply: bool,
    from_prefix: Option<String>,
    to_prefix: Option<String>,
    db: State<'_, Database>,
) -> Result<PortableImportSummary, String> {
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
) -> Result<PortableImportSummary, String> {
    let mut seen = std::collections::HashSet::new();
    let mut thumbnail_total = 0usize;
    let mut thumbnails = Vec::with_capacity(records.len());
    for r in &mut records {
        r.path = remap_portable_path(&r.path, from_prefix, to_prefix)?;
        let source_key = portable_path_key(&r.path);
        let mut version_paths = std::collections::HashSet::new();
        for version in &mut r.versions {
            version.path = remap_portable_path(&version.path, from_prefix, to_prefix)?;
            let version_key = portable_path_key(&version.path);
            if version_key == source_key || !version_paths.insert(version_key) {
                return Err("Invalid or duplicate model-version relationship".into());
            }
        }
        let thumbnail_bytes = if let Some(thumbnail) = &r.thumbnail {
            let data = decode_portable_thumbnail(thumbnail)?;
            account_portable_thumbnail_bytes(&mut thumbnail_total, data.len())?;
            Some(data)
        } else {
            None
        };
        thumbnails.push(thumbnail_bytes);
        if !seen.insert(portable_path_key(&r.path))
            || r.description.len() > 16384
            || r.notes.len() > 65536
            || r.tags.len() + r.collections.len() + r.companions.len() + r.versions.len() > 1000
            || r.tags
                .iter()
                .chain(&r.collections)
                .any(|n| n.trim().is_empty() || n.len() > 200)
            || r.companions.iter().any(|companion| {
                companion.file_name.trim().is_empty()
                    || companion.file_name == "."
                    || companion.file_name == ".."
                    || companion.file_name.contains('/')
                    || companion.file_name.contains('\\')
                    || companion.file_name.len() > 32768
                    || companion.label.trim().is_empty()
                    || companion.label.len() > 200
            })
            || r.versions.iter().any(|version| {
                version.path.len() > 32768
                    || version.label.trim().is_empty()
                    || version.label.len() > 200
            })
        {
            return Err("Invalid or duplicate metadata record".into());
        }
    }

    let paths = records
        .iter()
        .map(|record| record.path.clone())
        .collect::<Vec<_>>();
    let asset_ids = resolve_catalog_paths(c, &paths)?;
    let mut version_edges = Vec::new();
    for (source_index, record) in records.iter().enumerate() {
        for version in &record.versions {
            version_edges.push((source_index, version.path.clone(), version.label.clone()));
        }
    }
    let version_target_ids = resolve_catalog_paths(
        c,
        &version_edges
            .iter()
            .map(|(_, path, _)| path.clone())
            .collect::<Vec<_>>(),
    )?;
    let mut resolved_version_edges = std::collections::HashSet::new();
    for ((source_index, _, _), target_id) in version_edges.iter().zip(&version_target_ids) {
        if let (Some(source_id), Some(target_id)) = (asset_ids[*source_index], target_id) {
            if source_id == *target_id {
                return Err("Model-version relationship resolves to the same catalog model".into());
            }
            if !resolved_version_edges.insert((source_id, *target_id)) {
                return Err("Duplicate portable model-version relationship".into());
            }
        }
    }
    let tx = c.transaction().map_err(db_err)?;
    let mut matched = 0;
    let mut missing = 0;
    let mut thumbnail_updates = 0;
    let mut companion_label_updates = 0;
    let mut version_links = 0;
    for ((r, id), thumbnail_bytes) in records.iter().zip(&asset_ids).zip(&thumbnails) {
        let Some(id) = id else {
            missing += 1;
            continue;
        };
        matched += 1;
        if r.thumbnail.is_some() {
            thumbnail_updates += 1;
        }
        if apply {
            tx.execute(
                "UPDATE assets SET description=?1,notes=?2,favorite=?3 WHERE id=?4",
                params![r.description, r.notes, r.favorite, id],
            )
            .map_err(db_err)?;
            if let (Some(thumbnail), Some(bytes)) = (&r.thumbnail, thumbnail_bytes) {
                tx.execute(
                    "INSERT INTO custom_thumbnails(asset_id,mime,data) VALUES(?1,?2,?3) ON CONFLICT(asset_id) DO UPDATE SET mime=excluded.mime,data=excluded.data",
                    params![id, thumbnail.mime, bytes],
                )
                .map_err(db_err)?;
            }
            for n in &r.tags {
                tx.execute("INSERT OR IGNORE INTO tags(name) VALUES(?1)", [&n])
                    .map_err(db_err)?;
                tx.execute(
                    "INSERT OR IGNORE INTO asset_tags SELECT ?1,id FROM tags WHERE name=?2",
                    params![id, n],
                )
                .map_err(db_err)?;
            }
            for n in &r.collections {
                tx.execute("INSERT OR IGNORE INTO collections(name) VALUES(?1)", [&n])
                    .map_err(db_err)?;
                tx.execute("INSERT OR IGNORE INTO collection_items SELECT id,?1 FROM collections WHERE name=?2",params![id,n]).map_err(db_err)?;
            }
        }
    }
    for (record, id) in records.iter().zip(&asset_ids) {
        let Some(id) = id else { continue };
        for companion in &record.companions {
            let mut statement = tx
                .prepare("SELECT id,path FROM companions WHERE asset_id=?1")
                .map_err(db_err)?;
            let rows = statement
                .query_map([id], |row| {
                    Ok((row.get::<_, i64>(0)?, row.get::<_, String>(1)?))
                })
                .map_err(db_err)?;
            let mut matches = Vec::new();
            for row in rows {
                let (companion_id, path) = row.map_err(db_err)?;
                let file_name = Path::new(&path)
                    .file_name()
                    .and_then(|name| name.to_str())
                    .unwrap_or_default();
                if portable_path_key(file_name) == portable_path_key(&companion.file_name) {
                    matches.push(companion_id);
                }
            }
            match matches.as_slice() {
                [] => missing += 1,
                [companion_id] => {
                    companion_label_updates += 1;
                    if apply {
                        tx.execute(
                            "UPDATE companions SET label=?1 WHERE id=?2 AND asset_id=?3",
                            params![companion.label, companion_id, id],
                        )
                        .map_err(db_err)?;
                    }
                }
                _ => return Err("Portable companion filename matches multiple links".into()),
            }
        }
    }
    for ((source_index, _, label), target_id) in version_edges.iter().zip(version_target_ids) {
        let Some(source_id) = asset_ids[*source_index] else {
            continue;
        };
        let Some(target_id) = target_id else {
            missing += 1;
            continue;
        };
        version_links += 1;
        if apply {
            tx.execute(
                "INSERT INTO model_versions(asset_id,related_id,label) VALUES(?1,?2,?3) ON CONFLICT(asset_id,related_id) DO UPDATE SET label=excluded.label",
                params![source_id, target_id, label],
            )
            .map_err(db_err)?;
        }
    }
    tx.commit().map_err(db_err)?;
    Ok(PortableImportSummary {
        matched,
        missing,
        thumbnail_updates,
        companion_label_updates,
        version_links,
    })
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
    use super::{
        account_portable_thumbnail_bytes, decode_portable_thumbnail, export_portable_records,
        import_portable_records, validate_thumbnail_data, PortableImportSummary, PortableThumbnail,
        PortableVersion, Record, MAX_PORTABLE_THUMBNAILS_TOTAL_BYTES,
        MAX_PORTABLE_THUMBNAIL_BASE64_BYTES, MAX_PORTABLE_THUMBNAIL_BYTES,
    };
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
                 INSERT INTO collection_items(collection_id,asset_id) VALUES(1,1);
                 CREATE TABLE companions(id INTEGER PRIMARY KEY,asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,path TEXT NOT NULL,label TEXT NOT NULL,UNIQUE(asset_id,path));
                 CREATE TABLE model_versions(asset_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,related_id INTEGER NOT NULL REFERENCES assets(id) ON DELETE CASCADE,label TEXT NOT NULL,PRIMARY KEY(asset_id,related_id),CHECK(asset_id<>related_id));
                 CREATE TABLE custom_thumbnails(asset_id INTEGER PRIMARY KEY REFERENCES assets(id) ON DELETE CASCADE,mime TEXT NOT NULL,data BLOB NOT NULL);",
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
            companions: vec![],
            versions: vec![],
            thumbnail: None,
        }
    }

    #[test]
    fn portable_thumbnail_mime_and_size_limits_are_enforced() {
        let png = b"\x89PNG\r\n\x1a\nsynthetic image";
        assert!(validate_thumbnail_data("image/jpeg", png).is_err());
        assert!(
            validate_thumbnail_data("image/png", &vec![0; MAX_PORTABLE_THUMBNAIL_BYTES + 1])
                .is_err()
        );

        let oversized_encoding = PortableThumbnail {
            mime: "image/png".into(),
            data: "A".repeat(MAX_PORTABLE_THUMBNAIL_BASE64_BYTES + 1),
        };
        assert!(decode_portable_thumbnail(&oversized_encoding).is_err());

        let mut total = MAX_PORTABLE_THUMBNAILS_TOTAL_BYTES;
        assert!(account_portable_thumbnail_bytes(&mut total, 1).is_err());
        let mut overflow = usize::MAX;
        assert!(account_portable_thumbnail_bytes(&mut overflow, 1).is_err());
    }

    #[test]
    fn portable_export_and_import_preserve_version_links_and_existing_companion_labels() {
        let source_root = std::env::temp_dir()
            .join("portable-relationship-source")
            .to_string_lossy()
            .into_owned();
        let destination_root = std::env::temp_dir()
            .join("portable-relationship-destination")
            .to_string_lossy()
            .into_owned();
        let source = database(&source_root);
        let source_revision = Path::new(&source_root)
            .join("Project")
            .join("revision.stl")
            .to_string_lossy()
            .into_owned();
        source.execute("INSERT INTO assets(id,display_name,description,notes,favorite) VALUES(2,'Revision','','',0)", []).unwrap();
        source.execute("INSERT INTO file_locations(asset_id,source_id,path,format,available) VALUES(2,1,?1,'stl',1)", [&source_revision]).unwrap();
        source
            .execute(
                "INSERT INTO companions(asset_id,path,label) VALUES(1,?1,'Source manual')",
                [Path::new(&source_root)
                    .join("Project")
                    .join("guide.pdf")
                    .to_string_lossy()
                    .as_ref()],
            )
            .unwrap();
        source
            .execute(
                "INSERT INTO model_versions(asset_id,related_id,label) VALUES(1,2,'Revision')",
                [],
            )
            .unwrap();
        let source_thumbnail = b"\x89PNG\r\n\x1a\nportable thumbnail";
        source
            .execute(
                "INSERT INTO custom_thumbnails(asset_id,mime,data) VALUES(1,'image/png',?1)",
                [source_thumbnail.as_slice()],
            )
            .unwrap();

        let records = export_portable_records(&source).unwrap();
        assert_eq!(records.len(), 2);
        assert_eq!(records[0].companions[0].file_name, "guide.pdf");
        assert_eq!(records[0].versions[0].path, source_revision);
        let portable_thumbnail = records[0].thumbnail.as_ref().unwrap();
        assert_eq!(portable_thumbnail.mime, "image/png");
        assert_eq!(
            decode_portable_thumbnail(portable_thumbnail).unwrap(),
            source_thumbnail
        );

        let mut destination = database(&destination_root);
        let destination_revision = Path::new(&destination_root)
            .join("Project")
            .join("revision.stl")
            .to_string_lossy()
            .into_owned();
        destination.execute("INSERT INTO assets(id,display_name,description,notes,favorite) VALUES(2,'Revision','','',0)", []).unwrap();
        destination.execute("INSERT INTO file_locations(asset_id,source_id,path,format,available) VALUES(2,1,?1,'stl',1)", [&destination_revision]).unwrap();
        destination
            .execute(
                "INSERT INTO companions(asset_id,path,label) VALUES(1,?1,'Old label')",
                [Path::new(&destination_root)
                    .join("Project")
                    .join("guide.pdf")
                    .to_string_lossy()
                    .as_ref()],
            )
            .unwrap();
        destination
            .execute(
                "INSERT INTO custom_thumbnails(asset_id,mime,data) VALUES(1,'image/png',?1)",
                [b"\x89PNG\r\n\x1a\nold thumbnail".as_slice()],
            )
            .unwrap();

        let preview = import_portable_records(
            &mut destination,
            records.clone(),
            false,
            Some(&source_root),
            Some(&destination_root),
        )
        .unwrap();
        assert_eq!(
            preview,
            PortableImportSummary {
                matched: 2,
                missing: 0,
                thumbnail_updates: 1,
                companion_label_updates: 1,
                version_links: 1,
            }
        );
        let before: String = destination
            .query_row("SELECT label FROM companions WHERE asset_id=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(before, "Old label", "preview does not alter relationships");
        assert_eq!(
            destination
                .query_row(
                    "SELECT data FROM custom_thumbnails WHERE asset_id=1",
                    [],
                    |row| row.get::<_, Vec<u8>>(0)
                )
                .unwrap(),
            b"\x89PNG\r\n\x1a\nold thumbnail",
            "preview does not alter thumbnails"
        );
        assert_eq!(
            destination
                .query_row("SELECT count(*) FROM model_versions", [], |row| row
                    .get::<_, i64>(0))
                .unwrap(),
            0
        );

        let applied = import_portable_records(
            &mut destination,
            records,
            true,
            Some(&source_root),
            Some(&destination_root),
        )
        .unwrap();
        assert_eq!(applied, preview);
        assert_eq!(
            destination
                .query_row("SELECT label FROM companions WHERE asset_id=1", [], |row| {
                    row.get::<_, String>(0)
                })
                .unwrap(),
            "Source manual"
        );
        assert_eq!(
            destination
                .query_row(
                    "SELECT label FROM model_versions WHERE asset_id=1 AND related_id=2",
                    [],
                    |row| row.get::<_, String>(0)
                )
                .unwrap(),
            "Revision"
        );
        assert_eq!(
            destination
                .query_row(
                    "SELECT mime FROM custom_thumbnails WHERE asset_id=1",
                    [],
                    |row| row.get::<_, String>(0)
                )
                .unwrap(),
            "image/png"
        );
        assert_eq!(
            destination
                .query_row(
                    "SELECT data FROM custom_thumbnails WHERE asset_id=1",
                    [],
                    |row| row.get::<_, Vec<u8>>(0)
                )
                .unwrap(),
            source_thumbnail
        );
    }

    #[test]
    fn portable_import_accepts_legacy_records_and_rejects_self_version_links() {
        let legacy = r#"{"path":"/library/model.stl","name":"Model","description":"","notes":"","favorite":false,"tags":[],"collections":[]}"#;
        let parsed: Record = serde_json::from_str(legacy).unwrap();
        assert!(parsed.companions.is_empty());
        assert!(parsed.versions.is_empty());
        assert!(parsed.thumbnail.is_none());

        let root = std::env::temp_dir()
            .join("portable-self-version")
            .to_string_lossy()
            .into_owned();
        let mut connection = database(&root);
        let mut invalid = record(
            Path::new(&root)
                .join("Project")
                .join("part.stl")
                .to_string_lossy()
                .into_owned(),
            "must not apply",
        );
        invalid.versions.push(PortableVersion {
            path: invalid.path.clone(),
            label: "Self link".into(),
        });
        assert!(import_portable_records(&mut connection, vec![invalid], true, None, None).is_err());
        assert_eq!(
            connection
                .query_row("SELECT description FROM assets WHERE id=1", [], |row| {
                    row.get::<_, String>(0)
                })
                .unwrap(),
            "old description"
        );

        let mut invalid_thumbnail = record(
            Path::new(&root)
                .join("Project")
                .join("part.stl")
                .to_string_lossy()
                .into_owned(),
            "invalid thumbnail must not apply",
        );
        invalid_thumbnail.thumbnail = Some(PortableThumbnail {
            mime: "image/png".into(),
            data: "not-base64!".into(),
        });
        assert!(import_portable_records(
            &mut connection,
            vec![invalid_thumbnail],
            true,
            None,
            None
        )
        .is_err());
        assert_eq!(
            connection
                .query_row("SELECT description FROM assets WHERE id=1", [], |row| {
                    row.get::<_, String>(0)
                })
                .unwrap(),
            "old description"
        );
        assert_eq!(
            connection
                .query_row("SELECT count(*) FROM custom_thumbnails", [], |row| row
                    .get::<_, i64>(0))
                .unwrap(),
            0
        );

        connection
            .execute(
                "INSERT INTO assets(id,display_name,description,notes,favorite) VALUES(2,'Revision','','',0)",
                [],
            )
            .unwrap();
        let revision_path = Path::new(&root)
            .join("Project")
            .join("revision.stl")
            .to_string_lossy()
            .into_owned();
        let alternate_revision_path = Path::new(&root)
            .join("Copies")
            .join("revision.stl")
            .to_string_lossy()
            .into_owned();
        for path in [&revision_path, &alternate_revision_path] {
            connection
                .execute(
                    "INSERT INTO file_locations(asset_id,source_id,path,format,available) VALUES(2,1,?1,'stl',1)",
                    [path],
                )
                .unwrap();
        }
        let mut duplicate_target = record(
            Path::new(&root)
                .join("Project")
                .join("part.stl")
                .to_string_lossy()
                .into_owned(),
            "also must not apply",
        );
        duplicate_target.versions = vec![
            PortableVersion {
                path: revision_path,
                label: "Primary path".into(),
            },
            PortableVersion {
                path: alternate_revision_path,
                label: "Alternate path".into(),
            },
        ];
        assert!(
            import_portable_records(&mut connection, vec![duplicate_target], true, None, None,)
                .is_err()
        );
        assert_eq!(
            connection
                .query_row("SELECT count(*) FROM model_versions", [], |row| {
                    row.get::<_, i64>(0)
                })
                .unwrap(),
            0
        );
    }

    #[test]
    fn ambiguous_companion_filename_aborts_the_full_metadata_import() {
        let root = std::env::temp_dir()
            .join("portable-ambiguous-companion")
            .to_string_lossy()
            .into_owned();
        let mut connection = database(&root);
        for folder in ["manuals", "references"] {
            let path = Path::new(&root)
                .join(folder)
                .join("guide.pdf")
                .to_string_lossy()
                .into_owned();
            connection
                .execute(
                    "INSERT INTO companions(asset_id,path,label) VALUES(1,?1,?2)",
                    rusqlite::params![path, folder],
                )
                .unwrap();
        }
        let mut portable = record(
            Path::new(&root)
                .join("Project")
                .join("part.stl")
                .to_string_lossy()
                .into_owned(),
            "must roll back",
        );
        portable.companions.push(super::PortableCompanion {
            file_name: "guide.pdf".into(),
            label: "Portable label".into(),
        });

        assert!(
            import_portable_records(&mut connection, vec![portable], true, None, None).is_err()
        );
        assert_eq!(
            connection
                .query_row("SELECT description FROM assets WHERE id=1", [], |row| {
                    row.get::<_, String>(0)
                })
                .unwrap(),
            "old description"
        );
        let labels = connection
            .prepare("SELECT label FROM companions WHERE asset_id=1 ORDER BY label")
            .unwrap()
            .query_map([], |row| row.get::<_, String>(0))
            .unwrap()
            .collect::<Result<Vec<_>, _>>()
            .unwrap();
        assert_eq!(labels, ["manuals", "references"]);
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

        assert_eq!(
            result,
            PortableImportSummary {
                matched: 1,
                missing: 0,
                thumbnail_updates: 0,
                companion_label_updates: 0,
                version_links: 0,
            }
        );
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
        assert_eq!(
            preview,
            PortableImportSummary {
                matched: 1,
                missing: 1,
                thumbnail_updates: 0,
                companion_label_updates: 0,
                version_links: 0,
            }
        );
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
        assert_eq!(applied, preview);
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
