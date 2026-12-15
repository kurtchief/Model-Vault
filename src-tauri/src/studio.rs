use super::{db_err, preview, Database};
use reqwest::blocking::Client;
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
) -> Result<Value, String> {
    if !valid_id(&job_id) || !matches!(action.as_str(), "cancel" | "retry" | "resume") {
        return Err("Invalid Studio job action".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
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
    .map_err(db_err)?
}

#[tauri::command]
pub async fn studio_export(
    token: String,
    job_id: String,
    destination: String,
) -> Result<(), String> {
    if !valid_id(&job_id) {
        return Err("Invalid Studio job ID".into());
    }
    tauri::async_runtime::spawn_blocking(move || {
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
        write_new_stl(Path::new(&destination), &bytes)
    })
    .await
    .map_err(db_err)?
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
    tauri::async_runtime::spawn_blocking(move || {
        let client = client(&token)?;
        let bytes = preview::read_preview(&path)?;
        let hash = format!("{:x}", Sha256::digest(&bytes));
        let upload = client.put(format!("{BASE}/artifacts/{hash}")).bearer_auth(&token)
            .body(bytes).send().map_err(send_error)?;
        response_json(upload)?;
        response_json(client.post(format!("{BASE}/jobs")).bearer_auth(token)
            .json(&json!({"operation":operation,"sha256":hash,"scale":scale,"translation":translation}))
            .send().map_err(send_error)?)
    }).await.map_err(db_err)?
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
}
