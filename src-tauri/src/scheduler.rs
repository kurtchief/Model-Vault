use super::{db_err, Database};
use rusqlite::{params, Connection, OptionalExtension};
use tauri::{AppHandle, Manager, State};

fn validate_interval(minutes: i64) -> Result<(), String> {
    if (15..=10080).contains(&minutes) {
        Ok(())
    } else {
        Err("Interval must be 15–10080 minutes".into())
    }
}

#[tauri::command]
pub fn scan_schedule(
    source_id: i64,
    minutes: Option<i64>,
    db: State<'_, Database>,
) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    set_scan_schedule(&c, source_id, minutes)
}

fn set_scan_schedule(c: &Connection, source_id: i64, minutes: Option<i64>) -> Result<(), String> {
    match minutes {
        None => {
            c.execute(
                "DELETE FROM scheduled_scan_work WHERE job_id IN
                 (SELECT id FROM scan_jobs WHERE source_id=?1)",
                [source_id],
            )
            .map_err(db_err)?;
            c.execute("DELETE FROM scan_schedules WHERE source_id=?1", [source_id])
                .map_err(db_err)?;
        }
        Some(m) => {
            validate_interval(m)?;
            c.execute("INSERT INTO scan_schedules(source_id,interval_minutes,next_at) VALUES(?1,?2,unixepoch()+?2*60) ON CONFLICT(source_id) DO UPDATE SET interval_minutes=excluded.interval_minutes,next_at=excluded.next_at,retry_attempt=0",params![source_id,m]).map_err(db_err)?;
        }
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

fn due_source(c: &Connection) -> Result<Option<i64>, String> {
    c.query_row("SELECT s.source_id FROM scan_schedules s JOIN sources ON sources.id=s.source_id WHERE enabled=1 AND next_at<=unixepoch() AND NOT EXISTS(SELECT 1 FROM scan_jobs WHERE status IN ('running','cancelling')) ORDER BY next_at LIMIT 1", [], |r| r.get(0))
        .optional()
        .map_err(db_err)
}

pub(super) fn resumable_scheduled_scan(
    c: &Connection,
    source_id: i64,
) -> Result<Option<i64>, String> {
    c.query_row(
        "SELECT j.id FROM scan_jobs j
         JOIN sources s ON s.id=j.source_id AND s.enabled=1
         JOIN scheduled_scan_work w ON w.job_id=j.id
         WHERE j.source_id=?1 AND j.status IN ('interrupted','partial','failed')
           AND EXISTS(SELECT 1 FROM scan_work_items i WHERE i.job_id=j.id)
         ORDER BY j.id DESC LIMIT 1",
        [source_id],
        |r| r.get(0),
    )
    .optional()
    .map_err(db_err)
}

pub(super) fn release_terminal_scheduled_work(c: &Connection, job_id: i64) -> Result<(), String> {
    c.execute(
        "DELETE FROM scheduled_scan_work WHERE job_id=?1
         AND EXISTS(SELECT 1 FROM scan_jobs WHERE id=?1 AND status IN ('completed','cancelled'))",
        [job_id],
    )
    .map_err(db_err)?;
    Ok(())
}

pub(super) fn advance_schedule(c: &Connection, source_id: i64) -> Result<(), String> {
    c.execute(
        "UPDATE scan_schedules SET next_at=unixepoch()+interval_minutes*60 WHERE source_id=?1",
        [source_id],
    )
    .map_err(db_err)?;
    Ok(())
}

const MAX_SCHEDULE_RETRIES: i64 = 3;
const SCHEDULE_RETRY_DELAYS_SECONDS: [i64; 3] = [30, 60, 120];

pub(super) fn record_scheduled_scan_outcome(
    c: &Connection,
    source_id: i64,
    status: &str,
) -> Result<(), String> {
    let schedule = c
        .query_row(
            "SELECT retry_attempt FROM scan_schedules WHERE source_id=?1",
            [source_id],
            |r| r.get::<_, i64>(0),
        )
        .optional()
        .map_err(db_err)?;
    let Some(attempt) = schedule else {
        return Ok(());
    };

    match status {
        "completed" | "cancelled" => {
            c.execute(
                "UPDATE scan_schedules SET retry_attempt=0 WHERE source_id=?1",
                [source_id],
            )
            .map_err(db_err)?;
        }
        "partial" | "failed" | "interrupted" if attempt < MAX_SCHEDULE_RETRIES => {
            let next_attempt = attempt + 1;
            let delay = SCHEDULE_RETRY_DELAYS_SECONDS[attempt as usize];
            c.execute(
                "UPDATE scan_schedules SET retry_attempt=?1,next_at=unixepoch()+?2 WHERE source_id=?3",
                params![next_attempt, delay, source_id],
            )
            .map_err(db_err)?;
        }
        "partial" | "failed" | "interrupted" => {
            c.execute(
                "UPDATE scan_schedules SET retry_attempt=0,next_at=unixepoch()+interval_minutes*60 WHERE source_id=?1",
                [source_id],
            )
            .map_err(db_err)?;
        }
        _ => {}
    }
    Ok(())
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
            due_source(&c)
        })();
        match due {
            Ok(Some(id)) => {
                match super::scanner::start_scheduled_scan(id, app.clone(), app.state::<Database>())
                {
                    Ok(job) => {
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
    active_scan_count: i64,
    active_scans: Vec<(i64, String, String, String)>,
    scans: Vec<(i64, String, String, String)>,
    schedules: Vec<(String, i64, i64)>,
    events: Vec<(String, String, String)>,
    thumbnail_failures: i64,
    last_backup: Option<String>,
}

const ACTIVITY_SCAN_DETAIL_LIMIT: i64 = 100;
const ACTIVITY_RECENT_SCAN_LIMIT: i64 = 20;

type ActivityScanRow = (i64, String, String, String);

struct ScanActivity {
    active_count: i64,
    active_scans: Vec<ActivityScanRow>,
    recent_scans: Vec<ActivityScanRow>,
}

fn activity_scans(c: &Connection) -> Result<ScanActivity, String> {
    let active_count = c
        .query_row(
            "SELECT count(*) FROM scan_jobs WHERE status IN ('running','cancelling')",
            [],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    let mut active = c
        .prepare(
            "SELECT j.id,coalesce(s.path,'Removed source'),j.status,j.created_at FROM scan_jobs j LEFT JOIN sources s ON s.id=j.source_id WHERE j.status IN ('running','cancelling') ORDER BY j.id DESC LIMIT ?1",
        )
        .map_err(db_err)?;
    let active_scans = active
        .query_map([ACTIVITY_SCAN_DETAIL_LIMIT], |r| {
            Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?))
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    let mut recent = c
        .prepare(
            "SELECT j.id,coalesce(s.path,'Removed source'),j.status,j.created_at FROM scan_jobs j LEFT JOIN sources s ON s.id=j.source_id WHERE j.status NOT IN ('running','cancelling') ORDER BY j.id DESC LIMIT ?1",
        )
        .map_err(db_err)?;
    let recent_scans = recent
        .query_map([ACTIVITY_RECENT_SCAN_LIMIT], |r| {
            Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?))
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(ScanActivity {
        active_count,
        active_scans,
        recent_scans,
    })
}

#[tauri::command]
pub fn background_activity(db: State<'_, Database>) -> Result<Activity, String> {
    let c = db.0.lock().map_err(db_err)?;
    let scan_activity = activity_scans(&c)?;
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
    let thumbnail_failures=c.query_row("SELECT count(*) FROM thumbnail_failures j JOIN file_locations f ON f.id=j.location_id JOIN assets a ON a.id=f.asset_id WHERE (j.cache_key=json_array('filesystem-v3',f.id,a.id,f.format,f.modified_at,f.size_bytes,f.thumbnail_revision) OR (f.format IN ('zip','7z','rar') AND j.cache_key=json_array('v2',a.id,f.format,f.modified_at,f.size_bytes,NULL))) AND NOT EXISTS(SELECT 1 FROM generated_thumbnails g WHERE g.asset_id=a.id AND g.cache_key=j.cache_key)",[],|r|r.get(0)).map_err(db_err)?;
    let last_backup = c
        .query_row(
            "SELECT value FROM app_settings WHERE key='auto_backup_last'",
            [],
            |r| r.get(0),
        )
        .optional()
        .map_err(db_err)?;
    Ok(Activity {
        active_scan_count: scan_activity.active_count,
        active_scans: scan_activity.active_scans,
        scans: scan_activity.recent_scans,
        schedules,
        events,
        thumbnail_failures,
        last_backup,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn schedule_db() -> Connection {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch(
            "CREATE TABLE sources(id INTEGER PRIMARY KEY,enabled INTEGER NOT NULL);
             CREATE TABLE scan_schedules(source_id INTEGER PRIMARY KEY,interval_minutes INTEGER NOT NULL,next_at INTEGER NOT NULL,retry_attempt INTEGER NOT NULL DEFAULT 0);
             CREATE TABLE scan_jobs(id INTEGER PRIMARY KEY,source_id INTEGER,status TEXT NOT NULL);
             CREATE TABLE scheduled_scan_jobs(job_id INTEGER PRIMARY KEY);
             CREATE TABLE scheduled_scan_work(job_id INTEGER PRIMARY KEY);",
        )
        .unwrap();
        c
    }

    fn activity_db() -> Connection {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch(
            "CREATE TABLE sources(id INTEGER PRIMARY KEY,path TEXT NOT NULL);
             CREATE TABLE scan_jobs(id INTEGER PRIMARY KEY,source_id INTEGER,status TEXT NOT NULL,created_at TEXT NOT NULL);
             INSERT INTO sources VALUES(1,'Library');",
        )
        .unwrap();
        c
    }

    #[test]
    fn activity_keeps_old_active_scans_visible_outside_recent_history_window() {
        let c = activity_db();
        for id in 1..=25 {
            let status = if id == 1 { "running" } else { "completed" };
            c.execute(
                "INSERT INTO scan_jobs(id,source_id,status,created_at) VALUES(?1,1,?2,'time')",
                params![id, status],
            )
            .unwrap();
        }

        let activity = activity_scans(&c).unwrap();
        assert_eq!(activity.active_count, 1);
        assert_eq!(
            activity.active_scans,
            vec![(1, "Library".into(), "running".into(), "time".into())]
        );
        assert_eq!(
            activity.recent_scans.len(),
            ACTIVITY_RECENT_SCAN_LIMIT as usize
        );
        assert_eq!(activity.recent_scans.first().unwrap().0, 25);
        assert_eq!(activity.recent_scans.last().unwrap().0, 6);
        assert!(activity.recent_scans.iter().all(|scan| scan.0 != 1));
    }

    #[test]
    fn activity_counts_all_active_scans_and_bounds_detail_rows() {
        let c = activity_db();
        for id in 1..=105 {
            c.execute(
                "INSERT INTO scan_jobs(id,source_id,status,created_at) VALUES(?1,1,'running','time')",
                [id],
            )
            .unwrap();
        }

        let activity = activity_scans(&c).unwrap();
        assert_eq!(activity.active_count, 105);
        assert_eq!(
            activity.active_scans.len(),
            ACTIVITY_SCAN_DETAIL_LIMIT as usize
        );
        assert!(activity.recent_scans.is_empty());
    }

    #[test]
    fn schedule_interval_validation_includes_both_supported_bounds() {
        assert!(validate_interval(15).is_ok());
        assert!(validate_interval(10080).is_ok());
        assert!(validate_interval(14).is_err());
        assert!(validate_interval(10081).is_err());
    }

    #[test]
    fn due_schedule_selects_earliest_enabled_source_and_defers_active_scans() {
        let c = schedule_db();
        c.execute_batch(
            "INSERT INTO sources VALUES(1,1),(2,1),(3,0);
             INSERT INTO scan_schedules(source_id,interval_minutes,next_at) VALUES(1,15,0),(2,60,-10),(3,15,-20);",
        )
        .unwrap();

        assert_eq!(due_source(&c).unwrap(), Some(2));
        c.execute(
            "INSERT INTO scan_jobs(source_id,status) VALUES(1,'running')",
            [],
        )
        .unwrap();
        assert_eq!(due_source(&c).unwrap(), None);
        c.execute("UPDATE scan_jobs SET status='finished'", [])
            .unwrap();
        assert_eq!(due_source(&c).unwrap(), Some(2));
        c.execute("UPDATE scan_jobs SET status='cancelling'", [])
            .unwrap();
        assert_eq!(due_source(&c).unwrap(), None);
        c.execute("DELETE FROM scan_jobs", []).unwrap();
        c.execute(
            "UPDATE scan_schedules SET next_at=4102444800 WHERE source_id=2",
            [],
        )
        .unwrap();
        assert_eq!(due_source(&c).unwrap(), Some(1));
    }

    #[test]
    fn advancing_a_schedule_moves_it_past_the_next_interval() {
        let c = schedule_db();
        c.execute_batch(
            "INSERT INTO sources VALUES(1,1);
             INSERT INTO scan_schedules(source_id,interval_minutes,next_at) VALUES(1,15,0);",
        )
        .unwrap();
        assert_eq!(due_source(&c).unwrap(), Some(1));

        advance_schedule(&c, 1).unwrap();
        let next_at: i64 = c
            .query_row(
                "SELECT next_at FROM scan_schedules WHERE source_id=1",
                [],
                |r| r.get(0),
            )
            .unwrap();
        let now: i64 = c.query_row("SELECT unixepoch()", [], |r| r.get(0)).unwrap();
        assert!(next_at >= now + 15 * 60 - 1);
        assert_eq!(due_source(&c).unwrap(), None);
    }

    #[test]
    fn scheduled_scan_failures_use_three_bounded_backoff_retries() {
        let c = schedule_db();
        c.execute_batch(
            "INSERT INTO sources VALUES(1,1);
             INSERT INTO scan_schedules VALUES(1,15,0,0);",
        )
        .unwrap();

        for (attempt, delay) in [(1, 30), (2, 60), (3, 120)] {
            let before: i64 = c.query_row("SELECT unixepoch()", [], |r| r.get(0)).unwrap();
            record_scheduled_scan_outcome(&c, 1, "partial").unwrap();
            let (stored_attempt, next_at): (i64, i64) = c
                .query_row(
                    "SELECT retry_attempt,next_at FROM scan_schedules WHERE source_id=1",
                    [],
                    |r| Ok((r.get(0)?, r.get(1)?)),
                )
                .unwrap();
            assert_eq!(stored_attempt, attempt);
            assert!((before + delay..=before + delay + 1).contains(&next_at));
        }

        let before: i64 = c.query_row("SELECT unixepoch()", [], |r| r.get(0)).unwrap();
        record_scheduled_scan_outcome(&c, 1, "failed").unwrap();
        let (stored_attempt, next_at): (i64, i64) = c
            .query_row(
                "SELECT retry_attempt,next_at FROM scan_schedules WHERE source_id=1",
                [],
                |r| Ok((r.get(0)?, r.get(1)?)),
            )
            .unwrap();
        assert_eq!(stored_attempt, 0);
        assert!(next_at >= before + 15 * 60);
    }

    #[test]
    fn scheduled_success_or_cancellation_clears_retry_count_without_early_retry() {
        let c = schedule_db();
        c.execute_batch(
            "INSERT INTO sources VALUES(1,1);
             INSERT INTO scan_schedules VALUES(1,15,4102444800,2);
             INSERT INTO scan_jobs VALUES(1,1,'completed'),(2,1,'cancelled');
             INSERT INTO scheduled_scan_jobs VALUES(1),(2);
             INSERT INTO scheduled_scan_work VALUES(1),(2);",
        )
        .unwrap();

        for (job_id, status) in [(1, "completed"), (2, "cancelled")] {
            record_scheduled_scan_outcome(&c, 1, status).unwrap();
            let (attempt, next_at): (i64, i64) = c
                .query_row(
                    "SELECT retry_attempt,next_at FROM scan_schedules WHERE source_id=1",
                    [],
                    |r| Ok((r.get(0)?, r.get(1)?)),
                )
                .unwrap();
            assert_eq!(attempt, 0);
            assert_eq!(next_at, 4102444800);
            release_terminal_scheduled_work(&c, job_id).unwrap();
        }
        record_scheduled_scan_outcome(&c, 99, "partial").unwrap();
        assert_eq!(
            c.query_row("SELECT count(*) FROM scheduled_scan_work", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            0,
            "terminal scheduled outcomes release recovery markers"
        );
    }

    #[test]
    fn scheduled_recovery_selects_latest_saved_scheduled_work_only() {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch(
            "CREATE TABLE sources(id INTEGER PRIMARY KEY,enabled INTEGER NOT NULL);
             CREATE TABLE scan_jobs(id INTEGER PRIMARY KEY,source_id INTEGER,status TEXT NOT NULL);
             CREATE TABLE scheduled_scan_work(job_id INTEGER PRIMARY KEY);
             CREATE TABLE scan_work_items(job_id INTEGER NOT NULL,path TEXT NOT NULL);
             INSERT INTO sources VALUES(1,1),(2,1),(3,0);
             INSERT INTO scan_jobs VALUES
               (1,1,'interrupted'),(2,1,'partial'),(3,1,'failed'),
               (4,1,'completed'),(5,2,'failed'),(6,3,'failed'),(7,1,'failed');
             INSERT INTO scheduled_scan_work VALUES(1),(2),(3),(4),(5),(6),(7);
             INSERT INTO scan_work_items VALUES(1,'a'),(2,'b'),(3,'c'),(4,'d'),(5,'e'),(6,'f');",
        )
        .unwrap();

        assert_eq!(resumable_scheduled_scan(&c, 1).unwrap(), Some(3));
        assert_eq!(resumable_scheduled_scan(&c, 2).unwrap(), Some(5));
        assert_eq!(resumable_scheduled_scan(&c, 3).unwrap(), None);

        c.execute("UPDATE scan_jobs SET status='completed' WHERE id=3", [])
            .unwrap();
        assert_eq!(resumable_scheduled_scan(&c, 1).unwrap(), Some(2));
        c.execute("DELETE FROM scan_work_items WHERE job_id=2", [])
            .unwrap();
        assert_eq!(resumable_scheduled_scan(&c, 1).unwrap(), Some(1));
    }

    #[test]
    fn changing_or_removing_a_schedule_clears_retry_state() {
        let c = schedule_db();
        c.execute_batch(
            "INSERT INTO sources VALUES(1,1);
             INSERT INTO scan_schedules VALUES(1,15,0,2);
             INSERT INTO scan_jobs VALUES(1,1,'partial');
             INSERT INTO scheduled_scan_work VALUES(1);",
        )
        .unwrap();

        let before: i64 = c.query_row("SELECT unixepoch()", [], |r| r.get(0)).unwrap();
        set_scan_schedule(&c, 1, Some(30)).unwrap();
        let (interval, next_at, attempt): (i64, i64, i64) = c
            .query_row(
                "SELECT interval_minutes,next_at,retry_attempt FROM scan_schedules WHERE source_id=1",
                [],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
            )
            .unwrap();
        assert_eq!(interval, 30);
        assert!(next_at >= before + 30 * 60 - 1);
        assert_eq!(attempt, 0);

        assert!(set_scan_schedule(&c, 1, Some(14)).is_err());
        let attempt: i64 = c
            .query_row(
                "SELECT retry_attempt FROM scan_schedules WHERE source_id=1",
                [],
                |r| r.get(0),
            )
            .unwrap();
        assert_eq!(attempt, 0);

        set_scan_schedule(&c, 1, None).unwrap();
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_schedules WHERE source_id=1",
                [],
                |r| r.get::<_, i64>(0),
            )
            .unwrap(),
            0
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM scheduled_scan_work", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            0,
            "removing a schedule clears its automatic resume marker"
        );
    }
}
