use super::{db_err, Database};
use rusqlite::{params, OptionalExtension};
use tauri::{AppHandle, Manager, State};
#[tauri::command]
pub fn scan_schedule(
    source_id: i64,
    minutes: Option<i64>,
    db: State<'_, Database>,
) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    match minutes {
        None => {
            c.execute("DELETE FROM scan_schedules WHERE source_id=?1", [source_id])
                .map_err(db_err)?;
        }
        Some(m) if (15..=10080).contains(&m) => {
            c.execute("INSERT INTO scan_schedules VALUES(?1,?2,unixepoch()+?2*60) ON CONFLICT(source_id) DO UPDATE SET interval_minutes=excluded.interval_minutes,next_at=excluded.next_at",params![source_id,m]).map_err(db_err)?;
        }
        _ => return Err("Interval must be 15–10080 minutes".into()),
    }
    Ok(())
}
#[tauri::command]
pub fn list_scan_schedules(db: State<'_, Database>) -> Result<Vec<(i64, i64, i64)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c
        .prepare("SELECT source_id,interval_minutes,next_at FROM scan_schedules")
        .map_err(db_err)?;
    let rows = s
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
pub fn log(db: &Database, level: &str, message: &str) {
    if let Ok(c) = db.0.lock() {
        let msg: String = message.chars().take(2000).collect();
        let _ = c.execute(
            "INSERT INTO diagnostic_events(level,message) VALUES(?1,?2)",
            params![level, msg],
        );
        let _=c.execute("DELETE FROM diagnostic_events WHERE id <= (SELECT max(id)-2000 FROM diagnostic_events)",[]);
    }
}
pub fn start(app: AppHandle) {
    std::thread::spawn(move || loop {
        std::thread::sleep(std::time::Duration::from_secs(30));
        let db = app.state::<Database>();
        match super::background::paused(&db) {
            Ok(false) => {}
            Ok(true) => continue,
            Err(e) => {
                log(&db, "error", &e);
                continue;
            }
        }
        if let Err(e) = super::auto_backup::tick(&app) {
            log(&db, "error", &format!("Scheduled backup: {e}"));
        }
        let due = (|| -> Result<Option<i64>, String> {
            let c = db.0.lock().map_err(db_err)?;
            c.query_row("SELECT s.source_id FROM scan_schedules s JOIN sources ON sources.id=s.source_id WHERE enabled=1 AND next_at<=unixepoch() AND NOT EXISTS(SELECT 1 FROM scan_jobs WHERE status IN ('running','cancelling')) ORDER BY next_at LIMIT 1",[],|r|r.get(0)).optional().map_err(db_err)
        })();
        match due {
            Ok(Some(id)) => {
                match super::scanner::start_scan(id, app.clone(), app.state::<Database>()) {
                    Ok(job) => {
                        if let Ok(c) = db.0.lock() {
                            let _=c.execute("UPDATE scan_schedules SET next_at=unixepoch()+interval_minutes*60 WHERE source_id=?1",[id]);
                        }
                        log(&db, "info", &format!("Scheduled scan {job} started"));
                    }
                    Err(e) => {
                        log(&db, "warning", &format!("Scheduled scan deferred: {e}"));
                    }
                }
            }
            Err(e) => log(&db, "error", &e),
            _ => {}
        }
    });
}
#[tauri::command]
pub fn diagnostic_events(db: State<'_, Database>) -> Result<Vec<(String, String, String)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c
        .prepare(
            "SELECT created_at,level,message FROM diagnostic_events ORDER BY id DESC LIMIT 200",
        )
        .map_err(db_err)?;
    let rows = s
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn scan_error_details(
    job_id: i64,
    offset: u32,
    db: State<'_, Database>,
) -> Result<Vec<(String, String)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c
        .prepare(
            "SELECT path,message FROM scan_errors WHERE job_id=?1 ORDER BY id LIMIT 100 OFFSET ?2",
        )
        .map_err(db_err)?;
    let rows = s
        .query_map(params![job_id, offset], |r| Ok((r.get(0)?, r.get(1)?)))
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

#[derive(serde::Serialize)]
pub struct Activity {
    scans: Vec<(i64, String, String, String)>,
    schedules: Vec<(String, i64, i64)>,
    events: Vec<(String, String, String)>,
    thumbnail_failures: i64,
    last_backup: Option<String>,
}
#[tauri::command]
pub fn background_activity(db: State<'_, Database>) -> Result<Activity, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT j.id,coalesce(s.path,'Removed source'),j.status,j.created_at FROM scan_jobs j LEFT JOIN sources s ON s.id=j.source_id ORDER BY j.id DESC LIMIT 20").map_err(db_err)?;
    let scans = s
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    let mut s=c.prepare("SELECT s.path,q.interval_minutes,q.next_at FROM scan_schedules q JOIN sources s ON s.id=q.source_id WHERE s.enabled=1 ORDER BY q.next_at LIMIT 100").map_err(db_err)?;
    let schedules = s
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    let mut s = c
        .prepare("SELECT created_at,level,message FROM diagnostic_events ORDER BY id DESC LIMIT 30")
        .map_err(db_err)?;
    let events = s
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    let thumbnail_failures=c.query_row("SELECT count(*) FROM thumbnail_failures j JOIN file_locations f ON f.id=j.location_id WHERE j.cache_key=json_array('v2',f.asset_id,f.format,f.modified_at,f.size_bytes,NULL) AND NOT EXISTS(SELECT 1 FROM generated_thumbnails g WHERE g.asset_id=f.asset_id AND g.cache_key=j.cache_key)",[],|r|r.get(0)).map_err(db_err)?;
    let last_backup = c
        .query_row(
            "SELECT value FROM app_settings WHERE key='auto_backup_last'",
            [],
            |r| r.get(0),
        )
        .optional()
        .map_err(db_err)?;
    Ok(Activity {
        scans,
        schedules,
        events,
        thumbnail_failures,
        last_backup,
    })
}
