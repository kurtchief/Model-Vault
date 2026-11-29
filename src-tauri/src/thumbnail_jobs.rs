use super::{Database,db_err};
use serde::Serialize;
use tauri::State;
#[derive(Serialize)]
pub struct Candidate { pub id:i64, pub name:String, pub format:String, pub available:bool, pub size_bytes:Option<i64>, pub modified_at:Option<String>, pub location_id:i64 }
#[tauri::command]
pub fn thumbnail_candidates(after:i64,db:State<'_,Database>)->Result<Vec<Candidate>,String>{
 let c=db.0.lock().map_err(db_err)?;
 let mut s=c.prepare("SELECT a.id,a.display_name,f.format,f.available,f.size_bytes,f.modified_at,f.id FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources src ON src.id=f.source_id WHERE f.id>?1 AND src.enabled=1 AND f.available=1 AND coalesce(f.size_bytes,0)<=67108864 AND f.format IN ('stl','obj','ply','3mf','amf','glb','gltf','fbx','off','step','stp','iges','igs') ORDER BY f.id LIMIT 24").map_err(db_err)?;
 let rows=s.query_map([after],|r|Ok(Candidate{id:r.get(0)?,name:r.get(1)?,format:r.get(2)?,available:r.get(3)?,size_bytes:r.get(4)?,modified_at:r.get(5)?,location_id:r.get(6)?})).map_err(db_err)?;
 rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
}
