use super::{db_err, Database};
use rusqlite::params;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::{collections::BTreeMap, io::Read, path::Path};
use tauri::{AppHandle, Manager, State};
#[derive(Serialize)]
pub struct ArchiveReport {
    hashed: usize,
    skipped: usize,
    errors: Vec<String>,
    next_after: Option<i64>,
}
#[tauri::command]
pub async fn hash_archive_members(after: i64, app: AppHandle) -> Result<ArchiveReport, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let db = app.state::<Database>();
        let row: Option<(i64, i64)> = {
            use rusqlite::OptionalExtension;
            let c = db.0.lock().map_err(db_err)?;
            c.query_row("SELECT f.id,f.asset_id FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.id>?1 AND f.available=1 AND s.enabled=1 AND f.format IN ('zip','7z','rar') ORDER BY f.id LIMIT 1", [after], |r| Ok((r.get(0)?,r.get(1)?))).optional().map_err(db_err)?
        };
        let mut report = ArchiveReport { hashed: 0, skipped: 0, errors: vec![], next_after: row.map(|r| r.0) };
        if let Some((location_id, asset_id)) = row {
            let result = hash_archive(&db.0, asset_id, location_id, &mut report);
            if let Err(error) = result {
                report.errors.push(error);
            }
        }
        Ok(report)
    }).await.map_err(db_err)?
}

fn hash_archive(
    db: &std::sync::Mutex<rusqlite::Connection>,
    asset_id: i64,
    location_id: i64,
    report: &mut ArchiveReport,
) -> Result<(), String> {
    let snapshot = super::archive_catalog::snapshot(db, asset_id)?;
    if snapshot.location_id != location_id {
        return Err("Archive has multiple locations; use its primary location".into());
    }
    super::archive_catalog::ensure_snapshot(db, asset_id, &snapshot)?;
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
        let mut archive =
            zip::ZipArchive::new(std::fs::File::open(&snapshot.path).map_err(db_err)?)
                .map_err(db_err)?;
        if archive.len() > 10000 {
            return Err("Archive entry limit exceeded".into());
        }
        for index in 0..archive.len() {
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
            let mut hasher = Sha256::new();
            let copied = std::io::copy(
                &mut (&mut entry).take(MEMBER_LIMIT + 1),
                &mut HashWriter(&mut hasher),
            )
            .map_err(db_err)?;
            if copied != size {
                return Err("Archive member size mismatch".into());
            }
            pending.push((index as i64, name, size, format!("{:x}", hasher.finalize())));
        }
    } else {
        let members = super::archive_catalog::list_external(&snapshot.path)?;
        for member in &members {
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
            let bytes = super::archive_catalog::run_external(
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
        }
    }
    // Publish a bounded batch only after the complete source has been reverified.
    super::archive_catalog::verify_snapshot(&snapshot)?;
    let mut c = db.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let current: bool = tx.query_row("SELECT EXISTS(SELECT 1 FROM file_locations f JOIN archive_index_state s ON s.asset_id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE f.id=?1 AND f.path=?2 AND f.available=1 AND src.enabled=1 AND s.source_sha256=?3)",params![location_id,snapshot.path,snapshot.sha256],|r|r.get(0)).map_err(db_err)?;
    if !current {
        return Err("Archive catalog changed during hashing".into());
    }
    for (index, name, size, hash) in &pending {
        tx.execute("INSERT OR REPLACE INTO archive_member_hashes(location_id,entry_index,archive_size,archive_modified,name,size_bytes,sha256,archive_sha256) VALUES(?1,?2,?3,?4,?5,?6,?7,?8)",params![location_id,index,snapshot.size,snapshot.modified,name,*size as i64,hash,snapshot.sha256]).map_err(db_err)?;
    }
    tx.commit().map_err(db_err)?;
    report.hashed += pending.len();
    Ok(())
}

struct HashWriter<'a>(&'a mut Sha256);
impl std::io::Write for HashWriter<'_> {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        self.0.update(bytes);
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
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
    format!(
        "{}/",
        s.trim()
            .replace('\\', "/")
            .trim_end_matches('/')
            .to_lowercase()
    )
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
        let prefix = normalize_folder("C:/lib/ΔΕΔΟΜΈΝΑ/ÉTAGE");
        let mut statement = connection.prepare(FOLDER_HASH_QUERY).unwrap();
        let hashes = statement
            .query_map([prefix], |row| row.get::<_, String>(0))
            .unwrap()
            .collect::<Result<Vec<_>, _>>()
            .unwrap();
        assert_eq!(hashes, vec!["inside"]);
    }
}
