use super::{db_err, Database};
use rusqlite::{params, Connection, OptionalExtension};
use serde::Serialize;
use std::{
    collections::HashMap,
    fs,
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, LazyLock, Mutex,
    },
};
use tauri::{AppHandle, Manager, State};

fn format(path: &Path) -> Option<String> {
    let ext = path.extension()?.to_str()?.to_ascii_lowercase();
    matches!(
        ext.as_str(),
        "stl"
            | "obj"
            | "3mf"
            | "step"
            | "stp"
            | "iges"
            | "igs"
            | "ply"
            | "glb"
            | "gltf"
            | "fbx"
            | "amf"
            | "off"
            | "scad"
            | "blend"
            | "zip"
            | "7z"
            | "rar"
    )
    .then_some(ext)
}
#[derive(Serialize)]
pub struct Job {
    id: i64,
    source_id: Option<i64>,
    status: String,
    discovered: i64,
    errors: i64,
    paused: bool,
}
static PAUSED_SCANS: Mutex<Vec<i64>> = Mutex::new(Vec::new());
static SCAN_CANCELLATION: LazyLock<Mutex<HashMap<i64, Arc<AtomicBool>>>> =
    LazyLock::new(|| Mutex::new(HashMap::new()));

fn scan_paused(id: i64) -> bool {
    PAUSED_SCANS
        .lock()
        .map(|ids| ids.contains(&id))
        .unwrap_or(false)
}

#[tauri::command]
pub fn set_scan_paused(id: i64, value: bool, db: State<'_, Database>) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    let running: bool = c
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM scan_jobs WHERE id=?1 AND status='running')",
            [id],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    if !running {
        return Err("Scan is no longer running".into());
    }
    let mut ids = PAUSED_SCANS.lock().map_err(db_err)?;
    ids.retain(|existing| *existing != id);
    if value {
        ids.push(id);
    }
    Ok(())
}

// Cooperative pause points leave the database unlocked and remain cancellable.
fn scan_can_continue(db: &Mutex<Connection>, id: i64) -> Result<bool, String> {
    loop {
        let status: String = db
            .lock()
            .map_err(db_err)?
            .query_row("SELECT status FROM scan_jobs WHERE id=?1", [id], |r| {
                r.get(0)
            })
            .map_err(db_err)?;
        if status != "running" {
            return Ok(false);
        }
        if !scan_paused(id) {
            return Ok(true);
        }
        std::thread::sleep(std::time::Duration::from_millis(200));
    }
}
#[derive(Serialize)]
pub struct Model {
    id: i64,
    location_id: i64,
    name: String,
    path: String,
    format: String,
    size_bytes: Option<i64>,
    modified_at: Option<String>,
    available: bool,
    thumbnail_revision: i64,
}
#[derive(Serialize)]
pub struct Library {
    total: i64,
    models: Vec<Model>,
}
#[tauri::command]
pub fn library_page(offset: u32, db: State<'_, Database>) -> Result<Library, String> {
    let c = db.0.lock().map_err(db_err)?;
    let total = c
        .query_row(
            "SELECT count(*) FROM file_locations WHERE source_id IS NOT NULL",
            [],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    let mut s=c.prepare("SELECT a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at,f.available,f.id,f.thumbnail_revision FROM file_locations f JOIN assets a ON a.id=f.asset_id WHERE f.source_id IS NOT NULL ORDER BY a.display_name COLLATE NOCASE,f.id LIMIT 100 OFFSET ?1").map_err(db_err)?;
    let models = s
        .query_map([offset], |r| {
            Ok(Model {
                id: r.get(0)?,
                location_id: r.get(7)?,
                name: r.get(1)?,
                path: r.get(2)?,
                format: r.get(3)?,
                size_bytes: r.get(4)?,
                modified_at: r.get(5)?,
                available: r.get(6)?,
                thumbnail_revision: r.get(8)?,
            })
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(Library { total, models })
}
#[tauri::command]
pub fn scan_jobs(db: State<'_, Database>) -> Result<Vec<Job>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT id,source_id,status,discovered,errors FROM scan_jobs ORDER BY id DESC LIMIT 100").map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(Job {
                id: r.get(0)?,
                source_id: r.get(1)?,
                status: r.get(2)?,
                discovered: r.get(3)?,
                errors: r.get(4)?,
                paused: scan_paused(r.get(0)?),
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn cancel_scan(id: i64, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock()
        .map_err(db_err)?
        .execute(
            "UPDATE scan_jobs SET status='cancelling' WHERE id=?1 AND status='running'",
            [id],
        )
        .map_err(db_err)?;
    if let Some(cancelled) = SCAN_CANCELLATION.lock().map_err(db_err)?.get(&id) {
        cancelled.store(true, Ordering::SeqCst);
    }
    Ok(())
}
#[tauri::command]
pub fn start_scan(source_id: i64, app: AppHandle, db: State<'_, Database>) -> Result<i64, String> {
    start_scan_inner(source_id, app, db, false)
}

pub(super) fn start_scheduled_scan(
    source_id: i64,
    app: AppHandle,
    db: State<'_, Database>,
) -> Result<i64, String> {
    start_scan_inner(source_id, app, db, true)
}

fn start_scan_inner(
    source_id: i64,
    app: AppHandle,
    db: State<'_, Database>,
    scheduled: bool,
) -> Result<i64, String> {
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let active: i64 = tx
        .query_row(
            "SELECT count(*) FROM scan_jobs WHERE status IN ('running','cancelling')",
            [],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    if active > 0 {
        return Err("Another scan is already active".into());
    }
    let (root, include_subfolders): (String, bool) = tx
        .query_row(
            "SELECT path,include_subfolders FROM sources WHERE id=?1 AND enabled=1",
            [source_id],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .map_err(db_err)?;
    tx.execute(
        "INSERT INTO scan_jobs(source_id,status) VALUES(?1,'running')",
        [source_id],
    )
    .map_err(db_err)?;
    let id = tx.last_insert_rowid();
    if scheduled {
        tx.execute("INSERT INTO scheduled_scan_jobs(job_id) VALUES(?1)", [id])
            .map_err(db_err)?;
        super::scheduler::advance_schedule(&tx, source_id)?;
    }
    tx.commit().map_err(db_err)?;
    drop(c);
    let cancelled = Arc::new(AtomicBool::new(false));
    SCAN_CANCELLATION
        .lock()
        .map_err(db_err)?
        .insert(id, Arc::clone(&cancelled));
    std::thread::spawn(move || {
        let state = app.state::<Database>();
        let result = scan_cancellable(
            &state.0,
            source_id,
            id,
            PathBuf::from(root),
            include_subfolders,
            &cancelled,
        );
        if let Ok(mut active) = SCAN_CANCELLATION.lock() {
            active.remove(&id);
        }
        if let Ok(mut ids) = PAUSED_SCANS.lock() {
            ids.retain(|existing| *existing != id);
        }
        let scan_error = result.err();
        if let Some(e) = &scan_error {
            super::scheduler::log(&state, "error", &format!("Scan {id}: {e}"));
        } else {
            super::scheduler::log(&state, "info", &format!("Scan {id} ended"));
        }
        let finished = if let Ok(mut c) = state.0.lock() {
            (|| -> Result<(), String> {
                let tx = c.transaction().map_err(db_err)?;
                if let Some(error) = scan_error {
                    record_error(&tx, id, "", &error)?;
                    tx.execute(
                        "UPDATE scan_jobs SET status='failed',finished_at=CURRENT_TIMESTAMP WHERE id=?1",
                        [id],
                    )
                    .map_err(db_err)?;
                }
                if scheduled {
                    let status: String = tx
                        .query_row("SELECT status FROM scan_jobs WHERE id=?1", [id], |r| {
                            r.get(0)
                        })
                        .map_err(db_err)?;
                    super::scheduler::record_scheduled_scan_outcome(&tx, source_id, &status)?;
                    tx.execute("DELETE FROM scheduled_scan_jobs WHERE job_id=?1", [id])
                        .map_err(db_err)?;
                }
                tx.commit().map_err(db_err)?;
                Ok(())
            })()
        } else {
            Err("Scan completion could not lock the catalog".into())
        };
        if let Err(error) = finished {
            super::scheduler::log(&state, "error", &format!("Scan {id} completion: {error}"));
        }
    });
    Ok(id)
}
fn record_error(c: &Connection, id: i64, path: &str, message: &str) -> Result<(), String> {
    c.execute("INSERT INTO scan_errors(job_id,path,message) SELECT ?1,?2,?3 WHERE (SELECT errors FROM scan_jobs WHERE id=?1)<10000",params![id,path,message]).map_err(db_err)?;
    c.execute("UPDATE scan_jobs SET errors=errors+1 WHERE id=?1", [id])
        .map_err(db_err)?;
    Ok(())
}
// Only self-contained formats are eligible for automatic content-based relocation.
fn relocation_format(ext: &str) -> bool {
    matches!(
        ext,
        "stl"
            | "ply"
            | "off"
            | "3mf"
            | "amf"
            | "step"
            | "stp"
            | "iges"
            | "igs"
            | "zip"
            | "7z"
            | "rar"
    )
}
pub(crate) fn stable_hash(path: &Path, meta: &fs::Metadata) -> Result<String, String> {
    stable_hash_inner(path, meta, None)
}
pub(crate) fn stable_hash_cancellable(
    path: &Path,
    meta: &fs::Metadata,
    cancelled: &std::sync::atomic::AtomicBool,
) -> Result<String, String> {
    stable_hash_inner(path, meta, Some(cancelled))
}
fn stable_hash_inner(
    path: &Path,
    meta: &fs::Metadata,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<String, String> {
    stable_hash_with_cancel_check(path, meta, || {
        cancelled.is_some_and(|flag| flag.load(std::sync::atomic::Ordering::SeqCst))
    })
}

fn stable_hash_with_cancel_check(
    path: &Path,
    meta: &fs::Metadata,
    was_cancelled: impl Fn() -> bool,
) -> Result<String, String> {
    use sha2::{Digest, Sha256};
    use std::io::Read;
    if was_cancelled() {
        return Err("Hashing cancelled".into());
    }
    let safe_before = super::file_safety::regular(path)?;
    if !super::file_safety::unchanged(meta, &safe_before) {
        return Err("File changed before hashing".into());
    }
    let mut file = super::file_safety::open_stable_read(path).map_err(db_err)?;
    let before = file.metadata().map_err(db_err)?;
    if !super::file_safety::unchanged(&safe_before, &before) {
        return Err("File changed before hashing".into());
    }
    let mut h = Sha256::new();
    let mut buf = vec![0u8; 65536];
    loop {
        if was_cancelled() {
            return Err("Hashing cancelled".into());
        }
        let n = file.read(&mut buf).map_err(db_err)?;
        if n == 0 {
            break;
        }
        h.update(&buf[..n]);
    }
    if was_cancelled() {
        return Err("Hashing cancelled".into());
    }
    let after = file.metadata().map_err(db_err)?;
    let safe_after = super::file_safety::regular(path)?;
    if !super::file_safety::unchanged(&before, &after)
        || !super::file_safety::unchanged(&before, &safe_after)
    {
        return Err("File changed during hashing".into());
    }
    Ok(format!("{:x}", h.finalize()))
}
fn invalidate_changed_geometry_cache(
    c: &Connection,
    path: &Path,
    ext: &str,
    meta: &fs::Metadata,
    size: i64,
    modified: Option<&str>,
    known_hash: Option<&str>,
) -> Result<(), String> {
    if !matches!(ext, "stl" | "obj" | "ply" | "off" | "3mf") || !(1..=67108864).contains(&size) {
        return Ok(());
    }
    let path_text = path.to_str().ok_or("Unsupported non-Unicode path")?;
    let location: Option<(i64, i64, Option<String>, bool, bool)> = c
        .query_row(
            "SELECT f.id,f.asset_id,f.sha256,EXISTS(SELECT 1 FROM generated_thumbnails g WHERE g.asset_id=f.asset_id) OR EXISTS(SELECT 1 FROM thumbnail_failures t WHERE t.location_id=f.id),f.available=0 FROM file_locations f WHERE f.path=?1 AND f.size_bytes=?2 AND f.modified_at IS ?3 AND f.format=?4 AND (f.sha256 IS NOT NULL OR EXISTS(SELECT 1 FROM geometry_fingerprints g WHERE g.location_id=f.id) OR EXISTS(SELECT 1 FROM geometry_analysis_failures e WHERE e.location_id=f.id) OR EXISTS(SELECT 1 FROM generated_thumbnails g WHERE g.asset_id=f.asset_id) OR EXISTS(SELECT 1 FROM thumbnail_failures t WHERE t.location_id=f.id))",
            params![path_text, size, modified, ext],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?, row.get(4)?)),
        )
        .optional()
        .map_err(db_err)?;
    let Some((location, asset_id, previous_hash, has_cached_thumbnail, was_unavailable)) = location
    else {
        return Ok(());
    };
    let mut statement=c.prepare("SELECT source_sha256 FROM geometry_fingerprints WHERE location_id=?1 UNION ALL SELECT source_sha256 FROM geometry_analysis_failures WHERE location_id=?1").map_err(db_err)?;
    let mut stored = statement
        .query_map([location], |r| r.get::<_, String>(0))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    drop(statement);
    if let Some(hash) = &previous_hash {
        stored.push(hash.clone());
    }
    let safe_meta = super::file_safety::regular(path)?;
    if safe_meta.len() != meta.len() || safe_meta.modified().ok() != meta.modified().ok() {
        return Err("File changed during source scan".into());
    }
    let current_hash = if let Some(hash) = known_hash {
        hash.to_owned()
    } else {
        stable_hash(path, &safe_meta)?
    };
    let unverified_legacy_thumbnail = previous_hash.is_none() && has_cached_thumbnail;
    if unverified_legacy_thumbnail || stored.iter().any(|hash| hash != &current_hash) {
        c.execute(
            "UPDATE file_locations SET thumbnail_revision=thumbnail_revision+1,sha256=coalesce(sha256,?2) WHERE id=?1",
            params![location, current_hash],
        )
        .map_err(db_err)?;
        c.execute(
            "DELETE FROM geometry_fingerprints WHERE location_id=?1",
            [location],
        )
        .map_err(db_err)?;
        c.execute(
            "DELETE FROM geometry_analysis_failures WHERE location_id=?1",
            [location],
        )
        .map_err(db_err)?;
        c.execute(
            "DELETE FROM generated_thumbnails WHERE asset_id=?1",
            [asset_id],
        )
        .map_err(db_err)?;
        c.execute(
            "DELETE FROM thumbnail_failures WHERE location_id=?1",
            [location],
        )
        .map_err(db_err)?;
    } else if was_unavailable {
        // A successful scan after an unavailable interval is a new opportunity
        // to render the unchanged model. Clear failures caused by transient I/O.
        c.execute(
            "DELETE FROM thumbnail_failures WHERE location_id=?1",
            [location],
        )
        .map_err(db_err)?;
    }
    Ok(())
}
// A missing file is not sufficient evidence if its source root is inaccessible.
pub(crate) fn confirmed_missing(path: &Path, root: &Path) -> bool {
    if !fs::metadata(root).map(|m| m.is_dir()).unwrap_or(false) {
        return false;
    }
    matches!(fs::symlink_metadata(path),Err(e) if e.kind()==std::io::ErrorKind::NotFound)
}
fn relocation_candidate(
    c: &Connection,
    _source: i64,
    path: &str,
    ext: &str,
    size: i64,
    hash: &str,
) -> Result<Option<i64>, String> {
    let mut s=c.prepare("SELECT f.id,f.path,s.path FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.sha256=?1 AND f.size_bytes=?2 AND f.format=?3 AND f.path<>?4 AND s.enabled=1 ORDER BY f.id LIMIT 2").map_err(db_err)?;
    let rows = s
        .query_map(params![hash, size, ext, path], |r| {
            Ok((
                r.get::<_, i64>(0)?,
                r.get::<_, String>(1)?,
                r.get::<_, String>(2)?,
            ))
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    if rows.len() != 1 {
        return Ok(None);
    }
    let (id, old, root) = &rows[0];
    // Require a completed prior scan, including when the source changes.
    let eligible:bool=c.query_row("SELECT EXISTS(SELECT 1 FROM file_locations f JOIN scan_jobs j ON j.id=f.seen_job WHERE f.id=?1 AND j.status='completed')",[id],|r|r.get(0)).map_err(db_err)?;
    if eligible && confirmed_missing(Path::new(old), Path::new(root)) {
        Ok(Some(*id))
    } else {
        Ok(None)
    }
}
fn index_file(
    c: &mut Connection,
    source: i64,
    job: i64,
    path: &Path,
    ext: &str,
    meta: &fs::Metadata,
    hash: Option<&str>,
) -> Result<(), String> {
    let p = path.to_str().ok_or("Unsupported non-Unicode path")?;
    let name = path
        .file_name()
        .and_then(|s| s.to_str())
        .ok_or("Invalid filename")?;
    let modified = meta
        .modified()
        .ok()
        .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
    let size = i64::try_from(meta.len()).map_err(db_err)?;
    invalidate_changed_geometry_cache(c, path, ext, meta, size, modified.as_deref(), hash)?;
    let tx = c.transaction().map_err(db_err)?;
    let existing: Option<(i64, Option<i64>)> = tx
        .query_row(
            "SELECT asset_id,source_id FROM file_locations WHERE path=?1",
            [p],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .optional()
        .map_err(db_err)?;
    if let Some((asset, owner)) = existing {
        if owner.is_some() && owner != Some(source) {
            return Ok(());
        }
        tx.execute("DELETE FROM archive_index_state WHERE asset_id=?1 AND EXISTS(SELECT 1 FROM file_locations WHERE path=?2 AND (size_bytes IS NOT ?3 OR modified_at IS NOT ?4))",params![asset,p,size,modified]).map_err(db_err)?;
        tx.execute("DELETE FROM archive_members WHERE archive_id=?1 AND EXISTS(SELECT 1 FROM file_locations WHERE path=?2 AND (size_bytes IS NOT ?3 OR modified_at IS NOT ?4))",params![asset,p,size,modified]).map_err(db_err)?;
        tx.execute("UPDATE file_locations SET sha256=CASE WHEN size_bytes IS ?1 AND modified_at IS ?2 THEN coalesce(?7,sha256) ELSE ?7 END,size_bytes=?1,modified_at=?2,format=?3,available=1,seen_job=?4,source_id=?5 WHERE path=?6",params![size,modified,ext,job,source,p,hash]).map_err(db_err)?;
    } else {
        let relocated = if let Some(hash) = hash {
            relocation_candidate(&tx, source, p, ext, size, hash)?
        } else {
            None
        };
        if let Some(id) = relocated {
            tx.execute("INSERT INTO relocation_history(asset_id,location_id,old_path,new_path,old_source_id,new_source_id,sha256) SELECT asset_id,id,path,?1,source_id,?2,?3 FROM file_locations WHERE id=?4",params![p,source,hash,id]).map_err(db_err)?;
            tx.execute("UPDATE file_locations SET path=?1,source_id=?2,size_bytes=?3,modified_at=?4,format=?5,available=1,seen_job=?6,sha256=?7 WHERE id=?8",params![p,source,size,modified,ext,job,hash,id]).map_err(db_err)?;
        } else {
            tx.execute("INSERT INTO assets(display_name) VALUES(?1)", [name])
                .map_err(db_err)?;
            let asset = tx.last_insert_rowid();
            tx.execute("INSERT INTO file_locations(asset_id,source_id,path,size_bytes,modified_at,format,seen_job,sha256) VALUES(?1,?2,?3,?4,?5,?6,?7,?8)",params![asset,source,p,size,modified,ext,job,hash]).map_err(db_err)?;
        }
    }
    tx.execute(
        "UPDATE scan_jobs SET discovered=discovered+1 WHERE id=?1",
        [job],
    )
    .map_err(db_err)?;
    tx.commit().map_err(db_err)
}
#[cfg(test)]
fn scan(
    db: &Mutex<Connection>,
    source: i64,
    job: i64,
    root: PathBuf,
    include_subfolders: bool,
) -> Result<(), String> {
    let cancelled = AtomicBool::new(false);
    scan_cancellable(db, source, job, root, include_subfolders, &cancelled)
}

fn scan_cancellable(
    db: &Mutex<Connection>,
    source: i64,
    job: i64,
    root: PathBuf,
    include_subfolders: bool,
    cancelled: &AtomicBool,
) -> Result<(), String> {
    scan_cancellable_with_reader(
        db,
        source,
        job,
        root,
        include_subfolders,
        cancelled,
        |path| fs::read_dir(path),
    )
}

fn scan_cancellable_with_reader<F>(
    db: &Mutex<Connection>,
    source: i64,
    job: i64,
    root: PathBuf,
    include_subfolders: bool,
    cancelled: &AtomicBool,
    mut read_directory: F,
) -> Result<(), String>
where
    F: FnMut(&Path) -> std::io::Result<fs::ReadDir>,
{
    if let Ok(meta) = fs::symlink_metadata(&root) {
        if !meta.is_dir() || meta.file_type().is_symlink() {
            return Err("Unsafe source root".into());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if meta.file_attributes() & 0x400 != 0 {
                return Err("Source root is a reparse point".into());
            }
        }
    }
    let fingerprinting = super::relocation::enabled(&*db.lock().map_err(db_err)?)?;
    let mut dirs = vec![root];
    while let Some(dir) = dirs.pop() {
        if !scan_can_continue(db, job)? {
            break;
        }
        let entries = match read_directory(&dir) {
            Ok(e) => e,
            Err(e) => {
                record_error(
                    &*db.lock().map_err(db_err)?,
                    job,
                    &dir.to_string_lossy(),
                    &e.to_string(),
                )?;
                continue;
            }
        };
        for entry in entries {
            if !scan_can_continue(db, job)? {
                break;
            }
            let result = (|| -> Result<(), String> {
                let entry = entry.map_err(db_err)?;
                let path = entry.path();
                let meta = fs::symlink_metadata(&path).map_err(db_err)?;
                if meta.file_type().is_symlink() {
                    return Ok(());
                }
                #[cfg(windows)]
                {
                    use std::os::windows::fs::MetadataExt;
                    if meta.file_attributes() & 0x400 != 0 {
                        return Ok(());
                    }
                }
                if meta.is_dir() {
                    if include_subfolders {
                        dirs.push(path);
                    }
                } else if meta.is_file() {
                    if let Some(ext) = format(&path) {
                        let size = i64::try_from(meta.len()).map_err(db_err)?;
                        let modified = meta
                            .modified()
                            .ok()
                            .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
                        let bounded_geometry =
                            matches!(ext.as_str(), "stl" | "obj" | "ply" | "off" | "3mf")
                                && (1..=67108864).contains(&size);
                        let known: bool = {
                            let c = db.lock().map_err(db_err)?;
                            c.query_row("SELECT EXISTS(SELECT 1 FROM file_locations WHERE path=?1 AND size_bytes=?2 AND modified_at IS ?3 AND sha256 IS NOT NULL)",params![path.to_string_lossy().as_ref(),size,modified],|r|r.get(0)).map_err(db_err)?
                        };
                        let should_hash = (fingerprinting
                            && relocation_format(&ext)
                            && (!known || bounded_geometry))
                            || (bounded_geometry && known);
                        let hash = if should_hash {
                            Some(stable_hash_cancellable(&path, &meta, cancelled)?)
                        } else {
                            None
                        };
                        let mut c = db.lock().map_err(db_err)?;
                        index_file(&mut c, source, job, &path, &ext, &meta, hash.as_deref())?;
                        drop(c);
                        if matches!(ext.as_str(), "zip" | "7z" | "rar") {
                            let id: Option<i64> = {
                                let c = db.lock().map_err(db_err)?;
                                c.query_row("SELECT asset_id FROM file_locations WHERE path=?1 AND source_id=?2",params![path.to_string_lossy().as_ref(),source],|r|r.get(0)).optional().map_err(db_err)?
                            };
                            if let Some(id) = id {
                                if let Err(e) =
                                    super::archive_catalog::index_if_changed_with_hash_cancellable(
                                        db,
                                        id,
                                        cancelled,
                                        hash.as_deref(),
                                    )
                                {
                                    if cancelled.load(Ordering::SeqCst) {
                                        return Err(e);
                                    }
                                    let c = db.lock().map_err(db_err)?;
                                    c.execute("INSERT INTO diagnostic_events(level,message) VALUES('warning',?1)",[format!("Archive inspection: {}: {}",path.display(),e)]).map_err(db_err)?;
                                }
                            }
                        }
                    }
                }
                Ok(())
            })();
            if let Err(e) = result {
                if cancelled.load(Ordering::SeqCst) {
                    break;
                }
                record_error(
                    &*db.lock().map_err(db_err)?,
                    job,
                    &dir.to_string_lossy(),
                    &e,
                )?;
            }
        }
    }
    let mut c = db.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let (status, errors): (String, i64) = tx
        .query_row(
            "SELECT status,errors FROM scan_jobs WHERE id=?1",
            [job],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .map_err(db_err)?;
    let final_status = if status == "cancelling" {
        "cancelled"
    } else if errors > 0 {
        "partial"
    } else {
        "completed"
    };
    if final_status == "completed" {
        tx.execute(
            "UPDATE file_locations SET available=0 WHERE source_id=?1 AND seen_job IS NOT ?2",
            params![source, job],
        )
        .map_err(db_err)?;
    }
    tx.execute(
        "UPDATE scan_jobs SET status=?1,finished_at=CURRENT_TIMESTAMP WHERE id=?2",
        params![final_status, job],
    )
    .map_err(db_err)?;
    tx.commit().map_err(db_err)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn paused_scan_can_resume_or_cancel_without_holding_database_lock() {
        use std::{
            sync::{mpsc, Arc},
            time::Duration,
        };
        let db = Arc::new(Mutex::new(Connection::open_in_memory().unwrap()));
        db.lock()
            .unwrap()
            .execute_batch(
                "CREATE TABLE scan_jobs(id INTEGER PRIMARY KEY,status TEXT);
             INSERT INTO scan_jobs VALUES(900001,'running'),(900002,'running');",
            )
            .unwrap();
        for (id, cancel) in [(900001, false), (900002, true)] {
            PAUSED_SCANS.lock().unwrap().push(id);
            let (send, receive) = mpsc::channel();
            let worker_db = Arc::clone(&db);
            let worker = std::thread::spawn(move || {
                send.send(scan_can_continue(&worker_db, id)).unwrap();
            });
            assert!(receive.recv_timeout(Duration::from_millis(50)).is_err());
            if cancel {
                db.lock()
                    .unwrap()
                    .execute("UPDATE scan_jobs SET status='cancelling' WHERE id=?1", [id])
                    .unwrap();
            } else {
                PAUSED_SCANS
                    .lock()
                    .unwrap()
                    .retain(|existing| *existing != id);
            }
            assert_eq!(
                receive
                    .recv_timeout(Duration::from_secs(3))
                    .unwrap()
                    .unwrap(),
                !cancel
            );
            worker.join().unwrap();
            PAUSED_SCANS
                .lock()
                .unwrap()
                .retain(|existing| *existing != id);
        }
    }
    #[test]
    fn extensions() {
        assert_eq!(format(Path::new("part.STL")).as_deref(), Some("stl"));
        assert!(format(Path::new("notes.txt")).is_none());
    }
    #[test]
    fn streamed_hash_observes_cancellation_between_chunks() {
        use std::cell::Cell;

        let path = std::env::temp_dir().join(format!(
            "modelvault-hash-cancel-{}-{}.bin",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::write(&path, vec![0x7b; 256 * 1024]).unwrap();
        let metadata = fs::metadata(&path).unwrap();
        let checks = Cell::new(0);
        let result = stable_hash_with_cancel_check(&path, &metadata, || {
            let next = checks.get() + 1;
            checks.set(next);
            next >= 3
        });
        assert_eq!(result.unwrap_err(), "Hashing cancelled");
        assert_eq!(checks.get(), 3);
        fs::remove_file(path).unwrap();
    }
    #[test]
    fn same_metadata_content_replacement_after_unavailability_invalidates_derived_caches() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-geometry-content-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::create_dir_all(&root).unwrap();
        let path = root.join("model.stl");
        fs::write(&path, b"content-AAA").unwrap();
        let before = fs::symlink_metadata(&path).unwrap();
        let modified = before.modified().unwrap();
        let modified_text = chrono::DateTime::<chrono::Utc>::from(modified).to_rfc3339();
        let size = before.len() as i64;
        let old_hash = stable_hash(&path, &before).unwrap();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute("INSERT INTO assets(id,display_name) VALUES(1,'model')", [])
            .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,sha256,available) VALUES(1,1,1,?1,?2,?3,'stl',?4,0)",params![path.to_string_lossy().as_ref(),size,modified_text,old_hash]).unwrap();
        c.execute("INSERT INTO geometry_fingerprints(location_id,algorithm,size_bytes,modified_at,format,triangle_count,fingerprint,descriptor,source_sha256) VALUES(1,1,?1,?2,'stl',1,?3,'[]',?4)",params![size,modified_text,"a".repeat(64),old_hash]).unwrap();
        c.execute("INSERT INTO geometry_analysis_failures(location_id,algorithm,size_bytes,modified_at,message,format,source_sha256) VALUES(1,1,?1,?2,'old failure','stl',?3)",params![size,modified_text,old_hash]).unwrap();
        c.execute(
            "INSERT INTO generated_thumbnails(asset_id,cache_key,data,accessed) VALUES(1,'old-thumbnail-cache-key',x'01',0)",
            [],
        )
        .unwrap();
        c.execute(
            "INSERT INTO thumbnail_failures(location_id,cache_key,error,retry_at) VALUES(1,'old-thumbnail-failure-key','old failure',0)",
            [],
        )
        .unwrap();
        c.execute(
            "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",
            [],
        )
        .unwrap();
        fs::write(&path, b"content-BBB").unwrap();
        std::fs::OpenOptions::new()
            .write(true)
            .open(&path)
            .unwrap()
            .set_times(std::fs::FileTimes::new().set_modified(modified))
            .unwrap();
        let after = fs::symlink_metadata(&path).unwrap();
        assert_eq!(after.len(), before.len());
        assert_eq!(after.modified().unwrap(), modified);
        let new_hash = stable_hash(&path, &after).unwrap();
        assert_ne!(old_hash, new_hash);
        let db = Mutex::new(c);
        scan(&db, 1, 1, root.clone(), false).unwrap();
        let c = db.lock().unwrap();
        assert_eq!(
            c.query_row("SELECT sha256 FROM file_locations WHERE id=1", [], |r| {
                r.get::<_, String>(0)
            })
            .unwrap(),
            new_hash
        );
        assert_eq!(
            c.query_row("SELECT available FROM file_locations WHERE id=1", [], |r| {
                r.get::<_, i64>(0)
            })
            .unwrap(),
            1
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM geometry_fingerprints", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            0
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM geometry_analysis_failures", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            0
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM generated_thumbnails", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            0
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM thumbnail_failures", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            0
        );
        drop(c);
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn unchanged_reconnected_model_clears_transient_thumbnail_failure() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-thumbnail-reconnect-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::create_dir_all(&root).unwrap();
        let path = root.join("model.stl");
        fs::write(&path, b"unchanged-model").unwrap();
        let meta = fs::symlink_metadata(&path).unwrap();
        let modified = chrono::DateTime::<chrono::Utc>::from(meta.modified().unwrap()).to_rfc3339();
        let size = meta.len() as i64;
        let hash = stable_hash(&path, &meta).unwrap();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute("INSERT INTO assets(id,display_name) VALUES(1,'model')", [])
            .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,sha256,available) VALUES(1,1,1,?1,?2,?3,'stl',?4,0)",params![path.to_string_lossy().as_ref(),size,modified,hash]).unwrap();
        c.execute(
            "INSERT INTO thumbnail_failures(location_id,cache_key,attempts,error,retry_at) VALUES(1,'transient-key',3,'temporary read failure',unixepoch()+3600)",
            [],
        )
        .unwrap();
        c.execute(
            "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",
            [],
        )
        .unwrap();

        let db = Mutex::new(c);
        scan(&db, 1, 1, root.clone(), false).unwrap();
        let c = db.lock().unwrap();
        assert_eq!(
            c.query_row(
                "SELECT available FROM file_locations WHERE id=1",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM thumbnail_failures", [], |row| row
                .get::<_, i64>(0))
                .unwrap(),
            0
        );
        assert_eq!(
            super::super::thumbnail_jobs::thumbnail_candidates_query(&c, 0)
                .unwrap()
                .len(),
            1
        );
        drop(c);
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn injected_unreadable_nested_directory_keeps_prior_models_available() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-unreadable-source-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        let nested = root.join("nested");
        fs::create_dir_all(&nested).unwrap();
        fs::write(nested.join("model.stl"), b"model-bytes").unwrap();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path,include_subfolders) VALUES(1,?1,1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute(
            "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",
            [],
        )
        .unwrap();
        let db = Mutex::new(c);
        scan(&db, 1, 1, root.clone(), true).unwrap();
        assert_eq!(
            db.lock()
                .unwrap()
                .query_row(
                    "SELECT count(*) FROM file_locations WHERE available=1",
                    [],
                    |row| row.get::<_, i64>(0)
                )
                .unwrap(),
            1
        );
        db.lock()
            .unwrap()
            .execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(2,1,'running')",
                [],
            )
            .unwrap();

        let denied = nested.clone();
        scan_cancellable_with_reader(
            &db,
            1,
            2,
            root.clone(),
            true,
            &AtomicBool::new(false),
            |directory| {
                if directory == denied {
                    Err(std::io::Error::from(std::io::ErrorKind::PermissionDenied))
                } else {
                    fs::read_dir(directory)
                }
            },
        )
        .unwrap();
        let c = db.lock().unwrap();
        assert_eq!(
            c.query_row("SELECT status FROM scan_jobs WHERE id=2", [], |row| row
                .get::<_, String>(
                0
            ))
            .unwrap(),
            "partial"
        );
        assert_eq!(
            c.query_row(
                "SELECT available FROM file_locations WHERE path=?1",
                [nested.join("model.stl").to_string_lossy().as_ref()],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_errors WHERE job_id=2",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1
        );
        drop(c);
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn same_metadata_replacement_invalidates_thumbnail_without_geometry_cache() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-thumbnail-content-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::create_dir_all(&root).unwrap();
        let path = root.join("model.stl");
        fs::write(&path, b"content-AAA").unwrap();
        let before = fs::symlink_metadata(&path).unwrap();
        let modified = before.modified().unwrap();
        let modified_text = chrono::DateTime::<chrono::Utc>::from(modified).to_rfc3339();
        let size = before.len() as i64;
        let old_hash = stable_hash(&path, &before).unwrap();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute("INSERT INTO assets(id,display_name) VALUES(1,'model')", [])
            .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,sha256,available) VALUES(1,1,1,?1,?2,?3,'stl',?4,1)",params![path.to_string_lossy().as_ref(),size,modified_text,old_hash]).unwrap();
        c.execute(
            "INSERT INTO generated_thumbnails(asset_id,cache_key,data,accessed) VALUES(1,'old-thumbnail-cache-key',x'01',0)",
            [],
        )
        .unwrap();
        c.execute(
            "INSERT INTO thumbnail_failures(location_id,cache_key,error,retry_at) VALUES(1,'old-thumbnail-failure-key','old failure',0)",
            [],
        )
        .unwrap();
        c.execute(
            "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",
            [],
        )
        .unwrap();

        fs::write(&path, b"content-BBB").unwrap();
        fs::OpenOptions::new()
            .write(true)
            .open(&path)
            .unwrap()
            .set_times(fs::FileTimes::new().set_modified(modified))
            .unwrap();
        let after = fs::symlink_metadata(&path).unwrap();
        assert_eq!(after.len(), before.len());
        assert_eq!(after.modified().unwrap(), modified);
        let new_hash = stable_hash(&path, &after).unwrap();
        assert_ne!(old_hash, new_hash);

        let db = Mutex::new(c);
        scan(&db, 1, 1, root.clone(), false).unwrap();
        let c = db.lock().unwrap();
        assert_eq!(
            c.query_row("SELECT sha256 FROM file_locations WHERE id=1", [], |row| {
                row.get::<_, String>(0)
            })
            .unwrap(),
            new_hash
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM geometry_fingerprints", [], |row| {
                row.get::<_, i64>(0)
            })
            .unwrap(),
            0
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM generated_thumbnails", [], |row| {
                row.get::<_, i64>(0)
            })
            .unwrap(),
            0
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM thumbnail_failures", [], |row| {
                row.get::<_, i64>(0)
            })
            .unwrap(),
            0
        );
        drop(c);
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn late_thumbnail_worker_result_cannot_restore_cache_after_content_invalidation() {
        const PNG: &str = "data:image/png;base64,iVBORw0KGgo=";
        let root = std::env::temp_dir().join(format!(
            "modelvault-thumbnail-worker-race-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::create_dir_all(&root).unwrap();
        let path = root.join("model.stl");
        fs::write(&path, b"content-AAA").unwrap();
        let before = fs::symlink_metadata(&path).unwrap();
        let modified = before.modified().unwrap();
        let modified_text = chrono::DateTime::<chrono::Utc>::from(modified).to_rfc3339();
        let size = before.len() as i64;
        let old_hash = stable_hash(&path, &before).unwrap();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute("INSERT INTO assets(id,display_name) VALUES(1,'model')", [])
            .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,sha256,available) VALUES(1,1,1,?1,?2,?3,'stl',?4,1)",params![path.to_string_lossy().as_ref(),size,modified_text,old_hash]).unwrap();
        c.execute(
            "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",
            [],
        )
        .unwrap();

        let old_candidate = super::super::thumbnail_jobs::thumbnail_candidates_query(&c, 0)
            .unwrap()
            .remove(0);
        let mut db = Mutex::new(c);
        fs::write(&path, b"content-BBB").unwrap();
        fs::OpenOptions::new()
            .write(true)
            .open(&path)
            .unwrap()
            .set_times(fs::FileTimes::new().set_modified(modified))
            .unwrap();
        let after = fs::symlink_metadata(&path).unwrap();
        assert_eq!(after.len(), before.len());
        assert_eq!(after.modified().unwrap(), modified);
        scan(&db, 1, 1, root.clone(), false).unwrap();

        let c = db.get_mut().unwrap();
        assert!(
            super::super::cache::cache_thumbnail_inner(c, 1, &old_candidate.cache_key, PNG)
                .is_err()
        );
        super::super::thumbnail_jobs::record_thumbnail_result_inner(
            c,
            old_candidate.location_id,
            &old_candidate.cache_key,
            Some("late stale result"),
        )
        .unwrap();
        assert_eq!(
            c.query_row("SELECT count(*) FROM generated_thumbnails", [], |row| row
                .get::<_, i64>(
                0
            ))
            .unwrap(),
            0
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM thumbnail_failures", [], |row| row
                .get::<_, i64>(0))
                .unwrap(),
            0
        );
        let current = super::super::thumbnail_jobs::thumbnail_candidates_query(c, 0)
            .unwrap()
            .remove(0);
        assert_ne!(old_candidate.cache_key, current.cache_key);
        super::super::cache::cache_thumbnail_inner(c, 1, &current.cache_key, PNG).unwrap();
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM generated_thumbnails WHERE cache_key=?1",
                [&current.cache_key],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1
        );

        drop(db);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn recursion_scope() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-scope-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::create_dir_all(root.join("nested")).unwrap();
        fs::write(root.join("root.stl"), b"test").unwrap();
        fs::write(root.join("nested/child.stl"), b"test").unwrap();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute(
            "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",
            [],
        )
        .unwrap();
        let db = Mutex::new(c);
        scan(&db, 1, 1, root.clone(), false).unwrap();
        {
            let c = db.lock().unwrap();
            assert_eq!(
                c.query_row(
                    "SELECT count(*) FROM file_locations WHERE available=1",
                    [],
                    |r| r.get::<_, i64>(0)
                )
                .unwrap(),
                1
            );
            c.execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(2,1,'running')",
                [],
            )
            .unwrap();
        }
        scan(&db, 1, 2, root.clone(), true).unwrap();
        assert_eq!(
            db.lock()
                .unwrap()
                .query_row(
                    "SELECT count(*) FROM file_locations WHERE available=1",
                    [],
                    |r| r.get::<_, i64>(0)
                )
                .unwrap(),
            2
        );
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn rename_preserves_identity_and_copy_does_not_merge() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-move-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::create_dir_all(&root).unwrap();
        fs::write(root.join("old.stl"), b"model").unwrap();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        let db = Mutex::new(c);
        for job in 1..=3 {
            if job == 2 {
                fs::rename(root.join("old.stl"), root.join("new.stl")).unwrap();
            }
            if job == 3 {
                fs::copy(root.join("new.stl"), root.join("copy.stl")).unwrap();
            }
            {
                let c = db.lock().unwrap();
                c.execute(
                    "INSERT INTO scan_jobs(id,source_id,status) VALUES(?1,1,'running')",
                    [job],
                )
                .unwrap();
            }
            scan(&db, 1, job, root.clone(), true).unwrap();
            let c = db.lock().unwrap();
            if job == 1 {
                c.execute("UPDATE assets SET favorite=1 WHERE id=1", [])
                    .unwrap();
            }
            if job == 2 {
                assert_eq!(c.query_row("SELECT count(*) FROM relocation_history WHERE asset_id=1 AND old_path<>new_path",[],|r|r.get::<_,i64>(0)).unwrap(),1);
                assert_eq!(
                    c.query_row("SELECT count(*) FROM assets", [], |r| r.get::<_, i64>(0))
                        .unwrap(),
                    1
                );
                assert_eq!(
                    c.query_row("SELECT favorite FROM assets WHERE id=1", [], |r| r
                        .get::<_, i64>(0))
                        .unwrap(),
                    1
                );
                assert!(c
                    .query_row(
                        "SELECT path FROM file_locations WHERE asset_id=1",
                        [],
                        |r| r.get::<_, String>(0)
                    )
                    .unwrap()
                    .ends_with("new.stl"));
            }
            if job == 3 {
                assert_eq!(
                    c.query_row("SELECT count(*) FROM assets", [], |r| r.get::<_, i64>(0))
                        .unwrap(),
                    2
                );
            }
        }
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn missing_source_preserves_catalog() {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch(include_str!("../migrations/001_initial.sql"))
            .unwrap();
        c.execute_batch(include_str!("../migrations/002_scan.sql"))
            .unwrap();
        c.execute_batch(include_str!("../migrations/003_organization.sql"))
            .unwrap();
        c.execute_batch(include_str!("../migrations/004_archives.sql"))
            .unwrap();
        c.execute_batch("INSERT INTO sources(id,path) VALUES(1,'missing'); INSERT INTO assets(id,display_name) VALUES(1,'part'); INSERT INTO file_locations(asset_id,source_id,path) VALUES(1,1,'part.stl'); INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running');").unwrap();
        c.execute_batch(
            "CREATE TABLE IF NOT EXISTS app_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);",
        )
        .unwrap();
        let db = Mutex::new(c);
        scan(
            &db,
            1,
            1,
            PathBuf::from("nonexistent-modelvault-test-folder"),
            true,
        )
        .unwrap();
        let c = db.lock().unwrap();
        assert_eq!(
            c.query_row("SELECT available FROM file_locations", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            1
        );
    }

    #[test]
    fn malformed_archive_is_reported_without_hiding_valid_library_models() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-malformed-library-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::create_dir_all(&root).unwrap();
        fs::write(root.join("part.stl"), b"synthetic model bytes").unwrap();
        fs::write(root.join("broken.zip"), b"truncated zip header").unwrap();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute(
            "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",
            [],
        )
        .unwrap();
        let db = Mutex::new(c);

        scan(&db, 1, 1, root.clone(), true).unwrap();

        let c = db.lock().unwrap();
        let status: String = c
            .query_row("SELECT status FROM scan_jobs WHERE id=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(status, "completed");
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM file_locations WHERE path=?1 AND available=1",
                [root.join("part.stl").to_string_lossy().as_ref()],
                |row| row.get::<_, i64>(0),
            )
            .unwrap(),
            1
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM file_locations WHERE path=?1 AND format='zip'",
                [root.join("broken.zip").to_string_lossy().as_ref()],
                |row| row.get::<_, i64>(0),
            )
            .unwrap(),
            1
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM archive_index_state", [], |row| row
                .get::<_, i64>(0))
                .unwrap(),
            0
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM diagnostic_events WHERE level='warning' AND message LIKE 'Archive inspection:%'",
                [],
                |row| row.get::<_, i64>(0),
            )
            .unwrap(),
            1
        );
        drop(c);
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn cancelled_scan_preserves_unvisited_source_locations() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-cancelled-scan-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::create_dir_all(&root).unwrap();
        fs::write(root.join("new.stl"), b"not reached by cancelled scan").unwrap();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute_batch(
            "INSERT INTO assets(id,display_name) VALUES(1,'previous model');
             INSERT INTO scan_jobs(id,source_id,status) VALUES(2,1,'completed');
             INSERT INTO file_locations(asset_id,source_id,path,available,seen_job)
                 VALUES(1,1,'previous-model.stl',1,2);
             INSERT INTO scan_jobs(id,source_id,status) VALUES(3,1,'cancelling');",
        )
        .unwrap();
        let db = Mutex::new(c);

        scan(&db, 1, 3, root.clone(), true).unwrap();

        let c = db.lock().unwrap();
        let status: String = c
            .query_row("SELECT status FROM scan_jobs WHERE id=3", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(status, "cancelled");
        assert_eq!(
            c.query_row(
                "SELECT available FROM file_locations WHERE asset_id=1",
                [],
                |row| row.get::<_, i64>(0),
            )
            .unwrap(),
            1
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM file_locations WHERE path=?1",
                [root.join("new.stl").to_string_lossy().as_ref()],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            0
        );
        drop(c);
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn offline_source_scan_preserves_locations_and_reconnect_reuses_identity() {
        let workspace = std::env::temp_dir().join(format!(
            "modelvault-offline-source-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        let root = workspace.join("library");
        let offline_root = workspace.join("library-offline");
        fs::create_dir_all(&root).unwrap();
        fs::write(root.join("part.stl"), b"stable model bytes").unwrap();

        let c = super::super::initialize_db(&workspace.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        let db = Mutex::new(c);

        db.lock()
            .unwrap()
            .execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",
                [],
            )
            .unwrap();
        scan(&db, 1, 1, root.clone(), true).unwrap();
        let (asset_id, first_seen_job): (i64, i64) = db
            .lock()
            .unwrap()
            .query_row(
                "SELECT asset_id,seen_job FROM file_locations WHERE path=?1",
                [root.join("part.stl").to_string_lossy().as_ref()],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();

        fs::rename(&root, &offline_root).unwrap();
        db.lock()
            .unwrap()
            .execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(2,1,'running')",
                [],
            )
            .unwrap();
        scan(&db, 1, 2, root.clone(), true).unwrap();
        {
            let c = db.lock().unwrap();
            let (status, errors): (String, i64) = c
                .query_row(
                    "SELECT status,errors FROM scan_jobs WHERE id=2",
                    [],
                    |row| Ok((row.get(0)?, row.get(1)?)),
                )
                .unwrap();
            assert_eq!(status, "partial");
            assert_eq!(errors, 1);
            let (available, seen_job, current_asset_id): (i64, i64, i64) = c
                .query_row(
                    "SELECT available,seen_job,asset_id FROM file_locations WHERE path=?1",
                    [root.join("part.stl").to_string_lossy().as_ref()],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
                )
                .unwrap();
            assert_eq!(available, 1);
            assert_eq!(seen_job, first_seen_job);
            assert_eq!(current_asset_id, asset_id);
        }

        fs::rename(&offline_root, &root).unwrap();
        db.lock()
            .unwrap()
            .execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(3,1,'running')",
                [],
            )
            .unwrap();
        scan(&db, 1, 3, root.clone(), true).unwrap();
        {
            let c = db.lock().unwrap();
            let (status, available, seen_job, current_asset_id): (String, i64, i64, i64) = c
                .query_row(
                    "SELECT j.status,f.available,f.seen_job,f.asset_id FROM scan_jobs j JOIN file_locations f ON f.seen_job=j.id WHERE j.id=3",
                    [],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?)),
                )
                .unwrap();
            assert_eq!(status, "completed");
            assert_eq!(available, 1);
            assert_eq!(seen_job, 3);
            assert_eq!(current_asset_id, asset_id);
            assert_eq!(
                c.query_row("SELECT count(*) FROM assets", [], |row| row
                    .get::<_, i64>(0))
                    .unwrap(),
                1
            );
        }

        drop(db);
        fs::remove_dir_all(workspace).unwrap();
    }

    #[test]
    #[ignore = "requires MODELVAULT_TEST_NETWORK_ROOT to point at an authorized disposable share"]
    fn network_share_source_scan_preserves_catalog_during_unavailability_and_reconnects() {
        struct RemoveTestFolder(PathBuf);
        impl Drop for RemoveTestFolder {
            fn drop(&mut self) {
                let _ = fs::remove_dir_all(&self.0);
            }
        }

        let base = std::env::var_os("MODELVAULT_TEST_NETWORK_ROOT")
            .expect("set the explicitly authorized network test root");
        let base = PathBuf::from(base).canonicalize().unwrap();
        let workspace = base.join(format!(
            "modelvault-scan-network-test-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        fs::create_dir(&workspace).unwrap();
        let cleanup = RemoveTestFolder(workspace.clone());
        assert!(workspace.canonicalize().unwrap().starts_with(&base));

        let root = workspace.join("library");
        let offline_root = workspace.join("library-offline");
        fs::create_dir(&root).unwrap();
        let model_path = root.join("part.stl");
        fs::write(&model_path, vec![0x35; 8 * 1024 * 1024]).unwrap();

        let c = super::super::initialize_db(&workspace.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        let db = Mutex::new(c);

        db.lock()
            .unwrap()
            .execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",
                [],
            )
            .unwrap();
        let started = std::time::Instant::now();
        scan(&db, 1, 1, root.clone(), true).unwrap();
        eprintln!(
            "8 MiB mapped-share source scan took {:?}",
            started.elapsed()
        );
        let (asset_id, original_hash): (i64, String) = db
            .lock()
            .unwrap()
            .query_row(
                "SELECT asset_id,sha256 FROM file_locations WHERE path=?1",
                [model_path.to_string_lossy().as_ref()],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();

        fs::rename(&root, &offline_root).unwrap();
        db.lock()
            .unwrap()
            .execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(2,1,'running')",
                [],
            )
            .unwrap();
        scan(&db, 1, 2, root.clone(), true).unwrap();
        {
            let c = db.lock().unwrap();
            let (status, errors): (String, i64) = c
                .query_row(
                    "SELECT status,errors FROM scan_jobs WHERE id=2",
                    [],
                    |row| Ok((row.get(0)?, row.get(1)?)),
                )
                .unwrap();
            assert_eq!(status, "partial");
            assert_eq!(errors, 1);
            let (available, seen_job, current_asset_id): (i64, i64, i64) = c
                .query_row(
                    "SELECT available,seen_job,asset_id FROM file_locations WHERE path=?1",
                    [model_path.to_string_lossy().as_ref()],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
                )
                .unwrap();
            assert_eq!(available, 1);
            assert_eq!(seen_job, 1);
            assert_eq!(current_asset_id, asset_id);
        }

        fs::rename(&offline_root, &root).unwrap();
        db.lock()
            .unwrap()
            .execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(3,1,'running')",
                [],
            )
            .unwrap();
        scan(&db, 1, 3, root, true).unwrap();
        {
            let c = db.lock().unwrap();
            let (status, available, seen_job, current_asset_id, current_hash): (
                String,
                i64,
                i64,
                i64,
                String,
            ) = c
                .query_row(
                    "SELECT j.status,f.available,f.seen_job,f.asset_id,f.sha256 FROM scan_jobs j JOIN file_locations f ON f.seen_job=j.id WHERE j.id=3",
                    [],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?, row.get(4)?)),
                )
                .unwrap();
            assert_eq!(status, "completed");
            assert_eq!(available, 1);
            assert_eq!(seen_job, 3);
            assert_eq!(current_asset_id, asset_id);
            assert_eq!(current_hash, original_hash);
            assert_eq!(
                c.query_row("SELECT count(*) FROM assets", [], |row| row
                    .get::<_, i64>(0))
                    .unwrap(),
                1
            );
        }

        drop(db);
        drop(cleanup);
    }
}
