use super::{db_err, Database};
use rusqlite::{params, Connection};
use std::{fs, io::Read};
use tauri::State;
const MAX_BYTES: u64 = 64 * 1024 * 1024;
#[tauri::command]
pub async fn model_bytes(
    id: i64,
    location_id: i64,
    db: State<'_, Database>,
) -> Result<tauri::ipc::Response, String> {
    let path = model_path_at_location(id, location_id, &db)?;
    tauri::async_runtime::spawn_blocking(move || read_preview(&path).map(tauri::ipc::Response::new))
        .await
        .map_err(db_err)?
}

fn selected_model_location(
    connection: &Connection,
    id: i64,
    location_id: i64,
) -> Result<(String, String), String> {
    connection
        .query_row(
            "SELECT f.path,f.format FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.id=?1 AND f.asset_id=?2 AND f.available=1 AND s.enabled=1 AND f.format IN ('stl','obj','ply','3mf','amf','glb','gltf','fbx','off','step','stp','iges','igs')",
            params![location_id, id],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .map_err(db_err)
}

pub(crate) fn model_path_at_location(
    id: i64,
    location_id: i64,
    db: &Database,
) -> Result<String, String> {
    let c = db.0.lock().map_err(db_err)?;
    selected_model_location(&c, id, location_id).map(|(path, _)| path)
}

pub(crate) fn model_path(id: i64, db: &Database) -> Result<String, String> {
    let c = db.0.lock().map_err(db_err)?;
    c.query_row(
        "SELECT f.path FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.asset_id=?1 AND f.available=1 AND s.enabled=1 AND f.format IN ('stl','obj','ply','3mf','amf','glb','gltf','fbx','off','step','stp','iges','igs') ORDER BY f.id LIMIT 1",
        [id],
        |row| row.get(0),
    )
    .map_err(db_err)
}

pub(crate) fn read_preview(path: &str) -> Result<Vec<u8>, String> {
    let meta = fs::symlink_metadata(path).map_err(db_err)?;
    if !meta.is_file() || meta.file_type().is_symlink() {
        return Err("Unsafe preview path".into());
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if meta.file_attributes() & 0x400 != 0 {
            return Err("Unsafe preview path".into());
        }
    }
    let file = fs::File::open(path).map_err(db_err)?;
    if file.metadata().map_err(db_err)?.len() > MAX_BYTES {
        return Err("Preview exceeds 64 MiB limit".into());
    }
    let mut bytes = Vec::new();
    file.take(MAX_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(db_err)?;
    if bytes.len() as u64 > MAX_BYTES {
        return Err("Preview exceeds 64 MiB limit".into());
    }
    if path.to_ascii_lowercase().ends_with(".3mf")
        || (path.to_ascii_lowercase().ends_with(".amf") && bytes.starts_with(b"PK"))
    {
        let mut zip = zip::ZipArchive::new(std::io::Cursor::new(&bytes)).map_err(db_err)?;
        if zip.len() > 10000 {
            return Err("Model package entry limit exceeded".into());
        }
        let mut total = 0u64;
        for i in 0..zip.len() {
            let f = zip.by_index(i).map_err(db_err)?;
            total = total.checked_add(f.size()).ok_or("Package size overflow")?;
            if total > 128 * 1024 * 1024 {
                return Err("Model package decompression limit exceeded".into());
            }
        }
    }
    Ok(bytes)
}

#[tauri::command]
pub async fn model_companion(
    id: i64,
    location_id: i64,
    relative: String,
    db: State<'_, Database>,
) -> Result<tauri::ipc::Response, String> {
    let location = {
        let c = db.0.lock().map_err(db_err)?;
        selected_model_location(&c, id, location_id)?
    };
    let (path, format) = location;
    tauri::async_runtime::spawn_blocking(move || {
        let bytes = read_model_companion(&path, &relative, &format)?;
        Ok(tauri::ipc::Response::new(bytes))
    })
    .await
    .map_err(db_err)?
}

fn read_model_companion(path: &str, relative: &str, format: &str) -> Result<Vec<u8>, String> {
    use std::path::{Component, Path};
    if relative.is_empty()
        || relative.contains(':')
        || relative.contains('\\')
        || relative.contains('?')
        || relative.contains('#')
        || relative.chars().any(|c| c.is_control())
    {
        return Err("Invalid companion path".into());
    }
    let rel = Path::new(&relative);
    if !rel.components().all(|c| matches!(c, Component::Normal(_))) {
        return Err("Unsafe companion path".into());
    }
    let ext = rel
        .extension()
        .and_then(|x| x.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    if !(matches!(
        ext.as_str(),
        "bin" | "png" | "jpg" | "jpeg" | "webp" | "bmp" | "ktx2"
    ) || (format == "obj" && ext == "mtl"))
        || !matches!(format, "gltf" | "glb" | "obj" | "fbx")
    {
        return Err("Unsupported companion type".into());
    }
    let base = Path::new(&path)
        .parent()
        .ok_or("Missing parent")?
        .canonicalize()
        .map_err(db_err)?;
    let mut candidate = base.clone();
    for component in rel.components() {
        candidate.push(component.as_os_str());
        let meta = fs::symlink_metadata(&candidate).map_err(db_err)?;
        if meta.file_type().is_symlink() {
            return Err("Companion symlink rejected".into());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if meta.file_attributes() & 0x400 != 0 {
                return Err("Companion reparse point rejected".into());
            }
        }
    }
    let resolved = candidate.canonicalize().map_err(db_err)?;
    if !resolved.starts_with(&base) || !resolved.is_file() {
        return Err("Companion outside model folder".into());
    }
    let mut bytes = Vec::new();
    fs::File::open(resolved)
        .map_err(db_err)?
        .take(MAX_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(db_err)?;
    if bytes.len() as u64 > MAX_BYTES {
        return Err("Companion size limit exceeded".into());
    }
    Ok(bytes)
}

#[cfg(test)]
mod companion_tests {
    use super::{read_model_companion, selected_model_location};
    use rusqlite::Connection;
    use std::fs;
    use std::path::{Path, PathBuf};

    struct Fixture(PathBuf);
    impl Fixture {
        fn new() -> Self {
            let root = std::env::temp_dir().join(format!(
                "modelvault-companion-{}-{}",
                std::process::id(),
                chrono::Utc::now().timestamp_nanos_opt().unwrap()
            ));
            fs::create_dir(&root).unwrap();
            Self(root)
        }
        fn path(&self) -> &Path {
            &self.0
        }
    }
    impl Drop for Fixture {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn reads_only_allowed_files_beneath_the_model_folder() {
        let temp = Fixture::new();
        let folder = temp.path().join("models");
        fs::create_dir_all(folder.join("textures")).unwrap();
        fs::write(folder.join("model.obj"), b"v 0 0 0").unwrap();
        fs::write(folder.join("material.mtl"), b"newmtl red").unwrap();
        fs::write(folder.join("textures").join("color.png"), b"image").unwrap();
        fs::write(temp.path().join("outside.png"), b"outside").unwrap();
        let model = folder.join("model.obj");
        let model = model.to_str().unwrap();
        assert_eq!(
            read_model_companion(model, "material.mtl", "obj").unwrap(),
            b"newmtl red"
        );
        assert_eq!(
            read_model_companion(model, "textures/color.png", "obj").unwrap(),
            b"image"
        );
        assert_eq!(
            read_model_companion(model, "textures/color.png", "fbx").unwrap(),
            b"image"
        );
        assert!(read_model_companion(model, "material.mtl", "fbx").is_err());
        assert!(read_model_companion(model, "material.mtl", "gltf").is_err());
        for path in [
            "../outside.png",
            "/outside.png",
            "https://example.com/a.png",
            "textures\\color.png",
            "a.png?x",
            "secret.txt",
        ] {
            assert!(read_model_companion(model, path, "obj").is_err(), "{path}");
        }
    }

    #[test]
    fn preview_and_sidecars_follow_the_selected_file_location() {
        let temp = Fixture::new();
        let first = temp.path().join("first");
        let second = temp.path().join("second");
        fs::create_dir_all(&first).unwrap();
        fs::create_dir_all(&second).unwrap();
        fs::write(first.join("model.obj"), b"first model").unwrap();
        fs::write(first.join("material.mtl"), b"newmtl first").unwrap();
        fs::write(second.join("model.obj"), b"second model").unwrap();
        fs::write(second.join("material.mtl"), b"newmtl second").unwrap();

        let connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch(
                "CREATE TABLE sources(id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL);
                 CREATE TABLE file_locations(id INTEGER PRIMARY KEY, asset_id INTEGER NOT NULL, source_id INTEGER, path TEXT NOT NULL, available INTEGER NOT NULL, format TEXT NOT NULL);
                 INSERT INTO sources(id,enabled) VALUES(1,1);
                 INSERT INTO file_locations VALUES(10,7,1,'first/model.obj',1,'obj');
                 INSERT INTO file_locations VALUES(11,7,1,'second/model.obj',1,'obj');",
            )
            .unwrap();
        connection
            .execute(
                "UPDATE file_locations SET path=?1 WHERE id=10",
                [first.join("model.obj").to_string_lossy().as_ref()],
            )
            .unwrap();
        connection
            .execute(
                "UPDATE file_locations SET path=?1 WHERE id=11",
                [second.join("model.obj").to_string_lossy().as_ref()],
            )
            .unwrap();

        let (path, format) = selected_model_location(&connection, 7, 11).unwrap();
        assert_eq!(format, "obj");
        assert_eq!(
            read_model_companion(&path, "material.mtl", &format).unwrap(),
            b"newmtl second"
        );
        assert!(selected_model_location(&connection, 8, 11).is_err());
    }

    #[cfg(unix)]
    #[test]
    fn rejects_linked_companion() {
        use std::os::unix::fs::symlink;
        let temp = Fixture::new();
        fs::write(temp.path().join("outside.png"), b"outside").unwrap();
        fs::create_dir(temp.path().join("models")).unwrap();
        symlink(
            temp.path().join("outside.png"),
            temp.path().join("models/link.png"),
        )
        .unwrap();
        assert!(read_model_companion(
            temp.path().join("models/model.obj").to_str().unwrap(),
            "link.png",
            "obj"
        )
        .is_err());
    }
}
