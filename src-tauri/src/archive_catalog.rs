use super::{Database,db_err};
use serde::{Serialize,Deserialize};
use tauri::{AppHandle,Manager,State};
use rusqlite::params;
use std::{fs,path::Path,process::{Command,Stdio},io::Read};
#[derive(Serialize,Deserialize)]pub struct Member{pub(crate) index:usize,pub(crate) name:String,pub(crate) size:u64,pub(crate) safe:bool,pub(crate) model:bool}
fn model(name:&str)->bool{Path::new(name).extension().and_then(|s|s.to_str()).map(|s|matches!(s.to_ascii_lowercase().as_str(),"stl"|"obj"|"3mf"|"step"|"stp"|"ply"|"glb"|"gltf"|"fbx"|"amf"|"off"|"iges"|"igs")).unwrap_or(false)}
fn safe(name:&str)->bool{!name.is_empty()&&!name.starts_with('/')&&!name.contains('\\')&&!name.contains(':')&&name.split('/').all(|p|!p.is_empty()&&p!="."&&p!=".."&&!p.ends_with('.')&&!p.ends_with(' ')&&!p.chars().any(|c|c.is_control()))}
fn seven_zip()->Result<std::path::PathBuf,String>{
 if let Ok(exe)=std::env::current_exe(){if let Some(dir)=exe.parent(){let bundled=dir.join("archive-tools").join("7z.exe");if bundled.is_file(){return Ok(bundled)}}}
 #[cfg(windows)] {for key in ["ProgramFiles","ProgramFiles(x86)"]{if let Some(p)=std::env::var_os(key){let exe=std::path::PathBuf::from(p).join("7-Zip").join("7z.exe");if exe.is_file(){return Ok(exe)}}}}
 Err("Bundled 7-Zip is missing; repair ModelVault or install 7-Zip in Program Files".into())
}
pub(crate) fn list_external(path:&str)->Result<Vec<Member>,String>{
 let bytes=run_external(&["l","-slt","-ba","-sccUTF-8","-pMODELVAULT_NO_PASSWORD","--",path],8*1024*1024)?;
 let text=String::from_utf8(bytes).map_err(db_err)?;let mut result=Vec::new();
 for block in text.replace("\r\n","\n").split("\n\n"){
 let fields:std::collections::HashMap<_,_>=block.lines().filter_map(|l|l.split_once(" = ")).collect();
 let Some(name)=fields.get("Path") else{continue};if fields.get("Folder")==Some(&"+"){continue}
 let Some(size)=fields.get("Size").and_then(|s|s.parse::<u64>().ok()) else{continue};
 if result.len()>=10000{return Err("Archive entry limit exceeded".into())}
 result.push(Member{index:result.len(),name:(*name).into(),size,safe:safe(name)&&size<=128*1024*1024&&!name.contains('*')&&!name.contains('?')&&!name.starts_with('@')&&fields.get("Encrypted")!=Some(&"+")&&!fields.contains_key("Symbolic Link")&&!fields.contains_key("Hard Link"),model:model(name)});
 }Ok(result)
}
pub(crate) fn run_external(args:&[&str],limit:usize)->Result<Vec<u8>,String>{
 use std::{time::{Instant,Duration},thread,sync::mpsc};
 let mut command=Command::new(seven_zip()?);
 command.args(args).stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::null());
 #[cfg(windows)] {use std::os::windows::process::CommandExt;command.creation_flags(0x08000000);}
 let mut child=command.spawn().map_err(db_err)?;
 let stdout=child.stdout.take().ok_or("Missing output")?;
 let (tx,rx)=mpsc::channel();thread::spawn(move||{let mut bytes=Vec::new();let result=stdout.take(limit as u64+1).read_to_end(&mut bytes).map(|_|bytes).map_err(db_err);let _=tx.send(result);});
 let start=Instant::now();let mut output=None;loop{
 if output.is_none(){if let Ok(result)=rx.try_recv(){match result{Ok(b) if b.len()<=limit=>output=Some(b),_=>{let _=child.kill();let _=child.wait();return Err("Archive output exceeds limit or failed".into())}}}}
 if start.elapsed()>Duration::from_secs(120){let _=child.kill();let _=child.wait();return Err("7-Zip operation timed out".into())}
 if let Some(status)=child.try_wait().map_err(db_err)?{if !status.success(){return Err("7-Zip operation failed".into())}if let Some(b)=output{return Ok(b)}}
 thread::sleep(Duration::from_millis(20));
 }
}
fn read_members(path:&str,format:&str)->Result<Vec<Member>,String>{
 let members=if format=="zip"{let mut z=zip::ZipArchive::new(fs::File::open(path).map_err(db_err)?).map_err(db_err)?;if z.len()>10000{return Err("Archive entry limit exceeded".into())}let mut v=vec![];for index in 0..z.len(){let f=z.by_index(index).map_err(db_err)?;if f.is_dir(){continue}let name=f.name().map_err(db_err)?.into_owned();let eligible=safe(&name)&&f.size()<=128*1024*1024&&f.unix_mode().map(|m|m&0o170000==0||m&0o170000==0o100000).unwrap_or(true);v.push(Member{index,size:f.size(),safe:eligible,model:model(&name),name});}v}else{list_external(path)?};
 Ok(members)
}
pub(crate) fn index_sync(db:&std::sync::Mutex<rusqlite::Connection>,id:i64)->Result<Vec<Member>,String>{
 let (path,format,size,modified):(String,String,Option<i64>,Option<String>)={let c=db.lock().map_err(db_err)?;c.query_row("SELECT path,format,size_bytes,modified_at FROM file_locations WHERE asset_id=?1 AND available=1 AND source_id IS NOT NULL AND format IN ('zip','7z','rar')",[id],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?))).map_err(db_err)?};
 let before=super::file_safety::regular(Path::new(&path))?;let actual_modified=before.modified().ok().map(|t|chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339());if size!=i64::try_from(before.len()).ok()||modified!=actual_modified{return Err("Archive changed since scan; rescan source".into())}let members=read_members(&path,&format)?;let after=super::file_safety::regular(Path::new(&path))?;
 if before.len()!=after.len()||before.modified().ok()!=after.modified().ok(){return Err("Archive changed during inspection".into())}
 let mut c=db.lock().map_err(db_err)?;let tx=c.transaction().map_err(db_err)?;
 let current:i64=tx.query_row("SELECT count(*) FROM file_locations WHERE asset_id=?1 AND path=?2 AND size_bytes IS ?3 AND modified_at IS ?4 AND available=1",params![id,path,size,modified],|r|r.get(0)).map_err(db_err)?;
 if current==0{return Err("Archive catalog changed".into())}
 tx.execute("DELETE FROM archive_members WHERE archive_id=?1",[id]).map_err(db_err)?;
 for m in &members{tx.execute("INSERT INTO archive_members VALUES(?1,?2,?3,?4,?5,?6)",params![id,m.index as i64,m.name,i64::try_from(m.size).map_err(db_err)?,m.safe,m.model]).map_err(db_err)?;}tx.execute("INSERT INTO archive_index_state VALUES(?1,?2,?3) ON CONFLICT(asset_id) DO UPDATE SET size_bytes=excluded.size_bytes,modified_at=excluded.modified_at",params![id,size,modified]).map_err(db_err)?;tx.commit().map_err(db_err)?;Ok(members)
}
#[tauri::command]pub async fn index_archive(id:i64,app:AppHandle)->Result<Vec<Member>,String>{
 tauri::async_runtime::spawn_blocking(move||{let db=app.state::<Database>();index_sync(&db.0,id)}).await.map_err(db_err)?
}
pub(crate) fn extract_external(app:&AppHandle,id:i64,index:usize,path:&str)->Result<String,String>{
 let before=super::file_safety::regular(Path::new(path))?;let members=list_external(path)?;let m=members.iter().find(|m|m.index==index).ok_or("Entry missing")?;
 if !m.safe||!m.model||members.iter().filter(|x|x.name.eq_ignore_ascii_case(&m.name)).count()!=1{return Err("Unsafe or ambiguous archive entry".into())}
 let bytes=run_external(&["x","-so","-spd","-y","-pMODELVAULT_NO_PASSWORD","--",path,&m.name],128*1024*1024)?;
 if !super::file_safety::unchanged(&before,&super::file_safety::regular(Path::new(path))?){return Err("Archive changed during extraction".into())}if bytes.len() as u64!=m.size{return Err("Unexpected extracted size".into())}
 let dest=super::archives::cache_destination(app,id,index,&m.name)?;
 use std::io::Write;let mut out=fs::OpenOptions::new().write(true).create_new(true).open(&dest).map_err(db_err)?;
 let cleanup=super::file_safety::RemoveOnDrop::new(dest.clone());let result=out.write_all(&bytes).and_then(|_|out.flush());drop(out);result.map_err(db_err)?;cleanup.disarm();Ok(dest.to_string_lossy().into_owned())
}

#[derive(Serialize)]pub struct Hit{archive_id:i64,archive_name:String,name:String,size:i64}
#[tauri::command]pub fn search_archive_members(query:String,db:State<'_,Database>)->Result<Vec<Hit>,String>{
 let c=db.0.lock().map_err(db_err)?;let mut s=c.prepare("SELECT DISTINCT m.archive_id,a.display_name,m.name,m.size_bytes FROM archive_members m JOIN assets a ON a.id=m.archive_id JOIN file_locations f ON f.asset_id=a.id WHERE f.available=1 AND f.source_id IS NOT NULL AND m.model=1 AND instr(lower(m.name),lower(?1))>0 ORDER BY m.name LIMIT 500").map_err(db_err)?;let rows=s.query_map([query],|r|Ok(Hit{archive_id:r.get(0)?,archive_name:r.get(1)?,name:r.get(2)?,size:r.get(3)?})).map_err(db_err)?;rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
}
#[tauri::command]pub async fn clear_extracted(app:AppHandle)->Result<u64,String>{
 tauri::async_runtime::spawn_blocking(move||{let _guard=super::archives::CACHE_LOCK.lock().map_err(db_err)?;let root=app.path().app_data_dir().map_err(db_err)?.join("extracted");if !root.exists(){return Ok(0)}let meta=fs::symlink_metadata(&root).map_err(db_err)?;if !meta.is_dir()||meta.file_type().is_symlink(){return Err("Unsafe cache directory".into())}
 #[cfg(windows)]{use std::os::windows::fs::MetadataExt;if meta.file_attributes()&0x400!=0{return Err("Unsafe cache directory".into())}}
 let mut count=0;for e in fs::read_dir(root).map_err(db_err)?{let e=e.map_err(db_err)?;let p=e.path();let m=fs::symlink_metadata(&p).map_err(db_err)?;if !m.is_file()||m.file_type().is_symlink(){continue}let Some(stem)=p.file_stem().and_then(|s|s.to_str())else{continue};let parts:Vec<_>=stem.split('-').collect();if parts.len()==3&&parts.iter().all(|s|!s.is_empty()&&s.bytes().all(|b|b.is_ascii_digit()))&&model(&p.to_string_lossy()){fs::remove_file(p).map_err(db_err)?;count+=1}}Ok(count)}).await.map_err(db_err)?
}

pub(crate) fn index_if_changed(db:&std::sync::Mutex<rusqlite::Connection>,id:i64)->Result<(),String>{let fresh:bool={let c=db.lock().map_err(db_err)?;c.query_row("SELECT EXISTS(SELECT 1 FROM archive_index_state s JOIN file_locations f ON f.asset_id=s.asset_id WHERE s.asset_id=?1 AND s.size_bytes IS f.size_bytes AND s.modified_at IS f.modified_at AND f.modified_at IS NOT NULL)",[id],|r|r.get(0)).map_err(db_err)?};if !fresh{index_sync(db,id)?;}Ok(())}

#[tauri::command]
pub async fn cached_archive_members(id:i64,app:AppHandle)->Result<Vec<Member>,String>{
 tauri::async_runtime::spawn_blocking(move||{
 let db=app.state::<Database>();index_if_changed(&db.0,id)?;
 let c=db.0.lock().map_err(db_err)?;
 let mut s=c.prepare("SELECT entry_index,name,size_bytes,safe,model FROM archive_members WHERE archive_id=?1 ORDER BY entry_index").map_err(db_err)?;
 let rows=s.query_map([id],|r|Ok(Member{index:usize::try_from(r.get::<_,i64>(0)?).map_err(|e|rusqlite::Error::FromSqlConversionFailure(0,rusqlite::types::Type::Integer,Box::new(e)))?,name:r.get(1)?,size:u64::try_from(r.get::<_,i64>(2)?).map_err(|e|rusqlite::Error::FromSqlConversionFailure(2,rusqlite::types::Type::Integer,Box::new(e)))?,safe:r.get(3)?,model:r.get(4)?})).map_err(db_err)?;
 rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
 }).await.map_err(db_err)?
}
