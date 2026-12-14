# Release checklist

Current release posture: **implementation candidate only; not production-ready**. Version 1.2.0 source exists; no signed or runtime-validated installer was produced in this work session.

| Gate | Evidence required | Status / next action |
|---|---|---|
| Source baseline | Clean dedicated branch, upstream base recorded, no user changes lost | branch `codex/meshory-development`, base `18679a9`; continue tracking each commit. |
| Frontend dependencies | Reviewed dependency tree, high/critical audit resolved or exception, deterministic lock | CI `npm audit --audit-level=high` passed in run `49325456374`; no npm lock is tracked and the workflow uses `npm install`, so dependency resolution is not reproducible. |
| Rust dependencies | Reviewed advisories and licenses, deterministic lock | CI audit run `49325456374` exited successfully with six advisory warnings (listed below); workflow generates but does not track `Cargo.lock`. Dependency paths were traced; resolve or document each warning and pin reviewed dependencies. |
| Frontend build/tests | `npm run build`, `npm test` | Passed in Windows validation run `49325456422` on PR head `beb21ca0ded1e99951225e97080851b2c167c492`; Vitest reported 28 tests across 8 files, including 9 geometry tests. |
| Rust tests/format | `cargo test --manifest-path src-tauri/Cargo.toml`, `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` | Windows CI `cargo test` passed (26 tests) in run `49325456422`; formatting check has not run. |
| IPC/security | Audit all Tauri commands, argument mapping, capabilities, CSP, path checks, external-process bounds, AI data/credential behavior | source review incomplete; repeat after implementation. |
| Migrations/upgrades | Fresh catalog and every supported prior schema, metadata/relationships preserved, backup before upgrade | migrations 001–022 and some regressions exist; execute full matrix and failure cases. |
| Scan/library | Local and UNC roots, offline/reconnect, cancellation, overlapping roots, monitoring/scheduling, malformed paths, large libraries | not runtime-verified. |
| Formats/archives | Every advertised format and sidecar behavior; malformed input; traversal, symlink, decompression/entry/output/time limits; archive mutation and concurrent extraction/cache clearing | Local commits `1065a8e`/`0bd11b4` add catalog snapshot checks around archive extraction/preview and RAII cleanup for partial archive outputs. Archive member cache still needs content-hash invalidation for same-size/same-timestamp replacement. Rust verification is blocked by missing Cargo; full fixture/adversarial matrix remains open. |
| Backup/restore | Valid/invalid/old backups, copy/validation failure injection, disk-full, retained safety snapshot and recovery procedure | implementation exists; failure injection not run. |
| Geometry duplicates | exact hash; transform invariance; mirror distinction; tessellation changes; degenerate/unrelated; candidate precision; progress/pause/cancel/cache invalidation; review and undo | 9 geometry tests passed in CI; the six known nonidentical-shape fixtures produced 0 candidates at 80%. This is not corpus-level false-positive evidence. Local OBJ/PLY parser coverage, active algorithm-version cache plumbing, source-content SHA-256 migration, same-size/same-timestamp invalidation, and worker cancellation/deadline tests have not run. Verify them in Windows CI and broader corpus/runtime acceptance; similarity must remain review-only. |
| Physical organization | Plan is read-only; conflicts reviewed; copies verified before any approved removal; journal and undo; disposable data only | not implemented. Do not enable any destructive operation before A3 acceptance. |
| Performance | Run `scripts/benchmark_catalog.py --models 10000`, `100000`, `500000`; record host, times, DB size; separately measure actual app scan/search/startup/render/memory | not run; synthetic script is not real runtime evidence. |
| Windows install/update | Clean install and 1.1.2 upgrade, EXE/MSI, rollback, data preserved, WebView2, updater signature and manifest | workflow exists; no artifact/runtime evidence. Requires Windows runner and external signing configuration. |
| Candidate tag validation | Tag matches package version and is unique; invalid tags fail before packaging; existing tags are rejected before creating a draft | Candidate workflow previously hardcoded `v1.0.0-rc.N` while package version is 1.2.0. The local workflow update validates the package-matched tag and checks for a collision twice; action execution remains unverified. No Git tags or GitHub releases were present at audit time. |
| AI worker | Reproducible install/update/uninstall; auth; job persistence/cancel/retry; checksums; limits; two T4 devices tested separately; OOM/restart/offline | not implemented. No production deployment. |
| AI tools/templates | One end-to-end validation per requirement and each reference/additional template; representative outputs, license and provider/hardware matrix | not implemented; catalog rows are planned. |
| Accessibility/offline | keyboard/screen-reader/light-dark checks; existing library works without AI service or network | not verified. |
| Release candidate | Version update, clean commits, candidate artifacts/checksums, notes and manual gates clearly separated | not ready. Draft-only candidate workflow exists; production publish requires approval. |

## External/manual gates

- This local environment has Node but not npm, Cargo, or Rust. CI supplied frontend and Rust test evidence; Windows installer upgrade/rollback and real WebView2 testing still need a suitable Windows runtime.
- The Proxmox/Tesla T4 hardware and CUDA/PyTorch stack have not been accessed. Verify each 16 GB GPU independently; do not assume 32 GB pooled memory.
- Signing credentials and production update manifests are external gates. Do not generate, store, or embed production secrets here.
- Slicer, print-color and commercial model licenses require representative validation/review before release claims.

## Rust audit warnings from run `49325456374`

`cargo audit` completed with six warnings; the workflow's exit code is not a clean audit. The advisory database classified five crates as unmaintained and one as unsound:

| Crate/version | Advisory | Finding | Follow-up |
|---|---|---|---|
| `chrono 0.4.46` | RUSTSEC-2026-0543 | Unmaintained; no fixed upgrade reported | Direct dependency used for timestamps, backup naming/retention and tests. RustSec recommends reviewing `jiff` or `time`; migrate only with timestamp compatibility tests. |
| `proc-macro-error 1.0.4` | RUSTSEC-2024-0370 | Unmaintained; no fixed upgrade reported | Linux path: `glib-macros → glib → atk → gtk → Tauri`. Track GTK stack scope and upstream replacement. |
| `zbus_names 4.3.5` | RUSTSEC-2026-0371 | Unmaintained; no fixed upgrade reported | Linux path: `zbus_macros → zbus → tauri-plugin-single-instance`. Check whether the plugin can move to the merged names module in zbus 6. |
| `zvariant 5.15.1` | RUSTSEC-2026-0370 | Unmaintained; no fixed upgrade reported | Linux path: `zbus_macros → zbus → tauri-plugin-single-instance`; assess upstream crate/plugin upgrade. |
| `zvariant_derive 5.15.1` | RUSTSEC-2026-0372 | Unmaintained; no fixed upgrade reported | Linux path: `zvariant → zbus → tauri-plugin-single-instance`; assess upstream crate/plugin upgrade. |
| `glib 0.18.5` | RUSTSEC-2024-0429 | Unsound `VariantStrIter`; advisory fixed at `glib >=0.20.0` | Linux path: `atk → gtk → Tauri`; current bundle targets are Windows NSIS/MSI. Keep a target-specific risk record and verify all supported targets; do not suppress the advisory. |

Run `49325456374` added `cargo tree --target x86_64-unknown-linux-gnu --invert <crate>` for all six warnings. It confirmed `chrono` is a direct `modelvault` dependency, while the GTK and D-Bus chains above enter through Tauri's Linux stack and `tauri-plugin-single-instance`. The trace does not resolve the advisories or prove Windows-target reachability; the current app bundle lists only `nsis` and `msi`. RustSec describes `chrono` as unmaintained and recommends assessing `jiff` or `time` ([advisory](https://rustsec.org/advisories/RUSTSEC-2026-0543.html)). The `glib` advisory describes undefined behavior in `VariantStrIter` iterator methods and lists >=0.20.0 as fixed ([OSV advisory](https://osv.dev/vulnerability/RUSTSEC-2024-0429)). The generated lock is not committed, so these exact versions are evidence for this run only.
