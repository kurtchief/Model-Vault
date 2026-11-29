# ModelVault — v1.0.0 implementation candidate

See [user guide](docs/user-guide.md), [deployment guide](docs/deployment.md) and [validation plan](docs/validation-plan.md). Not a validated production release. Historical development notes follow.

# ModelVault v0.1.0 — Phase 1 Foundation

Local-first Windows 3D model library manager, using Tauri 2, React, TypeScript, Rust, and SQLite.

## Implemented
- Responsive Windows desktop shell with navigation, dashboard placeholders and dark/light themes
- Persistent theme setting and source folder configuration
- Validated folder paths, including UNC paths when reachable
- SQLite database initialization, WAL, foreign keys and tracked schema migration v1
- Non-destructive source removal (removes catalog source only; never touches model files)
- Source code and initial TypeScript test/build setup

## Explicitly not implemented yet
- File scanning/indexing (Phase 2)
- Thumbnails, 3D rendering (Phase 3)
- Search, collections, favorites (Phase 4)
- Archive parsing, duplicates, printer integrations, installers verified on Windows (later phases)

## Windows development prerequisites
- Node.js 22 LTS, Rust stable (MSVC toolchain), Visual Studio C++ Build Tools with Windows SDK, Microsoft Edge WebView2 runtime
- For MSI packaging, Windows Installer tooling required by Tauri/WiX

## Run on Windows
```powershell
npm install
npm run tauri dev
```

## Compile and package on Windows
```powershell
npm run build
npm run tauri build
```
The output will appear under `src-tauri/target/release/bundle/` if packaging succeeds.

## UI-only preview
```powershell
npm install
npm run dev
```
The browser UI preview cannot call Rust commands or save sources.

## Design notes
- Database: `%APPDATA%\\app.modelvault.desktop\\modelvault.db` (actual location is resolved by Tauri OS app-data API)
- Original files are never modified by any Phase 1 command.
- The source picker is currently a path-entry control; native folder browsing is planned.
- This code was generated in a Linux environment without a Rust compiler; Rust compilation and Windows installer validation remain outstanding.

## Phase 2 — v0.2.0
Sources can be scanned from the Sources page; All Models displays paginated indexed files. Scans run in a background thread, skip symlinks and Windows reparse points, retain records on partial scans, and mark unseen files missing only after a successful scan. Cancellation is cooperative and cannot interrupt a blocked OS network call. Overlapping sources retain the first catalog owner. Scan error details are stored in SQLite; the UI currently shows counts and latest job per source. Hashing, archive contents, automatic scheduled scans and native Windows validation are deferred. Rust regression tests are included but not executed.

## Phase 3 — v0.3.0
Gallery/list toggle, lazy STL/OBJ thumbnails, session-memory LRU-like bounded cache (128 entries, FIFO eviction), interactive orbit/pan/zoom viewer, reset camera, dimensions in model units and triangle counts. Preview reads are restricted to indexed available STL/OBJ assets and capped at 64 MiB. Other formats remain indexed only. Persistent disk cache, WebGL fallback and native runtime validation remain outstanding. No original files are changed.

## Phase 4 — v0.4.0
Favorites, tags, collections, descriptions, notes, saved searches, parameterized search and filters, size/date/name sorting, and persisted gallery preference. Manage groups on Collections; edit model details from any library view. Saved searches with identical names are replaced. Deleting groups removes catalog relationships, not files. SQLite lower/instr search has ASCII case folding; full Unicode search and FTS deferred. Tests added but not executed.

## Phase 5 — v0.5.0
Exact SHA-256 duplicate groups, background hashing of same-size candidates, cached hashes invalidated by rescans, cooperative cancellation between files, ZIP entry inspection and explicit extraction of individual model copies into application data. ZIP extraction uses generated filenames, create-new writes, a 128 MiB entry cap and 10,000-entry archive cap. No original files are changed. Geometry equivalence, 7z/RAR inspection, automatic indexing of archive members and extraction cache cleanup remain pending. Tests are included but not run.

### Phase 5 follow-up — v0.5.1
STL/OBJ geometry candidates use sorted quantized triangle coordinates, independent of triangle order/winding but not transforms or tessellation. 7Z/RAR listing uses a separately installed Windows 7-Zip in Program Files; extraction remains ZIP-only. Archive members are persisted and searchable after explicit inspection, not automatically scanned; reinspection refreshes the catalog. Cache cleanup is explicit and restricted to generated filenames. External listing has an output cap but no process timeout yet. Compilation/runtime validation deferred.

### Phase 5 completion pass — v0.5.2
Source scans now index archive members automatically, invalidate changed archive catalogs, and record inspection failures. External 7-Zip listing/extraction is bounded by output limits and a 120-second timeout. 7Z/RAR extraction streams a single unambiguous member to an application-generated cache filename, never using archive paths as destinations. Geometry candidates normalize translation and uniform scale; arbitrary rotations and different tessellation remain unsupported. 7-Zip installation required. Native compilation, integration tests and adversarial archive tests remain pending.

## Phase 6 — v0.6.0
Shared thumbnail and interactive preview pipeline now supports STL, OBJ, PLY, 3MF, AMF, GLB, self-contained GLTF, FBX, ASCII OFF, STEP/STP and IGES/IGS. CAD uses local Open Cascade WebAssembly tessellation via occt-import-js, with millimeter output requested. External textures and sidecar buffers are intentionally blocked; compressed glTF extensions requiring additional decoders are not configured. OFF polygon triangulation assumes convex faces. 3MF/AMF package declared decompression size is capped at 128 MiB; all preview inputs retain the 64 MiB cap. CAD parsing currently runs in the renderer and needs worker isolation. Dedicated 3MF metadata display and sidecar resolution remain outstanding. Dependencies, compilation and format fixture tests are not yet validated.

### Phase 6 follow-up — v0.6.1
CAD tessellation moved to a terminable worker with a 120-second deadline. 3MF metadata shows unit, build item count and metadata fields. JSON glTF can load bounded local companion buffers/images via an indexed-model-scoped command; traversal, symlinks, reparse points and network URLs are rejected. Draco and Meshopt decoding configured with bundled assets; KTX2/Basis textures remain unsupported. OFF uses projected polygon triangulation. FBX/OBJ external material sidecars and GLB external resources remain unsupported. Dependencies and representative format fixtures require build/runtime verification; no tests executed.

## Phase 7 — v0.7.0
Printing workspace includes editable printer profiles, rectangular build volume, explicit slicer executable paths, spool inventory, planned/printing/completed/failed/cancelled history, atomic actual filament deduction and cost snapshots, aggregate statistics, and per-model manual print settings. Build-volume checks use current orientation and user-confirmed mm/unit; no clearance or supports calculation. Slicer launch passes one model path directly without shell or automatic print submission. History shows latest 200 records. No direct printer telemetry, automatic slicer estimates, or multi-spool jobs. Test source added; builds and runtime tests deferred.

### Phase 7 follow-up — v0.7.1
Adds editable printer presets, best-effort discovery of common slicer paths, six axis-aligned build orientations, material temperature reference ranges, configurable low-stock thresholds, manually entered estimates, paginated searchable history, multi-spool finalization and transactional corrections with audit records. Corrections are blocked when original spool records are unavailable; historical rates retained for previously used spools. No arbitrary-angle packing, automatic slicer estimates, live printer telemetry or automatic print submission. Presets and discovery paths require verification. Tests and compilation not executed.

### v0.7.2 — Additional printer presets
Added Kobra 3 Combo (ACE Pro), 250 × 250 × 260 mm; Kobra X, 260 × 260 × 260 mm; SPARKX i7, 260 × 260 × 255 mm. Manufacturer references: https://store.anycubic.com/products/kobra-3-combo ; https://store.anycubic.com/products/kobra-x/ ; https://www.creality.com/support/sparkx-i7 . Presets remain editable; no changes to existing saved profiles. Build testing deferred.

## Phase 8 — v0.8.0
Adds linked companion files, related model versions, custom PNG/JPEG thumbnails, batch favorites, format statistics, SQLite snapshot backups and JSON metadata export. Original files remain untouched. Companion viewing, batch tag/collection UI, restore/import, AI and semantic search remain outstanding. Build and runtime validation deferred.

### Phase 8 follow-up — v0.8.1
Adds companion previews (PDF depends on WebView support), version name picker, batch tag/collection UI, portable metadata import/export with exact path matching and preview, schema-7 validated staged SQLite restore with safety snapshot, opt-in loopback Ollama/OpenAI-compatible metadata suggestions and embedding search. Semantic search is experimental, limited to first 500 records, computes embeddings per search, and does not inspect geometry. AI settings are session-only; no remote endpoints or API keys. Restore requires restart and exclusive application use; Windows validation and compilation deferred. Batch free-text editing, full-library persistent embedding indexing, path remapping and richer statistics remain future improvements.

### Phase 8 completion — v0.8.2
Persistent full-catalog semantic embeddings with incremental refresh, stale metadata exclusion, cancellation between batches, remote HTTP(S) AI endpoints with session-only bearer tokens (remote tokens require HTTPS), saved non-secret configuration, prefix-remapped metadata import, batch append/replace text, expanded counts and staged restore cancellation. Schema 8. Index refresh is manual; metadata only, not geometry. Restore still requires exclusive use and restart; safety snapshots retained. Remote endpoints receive metadata only after user initiation. Compilation and integration testing deferred; recovery failure paths and large-library performance require Phase 9 validation.

### Phase 9 initial — v0.9.0
Adds database indexes, single active scan protection, future-schema rejection and Windows CI build/test checks. Restore accepts schema 7–9. CI results not yet verified. Remaining Phase 9 scope includes cache, diagnostics, scheduling, recovery and security hardening.

### v0.9.1
Persistent generated thumbnail cache, 128 MiB payload threshold with pruning to 100 MiB, cancellation of queued offscreen thumbnail work, cache clearing and catalog integrity checks. Schema 10. Physical SQLite file size may exceed cache payload size. Runtime validation pending.

### v0.9.2
Adds opt-in scan schedules (15 minutes to seven days, while application is running), bounded diagnostic events, scan error detail command, source root reparse checks, single-instance plugin and corrected UI version/cache labels. Schema 11. Scheduled scans retry on subsequent intervals; incomplete scans preserve catalog availability. Build and runtime checks pending.

### v0.9.3
Incremental archive indexing including empty archives, archive metadata consistency checks, regular-file and ancestor reparse checks for extraction and companion previews, serialized extraction/cache cleanup, schema 12. File checks are best-effort and not race-proof. Windows validation pending.

### v0.9.4
Adds production CSP, AI request serialization, request/embedding limits, sanitized HTTP errors, restore staging/cancellation serialization, startup safety snapshot and retained applied backup, trusted-schema restrictions. Restore failure still stops startup; manual recovery from snapshots may be required. CSP compatibility with WebView PDF, workers and WASM must be tested. No Windows build verified.

### v0.9.5
Adds best-effort rollback to startup safety snapshot on restore copy/validation failure, quarantine of invalid staged restores when existing catalog validates, scan history and paginated errors, non-overlapping library polling at five-second intervals, synthetic SQLite benchmark and dependency audit workflow. Recovery failures still stop startup rather than risk further writes. Benchmark is SQL-only and has not been executed; audits and Windows builds remain unverified.

### v0.9.6 — Phase 9 source milestone
Fixes AI HTTP result propagation and explicit vector typing, invalidates archive index state when files change, caps retained per-scan error details at 10,000 (total error count remains accurate), skips hidden-window rendering, adds migration/reopen and future-schema regression tests, and documents post-implementation validation in docs/validation-plan.md. All execution and comprehensive integration testing deferred until after implementation. No claim of production readiness.

## Phase 10 continuation
Native source folder picker, About/version and catalog path, pre-migration snapshots, manual draft release workflow with checksums, silent deployment instructions. Signing and private update distribution configuration remain outstanding. No build or tests executed in this pass.

## Phase 10 signed update source
Public GitHub stable endpoint configuration, opt-in signed build configuration, update check and confirmed install commands, catalog snapshot before installation. Signing credentials and stable manifest publishing remain to be configured. No tests executed.

## Phase 10 implementation milestone
Native file pickers for portability, backups, companions, thumbnails and slicers; application-wide update notifications; signed stable release draft workflow and manifest generator. All ten source milestones are now closed for implementation. Signing credentials, build execution, comprehensive integration review, testing, installer verification and release publication remain outstanding. No production readiness asserted.

## v1.1 development — thumbnail sweep foundation
Opt-in application-wide bounded standalone-model sweep, shared foreground queue, cache capacity guard and session status. Existing cache and schema preserved. Persistent job state, archive members, isolated rendering, worker parsing, tray and disk cache migration remain pending. Not yet validated.

### v1.1 thumbnail persistence
Schema 15 adds persistent failure tracking and bounded retries. Candidate queries exclude existing cache entries and backoff/terminal failures for the current file fingerprint. Missing work is derived from the catalog on restart, rather than storing redundant pending rows. Restore accepts schema 15. Rendering isolation and archive jobs remain pending. Not validated.

### v1.1 worker parsing milestone
STL, OBJ, PLY and OFF thumbnail geometry parsing runs in a terminable module worker with a 60-second deadline and 128 MiB transferred geometry budget. World transforms are retained; complex materials are simplified for these thumbnails. CAD already uses a worker. XML and textured formats still use existing parsing; GPU rendering remains in the main WebView. In-flight thumbnail requests now coalesce. Not yet validated.

## Planned v1.8 — release readiness
Complete Windows Authenticode and independent Tauri updater signing, secure private-source update distribution, signed manifest publishing, upgrade/rollback and clean-install validation. Never embed repository credentials or signing private keys in clients. Defer manual Windows packaging until the planned feature cycle is complete.

### v1.1 offscreen rendering experiment
Common thumbnail formats now attempt worker-owned OffscreenCanvas WebGL rendering, with capability fallback to worker geometry and the existing main WebView renderer. Shared scene framing avoids visual drift. Cache limit options extend to 20 GiB. Windows WebView2 support and CI remain unverified; external cache migration remains pending.

### v1.8 distribution clarification
ModelVault source repository is public; use GitHub Releases in the same repository for signed update artifacts and latest.json. No client GitHub token or separate distribution repository is required. Investigate open-source signing eligibility before purchasing a certificate.

### v1.1 identity and relocation requirement
Current scanner matches full paths; external moves can create new assets. Before physical organization, implement conservative relocation reconciliation preserving asset IDs, distinguish copies from moves, verify content hashes, and retain ambiguous matches for review. Existing path records and metadata must not be silently merged or deleted. Network errors are not evidence of deletion.

### Proposed v1.9 — safe file management (pending approval)
Read-only organization plans, project-aware grouping, configurable folder templates, conflict checks, copy-only consolidation, explicit approval, verified cross-volume copy and removal, durable operation journal, recovery and undo. No automatic overwrite or deletion. Physical operations require disposable-library acceptance tests before enabling. This is a proposal, not implemented functionality.

### v1.1 conservative relocation foundation
Eligible self-contained files receive SHA-256 fingerprints during scans (unchanged previously hashed files skip hashing). A unique matching old location from a completed scan of the same source can retain its asset/location IDs when the old path is missing and source root accessible. Existing copies and ambiguous hashes remain separate. Companion-dependent formats and cross-source moves are not automatically reconciled. Existing catalogs need a baseline rescan before un-hashed files can be recognized. Added rename/favorite/copy regression test; validation pending. No physical file operations added.

### v1.1 cross-source relocation and review
Unique eligible hash matches may now reconcile across enabled sources when the previous source is accessible, the old path is missing, and the old location was indexed in a completed scan. Existing ambiguous or already separately indexed matches can be inspected in Settings → Possible relocated models. Review is read-only; no metadata merge or physical file operation is implemented. Results capped at 200 displayed matches. Validation pending.

### v1.1 relocation audit and scan controls
Schema 16 adds a durable relocation history written in the same transaction as automatic location updates, plus a hash lookup index. Settings provides paginated history and a fingerprinting toggle (default on, applies to next scan). Disabling it retains prior hashes but prevents automatic content relocation during scanning. Existing schema backups remain accepted. History starts with this migration; no retroactive reconstruction or undo. Added audit assertion to rename regression test; CI validation pending.

### v1.1 manual reconnect foundation
Explicit confirmation can exchange location ownership between two single-location assets for supported self-contained non-archive formats. The original asset becomes available at the new path; the newer asset remains at the missing path with all its metadata intact. Rechecks destination SHA-256 outside the DB lock, checks source containment, missing original and scan inactivity, then commits ownership changes and both history entries transactionally. Generated previews are invalidated. No physical files or asset records are deleted. Metadata merge, undo, and regression validation remain pending.

### v1.1 scheduled catalog backups
Opt-in daily or weekly SQLite snapshots under application data/scheduled-backups, checked by the existing scheduler while the app runs. Defers during scans, verifies quick_check, logs success, retries failures no sooner than 15 minutes. No automatic deletion or retention pruning; backups exclude original models. Uses existing settings table, no migration. Validation pending.

### Revised v1.1 background architecture
Keep a single Tauri desktop process with optional close-to-tray behavior, shared SQLite and existing Rust scheduler/Three.js workers. No Windows service, separate renderer or IPC server required. Tray menu supports Open and Exit, left click restores the main window; close-to-tray is opt-in and persisted. Existing scheduled scans/backups continue while hidden; WebView thumbnail execution while hidden requires Windows validation. Future: startup at login, activity center, pause/resource controls, durable unified jobs, external cache, archive previews, monitoring. Defer standalone service unless measured resource usage or unattended operation warrants it.

### Shared background scheduling control
Persistent global pause/resume in Settings and the tray menu. Scheduled scans/backups check the flag every 30 seconds; background thumbnail sweeps check before each job and on their five-minute polling cycle. Active work is not cancelled and manual scans remain available. No separate service or unified durable queue yet. Validation pending.

### Background activity and recovery
Settings activity summary reads existing persistent scan schedules, scan history, thumbnail failure records, backup status and diagnostics. Interrupted scans with an existing schedule become due on restart; they restart rather than resume at a file cursor. Global pause still applies. Manual interrupted scans without schedules require manual restart. Fix TypeScript worker errors reported by Windows validation 46227636269; revalidation pending.

### Windows startup and thumbnail pacing
Optional per-user startup through Tauri autostart, with --background argument and persisted start-hidden preference. Normal launches restore the window; duplicate background launches do not. Thumbnail pace low/balanced/fast inserts 1500/150/25 ms between background jobs, not a system-wide CPU/GPU limit. No administrator service. Windows startup and hidden rendering require runtime validation.

### Revised thumbnail storage architecture
Keep generated previews in the existing SQLite database, not individual external files. New previews use WebP at quality 0.88 where supported (PNG fallback); binary image bytes replace Base64 text in generated_thumbnails. Existing valid text previews are converted lazily on access, with no schema change; custom thumbnails are untouched. SQLite's dynamic typing supports mixed text and BLOB during transition. Cache limits count stored payload bytes. Optional cache-free backups, explicit compaction and bulk conversion remain follow-up work. A separate cache database is deferred until measured need.

SQLite cache maintenance: bounded 100-row legacy conversion batches, allocated/free page statistics and explicit VACUUM with active scan guard. Scheduled backups optionally omit generated previews and retry records on a staged copy, compact and verify before publishing. Full backup remains default; manual and safety backups unchanged. Failed staging files may require manual cleanup. Validation pending.

Background archive previews are opt-in, run after standalone models, reuse the unchanged archive index and select the same first four safe supported members as gallery previews. Cache capacity, global pause, pacing and archive-level retry limits apply. Archive candidates are revisited on each sweep to check member cache presence; no full archive extraction is requested. Runtime and CI validation pending.

Opt-in native folder monitoring uses notify, respects source recursion and enabled state, coalesces changes after 15 seconds quiet, and invokes the existing single-scan pipeline. Watches reconcile every five seconds, retry unavailable roots after one minute, and schedule an initial catch-up scan when attached. Global pause defers scans; scheduled scans remain the fallback. Pending events are in memory, and continuous changes can defer a scan. No direct file mutations. Windows runtime validation pending.

Scheduled backup retention is opt-in (7/30/90/365 days), preserves newest two managed timestamped backups, and runs only after a successful backup. History and manual creation are available in settings. Recovery snapshots and unrelated files are excluded. CI pending.
