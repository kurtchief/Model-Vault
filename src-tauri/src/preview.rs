use super::{Database,db_err};
use tauri::State;
use std::{fs,io::Read};
const MAX_BYTES:u64=64*1024*1024;
#[tauri::command]
pub async fn model_bytes(id:i64,db:State<'_,Database>)->Result<tauri::ipc::Response,String>{
 let path:String={
 let c=db.0.lock().map_err(db_err)?;
 c.query_row("SELECT path FROM file_locations WHERE asset_id=?1 AND available=1 AND source_id IS NOT NULL AND format IN ('stl','obj') LIMIT 1",[id],|r|r.get(0)).map_err(db_err)?
 };
 tauri::async_runtime::spawn_blocking(move||{
 let file=fs::File::open(path).map_err(db_err)?;
 if file.metadata().map_err(db_err)?.len()>MAX_BYTES{return Err("Preview exceeds 64 MiB limit".into());}
 let mut bytes=Vec::new();file.take(MAX_BYTES+1).read_to_end(&mut bytes).map_err(db_err)?;
 if bytes.len() as u64>MAX_BYTES{return Err("Preview exceeds 64 MiB limit".into());}
 Ok(tauri::ipc::Response::new(bytes))
 }).await.map_err(db_err)?
}
