use super::{db_err, Database};
use serde::Serialize;
use std::{
    collections::HashMap,
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, LazyLock, Mutex,
    },
};
use tauri::{AppHandle, Manager};
pub(crate) static CACHE_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());
static ACTIVE_EXTRACTIONS: LazyLock<Mutex<HashMap<i64, Arc<AtomicBool>>>> =
    LazyLock::new(|| Mutex::new(HashMap::new()));
const MAX_ENTRY: u64 = 128 * 1024 * 1024;
const MAX_ENTRIES: usize = 10000;

fn check_extraction_cancelled(cancelled: &AtomicBool) -> Result<(), String> {
    if cancelled.load(Ordering::SeqCst) {
        Err("Archive extraction cancelled".into())
    } else {
        Ok(())
    }
}

pub(crate) fn write_extracted_cancellable<R: Read>(
    mut reader: R,
    destination: &Path,
    expected_size: u64,
    cancelled: &AtomicBool,
) -> Result<(), String> {
    check_extraction_cancelled(cancelled)?;
    let mut output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(destination)
        .map_err(db_err)?;
    let cleanup = super::file_safety::RemoveOnDrop::new(destination.to_path_buf());
    let result = (|| {
        let mut copied = 0u64;
        let mut buffer = [0u8; 64 * 1024];
        loop {
            check_extraction_cancelled(cancelled)?;
            let read = reader.read(&mut buffer).map_err(db_err)?;
            if read == 0 {
                break;
            }
            copied = copied
                .checked_add(read as u64)
                .ok_or("Unexpected decompressed size")?;
            if copied > expected_size || copied > MAX_ENTRY {
                return Err("Unexpected decompressed size".into());
            }
            output.write_all(&buffer[..read]).map_err(db_err)?;
        }
        if copied != expected_size {
            return Err("Unexpected decompressed size".into());
        }
        check_extraction_cancelled(cancelled)?;
        output.flush().map_err(db_err)
    })();
    drop(output);
    result?;
    cleanup.disarm();
    Ok(())
}

fn keep_extraction_after_validation(
    destination: &Path,
    validate: impl FnOnce() -> Result<(), String>,
) -> Result<(), String> {
    if let Err(error) = validate() {
        if let Err(cleanup_error) = fs::remove_file(destination) {
            if cleanup_error.kind() != std::io::ErrorKind::NotFound {
                return Err(format!(
                    "{error}; could not remove unverified extracted copy: {cleanup_error}"
                ));
            }
        }
        return Err(error);
    }
    Ok(())
}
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

fn indexed_hash(
    app: &AppHandle,
    id: i64,
    requested: Option<&str>,
    cancelled: Option<&AtomicBool>,
) -> Result<String, String> {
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
            if let Some(cancelled) = cancelled {
                super::archive_catalog::index_if_changed_cancellable(&db.0, id, cancelled)?;
            } else {
                super::archive_catalog::index_if_changed(&db.0, id)?;
            }
            read()?.ok_or("Archive index unavailable")?
        }
    };
    if requested.is_some_and(|value| value != hash) {
        return Err("Archive selection is stale; refresh its members".into());
    }
    Ok(hash)
}

fn verify_indexed_hash(
    app: &AppHandle,
    id: i64,
    expected: &str,
    cancelled: Option<&AtomicBool>,
) -> Result<(), String> {
    let db = app.state::<Database>();
    let snapshot = if let Some(cancelled) = cancelled {
        super::archive_catalog::snapshot_cancellable(&db.0, id, Some(cancelled))?
    } else {
        super::archive_catalog::snapshot(&db.0, id)?
    };
    if snapshot.sha256 != expected {
        if let Some(cancelled) = cancelled {
            super::archive_catalog::ensure_snapshot_cancellable(
                &db.0,
                id,
                &snapshot,
                Some(cancelled),
            )?;
        } else {
            super::archive_catalog::ensure_snapshot(&db.0, id, &snapshot)?;
        }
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
    let cancelled = Arc::new(AtomicBool::new(false));
    {
        let mut active = ACTIVE_EXTRACTIONS.lock().map_err(db_err)?;
        if active.contains_key(&id) {
            return Err("An extraction is already active for this archive".into());
        }
        active.insert(id, Arc::clone(&cancelled));
    }

    let worker_cancelled = Arc::clone(&cancelled);
    let task = tauri::async_runtime::spawn_blocking(move || {
        check_extraction_cancelled(&worker_cancelled)?;
        let expected = indexed_hash(&app, id, None, Some(&worker_cancelled))?;
        let (path, format, size, modified): (String, String, Option<i64>, Option<String>) = {
            let db = app.state::<Database>();
            let c = db.0.lock().map_err(db_err)?;
            c.query_row(
                "SELECT f.path,f.format,f.size_bytes,f.modified_at FROM file_locations f JOIN sources s ON s.id=f.source_id AND s.enabled=1 WHERE f.asset_id=?1 AND f.available=1 AND f.source_id IS NOT NULL AND f.format IN ('zip','7z','rar') ORDER BY f.id LIMIT 1",
                [id],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
            )
            .map_err(db_err)?
        };
        let _guard = CACHE_LOCK.lock().map_err(db_err)?;
        check_extraction_cancelled(&worker_cancelled)?;
        let before = super::file_safety::regular(Path::new(&path))?;
        if !archive_matches_catalog(&before, size, modified.as_deref()) {
            return Err("Archive changed since scan; rescan source".into());
        }

        if format != "zip" {
            let extracted = super::archive_catalog::extract_external(
                &app,
                id,
                index,
                &path,
                &worker_cancelled,
            )?;
            keep_extraction_after_validation(Path::new(&extracted), || {
                let after = super::file_safety::regular(Path::new(&path))?;
                if !super::file_safety::unchanged(&before, &after) {
                    return Err("Archive changed during extraction".into());
                }
                verify_indexed_hash(&app, id, &expected, Some(&worker_cancelled))
            })?;
            return Ok(extracted);
        }

        let file = File::open(&path).map_err(db_err)?;
        if !super::file_safety::unchanged(&before, &file.metadata().map_err(db_err)?) {
            return Err("Archive changed while opening".into());
        }
        let mut zip = zip::ZipArchive::new(file).map_err(db_err)?;
        if zip.len() > MAX_ENTRIES {
            return Err("Archive entry limit exceeded".into());
        }
        let mut member = zip.by_index(index).map_err(db_err)?;
        let name = member.name().map_err(db_err)?.into_owned();
        if !safe_name(&name)
            || !is_model(&name)
            || member.is_dir()
            || member.size() > MAX_ENTRY
            || member
                .unix_mode()
                .is_some_and(|mode| mode & 0o170000 != 0 && mode & 0o170000 != 0o100000)
        {
            return Err("Unsafe or unsupported entry".into());
        }
        let expected_size = member.size();
        let destination = cache_destination(&app, id, index, &name)?;
        let write_result = write_extracted_cancellable(
            &mut member,
            &destination,
            expected_size,
            &worker_cancelled,
        );
        drop(member);
        drop(zip);
        write_result?;

        keep_extraction_after_validation(&destination, || {
            let after = super::file_safety::regular(Path::new(&path))?;
            if !super::file_safety::unchanged(&before, &after) {
                return Err("Archive changed during extraction".into());
            }
            verify_indexed_hash(&app, id, &expected, Some(&worker_cancelled))
        })?;
        Ok(destination.to_string_lossy().into_owned())
    })
    .await
    .map_err(db_err);

    let mut active = ACTIVE_EXTRACTIONS.lock().map_err(db_err)?;
    if active
        .get(&id)
        .is_some_and(|current| Arc::ptr_eq(current, &cancelled))
    {
        active.remove(&id);
    }
    drop(active);
    task?
}

#[tauri::command]
pub fn cancel_archive_extraction(id: i64) -> Result<bool, String> {
    let active = ACTIVE_EXTRACTIONS.lock().map_err(db_err)?;
    if let Some(cancelled) = active.get(&id) {
        cancelled.store(true, Ordering::SeqCst);
        Ok(true)
    } else {
        Ok(false)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;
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

    struct CancelAfterFirstRead {
        data: Cursor<Vec<u8>>,
        cancelled: Arc<AtomicBool>,
        signalled: bool,
    }

    impl Read for CancelAfterFirstRead {
        fn read(&mut self, buffer: &mut [u8]) -> std::io::Result<usize> {
            let count = self.data.read(buffer)?;
            if count > 0 && !self.signalled {
                self.signalled = true;
                self.cancelled.store(true, Ordering::SeqCst);
            }
            Ok(count)
        }
    }

    #[test]
    fn cancelled_member_extraction_removes_partial_cache_file() {
        let destination = std::env::temp_dir().join(format!(
            "modelvault-extract-cancel-{}-{}.stl",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let cancelled = Arc::new(AtomicBool::new(false));
        let reader = CancelAfterFirstRead {
            data: Cursor::new(vec![0x5a; 128 * 1024]),
            cancelled: Arc::clone(&cancelled),
            signalled: false,
        };

        let result = write_extracted_cancellable(reader, &destination, 128 * 1024, &cancelled);

        assert_eq!(result.unwrap_err(), "Archive extraction cancelled");
        assert!(cancelled.load(Ordering::SeqCst));
        assert!(!destination.exists());
    }

    #[test]
    fn failed_archive_revalidation_removes_completed_extraction() {
        let destination = std::env::temp_dir().join(format!(
            "modelvault-extract-revalidation-{}-{}.stl",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::write(&destination, b"extracted model").unwrap();

        let result = keep_extraction_after_validation(&destination, || {
            Err("Archive became unavailable during verification".into())
        });

        assert_eq!(
            result.unwrap_err(),
            "Archive became unavailable during verification"
        );
        assert!(!destination.exists());
    }

    #[test]
    fn archive_extraction_can_be_cancelled_by_asset_id() {
        let id = i64::MAX - 23;
        let cancelled = Arc::new(AtomicBool::new(false));
        ACTIVE_EXTRACTIONS
            .lock()
            .unwrap()
            .insert(id, Arc::clone(&cancelled));

        assert!(cancel_archive_extraction(id).unwrap());
        assert!(cancelled.load(Ordering::SeqCst));
        assert!(!cancel_archive_extraction(id + 1).unwrap());

        ACTIVE_EXTRACTIONS.lock().unwrap().remove(&id);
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
 let expected=indexed_hash(&app,id,source_sha256.as_deref(),None)?;
 let (path,format,size,modified):(String,String,Option<i64>,Option<String>)={let db=app.state::<Database>();let c=db.0.lock().map_err(db_err)?;c.query_row("SELECT f.path,f.format,f.size_bytes,f.modified_at FROM file_locations f JOIN sources s ON s.id=f.source_id AND s.enabled=1 WHERE f.asset_id=?1 AND f.available=1 AND f.source_id IS NOT NULL AND f.format IN ('zip','7z','rar') ORDER BY f.id LIMIT 1",[id],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?))).map_err(db_err)?};let before=super::file_safety::regular(Path::new(&path))?;
 if !archive_matches_catalog(&before,size,modified.as_deref()){return Err("Archive changed since scan; rescan source".into())}
 if format!="zip"{let members=super::archive_catalog::list_external(&path)?;let m=members.iter().find(|m|m.index==index).ok_or("Missing entry")?;if !m.safe||!m.model||m.size>64*1024*1024||members.iter().filter(|x|x.name.eq_ignore_ascii_case(&m.name)).count()!=1{return Err("Unsafe or oversized entry".into())}let bytes=super::archive_catalog::run_external(&["x","-so","-spd","-y","-pMODELVAULT_NO_PASSWORD","--",&path,&m.name],64*1024*1024)?;let after=super::file_safety::regular(Path::new(&path))?;if bytes.len() as u64!=m.size||!super::file_safety::unchanged(&before,&after){return Err("Archive changed or invalid entry size".into())}verify_indexed_hash(&app,id,&expected,None)?;return Ok(tauri::ipc::Response::new(bytes))}
 let file=File::open(&path).map_err(db_err)?;if !super::file_safety::unchanged(&before,&file.metadata().map_err(db_err)?){return Err("Archive changed while opening".into())}
 let mut z=zip::ZipArchive::new(file).map_err(db_err)?;
 if z.len()>MAX_ENTRIES{return Err("Archive entry limit exceeded".into())}
 let mut f=z.by_index(index).map_err(db_err)?;let size=f.size();let name=f.name().map_err(db_err)?.into_owned();
 if !safe_name(&name)||!is_model(&name)||f.is_dir()||size>64*1024*1024||f.unix_mode().map(|m|m&0o170000!=0&&m&0o170000!=0o100000).unwrap_or(false){return Err("Unsafe or oversized STL entry".into())}
 let mut bytes=Vec::new();(&mut f).take(64*1024*1024+1).read_to_end(&mut bytes).map_err(db_err)?;drop(f);drop(z);
 let after=super::file_safety::regular(Path::new(&path))?;if bytes.len() as u64!=size||!super::file_safety::unchanged(&before,&after){return Err("Archive changed or invalid entry size".into())}verify_indexed_hash(&app,id,&expected,None)?;Ok(tauri::ipc::Response::new(bytes))
 }).await.map_err(db_err)?
}

const MAX_COMPANIONS: usize = 128;
const MAX_COMPANION_BYTES: u64 = 64 * 1024 * 1024;
const MAX_COMPANION_TOTAL: usize = 128 * 1024 * 1024;

fn archive_companion_path(
    model_name: &str,
    relative: &str,
    format: &str,
) -> Result<String, String> {
    if !safe_name(model_name)
        || relative.is_empty()
        || relative.starts_with('/')
        || relative.contains('\\')
        || relative.contains(':')
        || relative.contains('?')
        || relative.contains('#')
        || relative.chars().any(|c| c.is_control())
    {
        return Err("Invalid archive companion path".into());
    }
    let mut parts: Vec<&str> = model_name
        .rsplit_once('/')
        .map(|(parent, _)| parent.split('/').collect())
        .unwrap_or_default();
    for part in relative.split('/') {
        match part {
            "" | "." => return Err("Invalid archive companion path".into()),
            ".." => {
                if parts.pop().is_none() {
                    return Err("Archive companion escapes archive root".into());
                }
            }
            value
                if value.ends_with('.')
                    || value.ends_with(' ')
                    || value.chars().any(|c| c.is_control()) =>
            {
                return Err("Invalid archive companion path".into());
            }
            value => parts.push(value),
        }
    }
    if parts.is_empty() {
        return Err("Invalid archive companion path".into());
    }
    let resolved = parts.join("/");
    if !safe_name(&resolved) {
        return Err("Invalid archive companion path".into());
    }
    let extension = Path::new(&resolved)
        .extension()
        .and_then(|v| v.to_str())
        .unwrap_or("")
        .to_ascii_lowercase();
    let supported = match format {
        "obj" => matches!(
            extension.as_str(),
            "mtl" | "png" | "jpg" | "jpeg" | "webp" | "bmp"
        ),
        "gltf" | "glb" => matches!(
            extension.as_str(),
            "bin" | "png" | "jpg" | "jpeg" | "webp" | "bmp" | "ktx2"
        ),
        "fbx" => matches!(extension.as_str(), "png" | "jpg" | "jpeg" | "webp" | "bmp"),
        _ => false,
    };
    if !supported {
        return Err("Unsupported archive companion type".into());
    }
    Ok(resolved)
}

fn zip_archive_member_name(
    archive: &mut zip::ZipArchive<File>,
    index: usize,
    require_model: bool,
) -> Result<(String, u64), String> {
    let member = archive.by_index(index).map_err(db_err)?;
    let name = member.name().map_err(db_err)?.into_owned();
    let regular = member
        .unix_mode()
        .map(|mode| mode & 0o170000 == 0 || mode & 0o170000 == 0o100000)
        .unwrap_or(true);
    if !safe_name(&name)
        || (require_model && !is_model(&name))
        || member.is_dir()
        || !regular
        || member.size() > MAX_COMPANION_BYTES
    {
        return Err("Unsafe or oversized archive member".into());
    }
    let size = member.size();
    Ok((name, size))
}

fn read_zip_archive_member(
    archive: &mut zip::ZipArchive<File>,
    index: usize,
) -> Result<(String, Vec<u8>), String> {
    let (name, size) = zip_archive_member_name(archive, index, false)?;
    let mut member = archive.by_index(index).map_err(db_err)?;
    let mut bytes = Vec::new();
    member
        .by_ref()
        .take(MAX_COMPANION_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(db_err)?;
    if bytes.len() as u64 != size {
        return Err("Invalid archive member size".into());
    }
    Ok((name, bytes))
}

fn archive_companion_bytes(
    path: &str,
    format: &str,
    index: usize,
    relatives: &[String],
) -> Result<Vec<Vec<u8>>, String> {
    let mut output = Vec::with_capacity(relatives.len());
    if format == "zip" {
        let file = File::open(path).map_err(db_err)?;
        let mut archive = zip::ZipArchive::new(file).map_err(db_err)?;
        if archive.len() > MAX_ENTRIES {
            return Err("Archive entry limit exceeded".into());
        }
        let (model_name, _) = zip_archive_member_name(&mut archive, index, true)?;
        let mut model_matches = 0;
        for entry in 0..archive.len() {
            let member = archive.by_index(entry).map_err(db_err)?;
            if member
                .name()
                .map_err(db_err)?
                .eq_ignore_ascii_case(&model_name)
            {
                model_matches += 1;
            }
        }
        if model_matches != 1 {
            return Err("Archive model is ambiguous".into());
        }
        let model_format = Path::new(&model_name)
            .extension()
            .and_then(|v| v.to_str())
            .unwrap_or("")
            .to_ascii_lowercase();
        let targets = relatives
            .iter()
            .map(|relative| archive_companion_path(&model_name, relative, &model_format))
            .collect::<Result<Vec<_>, _>>()?;
        for target in targets {
            let mut matches = Vec::new();
            for entry in 0..archive.len() {
                let member = archive.by_index(entry).map_err(db_err)?;
                if member.name().map_err(db_err)?.eq_ignore_ascii_case(&target) {
                    matches.push(entry);
                }
            }
            if matches.len() != 1 {
                return Err("Archive companion is missing or ambiguous".into());
            }
            output.push(read_zip_archive_member(&mut archive, matches[0])?.1);
        }
    } else {
        let members = super::archive_catalog::list_external(path)?;
        let model = members
            .iter()
            .find(|member| member.index == index)
            .ok_or("Missing archive model")?;
        if !model.safe || !model.model {
            return Err("Unsafe archive model".into());
        }
        let model_name = model.name.clone();
        if members
            .iter()
            .filter(|member| member.name.eq_ignore_ascii_case(&model_name))
            .count()
            != 1
        {
            return Err("Archive model is ambiguous".into());
        }
        let model_format = Path::new(&model_name)
            .extension()
            .and_then(|v| v.to_str())
            .unwrap_or("")
            .to_ascii_lowercase();
        let targets = relatives
            .iter()
            .map(|relative| archive_companion_path(&model_name, relative, &model_format))
            .collect::<Result<Vec<_>, _>>()?;
        for target in targets {
            let matches: Vec<_> = members
                .iter()
                .filter(|member| member.name.eq_ignore_ascii_case(&target))
                .collect();
            if matches.len() != 1 || !matches[0].safe || matches[0].size > MAX_COMPANION_BYTES {
                return Err("Archive companion is missing, unsafe, or ambiguous".into());
            }
            let bytes = super::archive_catalog::run_external(
                &[
                    "x",
                    "-so",
                    "-spd",
                    "-y",
                    "-pMODELVAULT_NO_PASSWORD",
                    "--",
                    path,
                    &matches[0].name,
                ],
                MAX_COMPANION_BYTES as usize,
            )?;
            if bytes.len() as u64 != matches[0].size {
                return Err("Invalid archive companion size".into());
            }
            output.push(bytes);
        }
    }
    let total = output.iter().try_fold(0usize, |sum, bytes| {
        sum.checked_add(bytes.len())
            .ok_or("Archive companion size overflow")
    })?;
    if total > MAX_COMPANION_TOTAL {
        return Err("Archive companion budget exceeded".into());
    }
    Ok(output)
}

#[tauri::command]
pub async fn archive_companions(
    id: i64,
    index: usize,
    source_sha256: Option<String>,
    relatives: Vec<String>,
    app: AppHandle,
) -> Result<tauri::ipc::Response, String> {
    if relatives.is_empty() || relatives.len() > MAX_COMPANIONS {
        return Err("Select 1–128 archive companions".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        let expected = indexed_hash(&app, id, source_sha256.as_deref(), None)?;
        let (path, format, size, modified): (String, String, Option<i64>, Option<String>) = {
            let db = app.state::<Database>();
            let c = db.0.lock().map_err(db_err)?;
            c.query_row("SELECT f.path,f.format,f.size_bytes,f.modified_at FROM file_locations f JOIN sources s ON s.id=f.source_id AND s.enabled=1 WHERE f.asset_id=?1 AND f.available=1 AND f.source_id IS NOT NULL AND f.format IN ('zip','7z','rar') ORDER BY f.id LIMIT 1", [id], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?))).map_err(db_err)?
        };
        let before = super::file_safety::regular(Path::new(&path))?;
        if !archive_matches_catalog(&before, size, modified.as_deref()) {
            return Err("Archive changed since scan; rescan source".into());
        }
        let files = archive_companion_bytes(&path, &format, index, &relatives)?;
        let after = super::file_safety::regular(Path::new(&path))?;
        if !super::file_safety::unchanged(&before, &after) {
            return Err("Archive changed while reading companions".into());
        }
        verify_indexed_hash(&app, id, &expected, None)?;
        let mut response = Vec::new();
        response.extend_from_slice(&(files.len() as u32).to_le_bytes());
        for bytes in files {
            let length = u32::try_from(bytes.len()).map_err(db_err)?;
            response.extend_from_slice(&length.to_le_bytes());
            response.extend_from_slice(&bytes);
        }
        Ok(tauri::ipc::Response::new(response))
    })
    .await
    .map_err(db_err)?
}

#[cfg(test)]
mod companion_path_tests {
    use super::*;

    #[test]
    fn archive_companion_paths_stay_within_the_archive_root() {
        assert_eq!(
            archive_companion_path("models/robot/model.obj", "materials/red.mtl", "obj").unwrap(),
            "models/robot/materials/red.mtl"
        );
        assert_eq!(
            archive_companion_path("models/robot/model.obj", "../textures/red.png", "obj").unwrap(),
            "models/textures/red.png"
        );
        for path in [
            "../../../escape.png",
            "/absolute.png",
            "https://example.test/red.png",
            "C:/red.png",
            "red.png?query",
            "red\\blue.png",
            "red.txt",
        ] {
            assert!(
                archive_companion_path("models/robot/model.obj", path, "obj").is_err(),
                "{path}"
            );
        }
        assert!(archive_companion_path("models/robot/model.obj", "mesh.bin", "obj").is_err());
        assert!(archive_companion_path("models/robot/model.obj", "mesh.bin", "gltf").is_ok());
    }

    #[test]
    fn archive_companion_batch_reads_only_unambiguous_siblings() {
        use std::{
            fs,
            io::Write,
            time::{SystemTime, UNIX_EPOCH},
        };
        let path = std::env::temp_dir().join(format!(
            "modelvault-companions-{}-{}.zip",
            std::process::id(),
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        let mut archive = zip::ZipWriter::new(File::create(&path).unwrap());
        let options = zip::write::SimpleFileOptions::default();
        for (name, bytes) in [
            ("models/robot/model.obj", b"mtllib robot.mtl".as_slice()),
            ("models/robot/robot.mtl", b"newmtl red".as_slice()),
            ("models/textures/red.png", b"image".as_slice()),
        ] {
            archive.start_file(name, options).unwrap();
            archive.write_all(bytes).unwrap();
        }
        archive.finish().unwrap();

        let result = archive_companion_bytes(
            path.to_str().unwrap(),
            "zip",
            0,
            &["robot.mtl".into(), "../textures/red.png".into()],
        )
        .unwrap();
        assert_eq!(result, [b"newmtl red".to_vec(), b"image".to_vec()]);
        fs::remove_file(path).unwrap();
    }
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
