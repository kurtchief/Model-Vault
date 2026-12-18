use super::{db_err, Database};
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};
use tauri::State;
const HISTORY_SEARCH: &str = "(?1='' OR instr(unicode_lower(coalesce(model_name,'')||' '||coalesce(printer_name,'')||' '||coalesce(notes,'')),unicode_lower(?1))>0)";
#[derive(Serialize, Deserialize, Clone)]
pub struct Usage {
    spool_id: i64,
    grams: f64,
}
#[derive(Serialize)]
pub struct Detail {
    id: i64,
    model_name: String,
    printer_name: String,
    status: String,
    grams: f64,
    minutes: f64,
    cost: f64,
    estimated_grams: f64,
    estimated_minutes: f64,
    notes: String,
    materials: Vec<Usage>,
    correctable: bool,
}
#[tauri::command]
pub fn print_history_page(
    query: String,
    status: String,
    offset: u32,
    db: State<'_, Database>,
) -> Result<Vec<Detail>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let sql=format!("SELECT id,model_name,printer_name,status,grams,minutes,cost,estimated_grams,estimated_minutes,notes FROM print_history WHERE {HISTORY_SEARCH} AND (?2='' OR status=?2) ORDER BY id DESC LIMIT 50 OFFSET ?3");
    let mut s = c.prepare(&sql).map_err(db_err)?;
    let rows = s
        .query_map(params![query, status, offset], |r| {
            Ok(Detail {
                id: r.get(0)?,
                model_name: r.get(1)?,
                printer_name: r.get(2)?,
                status: r.get(3)?,
                grams: r.get(4)?,
                minutes: r.get(5)?,
                cost: r.get(6)?,
                estimated_grams: r.get(7)?,
                estimated_minutes: r.get(8)?,
                notes: r.get(9)?,
                materials: vec![],
                correctable: true,
            })
        })
        .map_err(db_err)?;
    let mut result = rows.collect::<Result<Vec<_>, _>>().map_err(db_err)?;
    for j in &mut result {
        let mut m = c
            .prepare("SELECT spool_id,grams FROM print_materials WHERE job_id=?1")
            .map_err(db_err)?;
        let rows = m
            .query_map([j.id], |r| {
                Ok((r.get::<_, Option<i64>>(0)?, r.get::<_, f64>(1)?))
            })
            .map_err(db_err)?;
        for row in rows {
            let (id, grams) = row.map_err(db_err)?;
            if let Some(spool_id) = id {
                j.materials.push(Usage { spool_id, grams })
            } else {
                j.correctable = false
            }
        }
        if j.grams > 0.0 && j.materials.is_empty() {
            j.correctable = false
        }
    }
    Ok(result)
}

#[cfg(test)]
mod search_tests {
    use super::HISTORY_SEARCH;
    use rusqlite::Connection;

    #[test]
    fn print_history_search_matches_unicode_case() {
        let connection = Connection::open_in_memory().unwrap();
        crate::organization::register_search_functions(&connection).unwrap();
        connection
            .execute_batch(
                "CREATE TABLE print_history(model_name TEXT,printer_name TEXT,notes TEXT);
                 INSERT INTO print_history VALUES('Étagère','Принтер','Δοκιμή');",
            )
            .unwrap();
        let sql = format!("SELECT count(*) FROM print_history WHERE {HISTORY_SEARCH}");
        for query in ["étagère", "ПРИНТЕР", "δοκιμή", ""] {
            let count: i64 = connection
                .query_row(&sql, [query], |row| row.get(0))
                .unwrap();
            assert_eq!(count, 1, "{query}");
        }
        let count: i64 = connection
            .query_row(&sql, ["unrelated"], |row| row.get(0))
            .unwrap();
        assert_eq!(count, 0);
    }
}

#[cfg(test)]
mod reconciliation_tests {
    use super::{reconcile, Usage};
    use rusqlite::Connection;

    fn database() -> (Connection, i64) {
        let connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch(include_str!("../migrations/001_initial.sql"))
            .unwrap();
        connection
            .execute_batch(include_str!("../migrations/005_printing.sql"))
            .unwrap();
        connection
            .execute_batch(include_str!("../migrations/006_print_details.sql"))
            .unwrap();
        connection
            .execute_batch(
                "INSERT INTO filament(id,name,material,color,remaining,cost_per_kg) VALUES
                    (1,'PLA red','PLA','red',100,10),
                    (2,'PETG blue','PETG','blue',100,40);
                 INSERT INTO print_history(model_name,printer_name,status)
                    VALUES('Part','Printer','planned');",
            )
            .unwrap();
        (connection, 1)
    }

    #[test]
    fn correction_restores_and_reapplies_inventory_at_historical_rates() {
        let (mut connection, id) = database();
        reconcile(
            &mut connection,
            id,
            "completed",
            60.0,
            vec![
                Usage {
                    spool_id: 1,
                    grams: 30.0,
                },
                Usage {
                    spool_id: 2,
                    grams: 20.0,
                },
            ],
            "",
        )
        .unwrap();

        connection
            .execute("UPDATE filament SET cost_per_kg=99 WHERE id IN (1,2)", [])
            .unwrap();
        reconcile(
            &mut connection,
            id,
            "completed",
            55.0,
            vec![
                Usage {
                    spool_id: 1,
                    grams: 35.0,
                },
                Usage {
                    spool_id: 2,
                    grams: 15.0,
                },
            ],
            "Corrected slicer usage",
        )
        .unwrap();

        let balances: (f64, f64) = connection
            .query_row(
                "SELECT (SELECT remaining FROM filament WHERE id=1),
                        (SELECT remaining FROM filament WHERE id=2)",
                [],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!(balances, (65.0, 85.0));
        let totals: (f64, f64, String) = connection
            .query_row(
                "SELECT grams,cost,filament_name FROM print_history WHERE id=?1",
                [id],
                |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
            )
            .unwrap();
        assert_eq!(totals, (50.0, 0.95, "PLA red, PETG blue".into()));
        let rates: Vec<(i64, f64)> = connection
            .prepare("SELECT spool_id,rate FROM print_materials WHERE job_id=?1 ORDER BY spool_id")
            .unwrap()
            .query_map([id], |row| Ok((row.get(0)?, row.get(1)?)))
            .unwrap()
            .collect::<Result<_, _>>()
            .unwrap();
        assert_eq!(rates, vec![(1, 10.0), (2, 40.0)]);
        let corrections: (i64, String) = connection
            .query_row(
                "SELECT count(*),max(reason) FROM print_corrections WHERE job_id=?1",
                [id],
                |row| Ok((row.get(0)?, row.get(1)?)),
            )
            .unwrap();
        assert_eq!(corrections, (1, "Corrected slicer usage".into()));
    }

    #[test]
    fn insufficient_later_spool_rolls_back_all_reconciliation_changes() {
        let (mut connection, id) = database();
        connection
            .execute("UPDATE filament SET remaining=5 WHERE id=2", [])
            .unwrap();

        let result = reconcile(
            &mut connection,
            id,
            "completed",
            30.0,
            vec![
                Usage {
                    spool_id: 1,
                    grams: 10.0,
                },
                Usage {
                    spool_id: 2,
                    grams: 6.0,
                },
            ],
            "",
        );

        assert!(result.is_err());
        let state: (f64, f64, String, i64, i64) = connection
            .query_row(
                "SELECT (SELECT remaining FROM filament WHERE id=1),
                        (SELECT remaining FROM filament WHERE id=2),
                        (SELECT status FROM print_history WHERE id=?1),
                        (SELECT count(*) FROM print_materials WHERE job_id=?1),
                        (SELECT count(*) FROM print_corrections WHERE job_id=?1)",
                [id],
                |row| {
                    Ok((
                        row.get(0)?,
                        row.get(1)?,
                        row.get(2)?,
                        row.get(3)?,
                        row.get(4)?,
                    ))
                },
            )
            .unwrap();
        assert_eq!(state, (100.0, 5.0, "planned".into(), 0, 0));
    }
}

fn valid(n: f64) -> bool {
    n.is_finite() && n >= 0.0 && n <= 1000000.0
}
#[tauri::command]
pub fn set_print_estimates(
    id: i64,
    grams: f64,
    minutes: f64,
    db: State<'_, Database>,
) -> Result<(), String> {
    if !valid(grams) || !valid(minutes) {
        return Err("Invalid estimates".into());
    }
    let c = db.0.lock().map_err(db_err)?;
    if c.execute("UPDATE print_history SET estimated_grams=?1,estimated_minutes=?2 WHERE id=?3 AND status IN ('planned','printing')",params![grams,minutes,id]).map_err(db_err)?!=1{return Err("Print is not active".into())}
    Ok(())
}
fn reconcile(
    c: &mut Connection,
    id: i64,
    status: &str,
    minutes: f64,
    usage: Vec<Usage>,
    reason: &str,
) -> Result<(), String> {
    if !matches!(status, "completed" | "failed" | "cancelled")
        || !valid(minutes)
        || usage.len() > 64
        || reason.len() > 4000
    {
        return Err("Invalid print details".into());
    }
    let mut seen = std::collections::HashSet::new();
    if usage
        .iter()
        .any(|u| !valid(u.grams) || !seen.insert(u.spool_id))
    {
        return Err("Invalid or repeated spool".into());
    }
    let tx = c.transaction().map_err(db_err)?;
    let (old, old_grams, old_minutes, old_cost): (String, f64, f64, f64) = tx
        .query_row(
            "SELECT status,grams,minutes,cost FROM print_history WHERE id=?1",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
        )
        .map_err(db_err)?;
    let correction = !matches!(old.as_str(), "planned" | "printing");
    if correction && reason.trim().is_empty() {
        return Err("Correction reason required".into());
    }
    let previous = {
        let mut s = tx
            .prepare("SELECT spool_id,grams,rate FROM print_materials WHERE job_id=?1")
            .map_err(db_err)?;
        let rows = s
            .query_map([id], |r| {
                Ok((
                    r.get::<_, Option<i64>>(0)?,
                    r.get::<_, f64>(1)?,
                    r.get::<_, f64>(2)?,
                ))
            })
            .map_err(db_err)?;
        rows.collect::<Result<Vec<_>, _>>().map_err(db_err)?
    };
    if correction
        && (previous.iter().any(|p| p.0.is_none())
            || (previous.iter().map(|p| p.1).sum::<f64>() - old_grams).abs() > 0.00001)
    {
        return Err("Original inventory records unavailable; correction blocked".into());
    }
    for (spool, grams, _) in &previous {
        if let Some(spool) = spool {
            tx.execute(
                "UPDATE filament SET remaining=remaining+?1 WHERE id=?2",
                params![grams, spool],
            )
            .map_err(db_err)?;
        }
    }
    tx.execute("DELETE FROM print_materials WHERE job_id=?1", [id])
        .map_err(db_err)?;
    let mut grams = 0.0;
    let mut cost = 0.0;
    let mut names = vec![];
    for u in &usage {
        let (name, current): (String, f64) = tx
            .query_row(
                "SELECT name,cost_per_kg FROM filament WHERE id=?1",
                [u.spool_id],
                |r| Ok((r.get(0)?, r.get(1)?)),
            )
            .map_err(db_err)?;
        let rate = previous
            .iter()
            .find(|p| p.0 == Some(u.spool_id))
            .map(|p| p.2)
            .unwrap_or(current);
        if tx
            .execute(
                "UPDATE filament SET remaining=remaining-?1 WHERE id=?2 AND remaining>=?1",
                params![u.grams, u.spool_id],
            )
            .map_err(db_err)?
            != 1
        {
            return Err("Insufficient filament".into());
        }
        tx.execute(
            "INSERT INTO print_materials VALUES(?1,?2,?3,?4,?5)",
            params![id, u.spool_id, name, u.grams, rate],
        )
        .map_err(db_err)?;
        grams += u.grams;
        cost += u.grams * rate / 1000.0;
        names.push(name);
    }
    tx.execute("UPDATE print_history SET status=?1,grams=?2,minutes=?3,cost=?4,filament_name=?5 WHERE id=?6",params![status,grams,minutes,cost,names.join(", "),id]).map_err(db_err)?;
    if correction {
        tx.execute("INSERT INTO print_corrections(job_id,old_values,new_values,reason) VALUES(?1,?2,?3,?4)",params![id,serde_json::json!({"status":old,"grams":old_grams,"minutes":old_minutes,"cost":old_cost,"materials":previous}).to_string(),serde_json::json!({"status":status,"grams":grams,"minutes":minutes,"cost":cost,"materials":usage}).to_string(),reason]).map_err(db_err)?;
    }
    tx.commit().map_err(db_err)
}
#[tauri::command]
pub fn reconcile_print(
    id: i64,
    status: String,
    minutes: f64,
    usage: Vec<Usage>,
    reason: String,
    db: State<'_, Database>,
) -> Result<(), String> {
    let mut c = db.0.lock().map_err(db_err)?;
    reconcile(&mut c, id, &status, minutes, usage, &reason)
}
#[tauri::command]
pub fn set_low_stock(id: i64, grams: f64, db: State<'_, Database>) -> Result<(), String> {
    if !valid(grams) {
        return Err("Invalid threshold".into());
    }
    db.0.lock()
        .map_err(db_err)?
        .execute(
            "UPDATE filament SET low_stock=?1 WHERE id=?2",
            params![grams, id],
        )
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn low_stock_spools(db: State<'_, Database>) -> Result<Vec<(i64, String, f64, f64)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s = c
        .prepare("SELECT id,name,remaining,low_stock FROM filament ORDER BY name")
        .map_err(db_err)?;
    let rows = s
        .query_map([], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)))
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn discover_slicers() -> Vec<String> {
    let mut result = vec![];
    for root in ["ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"] {
        if let Some(base) = std::env::var_os(root) {
            for rel in [
                "OrcaSlicer/orca-slicer.exe",
                "Prusa3D/PrusaSlicer/prusa-slicer.exe",
                "Bambu Studio/bambu-studio.exe",
                "AnkerMake Studio/AnkerMake Studio.exe",
                "eufyMake Studio/eufymake studio.exe",
                "Programs/eufyMake Studio/eufymake studio.exe",
                "UltiMaker Cura/UltiMaker-Cura.exe",
                "Programs/OrcaSlicer/orca-slicer.exe",
            ] {
                let p = std::path::PathBuf::from(&base).join(rel);
                if p.is_file() {
                    result.push(p.to_string_lossy().into_owned())
                }
            }
        }
    }
    result.sort();
    result.dedup();
    result
}
