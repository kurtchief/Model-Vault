use super::{Database,db_err};
use tauri::State;
use std::{fs,io::Read};
const MAX_BYTES:u64=64*1024*1024;
#[tauri::command]
pub async fn model_bytes(id:i64,db:State<'_,Database>)->Result<tauri::ipc::Response,String>{
 let path:String={
 let c=db.0.lock().map_err(db_err)?;
 c.query_row("SELECT path FROM file_locations WHERE asset_id=?1 AND available=1 AND source_id IS NOT NULL AND format IN ('stl','obj','ply','3mf','amf','glb','gltf','fbx','off','step','stp','iges','igs') LIMIT 1",[id],|r|r.get(0)).map_err(db_err)?
 };
 tauri::async_runtime::spawn_blocking(move||{
 let meta=fs::symlink_metadata(&path).map_err(db_err)?;
 if !meta.is_file()||meta.file_type().is_symlink(){return Err("Unsafe preview path".into())}
 #[cfg(windows)]{use std::os::windows::fs::MetadataExt;if meta.file_attributes()&0x400!=0{return Err("Unsafe preview path".into())}}
 let file=fs::File::open(&path).map_err(db_err)?;
 if file.metadata().map_err(db_err)?.len()>MAX_BYTES{return Err("Preview exceeds 64 MiB limit".into());}
 let mut bytes=Vec::new();file.take(MAX_BYTES+1).read_to_end(&mut bytes).map_err(db_err)?;
 if bytes.len() as u64>MAX_BYTES{return Err("Preview exceeds 64 MiB limit".into());}
 if path.to_ascii_lowercase().ends_with(".3mf")|| (path.to_ascii_lowercase().ends_with(".amf")&&bytes.starts_with(b"PK")){
 let mut zip=zip::ZipArchive::new(std::io::Cursor::new(&bytes)).map_err(db_err)?;
 if zip.len()>10000{return Err("Model package entry limit exceeded".into())}
 let mut total=0u64;for i in 0..zip.len(){let f=zip.by_index(i).map_err(db_err)?;total=total.checked_add(f.size()).ok_or("Package size overflow")?;if total>128*1024*1024{return Err("Model package decompression limit exceeded".into())}}
 }
 Ok(tauri::ipc::Response::new(bytes))
 }).await.map_err(db_err)?
}
