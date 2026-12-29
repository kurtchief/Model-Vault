use super::{db_err, Database};
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};
use tauri::State;
#[derive(Serialize, Deserialize)]
pub struct Printer {
    id: Option<i64>,
    name: String,
    x: f64,
    y: f64,
    z: f64,
    slicer: String,
    notes: String,
}
#[derive(Serialize, Deserialize)]
pub struct Spool {
    id: Option<i64>,
    name: String,
    material: String,
    color: String,
    remaining: f64,
    cost_per_kg: f64,
}
#[derive(Serialize)]
pub struct Print {
    id: i64,
    model_name: String,
    printer_name: String,
    filament_name: String,
    status: String,
    grams: f64,
    minutes: f64,
    cost: f64,
    notes: String,
    created_at: String,
}
#[derive(Serialize)]
pub struct Workspace {
    printers: Vec<Printer>,
    spools: Vec<Spool>,
    history: Vec<Print>,
    total: i64,
    completed: i64,
    grams: f64,
    minutes: f64,
    cost: f64,
}
fn number(n: f64, max: f64) -> bool {
    n.is_finite() && n >= 0.0 && n <= max
}
fn name(s: &str) -> bool {
    !s.trim().is_empty() && s.len() <= 200
}
#[tauri::command]
pub fn printing_workspace(db: State<'_, Database>) -> Result<Workspace, String> {
    let c = db.0.lock().map_err(db_err)?;
    let printers = {
        let mut s = c
            .prepare("SELECT id,name,x,y,z,slicer,notes FROM printers ORDER BY name")
            .map_err(db_err)?;
        let rows = s
            .query_map([], |r| {
                Ok(Printer {
                    id: r.get(0)?,
                    name: r.get(1)?,
                    x: r.get(2)?,
                    y: r.get(3)?,
                    z: r.get(4)?,
                    slicer: r.get(5)?,
                    notes: r.get(6)?,
                })
            })
            .map_err(db_err)?;
        rows.collect::<Result<Vec<_>, _>>().map_err(db_err)?
    };
    let spools = {
        let mut s = c
            .prepare(
                "SELECT id,name,material,color,remaining,cost_per_kg FROM filament ORDER BY name",
            )
            .map_err(db_err)?;
        let rows = s
            .query_map([], |r| {
                Ok(Spool {
                    id: r.get(0)?,
                    name: r.get(1)?,
                    material: r.get(2)?,
                    color: r.get(3)?,
                    remaining: r.get(4)?,
                    cost_per_kg: r.get(5)?,
                })
            })
            .map_err(db_err)?;
        rows.collect::<Result<Vec<_>, _>>().map_err(db_err)?
    };
    let history = {
        let mut s=c.prepare("SELECT id,model_name,printer_name,filament_name,status,grams,minutes,cost,notes,created_at FROM print_history ORDER BY id DESC LIMIT 200").map_err(db_err)?;
        let rows = s
            .query_map([], |r| {
                Ok(Print {
                    id: r.get(0)?,
                    model_name: r.get(1)?,
                    printer_name: r.get(2)?,
                    filament_name: r.get(3)?,
                    status: r.get(4)?,
                    grams: r.get(5)?,
                    minutes: r.get(6)?,
                    cost: r.get(7)?,
                    notes: r.get(8)?,
                    created_at: r.get(9)?,
                })
            })
            .map_err(db_err)?;
        rows.collect::<Result<Vec<_>, _>>().map_err(db_err)?
    };
    let (total,completed,grams,minutes,cost)=c.query_row("SELECT count(*),coalesce(sum(status='completed'),0),coalesce(sum(grams),0),coalesce(sum(minutes),0),coalesce(sum(cost),0) FROM print_history",[],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?,r.get(4)?))).map_err(db_err)?;
    Ok(Workspace {
        printers,
        spools,
        history,
        total,
        completed,
        grams,
        minutes,
        cost,
    })
}
#[tauri::command]
pub fn save_printer(printer: Printer, db: State<'_, Database>) -> Result<(), String> {
    let p = printer;
    if !name(&p.name)
        || ![p.x, p.y, p.z]
            .iter()
            .all(|n| number(*n, 100000.0) && *n > 0.0)
        || p.notes.len() > 16000
        || p.slicer.len() > 4096
    {
        return Err("Invalid printer profile".into());
    }
    let c = db.0.lock().map_err(db_err)?;
    if let Some(id) = p.id {
        c.execute(
            "UPDATE printers SET name=?1,x=?2,y=?3,z=?4,slicer=?5,notes=?6 WHERE id=?7",
            params![p.name, p.x, p.y, p.z, p.slicer, p.notes, id],
        )
    } else {
        c.execute(
            "INSERT INTO printers(name,x,y,z,slicer,notes) VALUES(?1,?2,?3,?4,?5,?6)",
            params![p.name, p.x, p.y, p.z, p.slicer, p.notes],
        )
    }
    .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn save_spool(spool: Spool, db: State<'_, Database>) -> Result<(), String> {
    let p = spool;
    if !name(&p.name)
        || !name(&p.material)
        || p.color.len() > 200
        || !number(p.remaining, 1000000.0)
        || !number(p.cost_per_kg, 1000000.0)
    {
        return Err("Invalid filament".into());
    }
    let c = db.0.lock().map_err(db_err)?;
    if let Some(id)=p.id{c.execute("UPDATE filament SET name=?1,material=?2,color=?3,remaining=?4,cost_per_kg=?5 WHERE id=?6",params![p.name,p.material,p.color,p.remaining,p.cost_per_kg,id])}else{c.execute("INSERT INTO filament(name,material,color,remaining,cost_per_kg) VALUES(?1,?2,?3,?4,?5)",params![p.name,p.material,p.color,p.remaining,p.cost_per_kg])}.map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn remove_print_profile(kind: String, id: i64, db: State<'_, Database>) -> Result<(), String> {
    let sql = match kind.as_str() {
        "printer" => "DELETE FROM printers WHERE id=?1",
        "spool" => "DELETE FROM filament WHERE id=?1",
        _ => return Err("Unknown profile".into()),
    };
    db.0.lock()
        .map_err(db_err)?
        .execute(sql, [id])
        .map_err(db_err)?;
    Ok(())
}
#[derive(Deserialize)]
pub struct NewPrint {
    asset_id: i64,
    printer_id: i64,
    filament_id: Option<i64>,
    notes: String,
}
#[tauri::command]
pub fn create_print(job: NewPrint, db: State<'_, Database>) -> Result<i64, String> {
    if job.notes.len() > 16000 {
        return Err("Notes too long".into());
    }
    let c = db.0.lock().map_err(db_err)?;
    let model: String = c
        .query_row(
            "SELECT display_name FROM assets WHERE id=?1",
            [job.asset_id],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    let printer: String = c
        .query_row(
            "SELECT name FROM printers WHERE id=?1",
            [job.printer_id],
            |r| r.get(0),
        )
        .map_err(db_err)?;
    let spool = if let Some(id) = job.filament_id {
        c.query_row("SELECT name FROM filament WHERE id=?1", [id], |r| {
            r.get::<_, String>(0)
        })
        .map_err(db_err)?
    } else {
        String::new()
    };
    c.execute("INSERT INTO print_history(asset_id,model_name,printer_id,printer_name,filament_id,filament_name,status,notes) VALUES(?1,?2,?3,?4,?5,?6,'planned',?7)",params![job.asset_id,model,job.printer_id,printer,job.filament_id,spool,job.notes]).map_err(db_err)?;
    Ok(c.last_insert_rowid())
}
fn finish(
    c: &mut Connection,
    id: i64,
    status: &str,
    grams: f64,
    minutes: f64,
    notes: &str,
) -> Result<(), String> {
    if !matches!(status, "printing" | "completed" | "failed" | "cancelled")
        || !number(grams, 1000000.0)
        || !number(minutes, 10000000.0)
        || notes.len() > 16000
    {
        return Err("Invalid print update".into());
    }
    let tx = c.transaction().map_err(db_err)?;
    let (old, spool): (String, Option<i64>) = tx
        .query_row(
            "SELECT status,filament_id FROM print_history WHERE id=?1",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )
        .map_err(db_err)?;
    if !matches!(old.as_str(), "planned" | "printing") {
        return Err("Print already finalized".into());
    }
    let mut cost = 0.0;
    if status == "printing" {
        if grams != 0.0 || minutes != 0.0 {
            return Err("Enter actual usage only when finalizing".into());
        }
    } else if let Some(spool) = spool {
        let rate: f64 = tx
            .query_row(
                "SELECT cost_per_kg FROM filament WHERE id=?1",
                [spool],
                |r| r.get(0),
            )
            .map_err(db_err)?;
        if tx
            .execute(
                "UPDATE filament SET remaining=remaining-?1 WHERE id=?2 AND remaining>=?1",
                params![grams, spool],
            )
            .map_err(db_err)?
            != 1
        {
            return Err("Insufficient recorded filament; adjust inventory first".into());
        }
        cost = grams * rate / 1000.0;
    }
    if status != "printing" {
        if let Some(spool) = spool {
            let (name, rate): (String, f64) = tx
                .query_row(
                    "SELECT name,cost_per_kg FROM filament WHERE id=?1",
                    [spool],
                    |r| Ok((r.get(0)?, r.get(1)?)),
                )
                .map_err(db_err)?;
            tx.execute(
                "INSERT INTO print_materials VALUES(?1,?2,?3,?4,?5)",
                params![id, spool, name, grams, rate],
            )
            .map_err(db_err)?;
        }
    }
    tx.execute(
        "UPDATE print_history SET status=?1,grams=?2,minutes=?3,cost=?4,notes=?5 WHERE id=?6",
        params![status, grams, minutes, cost, notes, id],
    )
    .map_err(db_err)?;
    tx.commit().map_err(db_err)
}
#[tauri::command]
pub fn update_print(
    id: i64,
    status: String,
    grams: f64,
    minutes: f64,
    notes: String,
    db: State<'_, Database>,
) -> Result<(), String> {
    let mut c = db.0.lock().map_err(db_err)?;
    finish(&mut c, id, &status, grams, minutes, &notes)
}
#[tauri::command]
pub fn launch_slicer(
    asset_id: i64,
    printer_id: i64,
    db: State<'_, Database>,
) -> Result<(), String> {
    let (exe, path): (String, String) = {
        let c = db.0.lock().map_err(db_err)?;
        let exe = c
            .query_row(
                "SELECT slicer FROM printers WHERE id=?1",
                [printer_id],
                |r| r.get(0),
            )
            .map_err(db_err)?;
        let path=c.query_row("SELECT path FROM file_locations WHERE asset_id=?1 AND available=1 AND source_id IS NOT NULL AND format IN ('stl','obj','3mf','amf','step','stp') LIMIT 1",[asset_id],|r|r.get(0)).map_err(db_err)?;
        (exe, path)
    };
    let mut command = slicer_command(std::path::Path::new(&exe), std::path::Path::new(&path))?;
    command.spawn().map_err(db_err)?;
    Ok(())
}
fn slicer_command(
    executable: &std::path::Path,
    model: &std::path::Path,
) -> Result<std::process::Command, String> {
    if !executable.is_absolute()
        || !executable.is_file()
        || !executable
            .extension()
            .and_then(|s| s.to_str())
            .is_some_and(|s| s.eq_ignore_ascii_case("exe"))
    {
        return Err("Configure an absolute slicer executable path".into());
    }
    if !model.is_file() {
        return Err("Model file unavailable".into());
    }
    let mut command = std::process::Command::new(executable);
    command.arg(model);
    Ok(command)
}
#[derive(Serialize, Deserialize)]
pub struct PrintSettings {
    layer_height: f64,
    infill: f64,
    nozzle_temp: f64,
    bed_temp: f64,
    supports: bool,
    notes: String,
}
#[tauri::command]
pub fn get_print_settings(asset_id: i64, db: State<'_, Database>) -> Result<PrintSettings, String> {
    use rusqlite::OptionalExtension;
    let c = db.0.lock().map_err(db_err)?;
    Ok(c.query_row("SELECT layer_height,infill,nozzle_temp,bed_temp,supports,notes FROM model_print_settings WHERE asset_id=?1",[asset_id],|r|Ok(PrintSettings{layer_height:r.get(0)?,infill:r.get(1)?,nozzle_temp:r.get(2)?,bed_temp:r.get(3)?,supports:r.get(4)?,notes:r.get(5)?})).optional().map_err(db_err)?.unwrap_or(PrintSettings{layer_height:0.2,infill:15.0,nozzle_temp:200.0,bed_temp:60.0,supports:false,notes:String::new()}))
}
#[tauri::command]
pub fn save_print_settings(
    asset_id: i64,
    settings: PrintSettings,
    db: State<'_, Database>,
) -> Result<(), String> {
    let s = settings;
    if !number(s.layer_height, 10.0)
        || s.layer_height <= 0.0
        || !number(s.infill, 100.0)
        || !number(s.nozzle_temp, 500.0)
        || !number(s.bed_temp, 200.0)
        || s.notes.len() > 16000
    {
        return Err("Invalid print settings".into());
    }
    db.0.lock().map_err(db_err)?.execute("INSERT INTO model_print_settings VALUES(?1,?2,?3,?4,?5,?6,?7) ON CONFLICT(asset_id) DO UPDATE SET layer_height=excluded.layer_height,infill=excluded.infill,nozzle_temp=excluded.nozzle_temp,bed_temp=excluded.bed_temp,supports=excluded.supports,notes=excluded.notes",params![asset_id,s.layer_height,s.infill,s.nozzle_temp,s.bed_temp,s.supports,s.notes]).map_err(db_err)?;
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn usage_is_atomic() {
        let mut c = Connection::open_in_memory().unwrap();
        c.execute_batch(include_str!("../migrations/001_initial.sql"))
            .unwrap();
        c.execute_batch(include_str!("../migrations/005_printing.sql"))
            .unwrap();
        c.execute_batch(include_str!("../migrations/006_print_details.sql"))
            .unwrap();
        c.execute_batch("INSERT INTO filament(id,name,material,color,remaining,cost_per_kg) VALUES(1,'PLA','PLA','red',100,20); INSERT INTO print_history(model_name,printer_name,filament_id,status) VALUES('part','printer',1,'planned');").unwrap();
        assert!(finish(&mut c, 1, "completed", 101.0, 10.0, "").is_err());
        finish(&mut c, 1, "completed", 25.0, 10.0, "").unwrap();
        assert!(finish(&mut c, 1, "completed", 25.0, 10.0, "").is_err());
        assert_eq!(
            c.query_row("SELECT remaining FROM filament", [], |r| r.get::<_, f64>(0))
                .unwrap(),
            75.0
        );
    }

    #[test]
    fn slicer_launch_passes_model_path_as_one_argument() {
        use std::time::{SystemTime, UNIX_EPOCH};

        let unique = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let directory = std::env::temp_dir().join(format!("model-vault slicer test {unique}"));
        std::fs::create_dir_all(&directory).unwrap();
        let executable = directory.join("Configured slicer & helper.exe");
        let model = directory.join("Part & calibration test.stl");
        std::fs::write(&executable, b"test executable placeholder").unwrap();
        std::fs::write(&model, b"test model placeholder").unwrap();

        let command = slicer_command(&executable, &model).unwrap();
        assert_eq!(command.get_program(), executable.as_os_str());
        let arguments = command.get_args().collect::<Vec<_>>();
        assert_eq!(arguments, vec![model.as_os_str()]);

        let invalid_executable = directory.join("not-a-slicer.txt");
        std::fs::write(&invalid_executable, b"placeholder").unwrap();
        assert!(slicer_command(&invalid_executable, &model).is_err());
        assert!(slicer_command(&executable, &directory.join("missing.stl")).is_err());
        std::fs::remove_dir_all(directory).unwrap();
    }
}
