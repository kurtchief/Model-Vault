use super::{db_err, Database};
use rusqlite::params;
use serde::Serialize;
use tauri::State;
// Keep this version in sync with geometryAlgorithm in src/GeometryFingerprint.ts.
const GEOMETRY_ALGORITHM: i64 = 3;
const GEOMETRY_EDGE_BIN_COUNT: usize = 32;
const GEOMETRY_MOMENT_FEATURE_COUNT: usize = 4;
const GEOMETRY_DESCRIPTOR_LENGTH: usize = GEOMETRY_EDGE_BIN_COUNT + GEOMETRY_MOMENT_FEATURE_COUNT;
const GEOMETRY_MOMENT_SENSITIVITY: f64 = 10.0;

fn supported_geometry_format(format: &str) -> bool {
    matches!(format, "stl" | "obj" | "ply" | "off" | "3mf" | "amf")
}
#[derive(Serialize)]
pub struct Candidate {
    location_id: i64,
    id: i64,
    name: String,
    path: String,
    format: String,
    size_bytes: i64,
    modified_at: String,
}
const GEOMETRY_REFERENCE_SEARCH_SQL: &str = "SELECT f.id,a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at FROM geometry_fingerprints g JOIN file_locations f ON f.id=g.location_id JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE g.algorithm=?1 AND g.source_sha256<>'' AND f.available=1 AND src.enabled=1 AND g.size_bytes=f.size_bytes AND g.modified_at=f.modified_at AND g.format=f.format AND f.id>?2 AND (instr(unicode_lower(a.display_name),unicode_lower(?3))>0 OR instr(unicode_lower(f.path),unicode_lower(?3))>0 OR ?3='') ORDER BY f.id LIMIT 101";
fn geometry_candidates_for_version(
    c: &rusqlite::Connection,
    after: i64,
    algorithm: i64,
) -> Result<Vec<Candidate>, String> {
    let mut s=c.prepare("SELECT f.id,a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE f.id>?1 AND f.available=1 AND src.enabled=1 AND f.format IN ('stl','obj','ply','off','3mf','amf') AND f.size_bytes BETWEEN 1 AND 67108864 AND f.modified_at IS NOT NULL AND NOT EXISTS(SELECT 1 FROM geometry_fingerprints g WHERE g.location_id=f.id AND g.algorithm=?2 AND g.size_bytes=f.size_bytes AND g.modified_at=f.modified_at AND g.format=f.format AND g.source_sha256<>'') AND NOT EXISTS(SELECT 1 FROM geometry_analysis_failures e WHERE e.location_id=f.id AND e.algorithm=?2 AND e.size_bytes=f.size_bytes AND e.modified_at=f.modified_at AND e.format=f.format) ORDER BY f.id LIMIT 16").map_err(db_err)?;
    let rows = s
        .query_map(params![after, algorithm], |r| {
            Ok(Candidate {
                location_id: r.get(0)?,
                id: r.get(1)?,
                name: r.get(2)?,
                path: r.get(3)?,
                format: r.get(4)?,
                size_bytes: r.get(5)?,
                modified_at: r.get(6)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn geometry_candidates(after: i64, db: State<'_, Database>) -> Result<Vec<Candidate>, String> {
    let c = db.0.lock().map_err(db_err)?;
    geometry_candidates_for_version(&c, after, GEOMETRY_ALGORITHM)
}
#[tauri::command]
pub async fn geometry_bytes(
    location_id: i64,
    size_bytes: i64,
    modified_at: String,
    db: State<'_, Database>,
) -> Result<tauri::ipc::Response, String> {
    let path: String = {
        let c = db.0.lock().map_err(db_err)?;
        c.query_row("SELECT f.path FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.id=?1 AND f.size_bytes=?2 AND f.modified_at=?3 AND f.available=1 AND s.enabled=1 AND f.format IN ('stl','obj','ply','off','3mf','amf')",params![location_id,size_bytes,modified_at],|r|r.get(0)).map_err(db_err)?
    };
    tauri::async_runtime::spawn_blocking(move || {
        use std::{fs, io::Read};
        let before = super::file_safety::regular(std::path::Path::new(&path))?;
        let stamp = before
            .modified()
            .ok()
            .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
        if before.len() > 67108864
            || before.len() as i64 != size_bytes
            || stamp.as_deref() != Some(modified_at.as_str())
        {
            return Err("File changed; rescan source".into());
        }
        let mut file = fs::File::open(&path).map_err(db_err)?;
        let opened = file.metadata().map_err(db_err)?;
        if !super::file_safety::unchanged(&before, &opened) {
            return Err("File changed before analysis read".into());
        }
        let mut bytes = Vec::new();
        file.by_ref()
            .take(67108865)
            .read_to_end(&mut bytes)
            .map_err(db_err)?;
        let after_open = file.metadata().map_err(db_err)?;
        let after_path = super::file_safety::regular(std::path::Path::new(&path))?;
        if bytes.len() as i64 != size_bytes
            || !super::file_safety::unchanged(&before, &after_open)
            || !super::file_safety::unchanged(&before, &after_path)
        {
            return Err("File changed during analysis read".into());
        }
        Ok(tauri::ipc::Response::new(bytes))
    })
    .await
    .map_err(db_err)?
}

#[cfg(test)]
mod failure_identity_tests {
    use super::valid_geometry_failure_identity;
    #[test]
    fn failure_cache_requires_a_bounded_supported_source_and_sha256() {
        let hash = "a".repeat(64);
        assert!(valid_geometry_failure_identity(1, "stl", &hash));
        assert!(valid_geometry_failure_identity(1, "amf", &hash));
        assert!(!valid_geometry_failure_identity(1, "stl", ""));
        assert!(!valid_geometry_failure_identity(0, "stl", &hash));
        assert!(!valid_geometry_failure_identity(67108865, "stl", &hash));
        assert!(!valid_geometry_failure_identity(1, "zip", &hash));
        assert!(!valid_geometry_failure_identity(1, "AMF", &hash));
        assert!(!valid_geometry_failure_identity(1, "stl", &"A".repeat(64)));
    }
}
fn geometry_source_snapshot(
    db: &Database,
    location_id: i64,
    size_bytes: i64,
    modified_at: &str,
    format: &str,
) -> Result<(String, String), String> {
    if !(1..=67108864).contains(&size_bytes) || !supported_geometry_format(format) {
        return Err("Unsupported geometry source".into());
    }
    let path: String = {
        let c = db.0.lock().map_err(db_err)?;
        c.query_row("SELECT f.path FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.id=?1 AND f.size_bytes=?2 AND f.modified_at=?3 AND f.format=?4 AND f.available=1 AND s.enabled=1",params![location_id,size_bytes,modified_at,format],|r|r.get(0)).map_err(db_err)?
    };
    let metadata = super::file_safety::regular(std::path::Path::new(&path))?;
    let stamp = metadata
        .modified()
        .ok()
        .map(|t| chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
    if metadata.len() != size_bytes as u64 || stamp.as_deref() != Some(modified_at) {
        return Err("File changed; rescan source".into());
    }
    let hash = super::scanner::stable_hash(std::path::Path::new(&path), &metadata)?;
    Ok((path, hash))
}
#[tauri::command]
pub async fn save_geometry(
    location_id: i64,
    algorithm: i64,
    size_bytes: i64,
    modified_at: String,
    format: String,
    triangle_count: i64,
    fingerprint: String,
    descriptor: Vec<f64>,
    source_sha256: String,
    app: tauri::AppHandle,
) -> Result<(), String> {
    if algorithm != GEOMETRY_ALGORITHM
        || !(1..=500000).contains(&triangle_count)
        || fingerprint.len() != 64
        || !fingerprint.bytes().all(|b| b.is_ascii_hexdigit())
        || source_sha256.len() != 64
        || source_sha256 != source_sha256.to_ascii_lowercase()
        || !source_sha256.bytes().all(|b| b.is_ascii_hexdigit())
        || descriptor.len() != GEOMETRY_DESCRIPTOR_LENGTH
        || descriptor
            .iter()
            .any(|v| !v.is_finite() || *v < 0.0 || *v > 1.0)
        || descriptor[..32].iter().sum::<f64>() <= 0.0
        || descriptor[32..].iter().any(|value| *value <= 0.0)
    {
        return Err("Invalid geometry fingerprint".into());
    }
    use tauri::Manager;
    tauri::async_runtime::spawn_blocking(move||{
  let db=app.state::<Database>();
  let (path,current_sha256)=geometry_source_snapshot(&db,location_id,size_bytes,&modified_at,&format)?;
  if source_sha256!=current_sha256{return Err("File content changed during analysis; rescan and retry".into())}
  let c=db.0.lock().map_err(db_err)?;
  let n=c.execute("INSERT OR REPLACE INTO geometry_fingerprints(location_id,algorithm,size_bytes,modified_at,format,triangle_count,fingerprint,descriptor,source_sha256) SELECT id,?2,size_bytes,modified_at,format,?6,?7,?8,?9 FROM file_locations WHERE id=?1 AND size_bytes=?3 AND modified_at=?4 AND format=?5 AND path=?10 AND available=1",params![location_id,algorithm,size_bytes,modified_at,format,triangle_count,fingerprint,serde_json::to_string(&descriptor).map_err(db_err)?,source_sha256,path]).map_err(db_err)?;
  if n!=1{return Err("Catalog changed during analysis".into())}c.execute("DELETE FROM geometry_analysis_failures WHERE location_id=?1 AND algorithm=?2",params![location_id,algorithm]).map_err(db_err)?;Ok(())
 }).await.map_err(db_err)?
}
#[derive(Serialize)]
pub struct Match {
    fingerprint: String,
    location_id: i64,
    id: i64,
    name: String,
    path: String,
    format: String,
    size_bytes: i64,
    modified_at: String,
}
#[tauri::command]
pub fn geometry_matches(db: State<'_, Database>) -> Result<Vec<Match>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("WITH valid AS (SELECT g.fingerprint,f.id AS location_id,a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at FROM geometry_fingerprints g JOIN file_locations f ON f.id=g.location_id JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE g.algorithm=?1 AND g.source_sha256<>'' AND f.available=1 AND src.enabled=1 AND g.size_bytes=f.size_bytes AND g.modified_at=f.modified_at AND g.format=f.format) SELECT * FROM valid WHERE fingerprint IN (SELECT fingerprint FROM valid GROUP BY fingerprint HAVING count(*)>1) ORDER BY fingerprint,location_id LIMIT 2000").map_err(db_err)?;
    let rows = s
        .query_map([GEOMETRY_ALGORITHM], |r| {
            Ok(Match {
                fingerprint: r.get(0)?,
                location_id: r.get(1)?,
                id: r.get(2)?,
                name: r.get(3)?,
                path: r.get(4)?,
                format: r.get(5)?,
                size_bytes: r.get(6)?,
                modified_at: r.get(7)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

fn similarity_score(a: &[f64], b: &[f64]) -> Option<f64> {
    if a.len() != GEOMETRY_DESCRIPTOR_LENGTH
        || b.len() != GEOMETRY_DESCRIPTOR_LENGTH
        || a.iter().chain(b).any(|v| !v.is_finite() || *v < 0.0)
    {
        return None;
    }
    let sa: f64 = a[..GEOMETRY_EDGE_BIN_COUNT].iter().sum();
    let sb: f64 = b[..GEOMETRY_EDGE_BIN_COUNT].iter().sum();
    if sa <= 0.0 || sb <= 0.0 {
        return None;
    }
    let edge_score = a[..GEOMETRY_EDGE_BIN_COUNT]
        .iter()
        .zip(&b[..32])
        .map(|(x, y)| (x / sa).min(y / sb))
        .sum::<f64>();
    let moments_a = &a[GEOMETRY_EDGE_BIN_COUNT..];
    let moments_b = &b[GEOMETRY_EDGE_BIN_COUNT..];
    if moments_a.iter().chain(moments_b).any(|value| *value <= 0.0) {
        return None;
    }
    let log_distance = moments_a
        .iter()
        .zip(moments_b)
        .map(|(x, y)| (x / y).ln().powi(2))
        .sum::<f64>();
    let log_distance = (log_distance / GEOMETRY_MOMENT_FEATURE_COUNT as f64).sqrt();
    let moment_score = (-GEOMETRY_MOMENT_SENSITIVITY * log_distance).exp();
    // Edge histogram and area-weighted surface moments form a manual-review
    // heuristic. The score is not a probability or proof of identity.
    Some((0.2 * edge_score + 0.8 * moment_score).clamp(0.0, 1.0))
}
#[derive(Serialize)]
pub struct Similar {
    model: Candidate,
    score: f64,
    same_signature: bool,
}
#[derive(Serialize)]
pub struct SimilarPage {
    matches: Vec<Similar>,
    examined: usize,
    next_after: Option<i64>,
}
#[tauri::command]
pub async fn geometry_similar(
    location_id: i64,
    after: i64,
    minimum: f64,
    app: tauri::AppHandle,
) -> Result<SimilarPage, String> {
    use tauri::Manager;
    if !minimum.is_finite() || !(0.0..=1.0).contains(&minimum) {
        return Err("Invalid similarity threshold".into());
    }
    tauri::async_runtime::spawn_blocking(move||{
 let db=app.state::<Database>();
 let (reference,signature,rows)={
 let c=db.0.lock().map_err(db_err)?;
 let valid=" FROM geometry_fingerprints g JOIN file_locations f ON f.id=g.location_id JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE g.algorithm=? AND g.source_sha256<>'' AND f.available=1 AND src.enabled=1 AND g.size_bytes=f.size_bytes AND g.modified_at=f.modified_at AND g.format=f.format";
 let (reference,signature):(String,String)=c.query_row(&format!("SELECT g.descriptor,g.fingerprint{valid} AND f.id=?"),params![GEOMETRY_ALGORITHM,location_id],|r|Ok((r.get(0)?,r.get(1)?))).map_err(db_err)?;
 let mut s=c.prepare(&format!("SELECT f.id,a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at,g.descriptor,g.fingerprint{valid} AND f.id>? AND f.id<>? ORDER BY f.id LIMIT 501")).map_err(db_err)?;
 let rows=s.query_map(params![GEOMETRY_ALGORITHM,after,location_id],|r|Ok((Candidate{location_id:r.get(0)?,id:r.get(1)?,name:r.get(2)?,path:r.get(3)?,format:r.get(4)?,size_bytes:r.get(5)?,modified_at:r.get(6)?},r.get::<_,String>(7)?,r.get::<_,String>(8)?))).map_err(db_err)?.collect::<Result<Vec<_>,_>>().map_err(db_err)?;
 (reference,signature,rows)};
 let reference:Vec<f64>=serde_json::from_str(&reference).map_err(db_err)?;
 let examined=rows.len().min(500);let next_after=if rows.len()>500{Some(rows[499].0.location_id)}else{None};
 let mut matches=Vec::new();
 for (model,descriptor,hash) in rows.into_iter().take(500){
 if let Ok(d)=serde_json::from_str::<Vec<f64>>(&descriptor){if let Some(score)=similarity_score(&reference,&d){if score>=minimum{matches.push(Similar{model,score,same_signature:hash==signature})}}}
 }
 matches.sort_by(|a,b|b.score.total_cmp(&a.score).then(a.model.location_id.cmp(&b.model.location_id)));
 Ok(SimilarPage{matches,examined,next_after})
 }).await.map_err(db_err)?
}
#[tauri::command]
pub fn geometry_references(
    query: String,
    after: i64,
    db: State<'_, Database>,
) -> Result<Vec<Candidate>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c.prepare(GEOMETRY_REFERENCE_SEARCH_SQL).map_err(db_err)?;
    let rows = s
        .query_map(params![GEOMETRY_ALGORITHM, after, query], |r| {
            Ok(Candidate {
                location_id: r.get(0)?,
                id: r.get(1)?,
                name: r.get(2)?,
                path: r.get(3)?,
                format: r.get(4)?,
                size_bytes: r.get(5)?,
                modified_at: r.get(6)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

#[cfg(test)]
mod reference_search_tests {
    use super::*;

    #[test]
    fn reference_search_matches_unicode_case_in_names_and_paths() {
        let connection = rusqlite::Connection::open_in_memory().unwrap();
        crate::organization::register_search_functions(&connection).unwrap();
        connection
            .execute_batch(
                "CREATE TABLE geometry_fingerprints(location_id INTEGER,algorithm INTEGER,source_sha256 TEXT,size_bytes INTEGER,modified_at TEXT,format TEXT);
                 CREATE TABLE file_locations(id INTEGER,asset_id INTEGER,source_id INTEGER,path TEXT,format TEXT,size_bytes INTEGER,modified_at TEXT,available INTEGER);
                 CREATE TABLE assets(id INTEGER,display_name TEXT);
                 CREATE TABLE sources(id INTEGER,enabled INTEGER);
                 INSERT INTO sources VALUES(1,1);
                 INSERT INTO assets VALUES(1,'Crème Brûlée Δοκιμή');
                 INSERT INTO file_locations VALUES(7,1,1,'C:\\Models\\Étage\\sample.stl','stl',12,'2026-01-01T00:00:00Z',1);
                 INSERT INTO geometry_fingerprints VALUES(7,2,'source-hash',12,'2026-01-01T00:00:00Z','stl');",
            )
            .unwrap();
        let ids_for = |query: &str| {
            let mut statement = connection
                .prepare(&format!("SELECT id FROM ({GEOMETRY_REFERENCE_SEARCH_SQL})"))
                .unwrap();
            statement
                .query_map(params![2, 0, query], |row| row.get::<_, i64>(0))
                .unwrap()
                .collect::<Result<Vec<_>, _>>()
                .unwrap()
        };
        for query in ["crÈME BRÛLÉE", "ΔΟΚΙΜΉ", "ÉTAGE"] {
            assert_eq!(ids_for(query), vec![7], "{query}");
        }
        assert_eq!(ids_for("unrelated"), Vec::<i64>::new());
    }
}

#[cfg(test)]
mod similarity_tests {
    use super::*;
    #[test]
    fn combined_similarity_bounds() {
        let mut a = vec![0.0; GEOMETRY_DESCRIPTOR_LENGTH];
        a[0] = 1.0;
        a[GEOMETRY_EDGE_BIN_COUNT..].copy_from_slice(&[0.6, 0.3, 0.1, 0.2]);
        let mut b = a.clone();
        b[0] = 0.0;
        b[1] = 1.0;
        assert_eq!(similarity_score(&a, &a), Some(1.0));
        assert!((similarity_score(&a, &b).unwrap() - 0.8).abs() < 1e-12);
        let mut different_shape = a.clone();
        different_shape[GEOMETRY_EDGE_BIN_COUNT..].copy_from_slice(&[0.25; 4]);
        assert!(similarity_score(&a, &different_shape).unwrap() < 0.8);
        let mut different_radial_moment = a.clone();
        different_radial_moment[GEOMETRY_DESCRIPTOR_LENGTH - 1] = 0.8;
        assert!(similarity_score(&a, &different_radial_moment).unwrap() < 0.8);
        assert_eq!(similarity_score(&a[..35], &a), None);
        assert_eq!(similarity_score(&a, &[]), None);
        let mut invalid_moments = a.clone();
        invalid_moments[GEOMETRY_EDGE_BIN_COUNT] = 0.0;
        assert_eq!(similarity_score(&a, &invalid_moments), None);
        let mut invalid_edges = a.clone();
        invalid_edges[..32].fill(0.0);
        assert_eq!(similarity_score(&a, &invalid_edges), None);
    }
}

#[cfg(test)]
mod cache_version_tests {
    use super::*;
    #[test]
    fn old_fingerprints_and_failures_do_not_block_a_new_algorithm_version() {
        let c = rusqlite::Connection::open_in_memory().unwrap();
        c.execute_batch("CREATE TABLE assets(id INTEGER PRIMARY KEY,display_name TEXT NOT NULL); CREATE TABLE sources(id INTEGER PRIMARY KEY,enabled INTEGER NOT NULL); CREATE TABLE file_locations(id INTEGER PRIMARY KEY,asset_id INTEGER NOT NULL,source_id INTEGER NOT NULL,path TEXT NOT NULL,format TEXT NOT NULL,size_bytes INTEGER NOT NULL,modified_at TEXT NOT NULL,available INTEGER NOT NULL); CREATE TABLE geometry_fingerprints(location_id INTEGER NOT NULL,algorithm INTEGER NOT NULL,size_bytes INTEGER NOT NULL,modified_at TEXT NOT NULL,format TEXT NOT NULL,source_sha256 TEXT NOT NULL,PRIMARY KEY(location_id,algorithm)); CREATE TABLE geometry_analysis_failures(location_id INTEGER NOT NULL,algorithm INTEGER NOT NULL,size_bytes INTEGER NOT NULL,modified_at TEXT NOT NULL,format TEXT NOT NULL,source_sha256 TEXT NOT NULL,PRIMARY KEY(location_id,algorithm)); INSERT INTO sources VALUES(1,1); INSERT INTO assets VALUES(1,'cached'),(2,'failed'),(3,'3mf'),(4,'amf'); INSERT INTO file_locations VALUES(1,1,1,'cached.stl','stl',12,'2026-01-01T00:00:00Z',1),(2,2,1,'failed.obj','obj',12,'2026-01-01T00:00:00Z',1),(3,3,1,'mesh.3mf','3mf',12,'2026-01-01T00:00:00Z',1),(4,4,1,'mesh.amf','amf',12,'2026-01-01T00:00:00Z',1); INSERT INTO geometry_fingerprints(location_id,algorithm,size_bytes,modified_at,format,source_sha256) VALUES(1,1,12,'2026-01-01T00:00:00Z','stl','cached-hash'); INSERT INTO geometry_analysis_failures(location_id,algorithm,size_bytes,modified_at,format,source_sha256) VALUES(2,1,12,'2026-01-01T00:00:00Z','obj','failed-hash');").unwrap();
        assert_eq!(
            geometry_candidates_for_version(&c, 0, 1)
                .unwrap()
                .iter()
                .map(|candidate| candidate.location_id)
                .collect::<Vec<_>>(),
            vec![3, 4]
        );
        c.execute("UPDATE file_locations SET size_bytes=13 WHERE id=1", [])
            .unwrap();
        let invalidated = geometry_candidates_for_version(&c, 0, 1).unwrap();
        assert_eq!(
            invalidated
                .iter()
                .map(|candidate| candidate.location_id)
                .collect::<Vec<_>>(),
            vec![1, 3, 4]
        );
        let candidates = geometry_candidates_for_version(&c, 0, 2).unwrap();
        assert_eq!(
            candidates
                .iter()
                .map(|candidate| candidate.location_id)
                .collect::<Vec<_>>(),
            vec![1, 2, 3, 4]
        );
    }
    #[test]
    fn migration_discards_geometry_results_without_a_source_content_hash() {
        let c = rusqlite::Connection::open_in_memory().unwrap();
        c.execute_batch("PRAGMA foreign_keys=ON; CREATE TABLE file_locations(id INTEGER PRIMARY KEY); INSERT INTO file_locations VALUES(1),(2);").unwrap();
        c.execute_batch(include_str!("../migrations/019_geometry_fingerprints.sql"))
            .unwrap();
        c.execute_batch("INSERT INTO geometry_fingerprints(location_id,algorithm,size_bytes,modified_at,format,triangle_count,fingerprint,descriptor) VALUES(1,1,10,'stamp','stl',1,'fingerprint','[]'); INSERT INTO geometry_analysis_failures(location_id,algorithm,size_bytes,modified_at,message) VALUES(2,1,10,'stamp','old failure');").unwrap();
        c.execute_batch(include_str!("../migrations/022_geometry_content_hash.sql"))
            .unwrap();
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
        let mut statement = c
            .prepare("PRAGMA table_info(geometry_fingerprints)")
            .unwrap();
        let fingerprint_columns = statement
            .query_map([], |r| r.get::<_, String>(1))
            .unwrap()
            .collect::<Result<Vec<_>, _>>()
            .unwrap();
        drop(statement);
        let mut statement = c
            .prepare("PRAGMA table_info(geometry_analysis_failures)")
            .unwrap();
        let failure_columns = statement
            .query_map([], |r| r.get::<_, String>(1))
            .unwrap()
            .collect::<Result<Vec<_>, _>>()
            .unwrap();
        assert!(fingerprint_columns
            .iter()
            .any(|column| column == "source_sha256"));
        assert!(failure_columns.iter().any(|column| column == "format"));
        assert!(failure_columns
            .iter()
            .any(|column| column == "source_sha256"));
    }
}

fn valid_geometry_failure_identity(size_bytes: i64, format: &str, source_sha256: &str) -> bool {
    (1..=67108864).contains(&size_bytes)
        && supported_geometry_format(format)
        && source_sha256.len() == 64
        && source_sha256 == source_sha256.to_ascii_lowercase()
        && source_sha256.bytes().all(|b| b.is_ascii_hexdigit())
}
#[tauri::command]
pub async fn record_geometry_failure(
    location_id: i64,
    size_bytes: i64,
    modified_at: String,
    format: String,
    source_sha256: String,
    message: String,
    app: tauri::AppHandle,
) -> Result<(), String> {
    if !valid_geometry_failure_identity(size_bytes, &format, &source_sha256) {
        return Err(
            "Invalid geometry failure identity; a verified source SHA-256 is required".into(),
        );
    }
    use tauri::Manager;
    tauri::async_runtime::spawn_blocking(move||{
  let db=app.state::<Database>();
  let (path,current)=geometry_source_snapshot(&db,location_id,size_bytes,&modified_at,&format)?;
  if source_sha256!=current{return Err("File content changed during analysis; failure was not cached".into())}
  let c=db.0.lock().map_err(db_err)?;
  let message:String=message.chars().take(2000).collect();
  let changed=c.execute("INSERT OR REPLACE INTO geometry_analysis_failures(location_id,algorithm,size_bytes,modified_at,message,format,source_sha256) SELECT f.id,?2,f.size_bytes,f.modified_at,?6,f.format,?7 FROM file_locations f JOIN sources s ON s.id=f.source_id AND s.enabled=1 WHERE f.id=?1 AND f.size_bytes=?3 AND f.modified_at=?4 AND f.format=?5 AND f.path=?8 AND f.available=1",params![location_id,GEOMETRY_ALGORITHM,size_bytes,modified_at,format,message,source_sha256,path]).map_err(db_err)?;
  if changed!=1{return Err("Catalog changed during analysis; failure was not cached".into())}Ok(())
 }).await.map_err(db_err)?
}
#[derive(Serialize)]
pub struct GeometryFailure {
    location_id: i64,
    name: String,
    path: String,
    message: String,
}
#[tauri::command]
pub fn geometry_failures(db: State<'_, Database>) -> Result<Vec<GeometryFailure>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT f.id,a.display_name,f.path,e.message FROM geometry_analysis_failures e JOIN file_locations f ON f.id=e.location_id JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE e.algorithm=?1 AND e.size_bytes=f.size_bytes AND e.modified_at=f.modified_at AND e.format=f.format AND f.available=1 AND src.enabled=1 ORDER BY f.id LIMIT 100").map_err(db_err)?;
    let rows = s
        .query_map([GEOMETRY_ALGORITHM], |r| {
            Ok(GeometryFailure {
                location_id: r.get(0)?,
                name: r.get(1)?,
                path: r.get(2)?,
                message: r.get(3)?,
            })
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(rows)
}
#[tauri::command]
pub fn retry_geometry_failures(db: State<'_, Database>) -> Result<usize, String> {
    let c = db.0.lock().map_err(db_err)?;
    c.execute(
        "DELETE FROM geometry_analysis_failures WHERE algorithm=?1",
        [GEOMETRY_ALGORITHM],
    )
    .map_err(db_err)
}
#[derive(Serialize)]
pub struct GeometryProgress {
    eligible: i64,
    indexed: i64,
    failed: i64,
    pending: i64,
    scanning: bool,
}
#[tauri::command]
pub async fn geometry_progress(app: tauri::AppHandle) -> Result<GeometryProgress, String> {
    use tauri::Manager;
    tauri::async_runtime::spawn_blocking(move||{
 let db=app.state::<Database>();let c=db.0.lock().map_err(db_err)?;
 let (eligible,indexed,failed):(i64,i64,i64)=c.query_row("SELECT count(*),coalesce(sum(CASE WHEN g.location_id IS NOT NULL THEN 1 ELSE 0 END),0),coalesce(sum(CASE WHEN g.location_id IS NULL AND e.location_id IS NOT NULL THEN 1 ELSE 0 END),0) FROM file_locations f JOIN sources src ON src.id=f.source_id LEFT JOIN geometry_fingerprints g ON g.location_id=f.id AND g.algorithm=?1 AND g.size_bytes=f.size_bytes AND g.modified_at=f.modified_at AND g.format=f.format AND g.source_sha256<>'' LEFT JOIN geometry_analysis_failures e ON e.location_id=f.id AND e.algorithm=?2 AND e.size_bytes=f.size_bytes AND e.modified_at=f.modified_at AND e.format=f.format WHERE f.available=1 AND src.enabled=1 AND f.format IN ('stl','obj','ply','off','3mf','amf') AND f.size_bytes BETWEEN 1 AND 67108864 AND f.modified_at IS NOT NULL",params![GEOMETRY_ALGORITHM,GEOMETRY_ALGORITHM],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?))).map_err(db_err)?;
 let scanning=c.query_row("SELECT EXISTS(SELECT 1 FROM scan_jobs WHERE status IN ('running','cancelling'))",[],|r|r.get(0)).map_err(db_err)?;
 Ok(GeometryProgress{eligible,indexed,failed,pending:eligible-indexed-failed,scanning})
 }).await.map_err(db_err)?
}
