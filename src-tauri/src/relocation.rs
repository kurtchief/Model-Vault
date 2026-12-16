use super::{db_err, Database};
use serde::Serialize;
use tauri::State;
#[derive(Serialize)]
pub struct Match {
    old_id: i64,
    new_id: i64,
    old_path: String,
    new_path: String,
    old_name: String,
    new_name: String,
    old_favorite: bool,
    new_favorite: bool,
}
#[tauri::command]
pub fn relocation_matches(after: i64, db: State<'_, Database>) -> Result<Vec<Match>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT o.id,n.id,o.path,n.path,a.display_name,b.display_name,a.favorite,b.favorite FROM file_locations o JOIN file_locations n ON n.sha256=o.sha256 AND n.size_bytes=o.size_bytes AND n.format=o.format AND n.available=1 AND n.asset_id<>o.asset_id JOIN assets a ON a.id=o.asset_id JOIN assets b ON b.id=n.asset_id JOIN sources os ON os.id=o.source_id JOIN sources ns ON ns.id=n.source_id WHERE o.available=0 AND o.sha256 IS NOT NULL AND os.enabled=1 AND ns.enabled=1 AND o.id>?1 ORDER BY o.id,n.id LIMIT 201").map_err(db_err)?;
    let rows = s
        .query_map([after], |r| {
            Ok(Match {
                old_id: r.get(0)?,
                new_id: r.get(1)?,
                old_path: r.get(2)?,
                new_path: r.get(3)?,
                old_name: r.get(4)?,
                new_name: r.get(5)?,
                old_favorite: r.get(6)?,
                new_favorite: r.get(7)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

pub(crate) fn enabled(c: &rusqlite::Connection) -> Result<bool, String> {
    use rusqlite::OptionalExtension;
    Ok(c.query_row(
        "SELECT value FROM app_settings WHERE key='relocation_fingerprinting'",
        [],
        |r| r.get::<_, String>(0),
    )
    .optional()
    .map_err(db_err)?
    .as_deref()
        != Some("false"))
}
#[tauri::command]
pub fn fingerprinting_enabled(db: State<'_, Database>) -> Result<bool, String> {
    enabled(&*db.0.lock().map_err(db_err)?)
}
#[tauri::command]
pub fn set_fingerprinting(value: bool, db: State<'_, Database>) -> Result<(), String> {
    db.0.lock().map_err(db_err)?.execute("INSERT INTO app_settings(key,value) VALUES('relocation_fingerprinting',?1) ON CONFLICT(key) DO UPDATE SET value=excluded.value",[if value{"true"}else{"false"}]).map_err(db_err)?;
    Ok(())
}
#[derive(Serialize)]
pub struct History {
    id: i64,
    asset_id: i64,
    old_path: String,
    new_path: String,
    created_at: String,
}
#[tauri::command]
pub fn relocation_history(
    before: Option<i64>,
    db: State<'_, Database>,
) -> Result<Vec<History>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT id,asset_id,old_path,new_path,created_at FROM relocation_history WHERE id<?1 ORDER BY id DESC LIMIT 100").map_err(db_err)?;
    let rows = s
        .query_map([before.unwrap_or(i64::MAX)], |r| {
            Ok(History {
                id: r.get(0)?,
                asset_id: r.get(1)?,
                old_path: r.get(2)?,
                new_path: r.get(3)?,
                created_at: r.get(4)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}

#[derive(Debug, PartialEq)]
struct Pair {
    old_asset: i64,
    new_asset: i64,
    old_path: String,
    new_path: String,
    old_root: String,
    new_root: String,
    hash: String,
    old_source: i64,
    new_source: i64,
}
fn pair(c: &rusqlite::Connection, old: i64, new: i64) -> Result<Pair, String> {
    c.query_row("SELECT o.asset_id,n.asset_id,o.path,n.path,os.path,ns.path,o.sha256,os.id,ns.id FROM file_locations o JOIN file_locations n ON n.id=?2 JOIN sources os ON os.id=o.source_id JOIN sources ns ON ns.id=n.source_id WHERE o.id=?1 AND o.available=0 AND n.available=1 AND o.asset_id<>n.asset_id AND o.sha256=n.sha256 AND o.size_bytes=n.size_bytes AND o.format=n.format AND o.format IN ('stl','ply','off','3mf','amf','step','stp','iges','igs') AND os.enabled=1 AND ns.enabled=1 AND (SELECT count(*) FROM file_locations WHERE asset_id=o.asset_id)=1 AND (SELECT count(*) FROM file_locations WHERE asset_id=n.asset_id)=1 AND NOT EXISTS(SELECT 1 FROM scan_jobs WHERE status IN ('running','cancelling'))",rusqlite::params![old,new],|r|Ok(Pair{old_asset:r.get(0)?,new_asset:r.get(1)?,old_path:r.get(2)?,new_path:r.get(3)?,old_root:r.get(4)?,new_root:r.get(5)?,hash:r.get(6)?,old_source:r.get(7)?,new_source:r.get(8)?})).map_err(|_|"Match no longer eligible; finish scans and refresh review".into())
}
#[tauri::command]
pub async fn reconnect_relocation(
    old_id: i64,
    new_id: i64,
    app: tauri::AppHandle,
) -> Result<(), String> {
    use rusqlite::params;
    use std::{fs, path::Path};
    use tauri::Manager;
    tauri::async_runtime::spawn_blocking(move||{
 let db=app.state::<Database>();
 let p={let c=db.0.lock().map_err(db_err)?;pair(&c,old_id,new_id)?};
 if !super::scanner::confirmed_missing(Path::new(&p.old_path),Path::new(&p.old_root)){return Err("Original location is not confirmed missing".into())}
 let path=Path::new(&p.new_path);let meta=fs::symlink_metadata(path).map_err(db_err)?;
 if !meta.is_file()||meta.file_type().is_symlink(){return Err("Unsafe destination".into())}
 #[cfg(windows)]{use std::os::windows::fs::MetadataExt;if meta.file_attributes()&0x400!=0{return Err("Unsafe destination".into())}}
 if !path.canonicalize().map_err(db_err)?.starts_with(Path::new(&p.new_root).canonicalize().map_err(db_err)?){return Err("Destination outside source".into())}
 if super::scanner::stable_hash(path,&meta)?!=p.hash{return Err("Destination content changed; rescan".into())}
 let mut c=db.0.lock().map_err(db_err)?;let tx=c.transaction().map_err(db_err)?;
 if pair(&tx,old_id,new_id)?!=p{return Err("Catalog changed; refresh review".into())}
 let after=fs::symlink_metadata(path).map_err(db_err)?;
 if after.len()!=meta.len()||after.modified().map_err(db_err)?!=meta.modified().map_err(db_err)?||!super::scanner::confirmed_missing(Path::new(&p.old_path),Path::new(&p.old_root)){return Err("File locations changed; rescan".into())}
 // Keep both asset records and every metadata relationship. Exchange only location ownership.
 tx.execute("UPDATE file_locations SET asset_id=CASE WHEN id=?1 THEN ?3 ELSE ?4 END WHERE id IN (?1,?2)",params![old_id,new_id,p.new_asset,p.old_asset]).map_err(db_err)?;
 tx.execute("DELETE FROM generated_thumbnails WHERE asset_id IN (?1,?2)",params![p.old_asset,p.new_asset]).map_err(db_err)?;
 tx.execute("INSERT INTO relocation_history(asset_id,location_id,old_path,new_path,old_source_id,new_source_id,sha256) VALUES(?1,?2,?3,?4,?5,?6,?7)",params![p.old_asset,new_id,p.old_path,p.new_path,p.old_source,p.new_source,p.hash]).map_err(db_err)?;
 tx.execute("INSERT INTO relocation_history(asset_id,location_id,old_path,new_path,old_source_id,new_source_id,sha256) VALUES(?1,?2,?3,?4,?5,?6,?7)",params![p.new_asset,old_id,p.new_path,p.old_path,p.new_source,p.old_source,p.hash]).map_err(db_err)?;
 tx.execute("INSERT INTO reconnect_operations(old_location,new_location,old_asset,new_asset,old_path,new_path,sha256,history_id) VALUES(?1,?2,?3,?4,?5,?6,?7,(SELECT max(id) FROM relocation_history))",params![old_id,new_id,p.old_asset,p.new_asset,p.old_path,p.new_path,p.hash]).map_err(db_err)?;
 tx.commit().map_err(db_err)
 }).await.map_err(db_err)?
}

#[cfg(test)]
mod eligibility_tests {
    use super::pair;
    use rusqlite::Connection;

    fn catalog() -> Connection {
        let connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch(
                "CREATE TABLE assets(id INTEGER PRIMARY KEY,display_name TEXT NOT NULL);
                 CREATE TABLE sources(id INTEGER PRIMARY KEY,path TEXT NOT NULL,enabled INTEGER NOT NULL);
                 CREATE TABLE file_locations(
                    id INTEGER PRIMARY KEY,
                    asset_id INTEGER NOT NULL,
                    source_id INTEGER NOT NULL,
                    path TEXT NOT NULL,
                    available INTEGER NOT NULL,
                    sha256 TEXT,
                    size_bytes INTEGER,
                    format TEXT NOT NULL
                 );
                 CREATE TABLE scan_jobs(status TEXT NOT NULL);
                 INSERT INTO assets VALUES(1,'Original'),(2,'Relocated copy');
                 INSERT INTO sources VALUES(1,'C:/old library',1),(2,'D:/new library',1);
                 INSERT INTO file_locations VALUES
                    (10,1,1,'C:/old library/part.stl',0,'sha-a',4096,'stl'),
                    (20,2,2,'D:/new library/part.stl',1,'sha-a',4096,'stl');",
            )
            .unwrap();
        connection
    }

    #[test]
    fn eligible_reconnect_pair_requires_same_indexed_identity() {
        let connection = catalog();
        let match_pair = pair(&connection, 10, 20).unwrap();
        assert_eq!(match_pair.old_asset, 1);
        assert_eq!(match_pair.new_asset, 2);
        assert_eq!(match_pair.hash, "sha-a");
        assert_eq!(match_pair.old_source, 1);
        assert_eq!(match_pair.new_source, 2);
    }

    #[test]
    fn reconnect_pair_rejects_changed_or_unsupported_identity() {
        let connection = catalog();
        connection
            .execute("UPDATE file_locations SET sha256='sha-b' WHERE id=20", [])
            .unwrap();
        assert!(pair(&connection, 10, 20).is_err());

        connection
            .execute(
                "UPDATE file_locations SET sha256='sha-a',size_bytes=8192 WHERE id=20",
                [],
            )
            .unwrap();
        assert!(pair(&connection, 10, 20).is_err());

        connection
            .execute(
                "UPDATE file_locations SET size_bytes=4096,format='zip' WHERE id=20",
                [],
            )
            .unwrap();
        assert!(pair(&connection, 10, 20).is_err());
    }

    #[test]
    fn reconnect_pair_rejects_disabled_sources_active_scans_and_extra_locations() {
        let connection = catalog();
        connection
            .execute("UPDATE sources SET enabled=0 WHERE id=2", [])
            .unwrap();
        assert!(pair(&connection, 10, 20).is_err());

        connection
            .execute("UPDATE sources SET enabled=1 WHERE id=2", [])
            .unwrap();
        connection
            .execute("INSERT INTO scan_jobs(status) VALUES('running')", [])
            .unwrap();
        assert!(pair(&connection, 10, 20).is_err());

        connection.execute("DELETE FROM scan_jobs", []).unwrap();
        connection
            .execute(
                "INSERT INTO file_locations VALUES
                 (11,1,1,'C:/old library/alternate.stl',0,'sha-a',4096,'stl')",
                [],
            )
            .unwrap();
        assert!(pair(&connection, 10, 20).is_err());
    }
}

#[tauri::command]
pub fn consolidate_metadata(
    old_id: i64,
    new_id: i64,
    db: State<'_, Database>,
) -> Result<(), String> {
    let mut c = db.0.lock().map_err(db_err)?;
    let tx = c.transaction().map_err(db_err)?;
    let p = pair(&tx, old_id, new_id)?;
    super::duplicate_review::merge_metadata_assets(&tx, p.old_asset, p.new_asset)?;
    tx.commit().map_err(db_err)
}
#[derive(Serialize)]
pub struct ReconnectOperation {
    id: i64,
    old_path: String,
    new_path: String,
    created_at: String,
}
#[tauri::command]
pub fn reconnect_operations(db: State<'_, Database>) -> Result<Vec<ReconnectOperation>, String> {
    let c = db.0.lock().map_err(db_err)?;
    let mut s=c.prepare("SELECT id,old_path,new_path,created_at FROM reconnect_operations WHERE undone=0 ORDER BY id DESC LIMIT 100").map_err(db_err)?;
    let rows = s
        .query_map([], |r| {
            Ok(ReconnectOperation {
                id: r.get(0)?,
                old_path: r.get(1)?,
                new_path: r.get(2)?,
                created_at: r.get(3)?,
            })
        })
        .map_err(db_err)?;
    rows.collect::<Result<Vec<_>, _>>().map_err(db_err)
}
#[tauri::command]
pub async fn undo_reconnect(id: i64, app: tauri::AppHandle) -> Result<(), String> {
    use rusqlite::params;
    use std::{fs, path::Path};
    use tauri::Manager;
    tauri::async_runtime::spawn_blocking(move||{
 let db=app.state::<Database>();
 let read=|c:&rusqlite::Connection|->Result<(i64,i64,i64,i64,i64,Pair),String>{
 let (old,new,a,b,h,op, np,hash):(i64,i64,i64,i64,i64,String,String,String)=c.query_row("SELECT old_location,new_location,old_asset,new_asset,history_id,old_path,new_path,sha256 FROM reconnect_operations WHERE id=?1 AND undone=0",[id],|r|Ok((r.get(0)?,r.get(1)?,r.get(2)?,r.get(3)?,r.get(4)?,r.get(5)?,r.get(6)?,r.get(7)?))).map_err(db_err)?;
 let p=pair(c,old,new)?;if p.old_asset!=b||p.new_asset!=a||p.old_path!=op||p.new_path!=np||p.hash!=hash{return Err("Locations changed since reconnection".into())}
 if c.query_row("SELECT EXISTS(SELECT 1 FROM relocation_history WHERE id>?1 AND (asset_id IN (?2,?3) OR location_id IN (?4,?5)))",params![h,a,b,old,new],|r|r.get::<_,bool>(0)).map_err(db_err)?{return Err("Later relocation exists; undo is unsafe".into())}Ok((old,new,a,b,h,p))};
 let initial={let c=db.0.lock().map_err(db_err)?;read(&c)?};let p=&initial.5;
 let path=Path::new(&p.new_path);let meta=fs::symlink_metadata(path).map_err(db_err)?;
 if !meta.is_file()||meta.file_type().is_symlink()||!super::scanner::confirmed_missing(Path::new(&p.old_path),Path::new(&p.old_root)){return Err("File locations changed".into())}
 #[cfg(windows)]{use std::os::windows::fs::MetadataExt;if meta.file_attributes()&0x400!=0{return Err("Unsafe destination".into())}}
 if !path.canonicalize().map_err(db_err)?.starts_with(Path::new(&p.new_root).canonicalize().map_err(db_err)?)||super::scanner::stable_hash(path,&meta)?!=p.hash{return Err("Destination changed".into())}
 let mut c=db.0.lock().map_err(db_err)?;let tx=c.transaction().map_err(db_err)?;
 if read(&tx)?!=initial{return Err("Catalog changed".into())}
 let after=fs::symlink_metadata(path).map_err(db_err)?;if after.len()!=meta.len()||after.modified().map_err(db_err)?!=meta.modified().map_err(db_err)?||!super::scanner::confirmed_missing(Path::new(&p.old_path),Path::new(&p.old_root)){return Err("File locations changed".into())}
 let(old,new,a,b,_,_)=&initial;
 tx.execute("UPDATE file_locations SET asset_id=CASE WHEN id=?1 THEN ?3 ELSE ?4 END WHERE id IN (?1,?2)",params![old,new,a,b]).map_err(db_err)?;
 tx.execute("DELETE FROM generated_thumbnails WHERE asset_id IN (?1,?2)",params![a,b]).map_err(db_err)?;
 tx.execute("INSERT INTO relocation_history(asset_id,location_id,old_path,new_path,old_source_id,new_source_id,sha256) VALUES(?1,?2,?3,?4,?5,?6,?7)",params![a,old,p.new_path,p.old_path,p.new_source,p.old_source,p.hash]).map_err(db_err)?;
 tx.execute("INSERT INTO relocation_history(asset_id,location_id,old_path,new_path,old_source_id,new_source_id,sha256) VALUES(?1,?2,?3,?4,?5,?6,?7)",params![b,new,p.old_path,p.new_path,p.old_source,p.new_source,p.hash]).map_err(db_err)?;
 tx.execute("UPDATE reconnect_operations SET undone=1 WHERE id=?1",[id]).map_err(db_err)?;tx.commit().map_err(db_err)
 }).await.map_err(db_err)?
}
