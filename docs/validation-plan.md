# Post-implementation validation plan
Phase 9 source milestone; no test results are asserted. Execute after Phase 10 implementation as requested.
## Build gates
- Install dependencies, TypeScript build, Vitest, cargo test, Tauri Windows installer build.
- Review npm and cargo audit results; resolve high/critical issues or document exceptions.
- Check every registered IPC command against frontend arguments and return types.
## Functional gates
- Fresh catalog and upgrades from each schema; preserve metadata, print history and relationships.
- Local and UNC source scans, interrupted connections, cancellation, overlapping roots, changed and empty archives.
- All supported model formats, malformed fixtures, missing sidecars, thumbnail invalidation, CSP PDF and WASM compatibility.
- Tags, favorites, collections, saved searches, duplicate detection, printer profiles, spool reconciliation, companion previews, AI opt-in and cancellation.
- ZIP/7Z/RAR traversal, links, oversized entries, timeouts, changed files, concurrent cache clearing.
- Restore valid, invalid and older backups; inject disk-full and copy failures; verify original catalog and retained snapshots.
## Performance gates
Run scripts/benchmark_catalog.py for 10000, 100000 and 500000 models. Record hardware, timings and database size. Separately measure actual app startup, scanning, search latency, thumbnail generation, memory and CPU with representative files and network shares. Check idle/background resource use and repeated viewer open/close. Establish acceptance thresholds from measurements before release.
## Release gate
Do not declare production readiness until build, security, migration, recovery and runtime checks pass. Record failures and fixes with reproducible steps.
