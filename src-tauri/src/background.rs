use super::{db_err, Database};
use std::sync::atomic::{AtomicBool, Ordering};
use tauri::{AppHandle, Manager, State};
pub struct BackgroundState(pub AtomicBool);
fn read(c: &rusqlite::Connection) -> Result<bool, String> {
    use rusqlite::OptionalExtension;
    Ok(c.query_row(
        "SELECT value FROM app_settings WHERE key='close_to_tray'",
        [],
        |r| r.get::<_, String>(0),
    )
    .optional()
    .map_err(db_err)?
    .as_deref()
        == Some("true"))
}
#[tauri::command]
pub fn close_to_tray(state: State<'_, BackgroundState>) -> bool {
    state.0.load(Ordering::Relaxed)
}
#[tauri::command]
pub fn set_close_to_tray(
    value: bool,
    db: State<'_, Database>,
    state: State<'_, BackgroundState>,
) -> Result<(), String> {
    db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('close_to_tray',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[if value{"true"}else{"false"}]).map_err(db_err)?;
    state.0.store(value, Ordering::Relaxed);
    Ok(())
}
fn show(app: &AppHandle) {
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.show();
        let _ = w.unminimize();
        let _ = w.set_focus();
    }
}
pub fn setup(app: &AppHandle) -> Result<(), Box<dyn std::error::Error>> {
    use tauri::{
        menu::{Menu, MenuItem},
        tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
    };
    let enabled = {
        let db = app.state::<Database>();
        let c = db.0.lock().map_err(db_err)?;
        read(&c)?
    };
    let open = MenuItem::with_id(app, "open", "Open ModelVault", true, None::<&str>)?;
    let exit = MenuItem::with_id(app, "exit", "Exit ModelVault", true, None::<&str>)?;
    let pause = MenuItem::with_id(
        app,
        "pause",
        "Pause background scheduling",
        true,
        None::<&str>,
    )?;
    let resume = MenuItem::with_id(
        app,
        "resume",
        "Resume background scheduling",
        true,
        None::<&str>,
    )?;
    let menu = Menu::with_items(app, &[&open, &pause, &resume, &exit])?;
    let mut builder = TrayIconBuilder::with_id("modelvault")
        .menu(&menu)
        .tooltip("ModelVault")
        .show_menu_on_left_click(false)
        .on_menu_event(|app, event| match event.id.as_ref() {
            "open" => show(app),
            "pause" | "resume" => {
                let db = app.state::<Database>();
                if let Err(e) = set_pause(&db, event.id.as_ref() == "pause") {
                    super::scheduler::log(&db, "error", &e);
                }
            }
            "exit" => app.exit(0),
            _ => {}
        })
        .on_tray_icon_event(|tray, event| {
            if let TrayIconEvent::Click {
                button: MouseButton::Left,
                button_state: MouseButtonState::Up,
                ..
            } = event
            {
                show(tray.app_handle())
            }
        });
    if let Some(icon) = app.default_window_icon() {
        builder = builder.icon(icon.clone());
    }
    builder.build(app)?;
    app.manage(BackgroundState(AtomicBool::new(enabled)));
    Ok(())
}
pub fn window_event(window: &tauri::Window, event: &tauri::WindowEvent) {
    if window.label() != "main" {
        return;
    }
    if let tauri::WindowEvent::CloseRequested { api, .. } = event {
        if window
            .try_state::<BackgroundState>()
            .map(|s| s.0.load(Ordering::Relaxed))
            .unwrap_or(false)
        {
            if window.hide().is_ok() {
                api.prevent_close();
            }
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, sync::Mutex, time::SystemTime};
    #[test]
    fn tray_is_opt_in() {
        let c = rusqlite::Connection::open_in_memory().unwrap();
        c.execute_batch("CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT);")
            .unwrap();
        assert!(!read(&c).unwrap());
        c.execute(
            "INSERT INTO app_settings VALUES('close_to_tray','true')",
            [],
        )
        .unwrap();
        assert!(read(&c).unwrap());
    }

    #[test]
    fn pause_and_resume_setting_survives_catalog_reopen() {
        let root = std::env::temp_dir().join(format!(
            "modelvault-background-pause-{}-{}",
            std::process::id(),
            SystemTime::now()
                .duration_since(SystemTime::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        fs::create_dir_all(&root).unwrap();
        let path = root.join("catalog.db");

        let db = super::super::Database(Mutex::new(super::super::initialize_db(&path).unwrap()));
        assert!(!paused(&db).unwrap());
        set_pause(&db, true).unwrap();
        assert!(paused(&db).unwrap());
        drop(db);

        let db = super::super::Database(Mutex::new(super::super::initialize_db(&path).unwrap()));
        assert!(paused(&db).unwrap());
        set_pause(&db, false).unwrap();
        assert!(!paused(&db).unwrap());
        drop(db);
        fs::remove_dir_all(root).unwrap();
    }
}

#[tauri::command]
pub fn background_paused(db: State<'_, Database>) -> Result<bool, String> {
    paused(&db)
}
pub fn paused(db: &Database) -> Result<bool, String> {
    use rusqlite::OptionalExtension;
    let c = db.0.lock().map_err(db_err)?;
    Ok(c.query_row(
        "SELECT value FROM app_settings WHERE key='background_paused'",
        [],
        |r| r.get::<_, String>(0),
    )
    .optional()
    .map_err(db_err)?
    .as_deref()
        == Some("true"))
}
#[tauri::command]
pub fn set_background_paused(value: bool, db: State<'_, Database>) -> Result<(), String> {
    set_pause(&db, value)
}
fn set_pause(db: &Database, value: bool) -> Result<(), String> {
    db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('background_paused',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[if value{"true"}else{"false"}]).map_err(db_err)?;
    Ok(())
}

#[derive(serde::Serialize)]
pub struct StartupSettings {
    enabled: bool,
    hidden: bool,
}
fn hidden(c: &rusqlite::Connection) -> Result<bool, String> {
    use rusqlite::OptionalExtension;
    Ok(c.query_row(
        "SELECT value FROM app_settings WHERE key='startup_hidden'",
        [],
        |r| r.get::<_, String>(0),
    )
    .optional()
    .map_err(db_err)?
    .as_deref()
        == Some("true"))
}
#[tauri::command]
pub fn startup_settings(
    app: AppHandle,
    db: State<'_, Database>,
) -> Result<StartupSettings, String> {
    use tauri_plugin_autostart::ManagerExt;
    let enabled = app.autolaunch().is_enabled().map_err(db_err)?;
    let c = db.0.lock().map_err(db_err)?;
    Ok(StartupSettings {
        enabled,
        hidden: hidden(&c)?,
    })
}
#[tauri::command]
pub fn set_startup(
    enabled: bool,
    start_hidden: bool,
    app: AppHandle,
    db: State<'_, Database>,
) -> Result<(), String> {
    use tauri_plugin_autostart::ManagerExt;
    let manager = app.autolaunch();
    if enabled {
        manager.enable().map_err(db_err)?;
    } else {
        manager.disable().map_err(db_err)?;
    }
    db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('startup_hidden',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[if start_hidden{"true"}else{"false"}]).map_err(db_err)?;
    Ok(())
}
pub fn apply_startup_visibility(app: &AppHandle) {
    if !std::env::args().any(|a| a == "--background") {
        return;
    }
    let db = app.state::<Database>();
    let hide =
        db.0.lock()
            .ok()
            .and_then(|c| hidden(&c).ok())
            .unwrap_or(false);
    if hide {
        if let Some(w) = app.get_webview_window("main") {
            if let Err(e) = w.hide() {
                super::scheduler::log(&db, "warning", &format!("Startup hide failed: {e}"));
            }
        }
    }
}
