use super::{db_err, Database};
use rusqlite::Connection;
use serde::Serialize;
use tauri::State;
#[derive(Serialize)]
pub struct Candidate {
    pub id: i64,
    pub name: String,
    pub format: String,
    pub available: bool,
    pub size_bytes: Option<i64>,
    pub modified_at: Option<String>,
    pub location_id: i64,
    pub cache_key: String,
}
#[tauri::command]
pub fn thumbnail_candidates(after: i64, db: State<'_, Database>) -> Result<Vec<Candidate>, String> {
    let c = db.0.lock().map_err(db_err)?;
    thumbnail_candidates_query(&c, after)
}

pub(crate) fn thumbnail_candidates_query(
    c: &Connection,
    after: i64,
) -> Result<Vec<Candidate>, String> {
    let mut s=c.prepare("SELECT a.id,a.display_name,f.format,f.available,f.size_bytes,f.modified_at,f.id,json_array('filesystem-v3',f.id,a.id,f.format,f.modified_at,f.size_bytes,f.thumbnail_revision) AS cache_key FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE f.id>?1 AND src.enabled=1 AND f.available=1 AND coalesce(f.size_bytes,0)<=67108864 AND f.format IN ('stl','ply','off','3mf','amf') AND NOT EXISTS(SELECT 1 FROM generated_thumbnails g WHERE g.asset_id=a.id AND g.cache_key=json_array('filesystem-v3',f.id,a.id,f.format,f.modified_at,f.size_bytes,f.thumbnail_revision)) AND NOT EXISTS(SELECT 1 FROM thumbnail_failures j WHERE j.location_id=f.id AND j.cache_key=json_array('filesystem-v3',f.id,a.id,f.format,f.modified_at,f.size_bytes,f.thumbnail_revision) AND (j.attempts>=3 OR j.retry_at>unixepoch())) ORDER BY f.id LIMIT 24").map_err(db_err)?;
    let rows = s
        .query_map([after], |r| {
            Ok(Candidate {
                id: r.get(0)?,
                name: r.get(1)?,
                format: r.get(2)?,
                available: r.get(3)?,
                size_bytes: r.get(4)?,
                modified_at: r.get(5)?,
                location_id: r.get(6)?,
                cache_key: r.get(7)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

pub(crate) fn record_thumbnail_result_inner(
    c: &Connection,
    location_id: i64,
    key: &str,
    error: Option<&str>,
) -> Result<(), String> {
    if let Some(error) = error {
        let error: String = error.chars().take(1000).collect();
        c.execute("INSERT INTO thumbnail_failures(location_id,cache_key,error,retry_at) SELECT f.id,?2,?3,unixepoch()+300 FROM file_locations f JOIN assets a ON a.id=f.asset_id WHERE f.id=?1 AND (json_array('filesystem-v3',f.id,a.id,f.format,f.modified_at,f.size_bytes,f.thumbnail_revision)=?2 OR (f.format IN ('zip','7z','rar') AND (EXISTS(SELECT 1 FROM archive_index_state s WHERE s.asset_id=a.id AND s.size_bytes IS f.size_bytes AND s.modified_at IS f.modified_at AND json_array('archive-background-v3',f.id,a.id,f.format,s.source_sha256)=?2) OR (NOT EXISTS(SELECT 1 FROM archive_index_state s WHERE s.asset_id=a.id AND s.size_bytes IS f.size_bytes AND s.modified_at IS f.modified_at) AND json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL)=?2)))) ON CONFLICT(location_id) DO UPDATE SET attempts=CASE WHEN cache_key=excluded.cache_key THEN attempts+1 ELSE 1 END,cache_key=excluded.cache_key,error=excluded.error,retry_at=excluded.retry_at",rusqlite::params![location_id,key,error]).map_err(db_err)?;
    } else {
        c.execute(
            "DELETE FROM thumbnail_failures WHERE location_id=?1 AND cache_key=?2",
            rusqlite::params![location_id, key],
        )
        .map_err(db_err)?;
    }
    Ok(())
}

fn clear_thumbnail_failures(c: &Connection) -> Result<(), String> {
    c.execute("DELETE FROM thumbnail_failures", [])
        .map_err(db_err)?;
    Ok(())
}

#[tauri::command]
pub fn record_thumbnail_result(
    location_id: i64,
    key: String,
    error: Option<String>,
    db: State<'_, Database>,
) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    record_thumbnail_result_inner(&c, location_id, &key, error.as_deref())
}
#[derive(Serialize)]
pub struct Failure {
    location_id: i64,
    name: String,
    attempts: i64,
    error: String,
}
#[tauri::command]
pub fn thumbnail_failures(db: State<'_, Database>) -> Result<Vec<Failure>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT j.location_id,a.display_name,j.attempts,j.error FROM thumbnail_failures j JOIN file_locations f ON f.id=j.location_id JOIN assets a ON a.id=f.asset_id WHERE (j.cache_key=json_array('filesystem-v3',f.id,a.id,f.format,f.modified_at,f.size_bytes,f.thumbnail_revision) OR (f.format IN ('zip','7z','rar') AND (EXISTS(SELECT 1 FROM archive_index_state s WHERE s.asset_id=a.id AND s.size_bytes IS f.size_bytes AND s.modified_at IS f.modified_at AND j.cache_key=json_array('archive-background-v3',f.id,a.id,f.format,s.source_sha256)) OR (NOT EXISTS(SELECT 1 FROM archive_index_state s WHERE s.asset_id=a.id AND s.size_bytes IS f.size_bytes AND s.modified_at IS f.modified_at) AND j.cache_key=json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL))))) AND NOT EXISTS(SELECT 1 FROM generated_thumbnails g WHERE g.asset_id=a.id AND g.cache_key=j.cache_key) ORDER BY j.attempts DESC,j.location_id LIMIT 100").map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(Failure {
                location_id: r.get(0)?,
                name: r.get(1)?,
                attempts: r.get(2)?,
                error: r.get(3)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn retry_thumbnails(db: State<'_, Database>) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    clear_thumbnail_failures(&c)
}

#[tauri::command]
pub fn archive_thumbnail_candidates(
    after: i64,
    db: State<'_, Database>,
) -> Result<Vec<Candidate>, String> {
    let c = db.0.lock().map_err(db_err)?;
    archive_thumbnail_candidates_query(&c, after)
}

pub(crate) fn archive_thumbnail_candidates_query(
    c: &Connection,
    after: i64,
) -> Result<Vec<Candidate>, String> {
    let mut s=c.prepare("SELECT a.id,a.display_name,f.format,f.available,f.size_bytes,f.modified_at,f.id,CASE WHEN s.source_sha256 IS NULL THEN json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL) ELSE json_array('archive-background-v3',f.id,a.id,f.format,s.source_sha256) END FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id LEFT JOIN archive_index_state s ON s.asset_id=a.id AND s.size_bytes IS f.size_bytes AND s.modified_at IS f.modified_at WHERE f.id>?1 AND src.enabled=1 AND f.available=1 AND f.format IN ('zip','7z','rar') AND NOT EXISTS(SELECT 1 FROM thumbnail_failures j WHERE j.location_id=f.id AND j.cache_key=CASE WHEN s.source_sha256 IS NULL THEN json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL) ELSE json_array('archive-background-v3',f.id,a.id,f.format,s.source_sha256) END AND (j.attempts>=3 OR j.retry_at>unixepoch())) ORDER BY f.id LIMIT 12").map_err(db_err)?;
    let rows = s
        .query_map([after], |r| {
            Ok(Candidate {
                id: r.get(0)?,
                name: r.get(1)?,
                format: r.get(2)?,
                available: r.get(3)?,
                size_bytes: r.get(4)?,
                modified_at: r.get(5)?,
                location_id: r.get(6)?,
                cache_key: r.get(7)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, time::SystemTime};

    fn test_catalog() -> (std::path::PathBuf, Connection) {
        let root = std::env::temp_dir().join(format!(
            "modelvault-thumbnail-jobs-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(SystemTime::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::create_dir_all(&root).unwrap();
        let c = crate::initialize_db(&root.join("catalog.db")).unwrap();
        c.execute(
            "INSERT INTO sources(id,path) VALUES(1,?1)",
            [root.to_string_lossy().as_ref()],
        )
        .unwrap();
        c.execute(
            "INSERT INTO assets(id,display_name) VALUES(1,'fixture')",
            [],
        )
        .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,available) VALUES(1,1,1,?1,4,'stamp','stl',1)", [root.join("fixture.stl").to_string_lossy().as_ref()]).unwrap();
        (root, c)
    }

    fn failure_attempts(c: &Connection) -> Option<i64> {
        c.query_row(
            "SELECT attempts FROM thumbnail_failures WHERE location_id=1",
            [],
            |r| r.get(0),
        )
        .ok()
    }

    #[test]
    fn thumbnail_candidates_only_include_worker_supported_formats() {
        let (root, c) = test_catalog();
        for (id, format) in [
            (2, "obj"),
            (3, "gltf"),
            (4, "glb"),
            (5, "fbx"),
            (6, "ply"),
            (7, "off"),
            (8, "amf"),
            (9, "3mf"),
        ] {
            c.execute(
                "INSERT INTO assets(id,display_name) VALUES(?1,?2)",
                rusqlite::params![id, format],
            )
            .unwrap();
            c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,available) VALUES(?1,?1,1,?2,4,'stamp',?3,1)", rusqlite::params![id, root.join(format!("fixture.{format}")).to_string_lossy().as_ref(), format]).unwrap();
        }

        let candidates = thumbnail_candidates_query(&c, 0).unwrap();
        assert_eq!(
            candidates
                .iter()
                .map(|row| row.format.as_str())
                .collect::<Vec<_>>(),
            ["stl", "ply", "off", "amf", "3mf"]
        );

        drop(c);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn abandoned_thumbnail_work_is_available_after_catalog_reopen() {
        let (root, c) = test_catalog();
        let abandoned = thumbnail_candidates_query(&c, 0).unwrap().remove(0);
        drop(c);

        let reopened = crate::initialize_db(&root.join("catalog.db")).unwrap();
        let resumed = thumbnail_candidates_query(&reopened, 0).unwrap().remove(0);
        assert_eq!(resumed.location_id, abandoned.location_id);
        assert_eq!(resumed.cache_key, abandoned.cache_key);

        drop(reopened);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn thumbnail_failures_retry_three_times_and_reject_stale_worker_results() {
        let (root, c) = test_catalog();
        let first = thumbnail_candidates_query(&c, 0).unwrap().remove(0);

        record_thumbnail_result_inner(&c, 1, &first.cache_key, Some("first failure")).unwrap();
        assert_eq!(failure_attempts(&c), Some(1));
        assert!(thumbnail_candidates_query(&c, 0).unwrap().is_empty());

        c.execute(
            "UPDATE thumbnail_failures SET retry_at=0 WHERE location_id=1",
            [],
        )
        .unwrap();
        assert_eq!(thumbnail_candidates_query(&c, 0).unwrap().len(), 1);
        record_thumbnail_result_inner(&c, 1, &first.cache_key, Some("second failure")).unwrap();
        assert_eq!(failure_attempts(&c), Some(2));

        c.execute(
            "UPDATE thumbnail_failures SET retry_at=0 WHERE location_id=1",
            [],
        )
        .unwrap();
        assert_eq!(thumbnail_candidates_query(&c, 0).unwrap().len(), 1);
        record_thumbnail_result_inner(&c, 1, &first.cache_key, Some("third failure")).unwrap();
        assert_eq!(failure_attempts(&c), Some(3));
        c.execute(
            "UPDATE thumbnail_failures SET retry_at=0 WHERE location_id=1",
            [],
        )
        .unwrap();
        assert!(thumbnail_candidates_query(&c, 0).unwrap().is_empty());

        c.execute(
            "UPDATE file_locations SET modified_at='changed stamp' WHERE id=1",
            [],
        )
        .unwrap();
        let changed = thumbnail_candidates_query(&c, 0).unwrap().remove(0);
        assert_ne!(first.cache_key, changed.cache_key);
        record_thumbnail_result_inner(&c, 1, &changed.cache_key, Some("new-key failure")).unwrap();
        assert_eq!(failure_attempts(&c), Some(1));

        record_thumbnail_result_inner(&c, 1, &first.cache_key, None).unwrap();
        assert_eq!(failure_attempts(&c), Some(1));
        record_thumbnail_result_inner(&c, 1, &changed.cache_key, None).unwrap();
        assert_eq!(failure_attempts(&c), None);

        record_thumbnail_result_inner(&c, 1, &changed.cache_key, Some("manual retry fixture"))
            .unwrap();
        clear_thumbnail_failures(&c).unwrap();
        assert_eq!(failure_attempts(&c), None);
        assert_eq!(thumbnail_candidates_query(&c, 0).unwrap().len(), 1);
        drop(c);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn archive_thumbnail_failures_keep_their_metadata_key_path() {
        let (root, c) = test_catalog();
        c.execute(
            "INSERT INTO assets(id,display_name) VALUES(2,'archive')",
            [],
        )
        .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,available) VALUES(2,2,1,?1,4,'stamp','zip',1)", [root.join("fixture.zip").to_string_lossy().as_ref()]).unwrap();
        let archive = archive_thumbnail_candidates_query(&c, 0).unwrap().remove(0);
        assert!(archive.cache_key.starts_with("[\"v2\",2,"));
        record_thumbnail_result_inner(
            &c,
            archive.location_id,
            &archive.cache_key,
            Some("archive thumbnail fixture"),
        )
        .unwrap();
        assert_eq!(failure_attempts(&c), None);
        assert!(archive_thumbnail_candidates_query(&c, 0)
            .unwrap()
            .is_empty());
        assert_eq!(
            c.query_row(
                "SELECT attempts FROM thumbnail_failures WHERE location_id=2",
                [],
                |row| row.get::<_, i64>(0)
            )
            .unwrap(),
            1
        );
        record_thumbnail_result_inner(&c, 2, &archive.cache_key, None).unwrap();
        assert_eq!(archive_thumbnail_candidates_query(&c, 0).unwrap().len(), 1);

        drop(c);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn archive_thumbnail_retry_identity_tracks_content_and_rejects_late_failures() {
        let (root, c) = test_catalog();
        c.execute(
            "INSERT INTO assets(id,display_name) VALUES(2,'archive')",
            [],
        )
        .unwrap();
        c.execute("INSERT INTO file_locations(id,asset_id,source_id,path,size_bytes,modified_at,format,available) VALUES(2,2,1,?1,4,'stamp','zip',1)", [root.join("fixture.zip").to_string_lossy().as_ref()]).unwrap();
        let first_hash = "a".repeat(64);
        c.execute(
            "INSERT INTO archive_index_state(asset_id,size_bytes,modified_at,source_sha256) VALUES(2,4,'stamp',?1)",
            [&first_hash],
        )
        .unwrap();

        let first = archive_thumbnail_candidates_query(&c, 0).unwrap().remove(0);
        assert_eq!(
            first.cache_key,
            format!("[\"archive-background-v3\",2,2,\"zip\",\"{first_hash}\"]")
        );
        record_thumbnail_result_inner(
            &c,
            first.location_id,
            &first.cache_key,
            Some("old content failure"),
        )
        .unwrap();
        assert!(archive_thumbnail_candidates_query(&c, 0)
            .unwrap()
            .is_empty());

        let second_hash = "b".repeat(64);
        c.execute(
            "UPDATE archive_index_state SET source_sha256=?1 WHERE asset_id=2",
            [&second_hash],
        )
        .unwrap();
        c.execute("DELETE FROM thumbnail_failures WHERE location_id=2", [])
            .unwrap();
        record_thumbnail_result_inner(
            &c,
            first.location_id,
            &first.cache_key,
            Some("late old content failure"),
        )
        .unwrap();
        let failures: i64 = c
            .query_row(
                "SELECT count(*) FROM thumbnail_failures WHERE location_id=2",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(failures, 0);

        let second = archive_thumbnail_candidates_query(&c, 0).unwrap().remove(0);
        assert_ne!(first.cache_key, second.cache_key);
        record_thumbnail_result_inner(
            &c,
            second.location_id,
            &second.cache_key,
            Some("current content failure"),
        )
        .unwrap();
        assert!(archive_thumbnail_candidates_query(&c, 0)
            .unwrap()
            .is_empty());
        let stored: (String, i64) = c
            .query_row(
                "SELECT cache_key,attempts FROM thumbnail_failures WHERE location_id=2",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!(stored, (second.cache_key, 1));

        drop(c);
        fs::remove_dir_all(root).unwrap();
    }
}
