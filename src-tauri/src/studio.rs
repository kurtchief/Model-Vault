use super::{db_err, preview, Database};
use reqwest::blocking::Client;
use rusqlite::{params, Connection, OptionalExtension};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{Read, Write},
    path::Path,
    time::Duration,
};
use tauri::State;

const BASE: &str = "http://127.0.0.1:8765/v1";

fn client(token: &str) -> Result<Client, String> {
    if token.len() < 32 || token.len() > 512 || token.chars().any(char::is_control) {
        return Err("Enter a valid Studio service token".into());
    }
    Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .timeout(Duration::from_secs(60))
        .build()
        .map_err(|_| "Could not initialize the Studio connection".into())
}

fn response_json(response: reqwest::blocking::Response) -> Result<Value, String> {
    if !response.status().is_success() {
        return Err(format!(
            "Studio service returned HTTP {}",
            response.status().as_u16()
        ));
    }
    let mut body = Vec::new();
    response
        .take(1024 * 1024 + 1)
        .read_to_end(&mut body)
        .map_err(|_| "Could not read Studio response".to_string())?;
    if body.len() > 1024 * 1024 {
        return Err("Studio response exceeds the size limit".into());
    }
    serde_json::from_slice(&body).map_err(|_| "Invalid Studio response".into())
}

fn send_error(_: reqwest::Error) -> String {
    "Could not reach the local Studio service".into()
}

fn valid_id(id: &str) -> bool {
    id.len() == 32
        && id
            .bytes()
            .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
}

fn valid_digest(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
}

fn write_new_stl(path: &Path, bytes: &[u8]) -> Result<(), String> {
    if !path.is_absolute()
        || !path
            .extension()
            .is_some_and(|v| v.eq_ignore_ascii_case("stl"))
    {
        return Err("Choose an absolute STL destination".into());
    }
    for parent in path
        .parent()
        .ok_or("Missing destination folder")?
        .ancestors()
    {
        let meta = fs::symlink_metadata(parent).map_err(db_err)?;
        if !meta.is_dir() || meta.file_type().is_symlink() {
            return Err("Unsafe destination folder".into());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if meta.file_attributes() & 0x400 != 0 {
                return Err("Reparse destination folder rejected".into());
            }
        }
    }
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(db_err)?;
    let cleanup = super::file_safety::RemoveOnDrop::new(path.to_path_buf());
    let written = file
        .write_all(bytes)
        .and_then(|_| file.sync_all())
        .map_err(db_err);
    drop(file);
    written?;
    cleanup.disarm();
    Ok(())
}

fn save_result(
    db: &mut Connection,
    path: &Path,
    bytes: &[u8],
    job_id: &str,
    digest: &str,
    source_hash: &str,
    import: bool,
) -> Result<Option<i64>, String> {
    if !import {
        write_new_stl(path, bytes)?;
        return Ok(None);
    }
    let parent = path
        .parent()
        .ok_or("Missing destination folder")?
        .canonicalize()
        .map_err(db_err)?;
    let filename = path.file_name().ok_or("Missing destination filename")?;
    let canonical = parent.join(filename);
    let canonical_text = canonical.to_str().ok_or("Unsupported destination path")?;
    let tx = db.transaction().map_err(db_err)?;
    let source_asset: Option<i64> = tx.query_row("SELECT source_asset_id FROM studio_runs WHERE job_id=?1 AND source_sha256=?2 AND operation='transform_stl'", params![job_id,source_hash], |r| r.get(0))
        .optional().map_err(db_err)?.flatten();
    source_asset.ok_or("This job has no linked catalog source")?;
    let mut statement = tx.prepare("SELECT id,path,include_subfolders FROM sources WHERE enabled=1 ORDER BY length(path) DESC").map_err(db_err)?;
    let sources = statement
        .query_map([], |r| {
            Ok((
                r.get::<_, i64>(0)?,
                r.get::<_, String>(1)?,
                r.get::<_, bool>(2)?,
            ))
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    drop(statement);
    let source = sources
        .into_iter()
        .find_map(|(id, root, recursive)| {
            let root = Path::new(&root).canonicalize().ok()?;
            (parent == root || (recursive && parent.starts_with(&root))).then_some(id)
        })
        .ok_or(
            "Choose a destination inside an enabled library source with matching folder scope",
        )?;
    let exists: bool = tx
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM file_locations WHERE path=?1)",
            [canonical_text],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    if exists {
        return Err("Destination is already cataloged".into());
    }
    write_new_stl(path, bytes)?;
    let registration = (|| -> Result<i64, String> {
        let meta = fs::metadata(path).map_err(db_err)?;
        let modified = meta
            .modified()
            .ok()
            .map(|v| chrono::DateTime::<chrono::Utc>::from(v).to_rfc3339());
        let name = filename.to_str().ok_or("Unsupported filename")?;
        tx.execute("INSERT INTO assets(display_name) VALUES(?1)", [name])
            .map_err(db_err)?;
        let asset = tx.last_insert_rowid();
        tx.execute("INSERT INTO file_locations(asset_id,source_id,path,size_bytes,modified_at,format,sha256,available,seen_job) VALUES(?1,?2,?3,?4,?5,'stl',?6,1,(SELECT id FROM scan_jobs WHERE source_id=?2 AND status IN ('running','cancelling') ORDER BY id DESC LIMIT 1))",
            params![asset,source,canonical_text,meta.len() as i64,modified,digest]).map_err(db_err)?;
        tx.execute(
            "INSERT INTO studio_derivations(derived_asset_id,job_id,sha256) VALUES(?1,?2,?3)",
            params![asset, job_id, digest],
        )
        .map_err(db_err)?;
        Ok(asset)
    })();
    let asset = registration.map_err(|e| {
        format!("STL saved but catalog import failed. Scan the source to add it. {e}")
    })?;
    tx.commit().map_err(|e| {
        format!("STL saved but catalog import failed. Scan the source to add it. {e}")
    })?;
    Ok(Some(asset))
}

#[tauri::command]
pub async fn studio_status(token: String, list_jobs: bool) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let endpoint = if list_jobs { "jobs?limit=25" } else { "health" };
        response_json(
            client
                .get(format!("{BASE}/{endpoint}"))
                .bearer_auth(token)
                .send()
                .map_err(send_error)?,
        )
    })
    .await
    .map_err(db_err)?
}

#[tauri::command]
pub async fn studio_job_action(
    token: String,
    job_id: String,
    action: String,
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !valid_id(&job_id) || !matches!(action.as_str(), "cancel" | "retry" | "resume") {
        return Err("Invalid Studio job action".into());
    }
    let retry = action == "retry";
    let old_id = job_id.clone();
    let result = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        response_json(
            client
                .post(format!("{BASE}/jobs/{job_id}/{action}"))
                .bearer_auth(token)
                .send()
                .map_err(send_error)?,
        )
    })
    .await
    .map_err(db_err)??;
    if retry {
        let new_id = result["id"]
            .as_str()
            .filter(|id| valid_id(id))
            .ok_or("Invalid Studio job response")?;
        db.0.lock().map_err(db_err)?.execute(
            "INSERT OR IGNORE INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) SELECT ?1,source_asset_id,source_sha256,operation,parameters FROM studio_runs WHERE job_id=?2",
            params![new_id,old_id]).map_err(db_err)?;
    }
    Ok(result)
}

#[tauri::command]
pub async fn studio_export(
    token: String,
    job_id: String,
    destination: String,
    import: bool,
    db: State<'_, Database>,
) -> Result<Option<i64>, String> {
    if !valid_id(&job_id) {
        return Err("Invalid Studio job ID".into());
    }
    let id = job_id.clone();
    let (bytes, digest, source_hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let job = response_json(
            client
                .get(format!("{BASE}/jobs/{job_id}"))
                .bearer_auth(&token)
                .send()
                .map_err(send_error)?,
        )?;
        if job["status"] != "completed" {
            return Err("Only completed jobs can be exported".into());
        }
        let source_hash = job["request"]["sha256"]
            .as_str()
            .filter(|s| valid_digest(s))
            .ok_or("Invalid Studio source checksum")?
            .to_string();
        let digest = job["result"]["sha256"]
            .as_str()
            .filter(|s| valid_digest(s))
            .ok_or("This job has no exportable STL")?;
        let response = client
            .get(format!("{BASE}/artifacts/{digest}"))
            .bearer_auth(token)
            .send()
            .map_err(send_error)?;
        if !response.status().is_success() {
            return Err("Could not download Studio artifact".into());
        }
        let mut bytes = Vec::new();
        response
            .take(64 * 1024 * 1024 + 1)
            .read_to_end(&mut bytes)
            .map_err(db_err)?;
        if bytes.len() > 64 * 1024 * 1024 || format!("{:x}", Sha256::digest(&bytes)) != digest {
            return Err("Studio artifact checksum or size is invalid".into());
        }
        Ok::<_, String>((bytes, digest.to_string(), source_hash))
    })
    .await
    .map_err(db_err)??;
    save_result(
        &mut *db.0.lock().map_err(db_err)?,
        Path::new(&destination),
        &bytes,
        &id,
        &digest,
        &source_hash,
        import,
    )
}

#[tauri::command]
pub fn studio_lineage(id: i64, db: State<'_, Database>) -> Result<Vec<Value>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut stmt = c.prepare("SELECT 'source',a.id,a.display_name,r.operation,r.parameters,r.source_sha256 FROM studio_derivations d JOIN studio_runs r ON r.job_id=d.job_id JOIN assets a ON a.id=r.source_asset_id WHERE d.derived_asset_id=?1 UNION ALL SELECT 'derived',a.id,a.display_name,r.operation,r.parameters,d.sha256 FROM studio_runs r JOIN studio_derivations d ON d.job_id=r.job_id JOIN assets a ON a.id=d.derived_asset_id WHERE r.source_asset_id=?1 ORDER BY 1,2").map_err(db_err)?;
    let rows = stmt.query_map([id], |r| Ok(json!({"relationship":r.get::<_,String>(0)?,"id":r.get::<_,i64>(1)?,
        "name":r.get::<_,String>(2)?,"operation":r.get::<_,String>(3)?,"parameters":r.get::<_,String>(4)?,"sha256":r.get::<_,String>(5)?}))).map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

#[tauri::command]
pub async fn studio_submit(
    token: String,
    asset_id: i64,
    operation: String,
    scale: f64,
    translation: [f64; 3],
    db: State<'_, Database>,
) -> Result<Value, String> {
    if !matches!(operation.as_str(), "analyze_stl" | "transform_stl")
        || !scale.is_finite()
        || scale <= 0.0
        || scale > 1_000_000.0
        || translation
            .iter()
            .any(|v| !v.is_finite() || v.abs() > 1_000_000.0)
        || (operation == "analyze_stl" && (scale != 1.0 || translation != [0.0; 3]))
    {
        return Err("Invalid Studio operation parameters".into());
    }
    let path = preview::model_path(asset_id, &db)?;
    if !path.to_ascii_lowercase().ends_with(".stl") {
        return Err("Studio currently accepts standalone binary STL models".into());
    }
    let parameters = json!({"scale":scale,"translation":translation}).to_string();
    let operation_copy = operation.clone();
    let (result, hash) = tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let bytes = preview::read_preview(&path)?;
        let hash = format!("{:x}", Sha256::digest(&bytes));
        let upload = client.put(format!("{BASE}/artifacts/{hash}")).bearer_auth(&token)
            .body(bytes).send().map_err(send_error)?;
        response_json(upload)?;
        let result = response_json(client.post(format!("{BASE}/jobs")).bearer_auth(token)
            .json(&json!({"operation":operation,"sha256":hash,"scale":scale,"translation":translation}))
            .send().map_err(send_error)?)?;
        Ok::<_,String>((result,hash))
    }).await.map_err(db_err)??;
    let job_id = result["id"]
        .as_str()
        .filter(|id| valid_id(id))
        .ok_or("Invalid Studio job response")?;
    db.0.lock().map_err(db_err)?.execute(
        "INSERT INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) VALUES(?1,?2,?3,?4,?5)",
        params![job_id,asset_id,hash,operation_copy,parameters]).map_err(db_err)?;
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_invalid_credentials_and_job_ids() {
        assert!(client("short").is_err());
        assert!(client(&format!("{}\n", "x".repeat(32))).is_err());
        assert!(valid_id(&"a1".repeat(16)));
        assert!(!valid_id(&"A".repeat(32)));
        assert!(!valid_id("../health"));
        assert!(!valid_digest("abc"));
    }

    #[test]
    fn export_never_overwrites_existing_files() {
        let path =
            std::env::temp_dir().join(format!("meshory-export-test-{}.stl", std::process::id()));
        assert!(!path.exists());
        write_new_stl(&path, b"first").unwrap();
        assert!(write_new_stl(&path, b"second").is_err());
        assert_eq!(fs::read(&path).unwrap(), b"first");
        fs::remove_file(path).unwrap();
    }

    #[test]
    fn import_links_a_new_asset_without_overwriting_or_escaping_sources() {
        let root = std::env::temp_dir().join(format!(
            "meshory-import-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap()
        ));
        fs::create_dir(&root).unwrap();
        let source = root.join("library");
        fs::create_dir(&source).unwrap();
        let mut db = super::super::initialize_db(&root.join("catalog.db")).unwrap();
        db.execute(
            "INSERT INTO sources(id,path,include_subfolders) VALUES(1,?1,0)",
            [source.canonicalize().unwrap().to_str().unwrap()],
        )
        .unwrap();
        db.execute(
            "INSERT INTO assets(id,display_name) VALUES(1,'Original')",
            [],
        )
        .unwrap();
        let job = "a".repeat(32);
        let hash = "b".repeat(64);
        db.execute("INSERT INTO studio_runs(job_id,source_asset_id,source_sha256,operation,parameters) VALUES(?1,1,?2,'transform_stl','{}')", params![job,hash]).unwrap();
        let outside = root.join("outside.stl");
        assert!(save_result(&mut db, &outside, b"copy", &job, &hash, &hash, true).is_err());
        assert!(!outside.exists());
        let output = source.join("derived.stl");
        assert!(save_result(
            &mut db,
            &output,
            b"copy",
            &job,
            &hash,
            &"c".repeat(64),
            true
        )
        .is_err());
        let asset = save_result(&mut db, &output, b"copy", &job, &hash, &hash, true)
            .unwrap()
            .unwrap();
        assert_ne!(asset, 1);
        assert!(save_result(&mut db, &output, b"other", &job, &hash, &hash, true).is_err());
        assert_eq!(fs::read(output).unwrap(), b"copy");
        assert_eq!(db.query_row("SELECT r.source_asset_id FROM studio_derivations d JOIN studio_runs r ON r.job_id=d.job_id WHERE d.derived_asset_id=?1", [asset], |r| r.get::<_,i64>(0)).unwrap(), 1);
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }
}
