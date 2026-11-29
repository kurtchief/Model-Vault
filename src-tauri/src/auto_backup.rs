use super::{Database,db_err};
use rusqlite::{Connection,OptionalExtension,params};
use tauri::{AppHandle,Manager,State};
#[derive(serde::Serialize)]
pub struct BackupSettings{hours:i64,last:Option<String>,folder:String}
fn interval(c:&Connection)->Result<i64,String>{Ok(c.query_row("SELECT value FROM app_settings WHERE key='auto_backup_hours'",[],|r|r.get::<_,String>(0)).optional().map_err(db_err)?.and_then(|s|s.parse::<i64>().ok()).filter(|v|matches!(v,24|168)).unwrap_or(0))}
fn folder(app:&AppHandle)->Result<std::path::PathBuf,String>{Ok(app.path().app_data_dir().map_err(db_err)?.join("scheduled-backups"))}
#[tauri::command]
pub fn auto_backup_settings(app:AppHandle,db:State<'_,Database>)->Result<BackupSettings,String>{let c=db.0.lock().map_err(db_err)?;Ok(BackupSettings{hours:interval(&c)?,last:c.query_row("SELECT value FROM app_settings WHERE key='auto_backup_last'",[],|r|r.get(0)).optional().map_err(db_err)?,folder:folder(&app)?.to_string_lossy().into_owned()})}
#[tauri::command]
pub fn set_auto_backup(hours:i64,db:State<'_,Database>)->Result<(),String>{if !matches!(hours,0|24|168){return Err("Choose off, daily or weekly".into())}db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('auto_backup_hours',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[hours.to_string()]).map_err(db_err)?;Ok(())}
pub fn tick(app:&AppHandle)->Result<(),String>{
 let db=app.state::<Database>();let c=db.0.lock().map_err(db_err)?;
 let hours=interval(&c)?;if hours==0{return Ok(())}
 let due:bool=c.query_row("SELECT NOT EXISTS(SELECT 1 FROM scan_jobs WHERE status IN ('running','cancelling')) AND coalesce((SELECT unixepoch(value) FROM app_settings WHERE key='auto_backup_last'),0)+?1*3600<=unixepoch() AND coalesce((SELECT CAST(value AS INTEGER) FROM app_settings WHERE key='auto_backup_attempt'),0)+900<=unixepoch()",[hours],|r|r.get(0)).map_err(db_err)?;
 if !due{return Ok(())}
 c.execute("INSERT INTO app_settings(key,value) VALUES('auto_backup_attempt',unixepoch()) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[]).map_err(db_err)?;
 let dir=folder(app)?;std::fs::create_dir_all(&dir).map_err(db_err)?;
 let meta=std::fs::symlink_metadata(&dir).map_err(db_err)?;if !meta.is_dir()||meta.file_type().is_symlink(){return Err("Unsafe backup directory".into())}
 #[cfg(windows)]{use std::os::windows::fs::MetadataExt;if meta.file_attributes()&0x400!=0{return Err("Unsafe backup directory".into())}}
 let path=dir.join(format!("catalog-{}.db",chrono::Utc::now().format("%Y%m%d-%H%M%S-%f")));
 let path_str=path.to_str().ok_or("Invalid backup path")?;
 if path.exists(){return Err("Backup path already exists".into())}
 c.execute("VACUUM INTO ?1",params![path_str]).map_err(db_err)?;
 let check=Connection::open_with_flags(&path,rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).map_err(db_err)?;
 let integrity:String=check.query_row("PRAGMA quick_check",[],|r|r.get(0)).map_err(db_err)?;
 if integrity!="ok"{return Err("Scheduled backup integrity check failed".into())}
 c.execute("INSERT INTO app_settings(key,value) VALUES('auto_backup_last',CURRENT_TIMESTAMP) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[]).map_err(db_err)?;
 drop(c);super::scheduler::log(&db,"info",&format!("Scheduled catalog backup: {}",path.display()));Ok(())
}
#[cfg(test)]mod tests{use super::*;#[test]fn interval_defaults_off(){let c=Connection::open_in_memory().unwrap();c.execute_batch("CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT);").unwrap();assert_eq!(interval(&c).unwrap(),0);c.execute("INSERT INTO app_settings VALUES('auto_backup_hours','24')",[]).unwrap();assert_eq!(interval(&c).unwrap(),24);}}
