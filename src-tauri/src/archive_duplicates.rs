use super::{db_err, Database};
use rusqlite::params;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, HashMap},
    io::Read,
    path::Path,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
};
use tauri::{AppHandle, Emitter, Manager, State};

pub(crate) struct ArchiveDuplicateHashState {
    jobs: Arc<Mutex<HashMap<String, Arc<AtomicBool>>>>,
    slots: Arc<tokio::sync::Semaphore>,
}

const MAX_ARCHIVE_DUPLICATE_HASH_WORKERS: usize = 2;

impl Default for ArchiveDuplicateHashState {
    fn default() -> Self {
        Self {
            jobs: Arc::default(),
            slots: Arc::new(tokio::sync::Semaphore::new(
                MAX_ARCHIVE_DUPLICATE_HASH_WORKERS,
            )),
        }
    }
}

struct ArchiveDuplicateHashGuard {
    jobs: Arc<Mutex<HashMap<String, Arc<AtomicBool>>>>,
    request_id: String,
    cancelled: Arc<AtomicBool>,
}

impl Drop for ArchiveDuplicateHashGuard {
    fn drop(&mut self) {
        if let Ok(mut jobs) = self.jobs.lock() {
            if jobs
                .get(&self.request_id)
                .is_some_and(|current| Arc::ptr_eq(current, &self.cancelled))
            {
                jobs.remove(&self.request_id);
            }
        }
    }
}

impl ArchiveDuplicateHashState {
    fn validate_request_id(request_id: &str) -> Result<(), String> {
        if !(16..=128).contains(&request_id.len())
            || !request_id
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-')
        {
            return Err("Invalid archive duplicate hashing request ID".into());
        }
        Ok(())
    }

    fn begin(
        &self,
        request_id: &str,
    ) -> Result<(Arc<AtomicBool>, ArchiveDuplicateHashGuard), String> {
        Self::validate_request_id(request_id)?;
        let cancelled = Arc::new(AtomicBool::new(false));
        let mut jobs = self.jobs.lock().map_err(db_err)?;
        if jobs.contains_key(request_id) {
            return Err("Archive duplicate hashing request ID is already active".into());
        }
        jobs.insert(request_id.to_owned(), Arc::clone(&cancelled));
        let guard = ArchiveDuplicateHashGuard {
            jobs: Arc::clone(&self.jobs),
            request_id: request_id.to_owned(),
            cancelled: Arc::clone(&cancelled),
        };
        Ok((cancelled, guard))
    }

    fn cancel(&self, request_id: &str) -> Result<bool, String> {
        Self::validate_request_id(request_id)?;
        let job = self.jobs.lock().map_err(db_err)?.get(request_id).cloned();
        if let Some(cancelled) = job {
            cancelled.store(true, Ordering::SeqCst);
            Ok(true)
        } else {
            Ok(false)
        }
    }

    async fn acquire_slot(
        &self,
        cancelled: &AtomicBool,
    ) -> Result<tokio::sync::OwnedSemaphorePermit, String> {
        use std::time::Duration;

        let acquire = Arc::clone(&self.slots).acquire_owned();
        tokio::pin!(acquire);
        loop {
            if cancelled.load(Ordering::SeqCst) {
                return Err("Archive duplicate hashing cancelled".into());
            }
            match tokio::time::timeout(Duration::from_millis(50), &mut acquire).await {
                Ok(Ok(permit)) => {
                    if cancelled.load(Ordering::SeqCst) {
                        return Err("Archive duplicate hashing cancelled".into());
                    }
                    return Ok(permit);
                }
                Ok(Err(_)) => return Err("Archive duplicate hashing is unavailable".into()),
                Err(_) => {}
            }
        }
    }
}

#[derive(Serialize)]
pub struct ArchiveReport {
    hashed: usize,
    skipped: usize,
    errors: Vec<String>,
    next_after: Option<i64>,
}

#[derive(Clone, Serialize)]
pub struct ArchiveDuplicateProgress {
    request_id: String,
    completed_members: usize,
    current_member: String,
    member_bytes: u64,
    member_size: u64,
    member_complete: bool,
}

#[tauri::command]
pub async fn hash_archive_members(
    after: i64,
    request_id: String,
    app: AppHandle,
    jobs: State<'_, ArchiveDuplicateHashState>,
) -> Result<ArchiveReport, String> {
    let (cancelled, guard) = jobs.begin(&request_id)?;
    let permit = jobs.acquire_slot(&cancelled).await?;
    tauri::async_runtime::spawn_blocking(move || {
        let _guard = guard;
        let _permit = permit;
        let db = app.state::<Database>();
        let row: Option<(i64, i64)> = {
            use rusqlite::OptionalExtension;
            let c = db.0.lock().map_err(db_err)?;
            c.query_row("SELECT f.id,f.asset_id FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.id>?1 AND f.available=1 AND s.enabled=1 AND f.format IN ('zip','7z','rar') ORDER BY f.id LIMIT 1", [after], |r| Ok((r.get(0)?,r.get(1)?))).optional().map_err(db_err)?
        };
        let mut report = ArchiveReport { hashed: 0, skipped: 0, errors: vec![], next_after: row.map(|r| r.0) };
        if let Some((location_id, asset_id)) = row {
            let progress_app = app.clone();
            let progress_request_id = request_id.clone();
            let result = hash_archive(
                &db.0,
                asset_id,
                location_id,
                &mut report,
                &cancelled,
                &progress_request_id,
                |progress| {
                    let _ = progress_app.emit("archive-duplicate-progress", &progress);
                },
            );
            if let Err(error) = result {
                if cancelled.load(Ordering::SeqCst) {
                    return Err("Archive duplicate hashing cancelled".into());
                }
                report.errors.push(error);
            }
        }
        Ok(report)
    }).await.map_err(db_err)?
}

#[tauri::command]
pub fn cancel_archive_member_hashes(
    request_id: String,
    jobs: State<'_, ArchiveDuplicateHashState>,
) -> Result<bool, String> {
    jobs.cancel(&request_id)
}

fn hash_archive(
    db: &std::sync::Mutex<rusqlite::Connection>,
    asset_id: i64,
    location_id: i64,
    report: &mut ArchiveReport,
    cancelled: &AtomicBool,
    request_id: &str,
    mut progress: impl FnMut(ArchiveDuplicateProgress),
) -> Result<(), String> {
    check_hash_cancelled(cancelled)?;
    let snapshot = super::archive_catalog::snapshot_cancellable(db, asset_id, Some(cancelled))?;
    if snapshot.location_id != location_id {
        return Err("Archive has multiple locations; use its primary location".into());
    }
    super::archive_catalog::ensure_snapshot_cancellable(db, asset_id, &snapshot, Some(cancelled))?;
    let existing = {
        let c = db.lock().map_err(db_err)?;
        let mut s = c.prepare("SELECT entry_index FROM archive_member_hashes WHERE location_id=?1 AND archive_sha256=?2").map_err(db_err)?;
        let rows = s
            .query_map(params![location_id, snapshot.sha256], |r| {
                r.get::<_, i64>(0)
            })
            .map_err(db_err)?;
        rows.collect::<Result<std::collections::HashSet<_>, _>>()
            .map_err(db_err)?
    };
    let eligible = |name: &str| {
        Path::new(name)
            .extension()
            .and_then(|v| v.to_str())
            .is_some_and(|e| {
                matches!(
                    e.to_ascii_lowercase().as_str(),
                    "stl"
                        | "obj"
                        | "ply"
                        | "off"
                        | "3mf"
                        | "amf"
                        | "step"
                        | "stp"
                        | "iges"
                        | "igs"
                        | "glb"
                        | "gltf"
                        | "fbx"
                )
            })
    };
    let mut pending = Vec::new();
    let mut budget = 0u64;
    const MEMBER_LIMIT: u64 = 64 * 1024 * 1024;
    const PASS_LIMIT: u64 = 256 * 1024 * 1024;
    if snapshot.format == "zip" {
        check_hash_cancelled(cancelled)?;
        let mut archive =
            zip::ZipArchive::new(std::fs::File::open(&snapshot.path).map_err(db_err)?)
                .map_err(db_err)?;
        if archive.len() > 10000 {
            return Err("Archive entry limit exceeded".into());
        }
        for index in 0..archive.len() {
            check_hash_cancelled(cancelled)?;
            let mut entry = archive.by_index(index).map_err(db_err)?;
            let name = entry.name().map_err(db_err)?.into_owned();
            let size = entry.size();
            if entry.is_dir()
                || !eligible(&name)
                || entry.enclosed_name().is_none()
                || entry
                    .unix_mode()
                    .is_some_and(|m| m & 0o170000 != 0 && m & 0o170000 != 0o100000)
                || size > MEMBER_LIMIT
            {
                continue;
            }
            if existing.contains(&(index as i64)) {
                report.skipped += 1;
                continue;
            }
            if budget + size > PASS_LIMIT {
                break;
            }
            budget += size;
            let completed_members = pending.len();
            let request_id = request_id.to_owned();
            let member_name = name.clone();
            let mut last_update = std::time::Instant::now();
            let mut last_reported_bytes = 0u64;
            let mut on_bytes = |member_bytes: u64| {
                if member_bytes == 0
                    || member_bytes >= size
                    || member_bytes.saturating_sub(last_reported_bytes) >= 4 * 1024 * 1024
                    || last_update.elapsed() >= std::time::Duration::from_millis(100)
                {
                    progress(ArchiveDuplicateProgress {
                        request_id: request_id.clone(),
                        completed_members,
                        current_member: member_name.clone(),
                        member_bytes,
                        member_size: size,
                        member_complete: false,
                    });
                    last_update = std::time::Instant::now();
                    last_reported_bytes = member_bytes;
                }
            };
            let hash =
                hash_member_stream(&mut entry, size, MEMBER_LIMIT, cancelled, &mut on_bytes)?;
            drop(on_bytes);
            let verified_name = name.clone();
            pending.push((index as i64, name, size, hash));
            progress(ArchiveDuplicateProgress {
                request_id: request_id.to_owned(),
                completed_members: pending.len().saturating_sub(1),
                current_member: verified_name,
                member_bytes: size,
                member_size: size,
                member_complete: true,
            });
        }
    } else {
        let members =
            super::archive_catalog::list_external_cancellable(&snapshot.path, Some(cancelled))?;
        for member in &members {
            check_hash_cancelled(cancelled)?;
            if !member.safe
                || !member.model
                || !eligible(&member.name)
                || member.size > MEMBER_LIMIT
                || members
                    .iter()
                    .filter(|m| m.name.eq_ignore_ascii_case(&member.name))
                    .count()
                    != 1
            {
                continue;
            }
            if existing.contains(&(member.index as i64)) {
                report.skipped += 1;
                continue;
            }
            if budget + member.size > PASS_LIMIT {
                break;
            }
            budget += member.size;
            progress(ArchiveDuplicateProgress {
                request_id: request_id.to_owned(),
                completed_members: pending.len(),
                current_member: member.name.clone(),
                member_bytes: 0,
                member_size: member.size,
                member_complete: false,
            });
            let bytes = super::archive_catalog::run_external_cancellable(
                &[
                    "x",
                    "-so",
                    "-spd",
                    "-y",
                    "-pMODELVAULT_NO_PASSWORD",
                    "--",
                    &snapshot.path,
                    &member.name,
                ],
                MEMBER_LIMIT as usize,
                Some(cancelled),
            )?;
            if bytes.len() as u64 != member.size {
                return Err("Archive member size mismatch".into());
            }
            pending.push((
                member.index as i64,
                member.name.clone(),
                member.size,
                format!("{:x}", Sha256::digest(&bytes)),
            ));
            progress(ArchiveDuplicateProgress {
                request_id: request_id.to_owned(),
                completed_members: pending.len().saturating_sub(1),
                current_member: member.name.clone(),
                member_bytes: member.size,
                member_size: member.size,
                member_complete: true,
            });
        }
    }
    // Publish a bounded batch only after the complete source has been reverified.
    super::archive_catalog::verify_snapshot_cancellable(&snapshot, Some(cancelled))?;
    publish_member_hashes(
        db,
        ArchiveHashPublication {
            location_id,
            path: &snapshot.path,
            archive_size: snapshot.size,
            archive_modified: snapshot.modified.as_deref(),
            archive_sha256: &snapshot.sha256,
            pending: &pending,
            cancelled,
        },
        || {},
    )?;
    report.hashed += pending.len();
    Ok(())
}

struct ArchiveHashPublication<'a> {
    location_id: i64,
    path: &'a str,
    archive_size: Option<i64>,
    archive_modified: Option<&'a str>,
    archive_sha256: &'a str,
    pending: &'a [(i64, String, u64, String)],
    cancelled: &'a AtomicBool,
}

fn publish_member_hashes(
    db: &std::sync::Mutex<rusqlite::Connection>,
    publication: ArchiveHashPublication<'_>,
    before_commit: impl FnOnce(),
) -> Result<(), String> {
    check_hash_cancelled(publication.cancelled)?;
    let mut c = db.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let current: bool = tx.query_row("SELECT EXISTS(SELECT 1 FROM file_locations f JOIN archive_index_state s ON s.asset_id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE f.id=?1 AND f.path=?2 AND f.available=1 AND src.enabled=1 AND s.source_sha256=?3)",params![publication.location_id,publication.path,publication.archive_sha256],|r|r.get(0)).map_err(db_err)?;
    if !current {
        return Err("Archive catalog changed during hashing".into());
    }
    for (index, name, size, hash) in publication.pending {
        check_hash_cancelled(publication.cancelled)?;
        tx.execute("INSERT OR REPLACE INTO archive_member_hashes(location_id,entry_index,archive_size,archive_modified,name,size_bytes,sha256,archive_sha256) VALUES(?1,?2,?3,?4,?5,?6,?7,?8)",params![publication.location_id,index,publication.archive_size,publication.archive_modified,name,*size as i64,hash,publication.archive_sha256]).map_err(db_err)?;
    }
    before_commit();
    check_hash_cancelled(publication.cancelled)?;
    tx.commit().map_err(db_err)?;
    Ok(())
}

fn check_hash_cancelled(cancelled: &AtomicBool) -> Result<(), String> {
    if cancelled.load(Ordering::SeqCst) {
        Err("Archive duplicate hashing cancelled".into())
    } else {
        Ok(())
    }
}

fn hash_member_stream(
    reader: &mut impl Read,
    expected_size: u64,
    maximum_size: u64,
    cancelled: &AtomicBool,
    mut on_bytes: impl FnMut(u64),
) -> Result<String, String> {
    let mut hasher = Sha256::new();
    let mut buffer = [0u8; 64 * 1024];
    let mut total = 0u64;
    on_bytes(0);
    loop {
        check_hash_cancelled(cancelled)?;
        let read = reader.read(&mut buffer).map_err(db_err)?;
        if read == 0 {
            break;
        }
        total = total
            .checked_add(read as u64)
            .ok_or("Archive member size overflow")?;
        if total > maximum_size {
            return Err("Archive member size limit exceeded".into());
        }
        hasher.update(&buffer[..read]);
        on_bytes(total);
    }
    check_hash_cancelled(cancelled)?;
    if total != expected_size {
        return Err("Archive member size mismatch".into());
    }
    Ok(format!("{:x}", hasher.finalize()))
}
#[derive(Serialize)]
pub struct ArchiveMatch {
    archive_path: String,
    member: String,
    other_path: String,
    other_member: Option<String>,
    sha256: String,
    size_bytes: i64,
}
#[tauri::command]
pub async fn archive_duplicate_matches(app: AppHandle) -> Result<Vec<ArchiveMatch>, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let db = app.state::<Database>();
        let assets = {
            let c = db.0.lock().map_err(db_err)?;
            let mut s = c.prepare("SELECT DISTINCT f.asset_id FROM archive_member_hashes h JOIN file_locations f ON f.id=h.location_id JOIN sources src ON src.id=f.source_id WHERE f.available=1 AND src.enabled=1").map_err(db_err)?;
            let rows = s.query_map([], |r| r.get::<_,i64>(0)).map_err(db_err)?;
            rows.collect::<Result<Vec<_>,_>>().map_err(db_err)?
        };
        let mut verified = std::collections::HashSet::new();
        for id in assets {
            if let Ok(snapshot) = super::archive_catalog::snapshot(&db.0, id) {
                if super::archive_catalog::ensure_snapshot(&db.0,id,&snapshot).is_ok() {
                    verified.insert(snapshot.path);
                }
            }
        }
        let c = db.0.lock().map_err(db_err)?;
        let mut s=c.prepare("WITH valid AS (SELECT h.*,f.path FROM archive_member_hashes h JOIN file_locations f ON f.id=h.location_id JOIN archive_index_state i ON i.asset_id=f.asset_id AND i.source_sha256=h.archive_sha256 JOIN sources s ON s.id=f.source_id WHERE f.available=1 AND s.enabled=1 AND h.archive_size=f.size_bytes AND h.archive_modified=f.modified_at) SELECT h.path,h.name,f.path,NULL,h.sha256,h.size_bytes FROM valid h JOIN file_locations f ON f.sha256=h.sha256 AND f.size_bytes=h.size_bytes JOIN sources s ON s.id=f.source_id WHERE f.available=1 AND s.enabled=1 UNION ALL SELECT a.path,a.name,b.path,b.name,a.sha256,a.size_bytes FROM valid a JOIN valid b ON a.sha256=b.sha256 AND a.size_bytes=b.size_bytes AND (a.location_id<b.location_id OR (a.location_id=b.location_id AND a.entry_index<b.entry_index)) LIMIT 1000").map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(ArchiveMatch {
                archive_path: r.get(0)?,
                member: r.get(1)?,
                other_path: r.get(2)?,
                other_member: r.get(3)?,
                sha256: r.get(4)?,
                size_bytes: r.get(5)?,
            })
        })
        .map_err(db_err)?;
        let rows = rows.collect::<Result<Vec<_>, _>>().map_err(db_err)?;
        Ok(rows.into_iter().filter(|r| verified.contains(&r.archive_path) &&
            (r.other_member.is_none() || verified.contains(&r.other_path))).collect())
    }).await.map_err(db_err)?
}
#[derive(Serialize)]
pub struct FolderReport {
    left_total: usize,
    right_total: usize,
    left_hashed: usize,
    right_hashed: usize,
    matching: usize,
    identical_indexed_models: bool,
}

const FOLDER_HASH_QUERY: &str = "SELECT f.sha256 FROM file_locations f JOIN sources src ON src.id=f.source_id WHERE f.available=1 AND src.enabled=1 AND f.format IN ('stl','obj','ply','off','3mf','amf','step','stp','iges','igs','glb','gltf','fbx') AND substr(unicode_lower(replace(f.path,char(92),'/')),1,length(?1))=?1 LIMIT 100001";

fn normalize_folder(s: &str) -> String {
    let path = s.trim().replace('\\', "/");
    let path = path.trim_end_matches('/');
    format!("{}/", crate::organization::normalize_search_text(path))
}

#[tauri::command]
pub fn compare_model_folders(
    left: String,
    right: String,
    db: State<'_, Database>,
) -> Result<FolderReport, String> {
    if left.trim().is_empty() || right.trim().is_empty() {
        return Err("Enter two indexed folder paths".into());
    }
    let (left, right) = (normalize_folder(&left), normalize_folder(&right));
    if left == right || left.starts_with(&right) || right.starts_with(&left) {
        return Err("Choose distinct non-overlapping folders".into());
    }
    let c = db.0.lock().map_err(db_err)?;
    let read = |prefix: &str| -> Result<(usize, usize, BTreeMap<String, usize>), String> {
        let mut s = c.prepare(FOLDER_HASH_QUERY).map_err(db_err)?;
        let mut total = 0;
        let mut hashed = 0;
        let mut counts = BTreeMap::new();
        let rows = s
            .query_map([prefix], |r| r.get::<_, Option<String>>(0))
            .map_err(db_err)?;
        for row in rows {
            total += 1;
            if total > 100000 {
                return Err("Folder comparison limit exceeded".into());
            }
            if let Some(hash) = row.map_err(db_err)? {
                hashed += 1;
                *counts.entry(hash).or_insert(0usize) += 1
            }
        }
        Ok((total, hashed, counts))
    };
    let (lt, lh, l) = read(&left)?;
    let (rt, rh, r) = read(&right)?;
    let matching = l
        .iter()
        .map(|(h, n)| (*n).min(*r.get(h).unwrap_or(&0)))
        .sum::<usize>();
    Ok(FolderReport {
        left_total: lt,
        right_total: rt,
        left_hashed: lh,
        right_hashed: rh,
        matching,
        identical_indexed_models: lt > 0 && lt == rt && lh == lt && rh == rt && matching == lt,
    })
}

#[cfg(test)]
mod archive_duplicate_cancellation_tests {
    use super::*;
    use std::{io, sync::atomic::AtomicU64};

    static FIXTURE_SEQUENCE: AtomicU64 = AtomicU64::new(0);

    struct ArchiveFixtureDirectory(std::path::PathBuf);

    impl ArchiveFixtureDirectory {
        fn new() -> Self {
            let sequence = FIXTURE_SEQUENCE.fetch_add(1, Ordering::SeqCst);
            let path = std::env::temp_dir().join(format!(
                "model-vault-archive-hash-cancel-{}-{sequence}",
                std::process::id()
            ));
            std::fs::create_dir_all(&path).unwrap();
            Self(path)
        }
    }

    impl Drop for ArchiveFixtureDirectory {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.0);
        }
    }

    struct CancelAfterRead<'a> {
        cancelled: &'a AtomicBool,
        sent: bool,
    }

    impl Read for CancelAfterRead<'_> {
        fn read(&mut self, buffer: &mut [u8]) -> io::Result<usize> {
            if self.sent {
                return Ok(0);
            }
            self.sent = true;
            let count = buffer.len().min(32 * 1024);
            buffer[..count].fill(0x5a);
            self.cancelled.store(true, Ordering::SeqCst);
            Ok(count)
        }
    }

    #[test]
    fn streamed_member_hash_stops_after_cancellation_during_a_read() {
        let cancelled = AtomicBool::new(false);
        let mut reader = CancelAfterRead {
            cancelled: &cancelled,
            sent: false,
        };

        let error =
            hash_member_stream(&mut reader, 64 * 1024, 64 * 1024, &cancelled, |_| {}).unwrap_err();
        assert_eq!(error, "Archive duplicate hashing cancelled");
        assert!(cancelled.load(Ordering::SeqCst));
    }

    #[test]
    fn member_hash_requires_the_declared_size_and_enforces_the_limit() {
        let cancelled = AtomicBool::new(false);
        let mut reader = io::Cursor::new(b"mesh bytes");
        assert_eq!(
            hash_member_stream(&mut reader, 10, 10, &cancelled, |_| {}).unwrap(),
            format!("{:x}", Sha256::digest(b"mesh bytes"))
        );

        let mut short = io::Cursor::new(b"mesh");
        assert_eq!(
            hash_member_stream(&mut short, 5, 10, &cancelled, |_| {}).unwrap_err(),
            "Archive member size mismatch"
        );
        let mut oversized = io::Cursor::new(b"mesh bytes");
        assert_eq!(
            hash_member_stream(&mut oversized, 10, 4, &cancelled, |_| {}).unwrap_err(),
            "Archive member size limit exceeded"
        );
    }

    #[test]
    fn archive_hash_cancellation_is_request_scoped_and_cleans_up() {
        let state = ArchiveDuplicateHashState::default();
        let request_id = "archive-member-hash-test-001";
        let (cancelled, guard) = state.begin(request_id).unwrap();

        assert!(state.begin(request_id).is_err());
        assert!(state.cancel(request_id).unwrap());
        assert!(cancelled.load(Ordering::SeqCst));
        drop(guard);

        assert!(!state.cancel(request_id).unwrap());
        assert!(state.begin(request_id).is_ok());
        assert!(state.begin("bad/id").is_err());
        assert!(state.cancel("bad/id").is_err());
    }

    #[test]
    fn archive_duplicate_worker_slots_are_bounded() {
        let state = ArchiveDuplicateHashState::default();
        let first = Arc::clone(&state.slots).try_acquire_owned().unwrap();
        let second = Arc::clone(&state.slots).try_acquire_owned().unwrap();
        assert!(Arc::clone(&state.slots).try_acquire_owned().is_err());

        drop(first);
        assert!(Arc::clone(&state.slots).try_acquire_owned().is_ok());
        drop(second);
    }

    #[test]
    fn cancelling_a_queued_duplicate_hash_releases_its_registration() {
        use std::{thread, time::Duration};

        let state = ArchiveDuplicateHashState::default();
        let first = Arc::clone(&state.slots).try_acquire_owned().unwrap();
        let second = Arc::clone(&state.slots).try_acquire_owned().unwrap();
        let request_id = "archive-member-hash-waiter-001";
        let (cancelled, guard) = state.begin(request_id).unwrap();

        thread::scope(|scope| {
            scope.spawn(|| {
                thread::sleep(Duration::from_millis(20));
                assert!(state.cancel(request_id).unwrap());
            });
            let result = tauri::async_runtime::block_on(state.acquire_slot(&cancelled));
            assert!(result.is_err());
        });

        drop((first, second, guard));
        assert!(!state.cancel(request_id).unwrap());
        assert!(Arc::clone(&state.slots).try_acquire_owned().is_ok());
    }

    #[test]
    fn cancellation_at_hash_publication_rolls_back_the_entire_batch() {
        let connection = rusqlite::Connection::open_in_memory().unwrap();
        connection.execute_batch(
            "CREATE TABLE sources(id INTEGER PRIMARY KEY,enabled INTEGER NOT NULL);
             CREATE TABLE file_locations(id INTEGER PRIMARY KEY,asset_id INTEGER,source_id INTEGER,path TEXT,available INTEGER);
             CREATE TABLE archive_index_state(asset_id INTEGER,source_sha256 TEXT);
             CREATE TABLE archive_member_hashes(location_id INTEGER,entry_index INTEGER,archive_size INTEGER,archive_modified TEXT,name TEXT,size_bytes INTEGER,sha256 TEXT,archive_sha256 TEXT,PRIMARY KEY(location_id,entry_index));
             INSERT INTO sources VALUES(1,1);
             INSERT INTO file_locations VALUES(4,9,1,'synthetic.zip',1);
             INSERT INTO archive_index_state VALUES(9,'current-archive-hash');
             INSERT INTO archive_member_hashes VALUES(4,0,50,'stamp','existing.stl',5,'old-member-hash','current-archive-hash');",
        ).unwrap();
        let db = Mutex::new(connection);
        let cancelled = AtomicBool::new(false);
        let pending = vec![
            (1, "new-one.stl".to_owned(), 3, "first-hash".to_owned()),
            (2, "new-two.stl".to_owned(), 3, "second-hash".to_owned()),
        ];

        let result = publish_member_hashes(
            &db,
            ArchiveHashPublication {
                location_id: 4,
                path: "synthetic.zip",
                archive_size: Some(50),
                archive_modified: Some("stamp"),
                archive_sha256: "current-archive-hash",
                pending: &pending,
                cancelled: &cancelled,
            },
            || cancelled.store(true, Ordering::SeqCst),
        );
        assert_eq!(result.unwrap_err(), "Archive duplicate hashing cancelled");

        let connection = db.lock().unwrap();
        let rows: Vec<(i64, String, String)> = connection
            .prepare(
                "SELECT entry_index,name,sha256 FROM archive_member_hashes ORDER BY entry_index",
            )
            .unwrap()
            .query_map([], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)))
            .unwrap()
            .collect::<Result<_, _>>()
            .unwrap();
        assert_eq!(
            rows,
            vec![(0, "existing.stl".into(), "old-member-hash".into())]
        );
    }

    #[test]
    fn cancellation_between_archive_members_preserves_old_hashes_without_partial_rows() {
        use std::io::{Cursor, Write};

        let fixture = ArchiveFixtureDirectory::new();
        let archive_path = fixture.0.join("synthetic.zip");
        let mut archive = zip::ZipWriter::new(Cursor::new(Vec::new()));
        let options = zip::write::SimpleFileOptions::default();
        archive.start_file("one.stl", options).unwrap();
        archive.write_all(b"first synthetic mesh").unwrap();
        archive.start_file("two.stl", options).unwrap();
        archive.write_all(b"second synthetic mesh").unwrap();
        let archive_bytes = archive.finish().unwrap().into_inner();
        std::fs::write(&archive_path, &archive_bytes).unwrap();

        let metadata = std::fs::metadata(&archive_path).unwrap();
        let size = metadata.len() as i64;
        let modified = metadata
            .modified()
            .ok()
            .map(|time| chrono::DateTime::<chrono::Utc>::from(time).to_rfc3339());
        let archive_sha256 = format!("{:x}", Sha256::digest(&archive_bytes));
        let archive_path_string = archive_path.to_string_lossy().into_owned();
        let connection = rusqlite::Connection::open_in_memory().unwrap();
        connection.execute_batch(
            "CREATE TABLE sources(id INTEGER PRIMARY KEY,enabled INTEGER NOT NULL);
             CREATE TABLE file_locations(id INTEGER PRIMARY KEY,asset_id INTEGER,source_id INTEGER,path TEXT,format TEXT,size_bytes INTEGER,modified_at TEXT,available INTEGER);
             CREATE TABLE archive_index_state(asset_id INTEGER PRIMARY KEY,size_bytes INTEGER,modified_at TEXT,source_sha256 TEXT);
             CREATE TABLE archive_member_hashes(location_id INTEGER,entry_index INTEGER,archive_size INTEGER,archive_modified TEXT,name TEXT,size_bytes INTEGER,sha256 TEXT,archive_sha256 TEXT,PRIMARY KEY(location_id,entry_index));
             INSERT INTO sources VALUES(1,1);",
        ).unwrap();
        connection
            .execute(
                "INSERT INTO file_locations VALUES(4,9,1,?1,'zip',?2,?3,1)",
                params![archive_path_string, size, modified],
            )
            .unwrap();
        connection
            .execute(
                "INSERT INTO archive_index_state VALUES(9,?1,?2,?3)",
                params![size, modified, archive_sha256],
            )
            .unwrap();
        connection
            .execute(
                "INSERT INTO archive_member_hashes VALUES(4,99,?1,?2,'preserved.stl',7,'previous-hash',?3)",
                params![size, modified, archive_sha256],
            )
            .unwrap();

        let db = Mutex::new(connection);
        let cancelled = AtomicBool::new(false);
        let mut report = ArchiveReport {
            hashed: 0,
            skipped: 0,
            errors: vec![],
            next_after: None,
        };
        let mut progress_events = Vec::new();
        let error = hash_archive(
            &db,
            9,
            4,
            &mut report,
            &cancelled,
            "archive-member-progress-test-001",
            |event| {
                if event.current_member == "one.stl" && event.member_complete {
                    cancelled.store(true, Ordering::SeqCst);
                }
                progress_events.push(event);
            },
        )
        .unwrap_err();
        assert_eq!(error, "Archive duplicate hashing cancelled");
        assert!(progress_events.iter().any(|event| {
            event.request_id == "archive-member-progress-test-001"
                && event.current_member == "one.stl"
                && event.member_bytes == event.member_size
                && event.member_complete
        }));

        let connection = db.lock().unwrap();
        let rows: Vec<(i64, String, String)> = connection
            .prepare(
                "SELECT entry_index,name,sha256 FROM archive_member_hashes ORDER BY entry_index",
            )
            .unwrap()
            .query_map([], |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)))
            .unwrap()
            .collect::<Result<_, _>>()
            .unwrap();
        assert_eq!(
            rows,
            vec![(99, "preserved.stl".into(), "previous-hash".into())]
        );
        assert_eq!(report.hashed, 0);
    }
}

#[cfg(test)]
mod folder_path_tests {
    use super::*;
    use rusqlite::Connection;

    #[test]
    fn folder_lookup_matches_unicode_case_and_respects_component_boundaries() {
        let connection = Connection::open_in_memory().unwrap();
        crate::organization::register_search_functions(&connection).unwrap();
        connection
            .execute_batch(
                "CREATE TABLE sources(id INTEGER,enabled INTEGER);
                 CREATE TABLE file_locations(source_id INTEGER,path TEXT,format TEXT,available INTEGER,sha256 TEXT);
                 INSERT INTO sources VALUES(1,1);
                 INSERT INTO file_locations VALUES(1,'C:\\LIB\\Δεδομένα\\Étage\\part.stl','stl',1,'inside');
                 INSERT INTO file_locations VALUES(1,'C:\\LIB\\Δεδομένα\\Étage2\\part.stl','stl',1,'sibling');",
            )
            .unwrap();
        let prefix = normalize_folder("C:/lib/ΔΕΔΟΜΈΝΑ/e\u{301}TAGE");
        let mut statement = connection.prepare(FOLDER_HASH_QUERY).unwrap();
        let hashes = statement
            .query_map([prefix], |row| row.get::<_, String>(0))
            .unwrap()
            .collect::<Result<Vec<_>, _>>()
            .unwrap();
        assert_eq!(hashes, vec!["inside"]);
    }
}
