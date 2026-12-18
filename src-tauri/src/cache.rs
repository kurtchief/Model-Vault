use super::{db_err, Database};
use base64::{engine::general_purpose::STANDARD, Engine as _};
use rusqlite::{params, OptionalExtension};
use tauri::State;
fn mime(bytes: &[u8]) -> Option<&'static str> {
    if bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
        Some("image/png")
    } else if bytes.len() >= 12 && &bytes[..4] == b"RIFF" && &bytes[8..12] == b"WEBP" {
        Some("image/webp")
    } else {
        None
    }
}
fn decode(data: &str) -> Result<Vec<u8>, String> {
    let (prefix, payload) = data.split_once(',').ok_or("Invalid thumbnail")?;
    if data.len() > 524288 || !matches!(prefix, "data:image/png;base64" | "data:image/webp;base64")
    {
        return Err("Invalid thumbnail".into());
    }
    let bytes = STANDARD.decode(payload).map_err(db_err)?;
    if mime(&bytes).map(|m| format!("data:{m};base64")).as_deref() != Some(prefix) {
        return Err("Invalid thumbnail signature".into());
    }
    Ok(bytes)
}
fn encode(bytes: &[u8]) -> Option<String> {
    Some(format!(
        "data:{};base64,{}",
        mime(bytes)?,
        STANDARD.encode(bytes)
    ))
}

#[tauri::command]
pub fn cached_thumbnail(
    id: i64,
    key: String,
    db: State<'_, Database>,
) -> Result<Option<String>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let stored: Option<rusqlite::types::Value> = c
        .query_row(
            "SELECT data FROM generated_thumbnails WHERE asset_id=?1 AND cache_key=?2",
            params![id, key],
            |r| r.get(0),
        )
        .optional()
        .map_err(db_err)?;
    let data = match stored {
        Some(rusqlite::types::Value::Blob(bytes)) => encode(&bytes),
        Some(rusqlite::types::Value::Text(text)) => {
            match decode(&text) {
                Ok(bytes) => {
                    c.execute("UPDATE generated_thumbnails SET data=?3 WHERE asset_id=?1 AND cache_key=?2",params![id,key,bytes]).map_err(db_err)?;
                    Some(text)
                }
                Err(_) => None,
            }
        }
        _ => None,
    };
    if data.is_none() {
        c.execute(
            "DELETE FROM generated_thumbnails WHERE asset_id=?1 AND cache_key=?2",
            params![id, key],
        )
        .map_err(db_err)?;
    }
    if data.is_some() {
        c.execute("UPDATE generated_thumbnails SET accessed=unixepoch() WHERE asset_id=?1 AND cache_key=?2",params![id,key]).map_err(db_err)?;
    }
    Ok(data)
}
#[tauri::command]
pub fn cache_thumbnail(
    id: i64,
    key: String,
    data: String,
    db: State<'_, Database>,
) -> Result<(), String> {
    if key.len() > 512 {
        return Err("Invalid thumbnail key".into());
    }
    let mut c = db.0.lock().map_err(db_err)?;
    cache_thumbnail_inner(&mut c, id, &key, &data)
}

pub(crate) fn cache_thumbnail_inner(
    c: &mut rusqlite::Connection,
    id: i64,
    key: &str,
    data: &str,
) -> Result<(), String> {
    if key.len() > 512 {
        return Err("Invalid thumbnail key".into());
    }
    let data = decode(data)?;
    let tx = c.transaction().map_err(db_err)?;
    if let Ok(value) = serde_json::from_str::<serde_json::Value>(key) {
        match value.get(0).and_then(|v| v.as_str()) {
            Some("filesystem-v3") => {
                let location_id = value
                    .get(1)
                    .and_then(serde_json::Value::as_i64)
                    .ok_or("Invalid filesystem thumbnail key")?;
                let current: bool = tx.query_row(
                    "SELECT EXISTS(SELECT 1 FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources s ON s.id=f.source_id WHERE f.id=?1 AND a.id=?2 AND f.available=1 AND s.enabled=1 AND json_array('filesystem-v3',f.id,a.id,f.format,f.modified_at,f.size_bytes,f.thumbnail_revision)=?3)",
                    params![location_id, id, key],
                    |row| row.get(0),
                ).map_err(db_err)?;
                if !current {
                    return Err("Model changed while rendering thumbnail".into());
                }
            }
            Some("filesystem-content-v1") => {
                let location_id = value
                    .get(1)
                    .and_then(serde_json::Value::as_i64)
                    .ok_or("Invalid filesystem thumbnail key")?;
                let content_sha256 = value
                    .get(5)
                    .and_then(serde_json::Value::as_str)
                    .ok_or("Invalid filesystem content thumbnail hash")?;
                if content_sha256.len() != 64
                    || !content_sha256.bytes().all(|byte| byte.is_ascii_hexdigit())
                {
                    return Err("Invalid filesystem content thumbnail hash".into());
                }
                let current: bool = tx.query_row(
                    "SELECT EXISTS(SELECT 1 FROM file_locations f JOIN assets a ON a.id=f.asset_id JOIN sources s ON s.id=f.source_id WHERE f.id=?1 AND a.id=?2 AND f.available=1 AND s.enabled=1 AND json_array('filesystem-content-v1',f.id,a.id,f.format,f.thumbnail_revision,?3)=?4)",
                    params![location_id, id, content_sha256.to_ascii_lowercase(), key],
                    |row| row.get(0),
                ).map_err(db_err)?;
                if !current {
                    return Err("Model changed while rendering thumbnail".into());
                }
            }
            Some("archive-v3") => {
                let source_hash = value
                    .get(2)
                    .and_then(|v| v.as_str())
                    .ok_or("Invalid archive thumbnail key")?;
                let current: bool = tx.query_row(
                    "SELECT EXISTS(SELECT 1 FROM archive_index_state WHERE asset_id=?1 AND source_sha256=?2)",
                    params![id, source_hash], |r| r.get(0)
                ).map_err(db_err)?;
                if !current {
                    return Err("Archive changed while rendering thumbnail".into());
                }
            }
            _ => {}
        }
    }
    tx.execute("INSERT INTO generated_thumbnails VALUES(?1,?2,?3,unixepoch()) ON CONFLICT(asset_id,cache_key) DO UPDATE SET data=excluded.data,accessed=excluded.accessed",params![id,key,data]).map_err(db_err)?;
    let limit = cache_limit(&tx) * 1048576;
    let bytes: i64 = tx
        .query_row(
            "SELECT coalesce(sum(length(data)),0) FROM generated_thumbnails",
            [],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    if bytes > limit {
        tx.execute("DELETE FROM generated_thumbnails WHERE rowid IN (SELECT rowid FROM (SELECT rowid,sum(length(data)) OVER(ORDER BY accessed DESC,rowid DESC ROWS UNBOUNDED PRECEDING) AS cumulative FROM generated_thumbnails) WHERE cumulative>?1)",[limit*9/10]).map_err(db_err)?;
    }
    tx.commit().map_err(db_err)
}
#[tauri::command]
pub fn clear_thumbnail_cache(db: State<'_, Database>) -> Result<(), String> {
    db.0.lock()
        .map_err(db_err)?
        .execute("DELETE FROM generated_thumbnails", [])
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn catalog_health(db: State<'_, Database>) -> Result<Vec<(String, String)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let integrity: String = c
        .query_row("PRAGMA quick_check", [], |r| r.get(0))
        .map_err(db_err)?;
    let mut s = c.prepare("PRAGMA foreign_key_check").map_err(db_err)?;
    let fk = s.exists([]).map_err(db_err)?;
    let bytes: i64 = c
        .query_row(
            "SELECT coalesce(sum(length(data)),0) FROM generated_thumbnails",
            [],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    Ok(vec![
        ("Integrity".into(), integrity),
        (
            "Foreign keys".into(),
            if fk { "Violations" } else { "OK" }.into(),
        ),
        ("Generated thumbnail bytes".into(), bytes.to_string()),
    ])
}

pub(crate) fn cache_limit(c: &rusqlite::Connection) -> i64 {
    c.query_row(
        "SELECT value FROM app_settings WHERE key='thumbnail_cache_mb'",
        [],
        |r| r.get::<_, String>(0),
    )
    .ok()
    .and_then(|s| s.parse::<i64>().ok())
    .filter(|n| (128..=20480).contains(n))
    .unwrap_or(128)
}
#[tauri::command]
pub fn thumbnail_cache_stats(db: State<'_, Database>) -> Result<(i64, i64, i64), String> {
    let c = db.0.lock().map_err(db_err)?;
    let (n, b) = c
        .query_row(
            "SELECT count(*),coalesce(sum(length(data)),0) FROM generated_thumbnails",
            [],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .map_err(db_err)?;
    Ok((n, b, cache_limit(&c)))
}
#[tauri::command]
pub fn set_thumbnail_cache_limit(mb: i64, db: State<'_, Database>) -> Result<(), String> {
    if !(128..=20480).contains(&mb) {
        return Err("Cache limit must be 128–20480 MiB".into());
    }
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    tx.execute("INSERT INTO app_settings(key,value) VALUES('thumbnail_cache_mb',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[mb.to_string()]).map_err(db_err)?;
    tx.execute("DELETE FROM generated_thumbnails WHERE rowid IN (SELECT rowid FROM (SELECT rowid,sum(length(data)) OVER(ORDER BY accessed DESC,rowid DESC ROWS UNBOUNDED PRECEDING) AS cumulative FROM generated_thumbnails) WHERE cumulative>?1)",[mb*1048576]).map_err(db_err)?;
    tx.commit().map_err(db_err)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn binary_roundtrip() {
        for bytes in [
            b"\x89PNG\r\n\x1a\nexample".as_slice(),
            b"RIFF\x00\x00\x00\x00WEBPexample".as_slice(),
        ] {
            let url = encode(bytes).unwrap();
            assert_eq!(decode(&url).unwrap(), bytes);
        }
    }
    #[test]
    fn invalid_payload_rejected() {
        assert!(decode("data:image/png;base64,YQ==").is_err());
        assert!(decode("data:image/svg+xml;base64,YQ==").is_err());
    }

    #[test]
    fn sidecar_thumbnail_cache_requires_current_revisioned_location() {
        let mut c = rusqlite::Connection::open_in_memory().unwrap();
        c.execute_batch(
            "CREATE TABLE generated_thumbnails(asset_id INTEGER NOT NULL,cache_key TEXT NOT NULL,data BLOB NOT NULL,accessed INTEGER NOT NULL,PRIMARY KEY(asset_id,cache_key));
             CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
             CREATE TABLE assets(id INTEGER PRIMARY KEY);
             CREATE TABLE sources(id INTEGER PRIMARY KEY,enabled INTEGER NOT NULL);
             CREATE TABLE file_locations(id INTEGER PRIMARY KEY,asset_id INTEGER,source_id INTEGER,path TEXT,format TEXT,modified_at TEXT,size_bytes INTEGER,available INTEGER,thumbnail_revision INTEGER);
             INSERT INTO app_settings(key,value) VALUES('thumbnail_cache_mb','128');
             INSERT INTO assets(id) VALUES(7);
             INSERT INTO sources(id,enabled) VALUES(2,1);
             INSERT INTO file_locations(id,asset_id,source_id,path,format,modified_at,size_bytes,available,thumbnail_revision) VALUES(13,7,2,'fixture.obj','obj','same',42,1,4);",
        ).unwrap();
        let data = encode(b"\x89PNG\r\n\x1a\nfixture").unwrap();
        let content_hash = "a".repeat(64);
        let old_key =
            serde_json::json!(["filesystem-content-v1", 13, 7, "obj", 4, content_hash]).to_string();
        let new_key =
            serde_json::json!(["filesystem-content-v1", 13, 7, "obj", 5, content_hash]).to_string();

        c.execute(
            "UPDATE file_locations SET thumbnail_revision=5 WHERE id=13",
            [],
        )
        .unwrap();
        let error = cache_thumbnail_inner(&mut c, 7, &old_key, &data).unwrap_err();
        assert_eq!(error, "Model changed while rendering thumbnail");
        cache_thumbnail_inner(&mut c, 7, &new_key, &data).unwrap();
        let stored: String = c
            .query_row(
                "SELECT cache_key FROM generated_thumbnails WHERE asset_id=7",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(stored, new_key);

        let invalid = serde_json::json!(["filesystem-content-v1", 13, 7, "obj", 5, "not-a-sha256"])
            .to_string();
        assert_eq!(
            cache_thumbnail_inner(&mut c, 7, &invalid, &data).unwrap_err(),
            "Invalid filesystem content thumbnail hash"
        );
    }

    #[test]
    fn late_archive_thumbnail_write_is_rejected_after_same_metadata_content_change() {
        let mut c = rusqlite::Connection::open_in_memory().unwrap();
        c.execute_batch(
            "CREATE TABLE generated_thumbnails(asset_id INTEGER NOT NULL,cache_key TEXT NOT NULL,data BLOB NOT NULL,accessed INTEGER NOT NULL,PRIMARY KEY(asset_id,cache_key));
             CREATE TABLE archive_index_state(asset_id INTEGER PRIMARY KEY,size_bytes INTEGER,modified_at TEXT,source_sha256 TEXT);
             CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
             INSERT INTO app_settings(key,value) VALUES('thumbnail_cache_mb','128');
             INSERT INTO archive_index_state(asset_id,size_bytes,modified_at,source_sha256) VALUES(7,512,'unchanged','aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa');",
        )
        .unwrap();

        let old_key = serde_json::json!([
            "archive-v3",
            7,
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "stl",
            2
        ])
        .to_string();
        let new_key = serde_json::json!([
            "archive-v3",
            7,
            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "stl",
            2
        ])
        .to_string();
        let data = encode(b"\x89PNG\r\n\x1a\nfixture").unwrap();

        c.execute(
            "UPDATE archive_index_state SET source_sha256=?1 WHERE asset_id=7",
            ["b".repeat(64)],
        )
        .unwrap();
        let error = cache_thumbnail_inner(&mut c, 7, &old_key, &data).unwrap_err();
        assert_eq!(error, "Archive changed while rendering thumbnail");
        let count: i64 = c
            .query_row("SELECT count(*) FROM generated_thumbnails", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(count, 0);

        cache_thumbnail_inner(&mut c, 7, &new_key, &data).unwrap();
        let stored: String = c
            .query_row(
                "SELECT cache_key FROM generated_thumbnails WHERE asset_id=7",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(stored, new_key);
    }
}

#[tauri::command]
pub fn optimize_thumbnail_batch(db: State<'_, Database>) -> Result<(usize, usize), String> {
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let rows = {
        let mut s=tx.prepare("SELECT rowid,data FROM generated_thumbnails WHERE typeof(data)='text' ORDER BY rowid LIMIT 100").map_err(db_err)?;
        let rows = s
            .query_map([], |r| Ok((r.get::<_, i64>(0)?, r.get::<_, String>(1)?)))
            .map_err(db_err)?
            .collect::<Result<Vec<_>, _>>()
            .map_err(db_err)?;
        rows
    };
    let (mut converted, mut invalid) = (0, 0);
    for (id, text) in rows {
        match decode(&text) {
            Ok(bytes) => {
                tx.execute(
                    "UPDATE generated_thumbnails SET data=?1 WHERE rowid=?2",
                    params![bytes, id],
                )
                .map_err(db_err)?;
                converted += 1
            }
            Err(_) => {
                tx.execute("DELETE FROM generated_thumbnails WHERE rowid=?1", [id])
                    .map_err(db_err)?;
                invalid += 1
            }
        }
    }
    tx.commit().map_err(db_err)?;
    Ok((converted, invalid))
}
#[tauri::command]
pub fn cache_storage_details(db: State<'_, Database>) -> Result<(i64, i64, i64), String> {
    let c = db.0.lock().map_err(db_err)?;
    let pages: i64 = c
        .query_row("PRAGMA page_count", [], |r| r.get(0))
        .map_err(db_err)?;
    let free: i64 = c
        .query_row("PRAGMA freelist_count", [], |r| r.get(0))
        .map_err(db_err)?;
    let size: i64 = c
        .query_row("PRAGMA page_size", [], |r| r.get(0))
        .map_err(db_err)?;
    let legacy: i64 = c
        .query_row(
            "SELECT count(*) FROM generated_thumbnails WHERE typeof(data)='text'",
            [],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    Ok((pages * size, free * size, legacy))
}
#[tauri::command]
pub async fn compact_catalog(app: tauri::AppHandle) -> Result<(), String> {
    use tauri::Manager;
    tauri::async_runtime::spawn_blocking(move || {
        let db = app.state::<Database>();
        let c = db.0.lock().map_err(db_err)?;
        let active: bool = c
            .query_row(
                "SELECT EXISTS(SELECT 1 FROM scan_jobs WHERE status IN ('running','cancelling'))",
                [],
                |r| r.get(0),
            )
            .map_err(db_err)?;
        if active {
            return Err("Finish scanning before compacting the catalog".into());
        }
        c.execute_batch("VACUUM;").map_err(db_err)?;
        let check: String = c
            .query_row("PRAGMA quick_check", [], |r| r.get(0))
            .map_err(db_err)?;
        if check != "ok" {
            return Err("Catalog integrity check failed".into());
        }
        Ok(())
    })
    .await
    .map_err(db_err)?
}
