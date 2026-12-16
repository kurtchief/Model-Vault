use super::{db_err, Database};
use notify::{EventKind, RecommendedWatcher, RecursiveMode, Watcher};
use rusqlite::OptionalExtension;
use std::{
    collections::HashMap,
    path::PathBuf,
    sync::{Arc, Mutex},
    time::{Duration, Instant},
};
use tauri::{AppHandle, Manager, State};
fn enabled(c: &rusqlite::Connection) -> Result<bool, String> {
    Ok(c.query_row(
        "SELECT value FROM app_settings WHERE key='folder_monitoring'",
        [],
        |r| r.get::<_, String>(0),
    )
    .optional()
    .map_err(db_err)?
    .as_deref()
        == Some("true"))
}
#[tauri::command]
pub fn folder_monitoring(db: State<'_, Database>) -> Result<bool, String> {
    enabled(&*db.0.lock().map_err(db_err)?)
}
#[tauri::command]
pub fn set_folder_monitoring(value: bool, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('folder_monitoring',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[if value{"true"}else{"false"}]).map_err(db_err)?;
    Ok(())
}
type Dirty = Arc<Mutex<HashMap<i64, DirtyWindow>>>;
struct Watched {
    path: PathBuf,
    recursive: bool,
    _watcher: RecommendedWatcher,
}
fn relevant(kind: &EventKind) -> bool {
    !matches!(kind, EventKind::Access(_))
}
const QUIET_PERIOD: Duration = Duration::from_secs(15);
const MAX_DEFER: Duration = Duration::from_secs(300);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct DirtyWindow {
    first_event: Instant,
    latest_event: Instant,
}

fn mark_dirty(dirty: &mut HashMap<i64, DirtyWindow>, id: i64, at: Instant) {
    dirty
        .entry(id)
        .and_modify(|window| window.latest_event = at)
        .or_insert(DirtyWindow {
            first_event: at,
            latest_event: at,
        });
}

fn due_at(window: DirtyWindow) -> Instant {
    (window.latest_event + QUIET_PERIOD).min(window.first_event + MAX_DEFER)
}

fn dirty_due(
    dirty: &HashMap<i64, DirtyWindow>,
    now: Instant,
    is_watched: impl Fn(i64) -> bool,
) -> Option<(i64, DirtyWindow)> {
    dirty
        .iter()
        .filter(|(id, _)| is_watched(**id))
        .filter(|(_, window)| due_at(**window) <= now)
        .min_by_key(|(_, window)| due_at(**window))
        .map(|(id, window)| (*id, *window))
}

fn mark_scan_started(
    dirty: &mut HashMap<i64, DirtyWindow>,
    id: i64,
    started: DirtyWindow,
    now: Instant,
) {
    if dirty.get(&id) == Some(&started) {
        dirty.remove(&id);
    } else if let Some(current) = dirty.get_mut(&id) {
        current.first_event = now;
    }
}

fn attach(id: i64, path: PathBuf, recursive: bool, dirty: Dirty) -> Result<Watched, String> {
    let mut watcher = notify::recommended_watcher(move |event: notify::Result<notify::Event>| {
        if event.as_ref().map(|e| relevant(&e.kind)).unwrap_or(true) {
            if let Ok(mut d) = dirty.lock() {
                mark_dirty(&mut d, id, Instant::now());
            }
        }
    })
    .map_err(db_err)?;
    watcher
        .watch(
            &path,
            if recursive {
                RecursiveMode::Recursive
            } else {
                RecursiveMode::NonRecursive
            },
        )
        .map_err(db_err)?;
    Ok(Watched {
        path,
        recursive,
        _watcher: watcher,
    })
}
pub fn start(app: AppHandle) {
    std::thread::spawn(move || {
        let dirty: Dirty = Arc::new(Mutex::new(HashMap::new()));
        let mut watches: HashMap<i64, Watched> = HashMap::new();
        let mut retry: HashMap<i64, Instant> = HashMap::new();
        loop {
            std::thread::sleep(Duration::from_secs(5));
            let db = app.state::<Database>();
            let sources = (|| -> Result<Vec<(i64, String, bool)>, String> {
                let c = db.0.lock().map_err(db_err)?;
                if !enabled(&c)? {
                    return Ok(vec![]);
                }
                let mut s = c
                    .prepare("SELECT id,path,include_subfolders FROM sources WHERE enabled=1")
                    .map_err(db_err)?;
                let rows = s
                    .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
                    .map_err(db_err)?
                    .collect::<Result<Vec<_>, _>>()
                    .map_err(db_err)?;
                Ok(rows)
            })();
            let sources = match sources {
                Ok(s) => s,
                Err(e) => {
                    super::scheduler::log(&db, "warning", &e);
                    continue;
                }
            };
            watches.retain(|id, w| {
                sources.iter().any(|(i, p, r)| {
                    i == id && w.path == PathBuf::from(p) && w.recursive == *r && w.path.is_dir()
                })
            });
            if let Ok(mut d) = dirty.lock() {
                d.retain(|id, _| sources.iter().any(|(i, _, _)| i == id));
            }
            retry.retain(|id, _| sources.iter().any(|(i, _, _)| i == id));
            for (id, path, recursive) in sources {
                if watches.contains_key(&id)
                    || retry
                        .get(&id)
                        .is_some_and(|t| t.elapsed() < Duration::from_secs(60))
                {
                    continue;
                }
                match attach(id, PathBuf::from(&path), recursive, dirty.clone()) {
                    Ok(w) => {
                        watches.insert(id, w);
                        retry.remove(&id);
                        if let Ok(mut d) = dirty.lock() {
                            mark_dirty(&mut d, id, Instant::now());
                        }
                    }
                    Err(e) => {
                        retry.insert(id, Instant::now());
                        super::scheduler::log(
                            &db,
                            "warning",
                            &format!("Folder monitor unavailable for {path}: {e}"),
                        );
                    }
                }
            }
            if super::background::paused(&db).unwrap_or(true) {
                continue;
            }
            let next = dirty
                .lock()
                .ok()
                .and_then(|d| dirty_due(&d, Instant::now(), |id| watches.contains_key(&id)));
            if let Some((id, window)) = next {
                if let Ok(job) =
                    super::scanner::start_scan(id, app.clone(), app.state::<Database>())
                {
                    if let Ok(mut d) = dirty.lock() {
                        mark_scan_started(&mut d, id, window, Instant::now());
                    }
                    super::scheduler::log(
                        &db,
                        "info",
                        &format!("Folder change scan {job} started"),
                    );
                }
            }
        }
    });
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn defaults_off() {
        let c = rusqlite::Connection::open_in_memory().unwrap();
        c.execute_batch("CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT);")
            .unwrap();
        assert!(!enabled(&c).unwrap());
    }
    #[test]
    fn ignores_access() {
        assert!(!relevant(&EventKind::Access(
            notify::event::AccessKind::Any
        )));
        assert!(relevant(&EventKind::Any));
    }

    #[test]
    fn quiet_period_debounces_bursts_of_file_events() {
        let start = Instant::now();
        let mut dirty = HashMap::new();
        mark_dirty(&mut dirty, 1, start);
        mark_dirty(&mut dirty, 1, start + Duration::from_secs(14));

        assert_eq!(
            dirty_due(&dirty, start + Duration::from_secs(28), |id| id == 1),
            None
        );
        assert!(dirty_due(&dirty, start + Duration::from_secs(29), |id| id == 1).is_some());
    }

    #[test]
    fn sustained_file_changes_cannot_defer_monitor_scan_indefinitely() {
        let start = Instant::now();
        let mut dirty = HashMap::new();
        mark_dirty(&mut dirty, 1, start);
        mark_dirty(&mut dirty, 1, start + Duration::from_secs(299));

        assert_eq!(
            dirty_due(&dirty, start + Duration::from_secs(299), |id| id == 1),
            None
        );
        assert!(dirty_due(&dirty, start + Duration::from_secs(300), |id| id == 1).is_some());
    }

    #[test]
    fn another_source_can_run_while_first_source_is_still_debouncing() {
        let start = Instant::now();
        let mut dirty = HashMap::new();
        mark_dirty(&mut dirty, 1, start);
        mark_dirty(&mut dirty, 1, start + Duration::from_secs(14));
        mark_dirty(&mut dirty, 2, start);
        assert_eq!(
            dirty_due(&dirty, start + Duration::from_secs(15), |id| matches!(
                id,
                1 | 2
            ))
            .unwrap()
            .0,
            2
        );
    }

    #[test]
    fn scan_start_clears_unchanged_events_and_restarts_limit_for_new_events() {
        let start = Instant::now();
        let changed = start + Duration::from_secs(301);
        let mut dirty = HashMap::new();
        mark_dirty(&mut dirty, 1, start);
        let original = *dirty.get(&1).unwrap();
        mark_dirty(&mut dirty, 1, changed);
        mark_scan_started(&mut dirty, 1, original, changed + Duration::from_secs(1));
        let current = *dirty.get(&1).unwrap();

        assert_eq!(current.first_event, changed + Duration::from_secs(1));
        assert_eq!(current.latest_event, changed);
        mark_scan_started(&mut dirty, 1, current, changed + Duration::from_secs(2));
        assert!(!dirty.contains_key(&1));
    }
}
