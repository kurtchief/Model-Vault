use super::{Database,db_err};
use rusqlite::{params,Connection,OptionalExtension};
use serde::Serialize;
use std::{fs,path::{Path,PathBuf},sync::Mutex};
use tauri::{Manager,State,AppHandle};

fn format(path:&Path)->Option<String>{
 let ext=path.extension()?.to_str()?.to_ascii_lowercase();
 matches!(ext.as_str(),"stl"|"obj"|"3mf"|"step"|"stp"|"iges"|"igs"|"ply"|"glb"|"gltf"|"fbx"|"amf"|"off"|"scad"|"blend"|"zip"|"7z"|"rar").then_some(ext)
}
#[derive(Serialize)]
pub struct Job {id:i64,source_id:Option<i64>,status:String,discovered:i64,errors:i64}
#[derive(Serialize)]
pub struct Model {id:i64,name:String,path:String,format:String,size_bytes:Option<i64>,modified_at:Option<String>,available:bool}
#[derive(Serialize)]
pub struct Library {total:i64,models:Vec<Model>}
#[tauri::command]
pub fn library_page(offset:u32,db:State<'_,Database>)->Result<Library,String>{
 let c=db.0.lock().map_err(db_err)?;
 let total=c.query_row("SELECT count(*) FROM file_locations WHERE source_id IS NOT NULL",[],|r|r.get(0)).map_err(db_err)?;
 let mut s=c.prepare("SELECT a.id,a.display_name,f.path,f.format,f.size_bytes,f.modified_at,f.available FROM file_locations f JOIN assets a ON a.id=f.asset_id WHERE f.source_id IS NOT NULL ORDER BY a.display_name COLLATE NOCASE,f.id LIMIT 100 OFFSET ?1").map_err(db_err)?;
 let models=s.query_map([offset],|r|Ok(Model{id:r.get(0)?,name:r.get(1)?,path:r.get(2)?,format:r.get(3)?,size_bytes:r.get(4)?,modified_at:r.get(5)?,available:r.get(6)?})).map_err(db_err)?.collect::<Result<Vec<_>,_>>().map_err(db_err)?;
 Ok(Library{total,models})
}
#[tauri::command]
pub fn scan_jobs(db:State<'_,Database>)->Result<Vec<Job>,String>{
 let c=db.0.lock().map_err(db_err)?;
 let mut s=c.prepare("SELECT id,source_id,status,discovered,errors FROM scan_jobs ORDER BY id DESC LIMIT 100").map_err(db_err)?;
 let rows=s.query_map([],|r|Ok(Job{id:r.get(0)?,source_id:r.get(1)?,status:r.get(2)?,discovered:r.get(3)?,errors:r.get(4)?})).map_err(db_err)?;
 rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
}
#[tauri::command]
pub fn cancel_scan(id:i64,db:State<'_,Database>)->Result<(),String>{
 db.0.lock().map_err(db_err)?.execute("UPDATE scan_jobs SET status='cancelling' WHERE id=?1 AND status='running'",[id]).map_err(db_err)?;Ok(())
}
#[tauri::command]
pub fn start_scan(source_id:i64,app:AppHandle,db:State<'_,Database>)->Result<i64,String>{
 let c=db.0.lock().map_err(db_err)?;
 let active:i64=c.query_row("SELECT count(*) FROM scan_jobs WHERE status IN ('running','cancelling')",[],|r|r.get(0)).map_err(db_err)?;
 if active>0{return Err("Another scan is already active".into());}
 let (root,include_subfolders):(String,bool)=c.query_row("SELECT path,include_subfolders FROM sources WHERE id=?1 AND enabled=1",[source_id],|r|Ok((r.get(0)?,r.get(1)?))).map_err(db_err)?;
 c.execute("INSERT INTO scan_jobs(source_id,status) VALUES(?1,'running')",[source_id]).map_err(db_err)?;
 let id=c.last_insert_rowid();drop(c);
 std::thread::spawn(move||{
 let state=app.state::<Database>();
 let result=scan(&state.0,source_id,id,PathBuf::from(root),include_subfolders);
 if let Err(ref e)=result{super::scheduler::log(&state,"error",&format!("Scan {id}: {e}"));}else{super::scheduler::log(&state,"info",&format!("Scan {id} ended"));}
 if let Ok(c)=state.0.lock(){
 if let Err(e)=result {let _=record_error(&c,id,"", &e);let _=c.execute("UPDATE scan_jobs SET status='failed',finished_at=CURRENT_TIMESTAMP WHERE id=?1",[id]);}
 };
 });Ok(id)
}
fn record_error(c:&Connection,id:i64,path:&str,message:&str)->Result<(),String>{
 c.execute("INSERT INTO scan_errors(job_id,path,message) SELECT ?1,?2,?3 WHERE (SELECT errors FROM scan_jobs WHERE id=?1)<10000",params![id,path,message]).map_err(db_err)?;
 c.execute("UPDATE scan_jobs SET errors=errors+1 WHERE id=?1",[id]).map_err(db_err)?;Ok(())
}
fn index_file(c:&mut Connection,source:i64,job:i64,path:&Path,ext:&str,meta:&fs::Metadata)->Result<(),String>{
 let p=path.to_str().ok_or("Unsupported non-Unicode path")?;
 let name=path.file_name().and_then(|s|s.to_str()).ok_or("Invalid filename")?;
 let modified=meta.modified().ok().map(|t|chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());
 let size=i64::try_from(meta.len()).map_err(db_err)?;
 let tx=c.transaction().map_err(db_err)?;
 let existing:Option<(i64,Option<i64>)>=tx.query_row("SELECT asset_id,source_id FROM file_locations WHERE path=?1",[p],|r|Ok((r.get(0)?,r.get(1)?))).optional().map_err(db_err)?;
 if let Some((asset,owner))=existing {
 if owner.is_some() && owner!=Some(source){return Ok(());}
 tx.execute("DELETE FROM archive_index_state WHERE asset_id=?1 AND EXISTS(SELECT 1 FROM file_locations WHERE path=?2 AND (size_bytes IS NOT ?3 OR modified_at IS NOT ?4))",params![asset,p,size,modified]).map_err(db_err)?;
 tx.execute("DELETE FROM archive_members WHERE archive_id=?1 AND EXISTS(SELECT 1 FROM file_locations WHERE path=?2 AND (size_bytes IS NOT ?3 OR modified_at IS NOT ?4))",params![asset,p,size,modified]).map_err(db_err)?;
 tx.execute("UPDATE file_locations SET sha256=CASE WHEN size_bytes IS ?1 AND modified_at IS ?2 THEN sha256 ELSE NULL END,size_bytes=?1,modified_at=?2,format=?3,available=1,seen_job=?4,source_id=?5 WHERE path=?6",params![size,modified,ext,job,source,p]).map_err(db_err)?;
 }else{
 tx.execute("INSERT INTO assets(display_name) VALUES(?1)",[name]).map_err(db_err)?;
 let asset=tx.last_insert_rowid();
 tx.execute("INSERT INTO file_locations(asset_id,source_id,path,size_bytes,modified_at,format,seen_job) VALUES(?1,?2,?3,?4,?5,?6,?7)",params![asset,source,p,size,modified,ext,job]).map_err(db_err)?;
 }
 tx.execute("UPDATE scan_jobs SET discovered=discovered+1 WHERE id=?1",[job]).map_err(db_err)?;
 tx.commit().map_err(db_err)
}
fn scan(db:&Mutex<Connection>,source:i64,job:i64,root:PathBuf,include_subfolders:bool)->Result<(),String>{
 if let Ok(meta)=fs::symlink_metadata(&root){if !meta.is_dir()||meta.file_type().is_symlink(){return Err("Unsafe source root".into())}
 #[cfg(windows)] {use std::os::windows::fs::MetadataExt;if meta.file_attributes() & 0x400 !=0{return Err("Source root is a reparse point".into())}}}
 let mut dirs=vec![root];
 while let Some(dir)=dirs.pop(){
 let status:String=db.lock().map_err(db_err)?.query_row("SELECT status FROM scan_jobs WHERE id=?1",[job],|r|r.get(0)).map_err(db_err)?;
 if status!="running"{break;}
 let entries=match fs::read_dir(&dir){Ok(e)=>e,Err(e)=>{record_error(&*db.lock().map_err(db_err)?,job,&dir.to_string_lossy(),&e.to_string())?;continue;}};
 for entry in entries{
 let status:String=db.lock().map_err(db_err)?.query_row("SELECT status FROM scan_jobs WHERE id=?1",[job],|r|r.get(0)).map_err(db_err)?;
 if status!="running"{break;}
 let result=(||->Result<(),String>{
 let entry=entry.map_err(db_err)?;let path=entry.path();let meta=fs::symlink_metadata(&path).map_err(db_err)?;
 if meta.file_type().is_symlink(){return Ok(());}
 #[cfg(windows)] {use std::os::windows::fs::MetadataExt;if meta.file_attributes() & 0x400 !=0{return Ok(());}}
 if meta.is_dir(){if include_subfolders{dirs.push(path);}}else if meta.is_file(){if let Some(ext)=format(&path){{let mut c=db.lock().map_err(db_err)?;index_file(&mut c,source,job,&path,&ext,&meta)?;}
 if matches!(ext.as_str(),"zip"|"7z"|"rar"){
 let id:Option<i64>={let c=db.lock().map_err(db_err)?;c.query_row("SELECT asset_id FROM file_locations WHERE path=?1 AND source_id=?2",params![path.to_string_lossy().as_ref(),source],|r|r.get(0)).optional().map_err(db_err)?};
 if let Some(id)=id{if let Err(e)=super::archive_catalog::index_if_changed(db,id){let c=db.lock().map_err(db_err)?;c.execute("INSERT INTO diagnostic_events(level,message) VALUES('warning',?1)",[format!("Archive inspection: {}: {}",path.display(),e)]).map_err(db_err)?;}}
 }}}
 Ok(())})();
 if let Err(e)=result{record_error(&*db.lock().map_err(db_err)?,job,&dir.to_string_lossy(),&e)?;}
 }
 }
 let mut c=db.lock().map_err(db_err)?;let tx=c.transaction().map_err(db_err)?;
 let (status,errors):(String,i64)=tx.query_row("SELECT status,errors FROM scan_jobs WHERE id=?1",[job],|r|Ok((r.get(0)?,r.get(1)?))).map_err(db_err)?;
 let final_status=if status=="cancelling"{"cancelled"}else if errors>0{"partial"}else{"completed"};
 if final_status=="completed"{tx.execute("UPDATE file_locations SET available=0 WHERE source_id=?1 AND seen_job IS NOT ?2",params![source,job]).map_err(db_err)?;}
 tx.execute("UPDATE scan_jobs SET status=?1,finished_at=CURRENT_TIMESTAMP WHERE id=?2",params![final_status,job]).map_err(db_err)?;
 tx.commit().map_err(db_err)
}
#[cfg(test)]
mod tests{
 use super::*;
 #[test] fn extensions(){assert_eq!(format(Path::new("part.STL")).as_deref(),Some("stl"));assert!(format(Path::new("notes.txt")).is_none());}
 #[test] fn recursion_scope(){
 let root=std::env::temp_dir().join(format!("modelvault-scope-{}-{}",std::process::id(),chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()));
 fs::create_dir_all(root.join("nested")).unwrap();
 fs::write(root.join("root.stl"),b"test").unwrap();fs::write(root.join("nested/child.stl"),b"test").unwrap();
 let c=super::super::initialize_db(&root.join("catalog.db")).unwrap();
 c.execute("INSERT INTO sources(id,path) VALUES(1,?1)",[root.to_string_lossy().as_ref()]).unwrap();
 c.execute("INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running')",[]).unwrap();
 let db=Mutex::new(c);scan(&db,1,1,root.clone(),false).unwrap();
 {let c=db.lock().unwrap();assert_eq!(c.query_row("SELECT count(*) FROM file_locations WHERE available=1",[],|r|r.get::<_,i64>(0)).unwrap(),1);c.execute("INSERT INTO scan_jobs(id,source_id,status) VALUES(2,1,'running')",[]).unwrap();}
 scan(&db,1,2,root.clone(),true).unwrap();
 assert_eq!(db.lock().unwrap().query_row("SELECT count(*) FROM file_locations WHERE available=1",[],|r|r.get::<_,i64>(0)).unwrap(),2);
 drop(db);fs::remove_dir_all(root).unwrap();
 }
 #[test] fn missing_source_preserves_catalog(){
 let c=Connection::open_in_memory().unwrap();
 c.execute_batch(include_str!("../migrations/001_initial.sql")).unwrap();
 c.execute_batch(include_str!("../migrations/002_scan.sql")).unwrap();c.execute_batch(include_str!("../migrations/003_organization.sql")).unwrap();c.execute_batch(include_str!("../migrations/004_archives.sql")).unwrap();
 c.execute_batch("INSERT INTO sources(id,path) VALUES(1,'missing'); INSERT INTO assets(id,display_name) VALUES(1,'part'); INSERT INTO file_locations(asset_id,source_id,path) VALUES(1,1,'part.stl'); INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running');").unwrap();
 let db=Mutex::new(c);scan(&db,1,1,PathBuf::from("nonexistent-modelvault-test-folder"),true).unwrap();
 let c=db.lock().unwrap();assert_eq!(c.query_row("SELECT available FROM file_locations",[],|r|r.get::<_,i64>(0)).unwrap(),1);
 }
}
