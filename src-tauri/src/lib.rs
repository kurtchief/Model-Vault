mod archive_catalog;
mod archive_duplicates;
mod archives;
mod auto_backup;
mod background;
mod cache;
mod duplicate_review;
mod duplicates;
mod file_operations;
mod file_safety;
mod geometry_analysis;
mod local_ai;
mod model_sets;
mod monitor;
mod organization;
mod portability;
mod power;
mod preview;
mod print_details;
mod printing;
mod relocation;
mod scanner;
mod scheduler;
mod studio;
mod thumbnail_jobs;
mod updates;
use rusqlite::{params, Connection};
use serde::Serialize;
use std::{fs, path::PathBuf, sync::Mutex};
use tauri::{Manager, State};

struct Database(Mutex<Connection>);
#[derive(Serialize)]
struct Source {
    id: i64,
    path: String,
    enabled: bool,
    created_at: String,
    include_subfolders: bool,
}
#[derive(Serialize)]
struct Settings {
    theme: String,
    thumbnail_cache_mb: u32,
}

fn db_err(e: impl std::fmt::Display) -> String {
    e.to_string()
}
fn initialize_db(path: &PathBuf) -> Result<Connection, String> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(db_err)?;
    }
    let mut conn = Connection::open(path).map_err(db_err)?;
    organization::register_search_functions(&conn)?;
    conn.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;").map_err(db_err)?;
    let version: i64 = conn
        .query_row("PRAGMA user_version", [], |r| r.get(0))
        .map_err(db_err)?;
    if version > 30 {
        return Err("Catalog belongs to a newer ModelVault version".into());
    }
    if version > 0 && version < 28 {
        let snapshot = path.with_file_name(format!(
            "pre-migration-v{}-{}.db",
            version,
            chrono::Utc::now().timestamp_millis()
        ));
        conn.execute("VACUUM INTO ?1", [snapshot.to_string_lossy().as_ref()])
            .map_err(db_err)?;
    }
    if version < 1 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/001_initial.sql"))
            .map_err(db_err)?;
        tx.execute(
            "INSERT OR IGNORE INTO schema_migrations(version) VALUES(1)",
            [],
        )
        .map_err(db_err)?;
        tx.execute_batch("PRAGMA user_version=1;").map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 2 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/002_scan.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(2); PRAGMA user_version=2;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 3 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/003_organization.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(3); PRAGMA user_version=3;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 4 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/004_archives.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(4); PRAGMA user_version=4;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 5 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/005_printing.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(5); PRAGMA user_version=5;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 6 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/006_print_details.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(6); PRAGMA user_version=6;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 7 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/007_power.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(7); PRAGMA user_version=7;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 8 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/008_embeddings.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(8); PRAGMA user_version=8;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 9 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/009_hardening.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(9); PRAGMA user_version=9;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 10 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/010_cache.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(10); PRAGMA user_version=10;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 11 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/011_scheduler.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(11); PRAGMA user_version=11;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 12 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/012_archive_state.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(12); PRAGMA user_version=12;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 13 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/013_source_recursion.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(13); PRAGMA user_version=13;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 14 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/014_thumbnail_members.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(14); PRAGMA user_version=14;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 15 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/015_thumbnail_jobs.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(15); PRAGMA user_version=15;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 16 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/016_relocation_history.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(16); PRAGMA user_version=16;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 17 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/017_model_sets.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(17); PRAGMA user_version=17;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 18 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/018_reconnect_undo.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(18); PRAGMA user_version=18;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 19 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/019_geometry_fingerprints.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(19); PRAGMA user_version=19;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 20 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/020_archive_hashes.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(20); PRAGMA user_version=20;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 21 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/021_duplicate_review.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(21); PRAGMA user_version=21;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 22 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/022_geometry_content_hash.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(22); PRAGMA user_version=22;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 23 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/023_archive_content_hash.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(23); PRAGMA user_version=23;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 24 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/024_copy_journal.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(24); PRAGMA user_version=24;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 25 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/025_studio_provenance.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(25); PRAGMA user_version=25;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 26 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/026_scheduled_scan_retries.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(26); PRAGMA user_version=26;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 27 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/027_thumbnail_revisions.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(27); PRAGMA user_version=27;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 28 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/028_copy_undo_recovery.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(28); PRAGMA user_version=28;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 29 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/029_resumable_scan_work.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(29); PRAGMA user_version=29;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    if version < 30 {
        let tx = conn.transaction().map_err(db_err)?;
        tx.execute_batch(include_str!("../migrations/030_scheduled_scan_resume.sql"))
            .map_err(db_err)?;
        tx.execute_batch(
            "INSERT INTO schema_migrations(version) VALUES(30); PRAGMA user_version=30;",
        )
        .map_err(db_err)?;
        tx.commit().map_err(db_err)?;
    }
    let recovery = conn.transaction().map_err(db_err)?;
    let abandoned_scheduled_scans = {
        let mut statement = recovery
            .prepare("SELECT DISTINCT j.id,j.source_id FROM scan_jobs j JOIN scheduled_scan_jobs s ON s.job_id=j.id WHERE j.status IN ('running','cancelling') AND j.source_id IS NOT NULL")
            .map_err(db_err)?;
        let sources = statement
            .query_map([], |row| Ok((row.get::<_, i64>(0)?, row.get::<_, i64>(1)?)))
            .map_err(db_err)?
            .collect::<Result<Vec<_>, _>>()
            .map_err(db_err)?;
        sources
    };
    recovery.execute("UPDATE scan_jobs SET status='interrupted',finished_at=CURRENT_TIMESTAMP WHERE status IN ('running','cancelling')",[]).map_err(db_err)?;
    for (job_id, source_id) in abandoned_scheduled_scans {
        scheduler::record_scheduled_scan_outcome(&recovery, source_id, "interrupted")?;
        recovery
            .execute("DELETE FROM scheduled_scan_jobs WHERE job_id=?1", [job_id])
            .map_err(db_err)?;
    }
    recovery.commit().map_err(db_err)?;
    Ok(conn)
}
#[tauri::command]
fn list_sources(db: State<'_, Database>) -> Result<Vec<Source>, String> {
    let conn = db.0.lock().map_err(db_err)?;
    let mut stmt = conn.prepare("SELECT id,path,enabled,created_at,include_subfolders FROM sources ORDER BY path COLLATE NOCASE").map_err(db_err)?;
    let rows = stmt
        .query_map([], |r| {
            Ok(Source {
                id: r.get(0)?,
                path: r.get(1)?,
                enabled: r.get::<_, i64>(2)? != 0,
                created_at: r.get(3)?,
                include_subfolders: r.get(4)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
fn add_source(
    path: String,
    include_subfolders: Option<bool>,
    db: State<'_, Database>,
) -> Result<(), String> {
    let trimmed = path.trim();
    if trimmed.is_empty() || trimmed.len() > 4096 {
        return Err("Provide a valid folder path".into());
    }
    let folder = std::path::Path::new(trimmed);
    if !folder.is_dir() {
        return Err("Folder does not exist or is currently unavailable".into());
    }
    let normalized = fs::canonicalize(folder)
        .map_err(db_err)?
        .to_string_lossy()
        .to_string();
    let conn = db.0.lock().map_err(db_err)?;
    conn.execute(
        "INSERT OR IGNORE INTO sources(path,include_subfolders) VALUES(?1,?2)",
        params![normalized, include_subfolders.unwrap_or(true)],
    )
    .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
fn set_source_recursion(
    id: i64,
    include_subfolders: bool,
    db: State<'_, Database>,
) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    let active:bool=c.query_row("SELECT EXISTS(SELECT 1 FROM scan_jobs WHERE source_id=?1 AND status IN ('running','cancelling'))",[id],|r|r.get(0)).map_err(db_err)?;
    if active {
        return Err("Finish or cancel the scan before changing folder scope".into());
    }
    if c.execute(
        "UPDATE sources SET include_subfolders=?1 WHERE id=?2",
        params![include_subfolders, id],
    )
    .map_err(db_err)?
        == 0
    {
        return Err("Source not found".into());
    }
    Ok(())
}
fn remove_source_inner(conn: &mut Connection, id: i64) -> Result<(), String> {
    let tx = conn.transaction().map_err(db_err)?;
    let active: i64 = tx
        .query_row(
            "SELECT count(*) FROM scan_jobs WHERE source_id=?1 AND status IN ('running','cancelling')",
            [id],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    if active > 0 {
        return Err("Cancel the active scan before removing this source".into());
    }
    tx.execute(
        "DELETE FROM scan_work_items WHERE job_id IN (SELECT id FROM scan_jobs WHERE source_id=?1)",
        [id],
    )
    .map_err(db_err)?;
    tx.execute(
        "DELETE FROM scheduled_scan_work WHERE job_id IN (SELECT id FROM scan_jobs WHERE source_id=?1)",
        [id],
    )
    .map_err(db_err)?;
    tx.execute("DELETE FROM sources WHERE id=?1", params![id])
        .map_err(db_err)?;
    tx.commit().map_err(db_err)
}

#[tauri::command]
fn remove_source(id: i64, db: State<'_, Database>) -> Result<(), String> {
    let mut conn = db.0.lock().map_err(db_err)?;
    remove_source_inner(&mut conn, id)
}
#[tauri::command]
fn get_settings(db: State<'_, Database>) -> Result<Settings, String> {
    let conn = db.0.lock().map_err(db_err)?;
    let theme: String = conn
        .query_row(
            "SELECT value FROM app_settings WHERE key='theme'",
            [],
            |r| r.get(0),
        )
        .unwrap_or_else(|_| "dark".into());
    Ok(Settings {
        theme,
        thumbnail_cache_mb: cache::cache_limit(&conn) as u32,
    })
}
#[tauri::command]
fn set_theme(theme: String, db: State<'_, Database>) -> Result<(), String> {
    if theme != "dark" && theme != "light" {
        return Err("Unsupported theme".into());
    }
    let conn = db.0.lock().map_err(db_err)?;
    conn.execute("INSERT INTO app_settings(key,value) VALUES('theme',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",params![theme]).map_err(db_err)?;
    Ok(())
}
#[tauri::command]
fn app_information(app: tauri::AppHandle) -> Result<(String, String), String> {
    Ok((
        app.package_info().version.to_string(),
        app.path()
            .app_data_dir()
            .map_err(db_err)?
            .to_string_lossy()
            .into_owned(),
    ))
}
pub fn run() {
    let builder = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, args, _| {
            if args.iter().any(|a| a == "--background") {
                return;
            }
            if let Some(w) = app.get_webview_window("main") {
                let _ = w.unminimize();
                let _ = w.show();
                let _ = w.set_focus();
            }
        }))
        .plugin(tauri_plugin_dialog::init())
        .plugin(
            tauri_plugin_autostart::Builder::new()
                .args(["--background"])
                .build(),
        );
    let builder = if matches!(option_env!("MODELVAULT_UPDATES_ENABLED"), Some("1")) {
        builder.plugin(tauri_plugin_updater::Builder::new().build())
    } else {
        builder
    };
    builder
        .setup(|app| {
            let path = app
                .path()
                .app_data_dir()
                .map_err(|e| e.to_string())?
                .join("modelvault.db");
            let restore_event =
                portability::apply_pending(&path).map_err(|e| format!("Restore failed: {e}"))?;
            let conn =
                initialize_db(&path).map_err(|e| format!("Database initialization failed: {e}"))?;
            app.manage(Database(Mutex::new(conn)));
            app.manage(duplicates::HashState::default());
            app.manage(archive_catalog::ArchiveIndexState::default());
            app.manage(archive_duplicates::ArchiveDuplicateHashState::default());
            scheduler::log(&app.state::<Database>(), "info", "ModelVault started");
            if let Some(message) = restore_event {
                scheduler::log(&app.state::<Database>(), "info", &message);
            }
            background::setup(app.handle())?;
            background::apply_startup_visibility(app.handle());
            scheduler::start(app.handle().clone());
            monitor::start(app.handle().clone());
            Ok(())
        })
        .on_window_event(background::window_event)
        .invoke_handler(tauri::generate_handler![
            studio::studio_status,
            studio::studio_style_profiles,
            studio::studio_templates,
            studio::studio_recipes,
            studio::studio_schedules,
            studio::studio_generate,
            studio::studio_generate_photo_bust,
            studio::studio_generate_text,
            studio::studio_process_image,
            studio::studio_inpaint,
            studio::studio_transform_image,
            studio::studio_read_svg,
            studio::studio_preview_svg,
            studio::studio_extrude_svg,
            studio::studio_raster_vectorize,
            studio::studio_raster_stencil,
            studio::studio_submit_batch,
            studio::studio_create_print,
            studio::studio_job_action,
            studio::studio_export,
            studio::studio_lineage,
            studio::studio_submit,
            studio::studio_submit_svg_workflow,
            studio::studio_rerun_workflow_step,
            monitor::folder_monitoring,
            monitor::set_folder_monitoring,
            background::startup_settings,
            background::set_startup,
            background::background_paused,
            background::set_background_paused,
            background::close_to_tray,
            background::set_close_to_tray,
            updates::check_update,
            updates::install_update,
            app_information,
            list_sources,
            add_source,
            set_source_recursion,
            remove_source,
            get_settings,
            set_theme,
            relocation::consolidate_metadata,
            relocation::reconnect_operations,
            relocation::undo_reconnect,
            relocation::relocation_matches,
            relocation::reconnect_relocation,
            relocation::relocation_history,
            relocation::fingerprinting_enabled,
            relocation::set_fingerprinting,
            scanner::start_scan,
            scanner::resume_scan,
            scanner::cancel_scan,
            scanner::set_scan_paused,
            scanner::scan_jobs,
            scanner::library_page,
            preview::model_bytes,
            preview::model_companion,
            model_sets::list_model_sets,
            model_sets::save_model_set,
            model_sets::delete_model_set,
            model_sets::add_set_items,
            model_sets::set_items,
            model_sets::update_set_item,
            organization::folder_children,
            organization::search_library,
            organization::organization_options,
            organization::asset_metadata,
            organization::set_favorite,
            organization::save_metadata,
            organization::create_group,
            organization::delete_group,
            organization::save_search,
            archive_duplicates::hash_archive_members,
            archive_duplicates::cancel_archive_member_hashes,
            archive_duplicates::archive_duplicate_matches,
            archive_duplicates::compare_model_folders,
            geometry_analysis::geometry_candidates,
            geometry_analysis::record_geometry_failure,
            geometry_analysis::geometry_failures,
            geometry_analysis::retry_geometry_failures,
            geometry_analysis::geometry_progress,
            geometry_analysis::geometry_bytes,
            geometry_analysis::save_geometry,
            geometry_analysis::geometry_matches,
            geometry_analysis::geometry_references,
            geometry_analysis::geometry_similar,
            file_operations::preview_file_organization,
            file_operations::copy::prepare_file_copies,
            file_operations::copy::execute_file_copies,
            file_operations::copy::file_copy_journal,
            file_operations::copy::review_file_copy,
            file_operations::copy::undo_file_copy,
            file_operations::copy::cancel_file_copies,
            duplicates::hash_duplicates,
            duplicates::cancel_hash,
            duplicates::duplicate_groups,
            duplicates::duplicate_review_details,
            duplicate_review::review_decision,
            duplicate_review::set_review_decision,
            duplicate_review::copy_duplicate_metadata,
            duplicate_review::undo_duplicate_metadata,
            duplicate_review::duplicate_metadata_history,
            archives::archive_stl_bytes,
            archives::archive_companions,
            archives::inspect_archive,
            archives::extract_archive_entry,
            archives::cancel_archive_extraction,
            archives::export_archive_models,
            archives::launch_archive_model,
            archive_catalog::cached_archive_members,
            archive_catalog::index_archive,
            archive_catalog::cancel_archive_index,
            archive_catalog::search_archive_members,
            archive_catalog::clear_extracted,
            printing::printing_workspace,
            printing::save_printer,
            printing::save_spool,
            printing::remove_print_profile,
            printing::create_print,
            printing::update_print,
            printing::launch_slicer,
            printing::get_print_settings,
            printing::save_print_settings,
            print_details::print_history_page,
            print_details::set_print_estimates,
            print_details::reconcile_print,
            print_details::set_low_stock,
            print_details::low_stock_spools,
            print_details::discover_slicers,
            power::model_extras,
            power::add_companion,
            power::remove_companion,
            power::rename_companion_label,
            power::link_version,
            power::unlink_version,
            power::set_custom_thumbnail,
            power::custom_thumbnail,
            power::clear_custom_thumbnail,
            power::batch_metadata,
            power::library_statistics,
            power::backup_catalog,
            power::export_metadata,
            portability::export_portable,
            portability::import_portable,
            portability::restore_catalog,
            portability::companion_bytes,
            portability::find_versions,
            local_ai::ai_suggest,
            local_ai::apply_ai_suggestion,
            local_ai::semantic_search,
            local_ai::build_semantic_index,
            local_ai::cancel_semantic_index,
            local_ai::semantic_index_progress,
            portability::cancel_restore,
            portability::batch_text,
            portability::catalog_counts,
            thumbnail_jobs::archive_thumbnail_candidates,
            thumbnail_jobs::thumbnail_candidates,
            thumbnail_jobs::record_thumbnail_result,
            thumbnail_jobs::thumbnail_failures,
            thumbnail_jobs::retry_thumbnails,
            cache::optimize_thumbnail_batch,
            cache::cache_storage_details,
            cache::compact_catalog,
            cache::cached_thumbnail,
            cache::cache_thumbnail,
            cache::clear_thumbnail_cache,
            cache::thumbnail_cache_stats,
            cache::set_thumbnail_cache_limit,
            cache::catalog_health,
            auto_backup::set_backup_retention,
            auto_backup::scheduled_backup_history,
            auto_backup::create_scheduled_backup,
            auto_backup::set_backup_exclude_thumbnails,
            auto_backup::auto_backup_settings,
            auto_backup::set_auto_backup,
            scheduler::background_activity,
            scheduler::scan_schedule,
            scheduler::list_scan_schedules,
            scheduler::diagnostic_events,
            scheduler::scan_error_details
        ])
        .run(tauri::generate_context!())
        .expect("ModelVault failed to start");
}

#[cfg(test)]
mod hardening_tests {
    use super::*;
    #[test]
    fn upgrades_every_schema_preserving_catalog_relationships() {
        let migrations = [
            include_str!("../migrations/001_initial.sql"),
            include_str!("../migrations/002_scan.sql"),
            include_str!("../migrations/003_organization.sql"),
            include_str!("../migrations/004_archives.sql"),
            include_str!("../migrations/005_printing.sql"),
            include_str!("../migrations/006_print_details.sql"),
            include_str!("../migrations/007_power.sql"),
            include_str!("../migrations/008_embeddings.sql"),
            include_str!("../migrations/009_hardening.sql"),
            include_str!("../migrations/010_cache.sql"),
            include_str!("../migrations/011_scheduler.sql"),
            include_str!("../migrations/012_archive_state.sql"),
            include_str!("../migrations/013_source_recursion.sql"),
            include_str!("../migrations/014_thumbnail_members.sql"),
            include_str!("../migrations/015_thumbnail_jobs.sql"),
            include_str!("../migrations/016_relocation_history.sql"),
            include_str!("../migrations/017_model_sets.sql"),
            include_str!("../migrations/018_reconnect_undo.sql"),
            include_str!("../migrations/019_geometry_fingerprints.sql"),
            include_str!("../migrations/020_archive_hashes.sql"),
            include_str!("../migrations/021_duplicate_review.sql"),
            include_str!("../migrations/022_geometry_content_hash.sql"),
            include_str!("../migrations/023_archive_content_hash.sql"),
            include_str!("../migrations/024_copy_journal.sql"),
            include_str!("../migrations/025_studio_provenance.sql"),
            include_str!("../migrations/026_scheduled_scan_retries.sql"),
            include_str!("../migrations/027_thumbnail_revisions.sql"),
            include_str!("../migrations/028_copy_undo_recovery.sql"),
            include_str!("../migrations/029_resumable_scan_work.sql"),
            include_str!("../migrations/030_scheduled_scan_resume.sql"),
        ];
        let root = std::env::temp_dir().join(format!(
            "modelvault-migration-matrix-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap()
        ));
        fs::create_dir(&root).unwrap();
        let builder = Connection::open(root.join("builder.db")).unwrap();
        builder.execute_batch("PRAGMA foreign_keys=ON;").unwrap();
        for (index, migration) in migrations.iter().enumerate() {
            let version = index + 1;
            builder.execute_batch(migration).unwrap();
            builder
                .execute(
                    "INSERT OR IGNORE INTO schema_migrations(version) VALUES(?1)",
                    [version as i64],
                )
                .unwrap();
            builder
                .execute_batch(&format!("PRAGMA user_version={version};"))
                .unwrap();
            if version == 1 {
                builder
                    .execute_batch(
                        "INSERT INTO assets(id,display_name) VALUES(1,'Existing model');
                     INSERT INTO tags(id,name) VALUES(1,'Existing tag');
                     INSERT INTO asset_tags VALUES(1,1);
                     INSERT INTO collections(id,name) VALUES(1,'Existing collection');
                     INSERT INTO collection_items VALUES(1,1);",
                    )
                    .unwrap();
            }
            if version == 26 {
                builder
                    .execute_batch(
                        "INSERT INTO sources(id,path) VALUES(1,'scheduled-source');
                         INSERT INTO scan_jobs(id,source_id,status) VALUES(100,1,'running');
                         INSERT INTO scheduled_scan_jobs(job_id) VALUES(100);",
                    )
                    .unwrap();
            }
            let path = root.join(format!("v{version}.db"));
            builder
                .execute("VACUUM INTO ?1", [path.to_string_lossy().as_ref()])
                .unwrap();
            let upgraded = initialize_db(&path).unwrap();
            let result: (i64, String, i64, i64) = upgraded
                .query_row(
                    "SELECT (SELECT user_version FROM pragma_user_version),display_name,
                 (SELECT count(*) FROM asset_tags WHERE asset_id=1),
                 (SELECT count(*) FROM collection_items WHERE asset_id=1) FROM assets WHERE id=1",
                    [],
                    |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
                )
                .unwrap();
            assert_eq!(
                result,
                (30, "Existing model".into(), 1, 1),
                "schema {version}"
            );
            let scheduled_origin: i64 = upgraded
                .query_row(
                    "SELECT count(*) FROM scheduled_scan_work WHERE job_id=100",
                    [],
                    |r| r.get(0),
                )
                .unwrap();
            assert_eq!(
                scheduled_origin,
                if version >= 26 { 1 } else { 0 },
                "scheduled job migration backfill from schema {version}"
            );
        }
        drop(builder);
        fs::remove_dir_all(root).unwrap();
    }
    #[test]
    fn migrations_and_reopen() {
        let dir = std::env::temp_dir().join(format!(
            "modelvault-test-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        let path = dir.join("catalog.db");
        let c = initialize_db(&path).unwrap();
        assert_eq!(
            c.query_row("PRAGMA user_version", [], |r| r.get::<_, i64>(0))
                .unwrap(),
            30
        );
        c.execute("INSERT INTO assets(display_name) VALUES('test model')", [])
            .unwrap();
        drop(c);
        let c = initialize_db(&path).unwrap();
        assert_eq!(
            c.query_row("SELECT count(*) FROM assets", [], |r| r.get::<_, i64>(0))
                .unwrap(),
            1
        );
        assert_eq!(
            c.query_row("PRAGMA quick_check", [], |r| r.get::<_, String>(0))
                .unwrap(),
            "ok"
        );
        drop(c);
        std::fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn removing_source_clears_unresumable_work_but_preserves_catalog_history() {
        let dir = std::env::temp_dir().join(format!(
            "modelvault-remove-source-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        let path = dir.join("catalog.db");
        let mut c = initialize_db(&path).unwrap();
        c.execute_batch(
            "INSERT INTO sources(id,path) VALUES(1,'fixture/source-one'),(2,'fixture/source-two');
             INSERT INTO assets(id,display_name) VALUES(1,'preserved model');
             INSERT INTO file_locations(asset_id,source_id,path,available) VALUES(1,1,'fixture/source-one/model.stl',1);
             INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'partial'),(2,2,'partial');
             INSERT INTO scan_errors(job_id,path,message) VALUES(1,'model.stl','kept history'),(2,'other.stl','other history');
             INSERT INTO scan_work_items(job_id,path,kind,status) VALUES
               (1,'fixture/source-one/pending.stl','file','pending'),
               (2,'fixture/source-two/pending.stl','file','pending');
             INSERT INTO scheduled_scan_work(job_id) VALUES(1),(2);
             INSERT INTO scheduled_scan_jobs(job_id) VALUES(1),(2);
             INSERT INTO scan_schedules(source_id,interval_minutes,next_at) VALUES(1,15,1),(2,15,1);",
        )
        .unwrap();

        remove_source_inner(&mut c, 1).unwrap();

        assert_eq!(
            c.query_row("SELECT count(*) FROM sources WHERE id=1", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            0
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM sources WHERE id=2", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            1,
            "removing one source leaves other sources intact"
        );
        assert_eq!(
            c.query_row("SELECT source_id FROM scan_jobs WHERE id=1", [], |r| r
                .get::<_, Option<
                i64,
            >>(
                0
            ))
            .unwrap(),
            None,
            "the scan history remains after the source is detached"
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM scan_errors WHERE job_id=1", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            1,
            "diagnostics remain available for review"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_work_items WHERE job_id=1",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            0,
            "work for a removed source cannot remain as a dead recovery queue"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scheduled_scan_work WHERE job_id=1",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            0,
            "the removed source's automatic resume marker is cleared"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scheduled_scan_jobs WHERE job_id=1",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            1,
            "the historical scheduled-job marker remains"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_schedules WHERE source_id=1",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            0,
            "the source's schedule is removed"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM file_locations WHERE asset_id=1 AND path='fixture/source-one/model.stl'",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            1,
            "indexed model locations and their paths remain untouched"
        );

        c.execute("UPDATE scan_jobs SET status='running' WHERE id=2", [])
            .unwrap();
        assert!(remove_source_inner(&mut c, 2).is_err());
        assert_eq!(
            c.query_row("SELECT count(*) FROM sources WHERE id=2", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            1,
            "active scans block source removal"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM scan_work_items WHERE job_id=2",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            1,
            "a rejected removal rolls back queue cleanup"
        );
        drop(c);
        std::fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn thumbnail_upgrade_preserves_cache() {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch(include_str!("../migrations/001_initial.sql"))
            .unwrap();
        c.execute_batch(include_str!("../migrations/010_cache.sql"))
            .unwrap();
        c.execute_batch("INSERT INTO assets(id,display_name) VALUES(1,'archive'); INSERT INTO generated_thumbnails VALUES(1,'old','image',1);").unwrap();
        c.execute_batch(include_str!("../migrations/014_thumbnail_members.sql"))
            .unwrap();
        c.execute(
            "INSERT INTO generated_thumbnails VALUES(1,'member','image2',2)",
            [],
        )
        .unwrap();
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM generated_thumbnails WHERE asset_id=1",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            2
        );
        assert_eq!(
            c.query_row(
                "SELECT data FROM generated_thumbnails WHERE cache_key='old'",
                [],
                |r| r.get::<_, String>(0)
            )
            .unwrap(),
            "image"
        );
    }
    #[test]
    fn upgrade_v18_preserves_catalog_and_creates_duplicate_tables() {
        let dir = std::env::temp_dir().join(format!(
            "modelvault-upgrade-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        let path = dir.join("catalog.db");
        let c = initialize_db(&path).unwrap();
        c.execute_batch("INSERT INTO assets(id,display_name,favorite,notes) VALUES(1,'existing model',1,'keep notes'); INSERT INTO collections(id,name) VALUES(1,'Existing collection'); INSERT INTO collection_items(collection_id,asset_id) VALUES(1,1); INSERT INTO model_sets(id,name) VALUES(1,'Existing project'); INSERT INTO model_set_items(set_id,asset_id,quantity) VALUES(1,1,3); DROP INDEX idx_scan_jobs_scheduled_resume; DROP TABLE scheduled_scan_work; DROP TABLE scheduled_scan_jobs; DROP TABLE duplicate_metadata_operations; DROP TABLE duplicate_review_decisions; DROP TABLE archive_member_hashes; DROP TABLE geometry_analysis_failures; DROP TABLE geometry_fingerprints; DROP TABLE scan_schedules; ALTER TABLE file_locations DROP COLUMN thumbnail_revision; CREATE TABLE scan_schedules(source_id INTEGER PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,interval_minutes INTEGER NOT NULL CHECK(interval_minutes BETWEEN 15 AND 10080),next_at INTEGER NOT NULL); DELETE FROM schema_migrations WHERE version>18; PRAGMA user_version=18;").unwrap();
        c.execute_batch("DROP TABLE studio_derivations; DROP TABLE studio_runs; DROP TABLE file_copy_items; DROP TABLE file_copy_plans; DROP TABLE archive_index_state; DROP TABLE scan_work_items;").unwrap();
        c.execute_batch(include_str!("../migrations/012_archive_state.sql"))
            .unwrap();
        drop(c);
        let c = initialize_db(&path).unwrap();
        assert_eq!(
            c.query_row("PRAGMA user_version", [], |r| r.get::<_, i64>(0))
                .unwrap(),
            30
        );
        assert_eq!(
            c.query_row(
                "SELECT notes FROM assets WHERE id=1 AND favorite=1",
                [],
                |r| r.get::<_, String>(0)
            )
            .unwrap(),
            "keep notes"
        );
        assert_eq!(
            c.query_row(
                "SELECT count(*) FROM collection_items WHERE asset_id=1",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            1
        );
        assert_eq!(
            c.query_row(
                "SELECT quantity FROM model_set_items WHERE asset_id=1",
                [],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
            3
        );
        for table in [
            "geometry_fingerprints",
            "geometry_analysis_failures",
            "archive_member_hashes",
            "duplicate_review_decisions",
            "duplicate_metadata_operations",
        ] {
            assert_eq!(
                c.query_row(&format!("SELECT count(*) FROM {table}"), [], |r| r
                    .get::<_, i64>(0))
                    .unwrap(),
                0
            );
        }
        assert!(std::fs::read_dir(&dir).unwrap().any(|e| e
            .unwrap()
            .file_name()
            .to_string_lossy()
            .starts_with("pre-migration-v18-")));
        drop(c);
        std::fs::remove_dir_all(dir).unwrap();
    }
    #[test]
    fn startup_interruption_releases_scans_and_requeues_schedules() {
        let dir = std::env::temp_dir().join(format!(
            "modelvault-scan-recovery-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join("catalog.db");
        {
            let c = initialize_db(&path).unwrap();
            c.execute_batch(
                "INSERT INTO sources(id,path) VALUES(1,'offline-source-a'),(2,'offline-source-b'),(3,'manual-source');
                 INSERT INTO assets(id,display_name) VALUES(1,'Previously indexed model');
                 INSERT INTO file_locations(asset_id,source_id,path,size_bytes,modified_at,format,available)
                   VALUES(1,1,'offline-source-a/model.stl',4,'unchanged','stl',1);
                 INSERT INTO scan_jobs(id,source_id,status) VALUES(1,1,'running'),(2,2,'cancelling'),(3,3,'running');
                 INSERT INTO scan_schedules(source_id,interval_minutes,next_at)
                   VALUES(1,15,unixepoch()+3600),(2,30,unixepoch()+3600),(3,45,unixepoch()+3600);
                 INSERT INTO scheduled_scan_jobs(job_id) VALUES(1),(2);
                 INSERT INTO scheduled_scan_work(job_id) VALUES(1),(2);
                 INSERT INTO scan_work_items(job_id,path,kind,status)
                   VALUES(1,'offline-source-a','directory','pending'),
                         (2,'offline-source-b','directory','pending');",
            )
            .unwrap();
        }

        let c = initialize_db(&path).unwrap();
        let statuses: Vec<(String, Option<String>)> = c
            .prepare("SELECT status,finished_at FROM scan_jobs ORDER BY id")
            .unwrap()
            .query_map([], |row| Ok((row.get(0)?, row.get(1)?)))
            .unwrap()
            .collect::<Result<_, _>>()
            .unwrap();
        assert_eq!(statuses.len(), 3);
        assert!(statuses
            .iter()
            .all(|(status, finished)| status == "interrupted" && finished.is_some()));
        let retry_schedules: i64 = c
            .query_row(
                "SELECT count(*) FROM scan_schedules WHERE retry_attempt=1 AND next_at BETWEEN unixepoch()+29 AND unixepoch()+31",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(
            retry_schedules, 2,
            "manual interrupted scans do not consume scheduled retries"
        );
        assert_eq!(
            crate::scheduler::resumable_scheduled_scan(&c, 1).unwrap(),
            Some(1),
            "the next scheduled attempt can find the saved interrupted work"
        );
        assert_eq!(
            crate::scheduler::resumable_scheduled_scan(&c, 3).unwrap(),
            None,
            "manual interrupted scans are not automatically resumed by schedules"
        );
        let active_scans: i64 = c
            .query_row(
                "SELECT count(*) FROM scan_jobs WHERE status IN ('running','cancelling')",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(active_scans, 0);
        let preserved_locations: i64 = c
            .query_row(
                "SELECT count(*) FROM file_locations WHERE asset_id=1 AND available=1",
                [],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(preserved_locations, 1);
        drop(c);
        std::fs::remove_dir_all(dir).unwrap();
    }
    #[test]
    fn rejects_future_schema() {
        let dir = std::env::temp_dir().join(format!(
            "modelvault-future-{}-{}",
            std::process::id(),
            chrono::Utc::now().timestamp_nanos_opt().unwrap_or_default()
        ));
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join("catalog.db");
        let c = Connection::open(&path).unwrap();
        c.execute_batch("PRAGMA user_version=999").unwrap();
        drop(c);
        assert!(initialize_db(&path).is_err());
        std::fs::remove_dir_all(dir).unwrap();
    }
}
