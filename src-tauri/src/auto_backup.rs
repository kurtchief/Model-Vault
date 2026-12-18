use super::{db_err, Database};
use rusqlite::{Connection, OptionalExtension};
use tauri::{AppHandle, Manager, State};
#[derive(serde::Serialize)]
pub struct BackupSettings {
    hours: i64,
    last: Option<String>,
    folder: String,
    exclude_thumbnails: bool,
    retention_days: i64,
}
fn interval(c: &Connection) -> Result<i64, String> {
    Ok(c.query_row(
        "SELECT value FROM app_settings WHERE key='auto_backup_hours'",
        [],
        |r| r.get::<_, String>(0),
    )
    .optional()
    .map_err(db_err)?
    .and_then(|s| s.parse::<i64>().ok())
    .filter(|v| matches!(v, 24 | 168))
    .unwrap_or(0))
}
fn folder(app: &AppHandle) -> Result<std::path::PathBuf, String> {
    Ok(app
        .path()
        .app_data_dir()
        .map_err(db_err)?
        .join("scheduled-backups"))
}
#[tauri::command]
pub fn auto_backup_settings(
    app: AppHandle,
    db: State<'_, Database>,
) -> Result<BackupSettings, String> {
    let c = db.0.lock().map_err(db_err)?;
    Ok(BackupSettings {
        hours: interval(&c)?,
        last: c
            .query_row(
                "SELECT value FROM app_settings WHERE key='auto_backup_last'",
                [],
                |r| r.get(0),
            )
            .optional()
            .map_err(db_err)?,
        folder: folder(&app)?.to_string_lossy().into_owned(),
        exclude_thumbnails: exclude(&c)?,
        retention_days: retention(&c)?,
    })
}
#[tauri::command]
pub fn set_auto_backup(hours: i64, db: State<'_, Database>) -> Result<(), String> {
    if !matches!(hours, 0 | 24 | 168) {
        return Err("Choose off, daily or weekly".into());
    }
    db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('auto_backup_hours',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[hours.to_string()]).map_err(db_err)?;
    Ok(())
}
fn exclude(c: &Connection) -> Result<bool, String> {
    Ok(c.query_row(
        "SELECT value FROM app_settings WHERE key='backup_exclude_thumbnails'",
        [],
        |r| r.get::<_, String>(0),
    )
    .optional()
    .map_err(db_err)?
    .as_deref()
        == Some("true"))
}
#[tauri::command]
pub fn set_backup_exclude_thumbnails(value: bool, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('backup_exclude_thumbnails',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[if value{"true"}else{"false"}]).map_err(db_err)?;
    Ok(())
}
pub fn tick(app: &AppHandle) -> Result<(), String> {
    run_backup(app, false)
}
fn run_backup(app: &AppHandle, manual: bool) -> Result<(), String> {
    let db = app.state::<Database>();
    let c = db.0.lock().map_err(db_err)?;
    let hours = interval(&c)?;
    if hours == 0 && !manual {
        return Ok(());
    }
    let due:bool=c.query_row("SELECT NOT EXISTS(SELECT 1 FROM scan_jobs WHERE status IN ('running','cancelling')) AND coalesce((SELECT unixepoch(value) FROM app_settings WHERE key='auto_backup_last'),0)+?1*3600<=unixepoch() AND coalesce((SELECT CAST(value AS INTEGER) FROM app_settings WHERE key='auto_backup_attempt'),0)+900<=unixepoch()",[hours],|r|r.get(0)).map_err(db_err)?;
    if !due && !manual {
        return Ok(());
    }
    if manual
        && c.query_row(
            "SELECT EXISTS(SELECT 1 FROM scan_jobs WHERE status IN ('running','cancelling'))",
            [],
            |r| r.get::<_, bool>(0),
        )
        .map_err(db_err)?
    {
        return Err("Finish scanning before backing up".into());
    }
    c.execute("INSERT INTO app_settings(key,value) VALUES('auto_backup_attempt',unixepoch()) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[]).map_err(db_err)?;
    let dir = folder(app)?;
    std::fs::create_dir_all(&dir).map_err(db_err)?;
    let meta = std::fs::symlink_metadata(&dir).map_err(db_err)?;
    if !meta.is_dir() || meta.file_type().is_symlink() {
        return Err("Unsafe backup directory".into());
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if meta.file_attributes() & 0x400 != 0 {
            return Err("Unsafe backup directory".into());
        }
    }
    let path = dir.join(format!(
        "catalog-{}.db",
        chrono::Utc::now().format("%Y%m%d-%H%M%S-%f")
    ));

    if path.exists() {
        return Err("Backup path already exists".into());
    }
    let staging = path.with_extension("partial");
    if staging.exists() {
        return Err("Backup staging path already exists".into());
    }
    create_backup_stage(&c, &staging, exclude(&c)?, quick_check)?;
    std::fs::rename(&staging, &path).map_err(db_err)?;
    c.execute("INSERT INTO app_settings(key,value) VALUES('auto_backup_last',CURRENT_TIMESTAMP) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[]).map_err(db_err)?;
    let days = retention(&c)?;
    drop(c);
    if days > 0 {
        if let Err(e) = prune(&dir, days) {
            super::scheduler::log(&db, "warning", &format!("Backup retention: {e}"));
        }
    }
    super::scheduler::log(
        &db,
        "info",
        &format!("Scheduled catalog backup: {}", path.display()),
    );
    Ok(())
}

fn quick_check(connection: &Connection) -> Result<(), String> {
    let integrity: String = connection
        .query_row("PRAGMA quick_check", [], |r| r.get(0))
        .map_err(db_err)?;
    if integrity != "ok" {
        return Err("Scheduled backup integrity check failed".into());
    }
    Ok(())
}

fn create_backup_stage(
    source: &Connection,
    staging: &std::path::Path,
    exclude_thumbnails: bool,
    validate: impl FnOnce(&Connection) -> Result<(), String>,
) -> Result<(), String> {
    let cleanup = super::file_safety::RemoveOnDrop::new(staging.to_owned());
    source
        .execute(
            "VACUUM INTO ?1",
            [staging.to_str().ok_or("Invalid staging path")?],
        )
        .map_err(db_err)?;
    if exclude_thumbnails {
        let copy = Connection::open(staging).map_err(db_err)?;
        copy.execute_batch(
            "DELETE FROM generated_thumbnails; DELETE FROM thumbnail_failures; VACUUM;",
        )
        .map_err(db_err)?;
    }
    let check = Connection::open_with_flags(staging, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)
        .map_err(db_err)?;
    validate(&check)?;
    drop(check);
    cleanup.disarm();
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, path::PathBuf};

    struct Fixture(PathBuf);
    impl Fixture {
        fn new() -> Self {
            let path = std::env::temp_dir().join(format!(
                "modelvault-backup-test-{}-{}",
                std::process::id(),
                chrono::Utc::now().timestamp_nanos_opt().unwrap()
            ));
            fs::create_dir(&path).unwrap();
            Self(path)
        }
    }
    impl Drop for Fixture {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    fn backup_source() -> Connection {
        let connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch(
                "CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT);
             CREATE TABLE generated_thumbnails(data BLOB);
             CREATE TABLE thumbnail_failures(error TEXT);
             INSERT INTO app_settings VALUES('preserved','yes');
             INSERT INTO generated_thumbnails VALUES(x'01');
             INSERT INTO thumbnail_failures VALUES('retry');",
            )
            .unwrap();
        connection
    }

    #[test]
    fn interval_defaults_off() {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch("CREATE TABLE app_settings(key TEXT PRIMARY KEY,value TEXT);")
            .unwrap();
        assert_eq!(interval(&c).unwrap(), 0);
        c.execute(
            "INSERT INTO app_settings VALUES('auto_backup_hours','24')",
            [],
        )
        .unwrap();
        assert_eq!(interval(&c).unwrap(), 24);
    }

    #[test]
    fn failed_backup_validation_removes_staged_database() {
        let fixture = Fixture::new();
        let staging = fixture.0.join("catalog.partial");
        let result = create_backup_stage(&backup_source(), &staging, false, |_| {
            Err("injected backup validation failure".into())
        });
        assert_eq!(result.unwrap_err(), "injected backup validation failure");
        assert!(!staging.exists());
    }

    #[test]
    fn successful_backup_can_exclude_thumbnail_data_and_keeps_catalog_metadata() {
        let fixture = Fixture::new();
        let staging = fixture.0.join("catalog.partial");
        create_backup_stage(&backup_source(), &staging, true, quick_check).unwrap();
        let backup =
            Connection::open_with_flags(&staging, rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)
                .unwrap();
        assert_eq!(
            backup
                .query_row(
                    "SELECT value FROM app_settings WHERE key='preserved'",
                    [],
                    |r| r.get::<_, String>(0)
                )
                .unwrap(),
            "yes"
        );
        assert_eq!(
            backup
                .query_row("SELECT count(*) FROM generated_thumbnails", [], |r| r
                    .get::<_, i64>(0))
                .unwrap(),
            0
        );
        assert_eq!(
            backup
                .query_row("SELECT count(*) FROM thumbnail_failures", [], |r| r
                    .get::<_, i64>(0))
                .unwrap(),
            0
        );
    }
}

fn retention(c: &Connection) -> Result<i64, String> {
    Ok(c.query_row(
        "SELECT value FROM app_settings WHERE key='backup_retention_days'",
        [],
        |r| r.get::<_, String>(0),
    )
    .optional()
    .map_err(db_err)?
    .and_then(|v| v.parse().ok())
    .filter(|v| matches!(v, 7 | 30 | 90 | 365))
    .unwrap_or(0))
}
#[tauri::command]
pub fn set_backup_retention(days: i64, db: State<'_, Database>) -> Result<(), String> {
    if !matches!(days, 0 | 7 | 30 | 90 | 365) {
        return Err("Invalid retention".into());
    }
    db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('backup_retention_days',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[days.to_string()]).map_err(db_err)?;
    Ok(())
}
fn managed_name(name: &str) -> bool {
    let Some(s) = name
        .strip_prefix("catalog-")
        .and_then(|s| s.strip_suffix(".db"))
    else {
        return false;
    };
    chrono::NaiveDateTime::parse_from_str(s, "%Y%m%d-%H%M%S-%f").is_ok()
}
fn entries(dir: &std::path::Path) -> Result<Vec<(String, u64)>, String> {
    if !dir.exists() {
        return Ok(vec![]);
    }
    let m = std::fs::symlink_metadata(dir).map_err(db_err)?;
    if !m.is_dir() || m.file_type().is_symlink() {
        return Err("Unsafe backup directory".into());
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if m.file_attributes() & 0x400 != 0 {
            return Err("Unsafe backup directory".into());
        }
    }
    let mut out = vec![];
    for e in std::fs::read_dir(dir).map_err(db_err)? {
        let e = e.map_err(db_err)?;
        let name = e.file_name().to_string_lossy().into_owned();
        if !managed_name(&name) {
            continue;
        }
        let m = std::fs::symlink_metadata(e.path()).map_err(db_err)?;
        if !m.is_file() || m.file_type().is_symlink() {
            continue;
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if m.file_attributes() & 0x400 != 0 {
                continue;
            }
        }
        out.push((name, m.len()));
    }
    out.sort_by(|a, b| b.0.cmp(&a.0));
    Ok(out)
}
fn prune(dir: &std::path::Path, days: i64) -> Result<(), String> {
    let cutoff = chrono::Utc::now().naive_utc() - chrono::Duration::days(days);
    for (name, _) in entries(dir)?.into_iter().skip(2) {
        let stamp =
            chrono::NaiveDateTime::parse_from_str(&name[8..name.len() - 3], "%Y%m%d-%H%M%S-%f")
                .map_err(db_err)?;
        if stamp < cutoff {
            std::fs::remove_file(dir.join(name)).map_err(db_err)?;
        }
    }
    Ok(())
}
#[tauri::command]
pub fn scheduled_backup_history(app: AppHandle) -> Result<Vec<(String, u64)>, String> {
    entries(&folder(&app)?)
}
#[tauri::command]
pub async fn create_scheduled_backup(app: AppHandle) -> Result<(), String> {
    tauri::async_runtime::spawn_blocking(move || run_backup(&app, true))
        .await
        .map_err(db_err)?
}
#[cfg(test)]
mod retention_tests {
    use super::*;
    use std::{fs, path::PathBuf};

    struct Fixture(PathBuf);
    impl Fixture {
        fn new() -> Self {
            let path = std::env::temp_dir().join(format!(
                "modelvault-retention-test-{}-{}",
                std::process::id(),
                chrono::Utc::now().timestamp_nanos_opt().unwrap()
            ));
            fs::create_dir(&path).unwrap();
            Self(path)
        }
    }
    impl Drop for Fixture {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn names() {
        assert!(managed_name("catalog-20261128-120000-123456789.db"));
        assert!(!managed_name("pre-restore-20261128.db"));
        assert!(!managed_name("catalog-20261128-120000-123456789.partial"));
    }

    #[test]
    fn pruning_removes_expired_backups_after_preserving_the_newest_two() {
        let fixture = Fixture::new();
        let now = chrono::Utc::now();
        let mut names = Vec::new();
        for age_days in [120, 60, 20, 10, 1] {
            let timestamp = now - chrono::Duration::days(age_days);
            let name = format!("catalog-{}.db", timestamp.format("%Y%m%d-%H%M%S-%f"));
            fs::write(fixture.0.join(&name), b"backup").unwrap();
            names.push(name);
        }
        let unrelated = fixture.0.join("pre-restore-safety-copy.db");
        fs::write(&unrelated, b"safety").unwrap();

        prune(&fixture.0, 30).unwrap();

        let retained = entries(&fixture.0)
            .unwrap()
            .into_iter()
            .map(|(name, _)| name)
            .collect::<Vec<_>>();
        names.sort_by(|a, b| b.cmp(a));
        assert_eq!(retained, names[..3]);
        assert!(unrelated.exists());
    }
}
