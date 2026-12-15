use super::{db_err, Database};
use rusqlite::{params, OptionalExtension};
use serde::{Deserialize, Serialize};
use std::{fs, io::Read, path::Path};
use tauri::State;
#[derive(Serialize)]
pub struct Extras {
    companions: Vec<(i64, String, String)>,
    versions: Vec<(i64, String, String)>,
}
#[tauri::command]
pub fn model_extras(id: i64, db: State<'_, Database>) -> Result<Extras, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c
        .prepare("SELECT id,path,label FROM companions WHERE asset_id=?1 ORDER BY id")
        .map_err(db_err)?;
    let companions = s
        .query_map([id], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    let mut s=c.prepare("SELECT related_id,display_name,label FROM model_versions JOIN assets ON assets.id=related_id WHERE asset_id=?1").map_err(db_err)?;
    let versions = s
        .query_map([id], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(Extras {
        companions,
        versions,
    })
}
#[tauri::command]
pub fn add_companion(
    id: i64,
    path: String,
    label: String,
    db: State<'_, Database>,
) -> Result<(), String> {
    let p = Path::new(&path);
    if !p.is_absolute()
        || !p.is_file()
        || label.len() > 200
        || !matches!(
            p.extension()
                .and_then(|x| x.to_str())
                .unwrap_or("")
                .to_ascii_lowercase()
                .as_str(),
            "pdf" | "txt" | "md" | "png" | "jpg" | "jpeg" | "webp"
        )
    {
        return Err("Select an absolute document or image path".into());
    }
    let p = fs::canonicalize(p).map_err(db_err)?;
    db.0.lock()
        .map_err(db_err)?
        .execute(
            "INSERT INTO companions(asset_id,path,label) VALUES(?1,?2,?3)",
            params![id, p.to_string_lossy(), label],
        )
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn remove_companion(id: i64, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock()
        .map_err(db_err)?
        .execute("DELETE FROM companions WHERE id=?1", [id])
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn link_version(
    id: i64,
    related: i64,
    label: String,
    db: State<'_, Database>,
) -> Result<(), String> {
    if label.len() > 200 || id == related {
        return Err("Invalid version link".into());
    }
    db.0.lock().map_err(db_err)?.execute("INSERT INTO model_versions VALUES(?1,?2,?3) ON CONFLICT(asset_id,related_id) DO UPDATE SET label=excluded.label",params![id,related,label]).map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn unlink_version(id: i64, related: i64, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock()
        .map_err(db_err)?
        .execute(
            "DELETE FROM model_versions WHERE asset_id=?1 AND related_id=?2",
            params![id, related],
        )
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn set_custom_thumbnail(id: i64, path: String, db: State<'_, Database>) -> Result<(), String> {
    let mut data = Vec::new();
    fs::File::open(path)
        .map_err(db_err)?
        .take(4 * 1024 * 1024 + 1)
        .read_to_end(&mut data)
        .map_err(db_err)?;
    if data.len() > 4 * 1024 * 1024 {
        return Err("Thumbnail exceeds 4 MiB".into());
    }
    let mime = if data.starts_with(b"\x89PNG\r\n\x1a\n") {
        "image/png"
    } else if data.starts_with(&[255, 216, 255]) {
        "image/jpeg"
    } else {
        return Err("Use PNG or JPEG".into());
    };
    db.0.lock().map_err(db_err)?.execute("INSERT INTO custom_thumbnails VALUES(?1,?2,?3) ON CONFLICT(asset_id) DO UPDATE SET mime=excluded.mime,data=excluded.data",params![id,mime,data]).map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn custom_thumbnail(
    id: i64,
    db: State<'_, Database>,
) -> Result<Option<(String, Vec<u8>)>, String> {
    db.0.lock()
        .map_err(db_err)?
        .query_row(
            "SELECT mime,data FROM custom_thumbnails WHERE asset_id=?1",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .optional()
        .map_err(db_err)
}
#[tauri::command]
pub fn clear_custom_thumbnail(id: i64, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock()
        .map_err(db_err)?
        .execute("DELETE FROM custom_thumbnails WHERE asset_id=?1", [id])
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn batch_metadata(
    ids: Vec<i64>,
    favorite: Option<bool>,
    tag: Option<i64>,
    collection: Option<i64>,
    db: State<'_, Database>,
) -> Result<(), String> {
    if ids.is_empty() || ids.len() > 1000 {
        return Err("Select 1–1000 models".into());
    }
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    for id in ids {
        if let Some(v) = favorite {
            tx.execute("UPDATE assets SET favorite=?1 WHERE id=?2", params![v, id])
                .map_err(db_err)?;
        }
        if let Some(v) = tag {
            tx.execute(
                "INSERT OR IGNORE INTO asset_tags VALUES(?1,?2)",
                params![id, v],
            )
            .map_err(db_err)?;
        }
        if let Some(v) = collection {
            tx.execute(
                "INSERT OR IGNORE INTO collection_items VALUES(?1,?2)",
                params![v, id],
            )
            .map_err(db_err)?;
        }
    }
    tx.commit().map_err(db_err)
}
#[tauri::command]
pub fn library_statistics(db: State<'_, Database>) -> Result<Vec<(String, i64, i64)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT format,count(*),coalesce(sum(size_bytes),0) FROM file_locations WHERE available=1 AND source_id IS NOT NULL GROUP BY format ORDER BY count(*) DESC").map_err(db_err)?;
    let rows = s
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn backup_catalog(path: String, db: State<'_, Database>) -> Result<(), String> {
    let p = Path::new(&path);
    if !p.is_absolute() || p.exists() || p.extension().and_then(|x| x.to_str()) != Some("db") {
        return Err("Choose a new absolute .db backup path".into());
    }
    db.0.lock()
        .map_err(db_err)?
        .execute("VACUUM INTO ?1", [path])
        .map_err(db_err)?;
    Ok(())
}
#[derive(Serialize, Deserialize)]
struct Metadata {
    id: i64,
    name: String,
    description: String,
    notes: String,
    favorite: bool,
}
#[tauri::command]
pub fn export_metadata(path: String, db: State<'_, Database>) -> Result<(), String> {
    use std::io::Write;
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c
        .prepare("SELECT id,display_name,description,notes,favorite FROM assets ORDER BY id")
        .map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(Metadata {
                id: r.get(0)?,
                name: r.get(1)?,
                description: r.get(2)?,
                notes: r.get(3)?,
                favorite: r.get(4)?,
            })
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    let mut f = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(db_err)?;
    f.write_all(&serde_json::to_vec_pretty(&rows).map_err(db_err)?)
        .map_err(db_err)
}
