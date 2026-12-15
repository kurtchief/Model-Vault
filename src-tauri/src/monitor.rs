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
type Dirty = Arc<Mutex<HashMap<i64, Instant>>>;
struct Watched {
    path: PathBuf,
    recursive: bool,
    _watcher: RecommendedWatcher,
}
fn relevant(kind: &EventKind) -> bool {
    !matches!(kind, EventKind::Access(_))
}
fn attach(id: i64, path: PathBuf, recursive: bool, dirty: Dirty) -> Result<Watched, String> {
    let mut watcher = notify::recommended_watcher(move |event: notify::Result<notify::Event>| {
        if event.as_ref().map(|e| relevant(&e.kind)).unwrap_or(true) {
            if let Ok(mut d) = dirty.lock() {
                d.insert(id, Instant::now());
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
                            d.insert(id, Instant::now());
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
            let next = dirty.lock().ok().and_then(|d| {
                d.iter()
                    .filter(|(id, t)| {
                        watches.contains_key(id) && t.elapsed() >= Duration::from_secs(15)
                    })
                    .min_by_key(|(_, t)| **t)
                    .map(|(id, t)| (*id, *t))
            });
            if let Some((id, stamp)) = next {
                if let Ok(job) =
                    super::scanner::start_scan(id, app.clone(), app.state::<Database>())
                {
                    if let Ok(mut d) = dirty.lock() {
                        if d.get(&id) == Some(&stamp) {
                            d.remove(&id);
                        }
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
}
