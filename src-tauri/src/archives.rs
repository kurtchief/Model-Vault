use super::{db_err, Database};
use serde::Serialize;
use std::{
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
};
use tauri::{AppHandle, Manager};
pub(crate) static CACHE_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());
const MAX_ENTRY: u64 = 128 * 1024 * 1024;
const MAX_ENTRIES: usize = 10000;
#[derive(Serialize)]
pub struct Entry {
    index: usize,
    name: String,
    size: u64,
    safe: bool,
    model: bool,
}
fn safe_name(name: &str) -> bool {
    !name.is_empty()
        && !name.starts_with('/')
        && !name.contains('\\')
        && !name.contains(':')
        && name.split('/').all(|p| {
            !p.is_empty()
                && p != "."
                && p != ".."
                && !p.ends_with('.')
                && !p.ends_with(' ')
                && !p.chars().any(|c| c.is_control())
        })
}
fn is_model(name: &str) -> bool {
    Path::new(name)
        .extension()
        .and_then(|s| s.to_str())
        .map(|s| {
            matches!(
                s.to_ascii_lowercase().as_str(),
                "stl"
                    | "obj"
                    | "3mf"
                    | "step"
                    | "stp"
                    | "ply"
                    | "glb"
                    | "gltf"
                    | "fbx"
                    | "amf"
                    | "off"
                    | "iges"
                    | "igs"
            )
        })
        .unwrap_or(false)
}
fn archive_location(
    app: &AppHandle,
    id: i64,
) -> Result<(String, Option<i64>, Option<String>), String> {
    let db = app.state::<Database>();
    let c = db.0.lock().map_err(db_err)?;
    c.query_row("SELECT f.path,f.size_bytes,f.modified_at FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.asset_id=?1 AND f.available=1 AND s.enabled=1 AND f.format='zip'",[id],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?))).map_err(db_err)
}
fn archive_matches_catalog(meta: &fs::Metadata, size: Option<i64>, modified: Option<&str>) -> bool {
    let actual_size = i64::try_from(meta.len()).ok();
    let actual_modified = meta
        .modified()
        .ok()
        .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
    actual_size == size && actual_modified.as_deref() == modified
}

fn indexed_hash(app: &AppHandle, id: i64, requested: Option<&str>) -> Result<String, String> {
    let db = app.state::<Database>();
    let read = || -> Result<Option<String>, String> {
        use rusqlite::OptionalExtension;
        let c = db.0.lock().map_err(db_err)?;
        c.query_row(
            "SELECT source_sha256 FROM archive_index_state WHERE asset_id=?1",
            [id],
            |r| r.get(0),
        )
        .optional()
        .map_err(db_err)
    };
    let hash = match read()? {
        Some(hash) => hash,
        None => {
            super::archive_catalog::index_if_changed(&db.0, id)?;
            read()?.ok_or("Archive index unavailable")?
        }
    };
    if requested.is_some_and(|value| value != hash) {
        return Err("Archive selection is stale; refresh its members".into());
    }
    Ok(hash)
}

fn verify_indexed_hash(app: &AppHandle, id: i64, expected: &str) -> Result<(), String> {
    let db = app.state::<Database>();
    let snapshot = super::archive_catalog::snapshot(&db.0, id)?;
    if snapshot.sha256 != expected {
        super::archive_catalog::ensure_snapshot(&db.0, id, &snapshot)?;
        return Err("Archive content changed; refresh its members".into());
    }
    Ok(())
}
#[tauri::command]
pub async fn inspect_archive(id: i64, app: AppHandle) -> Result<Vec<Entry>, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let (path, size, modified) = archive_location(&app, id)?;
        let path = PathBuf::from(path);
        let before = super::file_safety::regular(&path)?;
        if !archive_matches_catalog(&before, size, modified.as_deref()) {
            return Err("Archive changed since scan; rescan source".into());
        }
        let file = File::open(&path).map_err(db_err)?;
        if !super::file_safety::unchanged(&before, &file.metadata().map_err(db_err)?) {
            return Err("Archive changed while opening".into());
        }
        let mut zip = zip::ZipArchive::new(file).map_err(db_err)?;
        if zip.len() > MAX_ENTRIES {
            return Err("Archive entry limit exceeded".into());
        }
        let mut result = vec![];
        for index in 0..zip.len() {
            let f = zip.by_index(index).map_err(db_err)?;
            if f.is_dir() {
                continue;
            }
            let name = f.name().map_err(db_err)?.into_owned();
            let regular = f
                .unix_mode()
                .map(|m| m & 0o170000 == 0 || m & 0o170000 == 0o100000)
                .unwrap_or(true);
            let safe = safe_name(&name) && regular && f.size() <= MAX_ENTRY;
            result.push(Entry {
                index,
                model: is_model(&name),
                name,
                size: f.size(),
                safe,
            });
        }
        drop(zip);
        let after = super::file_safety::regular(&path)?;
        if !super::file_safety::unchanged(&before, &after) {
            return Err("Archive changed during inspection".into());
        }
        Ok(result)
    })
    .await
    .map_err(db_err)?
}
#[tauri::command]
pub async fn extract_archive_entry(
    id: i64,
    index: usize,
    app: AppHandle,
) -> Result<String, String> {
    tauri::async_runtime::spawn_blocking(move||{
 let expected=indexed_hash(&app,id,None)?;
 let (path,format,size,modified):(String,String,Option<i64>,Option<String>)={let db=app.state::<Database>();let c=db.0.lock().map_err(db_err)?;c.query_row("SELECT f.path,f.format,f.size_bytes,f.modified_at FROM file_locations f JOIN sources s ON s.id=f.source_id AND s.enabled=1 WHERE f.asset_id=?1 AND f.available=1 AND f.source_id IS NOT NULL AND f.format IN ('zip','7z','rar') ORDER BY f.id LIMIT 1",[id],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?))).map_err(db_err)?};
 let _guard=CACHE_LOCK.lock().map_err(db_err)?;let before=super::file_safety::regular(Path::new(&path))?;
 if !archive_matches_catalog(&before,size,modified.as_deref()){return Err("Archive changed since scan; rescan source".into())}
 if format!="zip"{let extracted=super::archive_catalog::extract_external(&app,id,index,&path)?;let after=super::file_safety::regular(Path::new(&path))?;let verified=super::file_safety::unchanged(&before,&after).then(||verify_indexed_hash(&app,id,&expected)).unwrap_or_else(||Err("Archive changed during extraction".into()));if let Err(error)=verified{let _=fs::remove_file(&extracted);return Err(error)}return Ok(extracted)}
 let file=File::open(&path).map_err(db_err)?;if !super::file_safety::unchanged(&before,&file.metadata().map_err(db_err)?){return Err("Archive changed while opening".into())}
 let mut zip=zip::ZipArchive::new(file).map_err(db_err)?;
 if zip.len()>MAX_ENTRIES{return Err("Archive entry limit exceeded".into())}
 let mut f=zip.by_index(index).map_err(db_err)?;
 let name=f.name().map_err(db_err)?.into_owned();if !safe_name(&name)||!is_model(&name)||f.is_dir()||f.size()>MAX_ENTRY||f.unix_mode().map(|m|m&0o170000!=0&&m&0o170000!=0o100000).unwrap_or(false){return Err("Unsafe or unsupported entry".into())}
 let dest=cache_destination(&app,id,index,&name)?;
 let mut out=OpenOptions::new().write(true).create_new(true).open(&dest).map_err(db_err)?;
 let cleanup=super::file_safety::RemoveOnDrop::new(dest.clone());
 let result=(||->Result<(),String>{let n=std::io::copy(&mut (&mut f).take(MAX_ENTRY+1),&mut out).map_err(db_err)?;if n>MAX_ENTRY||n!=f.size(){return Err("Unexpected decompressed size".into())}out.flush().map_err(db_err)})();drop(out);drop(f);drop(zip);
 let result=result.and_then(|()|{let after=super::file_safety::regular(Path::new(&path))?;if !super::file_safety::unchanged(&before,&after){return Err("Archive changed during extraction".into())}verify_indexed_hash(&app,id,&expected)});
 result?;cleanup.disarm();Ok(dest.to_string_lossy().into_owned())
 }).await.map_err(db_err)?
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn paths() {
        assert!(safe_name("folder/model.stl"));
        for p in [
            "../x.stl",
            "/x.stl",
            "C:/x.stl",
            "a/../../x.stl",
            "a\\x.stl",
        ] {
            assert!(!safe_name(p));
        }
    }
    #[test]
    fn archive_snapshot_must_match_catalog() {
        let path = std::env::temp_dir().join(format!(
            "modelvault-archive-{}-{}.zip",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::write(&path, b"archive").unwrap();
        let meta = fs::metadata(&path).unwrap();
        let size = i64::try_from(meta.len()).unwrap();
        let modified = meta
            .modified()
            .ok()
            .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339())
            .unwrap();
        assert!(archive_matches_catalog(
            &meta,
            Some(size),
            Some(modified.as_str())
        ));
        assert!(!archive_matches_catalog(
            &meta,
            Some(size + 1),
            Some(modified.as_str())
        ));
        assert!(!archive_matches_catalog(
            &meta,
            Some(size),
            Some("2020-01-01T00:00:00+00:00")
        ));
        fs::remove_file(path).unwrap();
    }
}

pub(crate) fn cache_destination(
    app: &AppHandle,
    id: i64,
    index: usize,
    name: &str,
) -> Result<PathBuf, String> {
    let root = app.path().app_data_dir().map_err(db_err)?.join("extracted");
    fs::create_dir_all(&root).map_err(db_err)?;
    let meta = fs::symlink_metadata(&root).map_err(db_err)?;
    if !meta.is_dir() || meta.file_type().is_symlink() {
        return Err("Unsafe cache directory".into());
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if meta.file_attributes() & 0x400 != 0 {
            return Err("Unsafe cache directory".into());
        }
    }
    let ext = Path::new(&name)
        .extension()
        .and_then(|s| s.to_str())
        .ok_or("Invalid extension")?
        .to_ascii_lowercase();
    let stamp = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(db_err)?
        .as_nanos();
    let dest: PathBuf = root.join(format!("{id}-{index}-{stamp}.{ext}"));
    Ok(dest)
}

#[tauri::command]
pub async fn archive_stl_bytes(
    id: i64,
    index: usize,
    source_sha256: Option<String>,
    app: AppHandle,
) -> Result<tauri::ipc::Response, String> {
    tauri::async_runtime::spawn_blocking(move||{
 let expected=indexed_hash(&app,id,source_sha256.as_deref())?;
 let (path,format,size,modified):(String,String,Option<i64>,Option<String>)={let db=app.state::<Database>();let c=db.0.lock().map_err(db_err)?;c.query_row("SELECT f.path,f.format,f.size_bytes,f.modified_at FROM file_locations f JOIN sources s ON s.id=f.source_id AND s.enabled=1 WHERE f.asset_id=?1 AND f.available=1 AND f.source_id IS NOT NULL AND f.format IN ('zip','7z','rar') ORDER BY f.id LIMIT 1",[id],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?))).map_err(db_err)?};let before=super::file_safety::regular(Path::new(&path))?;
 if !archive_matches_catalog(&before,size,modified.as_deref()){return Err("Archive changed since scan; rescan source".into())}
 if format!="zip"{let members=super::archive_catalog::list_external(&path)?;let m=members.iter().find(|m|m.index==index).ok_or("Missing entry")?;if !m.safe||!m.model||m.size>64*1024*1024||members.iter().filter(|x|x.name.eq_ignore_ascii_case(&m.name)).count()!=1{return Err("Unsafe or oversized entry".into())}let bytes=super::archive_catalog::run_external(&["x","-so","-spd","-y","-pMODELVAULT_NO_PASSWORD","--",&path,&m.name],64*1024*1024)?;let after=super::file_safety::regular(Path::new(&path))?;if bytes.len() as u64!=m.size||!super::file_safety::unchanged(&before,&after){return Err("Archive changed or invalid entry size".into())}verify_indexed_hash(&app,id,&expected)?;return Ok(tauri::ipc::Response::new(bytes))}
 let file=File::open(&path).map_err(db_err)?;if !super::file_safety::unchanged(&before,&file.metadata().map_err(db_err)?){return Err("Archive changed while opening".into())}
 let mut z=zip::ZipArchive::new(file).map_err(db_err)?;
 if z.len()>MAX_ENTRIES{return Err("Archive entry limit exceeded".into())}
 let mut f=z.by_index(index).map_err(db_err)?;let size=f.size();let name=f.name().map_err(db_err)?.into_owned();
 if !safe_name(&name)||!is_model(&name)||f.is_dir()||size>64*1024*1024||f.unix_mode().map(|m|m&0o170000!=0&&m&0o170000!=0o100000).unwrap_or(false){return Err("Unsafe or oversized STL entry".into())}
 let mut bytes=Vec::new();(&mut f).take(64*1024*1024+1).read_to_end(&mut bytes).map_err(db_err)?;drop(f);drop(z);
 let after=super::file_safety::regular(Path::new(&path))?;if bytes.len() as u64!=size||!super::file_safety::unchanged(&before,&after){return Err("Archive changed or invalid entry size".into())}verify_indexed_hash(&app,id,&expected)?;Ok(tauri::ipc::Response::new(bytes))
 }).await.map_err(db_err)?
}

#[tauri::command]
pub async fn export_archive_models(
    id: i64,
    indices: Vec<usize>,
    directory: String,
    app: AppHandle,
) -> Result<Vec<String>, String> {
    if indices.is_empty() || indices.len() > 100 {
        return Err("Select 1–100 models".into());
    }
    let root = PathBuf::from(directory);
    if !root.is_absolute() || !root.is_dir() {
        return Err("Select an existing absolute folder".into());
    }
    let root = fs::canonicalize(root).map_err(db_err)?;
    let mut output = Vec::new();
    for index in indices {
        let cached = extract_archive_entry(id, index, app.clone()).await?;
        let source = Path::new(&cached);
        let dest = root.join(source.file_name().ok_or("Invalid extracted filename")?);
        let mut input = File::open(source).map_err(db_err)?;
        let mut out = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&dest)
            .map_err(db_err)?;
        let cleanup = super::file_safety::RemoveOnDrop::new(dest.clone());
        let result = std::io::copy(&mut input, &mut out).and_then(|_| out.flush());
        drop(out);
        if let Err(e) = result {
            return Err(format!(
                "Export stopped after {} files: {}",
                output.len(),
                e
            ));
        }
        cleanup.disarm();
        output.push(dest.to_string_lossy().into_owned());
    }
    Ok(output)
}
#[tauri::command]
pub async fn launch_archive_model(
    id: i64,
    index: usize,
    printer_id: i64,
    app: AppHandle,
) -> Result<(), String> {
    let exe: String = {
        let db = app.state::<Database>();
        let c = db.0.lock().map_err(db_err)?;
        c.query_row(
            "SELECT slicer FROM printers WHERE id=?1",
            [printer_id],
            |r| r.get(0),
        )
        .map_err(db_err)?
    };
    let executable = Path::new(&exe);
    if !executable.is_absolute()
        || !executable.is_file()
        || !executable
            .extension()
            .and_then(|s| s.to_str())
            .is_some_and(|s| s.eq_ignore_ascii_case("exe"))
    {
        return Err("Configure a slicer executable in Printing".into());
    }
    let path = extract_archive_entry(id, index, app.clone()).await?;
    if !Path::new(&path)
        .extension()
        .and_then(|s| s.to_str())
        .is_some_and(|s| matches!(s, "stl" | "obj" | "3mf" | "amf" | "step" | "stp"))
    {
        return Err("Unsupported slicer format".into());
    }
    std::process::Command::new(executable)
        .arg(path)
        .spawn()
        .map_err(db_err)?;
    Ok(())
}
