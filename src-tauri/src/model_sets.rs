use super::{db_err, Database};
use rusqlite::params;
use serde::{Deserialize, Serialize};
use tauri::State;
#[derive(Serialize, Deserialize)]
pub struct ModelSet {
    id: i64,
    name: String,
    description: String,
    instructions: String,
    source_url: String,
    status: String,
}
#[tauri::command]
pub fn list_model_sets(db: State<'_, Database>) -> Result<Vec<ModelSet>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT id,name,description,instructions,source_url,status FROM model_sets ORDER BY name").map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(ModelSet {
                id: r.get(0)?,
                name: r.get(1)?,
                description: r.get(2)?,
                instructions: r.get(3)?,
                source_url: r.get(4)?,
                status: r.get(5)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn save_model_set(item: ModelSet, db: State<'_, Database>) -> Result<i64, String> {
    let name = item.name.trim();
    if name.is_empty()
        || name.len() > 200
        || item.description.len() > 16384
        || item.instructions.len() > 65536
        || item.source_url.len() > 2048
        || !matches!(item.status.as_str(), "planned" | "printing" | "completed")
    {
        return Err("Invalid project details".into());
    }
    let c = db.0.lock().map_err(db_err)?;
    if item.id == 0 {
        c.execute("INSERT INTO model_sets(name,description,instructions,source_url,status) VALUES(?1,?2,?3,?4,?5)",params![name,item.description,item.instructions,item.source_url,item.status]).map_err(db_err)?;
        Ok(c.last_insert_rowid())
    } else {
        if c.execute("UPDATE model_sets SET name=?1,description=?2,instructions=?3,source_url=?4,status=?5 WHERE id=?6",params![name,item.description,item.instructions,item.source_url,item.status,item.id]).map_err(db_err)?==0{return Err("Project not found".into())}
        Ok(item.id)
    }
}
#[tauri::command]
pub fn delete_model_set(id: i64, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock()
        .map_err(db_err)?
        .execute("DELETE FROM model_sets WHERE id=?1", [id])
        .map_err(db_err)?;
    Ok(())
}
#[tauri::command]
pub fn add_set_items(id: i64, ids: Vec<i64>, db: State<'_, Database>) -> Result<(), String> {
    if ids.is_empty() || ids.len() > 1000 {
        return Err("Select 1–1000 models".into());
    }
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    for asset in ids {
        tx.execute(
            "INSERT OR IGNORE INTO model_set_items(set_id,asset_id) VALUES(?1,?2)",
            params![id, asset],
        )
        .map_err(db_err)?;
    }
    tx.commit().map_err(db_err)
}
#[tauri::command]
pub fn set_items(id: i64, db: State<'_, Database>) -> Result<Vec<(i64, String, i64)>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT a.id,a.display_name,i.quantity FROM model_set_items i JOIN assets a ON a.id=i.asset_id WHERE i.set_id=?1 ORDER BY a.display_name").map_err(db_err)?;
    let rows = s
        .query_map([id], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)))
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub fn update_set_item(
    id: i64,
    asset_id: i64,
    quantity: i64,
    db: State<'_, Database>,
) -> Result<(), String> {
    let c = db.0.lock().map_err(db_err)?;
    if quantity == 0 {
        c.execute(
            "DELETE FROM model_set_items WHERE set_id=?1 AND asset_id=?2",
            params![id, asset_id],
        )
        .map_err(db_err)?;
    } else if (1..=999).contains(&quantity) {
        c.execute(
            "UPDATE model_set_items SET quantity=?3 WHERE set_id=?1 AND asset_id=?2",
            params![id, asset_id, quantity],
        )
        .map_err(db_err)?;
    } else {
        return Err("Invalid quantity".into());
    }
    Ok(())
}
#[cfg(test)]
mod tests {
    #[test]
    fn migration() {
        let c = rusqlite::Connection::open_in_memory().unwrap();
        c.execute_batch("PRAGMA foreign_keys=ON; CREATE TABLE assets(id INTEGER PRIMARY KEY); INSERT INTO assets VALUES(1);").unwrap();
        c.execute_batch(include_str!("../migrations/017_model_sets.sql"))
            .unwrap();
        c.execute_batch("INSERT INTO model_sets(id,name) VALUES(1,'project'); INSERT INTO model_set_items(set_id,asset_id) VALUES(1,1); DELETE FROM model_sets WHERE id=1;").unwrap();
        assert_eq!(
            c.query_row("SELECT count(*) FROM assets", [], |r| r.get::<_, i64>(0))
                .unwrap(),
            1
        );
        assert_eq!(
            c.query_row("SELECT count(*) FROM model_set_items", [], |r| r
                .get::<_, i64>(0))
                .unwrap(),
            0
        );
    }
}
