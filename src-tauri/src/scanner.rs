use super::{db_err, Database};
use rusqlite::{params, Connection, OptionalExtension, Transaction};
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
    resumable: bool,
}
static PAUSED_SCANS: Mutex<Vec<i64>> = Mutex::new(Vec::new());
static SCAN_CANCELLATION: LazyLock<Mutex<HashMap<i64, Arc<AtomicBool>>>> =
    LazyLock::new(|| Mutex::new(HashMap::new()));
const MAX_GEOMETRY_IDENTITY_BYTES: u64 = 64 * 1024 * 1024;

fn geometry_identity_format(ext: &str) -> bool {
    matches!(ext, "stl" | "obj" | "ply" | "off" | "3mf" | "amf")
}

fn bounded_geometry_identity(ext: &str, size: u64) -> bool {
    geometry_identity_format(ext) && (1..=MAX_GEOMETRY_IDENTITY_BYTES).contains(&size)
}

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
    let mut s=c.prepare("SELECT id,source_id,status,discovered,errors,EXISTS(SELECT 1 FROM scan_work_items w WHERE w.job_id=scan_jobs.id) FROM scan_jobs ORDER BY id DESC LIMIT 100").map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(Job {
                id: r.get(0)?,
                source_id: r.get(1)?,
                status: r.get(2)?,
                discovered: r.get(3)?,
                errors: r.get(4)?,
                paused: scan_paused(r.get(0)?),
                resumable: r.get(5)?,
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
    start_scan_inner(source_id, app, db, false, None)
}

#[tauri::command]
pub fn resume_scan(id: i64, app: AppHandle, db: State<'_, Database>) -> Result<i64, String> {
    start_scan_inner(0, app, db, false, Some(id))
}

pub(super) fn start_scheduled_scan(
    source_id: i64,
    app: AppHandle,
    db: State<'_, Database>,
) -> Result<i64, String> {
    start_scan_inner(source_id, app, db, true, None)
}

fn prune_old_scan_work(c: &Connection, source_id: i64) -> Result<(), String> {
    c.execute(
        "DELETE FROM scan_work_items WHERE job_id IN (
            SELECT old.id FROM scan_jobs old
            WHERE old.source_id=?1
              AND old.id NOT IN (
                SELECT recent.id FROM scan_jobs recent
                WHERE recent.source_id=?1 ORDER BY recent.id DESC LIMIT 4
              )
              AND NOT (
                old.status IN ('interrupted','partial','failed')
                AND EXISTS(SELECT 1 FROM scheduled_scan_work saved WHERE saved.job_id=old.id)
                AND EXISTS(SELECT 1 FROM scan_work_items pending WHERE pending.job_id=old.id)
              )
        )",
        [source_id],
    )
    .map_err(db_err)?;
    c.execute(
        "DELETE FROM scheduled_scan_work WHERE job_id IN
           (SELECT id FROM scan_jobs WHERE source_id=?1)
         AND NOT EXISTS(SELECT 1 FROM scan_work_items WHERE job_id=scheduled_scan_work.job_id)",
        [source_id],
    )
    .map_err(db_err)?;
    Ok(())
}

const SCAN_JOB_HISTORY_LIMIT: i64 = 100;

fn prune_scan_history(tx: &Transaction<'_>) -> Result<(), String> {
    tx.execute(
        "DELETE FROM scan_errors WHERE job_id IN (
            SELECT old.id FROM scan_jobs old
            WHERE old.id NOT IN (SELECT recent.id FROM scan_jobs recent ORDER BY recent.id DESC LIMIT ?1)
              AND old.status NOT IN ('running','cancelling')
              AND NOT EXISTS(SELECT 1 FROM scan_work_items saved WHERE saved.job_id=old.id)
        )",
        [SCAN_JOB_HISTORY_LIMIT],
    )
    .map_err(db_err)?;
    tx.execute(
        "DELETE FROM scan_jobs WHERE id IN (
            SELECT old.id FROM scan_jobs old
            WHERE old.id NOT IN (SELECT recent.id FROM scan_jobs recent ORDER BY recent.id DESC LIMIT ?1)
              AND old.status NOT IN ('running','cancelling')
              AND NOT EXISTS(SELECT 1 FROM scan_work_items saved WHERE saved.job_id=old.id)
        )",
        [SCAN_JOB_HISTORY_LIMIT],
    )
    .map_err(db_err)?;
    Ok(())
}

fn start_scan_inner(
    source_id: i64,
    app: AppHandle,
    db: State<'_, Database>,
    scheduled: bool,
    resume_job: Option<i64>,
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
    let resume_job = resume_job.or(if scheduled {
        super::scheduler::resumable_scheduled_scan(&tx, source_id)?
    } else {
        None
    });
    let (source_id, root, include_subfolders, id) = if let Some(id) = resume_job {
        let resumable: Option<(i64, String, bool)> = tx
            .query_row(
                "SELECT j.source_id,s.path,s.include_subfolders FROM scan_jobs j JOIN sources s ON s.id=j.source_id WHERE j.id=?1 AND j.status IN ('interrupted','partial','failed','cancelled') AND s.enabled=1 AND EXISTS(SELECT 1 FROM scan_work_items w WHERE w.job_id=j.id)",
                [id],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
            )
            .optional()
            .map_err(db_err)?;
        let Some((source_id, root, include_subfolders)) = resumable else {
            return Err("Scan has no saved work to resume or its source is unavailable".into());
        };
        tx.execute(
            "UPDATE scan_jobs SET status='running',finished_at=NULL,errors=0 WHERE id=?1",
            [id],
        )
        .map_err(db_err)?;
        tx.execute(
            "UPDATE scan_work_items SET status='pending' WHERE job_id=?1 AND (status='failed' OR (kind='directory' AND status='done'))",
            [id],
        )
        .map_err(db_err)?;
        tx.execute("DELETE FROM scan_errors WHERE job_id=?1", [id])
            .map_err(db_err)?;
        if scheduled {
            tx.execute(
                "INSERT OR IGNORE INTO scheduled_scan_jobs(job_id) VALUES(?1)",
                [id],
            )
            .map_err(db_err)?;
        }
        (source_id, root, include_subfolders, id)
    } else {
        let (root, include_subfolders): (String, bool) = tx
            .query_row(
                "SELECT path,include_subfolders FROM sources WHERE id=?1 AND enabled=1",
                [source_id],
                |r| Ok((r.get(0)?, r.get(1)?)),
            )
            .map_err(db_err)?;
        prune_old_scan_work(&tx, source_id)?;
        tx.execute(
            "INSERT INTO scan_jobs(source_id,status) VALUES(?1,'running')",
            [source_id],
        )
        .map_err(db_err)?;
        let id = tx.last_insert_rowid();
        tx.execute(
            "INSERT INTO scan_work_items(job_id,path,kind,status) VALUES(?1,?2,'directory','pending')",
            params![id, root],
        )
        .map_err(db_err)?;
        if scheduled {
            tx.execute("INSERT INTO scheduled_scan_jobs(job_id) VALUES(?1)", [id])
                .map_err(db_err)?;
            tx.execute("INSERT INTO scheduled_scan_work(job_id) VALUES(?1)", [id])
                .map_err(db_err)?;
            super::scheduler::advance_schedule(&tx, source_id)?;
        }
        (source_id, root, include_subfolders, id)
    };
    prune_scan_history(&tx)?;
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
                super::scheduler::release_terminal_scheduled_work(&tx, id)?;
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
    if !geometry_identity_format(ext) || !(1..=MAX_GEOMETRY_IDENTITY_BYTES as i64).contains(&size) {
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
            return tx.commit().map_err(db_err);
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

const SCAN_WORK_BATCH: usize = 256;

fn next_scan_work(db: &Mutex<Connection>, job: i64, kind: &str) -> Result<Option<String>, String> {
    db.lock()
        .map_err(db_err)?
        .query_row(
            "SELECT path FROM scan_work_items WHERE job_id=?1 AND kind=?2 AND status='pending' ORDER BY path LIMIT 1",
            params![job, kind],
            |row| row.get(0),
        )
        .optional()
        .map_err(db_err)
}

fn persist_scan_work_batch(
    db: &Mutex<Connection>,
    job: i64,
    items: &[(String, &'static str)],
) -> Result<(), String> {
    if items.is_empty() {
        return Ok(());
    }
    let mut c = db.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let mut discovered = 0_i64;
    for (path, kind) in items {
        let inserted = tx
            .execute(
                "INSERT OR IGNORE INTO scan_work_items(job_id,path,kind,status) VALUES(?1,?2,?3,'pending')",
                params![job, path, kind],
            )
            .map_err(db_err)?;
        if inserted == 0 {
            tx.execute(
                "UPDATE scan_work_items SET kind=?1,status='pending',size_bytes=NULL,modified_at=NULL WHERE job_id=?2 AND path=?3 AND status='missing'",
                params![kind, job, path],
            )
            .map_err(db_err)?;
        }
        if *kind == "file" {
            discovered += i64::try_from(inserted).map_err(db_err)?;
        }
    }
    if discovered > 0 {
        tx.execute(
            "UPDATE scan_jobs SET discovered=discovered+?1 WHERE id=?2",
            params![discovered, job],
        )
        .map_err(db_err)?;
    }
    tx.commit().map_err(db_err)?;
    #[cfg(test)]
    if items.iter().any(|(_, kind)| *kind == "file") {
        if let Some(ready_path) = std::env::var_os("MODELVAULT_SCAN_CRASH_TEST_READY") {
            fs::write(ready_path, b"scan work batch committed").map_err(db_err)?;
            loop {
                std::thread::sleep(std::time::Duration::from_secs(1));
            }
        }
    }
    Ok(())
}

fn set_scan_work_status(
    db: &Mutex<Connection>,
    job: i64,
    path: &str,
    status: &str,
) -> Result<(), String> {
    db.lock()
        .map_err(db_err)?
        .execute(
            "UPDATE scan_work_items SET status=?1 WHERE job_id=?2 AND path=?3",
            params![status, job, path],
        )
        .map_err(db_err)?;
    Ok(())
}

fn set_scan_work_done_file(
    db: &Mutex<Connection>,
    job: i64,
    path: &str,
    meta: &fs::Metadata,
) -> Result<(), String> {
    let size = i64::try_from(meta.len()).map_err(db_err)?;
    let modified = meta
        .modified()
        .ok()
        .map(|time| chrono::DateTime::<chrono::Utc>::from(time).to_rfc3339());
    db.lock()
        .map_err(db_err)?
        .execute(
            "UPDATE scan_work_items SET status='done',size_bytes=?1,modified_at=?2 WHERE job_id=?3 AND path=?4",
            params![size, modified, job, path],
        )
        .map_err(db_err)?;
    Ok(())
}

fn fail_scan_work(
    db: &Mutex<Connection>,
    job: i64,
    path: &str,
    message: &str,
) -> Result<(), String> {
    let mut c = db.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    record_error(&tx, job, path, message)?;
    tx.execute(
        "UPDATE scan_work_items SET status='failed' WHERE job_id=?1 AND path=?2",
        params![job, path],
    )
    .map_err(db_err)?;
    tx.commit().map_err(db_err)
}

fn validate_completed_scan_work(
    db: &Mutex<Connection>,
    job: i64,
    root: &Path,
    include_subfolders: bool,
    cancelled: &AtomicBool,
) -> Result<(), String> {
    let mut after = String::new();
    loop {
        if cancelled.load(Ordering::SeqCst) {
            return Ok(());
        }
        let rows: Vec<(String, Option<i64>, Option<String>)> = {
            let c = db.lock().map_err(db_err)?;
            let mut statement = c
                .prepare("SELECT path,size_bytes,modified_at FROM scan_work_items WHERE job_id=?1 AND kind='file' AND status='done' AND path>?2 ORDER BY path LIMIT 256")
                .map_err(db_err)?;
            let result = statement
                .query_map(params![job, after], |row| {
                    Ok((row.get(0)?, row.get(1)?, row.get(2)?))
                })
                .map_err(db_err)?
                .collect::<Result<Vec<_>, _>>()
                .map_err(db_err)?;
            result
        };
        let Some((last_path, _, _)) = rows.last() else {
            break;
        };
        for (path_text, indexed_size, indexed_modified) in &rows {
            if cancelled.load(Ordering::SeqCst) {
                return Ok(());
            }
            let path = Path::new(path_text);
            let metadata = match fs::symlink_metadata(path) {
                Ok(metadata) => metadata,
                Err(_error) if confirmed_missing(path, root) => {
                    set_scan_work_status(db, job, path_text, "missing")?;
                    continue;
                }
                Err(error) => {
                    fail_scan_work(db, job, path_text, &error.to_string())?;
                    continue;
                }
            };
            if metadata.file_type().is_symlink() {
                set_scan_work_status(db, job, path_text, "missing")?;
                continue;
            }
            #[cfg(windows)]
            {
                use std::os::windows::fs::MetadataExt;
                if metadata.file_attributes() & 0x400 != 0 {
                    set_scan_work_status(db, job, path_text, "missing")?;
                    continue;
                }
            }
            if metadata.is_dir() {
                if include_subfolders {
                    db.lock()
                        .map_err(db_err)?
                        .execute(
                            "UPDATE scan_work_items SET kind='directory',status='pending',size_bytes=NULL,modified_at=NULL WHERE job_id=?1 AND path=?2",
                            params![job, path_text],
                        )
                        .map_err(db_err)?;
                } else {
                    set_scan_work_status(db, job, path_text, "missing")?;
                }
                continue;
            }
            if !metadata.is_file() {
                set_scan_work_status(db, job, path_text, "missing")?;
                continue;
            }
            let current_modified = metadata
                .modified()
                .ok()
                .map(|time| chrono::DateTime::<chrono::Utc>::from(time).to_rfc3339());
            let size_changed = *indexed_size != i64::try_from(metadata.len()).ok();
            let time_changed = indexed_modified.as_deref() != current_modified.as_deref();
            let ext = Path::new(path_text)
                .extension()
                .and_then(|value| value.to_str())
                .map(str::to_ascii_lowercase)
                .unwrap_or_default();
            let geometry_identity = bounded_geometry_identity(&ext, metadata.len());
            // Archive bytes must be rehashed after interruption even when their
            // metadata is unchanged. The archive indexer streams the digest and
            // skips member extraction when the content hash still matches.
            let archive_identity = matches!(ext.as_str(), "zip" | "7z" | "rar");
            if size_changed
                || time_changed
                || geometry_identity
                || archive_identity
                || indexed_size.is_none()
            {
                set_scan_work_status(db, job, path_text, "pending")?;
            }
        }
        after = last_path.clone();
    }
    Ok(())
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
    let root_text = root.to_str().ok_or("Unsupported non-Unicode source path")?;
    db.lock()
        .map_err(db_err)?
        .execute(
            "INSERT OR IGNORE INTO scan_work_items(job_id,path,kind,status) VALUES(?1,?2,'directory','pending')",
            params![job, root_text],
        )
        .map_err(db_err)?;
    let fingerprinting = super::relocation::enabled(&*db.lock().map_err(db_err)?)?;
    validate_completed_scan_work(db, job, &root, include_subfolders, cancelled)?;
    loop {
        if !scan_can_continue(db, job)? {
            break;
        }
        if let Some(dir_text) = next_scan_work(db, job, "directory")? {
            let dir = PathBuf::from(&dir_text);
            let entries = match read_directory(&dir) {
                Ok(entries) => entries,
                Err(error) => {
                    fail_scan_work(db, job, &dir_text, &error.to_string())?;
                    continue;
                }
            };
            let mut batch: Vec<(String, &'static str)> = Vec::with_capacity(SCAN_WORK_BATCH);
            let mut directory_failed = false;
            let mut interrupted = false;
            for entry in entries {
                if !scan_can_continue(db, job)? {
                    interrupted = true;
                    break;
                }
                let entry = match entry {
                    Ok(entry) => entry,
                    Err(error) => {
                        directory_failed = true;
                        let c = db.lock().map_err(db_err)?;
                        record_error(&c, job, &dir_text, &error.to_string())?;
                        continue;
                    }
                };
                let path = entry.path();
                let meta = match fs::symlink_metadata(&path) {
                    Ok(meta) => meta,
                    Err(error) => {
                        directory_failed = true;
                        let c = db.lock().map_err(db_err)?;
                        record_error(&c, job, &path.to_string_lossy(), &error.to_string())?;
                        continue;
                    }
                };
                if meta.file_type().is_symlink() {
                    continue;
                }
                #[cfg(windows)]
                {
                    use std::os::windows::fs::MetadataExt;
                    if meta.file_attributes() & 0x400 != 0 {
                        continue;
                    }
                }
                let kind = if meta.is_dir() && include_subfolders {
                    Some("directory")
                } else if meta.is_file() && format(&path).is_some() {
                    Some("file")
                } else {
                    None
                };
                if let Some(kind) = kind {
                    let Some(path) = path.to_str() else {
                        directory_failed = true;
                        let c = db.lock().map_err(db_err)?;
                        record_error(&c, job, &dir_text, "Unsupported non-Unicode model path")?;
                        continue;
                    };
                    batch.push((path.to_owned(), kind));
                    if batch.len() >= SCAN_WORK_BATCH {
                        persist_scan_work_batch(db, job, &batch)?;
                        batch.clear();
                    }
                }
            }
            if interrupted {
                break;
            }
            persist_scan_work_batch(db, job, &batch)?;
            let mut c = db.lock().map_err(db_err)?;
            let tx = c.transaction().map_err(db_err)?;
            tx.execute(
                "UPDATE scan_work_items SET status=?1 WHERE job_id=?2 AND path=?3",
                params![
                    if directory_failed { "failed" } else { "done" },
                    job,
                    dir_text
                ],
            )
            .map_err(db_err)?;
            tx.commit().map_err(db_err)?;
            continue;
        }

        let Some(path_text) = next_scan_work(db, job, "file")? else {
            break;
        };
        let path = PathBuf::from(&path_text);
        let mut work_state_written = false;
        let result = (|| -> Result<(), String> {
            let meta = fs::symlink_metadata(&path).map_err(db_err)?;
            if meta.file_type().is_symlink() {
                set_scan_work_status(db, job, &path_text, "missing")?;
                work_state_written = true;
                return Ok(());
            }
            #[cfg(windows)]
            {
                use std::os::windows::fs::MetadataExt;
                if meta.file_attributes() & 0x400 != 0 {
                    set_scan_work_status(db, job, &path_text, "missing")?;
                    work_state_written = true;
                    return Ok(());
                }
            }
            if meta.is_dir() {
                if include_subfolders {
                    db.lock()
                        .map_err(db_err)?
                        .execute(
                            "UPDATE scan_work_items SET kind='directory',status='pending' WHERE job_id=?1 AND path=?2",
                            params![job, path_text],
                        )
                        .map_err(db_err)?;
                } else {
                    set_scan_work_status(db, job, &path_text, "missing")?;
                }
                work_state_written = true;
                return Ok(());
            }
            if !meta.is_file() {
                set_scan_work_status(db, job, &path_text, "missing")?;
                work_state_written = true;
                return Ok(());
            }
            let Some(ext) = format(&path) else {
                set_scan_work_status(db, job, &path_text, "missing")?;
                work_state_written = true;
                return Ok(());
            };
            let size = i64::try_from(meta.len()).map_err(db_err)?;
            let modified = meta
                .modified()
                .ok()
                .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
            let bounded_geometry = bounded_geometry_identity(&ext, meta.len());
            let known: bool = {
                let c = db.lock().map_err(db_err)?;
                c.query_row(
                    "SELECT EXISTS(SELECT 1 FROM file_locations WHERE path=?1 AND size_bytes=?2 AND modified_at IS ?3 AND sha256 IS NOT NULL)",
                    params![path_text, size, modified],
                    |r| r.get(0),
                )
                .map_err(db_err)?
            };
            let should_hash =
                (fingerprinting && relocation_format(&ext) && (!known || bounded_geometry))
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
                    c.query_row(
                        "SELECT asset_id FROM file_locations WHERE path=?1 AND source_id=?2",
                        params![path_text, source],
                        |r| r.get(0),
                    )
                    .optional()
                    .map_err(db_err)?
                };
                if let Some(id) = id {
                    if let Err(error) =
                        super::archive_catalog::index_if_changed_with_hash_cancellable(
                            db,
                            id,
                            cancelled,
                            hash.as_deref(),
                        )
                    {
                        if cancelled.load(Ordering::SeqCst) {
                            return Err(error);
                        }
                        let c = db.lock().map_err(db_err)?;
                        c.execute(
                            "INSERT INTO diagnostic_events(level,message) VALUES('warning',?1)",
                            [format!("Archive inspection: {}: {}", path.display(), error)],
                        )
                        .map_err(db_err)?;
                    }
                }
            }
            set_scan_work_done_file(db, job, &path_text, &meta)?;
            work_state_written = true;
            Ok(())
        })();
        match result {
            Ok(()) if !work_state_written => set_scan_work_status(db, job, &path_text, "done")?,
            Ok(()) => {}
            Err(_error) if cancelled.load(Ordering::SeqCst) => break,
            Err(_error) if confirmed_missing(&path, &root) => {
                set_scan_work_status(db, job, &path_text, "missing")?
            }
            Err(error) => fail_scan_work(db, job, &path_text, &error)?,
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
        tx.execute(
            "UPDATE file_locations SET available=0 WHERE source_id=?1 AND path IN (SELECT path FROM scan_work_items WHERE job_id=?2 AND status='missing')",
            params![source, job],
        )
        .map_err(db_err)?;
        tx.execute("DELETE FROM scan_work_items WHERE job_id=?1", [job])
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
    fn geometry_identity_bounds_cover_all_supported_mesh_formats() {
        for ext in ["stl", "obj", "ply", "off", "3mf", "amf"] {
            assert!(
                geometry_identity_format(ext),
                "{ext} should be fingerprinted"
            );
            assert!(bounded_geometry_identity(ext, 1));
            assert!(bounded_geometry_identity(ext, MAX_GEOMETRY_IDENTITY_BYTES));
            assert!(!bounded_geometry_identity(ext, 0));
            assert!(!bounded_geometry_identity(
                ext,
                MAX_GEOMETRY_IDENTITY_BYTES + 1
            ));
        }
        for ext in ["zip", "step", "gltf", "txt"] {
            assert!(
                !geometry_identity_format(ext),
                "{ext} is not mesh identity data"
            );
        }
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
        let path = root.join("model.amf");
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
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,sha256,available) VALUES(1,1,1,?1,?2,?3,'amf',?4,0)",params![path.to_string_lossy().as_ref(),size,modified_text,old_hash]).unwrap();
        c.execute("INSERT INTO geometry_fingerprints(location_id,algorithm,size_bytes,modified_at,format,triangle_count,fingerprint,descriptor,source_sha256) VALUES(1,1,?1,?2,'amf',1,?3,'[]',?4)",params![size,modified_text,"a".repeat(64),old_hash]).unwrap();
        c.execute("INSERT INTO geometry_analysis_failures(location_id,algorithm,size_bytes,modified_at,message,format,source_sha256) VALUES(1,1,?1,?2,'old failure','amf',?3)",params![size,modified_text,old_hash]).unwrap();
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
        let path = root.join("model.amf");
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
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,sha256,available) VALUES(1,1,1,?1,?2,?3,'amf',?4,1)",params![path.to_string_lossy().as_ref(),size,modified_text,old_hash]).unwrap();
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
        c.execute_batch(include_str!("../migrations/029_resumable_scan_work.sql"))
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

#[cfg(test)]
mod resumable_scan_tests {
    use super::*;
    use std::{
        io::{Cursor, Write},
        time::SystemTime,
    };

    struct Fixture {
        workspace: PathBuf,
        library: PathBuf,
        catalog: PathBuf,
        db: Mutex<Connection>,
    }

    impl Fixture {
        fn new(label: &str) -> Self {
            let workspace = std::env::temp_dir().join(format!(
                "modelvault-resume-{label}-{}-{}",
                std::process::id(),
                chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
            ));
            let library = workspace.join("library");
            fs::create_dir_all(&library).unwrap();
            let catalog = workspace.join("catalog.db");
            let db = super::super::initialize_db(&catalog).unwrap();
            db.execute(
                "INSERT INTO sources(id,path,include_subfolders) VALUES(1,?1,1)",
                [library.to_string_lossy().as_ref()],
            )
            .unwrap();
            Self {
                workspace,
                library,
                catalog,
                db: Mutex::new(db),
            }
        }

        fn add_completed_job(&self) {
            self.db
                .lock()
                .unwrap()
                .execute(
                    "INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'completed')",
                    [],
                )
                .unwrap();
        }

        fn add_resume_job(&self, id: i64, path: &Path, metadata: &fs::Metadata) {
            let modified = metadata
                .modified()
                .ok()
                .map(|time| chrono::DateTime::<chrono::Utc>::from(time).to_rfc3339());
            let db = self.db.lock().unwrap();
            db.execute(
                // This mirrors start_scan_inner's state transition immediately
                // before it hands the saved work queue to the worker thread.
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(?1,1,'running')",
                [id],
            )
            .unwrap();
            db.execute(
                "INSERT INTO scan_work_items(job_id,path,kind,status) VALUES(?1,?2,'directory','pending')",
                params![id, self.library.to_string_lossy().as_ref()],
            )
            .unwrap();
            db.execute(
                "INSERT INTO scan_work_items(job_id,path,kind,status,size_bytes,modified_at) VALUES(?1,?2,'file','done',?3,?4)",
                params![id, path.to_string_lossy().as_ref(), i64::try_from(metadata.len()).unwrap(), modified],
            )
            .unwrap();
        }

        fn reopen(&mut self) {
            let old = std::mem::replace(
                &mut self.db,
                Mutex::new(Connection::open_in_memory().unwrap()),
            );
            drop(old);
            self.db = Mutex::new(super::super::initialize_db(&self.catalog).unwrap());
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            let old = std::mem::replace(
                &mut self.db,
                Mutex::new(Connection::open_in_memory().unwrap()),
            );
            drop(old);
            let _ = fs::remove_dir_all(&self.workspace);
        }
    }

    #[test]
    fn pruning_old_scan_work_preserves_scheduled_recovery_queue() {
        let fixture = Fixture::new("scheduled-prune");
        let c = fixture.db.lock().unwrap();
        c.execute_batch(
            "INSERT INTO scan_jobs(id,source_id,status) VALUES
               (1,1,'failed'),(2,1,'interrupted'),(3,1,'completed'),
               (4,1,'partial'),(5,1,'completed'),(6,1,'running');
             INSERT INTO scan_work_items(job_id,path,kind,status) VALUES
               (1,'scheduled-retry','file','pending'),
               (2,'old-manual','file','pending'),
               (3,'recent-a','file','pending'),
               (4,'recent-b','file','pending'),
               (5,'recent-c','file','pending'),
               (6,'recent-d','file','pending');
             INSERT INTO scheduled_scan_work(job_id) VALUES(1);",
        )
        .unwrap();

        prune_old_scan_work(&c, 1).unwrap();

        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_work_items WHERE job_id=1",
                [],
                |row| row.get::<_, i64>(0),
            )
            .unwrap(),
            1,
            "an older scheduled job with pending work remains resumable"
        );
        assert_eq!(
            super::super::scheduler::resumable_scheduled_scan(&c, 1).unwrap(),
            Some(1)
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_work_items WHERE job_id=2",
                [],
                |row| row.get::<_, i64>(0),
            )
            .unwrap(),
            0,
            "ordinary obsolete manual work is still pruned"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_work_items WHERE job_id BETWEEN 3 AND 6",
                [],
                |row| row.get::<_, i64>(0),
            )
            .unwrap(),
            4,
            "the four newest scan queues remain available"
        );
    }

    #[test]
    fn scan_history_retention_is_bounded_without_deleting_recovery_state() {
        let fixture = Fixture::new("scan-history-retention");
        let mut c = fixture.db.lock().unwrap();
        let tx = c.transaction().unwrap();
        for id in 1..=105_i64 {
            let status = match id {
                1 => "failed",
                2 => "running",
                _ => "completed",
            };
            tx.execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(?1,1,?2)",
                params![id, status],
            )
            .unwrap();
            tx.execute(
                "INSERT INTO scan_errors(job_id,path,message) VALUES(?1,?2,'synthetic scan error')",
                params![id, format!("fixture-{id}.stl")],
            )
            .unwrap();
        }
        tx.execute(
            "INSERT INTO scan_work_items(job_id,path,kind,status) VALUES(1,'saved-work.stl','file','pending')",
            [],
        )
        .unwrap();
        tx.execute("INSERT INTO scheduled_scan_work(job_id) VALUES(1)", [])
            .unwrap();

        prune_scan_history(&tx).unwrap();
        tx.commit().unwrap();

        assert_eq!(
            c.query_row("SELECT count(*) FROM scan_jobs", [], |row| row
                .get::<_, i64>(0))
                .unwrap(),
            102,
            "the newest 100 rows and two protected older jobs remain"
        );
        for id in [1, 2, 6, 105] {
            assert_eq!(
                c.query_row("SELECT count(*) FROM scan_jobs WHERE id=?1", [id], |row| {
                    row.get::<_, i64>(0)
                })
                .unwrap(),
                1,
                "job {id} is retained"
            );
        }
        assert_eq!(
            c.query_row("SELECT count(*) FROM scan_jobs WHERE id=5", [], |row| row
                .get::<_, i64>(
                0
            ))
            .unwrap(),
            0,
            "an old terminal job without recovery work is pruned"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_errors WHERE job_id=5",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            0,
            "error details are deleted before their parent job"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_errors WHERE job_id=6",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1,
            "recent job diagnostics remain available"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_work_items WHERE job_id=1",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1,
            "older recoverable work is not pruned with history"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scheduled_scan_work WHERE job_id=1",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1,
            "scheduled retry origin remains available"
        );
    }

    fn zip_bytes(name: &str, content: &[u8]) -> Vec<u8> {
        let mut writer = zip::ZipWriter::new(Cursor::new(Vec::new()));
        writer
            .start_file(
                name,
                zip::write::SimpleFileOptions::default()
                    .compression_method(zip::CompressionMethod::Stored),
            )
            .unwrap();
        writer.write_all(content).unwrap();
        writer.finish().unwrap().into_inner()
    }

    fn set_modified(path: &Path, modified: SystemTime) {
        fs::OpenOptions::new()
            .write(true)
            .open(path)
            .unwrap()
            .set_times(fs::FileTimes::new().set_modified(modified))
            .unwrap();
    }

    #[test]
    fn same_metadata_archive_member_change_is_rechecked_after_resume() {
        let mut fixture = Fixture::new("archive");
        fixture.add_completed_job();
        let path = fixture.library.join("models.zip");
        fs::write(&path, zip_bytes("one.stl", b"same mesh bytes")).unwrap();
        let before = fs::metadata(&path).unwrap();
        let original_modified = before.modified().unwrap();
        let original_size = before.len();
        {
            let c = fixture.db.lock().unwrap();
            c.execute(
                "INSERT INTO assets(id,display_name) VALUES(1,'models archive')",
                [],
            )
            .unwrap();
            c.execute(
                "INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,available,seen_job) VALUES(1,1,1,?1,?2,?3,'zip',1,1)",
                params![path.to_string_lossy().as_ref(), i64::try_from(original_size).unwrap(), chrono::DateTime::<chrono::Utc>::from(original_modified).to_rfc3339()],
            )
            .unwrap();
        }
        super::super::archive_catalog::index_if_changed(&fixture.db, 1).unwrap();
        {
            let c = fixture.db.lock().unwrap();
            c.execute(
                "INSERT INTO generated_thumbnails(asset_id,cache_key,data,accessed) VALUES(1,'archive-old',x'00',0)",
                [],
            )
            .unwrap();
            c.execute(
                "INSERT INTO thumbnail_failures(location_id,cache_key,error,retry_at) VALUES(1,'archive-old','old failure',0)",
                [],
            )
            .unwrap();
        }
        let old_digest = stable_hash(&path, &fs::metadata(&path).unwrap()).unwrap();
        let replacement = zip_bytes("two.stl", b"same mesh bytes");
        assert_eq!(replacement.len() as u64, original_size);
        fs::write(&path, replacement).unwrap();
        set_modified(&path, original_modified);
        let after = fs::metadata(&path).unwrap();
        assert_eq!(after.len(), original_size);
        assert_eq!(after.modified().unwrap(), original_modified);
        assert_ne!(stable_hash(&path, &after).unwrap(), old_digest);
        fixture.add_resume_job(2, &path, &after);
        fixture.reopen();
        {
            let c = fixture.db.lock().unwrap();
            assert_eq!(
                c.query_row("SELECT status FROM scan_jobs WHERE id=2", [], |row| row
                    .get::<_, String>(
                    0
                ))
                .unwrap(),
                "interrupted"
            );
            c.execute("UPDATE scan_jobs SET status='running' WHERE id=2", [])
                .unwrap();
        }

        scan(&fixture.db, 1, 2, fixture.library.clone(), true).unwrap();

        let c = fixture.db.lock().unwrap();
        let member: String = c
            .query_row(
                "SELECT name FROM archive_members WHERE archive_id=1",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(member, "two.stl");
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
        assert_eq!(
            c.query_row("SELECT status FROM scan_jobs WHERE id=2", [], |row| row
                .get::<_, String>(
                0
            ))
            .unwrap(),
            "completed"
        );
    }

    #[test]
    fn same_metadata_geometry_change_on_resume_invalidates_fingerprints_and_thumbnails() {
        let fixture = Fixture::new("geometry");
        fixture.add_completed_job();
        let path = fixture.library.join("model.amf");
        fs::write(&path, b"content-AAA").unwrap();
        let before = fs::metadata(&path).unwrap();
        let modified = before.modified().unwrap();
        let size = i64::try_from(before.len()).unwrap();
        let modified_text = chrono::DateTime::<chrono::Utc>::from(modified).to_rfc3339();
        let old_hash = stable_hash(&path, &before).unwrap();
        {
            let c = fixture.db.lock().unwrap();
            c.execute("INSERT INTO assets(id,display_name) VALUES(1,'model')", [])
                .unwrap();
            c.execute(
                "INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,sha256,available,seen_job) VALUES(1,1,1,?1,?2,?3,'amf',?4,1,1)",
                params![path.to_string_lossy().as_ref(), size, modified_text, old_hash],
            )
            .unwrap();
            c.execute(
                "INSERT INTO geometry_fingerprints(location_id,algorithm,size_bytes,modified_at,format,triangle_count,fingerprint,descriptor,source_sha256) VALUES(1,1,?1,?2,'amf',1,?3,'[]',?4)",
                params![size, modified_text, "a".repeat(64), old_hash],
            )
            .unwrap();
            c.execute(
                "INSERT INTO generated_thumbnails(asset_id,cache_key,data,accessed) VALUES(1,'stale-geometry',x'00',0)",
                [],
            )
            .unwrap();
        }
        fs::write(&path, b"content-BBB").unwrap();
        set_modified(&path, modified);
        let after = fs::metadata(&path).unwrap();
        assert_eq!(after.len(), before.len());
        assert_eq!(after.modified().unwrap(), modified);
        let new_hash = stable_hash(&path, &after).unwrap();
        assert_ne!(new_hash, old_hash);
        fixture.add_resume_job(2, &path, &after);

        scan(&fixture.db, 1, 2, fixture.library.clone(), true).unwrap();

        let c = fixture.db.lock().unwrap();
        let (location_id, stored_hash): (i64, String) = c
            .query_row(
                "SELECT id,sha256 FROM file_locations WHERE path=?1",
                [path.to_string_lossy().as_ref()],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!(location_id, 1);
        assert_eq!(stored_hash, new_hash);
        assert_eq!(
            c.query_row("SELECT count(*) FROM geometry_fingerprints", [], |row| row
                .get::<_, i64>(
                0
            ))
            .unwrap(),
            0
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM generated_thumbnails", [], |row| row
                .get::<_, i64>(
                0
            ))
            .unwrap(),
            0
        );
    }

    #[test]
    fn interrupted_work_queue_survives_reopen_and_finishes() {
        let mut fixture = Fixture::new("reopen");
        fixture.add_completed_job();
        let path = fixture.library.join("recovered.stl");
        fs::write(&path, b"recovered geometry").unwrap();
        let metadata = fs::metadata(&path).unwrap();
        {
            let c = fixture.db.lock().unwrap();
            c.execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(2,1,'running')",
                [],
            )
            .unwrap();
            c.execute(
                "INSERT INTO scan_work_items(job_id,path,kind,status) VALUES(2,?1,'directory','pending')",
                [fixture.library.to_string_lossy().as_ref()],
            )
            .unwrap();
            c.execute(
                "INSERT INTO scan_work_items(job_id,path,kind,status,size_bytes) VALUES(2,?1,'file','pending',?2)",
                params![path.to_string_lossy().as_ref(), i64::try_from(metadata.len()).unwrap()],
            )
            .unwrap();
        }
        fixture.reopen();
        {
            let c = fixture.db.lock().unwrap();
            assert_eq!(
                c.query_row("SELECT status FROM scan_jobs WHERE id=2", [], |row| row
                    .get::<_, String>(
                    0
                ))
                .unwrap(),
                "interrupted"
            );
            assert_eq!(
                c.query_row(
                    "SELECT count(*) FROM scan_work_items WHERE job_id=2",
                    [],
                    |row| row.get::<_, i64>(0)
                )
                .unwrap(),
                2
            );
            c.execute("UPDATE scan_jobs SET status='running' WHERE id=2", [])
                .unwrap();
        }

        scan(&fixture.db, 1, 2, fixture.library.clone(), true).unwrap();

        let c = fixture.db.lock().unwrap();
        assert_eq!(
            c.query_row("SELECT status FROM scan_jobs WHERE id=2", [], |row| row
                .get::<_, String>(
                0
            ))
            .unwrap(),
            "completed"
        );
        assert_eq!(
            c.query_row(
                "SELECT available FROM file_locations WHERE path=?1",
                [path.to_string_lossy().as_ref()],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_work_items WHERE job_id=2",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            0
        );
    }

    #[test]
    fn forcibly_terminated_scan_recovers_its_committed_queue_and_resumes() {
        const CATALOG_ENV: &str = "MODELVAULT_SCAN_CRASH_TEST_CATALOG";
        const LIBRARY_ENV: &str = "MODELVAULT_SCAN_CRASH_TEST_LIBRARY";
        const READY_ENV: &str = "MODELVAULT_SCAN_CRASH_TEST_READY";

        if let Some(catalog) = std::env::var_os(CATALOG_ENV) {
            let catalog = PathBuf::from(catalog);
            let library = PathBuf::from(std::env::var_os(LIBRARY_ENV).unwrap());
            let connection = super::super::initialize_db(&catalog).unwrap();
            connection
                .execute("UPDATE scan_jobs SET status='running' WHERE id=2", [])
                .unwrap();
            let db = Mutex::new(connection);
            scan(&db, 1, 2, library, true).unwrap();
            panic!("test-only checkpoint should hold the child until the parent kills it");
        }

        let mut fixture = Fixture::new("process-kill");
        fixture.add_completed_job();
        let model = fixture.library.join("resume-after-kill.stl");
        fs::write(&model, b"synthetic model bytes for process recovery").unwrap();
        {
            let c = fixture.db.lock().unwrap();
            c.execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(2,1,'running')",
                [],
            )
            .unwrap();
            c.execute(
                "INSERT INTO scan_work_items(job_id,path,kind,status) VALUES(2,?1,'directory','pending')",
                [fixture.library.to_string_lossy().as_ref()],
            )
            .unwrap();
        }

        let ready = fixture.workspace.join("scan-checkpoint-ready");
        let old = std::mem::replace(
            &mut fixture.db,
            Mutex::new(Connection::open_in_memory().unwrap()),
        );
        drop(old);

        let mut child = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "scanner::resumable_scan_tests::forcibly_terminated_scan_recovers_its_committed_queue_and_resumes",
                "--nocapture",
            ])
            .env(CATALOG_ENV, &fixture.catalog)
            .env(LIBRARY_ENV, &fixture.library)
            .env(READY_ENV, &ready)
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::piped())
            .spawn()
            .unwrap();

        let deadline = std::time::Instant::now() + std::time::Duration::from_secs(20);
        while !ready.exists() && std::time::Instant::now() < deadline {
            if let Some(status) = child.try_wait().unwrap() {
                panic!("child scan exited before its durable checkpoint: {status}");
            }
            std::thread::sleep(std::time::Duration::from_millis(10));
        }
        if !ready.exists() {
            child.kill().unwrap();
            let output = child.wait_with_output().unwrap();
            panic!(
                "child scan did not reach its durable checkpoint within 20 seconds: {}",
                String::from_utf8_lossy(&output.stderr)
            );
        }

        child.kill().unwrap();
        let killed_status = child.wait().unwrap();
        assert!(!killed_status.success(), "child process was not terminated");

        fixture.reopen();
        {
            let c = fixture.db.lock().unwrap();
            assert_eq!(
                c.query_row("SELECT status FROM scan_jobs WHERE id=2", [], |row| row
                    .get::<_, String>(
                    0
                ))
                .unwrap(),
                "interrupted"
            );
            assert_eq!(
                c.query_row(
                    "SELECT count(*) FROM scan_work_items WHERE job_id=2 AND path=?1 AND status='pending'",
                    [model.to_string_lossy().as_ref()],
                    |row| row.get::<_, i64>(0),
                )
                .unwrap(),
                1,
                "the committed file work survives the abrupt process exit"
            );
            c.execute("UPDATE scan_jobs SET status='running' WHERE id=2", [])
                .unwrap();
        }

        scan(&fixture.db, 1, 2, fixture.library.clone(), true).unwrap();

        let c = fixture.db.lock().unwrap();
        assert_eq!(
            c.query_row("SELECT status FROM scan_jobs WHERE id=2", [], |row| row
                .get::<_, String>(
                0
            ))
            .unwrap(),
            "completed"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM file_locations WHERE source_id=1 AND path=?1 AND available=1",
                [model.to_string_lossy().as_ref()],
                |row| row.get::<_, i64>(0),
            )
            .unwrap(),
            1
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_work_items WHERE job_id=2",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            0
        );
    }

    #[test]
    fn unavailable_source_resume_preserves_locations_until_reconnect() {
        let fixture = Fixture::new("offline");
        fixture.add_completed_job();
        let path = fixture.library.join("model.stl");
        fs::write(&path, b"still here").unwrap();
        let metadata = fs::metadata(&path).unwrap();
        let size = i64::try_from(metadata.len()).unwrap();
        let modified =
            chrono::DateTime::<chrono::Utc>::from(metadata.modified().unwrap()).to_rfc3339();
        {
            let c = fixture.db.lock().unwrap();
            c.execute("INSERT INTO assets(id,display_name) VALUES(1,'model')", [])
                .unwrap();
            c.execute(
                "INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,available,seen_job) VALUES(1,1,1,?1,?2,?3,'stl',1,1)",
                params![path.to_string_lossy().as_ref(), size, modified],
            )
            .unwrap();
        }
        fixture.add_resume_job(2, &path, &metadata);
        let offline = fixture.workspace.join("temporarily-offline");
        fs::rename(&fixture.library, &offline).unwrap();

        scan(&fixture.db, 1, 2, fixture.library.clone(), true).unwrap();

        {
            let c = fixture.db.lock().unwrap();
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
                    "SELECT available FROM file_locations WHERE id=1",
                    [],
                    |row| row.get::<_, i64>(0)
                )
                .unwrap(),
                1
            );
            c.execute(
                "UPDATE scan_jobs SET status='running',errors=0 WHERE id=2",
                [],
            )
            .unwrap();
            c.execute(
                "UPDATE scan_work_items SET status='pending' WHERE job_id=2 AND status='failed'",
                [],
            )
            .unwrap();
            c.execute("DELETE FROM scan_errors WHERE job_id=2", [])
                .unwrap();
        }
        fs::rename(&offline, &fixture.library).unwrap();

        scan(&fixture.db, 1, 2, fixture.library.clone(), true).unwrap();

        let c = fixture.db.lock().unwrap();
        assert_eq!(
            c.query_row("SELECT status FROM scan_jobs WHERE id=2", [], |row| row
                .get::<_, String>(
                0
            ))
            .unwrap(),
            "completed"
        );
        assert_eq!(
            c.query_row(
                "SELECT available FROM file_locations WHERE id=1",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1
        );
    }

    #[test]
    fn large_archive_resume_rehashes_without_losing_member_cache() {
        let fixture = Fixture::new("large-archive");
        fixture.add_completed_job();
        let path = fixture.library.join("large.zip");
        let contents = vec![0x5a; 16 * 1024 * 1024];
        fs::write(&path, zip_bytes("large.stl", &contents)).unwrap();
        let metadata = fs::metadata(&path).unwrap();
        {
            let c = fixture.db.lock().unwrap();
            c.execute(
                "INSERT INTO assets(id,display_name) VALUES(1,'large archive')",
                [],
            )
            .unwrap();
            let modified =
                chrono::DateTime::<chrono::Utc>::from(metadata.modified().unwrap()).to_rfc3339();
            c.execute(
                "INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,available,seen_job) VALUES(1,1,1,?1,?2,?3,'zip',1,1)",
                params![path.to_string_lossy().as_ref(), i64::try_from(metadata.len()).unwrap(), modified],
            )
            .unwrap();
        }
        super::super::archive_catalog::index_if_changed(&fixture.db, 1).unwrap();
        fixture.add_resume_job(2, &path, &metadata);
        let started = std::time::Instant::now();

        scan(&fixture.db, 1, 2, fixture.library.clone(), true).unwrap();

        let elapsed = started.elapsed();
        let c = fixture.db.lock().unwrap();
        let (member, hash): (String, String) = c
            .query_row(
                "SELECT m.name,s.source_sha256 FROM archive_members m JOIN archive_index_state s ON s.asset_id=m.archive_id WHERE m.archive_id=1",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!(member, "large.stl");
        assert_eq!(hash.len(), 64);
        eprintln!("16 MiB archive resume revalidation: {elapsed:?}");
    }

    #[test]
    fn scan_work_batches_bound_large_discovery_writes() {
        let fixture = Fixture::new("work-batch");
        fixture.add_completed_job();
        {
            let c = fixture.db.lock().unwrap();
            c.execute(
                "INSERT INTO scan_jobs(id,source_id,status) VALUES(2,1,'running')",
                [],
            )
            .unwrap();
        }
        for start in (0..10_000).step_by(SCAN_WORK_BATCH) {
            let end = (start + SCAN_WORK_BATCH).min(10_000);
            let items: Vec<_> = (start..end)
                .map(|index| {
                    (
                        fixture
                            .library
                            .join(format!("model-{index:05}.stl"))
                            .to_string_lossy()
                            .into_owned(),
                        "file",
                    )
                })
                .collect();
            persist_scan_work_batch(&fixture.db, 2, &items).unwrap();
        }
        let c = fixture.db.lock().unwrap();
        let (queued, discovered): (i64, i64) = c
            .query_row(
                "SELECT (SELECT count(*) FROM scan_work_items WHERE job_id=2),(SELECT discovered FROM scan_jobs WHERE id=2)",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!(queued, 10_000);
        assert_eq!(discovered, 10_000);
    }
}
