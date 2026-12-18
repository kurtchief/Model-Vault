// Check literal frontend command names against the Tauri handler registration.
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

const root = new URL('../', import.meta.url);
const read = path => readFileSync(new URL(path, root), 'utf8');
const rust = read('src-tauri/src/lib.rs');
const handler = rust.split('tauri::generate_handler![')[1]?.split('])')[0];
if (!handler) throw Error('Tauri handler registration missing');
const registered = new Set(handler.split(',').map(part => part.trim().split('::').at(-1)).filter(Boolean));
const invoked = new Set();
const plugins = new Set();
function visit(dir) {
  for (const entry of readdirSync(new URL(dir, root), { withFileTypes: true })) {
    const path = join(dir, entry.name).replaceAll('\\', '/');
    if (entry.isDirectory()) visit(path + '/');
    else if (/\.tsx?$/.test(path) && !/\.test\.tsx?$/.test(path)) {
      const source = read(path);
      for (const match of source.matchAll(/\binvoke(?:<[^;\n]*?>)?\(\s*['"]([^'"]+)['"]/g)) {
        (match[1].startsWith('plugin:') ? plugins : invoked).add(match[1]);
      }
    }
  }
}
visit('src/');
const missing = [...invoked].filter(name => !registered.has(name)).sort();
console.log(`${registered.size} registered commands, ${invoked.size} literal frontend commands`);
if (plugins.size) console.log(`Plugin commands: ${[...plugins].join(', ')}`);
if (missing.length) {
  console.error('Unregistered commands:', missing.join(', '));
  process.exitCode = 1;
}

const config = JSON.parse(read('src-tauri/tauri.conf.json'));
const capability = JSON.parse(read('src-tauri/capabilities/main.json'));
const csp = config.app.security.csp;
for (const directive of ["object-src 'none'", "base-uri 'none'", "form-action 'none'"]) {
  if (!csp.split(';').map(s => s.trim()).includes(directive)) throw Error(`Missing CSP directive ${directive}`);
}
if (csp.includes("'unsafe-eval'") || /(?:^|\s)\*(?:\s|;|$)/.test(csp)) {
  throw Error('Unexpected broad CSP permission');
}
if (capability.remote || capability.windows?.join(',') !== 'main') throw Error('Unexpected remote or window capability');
const allowed = new Set(['core:default', 'dialog:allow-open', 'dialog:allow-save', 'dialog:allow-message']);
if (capability.permissions.some(p => typeof p !== 'string' || !allowed.has(p))) {
  throw Error('Unexpected application capability');
}
console.log('Static CSP and capability checks passed');
