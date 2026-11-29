use super::{Database,db_err};
use serde::Serialize;
use tauri::State;
#[derive(Serialize)]
pub struct Match{old_id:i64,new_id:i64,old_path:String,new_path:String,old_name:String,new_name:String,old_favorite:bool,new_favorite:bool}
#[tauri::command]
pub fn relocation_matches(after:i64,db:State<'_,Database>)->Result<Vec<Match>,String>{
 let c=db.0.lock().map_err(db_err)?;
 let mut s=c.prepare("SELECT o.id,n.id,o.path,n.path,a.display_name,b.display_name,a.favorite,b.favorite FROM file_locations o JOIN file_locations n ON n.sha256=o.sha256 AND n.size_bytes=o.size_bytes AND n.format=o.format AND n.available=1 AND n.asset_id<>o.asset_id JOIN assets a ON a.id=o.asset_id JOIN assets b ON b.id=n.asset_id JOIN sources os ON os.id=o.source_id JOIN sources ns ON ns.id=n.source_id WHERE o.available=0 AND o.sha256 IS NOT NULL AND os.enabled=1 AND ns.enabled=1 AND o.id>?1 ORDER BY o.id,n.id LIMIT 201").map_err(db_err)?;
 let rows=s.query_map([after],|r|Ok(Match{old_id:r.get(0)?,new_id:r.get(1)?,old_path:r.get(2)?,new_path:r.get(3)?,old_name:r.get(4)?,new_name:r.get(5)?,old_favorite:r.get(6)?,new_favorite:r.get(7)?})).map_err(db_err)?;
 rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
}

pub(crate) fn enabled(c:&rusqlite::Connection)->Result<bool,String>{
 use rusqlite::OptionalExtension;
 Ok(c.query_row("SELECT value FROM app_settings WHERE key='relocation_fingerprinting'",[],|r|r.get::<_,String>(0)).optional().map_err(db_err)?.as_deref()!=Some("false"))
}
#[tauri::command]
pub fn fingerprinting_enabled(db:State<'_,Database>)->Result<bool,String>{enabled(&*db.0.lock().map_err(db_err)?)}
#[tauri::command]
pub fn set_fingerprinting(value:bool,db:State<'_,Database>)->Result<(),String>{
 db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('relocation_fingerprinting',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[if value{"true"}else{"false"}]).map_err(db_err)?;Ok(())
}
#[derive(Serialize)]
pub struct History{id:i64,asset_id:i64,old_path:String,new_path:String,created_at:String}
#[tauri::command]
pub fn relocation_history(before:Option<i64>,db:State<'_,Database>)->Result<Vec<History>,String>{
 let c=db.0.lock().map_err(db_err)?;
 let mut s=c.prepare("SELECT id,asset_id,old_path,new_path,created_at FROM relocation_history WHERE id<?1 ORDER BY id DESC LIMIT 100").map_err(db_err)?;
 let rows=s.query_map([before.unwrap_or(i64::MAX)],|r|Ok(History{id:r.get(0)?,asset_id:r.get(1)?,old_path:r.get(2)?,new_path:r.get(3)?,created_at:r.get(4)?})).map_err(db_err)?;
 rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
}
