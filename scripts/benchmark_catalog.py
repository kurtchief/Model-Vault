"""Synthetic SQLite benchmark; never opens the live catalog."""
import argparse, sqlite3, tempfile, time
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("--models",type=int,choices=[10000,100000,500000],default=10000)
args=p.parse_args()
with tempfile.TemporaryDirectory() as tmp:
    db=sqlite3.connect(Path(tmp)/"synthetic.db")
    db.execute("PRAGMA foreign_keys=ON")
    for migration in sorted((Path(__file__).resolve().parents[1]/"src-tauri"/"migrations").glob("*.sql")):
        db.executescript(migration.read_text(encoding="utf-8"))
    start=time.perf_counter()
    db.execute("INSERT INTO sources(id,path) VALUES(1,'synthetic')")
    for lo in range(1,args.models+1,10000):
        hi=min(lo+10000,args.models+1)
        db.executemany("INSERT INTO assets(id,display_name) VALUES(?,?)",((i,f"Model {i}") for i in range(lo,hi)))
        db.executemany("INSERT INTO file_locations(asset_id,source_id,path,size_bytes,format,available) VALUES(?,1,?,1024,'stl',1)",((i,f"synthetic/{i}.stl") for i in range(lo,hi)))
        db.commit()
    print(f"Inserted {args.models} models in {time.perf_counter()-start:.3f}s")
    print(f"Database size: {(Path(tmp)/'synthetic.db').stat().st_size / 1048576:.1f} MiB")
    for label,sql in [
        ("count","SELECT count(*) FROM file_locations WHERE source_id=1 AND available=1"),
        ("first page","SELECT id,display_name FROM assets ORDER BY display_name COLLATE NOCASE,id LIMIT 100"),
        ("last page",f"SELECT id,display_name FROM assets ORDER BY display_name COLLATE NOCASE,id LIMIT 100 OFFSET {args.models-100}"),
        ("substring","SELECT count(*) FROM assets WHERE instr(lower(display_name),'123')>0"),
        ("integrity","PRAGMA quick_check")]:
        start=time.perf_counter()
        result=db.execute(sql).fetchall()
        print(f"{label}: {time.perf_counter()-start:.3f}s ({len(result)} rows)")
    db.close()
