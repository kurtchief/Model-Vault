use super::{Database,db_err};
use rusqlite::params;
use serde::Serialize;
use tauri::State;
#[derive(Serialize)]
pub struct Candidate {location_id:i64,id:i64,name:String,path:String,format:String,size_bytes:i64,modified_at:String}
#[tauri::command]
pub fn geometry_candidates(after:i64,db:State<'_,Database>)->Result<Vec<Candidate>,String>{
 let c=db.0.lock().map_err(db_err)?;
 let mut s=c.prepare("SELECT f.id,a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE f.id>?1 AND f.available=1 AND src.enabled=1 AND f.format IN ('stl','obj','ply','off') AND f.size_bytes BETWEEN 1 AND 67108864 AND f.modified_at IS NOT NULL AND NOT EXISTS(SELECT 1 FROM geometry_fingerprints g WHERE g.location_id=f.id AND g.algorithm=1 AND g.size_bytes=f.size_bytes AND g.modified_at=f.modified_at AND g.format=f.format) ORDER BY f.id LIMIT 16").map_err(db_err)?;
 let rows=s.query_map([after],|r|Ok(Candidate{location_id:r.get(0)?,id:r.get(1)?,name:r.get(2)?,path:r.get(3)?,format:r.get(4)?,size_bytes:r.get(5)?,modified_at:r.get(6)?})).map_err(db_err)?;
 rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
}
#[tauri::command]
pub async fn geometry_bytes(location_id:i64,size_bytes:i64,modified_at:String,db:State<'_,Database>)->Result<tauri::ipc::Response,String>{
 let path:String={let c=db.0.lock().map_err(db_err)?;c.query_row("SELECT f.path FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.id=?1 AND f.size_bytes=?2 AND f.modified_at=?3 AND f.available=1 AND s.enabled=1 AND f.format IN ('stl','obj','ply','off')",params![location_id,size_bytes,modified_at],|r|r.get(0)).map_err(db_err)?};
 tauri::async_runtime::spawn_blocking(move||{
 use std::{fs,io::Read};
 let before=fs::symlink_metadata(&path).map_err(db_err)?;
 if !before.is_file()||before.file_type().is_symlink(){return Err("Unsafe geometry path".into())}
 #[cfg(windows)]{use std::os::windows::fs::MetadataExt;if before.file_attributes()&0x400!=0{return Err("Unsafe geometry path".into())}}
 let stamp=before.modified().ok().map(|t|chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
 if before.len()>67108864||before.len() as i64!=size_bytes||stamp.as_deref()!=Some(modified_at.as_str()){return Err("File changed; rescan source".into())}
 let mut bytes=Vec::new();fs::File::open(&path).map_err(db_err)?.take(67108865).read_to_end(&mut bytes).map_err(db_err)?;
 let after=fs::metadata(&path).map_err(db_err)?;
 if bytes.len() as i64!=size_bytes||after.len()!=before.len()||after.modified().ok()!=before.modified().ok(){return Err("File changed during analysis read".into())}
 Ok(tauri::ipc::Response::new(bytes))
 }).await.map_err(db_err)?
}
#[tauri::command]
pub fn save_geometry(location_id:i64,size_bytes:i64,modified_at:String,format:String,triangle_count:i64,fingerprint:String,descriptor:Vec<f64>,db:State<'_,Database>)->Result<(),String>{
 if !(1..=500000).contains(&triangle_count)||fingerprint.len()!=64||!fingerprint.bytes().all(|b|b.is_ascii_hexdigit())||descriptor.len()!=32||descriptor.iter().any(|v|!v.is_finite()||*v<0.0||*v>1.0){return Err("Invalid geometry fingerprint".into())}
 let c=db.0.lock().map_err(db_err)?;
 let n=c.execute("INSERT OR REPLACE INTO geometry_fingerprints(location_id,algorithm,size_bytes,modified_at,format,triangle_count,fingerprint,descriptor) SELECT id,1,size_bytes,modified_at,format,?5,?6,?7 FROM file_locations WHERE id=?1 AND size_bytes=?2 AND modified_at=?3 AND format=?4 AND available=1",params![location_id,size_bytes,modified_at,format,triangle_count,fingerprint,serde_json::to_string(&descriptor).map_err(db_err)?]).map_err(db_err)?;
 if n!=1{return Err("Catalog changed during analysis".into())}Ok(())
}
#[derive(Serialize)]pub struct Match {fingerprint:String,location_id:i64,id:i64,name:String,path:String,format:String,size_bytes:i64,modified_at:String}
#[tauri::command]
pub fn geometry_matches(db:State<'_,Database>)->Result<Vec<Match>,String>{
 let c=db.0.lock().map_err(db_err)?;
 let mut s=c.prepare("WITH valid AS (SELECT g.fingerprint,f.id AS location_id,a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at FROM geometry_fingerprints g JOIN file_locations f ON f.id=g.location_id JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE g.algorithm=1 AND f.available=1 AND src.enabled=1 AND g.size_bytes=f.size_bytes AND g.modified_at=f.modified_at AND g.format=f.format) SELECT * FROM valid WHERE fingerprint IN (SELECT fingerprint FROM valid GROUP BY fingerprint HAVING count(*)>1) ORDER BY fingerprint,location_id LIMIT 2000").map_err(db_err)?;
 let rows=s.query_map([],|r|Ok(Match{fingerprint:r.get(0)?,location_id:r.get(1)?,id:r.get(2)?,name:r.get(3)?,path:r.get(4)?,format:r.get(5)?,size_bytes:r.get(6)?,modified_at:r.get(7)?})).map_err(db_err)?;
 rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
}
