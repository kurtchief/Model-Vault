use super::{
    folder_component, normalized, plan_organization, resolve_destination_root, OrganizationRules,
};
use crate::{db_err, Database};
use rusqlite::{params, Connection, OptionalExtension};
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{Read, Write},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, AtomicU64, Ordering},
        Mutex,
    },
    time::{SystemTime, UNIX_EPOCH},
};
use tauri::{AppHandle, Manager, State};

static COPY_LOCK: Mutex<()> = Mutex::new(());
static CANCEL_COPY: AtomicBool = AtomicBool::new(false);
static COPY_RUNNING: AtomicBool = AtomicBool::new(false);
static UNDO_RECOVERY_SEQUENCE: AtomicU64 = AtomicU64::new(0);
struct RunningCopy;
impl Drop for RunningCopy {
    fn drop(&mut self) {
        COPY_RUNNING.store(false, Ordering::SeqCst);
    }
}

#[derive(Debug, Serialize)]
pub struct CopyItem {
    asset_id: i64,
    source_path: String,
    destination_path: String,
    source_sha256: String,
    size_bytes: i64,
    status: String,
    error: Option<String>,
    undo_recovery_path: Option<String>,
    undo_phase: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct CopyJournal {
    id: i64,
    destination_root: String,
    project: Option<String>,
    folder_rule: String,
    status: String,
    items: Vec<CopyItem>,
}

fn read_journal(c: &Connection, id: i64) -> Result<CopyJournal, String> {
    let (destination_root, project, folder_rule, status) = c
        .query_row(
            "SELECT destination_root,project,folder_rule,status FROM file_copy_plans WHERE id=?1",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
        )
        .map_err(db_err)?;
    let mut s = c.prepare("SELECT asset_id,source_path,destination_path,source_sha256,size_bytes,status,error,undo_recovery_path,undo_phase FROM file_copy_items WHERE plan_id=?1 ORDER BY asset_id").map_err(db_err)?;
    let items = s
        .query_map([id], |r| {
            Ok(CopyItem {
                asset_id: r.get(0)?,
                source_path: r.get(1)?,
                destination_path: r.get(2)?,
                source_sha256: r.get(3)?,
                size_bytes: r.get(4)?,
                status: r.get(5)?,
                error: r.get(6)?,
                undo_recovery_path: r.get(7)?,
                undo_phase: r.get(8)?,
            })
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(CopyJournal {
        id,
        destination_root,
        project,
        folder_rule,
        status,
        items,
    })
}

fn source_catalog(c: &Connection, item: &CopyItem) -> Result<String, String> {
    c.query_row("SELECT f.format FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.asset_id=?1 AND f.path=?2 AND f.available=1 AND s.enabled=1 AND f.size_bytes=?3",
        params![item.asset_id,item.source_path,item.size_bytes], |r| r.get(0)).map_err(db_err)
}

fn prepare(
    db: &Mutex<Connection>,
    ids: Vec<i64>,
    root: String,
    project: Option<i64>,
    rules: Option<OrganizationRules>,
) -> Result<CopyJournal, String> {
    let plan = plan_organization(ids, root, project, rules, db)?;
    let mut items = Vec::new();
    for row in plan.items.iter().filter(|row| row.status == "ready") {
        let source = row.source_path.as_ref().ok_or("Missing source")?;
        let destination = row.destination_path.as_ref().ok_or("Missing destination")?;
        let meta = super::super::file_safety::regular(Path::new(source))?;
        let size = i64::try_from(meta.len()).map_err(db_err)?;
        if Some(size) != row.size_bytes {
            return Err("Source changed while preparing review".into());
        }
        let hash = super::super::scanner::stable_hash(Path::new(source), &meta)?;
        items.push(CopyItem {
            asset_id: row.asset_id,
            source_path: source.clone(),
            destination_path: destination.clone(),
            source_sha256: hash,
            size_bytes: size,
            status: "pending".into(),
            error: None,
            undo_recovery_path: None,
            undo_phase: None,
        });
    }
    if items.is_empty() {
        return Err("No ready files to copy".into());
    }
    let mut c = db.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    tx.execute(
        "INSERT INTO file_copy_plans(destination_root,project,folder_rule,status) VALUES(?1,?2,?3,'prepared')",
        params![plan.destination_root, plan.project, plan.folder_rule],
    )
    .map_err(db_err)?;
    let id = tx.last_insert_rowid();
    for item in &items {
        source_catalog(&tx, item)?;
        tx.execute("INSERT INTO file_copy_items(plan_id,asset_id,source_path,destination_path,source_sha256,size_bytes,status) VALUES(?1,?2,?3,?4,?5,?6,'pending')",
            params![id,item.asset_id,item.source_path,item.destination_path,item.source_sha256,item.size_bytes]).map_err(db_err)?;
    }
    tx.commit().map_err(db_err)?;
    read_journal(&c, id)
}

fn destination_path(
    journal: &CopyJournal,
    item: &CopyItem,
    create_folder: bool,
) -> Result<PathBuf, String> {
    let root = resolve_destination_root(&journal.destination_root)?;
    let parent = folder_component(
        &journal.folder_rule,
        journal.project.as_deref(),
        Path::new(&item.source_path),
    )?
    .map(|p| root.join(p))
    .unwrap_or_else(|| root.clone());
    let dest = PathBuf::from(&item.destination_path);
    if dest.parent().map(normalized) != Some(normalized(&parent))
        || normalized(Path::new(&item.source_path)) == normalized(&dest)
    {
        return Err("Destination is outside the reviewed folder".into());
    }
    if parent != root && !parent.exists() && create_folder {
        fs::create_dir(&parent).map_err(db_err)?;
    }
    if parent.exists() {
        resolve_destination_root(&parent.to_string_lossy())?;
    }
    Ok(dest)
}

fn set_item(
    db: &Mutex<Connection>,
    plan: i64,
    asset: i64,
    status: &str,
    error: Option<&str>,
) -> Result<(), String> {
    db.lock()
        .map_err(db_err)?
        .execute(
            "UPDATE file_copy_items SET status=?3,error=?4 WHERE plan_id=?1 AND asset_id=?2",
            params![plan, asset, status, error],
        )
        .map_err(db_err)?;
    Ok(())
}

fn record_completed(db: &Mutex<Connection>, plan: i64, item: &CopyItem) -> Result<(), String> {
    let meta = super::super::file_safety::regular(Path::new(&item.destination_path))?;
    let stamp = meta
        .modified()
        .ok()
        .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
    let mut c = db.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let format = source_catalog(&tx, item)?;
    let existing: Option<i64> = tx
        .query_row(
            "SELECT asset_id FROM file_locations WHERE path=?1",
            [&item.destination_path],
            |r| r.get(0),
        )
        .optional()
        .map_err(db_err)?;
    if existing.is_some_and(|id| id != item.asset_id) {
        return Err("Destination is already linked to another asset".into());
    }
    if existing.is_none() {
        // The next source scan attaches the location to its matching source.
        tx.execute("INSERT INTO file_locations(asset_id,source_id,path,size_bytes,modified_at,format,sha256,available) VALUES(?1,NULL,?2,?3,?4,?5,?6,0)",
            params![item.asset_id,item.destination_path,item.size_bytes,stamp,format,item.source_sha256]).map_err(db_err)?;
    }
    tx.execute(
        "UPDATE file_copy_items SET status='complete',error=NULL WHERE plan_id=?1 AND asset_id=?2",
        params![plan, item.asset_id],
    )
    .map_err(db_err)?;
    tx.commit().map_err(db_err)
}

fn copy_one(db: &Mutex<Connection>, journal: &CopyJournal, item: &CopyItem) -> Result<(), String> {
    copy_one_with(db, journal, item, || Ok(()))
}

trait DurableWriter: Write {
    fn sync_all(&mut self) -> std::io::Result<()>;
}

impl DurableWriter for fs::File {
    fn sync_all(&mut self) -> std::io::Result<()> {
        fs::File::sync_all(self)
    }
}

fn hold_destination_ancestors(destination: &Path) -> Result<Vec<fs::File>, String> {
    #[cfg(windows)]
    {
        use std::os::windows::fs::{MetadataExt, OpenOptionsExt};
        const FILE_SHARE_READ: u32 = 0x0000_0001;
        const FILE_SHARE_WRITE: u32 = 0x0000_0002;
        const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
        const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
        const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x0000_0400;

        let mut directories = destination
            .parent()
            .ok_or_else(|| "Destination has no parent folder".to_string())?
            .ancestors()
            .collect::<Vec<_>>();
        directories.reverse();
        let mut handles = Vec::with_capacity(directories.len());
        for directory in directories {
            let handle = fs::OpenOptions::new()
                .read(true)
                // Withholding FILE_SHARE_DELETE prevents an ancestor directory from
                // being renamed or replaced while the output is being created.
                .share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE)
                .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS)
                .open(directory)
                .map_err(|error| format!("Cannot hold destination folder safely: {error}"))?;
            let metadata = handle
                .metadata()
                .map_err(|error| format!("Cannot verify destination folder: {error}"))?;
            if !metadata.is_dir() || metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0
            {
                return Err("Destination folder cannot contain reparse points".into());
            }
            handles.push(handle);
        }
        Ok(handles)
    }
    #[cfg(not(windows))]
    {
        let _ = destination;
        Ok(Vec::new())
    }
}

fn copy_one_with(
    db: &Mutex<Connection>,
    journal: &CopyJournal,
    item: &CopyItem,
    before_create: impl FnOnce() -> Result<(), String>,
) -> Result<(), String> {
    copy_one_with_writer(db, journal, item, before_create, |destination| {
        fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(destination)
            .map_err(db_err)
    })
}

fn copy_one_with_writer<W: DurableWriter>(
    db: &Mutex<Connection>,
    journal: &CopyJournal,
    item: &CopyItem,
    before_create: impl FnOnce() -> Result<(), String>,
    create_output: impl FnOnce(&Path) -> Result<W, String>,
) -> Result<(), String> {
    let source = Path::new(&item.source_path);
    let before = super::super::file_safety::regular(source)?;
    if before.len() != item.size_bytes as u64
        || super::super::scanner::stable_hash_cancellable(source, &before, &CANCEL_COPY)?
            != item.source_sha256
    {
        return Err("Source differs from the reviewed content".into());
    }
    source_catalog(&*db.lock().map_err(db_err)?, item)?;
    let destination = destination_path(journal, item, true)?;
    {
        let c = db.lock().map_err(db_err)?;
        let exists: bool = c
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM file_locations WHERE path=?1)",
                [&item.destination_path],
                |r| r.get(0),
            )
            .map_err(db_err)?;
        if exists {
            return Err("Destination already exists in the catalog".into());
        }
    }
    set_item(db, journal.id, item.asset_id, "copying", None)?;
    let mut input = fs::File::open(source).map_err(db_err)?;
    if !super::super::file_safety::unchanged(&before, &input.metadata().map_err(db_err)?) {
        return Err("Source changed while opening".into());
    }
    before_create()?;
    let confirmed_destination = destination_path(journal, item, false)?;
    if normalized(&confirmed_destination) != normalized(&destination) {
        return Err("Destination changed while preparing the copy".into());
    }
    // Hold the checked directory chain through the write so a Windows junction
    // cannot redirect the path after the final revalidation.
    let _directory_handles = hold_destination_ancestors(&confirmed_destination)?;
    // create_new prevents overwrites, including races with other programs.
    let mut output = create_output(&confirmed_destination)?;
    let mut hasher = Sha256::new();
    let mut buffer = [0u8; 65536];
    let mut size = 0u64;
    loop {
        if CANCEL_COPY.load(Ordering::SeqCst) {
            return Err("Copy cancelled".into());
        }
        let n = input.read(&mut buffer).map_err(db_err)?;
        if n == 0 {
            break;
        }
        size += n as u64;
        if size > item.size_bytes as u64 {
            return Err("Source grew during copy".into());
        }
        hasher.update(&buffer[..n]);
        output.write_all(&buffer[..n]).map_err(db_err)?;
    }
    output.sync_all().map_err(db_err)?;
    drop(output);
    if size != item.size_bytes as u64
        || format!("{:x}", hasher.finalize()) != item.source_sha256
        || !super::super::file_safety::unchanged(
            &before,
            &super::super::file_safety::regular(source)?,
        )
    {
        return Err("Source changed during copy".into());
    }
    let dest_meta = super::super::file_safety::regular(&destination)?;
    if super::super::scanner::stable_hash(&destination, &dest_meta)? != item.source_sha256 {
        return Err("Copied content failed verification".into());
    }
    record_completed(db, journal.id, item)
}

fn execute(db: &Mutex<Connection>, id: i64) -> Result<CopyJournal, String> {
    execute_with(db, id, copy_one)
}

fn execute_with(
    db: &Mutex<Connection>,
    id: i64,
    mut copy: impl FnMut(&Mutex<Connection>, &CopyJournal, &CopyItem) -> Result<(), String>,
) -> Result<CopyJournal, String> {
    let _guard = COPY_LOCK
        .try_lock()
        .map_err(|_| "Another copy operation is active")?;
    CANCEL_COPY.store(false, Ordering::SeqCst);
    COPY_RUNNING.store(true, Ordering::SeqCst);
    let _running = RunningCopy;
    let journal = read_journal(&*db.lock().map_err(db_err)?, id)?;
    db.lock()
        .map_err(db_err)?
        .execute(
            "UPDATE file_copy_plans SET status='running' WHERE id=?1",
            [id],
        )
        .map_err(db_err)?;
    for item in &journal.items {
        if CANCEL_COPY.load(Ordering::SeqCst) {
            break;
        }
        if matches!(item.status.as_str(), "complete" | "undone" | "undoing") {
            continue;
        }
        if item.status == "review" {
            match fs::symlink_metadata(&item.destination_path) {
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
                _ => continue,
            }
        }
        if let Err(error) = copy(db, &journal, item) {
            // An existing output may be partial or belong to another program.
            // Preserve it for explicit review and never overwrite it.
            let status = match fs::symlink_metadata(&item.destination_path) {
                Ok(_) => "review",
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => "failed",
                Err(_) => "review",
            };
            set_item(db, id, item.asset_id, status, Some(&error))?;
        }
    }
    finish_status(db, id)
}

#[tauri::command]
pub fn cancel_file_copies() -> Result<(), String> {
    if !COPY_RUNNING.load(Ordering::SeqCst) {
        return Err("No copy operation is active".into());
    }
    CANCEL_COPY.store(true, Ordering::SeqCst);
    Ok(())
}

fn finish_status(db: &Mutex<Connection>, id: i64) -> Result<CopyJournal, String> {
    let c = db.lock().map_err(db_err)?;
    let remaining: i64 = c
        .query_row(
            "SELECT count(*) FROM file_copy_items WHERE plan_id=?1 AND status NOT IN ('complete','undone')",
            [id],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    let active: i64 = c
        .query_row(
            "SELECT count(*) FROM file_copy_items WHERE plan_id=?1 AND status<>'undone'",
            [id],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    c.execute(
        "UPDATE file_copy_plans SET status=?2 WHERE id=?1",
        params![
            id,
            if active == 0 {
                "undone"
            } else if remaining == 0 {
                "complete"
            } else {
                "review"
            }
        ],
    )
    .map_err(db_err)?;
    read_journal(&c, id)
}

fn copy_journals(c: &Connection) -> Result<Vec<CopyJournal>, String> {
    let ids = {
        let mut statement = c
            .prepare(
                "WITH recent AS (SELECT id FROM file_copy_plans ORDER BY id DESC LIMIT 20)
                 SELECT p.id FROM file_copy_plans p
                 WHERE p.status IN ('prepared','running','review')
                    OR p.id IN (SELECT id FROM recent)
                    OR EXISTS(SELECT 1 FROM file_copy_items i WHERE i.plan_id=p.id AND i.status='undoing')
                 ORDER BY p.id DESC",
            )
            .map_err(db_err)?;
        let rows = statement
            .query_map([], |row| row.get::<_, i64>(0))
            .map_err(db_err)?;
        rows.collect::<Result<Vec<_>, _>>().map_err(db_err)?
    };
    ids.into_iter().map(|id| read_journal(c, id)).collect()
}

fn review(db: &Mutex<Connection>, id: i64, asset: i64) -> Result<CopyJournal, String> {
    review_with(db, id, asset, || Ok(()))
}

fn review_with(
    db: &Mutex<Connection>,
    id: i64,
    asset: i64,
    before_record: impl FnOnce() -> Result<(), String>,
) -> Result<CopyJournal, String> {
    let _guard = COPY_LOCK
        .try_lock()
        .map_err(|_| "Another copy operation is active")?;
    let journal = read_journal(&*db.lock().map_err(db_err)?, id)?;
    let item = journal
        .items
        .iter()
        .find(|i| i.asset_id == asset)
        .ok_or("Copy item not found")?;
    if !matches!(item.status.as_str(), "review" | "copying") {
        return Err("Item does not need recovery".into());
    }
    let dest = destination_path(&journal, item, false)?;
    let _directory_handles = hold_destination_ancestors(&dest)?;
    let source = Path::new(&item.source_path);
    let source_meta = super::super::file_safety::regular(source)?;
    if super::super::scanner::stable_hash(source, &source_meta)? != item.source_sha256 {
        return Err("Source differs from the reviewed content".into());
    }
    let meta = super::super::file_safety::regular(&dest)?;
    if super::super::scanner::stable_hash(&dest, &meta)? != item.source_sha256 {
        return Err(
            "Output differs from the reviewed content; preserve and inspect it manually".into(),
        );
    }
    before_record()?;
    record_completed(db, id, item)?;
    finish_status(db, id)
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum UndoCheckpoint {
    BeforeQuarantine,
    AfterQuarantine,
    AfterVerification,
}

fn new_undo_recovery_path(dest: &Path, plan: i64, asset: i64) -> Result<PathBuf, String> {
    let parent = dest
        .parent()
        .ok_or_else(|| "Destination has no parent folder".to_string())?;
    for _ in 0..128 {
        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default()
            .as_nanos();
        let sequence = UNDO_RECOVERY_SEQUENCE.fetch_add(1, Ordering::Relaxed);
        let candidate = parent.join(format!(
            ".model-vault-undo-{plan}-{asset}-{}-{timestamp}-{sequence}",
            std::process::id()
        ));
        match fs::symlink_metadata(&candidate) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(candidate),
            Ok(_) => continue,
            Err(error) => return Err(format!("Cannot reserve an undo recovery name: {error}")),
        }
    }
    Err("Could not allocate an undo recovery name".into())
}

fn persist_undo_state(
    db: &Mutex<Connection>,
    id: i64,
    asset: i64,
    recovery: &Path,
    phase: &str,
    error: Option<&str>,
) -> Result<(), String> {
    db.lock()
        .map_err(db_err)?
        .execute(
            "UPDATE file_copy_items SET status='undoing',undo_recovery_path=?3,undo_phase=?4,error=?5 WHERE plan_id=?1 AND asset_id=?2",
            params![id, asset, recovery.to_string_lossy(), phase, error],
        )
        .map_err(db_err)?;
    Ok(())
}

fn finalize_undo(
    db: &Mutex<Connection>,
    id: i64,
    asset: i64,
    item: &CopyItem,
) -> Result<CopyJournal, String> {
    let mut c = db.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    tx.execute(
        "DELETE FROM file_locations WHERE asset_id=?1 AND path=?2 AND sha256=?3",
        params![asset, item.destination_path, item.source_sha256],
    )
    .map_err(db_err)?;
    tx.execute(
        "UPDATE file_copy_items SET status='undone',error=NULL,undo_recovery_path=NULL,undo_phase=NULL WHERE plan_id=?1 AND asset_id=?2",
        params![id, asset],
    )
    .map_err(db_err)?;
    tx.commit().map_err(db_err)?;
    drop(c);
    finish_status(db, id)
}

fn preserve_changed_recovery(
    db: &Mutex<Connection>,
    id: i64,
    asset: i64,
    recovery: &Path,
) -> Result<CopyJournal, String> {
    persist_undo_state(
        db,
        id,
        asset,
        recovery,
        "prepared",
        Some("Changed output is preserved for manual recovery"),
    )?;
    Err(format!(
        "Undo stopped because destination content changed. Recovery file is preserved at {}",
        recovery.display()
    ))
}

fn undo(db: &Mutex<Connection>, id: i64, asset: i64) -> Result<CopyJournal, String> {
    undo_with(db, id, asset, |_, _, _| Ok(()))
}

fn undo_with(
    db: &Mutex<Connection>,
    id: i64,
    asset: i64,
    mut checkpoint: impl FnMut(UndoCheckpoint, &Path, &Path) -> Result<(), String>,
) -> Result<CopyJournal, String> {
    let _guard = COPY_LOCK
        .try_lock()
        .map_err(|_| "Another copy operation is active")?;
    let journal = read_journal(&*db.lock().map_err(db_err)?, id)?;
    let item = journal
        .items
        .iter()
        .find(|i| i.asset_id == asset)
        .ok_or("Copy item not found")?;
    if !matches!(item.status.as_str(), "complete" | "undoing") {
        return Err("Only a completed copy can be undone".into());
    }
    let source = Path::new(&item.source_path);
    let dest = destination_path(&journal, item, false)?;
    let _directory_handles = hold_destination_ancestors(&dest)?;
    let resuming_durable_undo = item.status == "undoing" && item.undo_phase.is_some();
    if !resuming_durable_undo {
        let source_meta = super::super::file_safety::regular(source)?;
        if super::super::scanner::stable_hash(source, &source_meta)? != item.source_sha256 {
            return Err("Original source is unavailable or changed; undo stopped".into());
        }
        {
            let c = db.lock().map_err(db_err)?;
            source_catalog(&c, item)?;
            let linked: bool = c.query_row(
                "SELECT EXISTS(SELECT 1 FROM file_locations WHERE asset_id=?1 AND path=?2 AND sha256=?3)",
                params![asset,item.destination_path,item.source_sha256], |r| r.get(0)).map_err(db_err)?;
            if !linked {
                return Err("Destination catalog identity changed; undo stopped".into());
            }
        }
    }

    let mut recovery = item.undo_recovery_path.as_deref().map(PathBuf::from);
    let mut phase = item.undo_phase.as_deref();

    // Journals created before migration 028 can be `undoing` without a recovery path.
    // Preserve the older interrupted-after-delete recovery behavior for those rows.
    if phase.is_none() {
        match fs::symlink_metadata(&dest) {
            Ok(_) => {
                let meta = super::super::file_safety::regular(&dest)?;
                if super::super::scanner::stable_hash(&dest, &meta)? != item.source_sha256 {
                    return Err("Destination changed; undo stopped".into());
                }
            }
            Err(error)
                if error.kind() == std::io::ErrorKind::NotFound && item.status == "undoing" =>
            {
                return finalize_undo(db, id, asset, item);
            }
            Err(error) => return Err(format!("Cannot verify destination: {error}")),
        }
        let candidate = new_undo_recovery_path(&dest, id, asset)?;
        persist_undo_state(db, id, asset, &candidate, "prepared", None)?;
        recovery = Some(candidate);
        phase = Some("prepared");
    }

    let recovery = recovery.ok_or("Undo recovery journal is missing its recovery path")?;
    let phase = phase.ok_or("Undo recovery journal is missing its phase")?;
    if recovery.parent().map(normalized) != dest.parent().map(normalized) {
        return Err("Undo recovery file is outside the reviewed destination folder".into());
    }

    if phase == "verified" {
        match fs::symlink_metadata(&recovery) {
            Ok(_) => {
                let meta = super::super::file_safety::regular(&recovery)?;
                if super::super::scanner::stable_hash(&recovery, &meta)? != item.source_sha256 {
                    return preserve_changed_recovery(db, id, asset, &recovery);
                }
                fs::remove_file(&recovery).map_err(|error| {
                    format!("Verified undo recovery file could not be removed: {error}")
                })?;
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                // If removal completed before an interrupted database update, any new
                // destination now belongs to its writer and is left untouched.
                return finalize_undo(db, id, asset, item);
            }
            Err(error) => return Err(format!("Cannot inspect undo recovery file: {error}")),
        }
        return finalize_undo(db, id, asset, item);
    }

    if phase != "prepared" {
        return Err("Undo recovery journal has an unsupported phase".into());
    }
    match fs::symlink_metadata(&recovery) {
        Ok(_) => {}
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            match fs::symlink_metadata(&dest) {
                Ok(_) => {
                    checkpoint(UndoCheckpoint::BeforeQuarantine, &dest, &recovery)?;
                    fs::rename(&dest, &recovery).map_err(|error| {
                        format!("Could not preserve destination for undo: {error}")
                    })?;
                    checkpoint(UndoCheckpoint::AfterQuarantine, &dest, &recovery)?;
                }
                Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                    return finalize_undo(db, id, asset, item)
                }
                Err(error) => return Err(format!("Cannot inspect destination: {error}")),
            }
        }
        Err(error) => return Err(format!("Cannot inspect undo recovery path: {error}")),
    }

    let recovery_meta = super::super::file_safety::regular(&recovery)?;
    if super::super::scanner::stable_hash(&recovery, &recovery_meta)? != item.source_sha256 {
        return preserve_changed_recovery(db, id, asset, &recovery);
    }
    persist_undo_state(db, id, asset, &recovery, "verified", None)?;
    checkpoint(UndoCheckpoint::AfterVerification, &dest, &recovery)?;
    fs::remove_file(&recovery)
        .map_err(|error| format!("Verified undo recovery file could not be removed: {error}"))?;
    finalize_undo(db, id, asset, item)
}

#[tauri::command]
pub async fn prepare_file_copies(
    ids: Vec<i64>,
    destination_root: String,
    project_id: Option<i64>,
    rules: Option<OrganizationRules>,
    app: AppHandle,
) -> Result<CopyJournal, String> {
    tauri::async_runtime::spawn_blocking(move || {
        prepare(
            &app.state::<Database>().0,
            ids,
            destination_root,
            project_id,
            rules,
        )
    })
    .await
    .map_err(db_err)?
}

#[tauri::command]
pub async fn execute_file_copies(
    plan_id: i64,
    approved: bool,
    app: AppHandle,
) -> Result<CopyJournal, String> {
    if !approved {
        return Err("Explicit copy approval is required".into());
    }
    tauri::async_runtime::spawn_blocking(move || execute(&app.state::<Database>().0, plan_id))
        .await
        .map_err(db_err)?
}

#[tauri::command]
pub fn file_copy_journal(db: State<'_, Database>) -> Result<Vec<CopyJournal>, String> {
    let c = db.0.lock().map_err(db_err)?;
    copy_journals(&c)
}

#[tauri::command]
pub async fn review_file_copy(
    plan_id: i64,
    asset_id: i64,
    approved: bool,
    app: AppHandle,
) -> Result<CopyJournal, String> {
    if !approved {
        return Err("Explicit recovery approval is required".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        review(&app.state::<Database>().0, plan_id, asset_id)
    })
    .await
    .map_err(db_err)?
}

#[tauri::command]
pub async fn undo_file_copy(
    plan_id: i64,
    asset_id: i64,
    approved: bool,
    app: AppHandle,
) -> Result<CopyJournal, String> {
    if !approved {
        return Err("Explicit undo approval is required".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
        undo(&app.state::<Database>().0, plan_id, asset_id)
    })
    .await
    .map_err(db_err)?
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Error;
    static TEST_LOCK: Mutex<()> = Mutex::new(());
    struct Fixture {
        root: PathBuf,
        source: PathBuf,
        dest: PathBuf,
        destination_cleanup: Option<PathBuf>,
        db: Mutex<Connection>,
    }
    struct FailAfterBytes {
        file: fs::File,
        remaining: usize,
    }
    impl Write for FailAfterBytes {
        fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
            if self.remaining == 0 {
                return Err(Error::new(
                    std::io::ErrorKind::StorageFull,
                    "injected storage exhaustion",
                ));
            }
            let allowed = bytes.len().min(self.remaining);
            let written = self.file.write(&bytes[..allowed])?;
            self.remaining -= written;
            Ok(written)
        }

        fn flush(&mut self) -> std::io::Result<()> {
            self.file.flush()
        }
    }
    impl DurableWriter for FailAfterBytes {
        fn sync_all(&mut self) -> std::io::Result<()> {
            self.file.sync_all()
        }
    }
    impl Drop for Fixture {
        fn drop(&mut self) {
            drop(std::mem::replace(
                &mut self.db,
                Mutex::new(Connection::open_in_memory().unwrap()),
            ));
            let _ = fs::remove_dir_all(&self.root);
            if let Some(destination) = self.destination_cleanup.take() {
                let _ = fs::remove_dir_all(destination);
            }
        }
    }
    #[cfg(windows)]
    struct DenyWriteAcl {
        tool: PathBuf,
        path: PathBuf,
        active: bool,
    }
    #[cfg(windows)]
    impl DenyWriteAcl {
        fn new(path: &Path) -> Result<Self, String> {
            let system_root =
                std::env::var_os("SystemRoot").unwrap_or_else(|| "C:\\Windows".into());
            let tool = PathBuf::from(system_root)
                .join("System32")
                .join("icacls.exe");
            let guard = Self {
                tool,
                path: path.to_owned(),
                active: true,
            };
            let output = std::process::Command::new(&guard.tool)
                .arg(&guard.path)
                .args(["/deny", "*S-1-1-0:(OI)(CI)(W)"])
                .output()
                .map_err(db_err)?;
            if !output.status.success() {
                return Err(format!(
                    "icacls could not deny write access: {}",
                    String::from_utf8_lossy(&output.stderr)
                ));
            }
            Ok(guard)
        }

        fn clear(&mut self) -> Result<(), String> {
            let output = std::process::Command::new(&self.tool)
                .arg(&self.path)
                .args(["/remove:d", "*S-1-1-0"])
                .output()
                .map_err(db_err)?;
            if !output.status.success() {
                return Err(format!(
                    "icacls could not restore inherited permissions: {}",
                    String::from_utf8_lossy(&output.stderr)
                ));
            }
            self.active = false;
            Ok(())
        }
    }
    #[cfg(windows)]
    impl Drop for DenyWriteAcl {
        fn drop(&mut self) {
            if self.active {
                let _ = std::process::Command::new(&self.tool)
                    .arg(&self.path)
                    .args(["/remove:d", "*S-1-1-0"])
                    .output();
            }
        }
    }
    fn fixture() -> Fixture {
        let root = std::env::temp_dir().join(format!(
            "modelvault-copy-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap()
        ));
        fixture_at(root)
    }
    fn fixture_at(root: PathBuf) -> Fixture {
        fs::create_dir(&root).unwrap();
        let dest = root.join("destination");
        fs::create_dir(&dest).unwrap();
        let source_dir = root.join("source");
        fs::create_dir(&source_dir).unwrap();
        let source = source_dir.join("model.stl");
        fs::write(&source, b"original").unwrap();
        let meta = fs::metadata(&source).unwrap();
        let stamp = chrono::DateTime::<chrono::Utc>::from(meta.modified().unwrap()).to_rfc3339();
        let c = crate::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute("INSERT INTO assets(id,display_name) VALUES(1,'model')", [])
            .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,available) VALUES(1,1,1,?1,?2,?3,'stl',1)",
            params![source.to_string_lossy().as_ref(),meta.len() as i64,stamp]).unwrap();
        Fixture {
            root,
            source,
            dest,
            destination_cleanup: None,
            db: Mutex::new(c),
        }
    }
    fn prepare_fixture(f: &Fixture) -> CopyJournal {
        prepare(
            &f.db,
            vec![1],
            f.dest.to_string_lossy().into_owned(),
            None,
            None,
        )
        .unwrap()
    }
    fn reopen_catalog(f: &mut Fixture) {
        let previous =
            std::mem::replace(&mut f.db, Mutex::new(Connection::open_in_memory().unwrap()));
        drop(previous);
        f.db = Mutex::new(crate::initialize_db(&f.root.join("catalog.db")).unwrap());
    }
    #[test]
    #[ignore = "requires MODELVAULT_TEST_NETWORK_ROOT to point at an authorized disposable share"]
    fn network_share_copy_journal_recovers_interrupted_operations_and_undoes_safely() {
        let base = std::env::var_os("MODELVAULT_TEST_NETWORK_ROOT")
            .expect("set the explicitly authorized network test root");
        let base = PathBuf::from(base).canonicalize().unwrap();
        let root = base.join(format!(
            "modelvault-copy-network-test-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap()
        ));
        let payload = vec![0x5a; 16 * 1024 * 1024];
        let mut f = fixture_at(root);
        assert!(f.root.canonicalize().unwrap().starts_with(&base));
        let target = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("target");
        let local_destination = target.join(format!(
            "modelvault-copy-network-destination-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap()
        ));
        fs::create_dir(&local_destination).unwrap();
        f.dest = local_destination.clone();
        f.destination_cleanup = Some(local_destination.clone());
        let canonical_target = target.canonicalize().unwrap();
        let canonical_destination = local_destination.canonicalize().unwrap();
        assert!(canonical_destination.starts_with(canonical_target));
        assert!(!canonical_destination.starts_with(&base));
        fs::write(&f.source, &payload).unwrap();
        {
            let c = f.db.lock().unwrap();
            let metadata = fs::metadata(&f.source).unwrap();
            let modified =
                chrono::DateTime::<chrono::Utc>::from(metadata.modified().unwrap()).to_rfc3339();
            c.execute(
                "UPDATE file_locations SET size_bytes=?1,modified_at=?2 WHERE asset_id=1 AND path=?3",
                params![metadata.len() as i64, modified, f.source.to_string_lossy()],
            )
            .unwrap();
        }

        let journal = prepare_fixture(&f);
        let unavailable_source = f.root.join("model.stl.offline");
        fs::rename(&f.source, &unavailable_source).unwrap();
        let unavailable = execute(&f.db, journal.id).unwrap();
        assert_eq!(unavailable.items[0].status, "failed");
        assert!(!f.dest.join("model.stl").exists());
        fs::rename(&unavailable_source, &f.source).unwrap();

        let partial = execute_with(&f.db, journal.id, |_, _, item| {
            fs::write(&item.destination_path, &payload[..1024]).unwrap();
            Err("Injected interrupted network transfer".into())
        })
        .unwrap();
        assert_eq!(partial.items[0].status, "review");
        assert_eq!(fs::metadata(&f.source).unwrap().len(), payload.len() as u64);
        assert!(review(&f.db, journal.id, 1).is_err());
        fs::remove_file(f.dest.join("model.stl")).unwrap();

        let started = std::time::Instant::now();
        let completed = execute(&f.db, journal.id).unwrap();
        eprintln!(
            "16 MiB network-to-local cross-volume copy and verification took {:?}",
            started.elapsed()
        );
        assert_eq!(completed.status, "complete");
        assert_eq!(fs::read(f.dest.join("model.stl")).unwrap(), payload);
        assert!(f.source.exists());

        let undone = undo(&f.db, journal.id, 1).unwrap();
        assert_eq!(undone.status, "undone");
        assert!(f.source.exists());
        assert!(!f.dest.join("model.stl").exists());
    }
    #[cfg(windows)]
    #[test]
    #[ignore = "requires MODELVAULT_TEST_NETWORK_ROOT and share ACL enforcement"]
    fn network_destination_permission_denial_is_journaled_and_retryable() {
        let _guard = TEST_LOCK.lock().unwrap();
        let base = std::env::var_os("MODELVAULT_TEST_NETWORK_ROOT")
            .expect("set the explicitly authorized network test root");
        let base = PathBuf::from(base).canonicalize().unwrap();
        let destination = base.join(format!(
            "modelvault-copy-permission-test-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap()
        ));
        let mut f = fixture();
        fs::create_dir(&destination).unwrap();
        f.dest = destination.clone();
        f.destination_cleanup = Some(destination.clone());
        assert!(destination.canonicalize().unwrap().starts_with(&base));

        let journal = prepare_fixture(&f);
        let mut denied = DenyWriteAcl::new(&destination).unwrap();
        let failure = execute(&f.db, journal.id).unwrap();
        assert_eq!(failure.items[0].status, "failed");
        assert!(failure.items[0].error.is_some());
        assert!(!destination.join("model.stl").exists());
        assert_eq!(fs::read(&f.source).unwrap(), b"original");

        denied.clear().unwrap();
        let competing = b"created by another network writer";
        let raced = execute_with(&f.db, journal.id, |db, journal, item| {
            copy_one_with(db, journal, item, || {
                fs::write(&item.destination_path, competing).map_err(db_err)
            })
        })
        .unwrap();
        assert_eq!(raced.items[0].status, "review");
        assert_eq!(fs::read(destination.join("model.stl")).unwrap(), competing);
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
        assert!(review(&f.db, journal.id, 1).is_err());
        fs::remove_file(destination.join("model.stl")).unwrap();
        let retry = execute(&f.db, journal.id).unwrap();
        assert_eq!(retry.status, "complete");
        assert_eq!(
            fs::read(destination.join("model.stl")).unwrap(),
            b"original"
        );
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
        assert_eq!(undo(&f.db, journal.id, 1).unwrap().status, "undone");
        assert!(!destination.join("model.stl").exists());

        fs::remove_dir_all(&destination).unwrap();
        f.destination_cleanup = None;
        assert!(!destination.exists());
    }
    #[cfg(windows)]
    fn create_directory_junction(link: &Path, target: &Path) -> Result<(), String> {
        let output = std::process::Command::new("powershell.exe")
            .args([
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "New-Item -ItemType Junction -Path $env:MV_TEST_LINK -Target $env:MV_TEST_TARGET -ErrorAction Stop | Out-Null",
            ])
            .env("MV_TEST_LINK", link)
            .env("MV_TEST_TARGET", target)
            .output()
            .map_err(|error| error.to_string())?;
        if output.status.success() {
            Ok(())
        } else {
            Err(format!(
                "{}{}",
                String::from_utf8_lossy(&output.stdout),
                String::from_utf8_lossy(&output.stderr)
            ))
        }
    }
    #[test]
    fn copy_preserves_source_and_asset_identity() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        let result = execute(&f.db, journal.id).unwrap();
        assert_eq!(result.status, "complete");
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
        assert_eq!(fs::read(f.dest.join("model.stl")).unwrap(), b"original");
        let asset: i64 =
            f.db.lock()
                .unwrap()
                .query_row(
                    "SELECT asset_id FROM file_locations WHERE path=?1",
                    [&journal.items[0].destination_path],
                    |r| r.get(0),
                )
                .unwrap();
        assert_eq!(asset, 1);
        assert_eq!(undo(&f.db, journal.id, 1).unwrap().status, "undone");
        assert!(f.source.exists());
        assert!(!f.dest.join("model.stl").exists());
    }
    #[test]
    fn storage_exhaustion_during_copy_preserves_partial_output_for_review_and_retry() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut f = fixture();
        let journal = prepare_fixture(&f);
        let result = execute_with(&f.db, journal.id, |_, _, item| {
            copy_one_with_writer(
                &f.db,
                &journal,
                item,
                || Ok(()),
                |destination| {
                    let file = fs::OpenOptions::new()
                        .write(true)
                        .create_new(true)
                        .open(destination)
                        .map_err(db_err)?;
                    Ok(FailAfterBytes { file, remaining: 3 })
                },
            )
        })
        .unwrap();
        assert_eq!(result.items[0].status, "review");
        reopen_catalog(&mut f);
        let recovered = read_journal(&f.db.lock().unwrap(), journal.id).unwrap();
        assert_eq!(recovered.items[0].status, "review");
        assert!(recovered.items[0]
            .error
            .as_deref()
            .is_some_and(|message| message.contains("storage exhaustion")));
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
        assert_eq!(fs::read(f.dest.join("model.stl")).unwrap(), b"ori");
        assert!(review(&f.db, journal.id, 1).is_err());

        fs::remove_file(f.dest.join("model.stl")).unwrap();
        assert_eq!(execute(&f.db, journal.id).unwrap().status, "complete");
        assert_eq!(fs::read(f.dest.join("model.stl")).unwrap(), b"original");
        assert_eq!(undo(&f.db, journal.id, 1).unwrap().status, "undone");
        assert!(f.source.exists());
        assert!(!f.dest.join("model.stl").exists());
    }
    #[test]
    fn injected_unavailable_destination_can_be_retried() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        for error in ["Injected permission denied", "Injected network unavailable"] {
            let result = execute_with(&f.db, journal.id, |_, _, _| Err(error.into())).unwrap();
            assert_eq!(result.items[0].status, "failed");
            assert_eq!(fs::read(&f.source).unwrap(), b"original");
            assert!(!f.dest.join("model.stl").exists());
        }
        assert_eq!(execute(&f.db, journal.id).unwrap().status, "complete");
    }
    #[test]
    fn collisions_and_changed_sources_never_overwrite() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        fs::write(f.dest.join("model.stl"), b"other").unwrap();
        assert_eq!(
            execute(&f.db, journal.id).unwrap().items[0].status,
            "review"
        );
        assert_eq!(fs::read(f.dest.join("model.stl")).unwrap(), b"other");
        assert!(review(&f.db, journal.id, 1).is_err());
        fs::remove_file(f.dest.join("model.stl")).unwrap();
        fs::write(&f.source, b"changed!").unwrap();
        assert_eq!(
            execute(&f.db, journal.id).unwrap().items[0].status,
            "failed"
        );
        assert!(!f.dest.join("model.stl").exists());
    }
    #[test]
    fn source_changed_after_review_with_same_size_and_timestamp_is_rejected() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        let reviewed_modified = fs::metadata(&f.source).unwrap().modified().unwrap();
        let changed = b"origina!";
        assert_eq!(
            changed.len(),
            fs::metadata(&f.source).unwrap().len() as usize
        );

        let result = execute_with(&f.db, journal.id, |db, journal, item| {
            copy_one_with(db, journal, item, || {
                // Simulate an external writer changing the source after the
                // verified pre-copy read, while preserving both metadata keys
                // that could otherwise make the replacement look unchanged.
                fs::write(&f.source, changed).map_err(db_err)?;
                fs::File::options()
                    .write(true)
                    .open(&f.source)
                    .and_then(|file| {
                        file.set_times(std::fs::FileTimes::new().set_modified(reviewed_modified))
                    })
                    .map_err(db_err)
            })
        })
        .unwrap();

        assert_eq!(result.items[0].status, "review");
        assert_eq!(fs::metadata(&f.source).unwrap().len(), changed.len() as u64);
        assert_eq!(
            fs::metadata(&f.source).unwrap().modified().unwrap(),
            reviewed_modified
        );
        assert_eq!(fs::read(&f.source).unwrap(), changed);
        assert_eq!(fs::read(f.dest.join("model.stl")).unwrap(), changed);
        assert!(review(&f.db, journal.id, 1).is_err());
        assert!(f.source.exists());
    }
    #[test]
    fn competing_writer_after_catalog_check_is_preserved_for_review() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        let competing = b"created by another writer";
        let raced = execute_with(&f.db, journal.id, |db, journal, item| {
            copy_one_with(db, journal, item, || {
                fs::write(&item.destination_path, competing).map_err(db_err)
            })
        })
        .unwrap();

        assert_eq!(raced.items[0].status, "review");
        assert_eq!(
            fs::read(&journal.items[0].destination_path).unwrap(),
            competing
        );
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
        assert!(review(&f.db, journal.id, 1).is_err());

        fs::remove_file(&journal.items[0].destination_path).unwrap();
        assert_eq!(execute(&f.db, journal.id).unwrap().status, "complete");
        assert_eq!(
            fs::read(&journal.items[0].destination_path).unwrap(),
            b"original"
        );
        assert_eq!(undo(&f.db, journal.id, 1).unwrap().status, "undone");
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
    }
    #[cfg(windows)]
    #[test]
    fn destination_junction_swap_after_review_is_rejected() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        let original_destination = f.root.join("destination-before-swap");
        let redirected_destination = f.root.join("redirected-destination");
        fs::create_dir(&redirected_destination).unwrap();
        fs::rename(&f.dest, &original_destination).unwrap();
        if let Err(error) = create_directory_junction(&f.dest, &redirected_destination) {
            let _ = fs::rename(&original_destination, &f.dest);
            if error.to_ascii_lowercase().contains("access is denied")
                || error.to_ascii_lowercase().contains("access denied")
            {
                eprintln!(
                    "SKIPPED: Windows denied creation of the disposable destination junction"
                );
                return;
            }
            panic!("Could not create a disposable destination junction: {error}");
        }

        let result = execute(&f.db, journal.id).unwrap();
        assert_eq!(result.items[0].status, "failed");
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
        assert!(!redirected_destination.join("model.stl").exists());
        fs::remove_dir(&f.dest).unwrap();
    }
    #[cfg(windows)]
    #[test]
    fn destination_junction_swap_before_output_creation_is_rejected() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        let original_destination = f.root.join("destination-before-copy-swap");
        let redirected_destination = f.root.join("redirected-before-copy");
        fs::create_dir(&redirected_destination).unwrap();
        let mut fixture_error = None;

        let result = execute_with(&f.db, journal.id, |db, journal, item| {
            copy_one_with(db, journal, item, || {
                fs::rename(&f.dest, &original_destination).map_err(db_err)?;
                if let Err(error) = create_directory_junction(&f.dest, &redirected_destination) {
                    fs::rename(&original_destination, &f.dest).map_err(db_err)?;
                    fixture_error = Some(error.clone());
                    return Err(error);
                }
                Ok(())
            })
        })
        .unwrap();

        if let Some(error) = fixture_error {
            if error.to_ascii_lowercase().contains("access is denied")
                || error.to_ascii_lowercase().contains("access denied")
            {
                eprintln!(
                    "SKIPPED: Windows denied creation of the disposable destination junction"
                );
                return;
            }
            panic!("Could not create a disposable destination junction: {error}");
        }
        assert_eq!(result.items[0].status, "failed");
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
        assert!(!redirected_destination.join("model.stl").exists());
        fs::remove_dir(&f.dest).unwrap();
        fs::rename(&original_destination, &f.dest).unwrap();
    }
    #[cfg(windows)]
    #[test]
    fn destination_ancestor_handles_prevent_directory_replacement() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let held = hold_destination_ancestors(&f.dest.join("model.stl")).unwrap();
        let moved = f.root.join("destination-after-release");
        assert!(fs::rename(&f.dest, &moved).is_err());
        drop(held);
        fs::rename(&f.dest, &moved).unwrap();
        fs::rename(&moved, &f.dest).unwrap();
    }
    #[cfg(windows)]
    #[test]
    fn verified_review_holds_destination_ancestors_until_catalog_update() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        let output = f.dest.join("model.stl");
        fs::write(&output, b"original").unwrap();
        set_item(&f.db, journal.id, 1, "review", None).unwrap();
        let moved = f.root.join("destination-during-review");

        let result = review_with(&f.db, journal.id, 1, || {
            assert!(fs::rename(&f.dest, &moved).is_err());
            Ok(())
        })
        .unwrap();

        assert_eq!(result.items[0].status, "complete");
        fs::rename(&f.dest, &moved).unwrap();
        fs::rename(&moved, &f.dest).unwrap();
    }
    #[cfg(windows)]
    #[test]
    fn undo_holds_destination_ancestors_through_quarantine_and_removal() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        execute(&f.db, journal.id).unwrap();
        let moved = f.root.join("destination-during-undo");

        let result = undo_with(&f.db, journal.id, 1, |checkpoint, _, _| {
            if checkpoint == UndoCheckpoint::BeforeQuarantine {
                assert!(fs::rename(&f.dest, &moved).is_err());
            }
            Ok(())
        })
        .unwrap();

        assert_eq!(result.status, "undone");
        assert!(!f.dest.join("model.stl").exists());
        fs::rename(&f.dest, &moved).unwrap();
        fs::rename(&moved, &f.dest).unwrap();
    }
    #[test]
    fn undo_refuses_recovery_path_outside_reviewed_destination_folder() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        execute(&f.db, journal.id).unwrap();
        let interrupted = undo_with(&f.db, journal.id, 1, |checkpoint, _, _| {
            if checkpoint == UndoCheckpoint::AfterQuarantine {
                return Err("injected interruption".into());
            }
            Ok(())
        });
        assert!(interrupted.is_err());
        let recovery: String = f
            .db
            .lock()
            .unwrap()
            .query_row(
                "SELECT undo_recovery_path FROM file_copy_items WHERE plan_id=?1 AND asset_id=1",
                [journal.id],
                |row| row.get(0),
            )
            .unwrap();
        assert!(Path::new(&recovery).exists());

        let unrelated = f.root.join("unrelated-recovery-file");
        fs::write(&unrelated, b"preserve this file").unwrap();
        f.db.lock()
            .unwrap()
            .execute(
                "UPDATE file_copy_items SET undo_recovery_path=?3 WHERE plan_id=?1 AND asset_id=?2",
                params![journal.id, 1, unrelated.to_string_lossy()],
            )
            .unwrap();

        let error = undo(&f.db, journal.id, 1).unwrap_err();
        assert!(error.contains("outside the reviewed destination folder"));
        assert_eq!(fs::read(&unrelated).unwrap(), b"preserve this file");
        assert!(Path::new(&recovery).exists());
        assert!(!f.dest.join("model.stl").exists());
    }
    #[cfg(windows)]
    #[test]
    fn source_directory_junction_swap_after_review_is_rejected() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        let source_directory = f.source.parent().unwrap().to_path_buf();
        let original_directory = f.root.join("source-original");
        let redirected_directory = f.root.join("redirected-source");
        fs::create_dir(&redirected_directory).unwrap();
        fs::write(redirected_directory.join("model.stl"), b"original").unwrap();
        fs::rename(&source_directory, &original_directory).unwrap();

        if let Err(error) = create_directory_junction(&source_directory, &redirected_directory) {
            fs::rename(&original_directory, &source_directory).unwrap();
            let lower = error.to_ascii_lowercase();
            if lower.contains("access is denied") || lower.contains("access denied") {
                eprintln!("SKIPPED: Windows denied creation of the disposable source junction");
                return;
            }
            panic!("Could not create a disposable source junction: {error}");
        }

        let result = execute(&f.db, journal.id).unwrap();
        assert_eq!(result.items[0].status, "failed");
        assert!(!f.dest.join("model.stl").exists());
        assert_eq!(
            fs::read(original_directory.join("model.stl")).unwrap(),
            b"original"
        );
        assert_eq!(
            fs::read(redirected_directory.join("model.stl")).unwrap(),
            b"original"
        );

        fs::remove_dir(&source_directory).unwrap();
        fs::rename(&original_directory, &source_directory).unwrap();
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
    }
    #[test]
    fn interrupted_output_requires_explicit_verified_review() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut f = fixture();
        let journal = prepare_fixture(&f);
        fs::write(f.dest.join("model.stl"), b"original").unwrap();
        set_item(&f.db, journal.id, 1, "copying", None).unwrap();
        reopen_catalog(&mut f);
        assert_eq!(
            execute(&f.db, journal.id).unwrap().items[0].status,
            "review"
        );
        assert_eq!(review(&f.db, journal.id, 1).unwrap().status, "complete");
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
    }
    #[test]
    fn interrupted_partial_output_survives_catalog_reopen_and_requires_retry() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut f = fixture();
        let journal = prepare_fixture(&f);
        let partial = b"ori";
        let output = f.dest.join("model.stl");
        fs::write(&output, partial).unwrap();
        set_item(&f.db, journal.id, 1, "copying", None).unwrap();
        reopen_catalog(&mut f);

        let recovered = execute(&f.db, journal.id).unwrap();
        assert_eq!(recovered.items[0].status, "review");
        assert_eq!(fs::read(&output).unwrap(), partial);
        assert!(review(&f.db, journal.id, 1).is_err());
        assert_eq!(fs::read(&f.source).unwrap(), b"original");

        fs::remove_file(&output).unwrap();
        assert_eq!(execute(&f.db, journal.id).unwrap().status, "complete");
        assert_eq!(fs::read(&output).unwrap(), b"original");
        assert_eq!(undo(&f.db, journal.id, 1).unwrap().status, "undone");
        assert!(f.source.exists());
        assert!(!output.exists());
    }
    #[test]
    fn undo_can_retry_after_destination_folder_returns() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        execute(&f.db, journal.id).unwrap();
        let offline = f.root.join("destination-temporarily-unavailable");
        fs::rename(&f.dest, &offline).unwrap();

        assert!(undo(&f.db, journal.id, 1).is_err());
        assert_eq!(fs::read(offline.join("model.stl")).unwrap(), b"original");
        assert_eq!(
            read_journal(&f.db.lock().unwrap(), journal.id)
                .unwrap()
                .items[0]
                .status,
            "complete"
        );
        assert_eq!(fs::read(&f.source).unwrap(), b"original");

        fs::rename(&offline, &f.dest).unwrap();
        let undone = undo(&f.db, journal.id, 1).unwrap();
        assert_eq!(undone.status, "undone");
        assert!(!f.dest.join("model.stl").exists());
        assert_eq!(fs::read(&f.source).unwrap(), b"original");
    }
    #[test]
    fn undo_preserves_changed_output_and_missing_original() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        execute(&f.db, journal.id).unwrap();
        let output = f.dest.join("model.stl");
        fs::write(&output, b"modified").unwrap();
        assert!(undo(&f.db, journal.id, 1).is_err());
        assert_eq!(fs::read(&output).unwrap(), b"modified");
        fs::write(&output, b"original").unwrap();
        fs::remove_file(&f.source).unwrap();
        assert!(undo(&f.db, journal.id, 1).is_err());
        assert!(output.exists());
    }
    #[test]
    fn undo_preserves_destination_replaced_after_content_verification() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        execute(&f.db, journal.id).unwrap();
        let output = f.dest.join("model.stl");
        let result = undo_with(&f.db, journal.id, 1, |checkpoint, destination, _| {
            if checkpoint == UndoCheckpoint::AfterVerification {
                fs::write(destination, b"competing writer").map_err(db_err)?;
            }
            Ok(())
        })
        .unwrap();

        assert_eq!(result.items[0].status, "undone");
        assert_eq!(fs::read(&output).unwrap(), b"competing writer");
        assert!(result.items[0].undo_recovery_path.is_none());
    }
    #[test]
    fn undo_quarantines_replacement_after_initial_check() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        execute(&f.db, journal.id).unwrap();
        let output = f.dest.join("model.stl");
        let error = undo_with(&f.db, journal.id, 1, |checkpoint, destination, _| {
            if checkpoint == UndoCheckpoint::BeforeQuarantine {
                fs::write(destination, b"replaced after check").map_err(db_err)?;
            }
            Ok(())
        })
        .unwrap_err();

        assert!(error.contains("destination content changed"), "{error}");
        assert!(!output.exists());
        let recovered = read_journal(&f.db.lock().unwrap(), journal.id).unwrap();
        assert_eq!(recovered.items[0].status, "undoing");
        let recovery = recovered.items[0].undo_recovery_path.as_ref().unwrap();
        assert_eq!(fs::read(recovery).unwrap(), b"replaced after check");
    }
    #[test]
    fn interrupted_undo_resumes_from_quarantined_and_verified_phases() {
        for interrupted_at in [
            UndoCheckpoint::AfterQuarantine,
            UndoCheckpoint::AfterVerification,
        ] {
            let _guard = TEST_LOCK.lock().unwrap();
            let f = fixture();
            let journal = prepare_fixture(&f);
            execute(&f.db, journal.id).unwrap();
            let error = undo_with(&f.db, journal.id, 1, |checkpoint, _, _| {
                if checkpoint == interrupted_at {
                    return Err("injected interruption".into());
                }
                Ok(())
            })
            .unwrap_err();
            assert_eq!(error, "injected interruption");
            let interrupted = read_journal(&f.db.lock().unwrap(), journal.id).unwrap();
            assert_eq!(interrupted.items[0].status, "undoing");
            assert!(interrupted.items[0].undo_recovery_path.is_some());

            let resumed = undo(&f.db, journal.id, 1).unwrap();
            assert_eq!(resumed.items[0].status, "undone");
            assert!(!f.dest.join("model.stl").exists());
            assert!(resumed.items[0].undo_recovery_path.is_none());
        }
    }
    #[test]
    fn verified_undo_recovery_finishes_after_catalog_location_changes() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        execute(&f.db, journal.id).unwrap();
        let error = undo_with(&f.db, journal.id, 1, |checkpoint, _, _| {
            if checkpoint == UndoCheckpoint::AfterVerification {
                f.db.lock()
                    .map_err(db_err)?
                    .execute(
                        "DELETE FROM file_locations WHERE path=?1",
                        [&journal.items[0].destination_path],
                    )
                    .map_err(db_err)?;
                return Err("injected interruption after catalog change".into());
            }
            Ok(())
        })
        .unwrap_err();
        assert_eq!(error, "injected interruption after catalog change");

        let resumed = undo(&f.db, journal.id, 1).unwrap();
        assert_eq!(resumed.items[0].status, "undone");
        assert!(!f.dest.join("model.stl").exists());
    }
    #[test]
    fn unresolved_undo_journal_remains_visible_after_recent_history_limit() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare_fixture(&f);
        execute(&f.db, journal.id).unwrap();
        let error = undo_with(&f.db, journal.id, 1, |checkpoint, _, _| {
            if checkpoint == UndoCheckpoint::AfterQuarantine {
                return Err("injected interruption".into());
            }
            Ok(())
        })
        .unwrap_err();
        assert_eq!(error, "injected interruption");

        {
            let c = f.db.lock().unwrap();
            for _ in 0..21 {
                c.execute(
                    "INSERT INTO file_copy_plans(destination_root,folder_rule,status) VALUES(?1,'flat','complete')",
                    [f.dest.to_string_lossy().as_ref()],
                )
                .unwrap();
            }
        }
        let history = copy_journals(&f.db.lock().unwrap()).unwrap();
        assert!(history.iter().any(|entry| entry.id == journal.id));
        assert!(history.len() >= 21);
        let resumed = undo(&f.db, journal.id, 1).unwrap();
        assert_eq!(resumed.items[0].status, "undone");
    }
    #[test]
    fn reviewed_rules_determine_safe_destination() {
        let _guard = TEST_LOCK.lock().unwrap();
        let f = fixture();
        let journal = prepare(
            &f.db,
            vec![1],
            f.dest.to_string_lossy().into_owned(),
            None,
            Some(OrganizationRules {
                filename: "id_original".into(),
                folder: "format".into(),
            }),
        )
        .unwrap();
        let expected_destination = resolve_destination_root(&f.dest.to_string_lossy())
            .unwrap()
            .join("stl")
            .join("1_model.stl");
        assert_eq!(
            normalized(Path::new(&journal.items[0].destination_path)),
            normalized(&expected_destination),
            "destination should match under the canonical destination root"
        );
        assert_eq!(execute(&f.db, journal.id).unwrap().status, "complete");
        assert!(f.dest.join("stl").join("1_model.stl").exists());
        assert!(prepare(
            &f.db,
            vec![1],
            f.dest.to_string_lossy().into_owned(),
            None,
            Some(OrganizationRules {
                filename: "original".into(),
                folder: "../escape".into()
            })
        )
        .is_err());
    }
}
