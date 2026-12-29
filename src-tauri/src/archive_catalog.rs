use super::{db_err, Database};
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};
use std::{
    collections::HashMap,
    fs,
    io::Read,
    path::Path,
    process::{Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
};
use tauri::{AppHandle, Manager, State};
#[derive(Serialize, Deserialize)]
pub struct Member {
    pub(crate) index: usize,
    pub(crate) name: String,
    pub(crate) size: u64,
    pub(crate) safe: bool,
    pub(crate) model: bool,
    pub(crate) source_sha256: Option<String>,
}

pub(crate) struct ArchiveIndexState {
    jobs: Arc<Mutex<HashMap<String, Arc<ArchiveIndexRequest>>>>,
    slots: Arc<tokio::sync::Semaphore>,
}

struct ArchiveIndexRequest {
    cancelled: AtomicBool,
}

pub(crate) struct ArchiveIndexGuard {
    jobs: Arc<Mutex<HashMap<String, Arc<ArchiveIndexRequest>>>>,
    request_id: String,
    request: Arc<ArchiveIndexRequest>,
}

const MAX_ARCHIVE_INDEX_WORKERS: usize = 2;

impl Default for ArchiveIndexState {
    fn default() -> Self {
        Self {
            jobs: Arc::default(),
            slots: Arc::new(tokio::sync::Semaphore::new(MAX_ARCHIVE_INDEX_WORKERS)),
        }
    }
}

impl Drop for ArchiveIndexGuard {
    fn drop(&mut self) {
        if let Ok(mut jobs) = self.jobs.lock() {
            if jobs
                .get(&self.request_id)
                .is_some_and(|current| Arc::ptr_eq(current, &self.request))
            {
                jobs.remove(&self.request_id);
            }
        }
    }
}

impl ArchiveIndexState {
    fn validate_request_id(request_id: &str) -> Result<(), String> {
        if !(16..=128).contains(&request_id.len())
            || !request_id
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-')
        {
            return Err("Invalid archive indexing request ID".into());
        }
        Ok(())
    }

    fn begin(
        &self,
        request_id: &str,
    ) -> Result<(Arc<ArchiveIndexRequest>, ArchiveIndexGuard), String> {
        Self::validate_request_id(request_id)?;
        let request = Arc::new(ArchiveIndexRequest {
            cancelled: AtomicBool::new(false),
        });
        let mut jobs = self.jobs.lock().map_err(db_err)?;
        if jobs.contains_key(request_id) {
            return Err("Archive indexing request ID is already active".into());
        }
        jobs.insert(request_id.to_owned(), Arc::clone(&request));
        let guard = ArchiveIndexGuard {
            jobs: Arc::clone(&self.jobs),
            request_id: request_id.to_owned(),
            request: Arc::clone(&request),
        };
        Ok((request, guard))
    }

    async fn acquire_slot(
        &self,
        request: &ArchiveIndexRequest,
    ) -> Result<tokio::sync::OwnedSemaphorePermit, String> {
        use std::time::Duration;

        let acquire = Arc::clone(&self.slots).acquire_owned();
        tokio::pin!(acquire);
        loop {
            if request.cancelled.load(Ordering::SeqCst) {
                return Err("Archive indexing cancelled".into());
            }
            match tokio::time::timeout(Duration::from_millis(50), &mut acquire).await {
                Ok(Ok(permit)) => {
                    if request.cancelled.load(Ordering::SeqCst) {
                        return Err("Archive indexing cancelled".into());
                    }
                    return Ok(permit);
                }
                Ok(Err(_)) => return Err("Archive indexing is unavailable".into()),
                Err(_) => {}
            }
        }
    }

    fn cancel(&self, request_id: &str) -> Result<bool, String> {
        Self::validate_request_id(request_id)?;
        let cancelled = self.jobs.lock().map_err(db_err)?.get(request_id).cloned();
        if let Some(request) = cancelled {
            request.cancelled.store(true, Ordering::SeqCst);
            Ok(true)
        } else {
            Ok(false)
        }
    }
}

#[cfg(test)]
mod index_request_tests {
    use super::ArchiveIndexState;
    use std::sync::{atomic::Ordering, Arc};

    #[test]
    fn cancellation_is_scoped_to_an_active_request_and_guard_cleans_it_up() {
        let jobs = ArchiveIndexState::default();
        let request_id = "archive-index-test-001";
        let (request, guard) = jobs.begin(request_id).unwrap();

        assert!(jobs.begin(request_id).is_err());
        assert!(jobs.cancel(request_id).unwrap());
        assert!(request.cancelled.load(Ordering::SeqCst));
        drop(guard);

        assert!(!jobs.cancel(request_id).unwrap());
        let (_, next_guard) = jobs.begin(request_id).unwrap();
        drop(next_guard);
    }

    #[test]
    fn cancellation_rejects_malformed_request_ids() {
        let jobs = ArchiveIndexState::default();
        assert!(jobs.begin("short").is_err());
        assert!(jobs.begin("archive-index-invalid/value").is_err());
        assert!(jobs.cancel("short").is_err());
        assert!(!jobs.cancel("archive-index-missing-001").unwrap());
    }

    #[test]
    fn archive_index_worker_slots_are_bounded() {
        let jobs = ArchiveIndexState::default();
        let first = Arc::clone(&jobs.slots).try_acquire_owned().unwrap();
        let second = Arc::clone(&jobs.slots).try_acquire_owned().unwrap();
        assert!(Arc::clone(&jobs.slots).try_acquire_owned().is_err());

        drop(first);
        assert!(Arc::clone(&jobs.slots).try_acquire_owned().is_ok());
        drop(second);
    }

    #[test]
    fn cancelled_archive_index_waiter_leaves_the_queue_without_a_slot() {
        use std::{thread, time::Duration};

        let jobs = ArchiveIndexState::default();
        let first = Arc::clone(&jobs.slots).try_acquire_owned().unwrap();
        let second = Arc::clone(&jobs.slots).try_acquire_owned().unwrap();
        let request_id = "archive-index-waiter-test-001";
        let (request, _guard) = jobs.begin(request_id).unwrap();

        thread::scope(|scope| {
            scope.spawn(|| {
                thread::sleep(Duration::from_millis(20));
                assert!(jobs.cancel(request_id).unwrap());
            });
            let result = tauri::async_runtime::block_on(jobs.acquire_slot(&request));
            assert!(result.is_err());
        });

        drop((first, second));
        assert!(Arc::clone(&jobs.slots).try_acquire_owned().is_ok());
    }
}
fn model(name: &str) -> bool {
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
fn safe(name: &str) -> bool {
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
fn seven_zip() -> Result<std::path::PathBuf, String> {
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            let bundled = dir.join("archive-tools").join("7z.exe");
            if bundled.is_file() {
                return Ok(bundled);
            }
        }
    }
    #[cfg(windows)]
    {
        for key in ["ProgramFiles", "ProgramFiles(x86)"] {
            if let Some(p) = std::env::var_os(key) {
                let exe = std::path::PathBuf::from(p).join("7-Zip").join("7z.exe");
                if exe.is_file() {
                    return Ok(exe);
                }
            }
        }
    }
    Err("Bundled 7-Zip is missing; repair ModelVault or install 7-Zip in Program Files".into())
}
pub(crate) fn list_external(path: &str) -> Result<Vec<Member>, String> {
    list_external_cancellable(path, None)
}

pub(crate) fn list_external_cancellable(
    path: &str,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<Vec<Member>, String> {
    let bytes = run_external_cancellable(
        &[
            "l",
            "-slt",
            "-ba",
            "-sccUTF-8",
            "-pMODELVAULT_NO_PASSWORD",
            "--",
            path,
        ],
        8 * 1024 * 1024,
        cancelled,
    )?;
    let text = String::from_utf8(bytes).map_err(db_err)?;
    let mut result = Vec::new();
    for block in text.replace("\r\n", "\n").split("\n\n") {
        let fields: std::collections::HashMap<_, _> =
            block.lines().filter_map(|l| l.split_once(" = ")).collect();
        let Some(name) = fields.get("Path") else {
            continue;
        };
        if fields.get("Folder") == Some(&"+") {
            continue;
        }
        let Some(size) = fields.get("Size").and_then(|s| s.parse::<u64>().ok()) else {
            continue;
        };
        if result.len() >= 10000 {
            return Err("Archive entry limit exceeded".into());
        }
        result.push(Member {
            source_sha256: None,
            index: result.len(),
            name: (*name).into(),
            size,
            safe: safe(name)
                && size <= 128 * 1024 * 1024
                && !name.contains('*')
                && !name.contains('?')
                && !name.starts_with('@')
                && fields.get("Encrypted") != Some(&"+")
                && !fields.contains_key("Symbolic Link")
                && !fields.contains_key("Hard Link"),
            model: model(name),
        });
    }
    Ok(result)
}
pub(crate) fn run_external(args: &[&str], limit: usize) -> Result<Vec<u8>, String> {
    run_external_cancellable(args, limit, None)
}

pub(crate) fn run_external_cancellable(
    args: &[&str],
    limit: usize,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<Vec<u8>, String> {
    check_cancelled(cancelled)?;
    let mut command = Command::new(seven_zip()?);
    command.args(args);
    run_command_cancellable(&mut command, limit, cancelled)
}

fn run_command_cancellable(
    command: &mut Command,
    limit: usize,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<Vec<u8>, String> {
    use std::{
        sync::mpsc,
        thread,
        time::{Duration, Instant},
    };
    command
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
    }
    let mut child = command.spawn().map_err(db_err)?;
    let stdout = child.stdout.take().ok_or("Missing output")?;
    let (tx, rx) = mpsc::channel();
    thread::spawn(move || {
        let mut bytes = Vec::new();
        let result = stdout
            .take(limit as u64 + 1)
            .read_to_end(&mut bytes)
            .map(|_| bytes)
            .map_err(db_err);
        let _ = tx.send(result);
    });
    let start = Instant::now();
    let mut output = None;
    loop {
        if cancelled.is_some_and(|flag| flag.load(std::sync::atomic::Ordering::SeqCst)) {
            let _ = child.kill();
            let _ = child.wait();
            return Err("External archive operation cancelled".into());
        }
        if output.is_none() {
            if let Ok(result) = rx.try_recv() {
                match result {
                    Ok(b) if b.len() <= limit => output = Some(b),
                    _ => {
                        let _ = child.kill();
                        let _ = child.wait();
                        return Err("Archive output exceeds limit or failed".into());
                    }
                }
            }
        }
        if start.elapsed() > Duration::from_secs(120) {
            let _ = child.kill();
            let _ = child.wait();
            return Err("7-Zip operation timed out".into());
        }
        if let Some(status) = child.try_wait().map_err(db_err)? {
            if !status.success() {
                return Err("7-Zip operation failed".into());
            }
            if let Some(b) = output {
                return Ok(b);
            }
        }
        thread::sleep(Duration::from_millis(20));
    }
}
fn check_cancelled(cancelled: Option<&std::sync::atomic::AtomicBool>) -> Result<(), String> {
    if cancelled.is_some_and(|flag| flag.load(std::sync::atomic::Ordering::SeqCst)) {
        Err("Archive indexing cancelled".into())
    } else {
        Ok(())
    }
}

fn read_members_cancellable(
    path: &str,
    format: &str,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<Vec<Member>, String> {
    check_cancelled(cancelled)?;
    let members = if format == "zip" {
        let mut z = zip::ZipArchive::new(fs::File::open(path).map_err(db_err)?).map_err(db_err)?;
        if z.len() > 10000 {
            return Err("Archive entry limit exceeded".into());
        }
        let mut v = vec![];
        for index in 0..z.len() {
            check_cancelled(cancelled)?;
            let f = z.by_index(index).map_err(db_err)?;
            if f.is_dir() {
                continue;
            }
            let name = f.name().map_err(db_err)?.into_owned();
            let eligible = safe(&name)
                && f.size() <= 128 * 1024 * 1024
                && f.unix_mode()
                    .map(|m| m & 0o170000 == 0 || m & 0o170000 == 0o100000)
                    .unwrap_or(true);
            v.push(Member {
                source_sha256: None,
                index,
                size: f.size(),
                safe: eligible,
                model: model(&name),
                name,
            });
        }
        v
    } else {
        list_external_cancellable(path, cancelled)?
    };
    Ok(members)
}
pub(crate) struct ArchiveSnapshot {
    pub(crate) location_id: i64,
    pub(crate) path: String,
    pub(crate) format: String,
    pub(crate) size: Option<i64>,
    pub(crate) modified: Option<String>,
    pub(crate) sha256: String,
    metadata: fs::Metadata,
}

pub(crate) fn snapshot(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
) -> Result<ArchiveSnapshot, String> {
    snapshot_cancellable(db, id, None)
}

pub(crate) fn snapshot_cancellable(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<ArchiveSnapshot, String> {
    snapshot_cancellable_with_hash(db, id, cancelled, None)
}

fn snapshot_cancellable_with_hash(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
    verified_sha256: Option<&str>,
) -> Result<ArchiveSnapshot, String> {
    let (location_id, path, format, size, modified): (
        i64,
        String,
        String,
        Option<i64>,
        Option<String>,
    ) = {
        let c = db.lock().map_err(db_err)?;
        c.query_row("SELECT f.id,f.path,f.format,f.size_bytes,f.modified_at FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.asset_id=?1 AND f.available=1 AND s.enabled=1 AND f.format IN ('zip','7z','rar') ORDER BY f.id LIMIT 1",[id],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?,r.get(4)?))).map_err(db_err)?
    };
    let metadata = super::file_safety::regular(Path::new(&path))?;
    let actual_modified = metadata
        .modified()
        .ok()
        .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
    if size != i64::try_from(metadata.len()).ok() || modified != actual_modified {
        return Err("Archive changed since scan; rescan source".into());
    }
    // Metadata is a fast rejection check. Only a streamed digest establishes identity.
    // If a preverified scan digest still matches the cache key, re-read the archive so
    // a same-metadata edit after that scan cannot make a stale cache look current.
    let cached_digest_match = if let Some(hash) = verified_sha256 {
        if !valid_sha256(hash) {
            return Err("Invalid preverified archive digest".into());
        }
        let c = db.lock().map_err(db_err)?;
        c.query_row("SELECT EXISTS(SELECT 1 FROM archive_index_state WHERE asset_id=?1 AND size_bytes IS ?2 AND modified_at IS ?3 AND source_sha256=?4)",params![id,size,modified,hash],|r|r.get(0)).map_err(db_err)?
    } else {
        false
    };
    let digest_to_reuse = (!cached_digest_match).then_some(verified_sha256).flatten();
    let sha256 = archive_digest(digest_to_reuse, || {
        hash_archive(Path::new(&path), &metadata, cancelled)
    })?;
    Ok(ArchiveSnapshot {
        location_id,
        path,
        format,
        size,
        modified,
        sha256,
        metadata,
    })
}

fn valid_sha256(hash: &str) -> bool {
    hash.len() == 64
        && hash
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn archive_digest(
    verified_sha256: Option<&str>,
    compute: impl FnOnce() -> Result<String, String>,
) -> Result<String, String> {
    match verified_sha256 {
        Some(hash) if valid_sha256(hash) => Ok(hash.to_owned()),
        Some(_) => Err("Invalid preverified archive digest".into()),
        None => compute(),
    }
}

fn hash_archive(
    path: &Path,
    metadata: &fs::Metadata,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<String, String> {
    if let Some(cancelled) = cancelled {
        super::scanner::stable_hash_cancellable(path, metadata, cancelled)
    } else {
        super::scanner::stable_hash(path, metadata)
    }
}

pub(crate) fn verify_snapshot_cancellable(
    snapshot: &ArchiveSnapshot,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<(), String> {
    let hash = if let Some(cancelled) = cancelled {
        super::scanner::stable_hash_cancellable(
            Path::new(&snapshot.path),
            &snapshot.metadata,
            cancelled,
        )?
    } else {
        super::scanner::stable_hash(Path::new(&snapshot.path), &snapshot.metadata)?
    };
    if hash != snapshot.sha256 {
        return Err("Archive content changed during processing".into());
    }
    Ok(())
}

#[cfg(test)]
fn index_snapshot(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
    snapshot: &ArchiveSnapshot,
) -> Result<Vec<Member>, String> {
    index_snapshot_cancellable(db, id, snapshot, None)
}

fn index_snapshot_cancellable(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
    snapshot: &ArchiveSnapshot,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<Vec<Member>, String> {
    let mut members = read_members_cancellable(&snapshot.path, &snapshot.format, cancelled)?;
    verify_snapshot_cancellable(snapshot, cancelled)?;
    check_cancelled(cancelled)?;
    for member in &mut members {
        member.source_sha256 = Some(snapshot.sha256.clone());
    }
    let mut c = db.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let current:i64=tx.query_row("SELECT count(*) FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.asset_id=?1 AND f.path=?2 AND f.size_bytes IS ?3 AND f.modified_at IS ?4 AND f.id=?5 AND f.available=1 AND s.enabled=1",params![id,snapshot.path,snapshot.size,snapshot.modified,snapshot.location_id],|r|r.get(0)).map_err(db_err)?;
    if current == 0 {
        return Err("Archive catalog changed".into());
    }
    tx.execute(
        "DELETE FROM archive_member_hashes WHERE location_id=?1 AND archive_sha256<>?2",
        params![snapshot.location_id, snapshot.sha256],
    )
    .map_err(db_err)?;
    tx.execute("DELETE FROM generated_thumbnails WHERE asset_id=?1", [id])
        .map_err(db_err)?;
    tx.execute(
        "DELETE FROM thumbnail_failures WHERE location_id=?1",
        [snapshot.location_id],
    )
    .map_err(db_err)?;
    tx.execute("DELETE FROM archive_members WHERE archive_id=?1", [id])
        .map_err(db_err)?;
    for m in &members {
        check_cancelled(cancelled)?;
        tx.execute(
            "INSERT INTO archive_members VALUES(?1,?2,?3,?4,?5,?6)",
            params![
                id,
                m.index as i64,
                m.name,
                i64::try_from(m.size).map_err(db_err)?,
                m.safe,
                m.model
            ],
        )
        .map_err(db_err)?;
    }
    tx.execute("INSERT INTO archive_index_state(asset_id,size_bytes,modified_at,source_sha256) VALUES(?1,?2,?3,?4) ON CONFLICT(asset_id) DO UPDATE SET size_bytes=excluded.size_bytes,modified_at=excluded.modified_at,source_sha256=excluded.source_sha256",params![id,snapshot.size,snapshot.modified,snapshot.sha256]).map_err(db_err)?;
    tx.execute(
        "UPDATE file_locations SET sha256=?1 WHERE id=?2",
        params![snapshot.sha256, snapshot.location_id],
    )
    .map_err(db_err)?;
    tx.commit().map_err(db_err)?;
    Ok(members)
}

#[cfg(test)]
pub(crate) fn index_sync(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
) -> Result<Vec<Member>, String> {
    let snapshot = snapshot(db, id)?;
    index_snapshot(db, id, &snapshot)
}
#[tauri::command]
pub async fn index_archive(
    id: i64,
    request_id: String,
    app: AppHandle,
    jobs: State<'_, ArchiveIndexState>,
) -> Result<Vec<Member>, String> {
    let (request, guard) = jobs.begin(&request_id)?;
    let permit = jobs.acquire_slot(&request).await?;
    tauri::async_runtime::spawn_blocking(move || {
        let _guard = guard;
        let _permit = permit;
        let db = app.state::<Database>();
        cached_archive_members_sync(&db.0, id, &request.cancelled)
    })
    .await
    .map_err(db_err)?
}
pub(crate) fn extract_external(
    app: &AppHandle,
    id: i64,
    index: usize,
    path: &str,
    cancelled: &std::sync::atomic::AtomicBool,
) -> Result<String, String> {
    let before = super::file_safety::regular(Path::new(path))?;
    let members = list_external_cancellable(path, Some(cancelled))?;
    let m = members
        .iter()
        .find(|m| m.index == index)
        .ok_or("Entry missing")?;
    if !m.safe
        || !m.model
        || members
            .iter()
            .filter(|x| x.name.eq_ignore_ascii_case(&m.name))
            .count()
            != 1
    {
        return Err("Unsafe or ambiguous archive entry".into());
    }
    let bytes = run_external_cancellable(
        &[
            "x",
            "-so",
            "-spd",
            "-y",
            "-pMODELVAULT_NO_PASSWORD",
            "--",
            path,
            &m.name,
        ],
        128 * 1024 * 1024,
        Some(cancelled),
    )?;
    if !super::file_safety::unchanged(&before, &super::file_safety::regular(Path::new(path))?) {
        return Err("Archive changed during extraction".into());
    }
    if bytes.len() as u64 != m.size {
        return Err("Unexpected extracted size".into());
    }
    let dest = super::archives::cache_destination(app, id, index, &m.name)?;
    super::archives::write_extracted_cancellable(
        std::io::Cursor::new(bytes),
        &dest,
        m.size,
        cancelled,
    )?;
    Ok(dest.to_string_lossy().into_owned())
}

#[derive(Serialize)]
pub struct Hit {
    archive_id: i64,
    archive_name: String,
    name: String,
    size: i64,
}
fn search_archive_members_query(c: &Connection, query: &str) -> Result<Vec<Hit>, String> {
    let mut s=c.prepare("SELECT DISTINCT m.archive_id,a.display_name,m.name,m.size_bytes FROM archive_members m JOIN assets a ON a.id=m.archive_id JOIN file_locations f ON f.asset_id=a.id WHERE f.available=1 AND f.source_id IS NOT NULL AND m.model=1 AND instr(unicode_lower(m.name),unicode_lower(?1))>0 ORDER BY m.name LIMIT 500").map_err(db_err)?;
    let rows = s
        .query_map([query], |r| {
            Ok(Hit {
                archive_id: r.get(0)?,
                archive_name: r.get(1)?,
                name: r.get(2)?,
                size: r.get(3)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn search_archive_members(query: String, db: State<'_, Database>) -> Result<Vec<Hit>, String> {
    let c = db.0.lock().map_err(db_err)?;
    search_archive_members_query(&c, &query)
}
#[tauri::command]
pub async fn clear_extracted(app: AppHandle) -> Result<u64, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let _guard = super::archives::CACHE_LOCK.lock().map_err(db_err)?;
        let root = app.path().app_data_dir().map_err(db_err)?.join("extracted");
        if !root.exists() {
            return Ok(0);
        }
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
        let mut count = 0;
        for e in fs::read_dir(root).map_err(db_err)? {
            let e = e.map_err(db_err)?;
            let p = e.path();
            let m = fs::symlink_metadata(&p).map_err(db_err)?;
            if !m.is_file() || m.file_type().is_symlink() {
                continue;
            }
            let Some(stem) = p.file_stem().and_then(|s| s.to_str()) else {
                continue;
            };
            let parts: Vec<_> = stem.split('-').collect();
            if parts.len() == 3
                && parts
                    .iter()
                    .all(|s| !s.is_empty() && s.bytes().all(|b| b.is_ascii_digit()))
                && model(&p.to_string_lossy())
            {
                fs::remove_file(p).map_err(db_err)?;
                count += 1
            }
        }
        Ok(count)
    })
    .await
    .map_err(db_err)?
}

pub(crate) fn index_if_changed(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
) -> Result<(), String> {
    index_if_changed_cancellable(db, id, &std::sync::atomic::AtomicBool::new(false))
}

pub(crate) fn index_if_changed_cancellable(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
    cancelled: &std::sync::atomic::AtomicBool,
) -> Result<(), String> {
    index_if_changed_with_hash_cancellable(db, id, cancelled, None)
}

fn cached_archive_members_sync(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
    cancelled: &std::sync::atomic::AtomicBool,
) -> Result<Vec<Member>, String> {
    index_if_changed_cancellable(db, id, cancelled)?;
    check_cancelled(Some(cancelled))?;

    let c = db.lock().map_err(db_err)?;
    let mut s = c.prepare("SELECT m.entry_index,m.name,m.size_bytes,m.safe,m.model,s.source_sha256 FROM archive_members m JOIN archive_index_state s ON s.asset_id=m.archive_id WHERE m.archive_id=?1 ORDER BY m.entry_index").map_err(db_err)?;
    let rows = s
        .query_map([id], |r| {
            Ok(Member {
                index: usize::try_from(r.get::<_, i64>(0)?).map_err(|e| {
                    rusqlite::Error::FromSqlConversionFailure(
                        0,
                        rusqlite::types::Type::Integer,
                        Box::new(e),
                    )
                })?,
                name: r.get(1)?,
                size: u64::try_from(r.get::<_, i64>(2)?).map_err(|e| {
                    rusqlite::Error::FromSqlConversionFailure(
                        2,
                        rusqlite::types::Type::Integer,
                        Box::new(e),
                    )
                })?,
                safe: r.get(3)?,
                model: r.get(4)?,
                source_sha256: Some(r.get(5)?),
            })
        })
        .map_err(db_err)?;
    let members = rows.collect::<Result<Vec<_>, _>>().map_err(db_err)?;
    check_cancelled(Some(cancelled))?;
    Ok(members)
}

pub(crate) fn index_if_changed_with_hash_cancellable(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
    cancelled: &std::sync::atomic::AtomicBool,
    verified_sha256: Option<&str>,
) -> Result<(), String> {
    let snapshot = snapshot_cancellable_with_hash(db, id, Some(cancelled), verified_sha256)?;
    ensure_snapshot_cancellable(db, id, &snapshot, Some(cancelled))
}

pub(crate) fn ensure_snapshot(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
    snapshot: &ArchiveSnapshot,
) -> Result<(), String> {
    ensure_snapshot_cancellable(db, id, snapshot, None)
}

pub(crate) fn ensure_snapshot_cancellable(
    db: &std::sync::Mutex<rusqlite::Connection>,
    id: i64,
    snapshot: &ArchiveSnapshot,
    cancelled: Option<&std::sync::atomic::AtomicBool>,
) -> Result<(), String> {
    check_cancelled(cancelled)?;
    let fresh: bool = {
        let c = db.lock().map_err(db_err)?;
        c.query_row("SELECT EXISTS(SELECT 1 FROM archive_index_state WHERE asset_id=?1 AND size_bytes IS ?2 AND modified_at IS ?3 AND source_sha256=?4)",params![id,snapshot.size,snapshot.modified,snapshot.sha256],|r|r.get(0)).map_err(db_err)?
    };
    if !fresh {
        index_snapshot_cancellable(db, id, snapshot, cancelled)?;
    }
    Ok(())
}

#[tauri::command]
pub async fn cached_archive_members(
    id: i64,
    request_id: String,
    app: AppHandle,
    jobs: State<'_, ArchiveIndexState>,
) -> Result<Vec<Member>, String> {
    let (request, guard) = jobs.begin(&request_id)?;
    let permit = jobs.acquire_slot(&request).await?;
    tauri::async_runtime::spawn_blocking(move || {
        let _guard = guard;
        let _permit = permit;
        let db = app.state::<Database>();
        cached_archive_members_sync(&db.0, id, &request.cancelled)
    })
    .await
    .map_err(db_err)?
}

#[tauri::command]
pub fn cancel_archive_index(
    request_id: String,
    jobs: State<'_, ArchiveIndexState>,
) -> Result<bool, String> {
    jobs.cancel(&request_id)
}

#[cfg(test)]
mod content_tests {
    use super::*;
    use std::{
        io::{Cursor, Write},
        sync::{
            atomic::{AtomicU64, Ordering},
            Mutex,
        },
        time::SystemTime,
    };

    static FIXTURE_SEQUENCE: AtomicU64 = AtomicU64::new(0);

    struct Fixture {
        root: std::path::PathBuf,
        path: std::path::PathBuf,
        db: Mutex<rusqlite::Connection>,
    }
    impl Drop for Fixture {
        fn drop(&mut self) {
            let old = std::mem::replace(
                &mut self.db,
                Mutex::new(rusqlite::Connection::open_in_memory().unwrap()),
            );
            drop(old);
            let _ = fs::remove_dir_all(&self.root);
        }
    }
    fn zip_bytes(name: &str, data: &[u8]) -> Vec<u8> {
        let mut zip = zip::ZipWriter::new(Cursor::new(Vec::new()));
        zip.start_file(
            name,
            zip::write::SimpleFileOptions::default()
                .compression_method(zip::CompressionMethod::Stored),
        )
        .unwrap();
        zip.write_all(data).unwrap();
        zip.finish().unwrap().into_inner()
    }
    fn fixture(bytes: &[u8]) -> Fixture {
        let sequence = FIXTURE_SEQUENCE.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "modelvault-archive-content-{}-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos(),
            sequence
        ));
        fixture_at(bytes, root)
    }
    fn fixture_at(bytes: &[u8], root: std::path::PathBuf) -> Fixture {
        fs::create_dir(&root).unwrap();
        let path = root.join("models.zip");
        fs::write(&path, bytes).unwrap();
        let meta = fs::metadata(&path).unwrap();
        let modified = chrono::DateTime::<chrono::Utc>::from(meta.modified().unwrap()).to_rfc3339();
        let c = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute(
            "INSERT INTO assets(id,display_name) VALUES(1,'archive')",
            [],
        )
        .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,available) VALUES(1,1,1,?1,?2,?3,'zip',1)",
            params![path.to_string_lossy().as_ref(),meta.len() as i64,modified]).unwrap();
        Fixture {
            root,
            path,
            db: Mutex::new(c),
        }
    }
    fn count(f: &Fixture, table: &str) -> i64 {
        f.db.lock()
            .unwrap()
            .query_row(&format!("SELECT count(*) FROM {table}"), [], |r| r.get(0))
            .unwrap()
    }
    fn replace_preserving_time(f: &Fixture, bytes: &[u8]) {
        let before = fs::metadata(&f.path).unwrap();
        assert_eq!(before.len(), bytes.len() as u64);
        fs::write(&f.path, bytes).unwrap();
        fs::OpenOptions::new()
            .write(true)
            .open(&f.path)
            .unwrap()
            .set_times(fs::FileTimes::new().set_modified(before.modified().unwrap()))
            .unwrap();
        assert_eq!(
            fs::metadata(&f.path).unwrap().modified().unwrap(),
            before.modified().unwrap()
        );
    }

    #[test]
    fn verified_scanner_digest_avoids_a_second_archive_hash() {
        let digest = "a".repeat(64);
        let mut computed = false;
        let actual = archive_digest(Some(&digest), || {
            computed = true;
            Err("unexpected second archive read".into())
        })
        .unwrap();
        assert_eq!(actual, digest);
        assert!(!computed);
    }

    #[test]
    fn scanner_digest_reindexes_same_metadata_archive_content() {
        let f = fixture(&zip_bytes("one.stl", b"AAAA"));
        index_if_changed(&f.db, 1).unwrap();
        let old = snapshot(&f.db, 1).unwrap().sha256;
        replace_preserving_time(&f, &zip_bytes("two.stl", b"BBBB"));

        let metadata = fs::metadata(&f.path).unwrap();
        let verified = super::super::scanner::stable_hash(&f.path, &metadata).unwrap();
        assert_ne!(verified, old);
        index_if_changed_with_hash_cancellable(
            &f.db,
            1,
            &std::sync::atomic::AtomicBool::new(false),
            Some(&verified),
        )
        .unwrap();

        let name: String =
            f.db.lock()
                .unwrap()
                .query_row("SELECT name FROM archive_members", [], |row| row.get(0))
                .unwrap();
        assert_eq!(name, "two.stl");
        assert_eq!(snapshot(&f.db, 1).unwrap().sha256, verified);
    }

    #[test]
    fn cached_scanner_digest_is_rechecked_before_reusing_same_metadata_index() {
        let f = fixture(&zip_bytes("one.stl", b"AAAA"));
        index_if_changed(&f.db, 1).unwrap();
        let cached = snapshot(&f.db, 1).unwrap().sha256;
        replace_preserving_time(&f, &zip_bytes("two.stl", b"BBBB"));

        index_if_changed_with_hash_cancellable(
            &f.db,
            1,
            &std::sync::atomic::AtomicBool::new(false),
            Some(&cached),
        )
        .unwrap();

        let name: String =
            f.db.lock()
                .unwrap()
                .query_row("SELECT name FROM archive_members", [], |row| row.get(0))
                .unwrap();
        assert_eq!(name, "two.stl");
    }

    #[test]
    fn malformed_scanner_digest_is_rejected_before_cache_publication() {
        let f = fixture(&zip_bytes("one.stl", b"AAAA"));
        assert!(index_if_changed_with_hash_cancellable(
            &f.db,
            1,
            &std::sync::atomic::AtomicBool::new(false),
            Some("invalid"),
        )
        .is_err());
        assert_eq!(count(&f, "archive_index_state"), 0);
        assert_eq!(count(&f, "archive_members"), 0);
    }

    #[test]
    fn same_size_and_timestamp_invalidates_members_hashes_and_thumbnails() {
        let f = fixture(&zip_bytes("one.stl", b"AAAA"));
        index_if_changed(&f.db, 1).unwrap();
        let old = snapshot(&f.db, 1).unwrap().sha256;
        {
            let c = f.db.lock().unwrap();
            c.execute(
                "INSERT INTO archive_member_hashes VALUES(1,0,1,'old','one.stl',4,?1,?2)",
                params!["a".repeat(64), old],
            )
            .unwrap();
            c.execute(
                "INSERT INTO generated_thumbnails VALUES(1,'old',x'00',0)",
                [],
            )
            .unwrap();
            c.execute("INSERT INTO thumbnail_failures(location_id,cache_key,error,retry_at) VALUES(1,'old','failed',0)", []).unwrap();
        }
        replace_preserving_time(&f, &zip_bytes("two.stl", b"BBBB"));
        index_if_changed(&f.db, 1).unwrap();
        assert_ne!(snapshot(&f.db, 1).unwrap().sha256, old);
        assert_eq!(count(&f, "archive_member_hashes"), 0);
        assert_eq!(count(&f, "generated_thumbnails"), 0);
        assert_eq!(count(&f, "thumbnail_failures"), 0);
        let name: String =
            f.db.lock()
                .unwrap()
                .query_row("SELECT name FROM archive_members", [], |r| r.get(0))
                .unwrap();
        assert_eq!(name, "two.stl");
    }

    #[test]
    fn inspector_reuses_verified_members_and_invalidates_them_after_content_changes() {
        let f = fixture(&zip_bytes("one.stl", b"AAAA"));
        let cancelled = std::sync::atomic::AtomicBool::new(false);
        let original = cached_archive_members_sync(&f.db, 1, &cancelled).unwrap();
        let original_hash = original[0].source_sha256.clone().unwrap();
        {
            let c = f.db.lock().unwrap();
            c.execute(
                "INSERT INTO archive_member_hashes VALUES(1,0,1,'old','one.stl',4,?1,?2)",
                params!["a".repeat(64), original_hash],
            )
            .unwrap();
            c.execute(
                "INSERT INTO generated_thumbnails VALUES(1,'archive-preview',x'00',0)",
                [],
            )
            .unwrap();
        }

        let reused = cached_archive_members_sync(&f.db, 1, &cancelled).unwrap();
        assert_eq!(reused[0].name, "one.stl");
        assert_eq!(
            reused[0].source_sha256.as_deref(),
            Some(original_hash.as_str())
        );
        assert_eq!(count(&f, "archive_member_hashes"), 1);
        assert_eq!(count(&f, "generated_thumbnails"), 1);

        replace_preserving_time(&f, &zip_bytes("two.stl", b"BBBB"));
        let changed = cached_archive_members_sync(&f.db, 1, &cancelled).unwrap();
        assert_eq!(changed[0].name, "two.stl");
        assert_ne!(
            changed[0].source_sha256.as_deref(),
            Some(original_hash.as_str())
        );
        assert_eq!(count(&f, "archive_member_hashes"), 0);
        assert_eq!(count(&f, "generated_thumbnails"), 0);
    }

    #[test]
    #[ignore = "requires MODELVAULT_TEST_NETWORK_ROOT to point at an authorized disposable share"]
    fn network_share_archive_index_rechecks_content_and_recovers_from_unavailable_paths() {
        let base = std::env::var_os("MODELVAULT_TEST_NETWORK_ROOT")
            .expect("set the explicitly authorized network test root");
        let sequence = FIXTURE_SEQUENCE.fetch_add(1, Ordering::Relaxed);
        let root = std::path::PathBuf::from(base).join(format!(
            "modelvault-archive-network-test-{}-{sequence}",
            std::process::id()
        ));
        let payload = vec![0x41; 32 * 1024 * 1024];
        let f = fixture_at(&zip_bytes("one.stl", &payload), root);
        drop(payload);
        index_if_changed(&f.db, 1).unwrap();
        let original = snapshot(&f.db, 1).unwrap();
        {
            let c = f.db.lock().unwrap();
            c.execute(
                "INSERT INTO archive_member_hashes VALUES(1,0,1,'old','one.stl',33554432,?1,?2)",
                params!["a".repeat(64), original.sha256],
            )
            .unwrap();
            c.execute(
                "INSERT INTO generated_thumbnails VALUES(1,'old',x'00',0)",
                [],
            )
            .unwrap();
        }

        let replacement = vec![0x42; 32 * 1024 * 1024];
        let replacement_archive = zip_bytes("two.stl", &replacement);
        let replacement_start = std::time::Instant::now();
        replace_preserving_time(&f, &replacement_archive);
        let replacement_elapsed = replacement_start.elapsed();
        let reindex_start = std::time::Instant::now();
        index_if_changed(&f.db, 1).unwrap();
        let reindex_elapsed = reindex_start.elapsed();
        let refreshed = snapshot(&f.db, 1).unwrap();
        assert_ne!(refreshed.sha256, original.sha256);
        assert_eq!(count(&f, "archive_member_hashes"), 0);
        assert_eq!(count(&f, "generated_thumbnails"), 0);
        let member: String =
            f.db.lock()
                .unwrap()
                .query_row("SELECT name FROM archive_members", [], |row| row.get(0))
                .unwrap();
        assert_eq!(member, "two.stl");

        let reuse_start = std::time::Instant::now();
        index_if_changed(&f.db, 1).unwrap();
        let cache_reuse_elapsed = reuse_start.elapsed();
        eprintln!(
            "32 MiB mapped-share replacement write took {:?}; changed archive reindex took {:?}; unchanged archive verification and cache reuse took {:?}",
            replacement_elapsed, reindex_elapsed, cache_reuse_elapsed
        );

        let unavailable = f.root.join("models-offline.zip");
        fs::rename(&f.path, &unavailable).unwrap();
        assert!(snapshot(&f.db, 1).is_err());
        fs::rename(&unavailable, &f.path).unwrap();
        index_if_changed(&f.db, 1).unwrap();

        let interrupted_root = f.root.join("interrupted");
        let interrupted = fixture_at(&zip_bytes("pending.stl", b"pending"), interrupted_root);
        let cancelled = std::sync::atomic::AtomicBool::new(true);
        assert!(index_if_changed_cancellable(&interrupted.db, 1, &cancelled).is_err());
        assert_eq!(count(&interrupted, "archive_index_state"), 0);
        drop(interrupted);
    }

    #[test]
    fn offline_reconnect_rechecks_content_and_invalidates_archive_caches() {
        let f = fixture(&zip_bytes("one.stl", b"AAAA"));
        index_if_changed(&f.db, 1).unwrap();
        let original = snapshot(&f.db, 1).unwrap();
        let original_modified = fs::metadata(&f.path).unwrap().modified().unwrap();
        {
            let c = f.db.lock().unwrap();
            c.execute(
                "INSERT INTO archive_member_hashes VALUES(1,0,1,'old','one.stl',4,?1,?2)",
                params!["a".repeat(64), original.sha256],
            )
            .unwrap();
            c.execute(
                "INSERT INTO generated_thumbnails VALUES(1,'old',x'00',0)",
                [],
            )
            .unwrap();
            c.execute("INSERT INTO thumbnail_failures(location_id,cache_key,error,retry_at) VALUES(1,'old','failed',0)", []).unwrap();
        }

        let unavailable = f.root.join("models-offline.zip");
        fs::rename(&f.path, &unavailable).unwrap();
        assert!(index_if_changed(&f.db, 1).is_err());
        assert_eq!(count(&f, "archive_index_state"), 1);
        assert_eq!(count(&f, "archive_members"), 1);
        assert_eq!(count(&f, "archive_member_hashes"), 1);
        assert_eq!(count(&f, "generated_thumbnails"), 1);
        assert_eq!(count(&f, "thumbnail_failures"), 1);

        let replacement = zip_bytes("two.stl", b"BBBB");
        assert_eq!(replacement.len() as i64, original.size.unwrap());
        fs::write(&f.path, &replacement).unwrap();
        fs::OpenOptions::new()
            .write(true)
            .open(&f.path)
            .unwrap()
            .set_times(fs::FileTimes::new().set_modified(original_modified))
            .unwrap();
        assert_eq!(
            fs::metadata(&f.path).unwrap().modified().unwrap(),
            original_modified
        );

        index_if_changed(&f.db, 1).unwrap();
        assert_ne!(snapshot(&f.db, 1).unwrap().sha256, original.sha256);
        assert_eq!(count(&f, "archive_member_hashes"), 0);
        assert_eq!(count(&f, "generated_thumbnails"), 0);
        assert_eq!(count(&f, "thumbnail_failures"), 0);
        let name: String =
            f.db.lock()
                .unwrap()
                .query_row("SELECT name FROM archive_members", [], |r| r.get(0))
                .unwrap();
        assert_eq!(name, "two.stl");
    }
    #[test]
    fn interrupted_or_unavailable_archive_never_publishes_partial_index() {
        let f = fixture(&zip_bytes("one.stl", b"AAAA"));
        let original = snapshot(&f.db, 1).unwrap();
        replace_preserving_time(&f, &zip_bytes("two.stl", b"BBBB"));
        assert!(index_snapshot(&f.db, 1, &original).is_err());
        assert_eq!(count(&f, "archive_index_state"), 0);
        assert_eq!(count(&f, "archive_members"), 0);
        fs::rename(&f.path, f.root.join("offline.zip")).unwrap();
        assert!(index_if_changed(&f.db, 1).is_err());
        assert_eq!(count(&f, "archive_index_state"), 0);
    }

    #[test]
    fn malformed_or_truncated_archive_never_publishes_cache() {
        let complete = zip_bytes("model.stl", b"mesh payload");
        let malformed = vec![0x4d, 0x5a, 0x00, 0xff, 0x61];
        let truncated = complete[..complete.len() / 2].to_vec();

        for bytes in [malformed, truncated] {
            let f = fixture(&bytes);
            assert!(index_if_changed(&f.db, 1).is_err());
            assert_eq!(count(&f, "archive_index_state"), 0);
            assert_eq!(count(&f, "archive_members"), 0);
            assert_eq!(count(&f, "archive_member_hashes"), 0);
            assert_eq!(count(&f, "generated_thumbnails"), 0);
        }
    }

    #[test]
    fn archive_member_search_matches_accented_and_cyrillic_case() {
        let f = fixture(&zip_bytes("placeholder.stl", b"mesh"));
        {
            let c = f.db.lock().unwrap();
            c.execute(
                "INSERT INTO archive_members VALUES(1,0,'ÄPFEL.stl',4,1,1)",
                [],
            )
            .unwrap();
            c.execute(
                "INSERT INTO archive_members VALUES(1,1,'МОДЕЛЬ.stl',4,1,1)",
                [],
            )
            .unwrap();
            let accented = search_archive_members_query(&c, "äpfel").unwrap();
            let cyrillic = search_archive_members_query(&c, "модель").unwrap();
            assert_eq!(accented.len(), 1);
            assert_eq!(accented[0].name, "ÄPFEL.stl");
            assert_eq!(cyrillic.len(), 1);
            assert_eq!(cyrillic[0].name, "МОДЕЛЬ.stl");
        }
    }
    #[test]
    fn cancelled_hash_or_member_index_never_publishes_partial_cache() {
        let f = fixture(&zip_bytes("one.stl", b"AAAA"));
        let cancelled = std::sync::atomic::AtomicBool::new(true);
        assert!(index_if_changed_cancellable(&f.db, 1, &cancelled).is_err());
        assert_eq!(count(&f, "archive_index_state"), 0);
        assert_eq!(count(&f, "archive_members"), 0);

        let snapshot = snapshot(&f.db, 1).unwrap();
        assert!(index_snapshot_cancellable(&f.db, 1, &snapshot, Some(&cancelled)).is_err());
        assert_eq!(count(&f, "archive_index_state"), 0);
        assert_eq!(count(&f, "archive_members"), 0);
    }

    #[test]
    fn cancelled_request_preserves_the_previous_archive_index() {
        let f = fixture(&zip_bytes("one.stl", b"AAAA"));
        index_if_changed(&f.db, 1).unwrap();
        let original_hash = snapshot(&f.db, 1).unwrap().sha256;
        replace_preserving_time(&f, &zip_bytes("two.stl", b"BBBB"));

        let jobs = ArchiveIndexState::default();
        let request_id = "archive-index-cancel-test-001";
        let (cancelled, guard) = jobs.begin(request_id).unwrap();
        assert!(jobs.cancel(request_id).unwrap());
        assert!(index_if_changed_cancellable(&f.db, 1, &cancelled.cancelled).is_err());
        drop(guard);

        let stored_hash: String =
            f.db.lock()
                .unwrap()
                .query_row(
                    "SELECT source_sha256 FROM archive_index_state WHERE asset_id=1",
                    [],
                    |row| row.get(0),
                )
                .unwrap();
        let stored_member: String =
            f.db.lock()
                .unwrap()
                .query_row(
                    "SELECT name FROM archive_members WHERE archive_id=1",
                    [],
                    |row| row.get(0),
                )
                .unwrap();
        assert_eq!(stored_hash, original_hash);
        assert_eq!(stored_member, "one.stl");
    }
    #[cfg(windows)]
    #[test]
    fn cancellation_terminates_external_archive_process() {
        use std::{
            process::Command,
            sync::{
                atomic::{AtomicBool, Ordering},
                Arc,
            },
            thread,
            time::{Duration, Instant},
        };

        let cancelled = Arc::new(AtomicBool::new(false));
        let signal = Arc::clone(&cancelled);
        let canceller = thread::spawn(move || {
            thread::sleep(Duration::from_millis(250));
            signal.store(true, Ordering::SeqCst);
        });
        let mut command = Command::new("powershell.exe");
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000);
        command.args([
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "Start-Sleep -Seconds 30; [Console]::Out.Write('complete')",
        ]);
        let start = Instant::now();
        let result = run_command_cancellable(&mut command, 1024, Some(&cancelled));
        canceller.join().unwrap();
        assert_eq!(result.unwrap_err(), "External archive operation cancelled");
        assert!(start.elapsed() < Duration::from_secs(5));
    }
    #[test]
    fn large_archive_is_streamed_and_unchanged_index_is_reused() {
        let data = vec![0x5a; 32 * 1024 * 1024];
        let f = fixture(&zip_bytes("large.stl", &data));
        drop(data);
        index_if_changed(&f.db, 1).unwrap();
        f.db.lock().unwrap().execute_batch(
            "CREATE TRIGGER forbid_reindex BEFORE INSERT ON archive_members BEGIN SELECT RAISE(FAIL,'unexpected reindex'); END;"
        ).unwrap();
        let start = std::time::Instant::now();
        index_if_changed(&f.db, 1).unwrap();
        eprintln!("32 MiB archive verification took {:?}", start.elapsed());
        assert_eq!(count(&f, "archive_members"), 1);
    }
    #[test]
    fn traversal_entries_are_never_marked_safe() {
        let f = fixture(&zip_bytes("../escape.stl", b"mesh"));
        let entries = index_sync(&f.db, 1).unwrap();
        assert_eq!(entries.len(), 1);
        assert!(!entries[0].safe);
    }
    #[test]
    fn excessive_entry_count_is_rejected_without_publishing() {
        let mut zip = zip::ZipWriter::new(Cursor::new(Vec::new()));
        for index in 0..10001 {
            zip.start_file(
                format!("{index}.stl"),
                zip::write::SimpleFileOptions::default(),
            )
            .unwrap();
        }
        let f = fixture(&zip.finish().unwrap().into_inner());
        assert!(index_sync(&f.db, 1).is_err());
        assert_eq!(count(&f, "archive_index_state"), 0);
        assert_eq!(count(&f, "archive_members"), 0);
    }
}
