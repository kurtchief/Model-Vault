# Post-implementation validation plan

Revision: 2026-12-14. This remains an open acceptance plan. Local baseline commands could not launch because npm and Rust/Cargo are missing; PR CI subsequently passed a subset of the gates. See the execution record below and [implementation audit](IMPLEMENTATION-AUDIT.md). Do not mark a row verified until exact commands, environment, output and commit are recorded in [progress](PROGRESS.md).

## Execution record

| Gate / command | Environment and revision | Result |
|---|---|---|
| `npm install --no-audit --no-fund`; `npm run build`; `npm test` | GitHub Actions `windows-latest`, Node 22, PR head `beb21ca0ded1e99951225e97080851b2c167c492`, run [49325456422](https://github.com/kurtchief/Model-Vault/actions/runs/49325456422) | Passed; build completed; Vitest: 28 tests across 8 files, including 9 geometry tests. Six known negative shapes yielded 0 candidates at the 80% threshold; this is not a corpus false-match rate. This does not replace installer/runtime validation. |
| `cargo test --manifest-path src-tauri/Cargo.toml` | GitHub Actions `windows-latest`, stable Rust, same PR head and run | Passed: 26 tests, 0 failed. `cargo fmt -- --check` was not part of this run. |
| `npm audit --audit-level=high` | GitHub Actions Ubuntu 26.04, PR head `beb21ca0ded1e99951225e97080851b2c167c492`, run [49325456374](https://github.com/kurtchief/Model-Vault/actions/runs/49325456374) | Passed at the configured high-severity threshold. No npm lockfile is tracked; workflow used `npm install`. |
| `cargo generate-lockfile`; `cargo tree --target x86_64-unknown-linux-gnu --invert <crate>` for all six warnings; `cargo audit --file src-tauri/Cargo.lock` | GitHub Actions Ubuntu 26.04, same PR head and audit run | Dependency trace step and audit command passed. Trace found direct `chrono`, GTK/Tauri paths for `glib` and `proc-macro-error`, and `tauri-plugin-single-instance` paths for zbus/zvariant warnings. Audit still emitted six warnings; generated lock was not committed. |
| Expanded OFF/STL/OBJ/PLY geometry fixture; algorithm-version cache plumbing plus size-change invalidation/reindex Rust fixture; worker cancellation, deadline and unreadable-message lifecycle tests | Local commits `bb99cd6`, `7e876b5`, `d503e7e` and `8b8a853`; no npm, Cargo, or installed package dependencies are available | Not run. Latest successful CI predates these changes. `npm test`, `npm run build`, `cargo test --manifest-path src-tauri/Cargo.toml`, and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` could not start because their executables are absent. Run them in a provisioned environment before counting these changes as evidence. |
| Migration 022, source-content SHA-256 verification, same-size/same-timestamp geometry and exact-hash cache invalidation, worker failure-hash propagation, subdivision levels 2/4/8, and source-hash unit tests | Local commits `028c6282fd1d8a1c9e5793d12d8aecfe143bf2bd`, `36c7bb065cedd98862d057365aa373ea1c00f145`, `15b7b18` and `bcbe7ec662a59299588d546d901ec6e746543a1a`; local environment | Not run: Vitest did not run because npm is unavailable. Direct Node WebCrypto known-answer command returned the expected SHA-256 for `abc`; this is not the Vitest suite result. `cargo test --manifest-path src-tauri/Cargo.toml` and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` stopped before execution because Cargo is unavailable. `git diff --check` passed before commit. Verify migration upgrades and rehash behavior in Windows CI; measure scan-time cost. |
| Geometry failure cache requires exact source identity and remains retryable without it | Local commit `cf15f95`; Node 24 `node:sqlite` and `--experimental-transform-types` smoke checks | All 22 migration SQL files executed in sequence and produced schema columns for source identity. An in-memory catalog accepted the current failure-insert SQL and persisted the supplied hash. Four direct helper checks passed (valid lowercase SHA-256; uppercase, empty, and missing values rejected). These checks do not replace the suites. Rust helper and Vitest tests were added but not run: npm and Cargo are unavailable. `git diff --check` passed before commit. |
| Read-only A3 file organization planner and its three Windows path/collision unit tests | Local commit `c673bd1ce0da7b27321fff8e6148a98a7da07fc6`; local environment | Not run. The tests are committed but Cargo is unavailable; no frontend build was run after this change. `git diff --cached --check` passed at commit time. Verify in Windows CI before treating the plan behavior as tested. |
| Installer build/install/upgrade/rollback, catalog migrations, archive abuse, restore failure injection, formats, performance benchmarks and runtime checks | Not run | Open; see gate list below and [progress](PROGRESS.md). |

## Build gates
- Install dependencies, TypeScript build, Vitest, cargo test, Tauri Windows installer build.
- Review npm and cargo audit results; resolve high/critical issues or document exceptions.
- Check every registered IPC command against frontend arguments and return types.
- Check format/lint commands supported by the repository; do not add a linter or suppress diagnostics just to produce a pass.
- Review the absence/presence of package and Rust lockfiles. Resolve dependency versions and licenses in a provisioned environment before release.

## Functional gates
- Fresh catalog and upgrades from every migration-supported schema; preserve asset IDs, metadata, relationships, favorites, collections, print history, companions, thumbnails, geometry review and backup data. Verify future-schema rejection.
- Local and UNC source scans; offline/reconnected roots; incomplete scans; cancellation during normal work; overlapping roots; hidden/reparse/symlink paths; changed, empty and malformed archives; monitoring storms; schedule and pause/restart behavior.
- Every advertised model format plus malformed/truncated fixtures; self-contained and missing sidecars; unsupported external resources; thumbnail invalidation; worker deadlines; CSP compatibility for PDF, WebAssembly, workers and WebGL/WebView2.
- Search, tags, favorites, collections, saved searches, folder navigation, exact duplicates and approximate geometry. Ensure approximate matches never trigger automatic merge. Test transformed, uniformly scaled, rotated, mirrored, retessellated, degenerate and unrelated meshes; report candidate precision and false-match counts.
- Duplicate review decisions persist; metadata copy/undo is reversible; conflicting text/quantities are retained; later edits prevent unsafe undo; archive/member/folder comparisons clearly identify evidence and limitations.
- Printer profiles, six orientation checks, slicer invocation without shell interpolation, spool reconciliation/corrections, print history, companions, versions and custom thumbnail paths.
- ZIP/7Z/RAR traversal, absolute paths, links/reparse points, oversized entries and aggregate expansion, process timeouts/output caps, changed files, duplicate names, interruption, concurrent extraction/cache clearing, missing 7-Zip and network roots.
- Restore valid, invalid, corrupt and older backups; inject copy/validation failure and disk-full; verify the original catalog, safety snapshot, quarantine/recovery steps and retained applied backup.
- Physical organization: read-only flat/project plan, source metadata changes, path-rule/collision review, symlink/reparse rejection, and proof that planning creates no files. Before enabling copy: explicit approval, copy-only operation, cross-volume checksum/metadata verification before any approved removal, network loss, permission denial, disk-full, interruption at every journal boundary, recovery and undo using disposable libraries only.
- Existing local AI metadata features: explicit user initiation, metadata-only scope, local/remote endpoint validation, HTTPS credential rule, request limits, cancellation and failure reporting.

## Performance gates
Run scripts/benchmark_catalog.py for 10000, 100000 and 500000 models. Record hardware, timings and database size. Separately measure actual app startup, scanning, search latency, thumbnail generation, memory and CPU with representative files and network shares. Check idle/background resource use and repeated viewer open/close. Establish acceptance thresholds from measurements before release.

Benchmark command examples: `python scripts/benchmark_catalog.py --models 10000`, `--models 100000`, and `--models 500000`. Run only against this synthetic script, never the user's live catalog. The synthetic SQL benchmark does not substitute for real app timings.

## Release gate
Do not declare production readiness until build, security, migration, recovery and runtime checks pass. Record failures and fixes with reproducible steps.

- Build EXE and MSI on a clean Windows runner; install fresh and upgrade from the latest supported version. Verify app-data/database identity, settings, all relationships, preservation of originals, shortcuts, uninstall behavior and rollback.
- Exercise WebView2 worker/WASM/WebGL/PDF paths on supported Windows versions. Verify signed update manifest, updater signature validation, backup-before-update and failure rollback. Record Authenticode status separately; do not include private keys in the repository or client.
- Retain candidate installers/checksums as CI artifacts; do not publish a production release without approval.
- Before Meshory release, add per-tool and per-template acceptance, local and remote service authentication, resource limits, artifact checksums, license notices, accessibility, offline library behavior, provider/hardware compatibility and GPU/OOM/restart results.
