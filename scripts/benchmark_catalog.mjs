// Synthetic SQLite benchmark. It never opens the application catalog.
import { DatabaseSync } from 'node:sqlite';
import { mkdtempSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { basename, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { performance } from 'node:perf_hooks';

const count = Number(process.argv[2] ?? 10000);
if (![10000, 100000, 500000].includes(count)) throw Error('Choose 10000, 100000 or 500000');
const migrations = fileURLToPath(new URL('../src-tauri/migrations/', import.meta.url));
const root = mkdtempSync(join(tmpdir(), 'modelvault-benchmark-'));
let db;
try {
  const file = join(root, 'synthetic.db');
  db = new DatabaseSync(file);
  db.exec('PRAGMA foreign_keys=ON');
  for (const migration of readdirSync(migrations).filter(f => f.endsWith('.sql')).sort()) {
    db.exec(readFileSync(join(migrations, migration), 'utf8'));
  }
  let start = performance.now();
  db.exec("INSERT INTO sources(id,path) VALUES(1,'synthetic')");
  const asset = db.prepare('INSERT INTO assets(id,display_name) VALUES(?,?)');
  const location = db.prepare("INSERT INTO file_locations(asset_id,source_id,path,size_bytes,format,available) VALUES(?,1,?,1024,'stl',1)");
  for (let low = 1; low <= count; low += 10000) {
    db.exec('BEGIN');
    for (let id = low; id < Math.min(low + 10000, count + 1); id++) {
      asset.run(id, `Model ${id}`);
      location.run(id, `synthetic/${id}.stl`);
    }
    db.exec('COMMIT');
  }
  console.log(`Inserted ${count} models in ${((performance.now() - start) / 1000).toFixed(3)}s`);
  console.log(`Database size: ${(statSync(file).size / 1048576).toFixed(1)} MiB`);
  for (const [label, sql] of [
    ['count', 'SELECT count(*) FROM file_locations WHERE source_id=1 AND available=1'],
    ['first page', 'SELECT id,display_name FROM assets ORDER BY display_name COLLATE NOCASE,id LIMIT 100'],
    ['last page', `SELECT id,display_name FROM assets ORDER BY display_name COLLATE NOCASE,id LIMIT 100 OFFSET ${count - 100}`],
    ['substring', "SELECT count(*) FROM assets WHERE instr(lower(display_name),'123')>0"],
    ['integrity', 'PRAGMA quick_check'],
  ]) {
    start = performance.now();
    const rows = db.prepare(sql).all();
    console.log(`${label}: ${((performance.now() - start) / 1000).toFixed(3)}s (${rows.length} rows)`);
  }
} finally {
  db?.close();
  if (resolve(root, '..') !== resolve(tmpdir()) || !basename(root).startsWith('modelvault-benchmark-')) {
    throw Error('Unexpected benchmark directory');
  }
  rmSync(root, { recursive: true, force: true });
}
