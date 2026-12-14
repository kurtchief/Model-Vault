# Release checklist

Current release posture: **implementation candidate only; not production-ready**. Version 1.2.0 source exists; no signed or runtime-validated installer was produced in this work session.

| Gate | Evidence required | Status / next action |
|---|---|---|
| Source baseline | Clean dedicated branch, upstream base recorded, no user changes lost | branch `codex/meshory-development`, base `18679a9`; continue tracking each commit. |
| Frontend dependencies | Reviewed dependency tree, high/critical audit resolved or exception, deterministic lock | blocked: npm missing; no npm lock tracked. Install supported Node/npm, generate lock deliberately, run `npm audit`. |
| Rust dependencies | Reviewed advisories and licenses, deterministic lock | blocked: Cargo missing; no Cargo.lock tracked. Generate lock and run `cargo audit` in supported environment. |
| Frontend build/tests | `npm run build`, `npm test` | not run successfully: npm executable unavailable. |
| Rust tests/format | `cargo test --manifest-path src-tauri/Cargo.toml`, `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` | not run successfully: cargo executable unavailable. |
| IPC/security | Audit all Tauri commands, argument mapping, capabilities, CSP, path checks, external-process bounds, AI data/credential behavior | source review incomplete; repeat after implementation. |
| Migrations/upgrades | Fresh catalog and every supported prior schema, metadata/relationships preserved, backup before upgrade | migrations 001–021 and some regressions exist; execute full matrix and failure cases. |
| Scan/library | Local and UNC roots, offline/reconnect, cancellation, overlapping roots, monitoring/scheduling, malformed paths, large libraries | not runtime-verified. |
| Formats/archives | Every advertised format and sidecar behavior; malformed input; traversal, symlink, decompression/entry/output/time limits; archive mutation and concurrent extraction/cache clearing | code contains bounds; full fixture/adversarial matrix outstanding. |
| Backup/restore | Valid/invalid/old backups, copy/validation failure injection, disk-full, retained safety snapshot and recovery procedure | implementation exists; failure injection not run. |
| Geometry duplicates | exact hash; transform invariance; mirror distinction; tessellation changes; degenerate/unrelated; candidate precision; progress/pause/cancel/cache invalidation; review and undo | partial implementation; required fixture and false-positive measurement outstanding. Similarity must remain review-only. |
| Physical organization | Plan is read-only; conflicts reviewed; copies verified before any approved removal; journal and undo; disposable data only | not implemented. Do not enable any destructive operation before A3 acceptance. |
| Performance | Run `scripts/benchmark_catalog.py --models 10000`, `100000`, `500000`; record host, times, DB size; separately measure actual app scan/search/startup/render/memory | not run; synthetic script is not real runtime evidence. |
| Windows install/update | Clean install and 1.1.2 upgrade, EXE/MSI, rollback, data preserved, WebView2, updater signature and manifest | workflow exists; no artifact/runtime evidence. Requires Windows runner and external signing configuration. |
| AI worker | Reproducible install/update/uninstall; auth; job persistence/cancel/retry; checksums; limits; two T4 devices tested separately; OOM/restart/offline | not implemented. No production deployment. |
| AI tools/templates | One end-to-end validation per requirement and each reference/additional template; representative outputs, license and provider/hardware matrix | not implemented; catalog rows are planned. |
| Accessibility/offline | keyboard/screen-reader/light-dark checks; existing library works without AI service or network | not verified. |
| Release candidate | Version update, clean commits, candidate artifacts/checksums, notes and manual gates clearly separated | not ready. Draft-only candidate workflow exists; production publish requires approval. |

## External/manual gates

- This execution environment has Node but not npm, Cargo, or Rust; Windows packaging, installer upgrade/rollback, and real WebView2 testing need a suitable Windows runner.
- The Proxmox/Tesla T4 hardware and CUDA/PyTorch stack have not been accessed. Verify each 16 GB GPU independently; do not assume 32 GB pooled memory.
- Signing credentials and production update manifests are external gates. Do not generate, store, or embed production secrets here.
- Slicer, print-color and commercial model licenses require representative validation/review before release claims.
