# Implementation audit

## Snapshot

- Audited: 2026-12-14 (America/Chicago).
- Upstream: `https://github.com/kurtchief/Model-Vault`, default `main` resolved with `git ls-remote` to `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`.
- Starting tree: clean `main`; dedicated branch created as `codex/meshory-development` from that exact commit.
- Application version: 1.2.0 in `package.json`, `src-tauri/Cargo.toml`, and `src-tauri/tauri.conf.json`.
- Stack: Tauri 2, React 19/TypeScript, Rust, SQLite, Three.js. Frontend has Vitest tests; Rust has inline unit tests; Windows validation and packaging workflows exist.
- Nested agent instructions: `rg --hidden --files -g AGENTS.md` found only root `AGENTS.md`.
- Lockfiles: no `package-lock.json`, npm shrinkwrap, or `src-tauri/Cargo.lock` is tracked at baseline. Dependency ranges and the generated Rust lock state therefore require release/security follow-up.

## History and implementation evidence

`README.md` contains an implementation journal for phases 1–10, v1.1 background/thumbnail/relocation work, a proposed safe-file-management v1.9, and later v1.2 work. Git history contains ten ordered v1.2 milestone commits (geometry fingerprint persistence through integration/regression follow-up) and earlier implementation commits. Phases 1–10 are largely represented in source, but README claims are not equivalent to a verified release. `docs/v1.2-release.md` explicitly calls the build a candidate and identifies no 3MF geometry fingerprint, no automatic physical cleanup, manual duplicate analysis, and archive/hash caveats.

The historical README also records known functional limits that remain relevant during validation: scan cancellation cannot interrupt a blocked network call; search uses ASCII case-folding rather than full Unicode/FTS; external OBJ/FBX sidecars and some GLB/KTX2 assets are unsupported; OFF triangulation assumes convexity; scheduled/background jobs do not form one durable resumable queue; interrupted scans restart rather than resume at a file cursor; manual interrupted scans require a manual restart; and Windows tray, hidden WebView workers, WebView2/WASM/PDF, format fixtures and installer behavior need runtime checks. Folder monitoring events are in memory and continuous changes may defer scans. These items must be tested and either fixed or retained as explicit limitations.

Current schema migrations 001–022 cover catalog, scan, archive, printing, organization, semantic embeddings, power, hardening, cache, scheduler, archive state, recursion, thumbnail jobs, relocation history, model sets, reconnect undo, geometry fingerprints, archive hashes, duplicate review, and geometry source-content hashes. Tests are present in `tests/`, frontend `src/*.test.ts`, and inline Rust modules. Their presence does not establish successful execution.

## Original phase audit

The phase boundaries below follow the historical commit subjects and the detailed README journal, then compare the claims with current source. “Implemented, unverified” means the capability exists but its acceptance gate has not been demonstrated; later CI coverage does not stand in for the listed runtime and failure cases.

| Phase | History evidence | Current implementation evidence | Status and remaining acceptance |
|---|---|---|---|
| 1 — desktop/catalog foundation | `0b2c963`, `9fb6a43` | Tauri 2 shell, React routes, SQLite initialization, WAL/foreign keys, schema migration and source settings | Implemented, unverified. Check clean startup, fresh catalog, schema upgrades and preservation of original files on Windows. |
| 2 — scanning/indexing | `7eaae5a` | `scanner.rs`, `scan_jobs`, paged library queries, source recursion, per-source schedules | Partial. Cooperative cancellation cannot interrupt a blocked OS/network call; test UNC outage, partial scans, recovery, overlapping roots, cancellation and large libraries. |
| 3 — gallery/preview | `4db64b9` | `Library.tsx`, `preview.rs`, Three.js viewer, thumbnail queue/cache/workers | Implemented, partial. Verify WebView2/WebGL/WASM/PDF fallback, repeat open/close, memory bounds and every advertised format. |
| 4 — organization/search | `83a5c0f` | `organization.rs`, tags, collections/model sets, favorites, metadata, saved filters and folder tree | Implemented, partial. SQLite `lower` search is ASCII-only and FTS/full Unicode search is deferred; test large catalogs, filter semantics and relationship retention. |
| 5 — duplicates/archive handling | `0c3a852`, `c775c20`, `5563975` | Exact file hashes, archive listing/indexing/extraction, archive-member hashes and folder-content reports; A1 geometry candidates | Partial. Archive safety/resource and 7-Zip availability remain unverified. Local follow-ups check indexed snapshots around ZIP/external extraction and preview reads, validate ZIP inspection paths, and clean partial extracted/export files; Rust tests are unrun. Archive member indexes/hashes still key on size/timestamp, leaving a same-size/same-timestamp replacement invalidation gap. Folder reports are not complete equivalence proofs. Geometry is tracked separately below and is review-only. |
| 6 — CAD/format support | `e531c00`, `8855aa9` | `Formats.ts`, `Cad.worker.ts`, Open Cascade WASM, STL/OBJ/PLY/3MF/AMF/GLB/GLTF/FBX/OFF/STEP/IGES preview paths | Partial. External OBJ/FBX material sidecars, external GLB resources, KTX2/Basis and all format fixtures remain open; OFF triangulation assumptions need tests. A local A1 follow-up now indexes 3MF candidates with a bounded ZIP preflight and a cross-format triangle fixture; tests have not run. |
| 7 — printing | `1ca98bd`, `aea616b` | Printer profiles, slicer launch, spool inventory, print history, axis-aligned orientation checks, multi-spool reconciliation | Implemented, unverified. Estimates and printer state are manual; no printer telemetry or auto-print. Validate Windows process invocation, accounting rollback and representative slicers. |
| 8 — metadata/backup/semantic tools | `1156477`, `a221473`, `70e550b` | Companion/version links, custom thumbnails, batch metadata, backup/restore/portability, semantic metadata index and AI suggestions | Partial. A local follow-up adds temporary-file cleanup for failed scheduled backup and restore staging operations, with a cleanup-guard unit fixture that is unrun. Semantic features do not analyze geometry. Test restore failure injection, path remapping, secrets/consent boundaries, large indexes and preservation of relationships. |
| 9 — hardening/background services | `02f6fd0`, `3933382`, `3cf44f4`, `8dd20d8`, `da5a725`, `6b33d4b`, `0a50a6f` | Migrations 009–018, integrity checks, schedules, persistent thumbnail failures/cache, archive bounds, CSP, startup safety snapshots, recovery and diagnostics | Partial. Unit suites and run #77 provide limited evidence; Windows service behavior, hidden rendering, interrupted operations, security/CSP and failure recovery still need runtime acceptance. |
| 10 — deployment/update foundation | `104721e`, `2e0eebc`, `31598db`, `3145d56` | Windows packaging scripts/workflows, native pickers, migration snapshots, updater checks and signed-draft workflow | Partial. No release or tag exists. Signing, installer install/upgrade/rollback, manifest verification and Authenticode are open. Candidate tag version mismatch was corrected locally in `783b862`; workflow execution is unverified. |

### Subsequent v1.x work

The README journal records v1.1 thumbnail persistence and worker parsing, conservative relocation/reconnect, scheduled backups, tray/startup, shared pause and activity summaries, recovery, and SQLite cache maintenance. Current source evidence appears in [FEATURE-INVENTORY.md](FEATURE-INVENTORY.md); gaps include restart/runtime validation, an incomplete unified durable job queue, retry/recovery cases, offline/UNC behavior and large-library measurements. The v1.8 release-readiness plan remains open. Proposed v1.9 physical file management now has a local read-only planning slice in `file_operations.rs` and `FileOrganizationPlanner.tsx`: selected assets can be planned into a flat destination or project folder, with name sanitization, source identity checks and conflict reporting. It performs no physical file operation and has not been tested. Persistence, explicit approval, verified copy, operation journal and recovery/undo remain open before any file removal is considered.

## Recovered v1.2 milestone definitions

The ten original v1.2 milestone titles were recovered from `git log` on the upstream history. The commit subjects define the intended scope; acceptance evidence below is checked against current source and the CI results recorded later in this audit.

| Original commit and title | Current evidence | Status, verification and next action |
|---|---|---|
| `7059dc9` — persistent versioned geometry fingerprint schema | Migrations 019/022; `geometry_analysis.rs`; `GeometryFingerprint.ts`; `scanner.rs` | Partial. Version 1 and file identity fields persist. Local follow-up propagates the frontend algorithm ID into Rust persistence and uses one active Rust version in candidate, match, similarity, reference, progress, and failure queries. Migration 022 adds source-content SHA-256 and clears legacy results once; successful and failed analyses retain the source hash; save operations verify it against the current path; scans invalidate geometry and exact-hash caches when same-size/same-timestamp content changes. Rust fixtures cover version selection, migration reset, and same-metadata replacement, but are unrun. Verify upgrades, repeated scan behavior, and full runtime operation on Windows. |
| `619580b` — invariant triangle candidate fingerprints and worker foundation | `GeometryFingerprint.ts`; `GeometryAnalysis.worker.ts`; geometry Vitest suite | Partial. Transform, mirror, subdivision and degenerate fixtures pass; six nonidentical shape fixtures produced 0/6 candidates at 80% in Windows CI run #77. Broaden retessellation and candidate false-positive measurements. |
| `25bd790` — persistent cross-format geometry analysis and candidate browsing | `geometry_analysis.rs`; `GeometryDuplicates.tsx`; parsers for STL/OBJ/PLY/OFF/3MF | Partial. Equivalent OFF/STL triangle test passed in the latest CI baseline; local follow-ups add OBJ/PLY parser coverage, 3MF archive structure/bounds fixtures, candidate inclusion for 3MF, and a preflight cap of 128 MiB expanded ZIP data and 4,096 entries. These additions have not run. ThreeMFLoader parsing requires a browser test because the current Node test environment has no `DOMParser`. Candidate cache is keyed by active version, size, timestamp, format, and source-content SHA-256; scans rehash cached records to detect same-metadata replacements. Verify all format fixtures and stale-cache cases. |
| `5e2fcb2` — bounded reference-model similarity search and histogram overlap scoring | `geometry_similar`, `histogram_score`, paged UI search | Partial. Rust histogram bounds test passes; query pages are bounded. The small six-negative fixture set reports 0/6 at the 80% threshold, not a corpus-wide rate. Measure score precision/false positives on representative libraries and keep scores labeled as heuristics. |
| `a6613e4` — archive member hashes and indexed folder content comparison | Migration 020; `archive_duplicates.rs`; archive duplicate UI | Implemented, unverified. Hashes use exact indexed bytes; folder reports deliberately do not prove full folder equivalence. Run archive mutation, traversal/resource, missing-index and malformed-input cases. |
| `232633c` — selectable side-by-side duplicate review and indexed file details | `DuplicateReview.tsx`; `duplicate_review_details` in `duplicates.rs` | Implemented, partial. Source displays file/catalog details and safe-preview state; CI compiles/tests. Verify two-file review on Windows and unavailable/malformed preview paths. |
| `1d06293` — explainable keeper recommendations with metadata and package safeguards | `KeeperRecommendation.ts`; `KeeperRecommendation.test.ts`; review UI | Implemented, partial. Four recommendation tests passed. Review edge cases for package formats, differing hashes, linked records and incomplete metadata; recommendation must not authorize deletion. |
| `1ba92f4` — persistent duplicate review decisions and reversible metadata copy | Migration 021; `duplicate_review.rs`; review action UI | Implemented, partial. Rust suite passed; preserve original files. Run end-to-end persistence, conflict retention, undo and later-edit protection on Windows. |
| `cc2bd69` — geometry diagnostics, persistent failures, pause and coordinated processing pace | `geometry_analysis.rs`; `GeometryDuplicates.tsx`; `GeometryAnalysisClient.ts`; worker timeout and activity coordination | Partial. A local follow-up now terminates an active worker on cancellation/unmount and adds cancellation/deadline unit tests; these additions are unverified. End-to-end retry/progress/pause/resume and scan pacing remain open. |
| `8d5a219` — integration fixes, migration and metadata regression coverage, package 1.2.0 candidate | Migrations 019–021; app version metadata 1.2.0; frontend/Rust regression suites | Candidate only. Latest recorded CI passed 28 frontend tests and 26 Rust tests; Windows installer, upgrade/rollback, full migration matrix, security and runtime gates remain open. |

The source release notes in `docs/v1.2-release.md` record that the 1.2.0 candidate deferred physical cleanup, 3MF geometry fingerprinting, automatic geometry analysis, and claims of tessellation-independent matching. A local follow-up now adds bounded 3MF geometry analysis and manual candidate browsing; it remains unverified and does not change the historical 1.2.0 release record. Physical cleanup and tessellation-independent matching remain unimplemented claims.

Detailed evidence and gaps are in [FEATURE-INVENTORY.md](FEATURE-INVENTORY.md). At a high level, the v1.2 library core is broad; A1 is partially implemented and lacks representative false-match evidence; A2 has substantial features but runtime/recovery/scale validation is incomplete; A3 now has an unverified read-only plan preview, while copy execution, journaling, recovery and undo are absent; A4/A5 have not passed their gates. PR CI later verified the frontend build/tests and Rust tests, but it does not cover the full release gates. Meshory B1–B16 has not been implemented. B0 research is recorded in [TEMPLATE-CATALOG.md](TEMPLATE-CATALOG.md).

## Baseline commands and results

| Command | Result |
|---|---|
| `git status --short --branch` | clean `main` at start; branch creation then succeeded on `codex/meshory-development`. |
| `git ls-remote origin refs/heads/main` | `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c refs/heads/main` (matched checked-out `origin/main`). |
| `node --version` | `v24.24.0`. |
| `npm test` | Could not start: `npm` is not recognized. |
| `npm run build` | Could not start: `npm` is not recognized. |
| `cargo test --manifest-path src-tauri/Cargo.toml` | Could not start: `cargo` is not recognized. |
| `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` | Could not start: `cargo` is not recognized. |
| Python benchmark / audit | Not run; only the WindowsApps Python execution alias was found, not a confirmed interpreter. |
| Windows installer / runtime | Not run in this environment. Workflows exist under `.github/workflows/`. |

These local baseline attempts are environment blockers, not successful checks and not evidence of code test failures. Later CI evidence is recorded below. The development branch is based on the unchanged upstream commit; subsequent audit and test commits are local branch work.

## CI verification since the local baseline

On PR head `beb21ca0ded1e99951225e97080851b2c167c492`, Windows validation run [#77](https://github.com/kurtchief/Model-Vault/actions/runs/49325456422) passed `npm install --no-audit --no-fund`, `npm run build`, `npm test`, and `cargo test --manifest-path src-tauri/Cargo.toml`. Vitest reported 28 tests across 8 files, including 9 geometry tests; six known nonidentical-shape negatives yielded 0 candidates at the default 80% threshold. Rust reported 26 tests, 0 failed. This is a small fixture sample, not a representative corpus false-match rate. Formatting, installer packaging/runtime, and the full validation plan remain unverified.

Dependency audit run [#72](https://github.com/kurtchief/Model-Vault/actions/runs/49325456374) on the same head passed `npm audit --audit-level=high`, the new Rust advisory-path trace and `cargo audit --file src-tauri/Cargo.lock`; the latter still reported six warnings. The trace confirmed `chrono` is a direct dependency, GTK/Tauri paths for `glib` and `proc-macro-error`, and `tauri-plugin-single-instance` paths for `zbus_names`, `zvariant`, and `zvariant_derive`. See [RELEASE-CHECKLIST.md](RELEASE-CHECKLIST.md) for exact paths and actions. No npm lock or Cargo lock is committed, so dependency resolution is not reproducible. The Linux tree trace does not resolve or establish Windows-target reachability for those transitive chains.

## Risk and issue register

1. **Local toolchains unavailable:** no npm or Rust/Cargo executable; CI verified build and tests, but formatting and local packaging/runtime checks remain open.
2. **Reproducibility and audit warnings:** frontend package ranges are not backed by a checked-in npm lock; Rust dependencies are not backed by a checked-in Cargo lock. Audit reported six warnings (see release checklist). Identify viable upgrades or document target-specific limitations; generate and review committed locks in a fully provisioned environment.
3. **Geometry evidence:** existing signatures and similarity are heuristic. The initial mirrored, degenerate, subdivided, transformed, unrelated, and cross-format fixtures pass in CI. Add broader retessellation cases and measure candidate precision on representative fixtures. Never merge automatically.
4. **Copy execution and recovery absent:** extend the unverified A3 read-only preview only after plan review covers conflicts and symlinks/reparse points; keep copy-only operations behind explicit approval, verify cross-volume transfers, and journal interruption, network loss, disk-full, recovery and undo using disposable fixtures.
5. **Release gates open:** validation plan has not been executed; signing, updater manifest, installer upgrades/rollback and benchmarks remain unverified.
6. **Meshory not present:** avoid claiming the existing catalog metadata assistant is an AI Studio. Engines, deployment, GPU compatibility, licenses and reference acceptance remain research/implementation work.

## Resume order

Read `AGENTS.md`, this audit, and `docs/PROGRESS.md`; verify branch/status; continue A1 and A2 evidence and implementation. Use CI for npm/Rust tests while local toolchains remain unavailable. Keep formatting, A4/A5 and security gates open until actual evidence is collected. Proceed to isolated Meshory work only under the explicit provisional-baseline condition in `AGENTS.md`.
