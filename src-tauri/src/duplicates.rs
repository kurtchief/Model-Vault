use super::{db_err, Database};
use rusqlite::{params, Connection};
use serde::Serialize;
use std::sync::atomic::{AtomicBool, Ordering};
use tauri::{AppHandle, Emitter, Manager, Runtime, State};
const HASH_CANDIDATE_BATCH: i64 = 256;

type HashCandidate = (i64, String, Option<i64>, Option<String>);

const DUPLICATE_SIZE_SNAPSHOT: &str = "modelvault_hash_duplicate_sizes";

fn create_duplicate_size_snapshot(c: &Connection) -> Result<(), String> {
    drop_duplicate_size_snapshot(c)?;
    c.execute_batch(&format!(
        "CREATE TEMP TABLE {DUPLICATE_SIZE_SNAPSHOT}(size_bytes INTEGER PRIMARY KEY) WITHOUT ROWID"
    ))
    .map_err(db_err)?;
    if let Err(error) = c.execute(
        &format!(
            "INSERT INTO temp.{DUPLICATE_SIZE_SNAPSHOT}(size_bytes) SELECT size_bytes FROM file_locations WHERE available=1 AND source_id IS NOT NULL AND size_bytes IS NOT NULL GROUP BY size_bytes HAVING count(*)>1"
        ),
        [],
    ) {
        let _ = drop_duplicate_size_snapshot(c);
        return Err(db_err(error));
    }
    Ok(())
}

fn drop_duplicate_size_snapshot(c: &Connection) -> Result<(), String> {
    c.execute_batch(&format!(
        "DROP TABLE IF EXISTS temp.{DUPLICATE_SIZE_SNAPSHOT}"
    ))
    .map_err(db_err)
}

struct DuplicateSizeSnapshot<'a>(&'a std::sync::Mutex<Connection>);

impl Drop for DuplicateSizeSnapshot<'_> {
    fn drop(&mut self) {
        if let Ok(c) = self.0.lock() {
            let _ = drop_duplicate_size_snapshot(&c);
        }
    }
}

fn hash_candidate_ceiling(c: &Connection) -> Result<i64, String> {
    c.query_row(
        "SELECT COALESCE(max(id),0) FROM file_locations WHERE source_id IS NOT NULL",
        [],
        |row| row.get(0),
    )
    .map_err(db_err)
}

fn hash_candidate_batch(
    c: &Connection,
    after_id: i64,
    through_id: i64,
) -> Result<Vec<HashCandidate>, String> {
    let mut s = c
        .prepare("SELECT id,path,size_bytes,modified_at FROM file_locations WHERE id>?1 AND id<=?2 AND available=1 AND source_id IS NOT NULL AND sha256 IS NULL AND size_bytes IN (SELECT size_bytes FROM temp.modelvault_hash_duplicate_sizes) ORDER BY id LIMIT ?3")
        .map_err(db_err)?;
    let rows = s
        .query_map(params![after_id, through_id, HASH_CANDIDATE_BATCH], |row| {
            Ok((row.get(0)?, row.get(1)?, row.get(2)?, row.get(3)?))
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

fn hash_candidate_count(c: &Connection, through_id: i64) -> Result<i64, String> {
    c.query_row(
        "SELECT count(*) FROM file_locations WHERE id<=?1 AND available=1 AND source_id IS NOT NULL AND sha256 IS NULL AND size_bytes IN (SELECT size_bytes FROM temp.modelvault_hash_duplicate_sizes)",
        [through_id],
        |row| row.get(0),
    )
    .map_err(db_err)
}

fn persist_duplicate_hash(
    c: &Connection,
    id: i64,
    path: &str,
    size: Option<i64>,
    modified: Option<&str>,
    hash: &str,
) -> Result<(), String> {
    let updated = c
        .execute(
            "UPDATE file_locations SET sha256=?1 WHERE id=?2 AND path=?3 AND size_bytes IS ?4 AND modified_at IS ?5 AND available=1",
            params![hash, id, path, size, modified],
        )
        .map_err(db_err)?;
    if updated == 0 {
        return Err("Catalog changed during hashing".into());
    }
    Ok(())
}
#[derive(Default)]
pub struct HashState {
    running: AtomicBool,
    cancel: AtomicBool,
}
#[derive(Serialize)]
pub struct HashReport {
    hashed: usize,
    errors: Vec<String>,
    cancelled: bool,
}
#[derive(Clone, Serialize)]
struct HashProgress {
    processed: usize,
    total: usize,
    hashed: usize,
    failed: usize,
    cancelled: bool,
    complete: bool,
}

fn emit_hash_progress<R: Runtime>(app: &AppHandle<R>, progress: &HashProgress) {
    let _ = app.emit("duplicate-hash-progress", progress);
}

fn hash_file(
    path: &str,
    cancelled: &AtomicBool,
    baseline: &std::fs::Metadata,
) -> Result<String, String> {
    let path = std::path::Path::new(path);
    super::scanner::stable_hash_cancellable(path, baseline, cancelled)
}

fn hash_duplicate_candidates_with(
    db: &std::sync::Mutex<Connection>,
    through_id: i64,
    total: usize,
    cancelled: &AtomicBool,
    mut publish: impl FnMut(&HashProgress),
    mut hash: impl FnMut(&str, &AtomicBool, &std::fs::Metadata) -> Result<String, String>,
) -> Result<HashReport, String> {
    let mut report = HashReport {
        hashed: 0,
        errors: vec![],
        cancelled: false,
    };
    let mut progress = HashProgress {
        processed: 0,
        total,
        hashed: 0,
        failed: 0,
        cancelled: false,
        complete: false,
    };
    let mut last_progress = std::time::Instant::now();
    publish(&progress);
    let mut after_id = 0;
    'batches: loop {
        if cancelled.load(Ordering::SeqCst) {
            report.cancelled = true;
            break;
        }
        let rows = {
            let c = db.lock().map_err(db_err)?;
            hash_candidate_batch(&c, after_id, through_id)?
        };
        if rows.is_empty() {
            break;
        }
        for (id, path, size, modified) in rows {
            after_id = id;
            if cancelled.load(Ordering::SeqCst) {
                report.cancelled = true;
                break 'batches;
            }
            let result = (|| -> Result<(), String> {
                let before = super::file_safety::regular(std::path::Path::new(&path))?;
                let stamp = before
                    .modified()
                    .ok()
                    .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
                if Some(i64::try_from(before.len()).map_err(db_err)?) != size || stamp != modified {
                    return Err("File changed; rescan source".into());
                }
                let digest = hash(&path, cancelled, &before)?;
                let c = db.lock().map_err(db_err)?;
                persist_duplicate_hash(&c, id, &path, size, modified.as_deref(), &digest)
            })();
            match result {
                Ok(()) => {
                    report.hashed += 1;
                    progress.hashed += 1;
                    progress.processed += 1;
                }
                Err(error) => {
                    if cancelled.load(Ordering::SeqCst) {
                        report.cancelled = true;
                        break 'batches;
                    }
                    progress.failed += 1;
                    progress.processed += 1;
                    if report.errors.len() < 100 {
                        report.errors.push(format!("{path}: {error}"));
                    }
                }
            }
            if last_progress.elapsed() >= std::time::Duration::from_millis(150)
                || progress.processed == progress.total
            {
                publish(&progress);
                last_progress = std::time::Instant::now();
            }
        }
    }
    progress.cancelled = report.cancelled;
    progress.complete = true;
    publish(&progress);
    Ok(report)
}

struct Reset<'a>(&'a AtomicBool);
impl Drop for Reset<'_> {
    fn drop(&mut self) {
        self.0.store(false, Ordering::SeqCst);
    }
}
#[tauri::command]
pub async fn hash_duplicates(app: AppHandle) -> Result<HashReport, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let state = app.state::<HashState>();
        if state.running.swap(true, Ordering::SeqCst) {
            return Err("Hashing already running".into());
        }
        let _reset = Reset(&state.running);
        state.cancel.store(false, Ordering::SeqCst);
        let db = app.state::<Database>();
        let _size_snapshot = DuplicateSizeSnapshot(&db.0);
        let (through_id, total) = {
            let c = db.0.lock().map_err(db_err)?;
            let ceiling = hash_candidate_ceiling(&c)?;
            create_duplicate_size_snapshot(&c)?;
            let total = hash_candidate_count(&c, ceiling)?;
            (ceiling, usize::try_from(total).map_err(db_err)?)
        };
        hash_duplicate_candidates_with(
            &db.0,
            through_id,
            total,
            &state.cancel,
            |progress| emit_hash_progress(&app, progress),
            hash_file,
        )
    })
    .await
    .map_err(db_err)?
}
#[tauri::command]
pub fn cancel_hash(state: State<'_, HashState>) {
    state.cancel.store(true, Ordering::SeqCst);
}
#[derive(Serialize)]
pub struct Duplicate {
    hash: String,
    id: i64,
    name: String,
    path: String,
    size_bytes: i64,
    location_id: i64,
}
#[tauri::command]
pub fn duplicate_groups(db: State<'_, Database>) -> Result<Vec<Duplicate>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT f.sha256,a.id,a.display_name,f.path,f.size_bytes,f.id FROM file_locations f JOIN assets a ON a.id=f.asset_id WHERE f.available=1 AND f.source_id IS NOT NULL AND f.sha256 IN (SELECT sha256 FROM file_locations WHERE available=1 AND source_id IS NOT NULL AND sha256 IS NOT NULL GROUP BY sha256 HAVING count(*)>1) ORDER BY f.sha256,f.path").map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(Duplicate {
                hash: r.get(0)?,
                id: r.get(1)?,
                name: r.get(2)?,
                path: r.get(3)?,
                size_bytes: r.get(4)?,
                location_id: r.get(5)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[cfg(test)]
mod tests {
    use super::*;
    use sha2::{Digest, Sha256};

    struct RemoveDirectoryOnDrop(std::path::PathBuf);

    impl Drop for RemoveDirectoryOnDrop {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.0);
        }
    }

    fn candidate_database() -> Connection {
        let db = Connection::open_in_memory().unwrap();
        db.execute_batch(
            "CREATE TABLE file_locations (
                id INTEGER PRIMARY KEY,
                path TEXT NOT NULL,
                size_bytes INTEGER,
                modified_at TEXT,
                available INTEGER NOT NULL,
                source_id INTEGER,
                sha256 TEXT
            )",
        )
        .unwrap();
        db
    }

    fn run_benchmark_hash_worker(
        db: &std::sync::Mutex<Connection>,
    ) -> (std::time::Duration, HashReport, HashProgress) {
        let (through_id, total) = {
            let c = db.lock().unwrap();
            let through_id = hash_candidate_ceiling(&c).unwrap();
            create_duplicate_size_snapshot(&c).unwrap();
            let total = usize::try_from(hash_candidate_count(&c, through_id).unwrap()).unwrap();
            (through_id, total)
        };
        let cancelled = AtomicBool::new(false);
        let mut final_progress = None;
        let started = std::time::Instant::now();
        let report = hash_duplicate_candidates_with(
            db,
            through_id,
            total,
            &cancelled,
            |progress| final_progress = Some(progress.clone()),
            hash_file,
        )
        .unwrap();
        let elapsed = started.elapsed();
        let progress = final_progress.expect("worker should publish final progress");
        assert_eq!(progress.processed, total);
        assert_eq!(progress.total, total);
        assert_eq!(progress.hashed, total);
        assert_eq!(progress.failed, 0);
        assert!(progress.complete);
        assert!(!progress.cancelled);
        drop_duplicate_size_snapshot(&db.lock().unwrap()).unwrap();
        (elapsed, report, progress)
    }

    #[test]
    fn duplicate_hash_candidates_are_paged_with_a_stable_id_ceiling() {
        let db = candidate_database();
        for id in 1..=520 {
            db.execute(
                "INSERT INTO file_locations(id,path,size_bytes,available,source_id,sha256) VALUES(?1,?2,64,?3,1,?4)",
                params![
                    id,
                    format!("fixture-{id}.stl"),
                    i64::from(id != 4),
                    if id == 3 { Some("already-hashed") } else { None },
                ],
            )
            .unwrap();
        }

        let ceiling = hash_candidate_ceiling(&db).unwrap();
        create_duplicate_size_snapshot(&db).unwrap();
        db.execute(
            "INSERT INTO file_locations(id,path,size_bytes,available,source_id) VALUES(521,'later.stl',64,1,1)",
            [],
        )
        .unwrap();

        let first = hash_candidate_batch(&db, 0, ceiling).unwrap();
        assert_eq!(hash_candidate_count(&db, ceiling).unwrap(), 518);
        assert_eq!(first.len(), HASH_CANDIDATE_BATCH as usize);
        let second = hash_candidate_batch(&db, first.last().unwrap().0, ceiling).unwrap();
        assert_eq!(second.len(), HASH_CANDIDATE_BATCH as usize);
        let third = hash_candidate_batch(&db, second.last().unwrap().0, ceiling).unwrap();
        assert_eq!(third.len(), 6);
        assert!(hash_candidate_batch(&db, third.last().unwrap().0, ceiling)
            .unwrap()
            .is_empty());

        let ids = first
            .iter()
            .chain(&second)
            .chain(&third)
            .map(|candidate| candidate.0)
            .collect::<Vec<_>>();
        assert_eq!(ids.len(), 518);
        assert!(ids.windows(2).all(|pair| pair[0] < pair[1]));
        assert!(ids.iter().all(|id| *id <= ceiling));
        assert!(!ids.contains(&3));
        assert!(!ids.contains(&4));
        assert!(!ids.contains(&521));
        drop_duplicate_size_snapshot(&db).unwrap();
    }

    #[test]
    #[ignore = "opt-in synthetic catalog performance diagnostic"]
    fn benchmark_duplicate_candidate_snapshot_and_paging_500k() {
        const ROWS: i64 = 500_000;
        let mut db = candidate_database();
        let insert_started = std::time::Instant::now();
        let transaction = db.transaction().unwrap();
        {
            let mut insert = transaction
                .prepare(
                    "INSERT INTO file_locations(id,path,size_bytes,modified_at,available,source_id,sha256) VALUES(?1,?2,64,'synthetic',?3,1,?4)",
                )
                .unwrap();
            for id in 1..=ROWS {
                insert
                    .execute(params![
                        id,
                        format!("synthetic-{id}.stl"),
                        i64::from(id % 20 != 0),
                        if id % 10 == 1 {
                            Some("already-hashed")
                        } else {
                            None
                        },
                    ])
                    .unwrap();
            }
        }
        transaction.commit().unwrap();
        let insert_elapsed = insert_started.elapsed();

        let ceiling_started = std::time::Instant::now();
        let ceiling = hash_candidate_ceiling(&db).unwrap();
        let ceiling_elapsed = ceiling_started.elapsed();

        let snapshot_started = std::time::Instant::now();
        create_duplicate_size_snapshot(&db).unwrap();
        let snapshot_elapsed = snapshot_started.elapsed();

        let count_started = std::time::Instant::now();
        let expected = hash_candidate_count(&db, ceiling).unwrap();
        let count_elapsed = count_started.elapsed();
        assert_eq!(expected, 425_000);

        let paging_started = std::time::Instant::now();
        let mut after_id = 0;
        let mut candidates = 0usize;
        let mut pages = 0usize;
        loop {
            let batch = hash_candidate_batch(&db, after_id, ceiling).unwrap();
            if batch.is_empty() {
                break;
            }
            assert!(batch.windows(2).all(|pair| pair[0].0 < pair[1].0));
            after_id = batch.last().unwrap().0;
            candidates += batch.len();
            pages += 1;
        }
        let paging_elapsed = paging_started.elapsed();
        assert_eq!(candidates, expected as usize);
        assert_eq!(
            pages,
            (expected as usize).div_ceil(HASH_CANDIDATE_BATCH as usize)
        );
        drop_duplicate_size_snapshot(&db).unwrap();

        eprintln!(
            "synthetic 500k duplicate-hash catalog: insert={insert_elapsed:?}, ceiling={ceiling_elapsed:?}, size_snapshot={snapshot_elapsed:?}, candidate_count={count_elapsed:?}, page_iteration={paging_elapsed:?}, candidates={candidates}, pages={pages}"
        );
    }

    #[test]
    #[ignore = "opt-in synthetic local-file worker performance diagnostic"]
    fn benchmark_duplicate_hash_worker_on_64_mib_of_synthetic_files() {
        const FILES: usize = 256;
        const BYTES_PER_FILE: usize = 256 * 1024;
        const MIB: f64 = 1024.0 * 1024.0;

        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "modelvault-hash-throughput-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir(&root).unwrap();
        let _cleanup = RemoveDirectoryOnDrop(root.clone());

        let data = vec![0x5a; BYTES_PER_FILE];
        let fixture_started = std::time::Instant::now();
        let mut db = candidate_database();
        let transaction = db.transaction().unwrap();
        {
            let mut insert = transaction
                .prepare(
                    "INSERT INTO file_locations(id,path,size_bytes,modified_at,available,source_id) VALUES(?1,?2,?3,?4,1,1)",
                )
                .unwrap();
            for index in 0..FILES {
                let path = root.join(format!("synthetic-{index:04}.stl"));
                std::fs::write(&path, &data).unwrap();
                let metadata = std::fs::metadata(&path).unwrap();
                let modified = metadata
                    .modified()
                    .ok()
                    .map(|time| chrono::DateTime::<chrono::Utc>::from(time).to_rfc3339());
                insert
                    .execute(params![
                        index as i64 + 1,
                        path.to_string_lossy(),
                        metadata.len() as i64,
                        modified,
                    ])
                    .unwrap();
            }
        }
        transaction.commit().unwrap();
        let fixture_elapsed = fixture_started.elapsed();

        let db = std::sync::Mutex::new(db);
        let (hashing_elapsed, report, _progress) = run_benchmark_hash_worker(&db);

        assert_eq!(report.hashed, FILES);
        assert!(report.errors.is_empty());
        assert!(!report.cancelled);

        let bytes = FILES * BYTES_PER_FILE;
        let mib_per_second = bytes as f64 / MIB / hashing_elapsed.as_secs_f64();
        eprintln!(
            "synthetic local duplicate-hash worker: files={FILES}, bytes={bytes}, fixture_setup={fixture_elapsed:?}, worker_hashing={hashing_elapsed:?}, throughput={mib_per_second:.2} MiB/s"
        );
    }

    #[test]
    #[ignore = "opt-in synthetic local-file worker performance diagnostic"]
    fn benchmark_duplicate_hash_worker_on_two_32_mib_files() {
        const FILES: usize = 2;
        const BYTES_PER_FILE: usize = 32 * 1024 * 1024;
        const MIB: f64 = 1024.0 * 1024.0;

        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "modelvault-large-hash-throughput-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir(&root).unwrap();
        let _cleanup = RemoveDirectoryOnDrop(root.clone());

        let data = vec![0xa7; BYTES_PER_FILE];
        let fixture_started = std::time::Instant::now();
        let mut db = candidate_database();
        let transaction = db.transaction().unwrap();
        {
            let mut insert = transaction
                .prepare(
                    "INSERT INTO file_locations(id,path,size_bytes,modified_at,available,source_id) VALUES(?1,?2,?3,?4,1,1)",
                )
                .unwrap();
            for index in 0..FILES {
                let path = root.join(format!("synthetic-large-{index}.mesh"));
                std::fs::write(&path, &data).unwrap();
                let metadata = std::fs::metadata(&path).unwrap();
                let modified = metadata
                    .modified()
                    .ok()
                    .map(|time| chrono::DateTime::<chrono::Utc>::from(time).to_rfc3339());
                insert
                    .execute(params![
                        index as i64 + 1,
                        path.to_string_lossy(),
                        metadata.len() as i64,
                        modified,
                    ])
                    .unwrap();
            }
        }
        transaction.commit().unwrap();
        let fixture_elapsed = fixture_started.elapsed();

        let (hashing_elapsed, report, _) = run_benchmark_hash_worker(&std::sync::Mutex::new(db));
        assert_eq!(report.hashed, FILES);
        assert!(report.errors.is_empty());
        assert!(!report.cancelled);

        let bytes = FILES * BYTES_PER_FILE;
        let mib_per_second = bytes as f64 / MIB / hashing_elapsed.as_secs_f64();
        eprintln!(
            "synthetic local duplicate-hash worker: files={FILES}, bytes={bytes}, fixture_setup={fixture_elapsed:?}, worker_hashing={hashing_elapsed:?}, throughput={mib_per_second:.2} MiB/s"
        );
    }

    #[test]
    fn duplicate_hash_progress_payload_matches_frontend_contract() {
        let payload = serde_json::to_value(HashProgress {
            processed: 3,
            total: 10,
            hashed: 2,
            failed: 1,
            cancelled: true,
            complete: true,
        })
        .unwrap();
        assert_eq!(
            payload,
            serde_json::json!({
                "processed": 3,
                "total": 10,
                "hashed": 2,
                "failed": 1,
                "cancelled": true,
                "complete": true
            })
        );
    }

    #[test]
    fn duplicate_hash_worker_reports_active_cancellation_without_counting_a_partial_file() {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = std::env::temp_dir().join(format!(
            "modelvault-duplicate-cancel-{}-{nonce}",
            std::process::id()
        ));
        std::fs::create_dir(&root).unwrap();
        let paths = [root.join("one.stl"), root.join("two.stl")];
        for path in &paths {
            std::fs::write(path, b"equal-size").unwrap();
        }

        let db = std::sync::Mutex::new(candidate_database());
        for (index, path) in paths.iter().enumerate() {
            let metadata = std::fs::metadata(path).unwrap();
            let modified = metadata
                .modified()
                .ok()
                .map(|time| chrono::DateTime::<chrono::Utc>::from(time).to_rfc3339());
            db.lock()
                .unwrap()
                .execute(
                    "INSERT INTO file_locations(id,path,size_bytes,modified_at,available,source_id) VALUES(?1,?2,?3,?4,1,1)",
                    params![index as i64 + 1, path.to_string_lossy(), metadata.len() as i64, modified],
                )
                .unwrap();
        }

        let _snapshot = DuplicateSizeSnapshot(&db);
        let (ceiling, total) = {
            let connection = db.lock().unwrap();
            let ceiling = hash_candidate_ceiling(&connection).unwrap();
            create_duplicate_size_snapshot(&connection).unwrap();
            (
                ceiling,
                usize::try_from(hash_candidate_count(&connection, ceiling).unwrap()).unwrap(),
            )
        };
        let cancellation = AtomicBool::new(false);
        let mut events = Vec::new();
        let report = hash_duplicate_candidates_with(
            &db,
            ceiling,
            total,
            &cancellation,
            |progress| events.push(progress.clone()),
            |_, cancel, _| {
                cancel.store(true, Ordering::SeqCst);
                Err("Hashing cancelled".into())
            },
        )
        .unwrap();

        assert!(report.cancelled);
        assert_eq!(report.hashed, 0);
        assert!(report.errors.is_empty());
        assert_eq!(events.len(), 2);
        assert_eq!(events[0].total, 2);
        assert!(!events[0].complete);
        assert_eq!(events[1].processed, 0);
        assert!(events[1].cancelled);
        assert!(events[1].complete);
        drop(_snapshot);
        drop(db);
        std::fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn duplicate_hash_result_is_not_saved_after_catalog_path_changes() {
        let db = candidate_database();
        db.execute(
            "INSERT INTO file_locations(id,path,size_bytes,modified_at,available,source_id) VALUES(1,'before.stl',64,'stamp',1,1)",
            [],
        )
        .unwrap();
        db.execute("UPDATE file_locations SET path='after.stl' WHERE id=1", [])
            .unwrap();

        let error = persist_duplicate_hash(
            &db,
            1,
            "before.stl",
            Some(64),
            Some("stamp"),
            "verified-digest",
        )
        .unwrap_err();
        assert_eq!(error, "Catalog changed during hashing");
        let stored: Option<String> = db
            .query_row("SELECT sha256 FROM file_locations WHERE id=1", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(stored, None);
    }

    #[test]
    fn duplicate_size_snapshot_is_removed_when_hash_worker_scope_ends() {
        let db = std::sync::Mutex::new(candidate_database());
        {
            let c = db.lock().unwrap();
            create_duplicate_size_snapshot(&c).unwrap();
        }
        {
            let _snapshot = DuplicateSizeSnapshot(&db);
            let c = db.lock().unwrap();
            let exists: bool = c
                .query_row(
                    "SELECT EXISTS(SELECT 1 FROM temp.sqlite_master WHERE name=?1)",
                    [DUPLICATE_SIZE_SNAPSHOT],
                    |row| row.get(0),
                )
                .unwrap();
            assert!(exists);
        }
        let c = db.lock().unwrap();
        let exists: bool = c
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM temp.sqlite_master WHERE name=?1)",
                [DUPLICATE_SIZE_SNAPSHOT],
                |row| row.get(0),
            )
            .unwrap();
        assert!(!exists);
    }

    #[test]
    fn sha_known() {
        assert_eq!(
            format!("{:x}", Sha256::digest(b"abc")),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }
    #[test]
    fn file_hashes_distinguish_exact_bytes() {
        use std::io::Write;
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "modelvault-hash-{}-{nonce}.bin",
            std::process::id()
        ));
        let path_text = path.to_str().expect("temporary path is Unicode");
        let mut file = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&path)
            .expect("create unique temporary fixture");
        file.write_all(b"abc").expect("write fixture");
        drop(file);
        let baseline = super::super::file_safety::regular(std::path::Path::new(path_text)).unwrap();
        let first = hash_file(path_text, &AtomicBool::new(false), &baseline).expect("hash fixture");
        assert_eq!(
            first,
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
        std::fs::write(&path, b"abd").expect("change fixture bytes");
        let changed_baseline =
            super::super::file_safety::regular(std::path::Path::new(path_text)).unwrap();
        let changed = hash_file(path_text, &AtomicBool::new(false), &changed_baseline)
            .expect("rehash changed fixture");
        assert_ne!(changed, first);
        std::fs::remove_file(path).expect("remove temporary fixture");
    }

    #[test]
    fn exact_hash_rejects_a_file_changed_since_catalog_metadata_was_captured() {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "modelvault-stale-hash-baseline-{}-{nonce}.bin",
            std::process::id()
        ));
        std::fs::write(&path, b"before").unwrap();
        let baseline = super::super::file_safety::regular(&path).unwrap();
        std::fs::write(&path, b"changed-size").unwrap();

        let error =
            hash_file(path.to_str().unwrap(), &AtomicBool::new(false), &baseline).unwrap_err();

        assert_eq!(error, "File changed before hashing");
        std::fs::remove_file(path).unwrap();
    }

    #[test]
    fn exact_hash_can_be_cancelled_before_read() {
        let nonce = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path = std::env::temp_dir().join(format!(
            "modelvault-cancel-hash-{}-{nonce}.bin",
            std::process::id()
        ));
        std::fs::write(&path, b"fixture").unwrap();
        let baseline = super::super::file_safety::regular(&path).unwrap();
        let err = hash_file(path.to_str().unwrap(), &AtomicBool::new(true), &baseline).unwrap_err();
        assert!(err.contains("cancelled"));
        std::fs::remove_file(path).unwrap();
    }
}

#[derive(Serialize)]
pub struct ReviewDetail {
    location_id: i64,
    thumbnail_revision: i64,
    id: i64,
    name: String,
    path: String,
    format: String,
    size_bytes: Option<i64>,
    modified_at: Option<String>,
    available: bool,
    hash: Option<String>,
    favorite: bool,
    description: String,
    notes: String,
    preview_safe: bool,
    tags: i64,
    collections: i64,
    projects: i64,
    prints: i64,
    companions: i64,
    print_settings: bool,
    custom_thumbnail: bool,
    versions: i64,
}
#[tauri::command]
pub fn duplicate_review_details(
    location_ids: Vec<i64>,
    db: State<'_, Database>,
) -> Result<Vec<ReviewDetail>, String> {
    if location_ids.len() > 2 || location_ids.is_empty() {
        return Err("Select one or two locations".into());
    }
    let c = db.0.lock().map_err(db_err)?;
    let mut result = Vec::new();
    for id in location_ids {
        let row=c.query_row("SELECT f.id,a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at,f.available,f.sha256,a.favorite,a.description,a.notes,(SELECT count(*) FROM file_locations x WHERE x.asset_id=a.id AND x.available=1 AND x.source_id IS NOT NULL)=1,(SELECT count(*) FROM asset_tags WHERE asset_id=a.id),(SELECT count(*) FROM collection_items WHERE asset_id=a.id),(SELECT count(*) FROM model_set_items WHERE asset_id=a.id),(SELECT count(*) FROM print_history WHERE asset_id=a.id),(SELECT count(*) FROM companions WHERE asset_id=a.id),EXISTS(SELECT 1 FROM model_print_settings WHERE asset_id=a.id),EXISTS(SELECT 1 FROM custom_thumbnails WHERE asset_id=a.id),(SELECT count(*) FROM model_versions WHERE asset_id=a.id OR related_id=a.id),f.thumbnail_revision FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources s ON s.id=f.source_id WHERE f.id=?1 AND s.enabled=1",[id],|r|Ok(ReviewDetail{location_id:r.get(0)?,id:r.get(1)?,name:r.get(2)?,path:r.get(3)?,format:r.get(4)?,size_bytes:r.get(5)?,modified_at:r.get(6)?,available:r.get(7)?,hash:r.get(8)?,favorite:r.get(9)?,description:r.get(10)?,notes:r.get(11)?,preview_safe:r.get(12)?,tags:r.get(13)?,collections:r.get(14)?,projects:r.get(15)?,prints:r.get(16)?,companions:r.get(17)?,print_settings:r.get(18)?,custom_thumbnail:r.get(19)?,versions:r.get(20)?,thumbnail_revision:r.get(21)?})).map_err(db_err)?;
        result.push(row);
    }
    Ok(result)
}
