use super::{db_err, Database};
use serde::Serialize;
use std::sync::atomic::{AtomicBool, Ordering};
use tauri::{AppHandle, Manager};
use tauri_plugin_updater::UpdaterExt;
static INSTALLING: AtomicBool = AtomicBool::new(false);
struct Guard;
impl Drop for Guard {
    fn drop(&mut self) {
        INSTALLING.store(false, Ordering::SeqCst);
    }
}
#[derive(Serialize)]
pub struct AvailableUpdate {
    version: String,
    notes: Option<String>,
}
fn configured() -> Result<(), String> {
    if !matches!(option_env!("MODELVAULT_UPDATES_ENABLED"), Some("1")) {
        return Err("Signed updates are not configured for this build. Use approved GitHub release installers.".into());
    }
    Ok(())
}
#[tauri::command]
pub async fn check_update(app: AppHandle) -> Result<Option<AvailableUpdate>, String> {
    configured()?;
    let update = app
        .updater()
        .map_err(db_err)?
        .check()
        .await
        .map_err(db_err)?;
    Ok(update.map(|u| AvailableUpdate {
        version: u.version,
        notes: u.body,
    }))
}
#[tauri::command]
pub async fn install_update(version: String, app: AppHandle) -> Result<(), String> {
    configured()?;
    if INSTALLING.swap(true, Ordering::SeqCst) {
        return Err("Update already in progress".into());
    }
    let _guard = Guard;
    let update = app
        .updater()
        .map_err(db_err)?
        .check()
        .await
        .map_err(db_err)?
        .ok_or("No update available")?;
    if update.version != version {
        return Err("Available version changed; check again".into());
    }
    let bytes = update.download(|_, _| {}, || {}).await.map_err(db_err)?;
    let db = app.state::<Database>();
    let c = db.0.lock().map_err(db_err)?;
    let active: i64 = c
        .query_row(
            "SELECT count(*) FROM scan_jobs WHERE status IN ('running','cancelling')",
            [],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    if active > 0 {
        return Err("Finish or cancel scanning before installing an update".into());
    }
    let dir = app.path().app_data_dir().map_err(db_err)?;
    if dir.join("restore-pending.db").exists() {
        return Err("Complete or cancel the staged restore before updating".into());
    }
    let snapshot = dir.join(format!(
        "pre-update-{}.db",
        chrono::Utc::now().timestamp_millis()
    ));
    c.execute("VACUUM INTO ?1", [snapshot.to_string_lossy().as_ref()])
        .map_err(db_err)?;
    update.install(bytes).map_err(db_err)?;
    drop(c);
    app.restart();
    #[allow(unreachable_code)]
    Ok(())
}
