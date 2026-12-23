# Release checklist

## Stage A functional baseline, 2026-12-23

**Functional completion gate: closed. Production release acceptance gate:
open.** The user approved transition to Stage B with outstanding external
acceptance recorded separately. Preserve all existing Meshory work. This is
not a production-readiness claim or release approval. See
`STAGE-A-BASELINE.md`.

| Requirement | Current status |
|---|---|
| Original Model-Vault functional requirements and ten v1.2 milestones | 19/19 finite functional packages complete. Functional gate closed by explicit user approval. Provisional baseline commit `26e9dcee84b84681184d977c505b4601a525af21`, version 1.2.0, local ref `codex/model-vault-stage-a-provisional-1.2.0`. |
| Library management and safe physical file management | Original functional packages are implemented and have regression coverage. Real mapped-share outage, ACL, junction/reparse-point and full-volume acceptance remain open in the external checklist. |
| Automated regression tests, frontend build and Rust production build | Current locked offline Rust suite: 216 passed, eight optional/network diagnostics ignored, plus one MockRuntime event test. Vitest: 146 tests across 42 files; frontend production build, IPC/CSP, STEP/IGES checks, Cargo check, formatting and Clippy passed (six existing warnings). Clean committed snapshot `2c0c80a` built successfully with the Windows Tauri no-bundle configuration. |
| Critical security and data-integrity defects | No critical automated regression currently reproduced. Restore, archive and operation-journal failure-injection regressions passed in the latest locked Rust suite. Real power-loss and full-volume acceptance remain open. |
| Database migration and recovery tests | Migration, backup/restore failure injection, first-install restore rollback and child-process recovery regressions passed in the latest locked Rust suite. Real abrupt power-loss and full-volume acceptance remain open. |
| Usable isolated Windows preview | Clean committed-source preview is checksum-verified at `artifacts/preview/ModelVault-Preview-StageA-2c0c80a.exe` (24,782,336 bytes, SHA-256 `0C37E6AB255AD750F45B5DCDD877E61B6FE18B5DE7AA7FAD918A7793B9F9F017`). It uses the separate `app.modelvault.preview` identifier. It launched in the current Windows profile, reported its isolated catalog directory, and displayed zero models with no source configured. Clean-profile WebView2 and broader desktop acceptance remain open. |
| Available installer packages | Unsigned MSI and NSIS preview installers were generated from clean Stage A snapshot `2c0c80a` using Tauri CLI 2.13.1, WiX 3.14.1.8722 and NSIS 3.13. Their sizes and SHA-256 values are recorded below and in `DEVELOPMENT-PREVIEW.md`. Package metadata checks passed. Elevated MSI administrative extraction passed and confirmed the embedded app is ModelVault Preview 1.2.0. No installer has been executed. Clean install, upgrade, rollback, uninstall and reinstall checks remain open. Older v1.2.0 packages remain preserved separately. |
| Reviewed development commits and GitHub Actions | At baseline establishment, commit `26e9dce` was synchronized with zero unpublished commits; draft PR #1 was current. Windows validation #105 and Dependency audit #100 passed on `6da8325`, including Node.js 22 frontend validation. Later baseline commits are documentation-only. |
| Standalone Stage A baseline commit | Provisional functional baseline established at `26e9dcee84b84681184d977c505b4601a525af21`; production acceptance remains open. |

Hardware, network-share, signing, installer-tool and manual desktop acceptance
may remain outstanding only where they require unavailable external resources.
These gates do not excuse missing functionality that can be implemented in the
current environment. Record Stage A implementation, automated validation and
external acceptance as separate measures in `PROGRESS.md`.

Historical core validation checkpoint, 2026-12-17, at documentation commit `c6c794f371a1491b0e2ed53c052d5bf6e045ab21` and application source/test commit `6ed09c4e124874abfbf20a55728fe6de9d0ecd9c`. Node 26.15.0/npm 11.21.3 passed all 132 Vitest tests across 36 files, production build, IPC/CSP and argument checks, STEP/IGES smoke checks and offline npm audit. Locked offline Windows Rust validation passed 174 unit tests, eight opt-in diagnostics ignored, one MockRuntime event test, formatting, all-target check and Clippy correctness gate. Clippy retained six existing warnings. Python 3.12.16 passed 49 Studio service tests and compileall. `npm.cmd run tauri -- build` compiled an unsigned v1.2.0 executable of 24,414,720 bytes with SHA-256 `39B289695885522BF9FABE08500783DF82CF4FE46C983C54285B434C29C9B424`; NSIS packaging failed when the bundler could not resolve GitHub to download its tool. No installer was produced. This does not satisfy clean-install, upgrade, rollback, WebView2 or signing checks.

Current release posture: **implementation candidate only; not production-ready**. Version 1.2.0 source exists; no signed or runtime-validated installer was produced in this work session.

## Current committed-source Windows build, 2026-12-19

`npm.cmd run tauri -- build --no-bundle --config
src-tauri/tauri.preview.conf.json` passed from clean committed snapshot
`2c0c80a0742e68e95bf30b77082735d87a859153`, excluding uncommitted local Studio
edits. The unsigned v1.2.0 executable is 24,782,336 bytes with SHA-256
`0C37E6AB255AD750F45B5DCDD877E61B6FE18B5DE7AA7FAD918A7793B9F9F017`. A
checksum-matched copy is preserved as the isolated preview listed above; the
previous protected executable remains preserved. No installer was generated.
The preview has launched and confirmed isolated catalog startup in the current
desktop profile. The same clean source snapshot produced an NSIS preview
installer at `artifacts/preview/ModelVault-Preview-StageA-2c0c80a-setup.exe`
(8,969,145 bytes, SHA-256
`8EA488788953FA5BE0155115445776BF3777F93BF1F150E613FFDBC92CE684A0`) and an
MSI at `artifacts/preview/ModelVault-Preview-StageA-2c0c80a.msi` (12,455,936
bytes, SHA-256
`2AE3BFC96CA3E7C7CFD8C40BC61D15304F8EFB8E8C89C05A6C3449CD96C79643`). Tauri
CLI was 2.13.1, WiX was 3.14.1.8722, and the NSIS manifest identifies 3.13.
Installer execution, upgrade, rollback, clean-profile WebView2 and external
signing remain open.

### Local installer artifact inventory, 2026-12-18

The existing workspace contains `artifacts/validation/ModelVault_1.2.0_x64_en-US.msi`
(12,324,864 bytes; SHA-256
`8B5148D9A2B89C74E9920709030E2F3F38F9ABEDA1AD1CEE10B0C6C50CC77BD3`) and
`artifacts/validation/ModelVault_1.2.0_x64-setup.exe` (9,118,050 bytes;
SHA-256 `73FEF71F26006B8B0C91E531C579E8D05ED26FBB00C1C3785059AB85C8781EB7`).
Both are dated 2026-12-15. The NSIS executable reports `NotSigned`. The
packages' source commit is unknown, and no installation, upgrade, rollback,
WebView2, or application-runtime check has been run against them. They are
preserved as existing artifacts and are not treated as current release
verification. Generate new packages from the eventual standalone Stage A
baseline when the required bundler tools are available.

## Latest incremental validation, 2026-12-17

The latest implementation checkpoint is source commit `ff18ee459340b5cd4574bad45fad95488ce57891`. Its Python 3.12.16 Studio service suite passed 74 tests in 122.68 seconds. Focused provider-registry and database-maintenance suites passed eight tests, and `compileall` passed. The new regression confirms the authenticated model inventory excludes path-like selected and discovered checkpoint names. This Python-only increment did not rerun frontend, Rust or Tauri gates.

The most recent recorded frontend gate passed 139 tests across 40 files, production build, IPC/CSP and typed-argument checks. The most recent locked offline Rust gate passed 176 unit tests with eight ignored diagnostics plus one MockRuntime event test, along with formatting, all-target check and Clippy. Six existing Clippy warnings remain. The latest no-bundle Windows executable is the unsigned 24,436,224-byte build with SHA-256 `B7C784D7F216AB26A182BEA84E3CA65ADD588B06C5660087FF3FFABF5503DC7A`, built before the Python-only increments. NSIS packaging did not complete and no installer exists. CI on the workflow's Node 22 version, clean install, upgrade, rollback, WebView2, Authenticode signing and updater validation remain open.

## A3 source reparse-point regression gate, 2026-12-17

Test commit `6ee3269` adds a source-directory junction replacement case. The test run could not create the junction because the managed Windows runner denied that operation. It reported a self-skip before exercising the path-safety assertions. The existing destination-junction case also self-skipped for the same reason. The locked offline Rust suite otherwise reported 177 successful test functions, eight ignored diagnostics and one passing MockRuntime event test. Formatting, all-target checking and Clippy passed. Clippy retains six unrelated warnings. Reparse-point behavior remains an external/manual validation gate. The implementation candidate is not production-ready until this and the other release gates are addressed.

## A3 recoverable undo gate, 2026-12-17

Source commit `6a76a5d` adds schema 28 recovery fields for copy undo. The destination is journaled and moved into a same-directory recovery path before post-move content verification. A changed output remains available through the recorded recovery path. Interrupted undo resumes through its prepared or verified phase, and a later destination writer is not removed when recovery completes. Regression and migration tests passed in the locked all-target Windows suite. Backup restore tests initially caught the old schema-27 validation cap. The cap is now 28 and all restore tests pass. Do not mark A3 complete until mapped-share outage, reparse-point, permissions, interrupted transfer, collision, and real disk-full acceptance are complete. The unsigned release executable was built, but MSI packaging is blocked on WiX download resolution.

| Gate | Evidence required | Status / next action |
|---|---|---|
| Source baseline | Clean dedicated branch, upstream base recorded, no user changes lost | branch `codex/meshory-development`, base `18679a9`; continue tracking each commit. |
| Frontend dependencies | Reviewed dependency tree, high/critical audit resolved or exception, deterministic lock | `package-lock.json` is tracked, the Windows workflow uses `npm ci` with Node 22, and CI `npm audit --audit-level=high` passed in run `49325456374`. On 2026-12-16, the current branch lock was rechecked with `npm.cmd audit --offline --audit-level=high` and returned `found 0 vulnerabilities` using the local advisory cache. Re-run workflow gates on the current local range after synchronization is permitted. |
| Rust dependencies | Reviewed advisories and licenses, deterministic lock | `src-tauri/Cargo.lock` is tracked and local tests use `--locked`. CI audit run `49325456374` exited successfully with six advisory warnings (listed below). Dependency paths were traced; review or resolve each warning before release. |
| Frontend build/tests | `npm run build`, `npm test` | At implementation/test commit `1a6d10c`, Node 26.15.0/npm 11.21.3 passed 125 tests across 36 files and `npm.cmd run build`. Same-size changed OBJ MTL, glTF buffer and FBX texture reload behavior has tests. The 3MF inspector validates package bounds before extracting metadata. Interactive previews reject DTD declarations in bounded model and relationship XML before DOM parsing. CAD smoke checks, IPC/CSP and argument checks previously passed. Offline npm audit returned zero vulnerabilities from the local advisory cache. The build retains OpenCascade externalization and large-chunk warnings. The Windows CI workflow pins Node 22 and previously passed 28 tests on PR head `beb21ca0ded1e99951225e97080851b2c167c492`; current-branch CI remains pending.
| Rust tests/format | `cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2`, `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`, all-target check and Clippy | Latest locked offline all-target Windows run passed 174 unit tests, with 8 opt-in diagnostics ignored, and one Tauri MockRuntime integration event-delivery test. Coverage includes archive replacement/interruption/unavailable-root regressions, request-scoped archive indexing and duplicate-member hashing cancellation, streamed ZIP cancellation between members with prior-hash preservation, external 7-Zip cancellation, transaction rollback and bounded cancellation-aware archive-index and duplicate-hash queues, verified member-index reuse and thumbnail preservation on unchanged content, prior-index preservation after cancellation, restore and metadata-merge recovery, offline scanning, thumbnail cache invalidation, stable-hash sharing that blocks concurrent writes and removal, stale exact-hash metadata baseline rejection, atomic batch metadata and text success, stale asset/group rejection, and rollback, malformed archive handling, cancelled and unreadable-directory scan preservation, thumbnail candidate recovery after catalog reopen, relationship lifecycles, companion preservation, same-size/same-timestamp source mutation during copy, interrupted partial-copy recovery after catalog reopen, exact-hash progress serialization and active worker cancellation. Formatting, all-target check and Clippy passed. Clippy reported six existing warnings and no correctness findings. The migration matrix covers schema version 27. An earlier default test build failed while creating the static library under C: disk pressure. Current-branch CI remains pending. |
| IPC/security | Audit all Tauri commands, argument mapping, capabilities, CSP, path checks, external-process bounds, AI data/credential behavior | `npm.cmd run check:ipc` passed static CSP/capability and argument checks. The latest 2026-12-17 check covered 200 literal payloads and 26 typed-helper payloads across 172 registered commands, with zero unresolved dynamic calls. A deliberately invalid helper payload was rejected. Broader path, process-launch, credential and data-flow source review remains incomplete. |
| Migrations/upgrades | Fresh catalog and every supported prior schema, metadata/relationships preserved, backup before upgrade | Migrations 001–027 and upgrade regressions exist. The full local migration matrix passed through schema 27, including the per-location thumbnail revision. Restore tests accept current schema 27 backups. Rollback and failure-injection gates remain open. |
| Scheduled scan recovery | Bounded retries, crash recovery, no retry charge for manual scans, retry reset after success or cancellation | Migration 026 persists a maximum of three retries with 30/60/120-second delays. The current Rust suite covers retry exhaustion, reset after success, cancellation, schedule changes, interrupted scheduled recovery, manual-scan distinction, transactional marker cleanup and catalog preservation. Abrupt process termination and live scheduler runtime remain open. |
| Scan/library | Local and UNC roots, offline/reconnect, cancellation, overlapping roots, monitoring/scheduling, malformed paths, large libraries | not runtime-verified. |
| Formats/archives | Every advertised format and sidecar behavior; malformed input; traversal, symlink, decompression/entry/output/time limits; archive mutation and concurrent extraction/cache clearing | AMF raw XML and ZIP packages have parser fixtures. The AMF preparation path rejects document types, bounds source bytes, ZIP entries and aggregate expanded bytes, and requires exactly one AMF member. Malformed ZIP and DTD regressions passed. Bounded SAX workers now process AMF and 3MF geometry and background thumbnails without DOMParser, including 3MF build/component transforms. Worker thumbnails use a default material and omit embedded material and texture colors. Other format fixtures and runtime checks remain. Migration 023 binds archive caches to source SHA-256. Local regressions cover same-size/same-time replacement, member/hash/thumbnail invalidation, interruption, unavailable paths, traversal and entry limits. Network-root throughput and the full adversarial/format fixture matrix remain open. |
| Backup/restore | Valid/invalid/old backups, copy/validation failure injection, disk-full, retained safety snapshot and recovery procedure | Scheduled-backup validation-failure cleanup, thumbnail exclusion, retention and restore recovery tests pass in the current 174-test Rust suite. Manual disk-full, interrupted-I/O and full migration/rollback validation remain open. |
| Geometry duplicates | exact hash; transform invariance; mirror distinction; tessellation changes; degenerate/unrelated; candidate precision; progress/pause/cancel/cache invalidation; review and undo | The latest 116-test frontend and 174-test Rust suites include OBJ/PLY parsing, algorithm-version cache plumbing, source-content invalidation, cancellation/deadline, same-size/same-time replacement, accessible exact-hash progress, Rust event serialization, active worker cancellation and stale metadata baseline rejection. Six CI negatives and 16 local synthetic negatives produced no candidate at the 80% threshold, but this is not corpus-level false-positive evidence. After reducing redundant path-safety metadata walks, two optimized local synthetic runs measured 26.89–27.98 MiB/s for 256 small files, and two runs measured 182.50–187.18 MiB/s for two 32 MiB files. Warm cache behavior limits these results. They do not verify cold-disk or network throughput. Continue larger-corpus and desktop runtime validation. Similarity remains review-only. |
| Semantic metadata indexing | Persistent profile/fingerprint reuse, changed metadata refresh, provider failures, bounded responses, cancellation and explicit consent | Local mock-provider tests cover in-flight request cancellation and HTTP error reporting. Cache validation covers malformed vectors and accessible progress rendering. The progress command and UI expose current counts. Full locked Rust suite passed 116 tests under the ephemeral test-only rlib configuration. Database tests cover stale/corrupt vector rebuild, transaction rollback and concurrent-refresh preservation. A synthetic in-memory cached scan measured 54,737 rows/second at 500k rows, with disk-backed behavior still open. Remote non-loopback requests require per-action confirmation and HTTPS. Validate the consent flow with real user-provider configuration before release. |
| Physical organization | Plan is read-only; conflicts reviewed; copies verified before any approved removal; journal and undo; disposable data only | A3 planning, copy-only consolidation, verified copy, operation journal, recovery and confirmed undo are implemented with failure-injection tests. The latest focused junction-swap tests self-skipped because Windows denied disposable junction creation, so those assertions remain unverified. An opt-in synthetic share-to-local 16 MiB cross-volume copy/recovery test passed. An opt-in mapped-share permission-denial, retry and undo test passed at 33e831e. Deterministic local competing-writer and same-size/same-timestamp source-change tests passed. Durable undo quarantines and verifies output, and the current checkpoint pins destination ancestors through review and undo while rejecting recovery paths outside the reviewed folder. Whole-share loss, blocked OS reads, real disk-full and broader disposable-library acceptance remain open. The latest no-bundle executable details are in the Windows install/update gate below. Never silently overwrite or delete originals. |
| Performance | Run `scripts/benchmark_catalog.py --models 10000`, `100000`, `500000`; record host, times, DB size; separately measure actual app scan/search/startup/render/memory and archive reads on local and UNC paths | Python and Node SQLite synthetic catalog benchmarks passed at 10k/100k/500k. Node insertion took 0.445/5.690/29.576 s with 2.6/24.4/124.4 MiB databases; query timings are in [validation-plan](validation-plan.md). The local 256 MiB ZIP measured 343.27/311.43/320.12 MiB/s at 64 KiB/1 MiB/4 MiB. A synthetic mapped-folder hash test favored the 64 KiB median but showed a large first-to-warm-read difference. Authorized network fixtures measured 4.290 s for archive replacement/reindex, 0.489 s for an 8 MiB source scan and 2.654 s for 16 MiB copy/checksum verification. These are targeted fixtures, not representative library performance. Actual app UI/startup/render/memory and representative network throughput remain open. |
| Windows install/update | Clean install and 1.1.2 upgrade, EXE/MSI, rollback, data preserved, WebView2, updater signature and manifest | At source commit `417900f`, `npm.cmd run tauri -- build --no-bundle` passed and produced a 24,434,688-byte `modelvault.exe` with ProductVersion/FileVersion 1.2.0 and SHA-256 `F6BBCCB82F0D916A310C599B0E919CFE3AA01F1428AD413B8BB5B29B3B6D3DC4`. `Get-AuthenticodeSignature` reports `NotSigned`. The build retains OpenCascade externalization and large-chunk warnings. `makensis.exe`, `candle.exe` and `wix.exe` are unavailable, so no installer was produced. Clean install, upgrades, rollback, WebView2 and external signing remain open. |
| Windows install/update | Clean install and 1.1.2 upgrade, EXE/MSI, rollback, data preserved, WebView2, updater signature and manifest | Latest source commit `34cb1632ec2adaf3c869677cf0cb26b8ca6a4054` passed `npm.cmd run tauri -- build --no-bundle` and produced an unsigned version 1.2.0 `modelvault.exe`, 24,566,272 bytes, SHA-256 `AD4385F7A0374B0FA32CAF78793F243C01F53EA68966EAA534AB999F536F99BF`. `Get-AuthenticodeSignature` reports `NotSigned`. Existing OpenCascade externalization and large-chunk warnings remain. MSI packaging was not retried because the previous WiX download failed when the isolated runner could not resolve GitHub. No installer was produced. Clean install, upgrades, rollback, WebView2 and external signing remain open. |
| Candidate tag validation | Tag matches package version and is unique; invalid tags fail before packaging; existing tags are rejected before creating a draft | Candidate workflow previously hardcoded `v1.0.0-rc.N` while package version is 1.2.0. The local workflow update validates the package-matched tag and checks for a collision twice; action execution remains unverified. No Git tags or GitHub releases were present at audit time. |
| AI worker | Reproducible install/update/uninstall; auth; job persistence/cancel/retry; checksums; limits; two T4 devices tested separately; OOM/restart/offline | Local service and optional desktop integration are partial. The project Python 3.12.16 environment passed 48 service/API tests after the X05 coaster update using a short repository-local pytest base directory. Four tests failed only with the default sandbox temporary path because Windows could not rename artifacts at that path length. `compileall` passed. Ruff and Black executables are not installed in the environment. Install lifecycle, real GPU inference, two-device scheduling, OOM/restart, remote Linux and hardware compatibility remain unverified. No production deployment. |
| AI tools/templates | One end-to-end validation per requirement and each reference/additional template; representative outputs, license and provider/hardware matrix | Requirements and catalog are inventoried, with some engines and workflows implemented. Reference parity, engine licensing, real outputs and per-template acceptance remain incomplete. |
| Accessibility/offline | keyboard/screen-reader/light-dark checks; existing library works without AI service or network | not verified. |
| Release candidate | Version update, clean commits, candidate artifacts/checksums, notes and manual gates clearly separated | not ready. Draft-only candidate workflow exists; production publish requires approval. |

## External/manual gates

- Current local tools include Node 26.15.0/npm 11.21.3, Rust/Cargo 1.100.1, Visual Studio 2022 C++ Build Tools and Windows SDK 10.0.26100.0. The repository documents Node 22 LTS, so repeat supported-version CI on the current branch. Windows installer upgrade/rollback and real WebView2 testing remain open.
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

Run `49325456374` added `cargo tree --target x86_64-unknown-linux-gnu --invert <crate>` for all six warnings. It confirmed `chrono` is a direct `modelvault` dependency, while the GTK and D-Bus chains above enter through Tauri's Linux stack and `tauri-plugin-single-instance`. The trace does not resolve the advisories or prove Windows-target reachability; the current app bundle lists only `nsis` and `msi`. RustSec describes `chrono` as unmaintained and recommends assessing `jiff` or `time` ([advisory](https://rustsec.org/advisories/RUSTSEC-2026-0543.html)). The `glib` advisory describes undefined behavior in `VariantStrIter` iterator methods and lists >=0.20.0 as fixed ([OSV advisory](https://osv.dev/vulnerability/RUSTSEC-2024-0429)). That workflow generated a lock but did not commit it, so its exact versions are historical evidence only. The development branch now tracks both npm and Cargo lockfiles. Re-run the audits against the locked development branch before release.


## Earlier local Windows build checkpoint, 2026-12-16

At local development commit `f5c232d`, `npm.cmd run tauri -- build --no-bundle` completed and produced version 1.2.0 `modelvault.exe` (24,454,144 bytes, SHA-256 `254868616d50af4a88bc2b0b051d3c972c00224776cae06674fe99bc71bab10b`). Authenticode reports `NotSigned`. This is a build check only. Installer packaging, clean install, upgrade, rollback, updater verification and runtime checks remain open. NSIS and WiX are unavailable in this environment.

The current development artifact was built at source commit `b9dcbe11b09ac4d81c780e94db6bcb9b210af084` with `npm.cmd run tauri -- build --no-bundle`. It is unsigned v1.2.0 `modelvault.exe`, 24,373,760 bytes, SHA-256 `6E6EBC914755B611B8AD1564959986F13BD615E6A64A73FC99DF98AAC28903EE`. Authenticode reports `NotSigned`. This build did not generate an installer and does not verify clean install, upgrade, rollback, WebView2 runtime, updater manifests or production signing. Existing OpenCascade browser externalization and large-chunk warnings remain.
The algorithm 3 development no-bundle build at source commit e41af461b41be582dd0525a2b353a3ec1f867df0 produced unsigned v1.2.0 modelvault.exe, 24,369,664 bytes, SHA-256 A1C2DBCBB69CF56593E070F97F827C3846B0AD42A5F6295D027B6C5DA73F31CA. Authenticode reports NotSigned. This verifies compilation and embedded frontend assets only. It does not verify installer generation, clean install, upgrade, rollback, WebView2 or signing.


## A3 persistent journal discoverability, 2026-12-17

Commit 794f74d keeps all prepared, running, review and undoing file-copy plans visible beyond the 20 most recent plans. Its regression confirms an older interrupted undo can still be found and resumed after 21 newer completed entries. The full all-target Rust suite passed 182 unit tests with eight opt-in diagnostics ignored, plus the MockRuntime event test.

## A3 destination review and undo pinning, 2026-12-17

At source commit `34cb1632ec2adaf3c869677cf0cb26b8ca6a4054`, verified copy review and durable undo hold Windows
destination ancestor handles through path-based operations. The journaled
recovery path must remain in the reviewed destination folder. Two
directory-handle tests and a recovery-path tampering regression passed. The
full locked all-target suite passed 187 tests with eight opt-in diagnostics
ignored and one MockRuntime event test. Four focused junction fixtures
self-skipped because Windows denied junction creation. These results improve
the automated local gate but do not close A3 external filesystem acceptance.
