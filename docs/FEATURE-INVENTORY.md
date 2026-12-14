# Feature inventory

Baseline: `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`, 2026-12-14. Evidence below records source presence; release validation is separately tracked. “Implemented, unverified” means code exists but the required local build/test/runtime gate has not been demonstrated in this environment.

## Existing Model-Vault

| Area | Current implementation evidence | Status | Outstanding acceptance |
|---|---|---|---|
| Desktop shell, local SQLite catalog, appearance | Tauri 2 config, `src/main.tsx`, `src-tauri/src/lib.rs`, migrations 001–022 | implemented, unverified | Windows startup, upgrade preservation, light/dark accessibility. |
| Sources and scanning | `scanner.rs`, `monitor.rs`, `scheduler.rs`, `src/Library.tsx`, `src/Diagnostics.tsx` | implemented, unverified | local/UNC outages, cancellation during blocking calls, malformed trees, 10k+ libraries. |
| Search, tags, collections, favorites, saved filters, folder navigation | `organization.rs`, `model_sets.rs`, `src/Organization.tsx`, `src/FolderTree.tsx` | implemented, unverified | Unicode behavior and large-catalog performance; phase history required for full comparison. |
| Preview and formats | `preview.rs`, `Formats.ts`, `Cad.worker.ts`, Three.js viewer and thumbnail workers | implemented, partial | Sidecars, textured FBX/OBJ and external GLB resources remain limited; verify every format and CSP/WASM path. |
| Thumbnail service and cache | `thumbnail_jobs.rs`, `cache.rs`, thumbnail workers, `BackgroundThumbnails.tsx` | implemented, unverified | WebView2 OffscreenCanvas fallback, resource bounds and repeated-open profiling. |
| Exact duplicate hashing | `duplicates.rs`, `src/Duplicates.tsx` | implemented, unverified | large-library/cancellation coverage. |
| Approximate geometry identity | `geometry_analysis.rs`, `GeometryFingerprint.ts`, `GeometryAnalysisClient.ts`, `Safe3mf.ts`, workers, migrations 019/022, geometry duplicate UI | partial | Windows CI run `49325456422` passed 9 geometry tests, including six known nonidentical shapes compared with a box reference: 0/6 exceeded the default 80% overlap threshold. This is a small fixture result, not a representative library false-match rate. Local follow-ups add OBJ/PLY parser coverage, 3MF archive structure/bounds coverage (128 MiB expanded bytes, 4,096 entries), 3MF candidate indexing, algorithm-version selection, size-change invalidation, worker cancellation/deadline tests, and a regression for same-size/same-timestamp replacement. Migration 022 persists source-content SHA-256 for geometry successes/failures; source scans rehash cached geometry and geometry-eligible exact hashes (up to 64 MiB) and invalidate changed bytes, while save operations verify worker input against the current file. These changes have not run in CI. ThreeMFLoader parsing needs a DOMParser-capable browser test; broader retessellation and corpus measurements remain open. Similarity stays review-only. |
| Duplicate decisions and metadata copy/undo | `duplicate_review.rs`, `KeeperRecommendation.ts`, migration 021, review UI | implemented, unverified | integration, conflict and later-edit protection tests on supported runtime. |
| Archive inspection/index/extraction | `archives.rs`, `archive_catalog.rs`, `archive_duplicates.rs`, `scanner.rs` | implemented, partial | Local follow-ups validate indexed size/timestamp and regular-file state around extraction/preview reads, reject symlink/reparse paths during inspection, and clean partial extraction/export outputs with the RAII guard. These Rust changes have not run in CI. Cache identity still relies on size/timestamp for archive member indexes/hashes, so same-size/same-timestamp content replacement can leave stale archive search/duplicate results; add content-hash invalidation. 7-Zip availability, traversal/resource/timeouts, interrupted operations, offline archives and all supported formats remain open. |
| Background pause/startup/tray and schedules | `background.rs`, `scheduler.rs`, `StartupSettings.tsx`, `BackgroundSettings.tsx` | implemented, unverified | native Windows tray/startup and restart/recovery behavior. |
| Backup, retention, restore, portability | `auto_backup.rs`, `portability.rs`, `Power.tsx`, migrations and startup backup code | implemented, partial | A local follow-up adds a temporary-file cleanup guard for scheduled backup and restore staging failures; its unit test is unrun. Restore/import failure injection, disk-full, 10k–500k sizes, manual recovery and WebView deployment remain open. |
| Relocation/reconnect/metadata consolidation | `relocation.rs`, migrations 016/018, `RelocationReview.tsx` | implemented, partial | concurrent scan/source loss and ambiguity acceptance; automatic physical move remains intentionally absent. |
| Semantic metadata search/suggestions | `local_ai.rs`, `Power.tsx` | implemented, partial | persistent index behavior, local/remote consent, large catalogs, provider errors and cancellation. Not geometry understanding. |
| Printing profiles, spools, history and slicer launch | `printing.rs`, `print_details.rs`, `Printing.tsx`, `PrintDetails.tsx` | implemented, unverified | Windows process invocation, accounting reconciliation, and representative slicers. No automatic printer telemetry. |
| Companion files, versions, custom thumbnails, metadata import/export | `portability.rs`, `Power.tsx`, `Library.tsx` | implemented, partial | companion sidecar lifecycle, unsafe paths, restore/import and Windows path mapping. |
| Physical organization and consolidation | `file_operations.rs`, `FileOrganizationPlanner.tsx`, `BatchGroups` | partial | Current branch only previews a read-only plan for selected assets, with flat or existing project grouping, path sanitization, source metadata checks and collision reporting. It does not create directories or copy/remove files. Persist plans, add explicit copy approval, verify checksums/metadata across volumes, journal recovery/undo, then test collisions, symlinks/reparse points, permissions, outages and disk-full on disposable libraries. |
| Release packaging/updating | `.github/workflows/*`, `scripts/Build-Windows.ps1`, `updates.rs`, `UpdatePanel.tsx` | partial, unverified | CI, EXE/MSI, signed updater, Authenticode, upgrades/rollback and actual release manifests. |

## Meshory AI Studio

No AI Studio UI, worker service, provider adapters, template runtime, AI artifact provenance, or job API was found at baseline. The existing `local_ai.rs` only offers metadata suggestions and embeddings for the catalog; it is not a generation backend.

| Capability group | Status | Acceptance target |
|---|---|---|
| Studios, availability states, offline fallback, source/derived asset links | planned | B1: all library paths work without Python/GPU; generation is opt-in and outputs are new catalog assets with settings/provenance. |
| GPU worker/API/job lifecycle | planned | B2: authenticated versioned API; persistent restart-safe jobs; progress/logs/cancel/retry; checksums; quotas; health; separate T4 device scheduling. |
| Image/text/multi-view/sketch-to-3D | planned | B3: real adapters, seed/settings, capability errors, preview/export, hardware-tested sample outputs. |
| Template runtime and catalog | planned | B4, B9–B12: every row in `TEMPLATE-CATALOG.md` is a callable workflow with schema, validation, tests, outputs and honest state. |
| Mesh editing and printing | planned | B5–B6: tested repair/export and slicer acceptance; never describe texture maps as printable color geometry. |
| Image and PBR material tools | planned | B7–B8: real licensed engines, preserve input and generation settings, export usable assets. |
| Visual automation and advanced generation | planned | B13–B14: durable execution and actual compatible engines; unavailable engines remain blocked. |
| REST/MCP and provider registry | planned | B15: authenticated API, explicit cost/privacy/provider selection and secret-safe storage. |
