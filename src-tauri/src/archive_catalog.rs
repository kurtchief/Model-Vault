use super::{Database,db_err};
use serde::{Serialize,Deserialize};
use tauri::{AppHandle,Manager,State};
use rusqlite::params;
use std::{fs,path::Path,process::{Command,Stdio},io::Read};
#[derive(Serialize,Deserialize)]pub struct Member{index:usize,name:String,size:u64,safe:bool,model:bool}
fn model(name:&str)->bool{Path::new(name).extension().and_then(|s|s.to_str()).map(|s|matches!(s.to_ascii_lowercase().as_str(),"stl"|"obj"|"3mf"|"step"|"stp"|"ply"|"glb"|"gltf"|"fbx"|"amf"|"off"|"iges"|"igs")).unwrap_or(false)}
fn safe(name:&str)->bool{!name.is_empty()&&!name.starts_with('/')&&!name.contains('\\')&&!name.contains(':')&&name.split('/').all(|p|!p.is_empty()&&p!="."&&p!=".."&&!p.ends_with('.')&&!p.ends_with(' ')&&!p.chars().any(|c|c.is_control()))}
fn seven_zip()->Result<std::path::PathBuf,String>{
 #[cfg(windows)] {for key in ["ProgramFiles","ProgramFiles(x86)"]{if let Some(p)=std::env::var_os(key){let exe=std::path::PathBuf::from(p).join("7-Zip").join("7z.exe");if exe.is_file(){return Ok(exe)}}}}
 Err("Install 7-Zip in its standard Program Files directory to inspect 7Z/RAR archives".into())
}
fn list_external(path:&str)->Result<Vec<Member>,String>{
 let mut child=Command::new(seven_zip()?).args(["l","-slt","-ba","-sccUTF-8","-pMODELVAULT_NO_PASSWORD","--",path]).stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::null()).spawn().map_err(db_err)?;
 let mut bytes=Vec::new();let read=child.stdout.take().ok_or("Missing output")?.take(8*1024*1024+1).read_to_end(&mut bytes);
 if read.is_err()||bytes.len()>8*1024*1024{let _=child.kill();let _=child.wait();return Err("Archive listing exceeds limit".into())}
 if !child.wait().map_err(db_err)?.success(){return Err("7-Zip could not list archive".into())}
 let text=String::from_utf8(bytes).map_err(db_err)?;let mut result=Vec::new();
 for block in text.replace("\r\n","\n").split("\n\n"){
 let fields:std::collections::HashMap<_,_>=block.lines().filter_map(|l|l.split_once(" = ")).collect();
 let Some(name)=fields.get("Path") else{continue};if fields.get("Folder")==Some(&"+"){continue}
 let Some(size)=fields.get("Size").and_then(|s|s.parse::<u64>().ok()) else{continue};
 if result.len()>=10000{return Err("Archive entry limit exceeded".into())}
 result.push(Member{index:result.len(),name:(*name).into(),size,safe:false,model:model(name)});
 }Ok(result)
}
#[tauri::command]pub async fn index_archive(id:i64,app:AppHandle)->Result<Vec<Member>,String>{
 tauri::async_runtime::spawn_blocking(move||{
 let db=app.state::<Database>();let (path,format):(String,String)={let c=db.0.lock().map_err(db_err)?;c.query_row("SELECT path,format FROM file_locations WHERE asset_id=?1 AND available=1 AND source_id IS NOT NULL AND format IN ('zip','7z','rar')",[id],|r|Ok((r.get(0)?,r.get(1)?))).map_err(db_err)?};
 let members=if format=="zip"{let mut z=zip::ZipArchive::new(fs::File::open(&path).map_err(db_err)?).map_err(db_err)?;if z.len()>10000{return Err("Archive entry limit exceeded".into())}let mut v=vec![];for index in 0..z.len(){let f=z.by_index(index).map_err(db_err)?;if f.is_dir(){continue}let name=f.name().to_string();let eligible=safe(&name)&&f.size()<=128*1024*1024&&f.unix_mode().map(|m|m&0o170000==0||m&0o170000==0o100000).unwrap_or(true);v.push(Member{index,size:f.size(),safe:eligible,model:model(&name),name});}v}else{list_external(&path)?};
 let mut c=db.0.lock().map_err(db_err)?;let tx=c.transaction().map_err(db_err)?;tx.execute("DELETE FROM archive_members WHERE archive_id=?1",[id]).map_err(db_err)?;
 for m in &members{tx.execute("INSERT INTO archive_members VALUES(?1,?2,?3,?4,?5,?6)",params![id,m.index as i64,m.name,i64::try_from(m.size).map_err(db_err)?,m.safe,m.model]).map_err(db_err)?;}tx.commit().map_err(db_err)?;Ok(members)
 }).await.map_err(db_err)?
}
#[derive(Serialize)]pub struct Hit{archive_id:i64,archive_name:String,name:String,size:i64}
#[tauri::command]pub fn search_archive_members(query:String,db:State<'_,Database>)->Result<Vec<Hit>,String>{
 let c=db.0.lock().map_err(db_err)?;let mut s=c.prepare("SELECT DISTINCT m.archive_id,a.display_name,m.name,m.size_bytes FROM archive_members m JOIN assets a ON a.id=m.archive_id JOIN file_locations f ON f.asset_id=a.id WHERE f.available=1 AND f.source_id IS NOT NULL AND m.model=1 AND instr(lower(m.name),lower(?1))>0 ORDER BY m.name LIMIT 500").map_err(db_err)?;let rows=s.query_map([query],|r|Ok(Hit{archive_id:r.get(0)?,archive_name:r.get(1)?,name:r.get(2)?,size:r.get(3)?})).map_err(db_err)?;rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
}
#[tauri::command]pub async fn clear_extracted(app:AppHandle)->Result<u64,String>{
 tauri::async_runtime::spawn_blocking(move||{let root=app.path().app_data_dir().map_err(db_err)?.join("extracted");if !root.exists(){return Ok(0)}let meta=fs::symlink_metadata(&root).map_err(db_err)?;if !meta.is_dir()||meta.file_type().is_symlink(){return Err("Unsafe cache directory".into())}
 #[cfg(windows)]{use std::os::windows::fs::MetadataExt;if meta.file_attributes()&0x400!=0{return Err("Unsafe cache directory".into())}}
 let mut count=0;for e in fs::read_dir(root).map_err(db_err)?{let e=e.map_err(db_err)?;let p=e.path();let m=fs::symlink_metadata(&p).map_err(db_err)?;if !m.is_file()||m.file_type().is_symlink(){continue}let Some(stem)=p.file_stem().and_then(|s|s.to_str())else{continue};let parts:Vec<_>=stem.split('-').collect();if parts.len()==3&&parts.iter().all(|s|!s.is_empty()&&s.bytes().all(|b|b.is_ascii_digit()))&&model(&p.to_string_lossy()){fs::remove_file(p).map_err(db_err)?;count+=1}}Ok(count)}).await.map_err(db_err)?
}
