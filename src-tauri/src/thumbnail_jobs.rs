use super::{db_err, Database};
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
    let mut s=c.prepare("SELECT a.id,a.display_name,f.format,f.available,f.size_bytes,f.modified_at,f.id,json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL) AS cache_key FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE f.id>?1 AND src.enabled=1 AND f.available=1 AND coalesce(f.size_bytes,0)<=67108864 AND f.format IN ('stl','obj','ply','3mf','amf','glb','gltf','fbx','off','step','stp','iges','igs') AND NOT EXISTS(SELECT 1 FROM generated_thumbnails g WHERE g.asset_id=a.id AND g.cache_key=json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL)) AND NOT EXISTS(SELECT 1 FROM thumbnail_failures j WHERE j.location_id=f.id AND j.cache_key=json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL) AND (j.attempts>=3 OR j.retry_at>unixepoch())) ORDER BY f.id LIMIT 24").map_err(db_err)?;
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

#[tauri::command]
pub fn record_thumbnail_result(
    location_id: i64,
    key: String,
    error: Option<String>,
    db: State<'_, Database>,
) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    if let Some(error) = error {
        let error: String = error.chars().take(1000).collect();
        c.execute("INSERT INTO thumbnail_failures(location_id,cache_key,error,retry_at) SELECT id,?2,?3,unixepoch()+300 FROM file_locations WHERE id=?1 AND json_array('v2',asset_id,format,modified_at,size_bytes,NULL)=?2 ON CONFLICT(location_id) DO UPDATE SET attempts=CASE WHEN cache_key=excluded.cache_key THEN attempts+1 ELSE 1 END,cache_key=excluded.cache_key,error=excluded.error,retry_at=excluded.retry_at",rusqlite::params![location_id,key,error]).map_err(db_err)?;
    } else {
        c.execute(
            "DELETE FROM thumbnail_failures WHERE location_id=?1 AND cache_key=?2",
            rusqlite::params![location_id, key],
        )
        .map_err(db_err)?;
    }
    Ok(())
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
    let mut s=c.prepare("SELECT j.location_id,a.display_name,j.attempts,j.error FROM thumbnail_failures j JOIN file_locations f ON f.id=j.location_id JOIN assets a ON a.id=f.asset_id WHERE j.cache_key=json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL) AND NOT EXISTS(SELECT 1 FROM generated_thumbnails g WHERE g.asset_id=a.id AND g.cache_key=j.cache_key) ORDER BY j.attempts DESC,j.location_id LIMIT 100").map_err(db_err)?;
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
    db.0.lock()
        .map_err(db_err)?
        .execute("DELETE FROM thumbnail_failures", [])
        .map_err(db_err)?;
    Ok(())
}

#[tauri::command]
pub fn archive_thumbnail_candidates(
    after: i64,
    db: State<'_, Database>,
) -> Result<Vec<Candidate>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT a.id,a.display_name,f.format,f.available,f.size_bytes,f.modified_at,f.id,json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL) FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE f.id>?1 AND src.enabled=1 AND f.available=1 AND f.format IN ('zip','7z','rar') AND NOT EXISTS(SELECT 1 FROM thumbnail_failures j WHERE j.location_id=f.id AND j.cache_key=json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL) AND (j.attempts>=3 OR j.retry_at>unixepoch())) ORDER BY f.id LIMIT 12").map_err(db_err)?;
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
