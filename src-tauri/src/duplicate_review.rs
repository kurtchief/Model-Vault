use super::{db_err, Database};
use rusqlite::{params, Connection, OptionalExtension};
use serde::{Deserialize, Serialize};
use tauri::State;
#[derive(Serialize, Deserialize, PartialEq, Clone, Debug)]
struct Snapshot {
    favorite: bool,
    description: String,
    notes: String,
    tags: Vec<i64>,
    collections: Vec<i64>,
    projects: Vec<(i64, i64)>,
}
fn snapshot(c: &Connection, id: i64) -> Result<Snapshot, String> {
    let (favorite, description, notes) = c
        .query_row(
            "SELECT favorite,description,notes FROM assets WHERE id=?1",
            [id],
            |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
        )
        .map_err(db_err)?;
    let ids = |sql: &str| -> Result<Vec<i64>, String> {
        let mut s = c.prepare(sql).map_err(db_err)?;
        let rows = s
            .query_map([id], |r| r.get(0))
            .map_err(db_err)?
            .collect::<Result<Vec<_>, _>>()
            .map_err(db_err)?;
        Ok(rows)
    };
    let mut s = c
        .prepare("SELECT set_id,quantity FROM model_set_items WHERE asset_id=?1 ORDER BY set_id")
        .map_err(db_err)?;
    let projects = s
        .query_map([id], |r| Ok((r.get(0)?, r.get(1)?)))
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(Snapshot {
        favorite,
        description,
        notes,
        tags: ids("SELECT tag_id FROM asset_tags WHERE asset_id=?1 ORDER BY tag_id")?,
        collections: ids(
            "SELECT collection_id FROM collection_items WHERE asset_id=?1 ORDER BY collection_id",
        )?,
        projects,
    })
}
fn merge(mut a: Snapshot, b: Snapshot) -> Snapshot {
    a.favorite |= b.favorite;
    if a.description.trim().is_empty() {
        a.description = b.description
    }
    if a.notes.trim().is_empty() {
        a.notes = b.notes
    }
    a.tags.extend(b.tags);
    a.tags.sort_unstable();
    a.tags.dedup();
    a.collections.extend(b.collections);
    a.collections.sort_unstable();
    a.collections.dedup();
    for p in b.projects {
        if !a.projects.iter().any(|x| x.0 == p.0) {
            a.projects.push(p)
        }
    }
    a.projects.sort_unstable();
    a
}
fn apply(c: &Connection, id: i64, s: &Snapshot) -> Result<(), String> {
    c.execute("UPDATE assets SET favorite=?2,description=?3,notes=?4,updated_at=CURRENT_TIMESTAMP WHERE id=?1",params![id,s.favorite,s.description,s.notes]).map_err(db_err)?;
    for sql in [
        "DELETE FROM asset_tags WHERE asset_id=?1",
        "DELETE FROM collection_items WHERE asset_id=?1",
        "DELETE FROM model_set_items WHERE asset_id=?1",
    ] {
        c.execute(sql, [id]).map_err(db_err)?;
    }
    for t in &s.tags {
        c.execute(
            "INSERT INTO asset_tags(asset_id,tag_id) VALUES(?1,?2)",
            params![id, t],
        )
        .map_err(db_err)?;
    }
    for t in &s.collections {
        c.execute(
            "INSERT INTO collection_items(asset_id,collection_id) VALUES(?1,?2)",
            params![id, t],
        )
        .map_err(db_err)?;
    }
    for (p, q) in &s.projects {
        c.execute(
            "INSERT INTO model_set_items(asset_id,set_id,quantity) VALUES(?1,?2,?3)",
            params![id, p, q],
        )
        .map_err(db_err)?;
    }
    Ok(())
}

pub(crate) fn merge_metadata_assets(
    connection: &Connection,
    target_asset: i64,
    source_asset: i64,
) -> Result<i64, String> {
    if target_asset == source_asset {
        return Err("Choose separate metadata records".into());
    }
    let before = snapshot(connection, target_asset)?;
    let source = snapshot(connection, source_asset)?;
    let after = merge(before.clone(), source);
    if before == after {
        return Err("No additional metadata to copy".into());
    }
    apply(connection, target_asset, &after)?;
    connection
        .execute(
            "INSERT INTO duplicate_metadata_operations(target_asset,source_asset,before_json,after_json)
             VALUES(?1,?2,?3,?4)",
            params![
                target_asset,
                source_asset,
                serde_json::to_string(&before).map_err(db_err)?,
                serde_json::to_string(&after).map_err(db_err)?
            ],
        )
        .map_err(db_err)?;
    Ok(connection.last_insert_rowid())
}

fn undo_metadata_copy(connection: &Connection, id: i64) -> Result<(), String> {
    let (target, before, after): (i64, String, String) = connection
        .query_row(
            "SELECT target_asset,before_json,after_json FROM duplicate_metadata_operations
             WHERE id=?1 AND undone=0",
            [id],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
        )
        .map_err(db_err)?;
    let after: Snapshot = serde_json::from_str(&after).map_err(db_err)?;
    if snapshot(connection, target)? != after {
        return Err(
            "Metadata changed since this operation; undo blocked to preserve later edits".into(),
        );
    }
    let later: bool = connection
        .query_row(
            "SELECT EXISTS(SELECT 1 FROM duplicate_metadata_operations
             WHERE target_asset=?1 AND id>?2 AND undone=0)",
            params![target, id],
            |row| row.get(0),
        )
        .map_err(db_err)?;
    if later {
        return Err("Undo newer operations first".into());
    }
    apply(
        connection,
        target,
        &serde_json::from_str(&before).map_err(db_err)?,
    )?;
    connection
        .execute(
            "UPDATE duplicate_metadata_operations SET undone=1 WHERE id=?1",
            [id],
        )
        .map_err(db_err)?;
    Ok(())
}
fn identity(c: &Connection, id: i64) -> Result<(i64, String, Option<String>, String), String> {
    c.query_row("SELECT f.asset_id,json_array(f.asset_id,f.path,f.size_bytes,f.modified_at,f.sha256,f.format),f.sha256,f.format FROM file_locations f JOIN sources s ON s.id=f.source_id WHERE f.id=?1 AND f.available=1 AND s.enabled=1 AND f.modified_at IS NOT NULL AND f.size_bytes IS NOT NULL",[id],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?))).map_err(db_err)
}
fn ordered(a: i64, b: i64) -> Result<(i64, i64), String> {
    if a == b {
        return Err("Choose distinct locations".into());
    }
    Ok((a.min(b), a.max(b)))
}
#[tauri::command]
pub fn review_decision(
    left: i64,
    right: i64,
    db: State<'_, Database>,
) -> Result<Option<String>, String> {
    let (a, b) = ordered(left, right)?;
    let c = db.0.lock().map_err(db_err)?;
    let x = identity(&c, a)?;
    let y = identity(&c, b)?;
    c.query_row("SELECT decision FROM duplicate_review_decisions WHERE left_location=?1 AND right_location=?2 AND left_identity=?3 AND right_identity=?4",params![a,b,x.1,y.1],|r|r.get(0)).optional().map_err(db_err)
}
#[tauri::command]
pub fn set_review_decision(
    left: i64,
    right: i64,
    decision: Option<String>,
    db: State<'_, Database>,
) -> Result<(), String> {
    let (a, b) = ordered(left, right)?;
    let c = db.0.lock().map_err(db_err)?;
    let x = identity(&c, a)?;
    let y = identity(&c, b)?;
    if let Some(d) = decision {
        if !matches!(d.as_str(), "reviewed" | "keep_both") {
            return Err("Invalid review decision".into());
        }
        c.execute(
            "INSERT OR REPLACE INTO duplicate_review_decisions VALUES(?1,?2,?3,?4,?5)",
            params![a, b, x.1, y.1, d],
        )
        .map_err(db_err)?;
    } else {
        c.execute(
            "DELETE FROM duplicate_review_decisions WHERE left_location=?1 AND right_location=?2",
            params![a, b],
        )
        .map_err(db_err)?;
    }
    Ok(())
}
#[tauri::command]
pub fn copy_duplicate_metadata(
    target: i64,
    source: i64,
    db: State<'_, Database>,
) -> Result<i64, String> {
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let a = identity(&tx, target)?;
    let b = identity(&tx, source)?;
    if a.0 == b.0 || a.2.is_none() || a.2 != b.2 || a.3 != b.3 {
        return Err(
            "Copy requires separate assets with identical indexed hashes and formats".into(),
        );
    }
    let id = merge_metadata_assets(&tx, a.0, b.0)?;
    tx.commit().map_err(db_err)?;
    Ok(id)
}
#[tauri::command]
pub fn undo_duplicate_metadata(id: i64, db: State<'_, Database>) -> Result<(), String> {
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    undo_metadata_copy(&tx, id)?;
    tx.commit().map_err(db_err)
}
#[derive(Serialize)]
pub struct Operation {
    id: i64,
    target_name: String,
    source_name: String,
    created_at: String,
}
#[tauri::command]
pub fn duplicate_metadata_history(db: State<'_, Database>) -> Result<Vec<Operation>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT o.id,a.display_name,b.display_name,o.created_at FROM duplicate_metadata_operations o JOIN assets a ON a.id=o.target_asset JOIN assets b ON b.id=o.source_asset WHERE o.undone=0 ORDER BY o.id DESC LIMIT 100").map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(Operation {
                id: r.get(0)?,
                target_name: r.get(1)?,
                source_name: r.get(2)?,
                created_at: r.get(3)?,
            })
        })
        .map_err(db_err)?
        .collect::<Result<Vec<_>, _>>()
        .map_err(db_err)?;
    Ok(rows)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn merge_keeps_target_conflicts() {
        let a = Snapshot {
            favorite: false,
            description: "original".into(),
            notes: "".into(),
            tags: vec![1],
            collections: vec![1],
            projects: vec![(1, 2)],
        };
        let b = Snapshot {
            favorite: true,
            description: "other".into(),
            notes: "new".into(),
            tags: vec![1, 2],
            collections: vec![2],
            projects: vec![(1, 5), (2, 3)],
        };
        let m = merge(a, b);
        assert!(m.favorite);
        assert_eq!(m.description, "original");
        assert_eq!(m.notes, "new");
        assert_eq!(m.tags, vec![1, 2]);
        assert_eq!(m.collections, vec![1, 2]);
        assert_eq!(m.projects, vec![(1, 2), (2, 3)]);
    }
}

#[cfg(test)]
mod integration_tests {
    use super::*;

    fn merge_catalog() -> Connection {
        let connection = Connection::open_in_memory().unwrap();
        connection.execute_batch("PRAGMA foreign_keys=ON;").unwrap();
        for migration in [
            include_str!("../migrations/001_initial.sql"),
            include_str!("../migrations/003_organization.sql"),
            include_str!("../migrations/017_model_sets.sql"),
            include_str!("../migrations/021_duplicate_review.sql"),
        ] {
            connection.execute_batch(migration).unwrap();
        }
        connection.execute_batch("INSERT INTO assets(id,display_name) VALUES(1,'original'),(2,'relocated'); UPDATE assets SET favorite=1,description='source description',notes='source notes' WHERE id=2; INSERT INTO tags(id,name) VALUES(1,'source tag'); INSERT INTO asset_tags VALUES(2,1); INSERT INTO collections(id,name) VALUES(1,'source collection'); INSERT INTO collection_items VALUES(1,2); INSERT INTO model_sets(id,name) VALUES(1,'source project'); INSERT INTO model_set_items(set_id,asset_id,quantity) VALUES(1,2,4);").unwrap();
        connection
    }

    #[test]
    fn relocation_metadata_merge_is_durable_and_undoable() {
        let mut connection = merge_catalog();
        let before = snapshot(&connection, 1).unwrap();
        let source = snapshot(&connection, 2).unwrap();
        let expected = merge(before.clone(), source.clone());

        let tx = connection.transaction().unwrap();
        let operation = merge_metadata_assets(&tx, 1, 2).unwrap();
        tx.commit().unwrap();
        assert_eq!(snapshot(&connection, 1).unwrap(), expected);
        assert_eq!(snapshot(&connection, 2).unwrap(), source);
        assert!(operation > 0);

        let tx = connection.transaction().unwrap();
        undo_metadata_copy(&tx, operation).unwrap();
        tx.commit().unwrap();
        assert_eq!(snapshot(&connection, 1).unwrap(), before);
        assert_eq!(snapshot(&connection, 2).unwrap(), source);
    }

    #[test]
    fn relocation_metadata_undo_preserves_later_target_edits() {
        let mut connection = merge_catalog();
        let tx = connection.transaction().unwrap();
        let operation = merge_metadata_assets(&tx, 1, 2).unwrap();
        tx.commit().unwrap();
        connection
            .execute(
                "UPDATE assets SET notes='later reviewed edit' WHERE id=1",
                [],
            )
            .unwrap();

        let tx = connection.transaction().unwrap();
        assert!(undo_metadata_copy(&tx, operation)
            .unwrap_err()
            .contains("undo blocked"));
        drop(tx);
        let notes: String = connection
            .query_row("SELECT notes FROM assets WHERE id=1", [], |row| row.get(0))
            .unwrap();
        assert_eq!(notes, "later reviewed edit");
    }

    #[test]
    fn transactional_metadata_roundtrip() {
        let c = Connection::open_in_memory().unwrap();
        c.execute_batch("PRAGMA foreign_keys=ON;").unwrap();
        c.execute_batch(include_str!("../migrations/001_initial.sql"))
            .unwrap();
        c.execute_batch(include_str!("../migrations/003_organization.sql"))
            .unwrap();
        c.execute_batch(include_str!("../migrations/017_model_sets.sql"))
            .unwrap();
        c.execute_batch("INSERT INTO assets(id,display_name) VALUES(1,'left'),(2,'right'); UPDATE assets SET favorite=1,description='source description' WHERE id=2; INSERT INTO tags(id,name) VALUES(1,'tag'); INSERT INTO asset_tags VALUES(2,1); INSERT INTO collections(id,name) VALUES(1,'collection'); INSERT INTO collection_items VALUES(1,2); INSERT INTO model_sets(id,name) VALUES(1,'project'); INSERT INTO model_set_items VALUES(1,2,4);").unwrap();
        let before = snapshot(&c, 1).unwrap();
        let source = snapshot(&c, 2).unwrap();
        let after = merge(before.clone(), source.clone());
        apply(&c, 1, &after).unwrap();
        assert_eq!(snapshot(&c, 1).unwrap(), after);
        assert_eq!(snapshot(&c, 2).unwrap(), source);
        apply(&c, 1, &before).unwrap();
        assert_eq!(snapshot(&c, 1).unwrap(), before);
        assert_eq!(snapshot(&c, 2).unwrap(), source);
    }
}
