use super::{Database,db_err};
use serde::Serialize;
use sha2::{Sha256,Digest};
use rusqlite::params;
use tauri::{AppHandle,Manager,State};
use std::{path::Path,io::Read,collections::BTreeMap};
#[derive(Serialize)]pub struct ArchiveReport{hashed:usize,skipped:usize,errors:Vec<String>,next_after:Option<i64>}
#[tauri::command]
pub async fn hash_archive_members(after:i64,app:AppHandle)->Result<ArchiveReport,String>{
 tauri::async_runtime::spawn_blocking(move||{
 let db=app.state::<Database>();
 let rows={let c=db.0.lock().map_err(db_err)?;
 let mut s=c.prepare("SELECT f.id,f.path,f.format,f.size_bytes,f.modified_at FROM file_locations f JOIN sources src ON src.id=f.source_id WHERE f.id>?1 AND f.available=1 AND src.enabled=1 AND f.format IN ('zip','7z','rar') AND f.size_bytes IS NOT NULL AND f.modified_at IS NOT NULL ORDER BY f.id LIMIT 1").map_err(db_err)?;
 let rows=s.query_map([after],|r|Ok((r.get::<_,i64>(0)?,r.get::<_,String>(1)?,r.get::<_,String>(2)?,r.get::<_,i64>(3)?,r.get::<_,String>(4)?))).map_err(db_err)?.collect::<Result<Vec<_>,_>>().map_err(db_err)?;rows};
 let mut report=ArchiveReport{hashed:0,skipped:0,errors:vec![],next_after:None};
 for (id,path,format,size,stamp) in rows{
 report.next_after=Some(id);
 let result=(||->Result<(),String>{
 let before=super::file_safety::regular(Path::new(&path))?;
 if before.len() as i64!=size||before.modified().ok().map(|t|chrono::DateTime::<chrono::Utc>::from(t).to_rfc3339()).as_deref()!=Some(stamp.as_str()){return Err("Archive changed; rescan source".into())}
 let existing={let c=db.0.lock().map_err(db_err)?;let mut s=c.prepare("SELECT entry_index FROM archive_member_hashes WHERE location_id=?1 AND archive_size=?2 AND archive_modified=?3").map_err(db_err)?;let r=s.query_map(params![id,size,stamp],|r|r.get::<_,i64>(0)).map_err(db_err)?.collect::<Result<std::collections::HashSet<_>,_>>().map_err(db_err)?;r};
 let mut save=|index:usize,name:&str,bytes:&[u8]|->Result<(),String>{
 if !super::file_safety::unchanged(&before,&super::file_safety::regular(Path::new(&path))?){return Err("Archive changed during hashing".into())}
 let hash=format!("{:x}",Sha256::digest(bytes));let c=db.0.lock().map_err(db_err)?;
 let n=c.execute("INSERT OR REPLACE INTO archive_member_hashes SELECT id,?4,size_bytes,modified_at,?5,?6,?7 FROM file_locations WHERE id=?1 AND size_bytes=?2 AND modified_at=?3 AND available=1",params![id,size,stamp,index as i64,name,bytes.len() as i64,hash]).map_err(db_err)?;
 if n!=1{return Err("Catalog changed during archive hashing".into())}Ok(())};
 let eligible=|name:&str|Path::new(name).extension().and_then(|v|v.to_str()).is_some_and(|e|matches!(e.to_ascii_lowercase().as_str(),"stl"|"obj"|"ply"|"off"|"3mf"|"amf"|"step"|"stp"|"iges"|"igs"|"glb"|"gltf"|"fbx"));
 let mut budget=0u64;
 if format=="zip"{
 let mut z=zip::ZipArchive::new(std::fs::File::open(&path).map_err(db_err)?).map_err(db_err)?;
 if z.len()>10000{return Err("Archive entry limit exceeded".into())}
 for i in 0..z.len(){let mut entry=z.by_index(i).map_err(db_err)?;let name=entry.name().map_err(db_err)?.into_owned();let n=entry.size();
 if entry.is_dir()||!eligible(&name)||entry.enclosed_name().is_none()||entry.unix_mode().is_some_and(|m|m&0o170000!=0&&m&0o170000!=0o100000)||n>67108864{continue}
 if existing.contains(&(i as i64)){report.skipped+=1;continue}
 if budget+n>268435456{return Err("Per-pass archive budget reached; run again to continue".into())}budget+=n;
 let mut bytes=Vec::new();(&mut entry).take(67108865).read_to_end(&mut bytes).map_err(db_err)?;if bytes.len() as u64!=n{return Err("Archive member size mismatch".into())}
 save(i,&name,&bytes)?;report.hashed+=1;
 }
 }else{
 let members=super::archive_catalog::list_external(&path)?;
 for m in &members{if !m.safe||!m.model||!eligible(&m.name)||m.size>67108864||members.iter().filter(|x|x.name.eq_ignore_ascii_case(&m.name)).count()!=1{continue}
 if existing.contains(&(m.index as i64)){report.skipped+=1;continue}
 if budget+m.size>268435456{return Err("Per-pass archive budget reached; run again to continue".into())}budget+=m.size;
 let bytes=super::archive_catalog::run_external(&["x","-so","-spd","-y","-pMODELVAULT_NO_PASSWORD","--",&path,&m.name],67108864)?;
 if bytes.len() as u64!=m.size{return Err("Archive member size mismatch".into())}save(m.index,&m.name,&bytes)?;report.hashed+=1;
 }
 }Ok(())})();
 if let Err(e)=result{report.errors.push(format!("{path}: {e}"))}
 }Ok(report)
 }).await.map_err(db_err)?
}
#[derive(Serialize)]pub struct ArchiveMatch{archive_path:String,member:String,other_path:String,other_member:Option<String>,sha256:String,size_bytes:i64}
#[tauri::command]
pub fn archive_duplicate_matches(db:State<'_,Database>)->Result<Vec<ArchiveMatch>,String>{
 let c=db.0.lock().map_err(db_err)?;
 let mut s=c.prepare("WITH valid AS (SELECT h.*,f.path FROM archive_member_hashes h JOIN file_locations f ON f.id=h.location_id JOIN sources s ON s.id=f.source_id WHERE f.available=1 AND s.enabled=1 AND h.archive_size=f.size_bytes AND h.archive_modified=f.modified_at) SELECT h.path,h.name,f.path,NULL,h.sha256,h.size_bytes FROM valid h JOIN file_locations f ON f.sha256=h.sha256 AND f.size_bytes=h.size_bytes JOIN sources s ON s.id=f.source_id WHERE f.available=1 AND s.enabled=1 UNION ALL SELECT a.path,a.name,b.path,b.name,a.sha256,a.size_bytes FROM valid a JOIN valid b ON a.sha256=b.sha256 AND a.size_bytes=b.size_bytes AND (a.location_id<b.location_id OR (a.location_id=b.location_id AND a.entry_index<b.entry_index)) LIMIT 1000").map_err(db_err)?;
 let rows=s.query_map([],|r|Ok(ArchiveMatch{archive_path:r.get(0)?,member:r.get(1)?,other_path:r.get(2)?,other_member:r.get(3)?,sha256:r.get(4)?,size_bytes:r.get(5)?})).map_err(db_err)?;
 rows.collect::<Result<Vec<_>,_>>().map_err(db_err)
}
#[derive(Serialize)]pub struct FolderReport{left_total:usize,right_total:usize,left_hashed:usize,right_hashed:usize,matching:usize,identical_indexed_models:bool}
#[tauri::command]
pub fn compare_model_folders(left:String,right:String,db:State<'_,Database>)->Result<FolderReport,String>{
 let normalize=|s:String|->String{format!("{}/",s.trim().replace('\\',"/").trim_end_matches('/').to_lowercase())};
 if left.trim().is_empty()||right.trim().is_empty(){return Err("Enter two indexed folder paths".into())}
 let (left,right)=(normalize(left),normalize(right));if left==right||left.starts_with(&right)||right.starts_with(&left){return Err("Choose distinct non-overlapping folders".into())}
 let c=db.0.lock().map_err(db_err)?;
 let read=|prefix:&str|->Result<(usize,usize,BTreeMap<String,usize>),String>{
 let mut s=c.prepare("SELECT f.sha256 FROM file_locations f JOIN sources src ON src.id=f.source_id WHERE f.available=1 AND src.enabled=1 AND f.format IN ('stl','obj','ply','off','3mf','amf','step','stp','iges','igs','glb','gltf','fbx') AND substr(lower(replace(f.path,char(92),'/')),1,length(?1))=?1 LIMIT 100001").map_err(db_err)?;
 let mut total=0;let mut hashed=0;let mut counts=BTreeMap::new();let rows=s.query_map([prefix],|r|r.get::<_,Option<String>>(0)).map_err(db_err)?;
 for row in rows{total+=1;if total>100000{return Err("Folder comparison limit exceeded".into())}if let Some(hash)=row.map_err(db_err)?{hashed+=1;*counts.entry(hash).or_insert(0usize)+=1}}Ok((total,hashed,counts))};
 let (lt,lh,l)=read(&left)?;let (rt,rh,r)=read(&right)?;let matching=l.iter().map(|(h,n)|(*n).min(*r.get(h).unwrap_or(&0))).sum::<usize>();
 Ok(FolderReport{left_total:lt,right_total:rt,left_hashed:lh,right_hashed:rh,matching,identical_indexed_models:lt>0&&lt==rt&&lh==lt&&rh==rt&&matching==lt})
}
