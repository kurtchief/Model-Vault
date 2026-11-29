use super::{Database,db_err};
use rusqlite::{params,OptionalExtension};
use tauri::State;
#[tauri::command]
pub fn cached_thumbnail(id:i64,key:String,db:State<'_,Database>)->Result<Option<String>,String>{
 let c=db.0.lock().map_err(db_err)?;
 let data=c.query_row("SELECT data FROM generated_thumbnails WHERE asset_id=?1 AND cache_key=?2",params![id,key],|r|r.get(0)).optional().map_err(db_err)?;
 if data.is_some(){c.execute("UPDATE generated_thumbnails SET accessed=unixepoch() WHERE asset_id=?1 AND cache_key=?2",params![id,key]).map_err(db_err)?;}
 Ok(data)
}
#[tauri::command]
pub fn cache_thumbnail(id:i64,key:String,data:String,db:State<'_,Database>)->Result<(),String>{
 let payload=data.strip_prefix("data:image/png;base64,").ok_or("Invalid thumbnail")?;
 if key.len()>512||data.len()>524288||payload.is_empty()||!payload.bytes().all(|b|b.is_ascii_alphanumeric()||matches!(b,b'+'|b'/'|b'=')){return Err("Invalid thumbnail".into())}
 let mut c=db.0.lock().map_err(db_err)?;let tx=c.transaction().map_err(db_err)?;
 tx.execute("INSERT INTO generated_thumbnails VALUES(?1,?2,?3,unixepoch()) ON CONFLICT(asset_id,cache_key) DO UPDATE SET data=excluded.data,accessed=excluded.accessed",params![id,key,data]).map_err(db_err)?;
 let limit=cache_limit(&tx)*1048576;
 let bytes:i64=tx.query_row("SELECT coalesce(sum(length(data)),0) FROM generated_thumbnails",[],|r|r.get(0)).map_err(db_err)?;
 if bytes>limit{tx.execute("DELETE FROM generated_thumbnails WHERE rowid IN (SELECT rowid FROM (SELECT rowid,sum(length(data)) OVER(ORDER BY accessed DESC,rowid DESC ROWS UNBOUNDED PRECEDING) AS cumulative FROM generated_thumbnails) WHERE cumulative>?1)",[limit*9/10]).map_err(db_err)?;}
 tx.commit().map_err(db_err)
}
#[tauri::command]
pub fn clear_thumbnail_cache(db:State<'_,Database>)->Result<(),String>{db.0.lock().map_err(db_err)?.execute("DELETE FROM generated_thumbnails",[]).map_err(db_err)?;Ok(())}
#[tauri::command]
pub fn catalog_health(db:State<'_,Database>)->Result<Vec<(String,String)>,String>{
 let c=db.0.lock().map_err(db_err)?;
 let integrity:String=c.query_row("PRAGMA quick_check",[],|r|r.get(0)).map_err(db_err)?;
 let mut s=c.prepare("PRAGMA foreign_key_check").map_err(db_err)?;
 let fk=s.exists([]).map_err(db_err)?;
 let bytes:i64=c.query_row("SELECT coalesce(sum(length(data)),0) FROM generated_thumbnails",[],|r|r.get(0)).map_err(db_err)?;
 Ok(vec![("Integrity".into(),integrity),("Foreign keys".into(),if fk{"Violations"}else{"OK"}.into()),("Generated thumbnail bytes".into(),bytes.to_string())])
}

pub(crate) fn cache_limit(c:&rusqlite::Connection)->i64{c.query_row("SELECT value FROM app_settings WHERE key='thumbnail_cache_mb'",[],|r|r.get::<_,String>(0)).ok().and_then(|s|s.parse::<i64>().ok()).filter(|n|(128..=20480).contains(n)).unwrap_or(128)}
#[tauri::command]pub fn thumbnail_cache_stats(db:State<'_,Database>)->Result<(i64,i64,i64),String>{let c=db.0.lock().map_err(db_err)?;let (n,b)=c.query_row("SELECT count(*),coalesce(sum(length(data)),0) FROM generated_thumbnails",[],|r|Ok((r.get(0)?,r.get(1)?))).map_err(db_err)?;Ok((n,b,cache_limit(&c)))}
#[tauri::command]pub fn set_thumbnail_cache_limit(mb:i64,db:State<'_,Database>)->Result<(),String>{if !(128..=20480).contains(&mb){return Err("Cache limit must be 128–20480 MiB".into())}let mut c=db.0.lock().map_err(db_err)?;let tx=c.transaction().map_err(db_err)?;tx.execute("INSERT INTO app_settings(key,value) VALUES('thumbnail_cache_mb',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[mb.to_string()]).map_err(db_err)?;tx.execute("DELETE FROM generated_thumbnails WHERE rowid IN (SELECT rowid FROM (SELECT rowid,sum(length(data)) OVER(ORDER BY accessed DESC,rowid DESC ROWS UNBOUNDED PRECEDING) AS cumulative FROM generated_thumbnails) WHERE cumulative>?1)",[mb*1048576]).map_err(db_err)?;tx.commit().map_err(db_err)}
