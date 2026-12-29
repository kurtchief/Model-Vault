# Implementation audit

## Snapshot

- A2 filesystem sidecar thumbnail cache, 2026-12-18: previews for visible
  filesystem OBJ, glTF, GLB and FBX now key persisted thumbnails by SHA-256 of
  the exact primary and companion bytes consumed by parsing. The canonical
  manifest sorts companion path/length/digest records, so same-size content
  changes do not reuse stale images and read order does not alter identity.
  Rust accepts writes only for a valid digest and the current enabled,
  available location and thumbnail revision. Focused frontend regressions
  passed 17 tests across four files; full Vitest passed 144 tests across 41
  files. The production build, IPC check (172 commands, 202 payloads, 26
  typed-helper payloads, zero unresolved dynamic calls), STEP/IGES smoke test,
  offline npm audit, locked Rust suite (200 passed, 8 ignored, one MockRuntime
  event test), Cargo check, formatting, Clippy, locked release build and
  no-bundle Tauri build passed. Clippy retains six existing warnings and the
  frontend build retains existing externalization/chunk warnings. SHA-256 is
  computed after parsing bytes already loaded in the WebView, so reopening
  still reads and parses model content. Network latency, WebView2 decoding and
  large-file memory/runtime behavior remain unverified.

- A2 full Unicode search case folding, 2026-12-17: source commit
  `c631ec6443f589a6d31e506830bf226254416d1c` adds pinned ICU4X
  `icu_casemap` 2.4.0 with Unicode 18 data. The shared SQLite `unicode_lower`
  function applies canonical normalization, locale-independent default full
  case folding, and canonical normalization again. ASCII input uses a direct
  lowercase fast path. Regressions cover sharp-s expansion, Greek sigma,
  ligatures, dotted-I defaults, and SQL search matching. The locked offline
  all-target suite passed 199 library tests, with eight optional diagnostics
  ignored, plus one MockRuntime event test. Formatting and Clippy passed with
  six existing warnings. A locked Windows release build passed. Locale-specific
  path matching and large-catalog runtime remain open.

- A2 Unicode search normalization, 2026-12-17: source commit
  `dbaa38026cc8d8828d4d21076668b477b73f8c53` adds pinned
  `unicode-normalization` 0.1.25 and applies NFC plus lowercase to the shared
  SQLite search function. Library folder filtering and archive-folder
  comparison now normalize both indexed paths and query prefixes while
  preserving component boundaries. Regression tests cover composed versus
  decomposed accents and similarly named sibling folders. The locked offline
  all-target Rust suite passed 197 tests, with eight optional diagnostics
  ignored, plus one MockRuntime event test. Formatting and Clippy passed.
  Clippy retained six existing warnings. Full case folding was completed in
  source commit `c631ec6`; locale-specific path behavior remains open.

- A4 3MF XML hardening, 2026-12-17: source/test commit
  `1a6d10c94af84f39f7cffbc6a8db695e54020f89` bounds model XML to 64 MiB per
  part and relationship XML to 1 MiB, scans those parts for `DOCTYPE`, and
  rejects declarations before ThreeMFLoader invokes DOMParser. The inspector's
  canonical model metadata limit remains 8 MiB. Tests cover declarations in
  model, root relationship and model relationship parts. The full frontend
  suite passed 125/125, the Windows no-bundle build passed, and the current
  unsigned executable is recorded in `RELEASE-CHECKLIST.md`. Real WebView2
  behavior and large-package latency remain open.

- A2 3MF metadata bounds, 2026-12-17: source/test commit
  `0da46ed2fde4994f2700efd521249ad8484943dc` applies the shared package
  validator before inspector metadata parsing. ZIP metadata expansion is
  restricted to one canonical model part capped at 8 MiB. Missing relationship
  parts, unrelated model entries and oversized metadata have synthetic tests.
  Focused 3MF tests passed 5/5, full Vitest passed 122 tests across 36 files,
  and the production frontend build passed with existing externalization and
  chunk-size warnings.

- A2 filesystem sidecar checkpoint, 2026-12-17: test commit `a64ba2d` builds on
  the unchanged-OBJ/changed-MTL regression from `69724b7`. Repeated parses of
  identical GLB bytes reread same-length changed buffer content and produce
  different geometry. Repeated FBX preview requests reread same-length changed
  texture bytes and make new object URLs. The FBX loader itself is mocked to
  test the sidecar handoff only. Full Vitest passed 119 tests across 35 files,
  and the production frontend build passed with the known OpenCascade
  externalization and large-chunk warnings. Visible filesystem sidecar-backed
  previews remain outside persistent thumbnail reuse. Live WebView2 texture
  decoding and network-source behavior remain open.

- A4 dynamic IPC follow-up, 2026-12-17: the five conservative helper warnings
  from `check:ipc` were traced from closed TypeScript command unions and UI
  payload call sites to registered Rust handlers. The checker now resolves
  those typed helpers, validates 26 helper payloads against Rust signatures,
  and reports no unresolved dynamic calls. A negative test verified that an
  invalid payload key fails validation. The reviewed groups cover
  portability, backup/export, companion/thumbnail/version operations,
  print-history corrections, and printer/print actions. This does not close
  runtime IPC, sandbox, or broader A4 acceptance.

- Latest application source/test checkpoint: `6ed09c4e124874abfbf20a55728fe6de9d0ecd9c` adds conditional worker thumbnails for GLB, glTF and FBX geometry, deferring external resource and BasisU cases. The full frontend suite passed 132 tests across 36 files, the production build passed with known warnings, and IPC/CSP and payload checks passed with zero unresolved dynamic calls. The latest Studio service source/test checkpoint remains `2e918c53a14e4d2ad681d4f87ee1ea44fc5d8761`. Rust source is unchanged by this UI increment. The last Rust verification at `1a6d10c` passed 174 tests, with eight ignored diagnostics and one MockRuntime event integration test. Remaining runtime, network, install/update, signing and milestone gates are listed in `validation-plan.md` and `PROGRESS.md`.


- Audited: 2026-12-14 (America/Chicago).
- Historical checkpoint: branch codex/meshory-development, frontend/source commit 7273d499a4971b58dc2ea8275c88bdf19eedd655. All 97 Vitest tests across 30 files passed, as did the production frontend build, IPC/CSP and argument checks, CAD smoke test, and offline npm audit with zero reported vulnerabilities. The locked offline all-target Rust suite passed on current source commit 7273d49. It ran 168 tests, with 160 passed and eight opt-in diagnostics ignored, plus one Tauri MockRuntime integration test. Formatting, all-target Cargo check and Clippy passed on this commit, with six existing warnings. The current no-bundle build produced unsigned v1.2.0 modelvault.exe (24,304,128 bytes, SHA-256 ED169E503055D611D4144A6B0ADCB612866F08BC9C0203CB74785F5E15708FE1). The approved disposable network fixture drive is unavailable in this shell. See progress.md for exact current commands and remaining acceptance.
- Previous detailed implementation and test snapshot: 2026-12-16, source/test commit `bc7e8ebc5fddf9bfb6da303c1c06490fd3064621`. The latest local frontend run passed 93 tests across 29 files. That checkpoint's Rust suite passed 152 tests with five opt-in diagnostics ignored; its Cargo check, Clippy, and formatting passed. IPC/CSP checks, CAD smoke checks and offline npm audit passed. The Studio service suite most recently passed 47 tests with its project-local Python 3.12.16 interpreter. Exact duplicate hashing emits throttled accessible progress with a start-time candidate denominator and explicit completion state. The worker loop now has regression coverage for cancellation initiated while a candidate hash callback is active. A 32 MiB unchanged archive verification took 1.543 seconds in the Windows test profile. Archive previews cover glTF/FBX companions and on-demand viewer-supported formats. Malformed ZIP scans retain neighboring library models without publishing partial index state. Cancellation preserves unvisited catalog locations. Reconnected unavailable models are rehashed for same-metadata content changes, which invalidates geometry and thumbnail caches; unchanged content clears prior thumbnail failures after a catalog-unavailable interval. Injected unreadable-directory handling preserves the catalog during a partial scan. An interrupted thumbnail candidate remains available after a database reopen. Earlier authorized synthetic network tests covered archive invalidation, reconnect, copy recovery and permission retry. The authorized disposable network location was not mapped in that shell, so no network-root tests ran in that increment. Installer generation, Node 22 branch CI, real ACL/offline roots, worker/UI runtime recovery, hardware and broader network-share gates remain open.
- Upstream: `https://github.com/kurtchief/Model-Vault`, default `main` resolved with `git ls-remote` to `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`.
- Starting tree: clean `main`; dedicated branch created as `codex/meshory-development` from that exact commit.
- Application version: 1.2.0 in `package.json`, `src-tauri/Cargo.toml`, and `src-tauri/tauri.conf.json`.
- Stack: Tauri 2, React 19/TypeScript, Rust, SQLite, Three.js. Frontend has Vitest tests; Rust has inline unit tests; Windows validation and packaging workflows exist.
- Nested agent instructions: `rg --hidden --files -g AGENTS.md` found only root `AGENTS.md`.
- At the upstream baseline, no npm or Cargo lockfile was tracked. The development branch now tracks `package-lock.json` and `src-tauri/Cargo.lock`. Review dependency advisories and update compatibility before release.

## History and implementation evidence

`README.md` contains an implementation journal for phases 1–10, v1.1 background/thumbnail/relocation work, a proposed safe-file-management v1.9, and later v1.2 work. Git history contains ten ordered v1.2 milestone commits (geometry fingerprint persistence through integration/regression follow-up) and earlier implementation commits. Phases 1–10 are largely represented in source, but README claims are not equivalent to a verified release. `docs/v1.2-release.md` explicitly calls the build a candidate and identifies no 3MF geometry fingerprint, no automatic physical cleanup, manual duplicate analysis, and archive/hash caveats.

The historical README also records known functional limits that remain relevant during validation: an operating-system read blocked on a network call cannot be interrupted; locale-specific path behavior is not implemented; ordinary filesystem OBJ thumbnail cards omit MTL and texture sidecars and disclose that limitation, while archive-backed OBJ thumbnails and interactive viewers load supported sidecars; some GLB/KTX2 assets remain unsupported; OFF triangulation has polygon-shape assumptions; migration 029 adds resumable scan work and migration 030 makes scheduled retries reuse saved scheduled jobs as recorded below; and Windows tray, hidden WebView workers, WebView2/WASM/PDF, format fixtures and installer behavior need runtime checks. Library, archive-member, print-history, version-lookup and geometry-reference searches use shared NFC plus ICU4X Unicode 18 default full case folding. Library folder filtering and archive-folder comparison use the same function while preserving component boundaries. Locale-specific path behavior and real application performance remain open. Current scan cancellation propagates into streamed hashes and archive indexing between reads and entries. Folder monitoring events are in memory and continuous changes can defer scans. These items must be tested and either fixed or retained as explicit limitations.

Current schema migrations 001–030 cover catalog, scan, archive, printing, organization, semantic embeddings, power, hardening, cache, scheduler, archive state, recursion, thumbnail jobs, relocation history, model sets, reconnect undo, geometry fingerprints, archive hashes, duplicate review, geometry source-content hashes, copy journals, Studio provenance, scheduled-scan retry state, thumbnail revisions, durable copy-undo recovery, resumable scan work and durable scheduled-job origin tracking. Tests are present in `tests/`, frontend `src/*.test.ts`, service `studio-service/tests`, and inline Rust modules. Latest execution evidence is recorded below.

## Original phase audit

The phase boundaries below follow the historical commit subjects and the detailed README journal, then compare the claims with current source. “Implemented, unverified” means the capability exists but its acceptance gate has not been demonstrated; later CI coverage does not stand in for the listed runtime and failure cases.

| Phase | History evidence | Current implementation evidence | Status and remaining acceptance |
|---|---|---|---|
| 1 — desktop/catalog foundation | `0b2c963`, `9fb6a43` | Tauri 2 shell, React routes, SQLite initialization, WAL/foreign keys, schema migration and source settings | Implemented, unverified. Check clean startup, fresh catalog, schema upgrades and preservation of original files on Windows. |
| 2 — scanning/indexing | `7eaae5a` | `scanner.rs`, `scan_jobs`, paged library queries, source recursion, per-source schedules | Partial. Cancellation now reaches content hashes and archive indexing at read/member/database boundaries, and terminates scan-time 7-Zip listing processes. Startup recovery marks abandoned scans interrupted, makes their schedules due, and preserves indexed file locations. A blocked OS/network read remains uninterruptible. Test abrupt process termination, UNC outage, partial scans, recovery, overlapping roots, cancellation and large libraries. |
| 3 — gallery/preview | `4db64b9` | `Library.tsx`, `preview.rs`, Three.js viewer, thumbnail queue/cache/workers | Implemented, partial. Verify WebView2/WebGL/WASM/PDF fallback, repeat open/close, memory bounds and every advertised format. |
| 4 — organization/search | `83a5c0f` | `organization.rs`, tags, collections/model sets, favorites, metadata, saved filters and folder tree | Implemented, partial. Shared search applies NFC canonical normalization plus ICU4X 2.4.0 default full Unicode case folding. Library search covers accented, Cyrillic, Greek, CJK and canonically equivalent text. Sharp-s expansion, Greek sigma, ligatures, and dotted-I behavior have regressions. Print-history, version lookup and geometry-reference search use the same function. Library folder filtering and archive-folder comparison normalize prefixes while preserving component boundaries. Locale-specific path behavior, large-catalog performance, filter semantics and relationship retention remain open. |
| 5 — duplicates/archive handling | `0c3a852`, `c775c20`, `5563975` | Exact file hashes, archive listing/indexing/extraction, archive-member hashes and folder-content reports; A1 geometry candidates | Partial. Migration 023 now binds archive indexes and member hashes to content SHA-256 and clears legacy caches. `archive_catalog::content_tests` pass on Windows for same-size/same-time replacement, member/hash/thumbnail invalidation, cancellation/interruption, unavailable roots, traversal rejection, entry limits, 32 MiB archive reuse, and accented/Cyrillic member search. The 71-test Rust suite passed with the original manifest and low-debug settings, including deterministic between-chunk and external-process cancellation, Unicode geometry-reference search, and Unicode folder-prefix matching. The junction fixture was skipped because the isolated environment denied creating it. Default static-library linking, network throughput, external 7-Zip behavior and broader archive-resource acceptance remain open. Folder reports are not complete equivalence proofs. Geometry remains review-only. |
| 6 — CAD/format support | `e531c00`, `8855aa9` | `Formats.ts`, `archives.rs`, `ArchiveCompanions.ts`, `ObjMaterials.ts`, `GltfResources.ts`, `FbxResources.ts`, `Cad.worker.ts`, Open Cascade WASM, STL/OBJ/PLY/3MF/AMF/GLB/GLTF/FBX/OFF/STEP/IGES preview paths | Partial. Filesystem sidecars and archive-backed OBJ MTL/images, glTF/GLB resources and FBX textures use bounded path validation. Archive resource batches are capped at 128 MiB and checked against the selected member plus current archive SHA-256. Visible filesystem OBJ gallery cards now use the companion-aware parser and bypass geometry-only cached thumbnails. The 79-test frontend suite, 116-test Rust suite and opt-in mapped-share archive-index and scanner tests passed. The no-bundle optimized Windows Tauri build succeeded with the current frontend. KTX2/Basis, broader format fixtures, OFF triangulation assumptions and WebView2 runtime texture rendering remain open. A local jsdom fixture verifies an equivalent one-triangle 3MF/OFF fingerprint. |
| 7 — printing | `1ca98bd`, `aea616b` | Printer profiles, slicer launch, spool inventory, print history, axis-aligned orientation checks, multi-spool reconciliation | Implemented, partial. Local regressions cover historical-rate multi-spool corrections, rollback when a later spool is insufficient, and single-argument slicer paths containing spaces and shell metacharacters. Actual Windows process startup, profile/history UI behavior, and representative slicer/printer runtimes remain open. Estimates and printer state are manual; there is no telemetry or auto-print. |
| 8 — metadata/backup/semantic tools | `1156477`, `a221473`, `70e550b` | Companion/version links, custom thumbnails, batch metadata, backup/restore/portability, semantic metadata index and AI suggestions | Partial. Temporary-file cleanup covers failed scheduled backup, restore staging, and JSON metadata export writes. Portable path remapping rejects relative/unpaired prefixes and parent-directory escapes. Preview/apply integration tests prove preview is non-mutating, apply updates descriptive fields and merges tags/collections, and an invalid later record rolls back the transaction. Full SQLite catalog restore preserves companion and model-version relationship rows. Portable JSON exports companion basenames/labels and model-version target paths/labels; import updates only existing same-owner companion labels and restores version links after both models resolve unambiguously. Missing link targets increment the missing count; ambiguous matches reject the transaction. It copies no sidecar bytes and stores no imported companion paths. Legacy JSON remains supported. Portable JSON carries validated custom PNG/JPEG thumbnails up to 4 MiB per image and 24 MiB total; physical companion transfer remains outside portable JSON. Semantic features do not analyze geometry. Async semantic indexing now cancels active provider requests, bounds response reads, reports desktop progress and rejects stale/corrupt vectors. Local tests cover cancellation, provider errors, vector cache validation and accessible progress rendering. A provider-free synthetic in-memory cache sweep processed 500,000 records in 9.135 seconds at about 54,737 rows per second. It measures cached SQLite batch reads, fingerprint validation and vector decoding, but excludes insertion, disk-backed database behavior and provider latency. Database-level vector cache rebuild, transactional rollback and concurrent-refresh preservation tests exercise the production helpers. Relationship editing lifecycle, provider cost accounting and disk-full restore remain open. Non-loopback AI requests now require HTTPS and per-operation confirmation in the UI and Rust validator. Consent is not persisted, and API tokens are excluded from local storage. |
| 9 — hardening/background services | `02f6fd0`, `3933382`, `3cf44f4`, `8dd20d8`, `da5a725`, `6b33d4b`, `0a50a6f` | Migrations 009–018, integrity checks, schedules, persistent thumbnail failures/cache, archive bounds, CSP, startup safety snapshots, recovery and diagnostics | Partial. Unit suites and run #77 provide limited evidence; Windows service behavior, hidden rendering, interrupted operations, security/CSP and failure recovery still need runtime acceptance. |
| 10 — deployment/update foundation | `104721e`, `2e0eebc`, `31598db`, `3145d56` | Windows packaging scripts/workflows, native pickers, migration snapshots, updater checks and signed-draft workflow | Partial. No release or tag exists. Signing, installer install/upgrade/rollback, manifest verification and Authenticode are open. Candidate tag version mismatch was corrected locally in `783b862`; workflow execution is unverified. |

### Subsequent v1.x work

The README journal records v1.1 thumbnail persistence and worker parsing, conservative relocation/reconnect, scheduled backups, tray/startup, shared pause and activity summaries, recovery, and SQLite cache maintenance. Current source evidence appears in [FEATURE-INVENTORY.md](FEATURE-INVENTORY.md); restart/runtime validation, retry/recovery cases, offline/UNC behavior and large-library measurements remain. The v1.8 release-readiness plan remains open. The v1.9 physical file-management increment now includes persisted read-only plans, configurable naming/folders, explicit approval, verified copy, operation journals, cancellation, recovery and individually confirmed undo. A regression covers a destination replaced by a junction after review, but Windows denied creation of the disposable fixture in this environment. Actual reparse behavior, network, permission and disk-full cases remain open.

## Recovered v1.2 milestone definitions

The ten original v1.2 milestone titles were recovered from `git log` on the upstream history. The commit subjects define the intended scope; acceptance evidence below is checked against current source and the CI results recorded later in this audit.

| Original commit and title | Current evidence | Status, verification and next action |
|---|---|---|
| `7059dc9` — persistent versioned geometry fingerprint schema | Migrations 019/022; `geometry_analysis.rs`; `GeometryFingerprint.ts`; `scanner.rs` | Partial. Algorithm 2 and source file identity fields persist. Local follow-up propagates the frontend algorithm ID into Rust persistence and uses one active Rust version in candidate, match, similarity, reference, progress, and failure queries. Migration 022 adds source-content SHA-256 and clears legacy results once; successful and failed analyses retain the source hash; save operations verify it against the current path; scans invalidate geometry and exact-hash caches when same-size/same-timestamp content changes. The 67-test Rust suite passes fixtures for version selection, migration reset, same-metadata replacement and combined similarity bounds. Verify upgrades, repeated scan behavior, and full runtime operation on Windows. |
| `619580b` — invariant triangle candidate fingerprints and worker foundation | `GeometryFingerprint.ts`; `GeometryAnalysis.worker.ts`; geometry Vitest suite | Partial. Transform, mirror, regular and uneven subdivision, and degenerate fixtures pass. Six CI and 16 local unrelated-shape fixtures remain below the 80% threshold. Broaden retessellation, licensed-corpus and candidate precision measurements. |
| `25bd790` — persistent cross-format geometry analysis and candidate browsing | `geometry_analysis.rs`; `GeometryDuplicates.tsx`; parsers for STL/OBJ/PLY/OFF/3MF | Partial. Equivalent OFF/STL triangles passed in CI. Local 55-test frontend and 67-test Rust suites exercise OBJ/PLY parser coverage, bounded 3MF archive structure, candidate inclusion for 3MF, algorithm-version selection, source-content invalidation and worker lifecycle. Algorithm 2 adds area-weighted surface covariance moments, keeping an unevenly subdivided box above the 80% threshold. Six CI and 16 local synthetic negatives remain below threshold, but do not represent library-wide precision. These newer cases have not run in CI. A local jsdom regression parses a 3MF triangle and compares its fingerprint with OFF; Windows WebView2 runtime acceptance remains open. Candidate cache is keyed by active version, size, timestamp, format, and source-content SHA-256; scans rehash cached records to detect same-metadata replacements. Verify format fixtures and stale-cache behavior on the supported runtime. |
| `5e2fcb2` — bounded reference-model similarity search and histogram overlap scoring | `geometry_similar`, `similarity_score`, paged UI search | Partial. Algorithm 2 combines edge-histogram overlap with an exponential score over area-weighted surface covariance eigenvalues. Rust score bounds pass; query pages are bounded. The six CI and 16 local synthetic negatives remain below the 80% threshold, and uneven subdivision of the same box remains above it. This is not a corpus-wide precision rate. Measure on representative licensed geometry and keep scores labeled as heuristics. |
| `a6613e4` — archive member hashes and indexed folder content comparison | Migration 020; `archive_duplicates.rs`; archive duplicate UI | Implemented, unverified. Hashes use exact indexed bytes; folder reports deliberately do not prove full folder equivalence. Run archive mutation, traversal/resource, missing-index and malformed-input cases. |
| `232633c` — selectable side-by-side duplicate review and indexed file details | `DuplicateReview.tsx`; `duplicate_review_details` in `duplicates.rs` | Implemented, partial. Source displays file/catalog details and safe-preview state; CI compiles/tests. Verify two-file review on Windows and unavailable/malformed preview paths. |
| `1d06293` — explainable keeper recommendations with metadata and package safeguards | `KeeperRecommendation.ts`; `KeeperRecommendation.test.ts`; review UI | Implemented, partial. Four recommendation tests passed. Review edge cases for package formats, differing hashes, linked records and incomplete metadata; recommendation must not authorize deletion. |
| `1ba92f4` — persistent duplicate review decisions and reversible metadata copy | Migration 021; `duplicate_review.rs`; review action UI | Implemented, partial. Rust suite passed; preserve original files. Run end-to-end persistence, conflict retention, undo and later-edit protection on Windows. |
| `cc2bd69` — geometry diagnostics, persistent failures, pause and coordinated processing pace | `geometry_analysis.rs`; `GeometryDuplicates.tsx`; `GeometryAnalysisClient.ts`; worker timeout and activity coordination | Partial. A local follow-up now terminates an active worker on cancellation/unmount and adds cancellation/deadline unit tests; these additions are unverified. End-to-end retry/progress/pause/resume and scan pacing remain open. |
| `8d5a219` — integration fixes, migration and metadata regression coverage, package 1.2.0 candidate | Migrations 019–021; app version metadata 1.2.0; frontend/Rust regression suites | Candidate only. Latest recorded CI passed 28 frontend tests and 26 Rust tests; Windows installer, upgrade/rollback, full migration matrix, security and runtime gates remain open. |

The source release notes in `docs/v1.2-release.md` record that the 1.2.0 candidate deferred physical cleanup, 3MF geometry fingerprinting, automatic geometry analysis, and claims of tessellation-independent matching. A local follow-up now adds bounded 3MF geometry analysis and manual candidate browsing; it remains unverified and does not change the historical 1.2.0 release record. Physical cleanup and tessellation-independent matching remain unimplemented claims.

Detailed evidence and gaps are in [FEATURE-INVENTORY.md](FEATURE-INVENTORY.md). Migration 026 provides persistent scheduled retry state and transactional scan recovery. A1 remains partial and lacks representative false-match measurements. Same-size, same-timestamp mesh content replacement clears stale geometry results and thumbnail success/failure caches. A2 archive extraction is cancellable through ZIP chunks and external 7-Zip processes, with partial and post-validation cache cleanup. Malformed and truncated ZIP fixtures are rejected without publishing archive/member/hash/thumbnail cache data. Offline/reconnect and startup-recovery regressions cover archive revalidation, interrupted manual and scheduled scans, retry backoff, local source outage/reconnect, schedule reconfiguration, and catalog preservation. The 116-test Windows Rust suite passed with the original manifest under reduced-debug settings, with two explicitly ignored tests. Coverage includes portable metadata preview/apply rollback, full-catalog relationship restore, async semantic-index cancellation during an active provider request, provider HTTP errors, stored-vector validation, stale/corrupt vector rebuild, transactional rollback, concurrent-refresh preservation and byte-bounded cache reads. Printing regressions verify historical-rate multi-spool correction, transactional rollback and safe single-argument slicer command construction. Portable metadata path remapping rejects parent escapes, and failed JSON export writes remove partial output.

At the `39db613` source checkpoint, 73 Vitest tests across 24 files, the frontend production build, IPC/CSP checks, STEP/IGES CAD smoke checks, Rust formatting, all-target Cargo Clippy with seven existing warnings, and a no-bundle optimized Windows Tauri build passed. The opt-in mapped-share archive-index test passed replacement, cache invalidation, temporary unavailable-path and pre-cancellation checks. Its separate warm-cache hash diagnostic is not a cold-share or whole-server outage benchmark. A later validation checkpoint passed 116 locked Windows Rust tests with four ignored diagnostics, all-target Cargo check and Clippy, formatting, and whitespace checks. The destination-junction race regression passed in that full run. The interrupted-copy test also now closes and reopens the persistent SQLite catalog before explicit output review and undo. An opt-in synthetic mapped-share copy test passed a 16 MiB copy and checksum, unavailable-source retry, partial-output review, recovery, source preservation and undo; the verified copy/checksum phase took 3.77 seconds. A separate scanner test indexed an 8 MiB file in 0.47 seconds, simulated a temporarily missing source root, preserved catalog identity and reused the content hash on reconnect. The latest frontend run passed 79 Vitest tests across 26 files, production build, IPC/CSP checks and STEP/IGES smoke checks. A visible filesystem OBJ gallery-card path now loads supported MTL and texture companions while bypassing geometry-only cache results. Thirteen focused preview tests passed. The no-bundle Tauri build with the updated frontend produced a 24,331,776-byte executable. The Studio service suite passed 47 tests using a short repository-local pytest temporary root after four failures under the long default sandbox path. These path simulations do not test whole-share failure, blocked OS reads, concurrent remote writers, actual permission denial or disk-full behavior. NSIS and WiX tools remain unavailable. A4 and A5 have not passed their complete gates. The archive hash diagnostic and 10k/100k/500k synthetic catalog benchmarks are present. Meshory B1–B16 contain partial implementations, including the optional desktop workspace and local processing service. Every unimplemented tool, template and external gate remains tracked in [AI-STUDIO-REQUIREMENTS.md](AI-STUDIO-REQUIREMENTS.md) and [TEMPLATE-CATALOG.md](TEMPLATE-CATALOG.md).

At source commit `6a76a5d`, migration 028 makes file-copy undo crash-resumable. The recovery path is recorded before the destination is moved. Content is rechecked after the move. Changed bytes are retained at a journal-visible recovery path for manual review, and a verified phase lets recovery finish without touching a new file created at the original destination. Regression tests cover replacement before and after quarantine, interruption after move and verification, and catalog-location changes during recovery. The 181-test Windows Rust unit suite passed with eight opt-in diagnostics ignored, plus one MockRuntime event test. Migration tests cover upgrades through schema 28. Backup restore initially failed because its schema limit remained 27; the upper bound was corrected and all three restore regressions passed. `cargo fmt --check`, all-target `cargo check`, and Clippy passed with six existing warnings. Vitest passed 139 tests across 40 files. Frontend build, IPC/CSP checks, CAD smoke tests and cached offline npm audit passed under Node 26.15.0. A Windows release executable built with version 1.2.0, size 24,475,136 bytes and SHA-256 `68924BFB24BF3187B97B9A1C3A7DC43535EBAA0A15C36118565A013CD610AD7E`; it is unsigned. MSI bundling stopped when the runner could not resolve GitHub to download WiX. The approved network test folder is not mapped in this shell. Junction fixtures remain subject to the previously recorded runner restriction.

## Initial environment probe, superseded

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

Dependency audit run [#72](https://github.com/kurtchief/Model-Vault/actions/runs/49325456374) on the same head passed `npm audit --audit-level=high`, the new Rust advisory-path trace and `cargo audit --file src-tauri/Cargo.lock`; the latter still reported six warnings. The trace confirmed `chrono` is a direct dependency, GTK/Tauri paths for `glib` and `proc-macro-error`, and `tauri-plugin-single-instance` paths for `zbus_names`, `zvariant`, and `zvariant_derive`. See [RELEASE-CHECKLIST.md](RELEASE-CHECKLIST.md) for exact paths and actions. At that historical CI head, no npm or Cargo lock was committed, so that run did not provide reproducible dependency resolution. The development branch now tracks both lockfiles and uses `npm ci` plus `cargo --locked` for local validation. The Linux tree trace does not resolve or establish Windows-target reachability for those transitive chains.

## A2 companion relationship access increment, 2026-12-16

Commit `48fa580` scopes companion file reads, unlinking and label edits to both the owning asset and companion row. The React view passes `assetId` and `companionId`; the IPC checker validates the command registry and payload keys. Database-level regressions reject cross-asset reads, edits and unlink operations, accept valid owner-scoped operations, and enforce the 200-byte label limit. The existing companion file itself is never modified or removed by unlinking.

The frontend suite passed 79 tests across 26 files, the TypeScript/Vite production build passed, and IPC/CSP checks passed with 170 registered commands, 142 literal frontend commands, 195 checked payloads and five closed-union helper calls left for manual review. Rust tests passed 122 with 0 failures and five opt-in diagnostics ignored. All-target Cargo check, rustfmt, Clippy and `git diff --check` passed. Clippy retains seven existing warnings. The Tauri no-bundle Windows build completed and produced a 24,323,072-byte version 1.2.0 executable with SHA-256 `ee857b17d7554455533c309ad954023e0fcddb253d26447f69dd64886f11ba07`; Authenticode status is `NotSigned`. Installer, launch/runtime and broader library acceptance remain open.



## A2 portable import path reconciliation, 2026-12-16

Commit `4b5dd20` resolves the open suffix-casing mismatch in Windows portable import. After indexed exact-path lookups, unmatched absolute paths are resolved by one streamed catalog pass using Windows path-component keys. Ambiguous catalog matches and input records duplicated only by case fail before metadata updates. Linux and other non-Windows platforms keep exact path matching. Five focused portable-import tests and the 125-test all-target Rust suite pass. The frontend suite, IPC checks, Cargo check, formatting, Clippy and no-bundle Windows build also pass. Clippy retains seven existing warnings. See [validation-plan.md](validation-plan.md) for commands and the current unsigned executable checksum.


## A2 reversible relocation metadata merge, 2026-12-16

Commit `aee71dd` replaces relocation-only inline metadata updates with the shared durable snapshot/merge operation used by duplicate review. The UI exposes the resulting shared history and confirmed undo. Undo requires the target to remain unchanged after the merge and blocks while newer target operations exist. Three focused tests verify merge persistence, source preservation and protection of later target edits. The full locked Rust suite, frontend tests, build, IPC/CSP checks, all-target check, formatting, Clippy and Windows Tauri no-bundle build passed. Clippy retains seven existing warnings. Current executable details and exact commands are in [validation-plan.md](validation-plan.md).


## A2 conservative relocation eligibility regressions, 2026-12-16

Test-only commit `7a6fa95` adds database-level coverage for the existing reconnect eligibility helper. Three tests verify matching indexed hashes and formats across enabled sources, and rejection when the hash or size changes, a format is unsupported, a source is disabled, a scan is active, or either asset has an additional location. The focused tests passed. The full locked offline Rust suite passed 130 tests with five opt-in diagnostics ignored. All-target Cargo check, Clippy, rustfmt and `git diff --check` passed. No production code or frontend changed in this commit. The latest no-bundle executable remains the build from implementation commit `aee71dd`; no installer or runtime claim is added.


## Risk and issue register

1. **Installers and runtime gates remain open:** npm, Rust/Cargo and MSVC are available. The latest locked offline all-target Windows run passed 160 unit tests, with eight opt-in diagnostics ignored, plus one integration test. Formatting, all-target Cargo check and Clippy passed with six existing warnings. The latest frontend run passed 97 tests across 30 files on source commit 7273d49, and the Studio service suite last passed 47 tests with the project Python 3.12.16 runtime. The current-source no-bundle Tauri build produced a 24,304,128-byte version 1.2.0 executable with SHA-256 `ED169E503055D611D4144A6B0ADCB612866F08BC9C0203CB74785F5E15708FE1`. Authenticode is `NotSigned`. NSIS and WiX are absent, so installer generation, clean installation and upgrade checks remain open.
2. **Dependency audit warnings:** npm and Cargo lockfiles are tracked and the local frontend and Rust commands use locked dependency resolution. Audit reported six Rust warnings on the historical CI head (see release checklist). Re-run audits against the development locks, identify viable upgrades, or document target-specific limitations.
3. **Geometry evidence:** existing signatures and similarity are heuristic. The initial mirrored, degenerate, subdivided, transformed, unrelated, and cross-format fixtures pass in CI. Add broader retessellation cases and measure candidate precision on representative fixtures. Never merge automatically.
4. **Physical copy external validation remains:** A3 copies only by explicit approval and verifies copied data before committing journal state. A prior synthetic share-to-local cross-volume copy/recovery test passed. Interrupted-output recovery also passed after reopening the persistent catalog. Local race regressions preserve competing-writer bytes and detect source changes despite identical size and timestamp. Durable undo journals a same-folder recovery path and preserves changed bytes for manual review. The current checkpoint pins destination ancestors through review and undo and rejects recovery paths outside the reviewed folder. The latest focused junction-swap tests self-skipped because Windows denied disposable junction creation, so those assertions remain unverified. The approved network test folder is unavailable in this shell. Whole-share loss, blocked reads, network-writer behavior and real disk-full validation remain open.
5. **Release gates open:** the validation plan is partially executed; signing, updater manifest, installer upgrades/rollback, network measurements and several runtime gates remain unverified.
6. **Meshory remains partial:** local ComfyUI and TripoSR adapters are opt-in and synthetic-protocol tested. Real inference, GPU compatibility, licenses and reference-template end-to-end acceptance remain open.

## A2 OBJ thumbnail cache policy, 2026-12-16

The visible filesystem OBJ card path bypasses memory and SQLite geometry-only
thumbnail cache entries and renders through the existing bounded companion
loader. The new named reuse policy is exercised for filesystem OBJ, off-screen
OBJ, archive members and other formats. Background OBJ generation continues to
omit sidecars, so old background previews may remain cached after companion
changes. They are isolated from the visible filesystem OBJ card path. The
current 80-test frontend suite, 130-test Rust suite, 47-test Studio service
suite, production build, IPC/CSP checks, CAD smoke tests, all-target Cargo
check, formatting, Clippy and Tauri no-bundle build passed. Clippy retains
seven existing warnings. See [validation-plan.md](validation-plan.md) for
commands and the unsigned executable checksum. The new source and documentation
lines were screened for credentials, personal paths, private network details
and unrelated environment data before publication consideration.

## A2 OBJ background worker eligibility, 2026-12-16

Filesystem OBJ candidates are now excluded from the persistent background
thumbnail query. The frontend worker-format allowlist likewise excludes OBJ,
which prevents sidecarless background generation for both filesystem and
archive members. OBJ cards remain generated on demand through their supported
filesystem or archive companion reader. A Rust candidate-query test verifies
that OBJ is omitted while STL remains eligible. Frontend policy tests verify
that OBJ uses the on-demand route and that STL, PLY and OFF remain
worker-supported. The 82-test frontend suite, 131-test locked offline Rust
suite, 47-test Python service suite, production build, IPC/CSP and CAD smoke
checks, Cargo check, formatting, Clippy and Tauri no-bundle build passed.
Clippy retains seven existing warnings. The current executable details are in
[validation-plan.md](validation-plan.md). New source and documentation lines
were screened for sensitive information before publication consideration.

## A2 model-version relationship lifecycle, 2026-12-16

Two Rust regressions cover the version relationship lifecycle. They reject
self-links, missing model references and labels over 200 bytes, verify that an
existing relationship updates its label without adding a duplicate, ensure
directional unlink leaves other links intact, and verify foreign-key cascade
cleanup when an asset is deleted. The two focused tests and full 133-test
locked offline Rust suite passed. All-target Cargo check, Clippy, rustfmt,
`git diff --check` and the no-bundle Tauri build passed. Clippy retains seven
existing warnings. The current unsigned executable details are in
[validation-plan.md](validation-plan.md).

### Companion unlink file-preservation regression, 2026-12-16

Commit `ed60fd2` adds a temporary synthetic companion file with an RAII
cleanup guard. The focused relationship tests verify cross-owner unlink is
rejected and valid unlink removes the catalog row while preserving the exact
file contents. The focused three-test group and full locked offline all-target
Rust suite passed, with 134 passed and five opt-in diagnostics ignored. Cargo
check, Clippy, rustfmt and whitespace checks passed. The frontend and Studio
service suites were not rerun for this Rust test-only increment. The most
recent no-bundle build remains the unsigned v1.2.0 artifact at source commit
`8dcb370`.

The Node SQLite synthetic catalog benchmark passed at 10k, 100k and 500k
records. Authorized synthetic network tests also passed a 32 MiB archive
replacement/cache invalidation and reconnect check, an 8 MiB source scan
offline/reconnect check, and a 16 MiB interrupted copy-journal recovery test.
The measurements and exact commands are in [validation-plan.md](validation-plan.md)
and [PROGRESS.md](PROGRESS.md). No user model-library files were accessed.

### Same-metadata thumbnail and sidecar cache correction, 2026-12-16

Commits `9fd7842` and `0223d8a` add a persisted per-file thumbnail revision and
validate filesystem worker cache writes against the current location, asset,
format, metadata and revision in a single database transaction. Scanner
invalidation advances the revision before removing derived state when the
source digest changes. A deterministic regression captures a worker candidate,
replaces bytes at the same size and timestamp, rescans, and verifies a late
thumbnail write and failure record are rejected while a fresh candidate can
be cached. The schema is now version 27. Backup validation accepts version 27,
and the migration matrix and an upgrade-from-v18 regression pass.

The follow-up also preserves archive retry behavior, which uses its existing
archive metadata key while per-file background jobs use revision keys. Archive
failure retry, candidate visibility and removal on success have focused
coverage. Visible filesystem OBJ, glTF, GLB and FBX previews still reload
mutable sidecars on demand without reusing or saving geometry-only entries.
At the `13aef58` checkpoint, interactive visible-worker previews still used a
metadata key and remained open to late stale writes. Commit `bd14448` carries
the per-location revision through search results and visible filesystem worker
keys, with a regression for a revision change and API propagation. The
separate archive-inspector route remains an open source-hash propagation case.

The full locked offline all-target Windows Rust suite passed 140 tests with
five opt-in diagnostics ignored. All-target Cargo check, Clippy, rustfmt and
`git diff --check` passed. Clippy retains the same seven warnings. The 84-test
frontend suite, TypeScript/Vite build, IPC/CSP checks, STEP/IGES CAD checks and
47-test Studio service suite passed. The first Studio test invocation used the
sandbox system temporary directory and had four temporary-path failures; the
full rerun with a disposable repository-local pytest base passed all 47 tests,
and its fixtures were removed.

The no-bundle Windows Tauri build succeeded in release mode and produced
`src-tauri/target/release/modelvault.exe`, version 1.2.0, 24,454,144 bytes,
SHA-256 `629adf31a49eaae7b3d61a355222fb008b7d56c29c015314cb4cf3ec7c408d66`.
Authenticode reports `NotSigned`. No installer was produced. Authorized
synthetic network archive, scan, copy-recovery and permission-retry tests
remain valid evidence from the prior increment. The 64 KiB archive-hash buffer
remains unchanged because the available repeated-read measurements were
warm-cache or variable-latency affected.

## Resume order

The latest 32 MiB archive regression measured 1.543 seconds for unchanged-content verification in the Windows test profile. Worker-level active cancellation and progress completion now have regression coverage. Next verify exact-hash timing and cancellation through the desktop event bus under A2, then reachable network-root/offline, Windows ACL, background worker startup and broader organization acceptance. The approved network fixture folder is not mapped in this shell, and an ACL probe could not enforce unreadability on its test process, so deterministic permission injection is the available unreadable-path evidence. Continue remaining feasible A3/A4 work, establish the provisional A5 baseline only when core regressions are resolved, then resume Stage B in order. Keep production and release gates open until actual evidence is collected.

## Previous local Windows build checkpoint, 2026-12-16

At source/test commit `bc7e8ebc5fddf9bfb6da303c1c06490fd3064621`, `npm.cmd run tauri -- build --no-bundle` completed with Node.js 26.15.0 and Rust/Cargo 1.100.1. It produced version 1.2.0 `src-tauri/target/release/modelvault.exe` (24,416,768 bytes, SHA-256 `951C8EB1743AB091C5611804A7A662AB4F7367C178E615928BADBE023A9A7481`). ProductVersion and FileVersion both report 1.2.0. Authenticode reports `NotSigned`. This is a build check only. Installer packaging, clean install, upgrade, rollback, updater verification and runtime checks remain open. NSIS and WiX are unavailable in this environment.

## Exact-hash worker cancellation, 2026-12-16

Source/test commit `bc7e8ebc5fddf9bfb6da303c1c06490fd3064621` extracts the exact-hash paging loop behind injectable hashing and progress callbacks. The added test triggers cancellation from inside an active hash callback and verifies an incomplete file is not counted as processed or failed, with a final event marked cancelled and complete. The full locked offline Windows suite passed 152 tests with five opt-in diagnostics ignored. Frontend, Cargo check/Clippy/format, IPC/CSP and CAD checks passed. The app-level event-bus timing and cancellation path remains unverified in the desktop runtime.

## A2 exact-hash candidate paging measurement, 2026-12-16

Test commit 2f166a3 adds an opt-in benchmark over 500,000 synthetic rows in
an in-memory SQLite catalog. Production duplicate-size snapshot, candidate
count and ordered 256-row page helpers returned 425,000 candidates in 1,661
pages. Snapshot creation took 356 ms, counting took 136 ms and page iteration
took 750 ms. Insertion took 877 ms. The focused diagnostic passed. The regular
all-target suite passed 152 tests with six ignored. These timings do not cover
file reads or hashing, disk-backed databases, a live desktop event bus or
network libraries. The available test shell did not have the approved network
fixture drive mapped.

## A2 Tauri event-bus test runtime, 2026-12-16

Test commit f3534c8 adds a Windows integration smoke test that constructs
Tauri MockRuntime, subscribes to an event and verifies serialized payload
delivery. Its focused test passed. The first attempt to instantiate MockRuntime
from the library unit-test executable exited before the harness started
because Tauri tray dependencies required Common Controls v6 activation. A
Windows manifest is now embedded only into integration-test targets through
the build script. The production app continues to use its existing manifest.
The full locked offline Rust suite passed 152 unit tests with six ignored and
one integration test. Cargo check, Clippy, rustfmt and whitespace checks
passed, with six pre-existing Clippy warnings. This does not cover WebView2
rendering or cancellation through a live window.

The no-bundle Tauri build passed the TypeScript/Vite and optimized Windows
build. It produced an unsigned 24,416,768-byte version 1.2.0 executable with
SHA-256 BE9500C0A9D30605DF691B5EF18F38FB5D75672408B2E10E39318B4D002E01A0.
No installer was generated.

## A2 exact-hash worker throughput, 2026-12-16

Test commit bd89e8a adds an opt-in diagnostic that creates 256 synthetic
256 KiB model files and runs the production duplicate-candidate worker over
64 MiB total. The Windows release test profile completed worker hashing in
3.878 seconds, approximately 16.50 MiB/s. The unoptimized test profile took
6.198 seconds, approximately 10.33 MiB/s. Setup took 862 ms in the optimized
run. The regression validates saved digests and final completion progress.

These single-run local-file readings may be served partly from the Windows
file cache. They are not cold-disk, WebView2, large-library scheduling or
network-share throughput evidence. The regular locked offline all-target
Windows suite passed 152 unit tests with seven ignored opt-in diagnostics and
one integration test. Formatting and Clippy passed; Clippy retained six
pre-existing warnings. No product source changed, so the latest no-bundle
artifact remains the version 1.2.0 executable recorded above.

## A2 stable source handle during hashing, 2026-12-16

Source/test commit `0b29a0644de860752a8491449ccd89f25c65ffbc` adds a Windows
stable-read helper for the cancellable SHA-256 path. Its file handle shares
read access while excluding write and delete sharing for the duration of the
hash. This prevents a concurrent writer or replacement from changing the
bytes represented by a stable digest. A Windows regression confirms write
and removal attempts fail while the handle is open and work after it closes.
The existing same-size/same-timestamp archive reconnect test also passed.

The full locked offline all-target Windows suite passed 154 unit tests with
eight opt-in diagnostics ignored and one Tauri MockRuntime integration test.
Formatting, all-target Cargo check and Clippy passed, with six pre-existing
warnings. `npm.cmd run tauri -- build --no-bundle` passed its TypeScript/Vite
production build and optimized Windows Rust build. The unsigned v1.2.0
executable is 24,424,960 bytes with SHA-256
`F557860C2E265F40BB4A5363EAE0576D59B45B03CEC6EC4551B5E6662A7A59C8`.
Existing OpenCascade externalization and large-chunk warnings remain. The
frontend and Studio suites were not rerun because their sources did not
change. The approved network fixture folder is not mapped in this shell, so
no network tests ran. Continue with network-root validation when reachable,
then proceed through remaining A2/A3 acceptance.

## A2 exact-hash metadata-walk reduction and repeated throughput, 2026-12-16

Source/test commit `2a6b90e5e5a78fef454bdc37de5e6e33e2539916` reuses the
catalog-validated metadata object as the stable-hash baseline. The worker now
performs three ancestor/reparse metadata walks per candidate instead of five.
The stable reader still checks the path before opening, compares the opened
handle metadata, and verifies the handle and path after reading. A new
regression rejects a file whose size changed after its baseline was captured.
Cancellation, persistence guards, and exact digest behavior remained covered
by the existing suite.

The optimized diagnostic command
`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --release --lib benchmark_duplicate_hash_worker -- --ignored --nocapture --test-threads=1`
was run twice. Across 256 generated local files of 256 KiB each, worker
throughput was 27.98 MiB/s and 26.89 MiB/s. Across two generated 32 MiB
files, throughput was 187.18 MiB/s and 182.50 MiB/s. These are warm local
synthetic fixtures and may benefit from the Windows file cache. A preceding
single small-file diagnostic recorded 18.04 MiB/s. The repeated observations
are consistent with lower per-file metadata overhead, but they do not prove a
network or cold-disk gain.

The locked offline all-target Windows suite passed 153 unit tests with eight
opt-in diagnostics ignored, plus one Tauri MockRuntime integration test.
`cargo fmt --check`, all-target `cargo check`, and Clippy passed. Clippy
retained six pre-existing warnings. `npm.cmd run tauri -- build --no-bundle`
passed, including TypeScript and Vite, and produced an unsigned 1.2.0
executable of 24,428,544 bytes with SHA-256
`51E9E9EB47E360DF912E14B2064031452CE2847870044AFA1745B27B97CDCF72`.
The Vite build retained existing OpenCascade externalization and large-chunk
warnings. The frontend Vitest suite was not rerun because frontend source did
not change. The approved network fixture location was unavailable in this
shell. Continue with reachable network measurements and live WebView2
progress/cancellation validation, then resume the remaining A2/A3 gates.

## A2 batch metadata validation and rollback, 2026-12-16

Source/test commit `8fdcd44a1b2f939906b1b5aad625e345af119427` validates batch
favorite, tag and collection edits within one transaction. It rejects empty
or oversized requests, no-op updates, duplicate or invalid asset IDs, deleted
assets and stale tag or collection references before writing. Tests verify a
successful multi-model update and confirm missing selected assets or groups
leave all rows unchanged.

The focused three-test batch suite passed. The full locked offline all-target
Windows suite passed 157 unit tests with eight opt-in diagnostics ignored and
one Tauri MockRuntime integration test. Formatting, all-target Cargo check
and Clippy passed with six existing warnings. The Tauri no-bundle build
passed TypeScript, Vite and the optimized Windows Rust build. It produced an
unsigned v1.2.0 executable of 24,416,768 bytes with SHA-256
`ED169E503055D611D4144A6B0ADCB612866F08BC9C0203CB74785F5E15708FE1`.
OpenCascade externalization and large-chunk warnings remain. Frontend Vitest
and Studio service tests were not rerun because their sources did not change.
The approved network fixture location remained inaccessible. Continue with
network archive mutation/offline recovery when reachable, then exercise live
WebView2 progress/cancellation and remaining A2/A3 acceptance.

## A2 batch text validation and rollback, 2026-12-16

Source/test commit 06a4889d96afb624de319a14a2a792ca0263018f adds a single-transaction batch description and notes command. The service rejects empty or oversized selections, no-op requests, non-positive or duplicate IDs, and assets deleted before execution. It validates the complete selection before writes and enforces per-model result-size limits during the transaction, so an invalid later result rolls back earlier writes. Three focused regressions verify append and replace behavior, stale selection rejection, duplicate-ID rejection, and rollback after a later size-limit failure.

The full locked offline all-target Windows suite passed 160 unit tests, with eight opt-in diagnostics ignored, plus one Tauri MockRuntime integration test. Formatting, all-target Cargo check and Clippy passed. Clippy reports six pre-existing warnings. The no-bundle Tauri build passed TypeScript, Vite and optimized Windows compilation. Vitest and Studio service suites were not rerun in this Rust-only increment. Network, installer and live desktop runtime validation remain open.

## A2 batch text UI feedback and single-flight requests, 2026-12-16

Source/test commit 7273d499a4971b58dc2ea8275c88bdf19eedd655 separates the batch text editor into its own component and prevents repeated submissions while a backend operation is pending. Backend errors use an accessible alert, while successful completion uses a status region. The existing explicit confirmation remains. Four jsdom component tests pass for empty-input disabling, correct selected-model payload, confirmation, pending-state lockout and error announcement.

All 97 Vitest tests passed across 30 files. The TypeScript/Vite production build, static IPC/CSP and argument checks, CAD smoke test, and offline npm audit passed. The no-bundle Windows Tauri build compiled the frontend and optimized Rust executable. Existing OpenCascade externalization and large-chunk warnings remain. The locked offline all-target Rust suite passed on current commit 7273d49 with 160 passed, eight ignored, and one integration test. Formatting, all-target Cargo check and Clippy passed with six existing warnings.

## A2 request-scoped archive indexing cancellation, 2026-12-16

Source/test commit `21fc438f7288775c06f3268449952731d94cc4d8` registers each
on-demand archive index operation by a validated request ID. Cancellation is
checked during stable streaming hashes, member listing, external 7-Zip work,
member insertion and before cache publication. A dropped request guard removes
the active registry entry. Preview components cancel on unmount or replacement,
the library cancels superseded work, and the background thumbnail service
cancels indexing when paused or stopped. A regression preserves the prior
archive hash/member index when a request is cancelled. Two registry tests and a
frontend unmount test cover request scoping and cleanup. Full frontend and Rust
validation passed, with details in [the validation plan](validation-plan.md).
This verifies cooperative cancellation at application checkpoints. A blocked
operating-system network read remains uninterruptible until it returns.

## A2 archive inspector cache reuse, 2026-12-16

Source commit `31a5b6f8d7c62c3dff4c421f834677184e787ee8` routes direct
`index_archive` inspection through the same content-verified cache helper used
by `cached_archive_members`. Each request still streams and verifies the
archive SHA-256, preserving detection of content changes that retain file size
and modification time. When bytes are unchanged, the existing member rows and
thumbnail cache are retained. A changed digest triggers reindexing and stale
member-hash and thumbnail invalidation. The regression opens an archive twice
without changing content, then changes a member while preserving archive size
and timestamp and confirms that the index is refreshed.

The focused archive content suite passed 16 tests with one opt-in test ignored,
and all four archive-index request tests passed. The full locked offline
all-target Rust suite passed 166 tests with eight opt-in diagnostics ignored,
plus one Tauri MockRuntime integration test. Formatting, all-target Cargo
check and Clippy passed. Clippy retained six pre-existing warnings and no
correctness findings. The Windows Tauri no-bundle build passed, producing an
unsigned v1.2.0 executable of 24,421,888 bytes with SHA-256
`051C7F13F920098A7FA06936E6ACFA993E0A5616BC39DCEE106CEBB88098F2D2`.
OpenCascade browser externalization and large-chunk warnings remain. Frontend
Vitest, IPC/CSP, CAD and npm audit gates were not rerun for this Rust-only
change, though the production frontend build was rerun by Tauri. Installer,
network-share, Node 22 CI and live WebView2 validation remain open.

## A2 bounded on-demand archive indexing, 2026-12-16

Source commit `93a1dc1aebcd8c5420f8297bc2af65fae19962f4` gives direct archive
index and cached-member commands a shared two-slot semaphore. Requests waiting
for a slot periodically check cancellation while retaining the same semaphore
acquisition future and its queue position. Regressions verify the limit and
that cancelling a queued request releases its registration without taking a
slot. The change does not configure a global worker count for unrelated scan
or file-operation workers. The complete Rust suite, all-target check, Clippy,
formatting and Windows no-bundle build passed.

## A2 cancellable archive duplicate hashing, 2026-12-16

Source commit `6934a58945ba15ae7c5a1135a678a5875efd9843` adds a request
registry and cancel command for the archive-member duplicate review. ZIP
member digests now stream through a 64 KiB buffer and check cancellation at
each read boundary. Archive snapshots and member indexes receive the same
cancellation signal. External 7-Zip listing and extraction are cancellable,
including termination of the child process. Hash results remain buffered until
the source archive is reverified and are published together in a transaction.
The review UI cancels its active archive immediately, stops subsequent
archives, and reports that completed archives remain available. Unmount cleanup
also cancels active work.

Regressions cover cancellation after a streamed read, request-ID validation and
cleanup, member size and limit checks, and UI cancellation IPC plus completion
feedback. The full locked offline all-target Rust suite passed 169 tests with
eight opt-in diagnostics ignored, plus one Tauri MockRuntime integration test.
All 99 frontend tests passed across 32 files. Formatting, all-target Cargo
check, Clippy, TypeScript/Vite production build, IPC/CSP and argument checks,
STEP/IGES CAD smoke tests, offline npm audit and the Windows Tauri no-bundle
build passed. Clippy retained six pre-existing warnings and no correctness
findings. The unsigned v1.2.0 executable is 24,479,232 bytes with SHA-256
`B45FC1D65F3087AB76C8A1784915B00842EEBEBBACE00A983DD551FA60298E13`.
OpenCascade externalization and large-chunk warnings remain. The mapped
network fixture was unavailable, so live UNC cancellation and performance were
not validated. Installer generation, live WebView2, Node 22 CI and signing
remain open.

## A2 bounded archive duplicate hashing and interrupted-work recovery, 2026-12-17

Source commit `3e55350` places archive duplicate hashing behind a separate
two-slot semaphore. Queued work checks cancellation while retaining one pinned
acquisition future, matching the cancellation-aware queue behavior used for
archive indexing. Source commit `f93960d` adds a ZIP-level cancellation hook
for deterministic testing. The test cancels after the first of two real ZIP
members has been hashed, then confirms the previous hash row remains and no
partial row for the interrupted work is present. A separate transaction test
cancels after staging and verifies rollback preserves the original hash rows.
The worker also passes cancellation through stable archive hashing, member
index verification and external 7-Zip listing/extraction.

Seven focused Rust cancellation tests passed. The complete locked offline
all-target Windows suite passed 173 tests with eight opt-in diagnostics
ignored, plus one Tauri MockRuntime integration test. Formatting, all-target
Cargo check and Clippy passed. Clippy retained six pre-existing warnings and
no correctness findings. The current no-bundle Tauri build passed and produced
an unsigned 24,342,016-byte v1.2.0 executable with SHA-256
`542219A56D549507B0F98644B165E36FDCA7419734E9741F1ABA437111270D73`.
The frontend suite passed 99 tests at the preceding UI checkpoint, and the
current Tauri build reran the production frontend build. Live network-share,
WebView2, installer and signing validation remain open.

## A2 archive duplicate hashing progress, 2026-12-17

Source/test commit `1bd1ec6bf78378de8ca9331a17231385393eec63` adds request-scoped per-member progress events to archive duplicate hashing. Follow-up `3394808` separates bytes-read progress from verified-member state, which is set only after EOF and declared-size validation. ZIP progress is emitted at the start, at 4 MiB or 100 ms intervals, and at member completion. The current external 7-Zip wrapper only supports member start/completion progress. The UI displays the active member and byte counts and filters events by active request ID. The ZIP cancellation integration test cancels from a completion progress event and verifies hash publication remains atomic. A frontend test verifies progress display and stale-event rejection. The full 100-test frontend suite, 173-test Rust suite (eight ignored diagnostics), Tauri MockRuntime event test, formatting, all-target Cargo check and Clippy passed. Clippy has six pre-existing warnings and no correctness finding. The Windows no-bundle build produced an unsigned 24,434,688-byte v1.2.0 executable with SHA-256 `88AD0FB01DD2E8044D45925E486A24940651163903928B1B4BE3B3F767649E0D`. Live WebView2 and network-share progress responsiveness remain unverified because the approved test location does not resolve in this shell. Authenticode reports `NotSigned`, and no installer was generated.


## A1 translation-stable geometry moments, 2026-12-17

Source commit `417900f` addresses numeric instability in the geometry descriptor. The prior implementation accumulated first and second moments from absolute world coordinates, then subtracted the centroid. A synthetic box translated to 1e9 units failed with `Invalid geometry moments`. The updated fingerprint subtracts the first nondegenerate vertex before moment accumulation. A regression confirms that the exact normalized triangle-edge signature and approximate score remain unchanged at that offset. The broader synthetic negative fixture compares against 17 unrelated primitives and currently reports no candidates above the UI 80% threshold. These tests demonstrate deterministic fixture behavior only, not corpus precision. The focused suite passed 11 tests, and the complete frontend suite passed 100 tests across 32 files. Build, IPC/CSP, CAD smoke tests, and offline npm audit passed. The Tauri no-bundle build produced an unsigned 24,434,688-byte executable, SHA-256 `F6BBCCB82F0D916A310C599B0E919CFE3AA01F1428AD413B8BB5B29B3B6D3DC4`. Rust source was unchanged; the most recent full Rust suite passed at `3394808`.


## A1 repeated-component hard-negative measurement, 2026-12-17

Source/test commit `ed4fe3a7e9541bad6e58c6d92f45b1ef9858dabd` measures a known geometry false candidate. Two assemblies built from identical boxes with 5% different component spacing retain the same normalized triangle-edge fingerprint and score 0.921808658495187, above the 80% threshold. They remain candidates requiring manual review. The test distinguishes exact file bytes from geometric similarity and does not trigger a merge. Seventeen unrelated primitive fixtures remain below threshold. This synthetic set is intentionally limited and is not a precision estimate. The focused fingerprint suite passed 12 tests, and the full frontend suite passed 101 tests across 32 files. The change only adds a test, so the previous production build remains valid.

## A2 selected-location preview and sidecar access, 2026-12-17

Source/test commit `a7c7bcffd598bc0fe472db0b9f66fac3ffdebc3a` passes the selected filesystem location through model bytes, 3MF metadata, thumbnail workers, print-volume preview and OBJ/glTF/FBX sidecar reads. The backend looks up the exact file-location row for the requested asset and requires an available row in an enabled source with a supported format. This closes a duplicate-location mismatch where model geometry and MTL/texture content could previously come from different copies of the same asset. A Rust regression stores distinct model and MTL bytes in two synthetic locations for one asset, verifies that reading location 11 returns its material, and rejects an asset/location mismatch. Focused frontend companion tests passed 2/2. The full frontend suite passed 101 tests across 32 files. TypeScript/Vite, IPC/CSP and argument checks, CAD smoke tests and offline npm audit passed. IPC reported 172 registered commands, 145 literal calls, 200 literal payloads and five dynamic helper groups for manual review. The full locked offline all-target Rust suite passed 174 tests with eight opt-in diagnostics ignored, plus one MockRuntime event integration test. Formatting, all-target check and Clippy passed, with six existing non-correctness warnings. The Windows no-bundle build produced unsigned v1.2.0 `modelvault.exe`, 24,391,680 bytes, SHA-256 `7378013739A1559A67C39497C1CD83574CC70AECA7BC538868CB565906D5E493`. Authenticode reports `NotSigned`. The build emitted existing OpenCascade externalization and large-chunk warnings. The approved disposable network fixture folder remains inaccessible in this execution shell. WebView2 runtime, network root, installers, upgrades, rollback and signing remain open.
## A1 geometry algorithm 3 distribution descriptor, 2026-12-17

Source/test commit 36483598c5462b2f11d044498307552129d025b4 versions the geometry fingerprint as algorithm 3 in both TypeScript and Rust. It adds a bounded, scale- and rotation-invariant radial fourth moment integrated with degree-four quadrature over triangle surfaces, and raises moment-distance sensitivity. An initial radial feature alone did not lower the known 5% two-box spacing negative, so the final comparison also uses the measured spatial-moment difference. The repeated-component pair now falls below the 80% review threshold. Rigid transforms, mirrors, uniform scale, a translation to 1e9 units, regular subdivisions, anisotropic retessellation, equivalent cross-format triangles and 17 unrelated primitive negatives pass the local fixtures. The focused suite passed 13 tests and the full frontend suite passed 102 across 32 files. This synthetic calibration does not measure real-corpus false matches or false negatives.

A same-process 199,692-triangle synthetic box benchmark measured 400 ms using algorithm 2 and 482 ms using algorithm 3, a 20% increase on that fixture. The locked offline all-target Rust suite passed 174 tests with eight opt-in diagnostics ignored, plus one MockRuntime event integration test. Rust formatting, all-target check and Clippy passed with six existing warnings and no correctness findings. Production frontend, IPC/CSP, argument, CAD smoke and offline npm audit checks passed. The Windows no-bundle build produced unsigned v1.2.0 modelvault.exe at 24,391,680 bytes, SHA-256 633E8461088D4B2B9D6B23614F320E952F3CA747AAB16EF49B702BD13B2CC094; Authenticode reports NotSigned. Installer, WebView2, cold-storage/network throughput, Node 22 CI and representative model corpus gates remain open.

## A1 Rust similarity alignment and AMF cross-format coverage, 2026-12-17

Source/test commit `e41af461b41be582dd0525a2b353a3ec1f867df0` fixes a backend scoring mismatch left by the algorithm 3 descriptor expansion. Rust had required 35 entries and sliced only three moments, while TypeScript produced and scored 36 entries with four moments. The backend now uses named descriptor constants, requires the current 36-value schema, scores all four moments with matching sensitivity, and has a regression proving the radial fourth moment affects the result. AMF is included in candidate, preview-byte, source snapshot, failure identity and progress eligibility gates. A synthetic database test verifies AMF candidate dispatch, and a jsdom AMF/OFF triangle test verifies the shared signature across units and formats.

Focused geometry and AMF tests passed 15/15. The full frontend suite passed 103 tests across 32 files. The production build, IPC/CSP and argument checks, STEP/IGES smoke tests and cached offline npm audit passed. The all-target locked offline Rust suite passed 174 tests, with eight opt-in diagnostics ignored, plus one MockRuntime event integration test. Rust formatting, all-target check and Clippy correctness checks passed. Clippy emitted six existing non-correctness warnings. The Windows no-bundle build produced unsigned v1.2.0 `modelvault.exe`, 24,369,664 bytes, SHA-256 `A1C2DBCBB69CF56593E070F97F827C3846B0AD42A5F6295D027B6C5DA73F31CA`; Authenticode reports `NotSigned`. The authorized mapped test root was unavailable, so share-only tests did not run. Node 22 CI, runtime WebView2, installer, upgrade, rollback, signing and representative-corpus precision gates remain open.

## A2 bounded AMF archive preparation and thumbnail capability, 2026-12-17

Source/test commit `b9dcbe11b09ac4d81c780e94db6bcb9b210af084` routes AMF inputs through a bounded preparation step before Three.js XML parsing. Raw inputs are capped at 64 MiB. ZIP-backed AMF files are limited to 4,096 entries and 128 MiB aggregate expanded data, must contain exactly one `.amf` member, and are reduced to that member in memory before parsing. XML document-type declarations are rejected to prevent DTD/entity processing. Tests cover raw and zipped AMF preparation, missing and ambiguous members, entry and expanded-size limits, malformed ZIP data and DTD rejection. The existing AMF preview regression and equivalent AMF/OFF geometry fixture pass.

The background thumbnail worker allowlist deliberately remains STL, PLY and OFF. Three.js `AMFLoader` constructs `DOMParser`, which is not available in the current DOM-free worker context. The UI says AMF thumbnails are generated on demand. An install attempt for a worker-safe XML parser dependency failed because the configured npm registry hostname did not resolve from this shell. No dependency or lockfile change was persisted. A supported parser dependency or a separately tested worker-safe parser is still required before adding AMF to background jobs.

The focused AMF and thumbnail tests passed 9/9. The full frontend suite passed 108 tests across 33 files. The production build, IPC/CSP and argument checks, CAD smoke tests and cached offline npm audit passed. The Windows no-bundle build produced unsigned v1.2.0 `modelvault.exe`, 24,373,760 bytes, SHA-256 `6E6EBC914755B611B8AD1564959986F13BD615E6A64A73FC99DF98AAC28903EE`; Authenticode reports `NotSigned`. Rust source did not change in this increment and was last fully validated at `e41af46`.

## B12 X05 raised-rim coaster, 2026-12-17

Source/test commit `72a5315b81c8659706021db7792e2ad3fd587f63` adds X05 to the versioned print gallery and Printing Studio. A constrained recipe generates a 50–150 mm circular coaster with 2–8 mm body thickness, a 0–3 mm rim, 1–12 mm rim width, and a combined height no greater than 10 mm. STL exports use the existing job and artifact pipeline, and the shared STL-to-3MF path produces a single-material 3MF.

The regression tests verify schema exposure, invalid dimension rejection, X05 provenance, reported fit dimensions, closed consistently oriented STL edges, positive volume and valid oriented 3MF topology. Focused service tests passed 2/2. The complete service suite passed 48/48 with a repository-local short pytest base directory. The frontend suite passed 116 tests across 35 files, the workspace preset filter passed 3 tests, the production build and no-bundle Windows Tauri build passed, IPC/CSP/argument checks and STEP/IGES smoke tests passed, and Python `compileall` passed. The first default-temp Python run had four Windows rename failures from the sandbox's long temp path, while 43 tests passed. A rerun with the short base directory passed all 48 tests. Ruff and Black are not installed. The build artifact is unsigned. Text/art relief, slicer validation, physical cup fit and print-quality review remain open, so X05 is partial.


## Current A2 format checkpoint

Source/test commit `5b9103000941da67fcdfb4472a8109c0134e5d45` extends background thumbnail workers to parse self-contained GLB geometry. External buffer/image resources and BasisU texture transcoding are deferred. The focused and full frontend suites, production build, IPC/CSP and argument checks, CAD smoke checks, and cached offline npm audit passed. The exact commands and counts are in `validation-plan.md`. This is a narrow format increment and does not close the remaining A2 runtime, network or sidecar acceptance.

## Current A2 worker format checkpoint

Source/test commit `8f10f7fb21965dca5890c74b6188da870d10ac50` adds worker thumbnails for embedded GLB and glTF geometry. Resource and BasisU classification now runs in the worker, which returns a typed deferral response for unsupported background inputs. Sidecar-aware visible previews remain unchanged. Focused tests, the full frontend suite, production build and IPC/CSP checks passed. Exact command results and limitations are in `validation-plan.md`.

## Current A2 FBX checkpoint

Source/test commit `6ed09c4e124874abfbf20a55728fe6de9d0ecd9c` adds worker-backed FBX thumbnail parsing for files without external image dependencies. External texture references are classified in the worker and deferred without a failure retry. The focused suite passed 12 tests, the full frontend suite passed 132 tests, and the production build and IPC checks passed. Exact command output and remaining runtime gates are recorded in `validation-plan.md`.

## Current local validation and A5 boundary, 2026-12-17

At application source/test commit `6ed09c4e124874abfbf20a55728fe6de9d0ecd9c`, the full local frontend, Rust and Studio service suites passed. Rust file-operation and relocation regressions also passed, with only the two explicitly gated network-share tests skipped. Same-size/same-timestamp archive changes, changed member content, stale thumbnail/cache results, cancellation, interruption and large archive behavior passed their existing local regressions. This continuation did not identify a failing core regression.

The Windows release executable compiled successfully. NSIS packaging stopped because Tauri could not resolve its download host. No current installer was generated. The authorized share is unavailable to this shell, while WebView2, Node 22 CI, install/upgrade/rollback, signing and broad geometry corpus precision remain external gates. A5 is therefore a provisional implementation baseline only, which permits continued isolated Stage B work under the existing optional-service boundary. Production readiness remains open. Exact commands and outcomes are in [validation-plan.md](validation-plan.md) and [PROGRESS.md](PROGRESS.md).


## Current A2 archive, network and stale-thumbnail checkpoint, 2026-12-17

The authorized network fixture root was reachable. Synthetic archive replacement, source scan/reconnect, copy-journal recovery and share-permission recovery tests passed and cleaned their own fixture directories. The 32 MiB optimized archive diagnostic measured 0.570 seconds to write a same-size/same-timestamp replacement, 1.691 seconds to reindex changed content, and 0.228 seconds to verify unchanged content and reuse the index. The 64 KiB content-hash buffer was retained because the repeat-buffer sample did not show a reliable improvement from larger reads.

Frontend test commit `949a98e` verifies that a thumbnail result completed after a same-metadata rescan is not shown by the mounted card. The IPC rejection is mocked in this test; the separate Rust scanner regression validates stale persisted-write rejection. The 133-test frontend suite, production build and IPC checks passed. Cold server loss, blocked operating-system reads, live WebView2 behavior, and large-library acceptance remain open.

## A2 geometry-only OBJ thumbnail workers, 2026-12-17

Source/test commit `d412ba6` extends worker thumbnail parsing to OBJ files without `mtllib` companions. The worker returns a typed deferral for material-library references, and the background service treats that outcome as a deferred resource instead of a failed attempt. Visible filesystem OBJ rendering remains on the selected-location companion reader. Visible archived OBJ rendering bypasses the worker and uses the archive-hash-verified companion batch. The shared material-library detector matches horizontal whitespace on a single OBJ directive line, avoiding a prior multiline-whitespace false positive. Tests cover raw geometry-only input, comments and empty directives, raw and archived material references, existing archive companion loading and worker-selection policy. The full frontend suite passed 137 tests across 38 files. Production build and IPC/CSP checks passed with the existing externalization and chunk-size warnings. Rust and Python sources did not change. WebView2 behavior and large-library performance remain unverified.

Test commit `951804b` exercises the background sweep with a deferred OBJ candidate. The test asserts that the service reports the deferral, does not cache a thumbnail, does not write an error result and leaves failed attempts at zero. The latest complete frontend suite passed 138 tests across 39 files, with build and IPC/CSP checks passing.

The current branch validation at `45e82b3` also reran the locked offline Rust all-target suite, formatting, all-target check and Clippy. Rust passed 174 unit tests, with eight ignored diagnostics and one Tauri MockRuntime event test. Formatting and check passed. Clippy reported six existing warnings and no errors. A Tauri executable build from the latest OBJ source remains to be run.

## A2 activity center preserves long-running scans, 2026-12-17

Source/test commit `c227624` fixes an activity-center query gap. Previously, the UI calculated active counts from the 20 newest scan jobs, which could omit an older job still running after enough newer scans completed. The activity response now returns the exact count of all running/cancelling scans, up to 100 active rows, and a separate list of the 20 newest inactive rows. UI text reports omitted active rows when the active total exceeds the display cap. Focused backend and frontend tests passed. The full frontend suite passed 139 tests across 40 files, and the locked offline Rust suite passed 176 tests with eight ignored diagnostics plus one MockRuntime event test. Rust formatting/check passed and Clippy retained six existing warnings. The no-bundle Windows executable built successfully. Runtime WebView2 and tray behavior remain unverified.

## A3 copy-loop storage exhaustion, 2026-12-17

Source/test commit `b65c18a` routes an injected storage-full write error through the production copy function after a partial write. The durable journal classifies the destination for review, incomplete content is not accepted, the original remains unchanged, and a later verified retry and undo succeed. The full-volume condition itself remains unverified. Focused copy tests passed 11 with two share tests ignored. The locked all-target Rust suite passed 176 tests with eight ignored diagnostics and one MockRuntime event test. Formatting, all-target check and Clippy passed, with six pre-existing Clippy warnings. The current Windows no-bundle executable built successfully and remains unsigned.

## B2 queue resource admission, 2026-12-17

Source/test commit `14d1a6c` adds atomic admission control to the durable SQLite job queue. It caps active work at 100, batches at 32, and routes single submissions, retry, resume and scheduled jobs through the same capacity policy. Batches are all-or-none. Scheduled work remains due while the queue is full. Health reports queue capacity and API rejection uses HTTP 429. Four focused capacity tests passed. The full Python 3.12.16 suite passed 56 tests and byte-compilation passed. Artifact storage and job/event history still need bounded retention.

## B2 artifact-store quota, 2026-12-17

The service now accounts for existing artifacts, in-flight upload reservations and bounded worker output reservations against a configurable total quota. The default is 10 GiB. Upload content is hashed while streamed, quota is reserved before each write, duplicates do not create another stored copy, and full storage returns HTTP 507. Processing jobs reserve maximum output capacity before they start. Workflow transforms and two-stage generation reserve for their intermediates. Startup clears only UUID-named service partials after taking the single-process data-directory lock. Failed output admission preserves the queued job request and records a quota error. Five focused storage/API regressions passed. Seven adjacent quota and API checks passed after the final source assertions. The complete service suite passed 61 tests in 116.24 seconds, and `compileall` passed. The current quota is logical service accounting. External programs must not write into the service artifact directory while it is running. Historical job/event retention and GPU/remote deployment limits remain open.

## B2 bounded job and event history, 2026-12-17

Source/test commit `d6e1d13` adds age/count retention for terminal job rows, defaulting to 90 days and a 10,000-row target. The positive integer settings are configurable. Active and interrupted work remains. Retry parents are retained while descendants reference them. Each job retains its latest 100 events. Cleanup runs on startup and hourly, removes events with deleted rows, and leaves artifacts and recipes untouched. Health exposes limits and cleanup outcome. Three focused regressions passed, and the full Python 3.12.16 suite passed 64 tests in 118.43 seconds. `compileall` and `git diff --check` passed. Event and job cleanup is transactional at row level. It does not shrink a SQLite file to reclaim existing high-water disk allocation.

## B2 authenticated diagnostics route, 2026-12-17

Source/test commit `54f47b2` adds authenticated aggregate service diagnostics. Queue statuses and ages, worker thread state, storage quota and cleanup state can be reviewed without paths or credentials. The running-age field is idle time since a persistent job update. Two focused checks passed, and the complete Python 3.12.16 suite passed 66 tests in 121.77 seconds. `compileall` and diff checks passed. Remote worker, GPU telemetry and live T4 tests remain external.

## B2 local model/provider registry, 2026-12-17

Source/test commit `91fb484` adds authenticated, read-only `/v1/models` schema v1. It distinguishes disabled, unavailable and ready TripoSR, ComfyUI and rembg providers. Ready capability data includes validated CPU/CUDA device metadata, the probed Torch version, discovered safe checkpoint filenames and the rembg model hash. Model licenses are explicitly unverified. No install/update/download interface exists. Three synthetic-provider tests passed, along with the full 69-test Python 3.12.16 suite in 126.88 seconds. `compileall` and `git diff --check` passed. Hardware inference, package/model licensing and model installation remain open.

## B2 offline SQLite compaction, 2026-12-17

Source/test commit `938f9d3` adds an offline database maintenance command. It requires the exclusive service lock, validates the existing database, checkpoints/truncates its WAL, runs `VACUUM`, and checks integrity after compaction. Artifact files are outside its scope and remain in place. The command reports sanitized errors without printing the data-directory path. Four focused tests passed. The complete Python 3.12.16 service suite passed 73 tests in 120.33 seconds. Byte-compilation passed. Active-service refusal, a 4.9 MB disposable database shrinking, artifact preservation, injected VACUUM failure and lock release were verified. A live service database, low-disk volume and network-mounted data directory were not tested.

## B2 model inventory path filtering, 2026-12-17

Source/test commit `ff18ee4` validates both discovered and selected ComfyUI checkpoint names before the authenticated model inventory returns them. Unsafe path-like names do not appear in model rows, selected state or checkpoint counts. A synthetic path regression passed, along with the full Python 3.12.16 service suite at 74 tests and `compileall`. No provider engine or weights were downloaded.

## A3 source reparse-point test gate, 2026-12-17

Test commit `6ee3269` adds a source-directory junction replacement regression to the Windows copy journal. The test and the existing destination-junction test both self-reported skips because the managed runner denied creation of the disposable junction. Their safety assertions did not execute. The full Rust suite passed 177 test functions, with eight opt-in tests ignored and one MockRuntime event test passing. The copy module reported 12 successful test functions and two ignored share tests, while its two junction tests self-skipped. Formatting, all-target check and Clippy passed. Clippy retained six existing warnings after one test-module dereference warning was corrected. Reparse-point validation remains open. No alternate fixture-creation method was used.


## B12 X07 layered filament relief, 2026-12-17

Source/test commit `663c8df4afea9c445f645bb744685dcb73231910` adds the local
X07 workflow.

The local X07 workflow accepts bounded PNG/JPEG recipes, maps brightness to a
base plus up to four discrete Z layers, and writes a closed mesh with actual
3MF facet material assignments. The service limits the working grid to 64 by
96 cells, validates distinct palette colors, reports fitted dimensions, and
supports progress and cancellation. It stages output in a private sibling
directory and only publishes after successful completion, without replacing an
existing destination. Python regressions cover topology, colors, deterministic
bytes, input bounds, black-to-base mapping, the maximum supported grid,
mid-export cancellation, output preservation, and the authenticated API/job
path. Rust IPC validation and the gallery editor are covered by their own
tests. All automated local gates passed. A representative multicolor slicer
import and physical print remain unverified.

## A3 review and undo destination pinning, 2026-12-17

Source commit `34cb1632ec2adaf3c869677cf0cb26b8ca6a4054` holds destination ancestor handles while verified copy
review and durable undo perform path-based operations. This prevents Windows
directory replacement during hash verification, journal completion,
quarantine and deletion. Recovery journals are rejected if their recovery
path has moved outside the reviewed destination folder. Two Windows handle
tests and a cross-platform recovery-path tampering test pass. The locked
all-target Rust suite passed 187 unit tests with eight ignored diagnostics,
plus one MockRuntime event test. Formatting and all-target checking pass, and
Clippy passes with six existing warnings. Junction tests were run with output
enabled and self-skipped because Windows denied creation of the disposable
fixtures. Network-share acceptance remains unavailable in this shell.

## A3 persistent journal discoverability, 2026-12-17

Follow-up commit 794f74d79960206deec0f69900da29b88d6460c8 retains all prepared, running, review and undoing plans in the file-copy history response, even if more than 20 newer completed plans exist. The regression confirms an older interrupted undo remains discoverable and resumes successfully. The current all-target Rust suite passed 182 unit tests with eight diagnostics ignored, plus the MockRuntime event test. Formatting, check and Clippy passed with six existing warnings.

A no-bundle Windows release build completed against this source. It produced an unsigned version 1.2.0 executable at 24,474,624 bytes with SHA-256 F97B82AE4AA4560C22296627D0F92C44D8B4BABEEA04AC10A2DB3C09CC4328E6. Authenticode reports NotSigned. The build retained the existing OpenCascade externalization and large-chunk warnings. MSI remains unavailable because the earlier bundler attempt could not resolve GitHub to fetch WiX.

## B12 X04 multicolor wall sign, 2026-12-17

The sign schema, gallery entry, API route, worker, and Printing Studio editor
now create a bounded millimeter mesh with separate 3MF facet material
assignments for the body and raised text. STL requests are rejected for this
template. The output uses actual mesh facet properties rather than a texture
claim and includes dimensions, thickness, color, and template provenance.
Tests parse the generated 3MF, check both material indices, verify closed
consistent winding, reject invalid parameters, and confirm cancellation before
publication. The first complete service run found one outdated gallery-ID
assertion. After updating the expected set, all 77 Studio service tests and
Python byte-compilation passed. The 139-test frontend suite, TypeScript/Vite
production build, IPC/CSP/payload checks, CAD smoke tests, and offline npm audit
passed. The current Windows preview build also completed with the dedicated
preview identifier. Slicer and physical-print acceptance remain open.

## B2 CUDA runtime and device capability reporting, 2026-12-17

The opt-in TripoSR probe now reports the PyTorch version, validated CUDA runtime version, CPU fallback, and up to two separately identified CUDA devices. GPU metadata includes a sanitized display name, compute capability, and total VRAM. Probe normalization rejects duplicate or unsupported device IDs, invalid kinds, malformed names or capabilities, and invalid memory values. The authenticated model inventory returns only the validated metadata. It does not include local model paths or current free VRAM.

Synthetic tests cover two independently addressable 16 GiB T4-like devices, CPU retention, malformed capability/version data, unsafe device names, duplicate and unsupported device IDs, and invalid memory values. The complete service suite passed 79 tests in 125.69 seconds, and Python byte-compilation passed. These tests do not run the optional TripoSR probe, CUDA, real inference, or T4 hardware. Driver compatibility, model fit, live utilization, GPU scheduling, and OOM recovery remain open.

## A2 first-install restore failure recovery, 2026-12-17

Source commit `ebcd457c7e664f3fc3e5894014e1fb4bb197269b` removes the partial catalog and SQLite sidecars created by a failed restore when no prior catalog existed. The staged backup remains available for retry. If a catalog is absent but orphaned WAL, SHM, or journal files already exist, restore stops and preserves them for manual review. Seven focused restore tests passed. The locked all-target Rust suite passed 192 tests with eight opt-in diagnostics ignored and one MockRuntime event test. Formatting, all-target checking, and the isolated Windows preview build passed. Clippy completed with six existing warnings. Abrupt process termination and real disk-full restore recovery remain open external validation.

## A2 abrupt first-install restore interruption regression, 2026-12-17

The restore suite now launches its own test binary as a child process and exits
while the child holds an uncommitted SQLite write transaction on a newly claimed
catalog path. The parent confirms the hot rollback journal and validated
`restore-pending.db` remain after process termination. A subsequent normal
restore recovers the database, validates the replacement catalog, and moves
the staged file to the applied archive name. The focused test and complete
locked all-target suite pass. This verifies process-exit recovery in the local
Windows test environment. It does not simulate machine power loss, device
failure, or actual disk exhaustion, which remain release acceptance gates.

## A2 durable resumable scan work, 2026-12-18

Migration 029 adds a source scan work table keyed by job and path. New file and
directory discoveries are persisted in 256-item batches, with unique file
counts. A new scan retains only recent per-source recovery queues. Resume
re-enumerates completed directories, requeues failed work, and validates
completed files before processing. Bounded geometry is rechecked to detect
stale fingerprints and thumbnails despite identical size and modification
time. Every completed archive is requeued and streamed through the existing
SHA-256 archive verifier. If unchanged, archive member extraction is skipped;
if changed, the member index and derived thumbnail state are refreshed. This
deliberately reads large archives during resume to preserve same-metadata
correctness. The UI exposes Resume and Start over, and incomplete/offline scans
do not mark prior catalog locations unavailable.

Six focused Rust tests cover archive member replacement after a catalog
reopen, stale geometry and thumbnail invalidation, interrupted queue recovery,
unavailable-source preservation and reconnect, a 16 MiB archive revalidation,
and 10,000 queued files across bounded batches. The synthetic 16 MiB archive
revalidation took 0.990 seconds locally. It does not establish network-share
latency or cold-server throughput. The full locked offline all-target suite
passed 206 unit tests with eight optional diagnostics ignored, plus one
MockRuntime event test. Vitest passed 144 tests across 41 files; the frontend
build, IPC/CSP checks, Cargo check and formatting passed. Clippy completed with
six existing warnings. The no-bundle Windows Tauri build passed. Migration
tests now cover schema 29 upgrades, including preserved catalog relationships.

This change does not prove recovery after killing the live application while
an OS or network read is blocked. Manual UI behavior, true network-share
disconnect/reconnect, and very large remote-archive throughput remain
acceptance checks.

## A2 scheduled retries resume saved scan work, 2026-12-18

Source/test commit `ce8374a` and migration 030 add durable scheduler-origin records, backfilled from active
scheduled jobs, and an index for source/status recovery lookup. On a due retry,
the scheduler selects the newest interrupted, partial or failed scheduled job
for that enabled source only when saved scan work exists. The scanner reuses
the existing job and queue, restores its active scheduled marker, and applies
the existing bounded retry timing. New scheduled runs record both durable
origin and active-run markers. Manual work remains ineligible for automatic
scheduled resumption. Successful/cancelled jobs release the durable marker,
removing a schedule clears its source markers, and pruning old saved queues
also releases orphaned markers. Startup recovery continues to mark unfinished
jobs interrupted and advance retry state transactionally.

Focused selector and startup-recovery regressions passed. The migration matrix
also verifies that upgrading schema 26–29 preserves active scheduled-job origin
markers through the new migration. The full locked
offline Rust suite passed 207 tests, with eight optional diagnostics ignored,
plus one MockRuntime event test. Schema migration and backup-version acceptance
now extend through version 30. This verifies selection and persistent recovery
state; it does not simulate an actual scheduler-thread restart during a live
filesystem scan.

## A2 scheduled-retry queue retention, 2026-12-18

Source commit `337dbf5` corrects a scan-work retention edge: starting newer
manual scans previously allowed the four-job cleanup to delete a still-eligible
scheduled retry queue. The pruning transaction now preserves older failed,
partial or interrupted scheduled jobs while they retain queued work. It still
prunes obsolete manual work and clears scheduled markers when no work remains.
A regression verifies that an old scheduled queue remains selectable after
pruning while an equally old manual queue is removed and the four newest queues
remain.

The locked offline Rust suite passed 208 tests, with eight opt-in diagnostics
ignored, plus one MockRuntime event test. Cargo check and formatting passed;
Clippy passed with six existing warnings. The frontend and production build were
not rerun for this Rust-only increment. Cargo target usage stayed at 7.48 GiB,
below the configured 10 GiB target, so no cleanup ran.

## A2 bounded scan-history maintenance, 2026-12-18

Source commit `829e155` bounds scan activity history to the 100 newest jobs,
matching the desktop scan-history query. Active jobs and any older job with
persisted scan work are preserved, so scheduled and manual recovery queues are
not discarded by activity cleanup. In the scan-start transaction, eligible old
terminal jobs have their `scan_errors` rows removed before their job rows to
respect the existing foreign key. No model files or catalog locations are
removed.

The regression covers an old scheduled job with saved work, an active job,
retained recent diagnostics, and deletion of an older terminal job with its
error rows. The locked offline Rust suite passed 209 tests, with eight optional
diagnostics ignored, plus one MockRuntime event test. Cargo check, formatting
and Clippy passed with six existing warnings. Cargo target usage remained
7.48 GiB. Frontend and committed-source Tauri builds predate this Rust-only
increment; the Stage A gate remains open.

## A2 source-removal recovery cleanup, 2026-12-18

Removing a library source now runs in a transaction that first rejects active
scans, removes saved work and automatic scheduled-resume markers for jobs
belonging to that source, and then deletes the source row. Scan jobs and their
diagnostics, catalog locations, and original files are preserved. This avoids
leaving recovery queues that can never be associated with an enabled source.
The UI confirmation describes the retained and removed data. A focused
regression covers source isolation, history and location retention, stale work
cleanup, and rollback when an active scan prevents removal.

The current local locked offline Rust suite passed 210 tests, with eight
optional diagnostics ignored, plus one MockRuntime event test. Cargo check,
formatting and Clippy passed with six existing warnings. Vitest passed 144
tests across 41 files after generated artifact snapshots were excluded; the
frontend build, IPC/CSP checks and STEP/IGES CAD smoke test passed. The
committed-source Tauri build predates this increment. Cargo target usage
remained 7.48 GiB, below the 10 GiB target, so no cleanup ran.

## A2 portable relationship metadata, 2026-12-18

Portable JSON export now includes linked companion file names and labels, plus
version target model paths and labels. Import maps version references through
the same validated path-remapping and catalog-resolution rules used for model
records. It writes a version relation only after both records resolve to
catalog assets, rejects self-links and duplicate resolved targets, and rolls
back the complete batch on ambiguous relationships. Companion import updates a
label only when a same-owner catalog link with that filename already exists;
missing targets increment the missing count, while ambiguous filename matches reject the batch. No companion bytes are
copied, and portable input cannot create an arbitrary file path for later
reading. Legacy JSON without the new optional fields remains accepted. Full
catalog backups continue to preserve all relationship rows. Custom thumbnails
remain outside portable JSON.

Validation: the portable import/export group passed 8 tests after the final
ambiguity regression. It covers export/import round trip, preview read-only
behavior, path remapping, existing companion label updates, version-link
restoration, legacy JSON compatibility, self-link rejection, ambiguous path
matching, and transaction rollback. The latest full offline Rust suite passed
212 tests, with eight optional diagnostics ignored, plus one MockRuntime event
test, before the final ambiguity-only regression was added. Cargo check and
Clippy passed with the same six existing warnings. Vitest passed 144 tests
across 41 files, the production frontend build and IPC/CSP checks passed, and
Cargo target usage remained 7.48 GiB.

## A2 abrupt scan-process recovery, 2026-12-18

A test-only child process scans a synthetic directory and pauses immediately
after the discovered-file work batch commits. The parent forcibly kills the
child, reopens the same SQLite catalog through startup initialization, verifies
the job becomes `interrupted` with pending file work intact, and resumes the
job to completion. This exercises process termination and catalog reopen at an
actual committed scan checkpoint. It does not simulate failure inside an open
SQLite transaction, power loss or a blocked filesystem read. The focused
regression passed, and the complete locked offline suite passed 214 unit tests
with eight optional diagnostics ignored, plus one MockRuntime event test.

## A2 portable custom thumbnails, 2026-12-18

Portable records now include custom-thumbnail MIME and Base64 data when a
catalog entry has one. Export validates PNG/JPEG signatures and rejects an
individual image over 4 MiB or a total over 24 MiB. Import checks encoded
length before decoding, verifies MIME/signature and decoded size, and validates
the aggregate limit before opening the mutation transaction. Apply replaces a
thumbnail only for a matched asset whose record carries one; preview and older
records remain non-mutating. Physical companion bytes are still not copied.

The portable import/export group passed 9/9, including image-byte round trip,
preview preservation of the destination thumbnail, legacy JSON, invalid
encoding, MIME mismatch, per-image and total-byte boundary checks. The full
locked Rust suite passed 215 tests with eight optional diagnostics ignored,
plus one MockRuntime event test. Vitest passed 144 tests across 41 files, and
the TypeScript/Vite production build passed with existing OpenCascade
externalization and chunk-size warnings.

## A2 portable import-preview summary, 2026-12-18

Portable import now returns a structured summary instead of an ambiguous two-number tuple. It reports matched models, missing model or relationship references, supplied thumbnail records, same-owner companion labels that resolve unambiguously, and version links whose targets resolve. Preview and apply share this calculation; the preview path performs no writes. The UI renders the named JSON result and explains read-only preview behavior.

The focused portable suite passed 9/9 and checks exact counts, preview/apply parity, and unchanged destination state after preview. The full locked Rust suite passed 215 tests, eight optional diagnostics ignored, plus one MockRuntime event test. Vitest passed 144 tests across 41 files; production build, Cargo check, formatting, and Clippy passed. Clippy retains six existing warnings. No Tauri package build was run for this increment. The A2 milestone remains partial.

## A2/A1 AMF source-content identity correction, 2026-12-18

Source inspection found that geometry analysis included AMF while `scanner.rs` omitted it from three content-identity paths: cache invalidation for changed content, normal rehashing of cached geometry, and interrupted-scan resume. This mismatch could leave AMF fingerprints and thumbnails stale after a same-size/same-timestamp replacement or skip completed AMF entries during resume. A shared bounded-format predicate now includes AMF alongside STL/OBJ/PLY/OFF/3MF at the existing 64 MiB limit.

Tests cover all supported format bounds and AMF replacement during unavailable-source reconnect, normal rescan, and saved-work resume. The full locked Rust suite passed 216 tests, eight opt-in diagnostics ignored, plus one MockRuntime event test. Cargo check and formatting passed; Clippy passed with six existing warnings. The Stage A gate remains open.

## A2 OFF format follow-up, 2026-12-18

The OFF parser uses Three.js polygon triangulation, but prior validation covered only triangular faces. A concave six-vertex L-shaped face regression now verifies the triangulated area matches the input polygon and does not fill the concavity. The parser also rejects coordinates whose JavaScript number is finite but whose Float32 representation is infinite. Focused tests passed 2/2, full Vitest passed 146 tests across 42 files, and the production build passed with existing externalization/chunk warnings. Broader OFF corpus and runtime validation remain open.

## X10 STEP cardinal-axis bore inspection, 2026-12-29

X10 tests STEP tessellations with circular through-bores aligned to source X,
Y or Z. When exactly one axis yields a stable circular section profile, source
X/Y solids are reoriented to print Z, and the same oriented solid is used for
scaling and export. The source and oriented dimensions and source bore axis are
reported. Synthetic Manifold fixtures cover all three source axes and closed
output at the requested dimensions. Focused STEP spacer tests passed 7/7; the
full Studio service suite passed 205/205 in 590.97s. The converter was
monkeypatched; no real STEP file or external OpenCascade conversion was
exercised. Source/test commit `2839179` is protected by
`refs/codex/recovery-stageb-x10-cardinal-bore-axis` and was published.
Real-part, slicer and physical fit acceptance remain open.

## X10 oblique STEP bore axis estimation, 2026-12-29

For profiles that do not pass the exact cardinal-axis checks, X10 clusters
bounded unique triangle-normal directions and estimates a dominant axis with a
deterministic 3×3 symmetric eigensolver. It caps the normal set at 50,000
directions and rejects weak confidence (smallest-to-middle eigenvalue ratio
above 0.25). It also samples at most 128 representative directions and ranks
up to eight competing axis hypotheses from pairwise normal cross products.
Each hypothesis is checked by the existing bore analyzer; only a unique result
with two end openings and five stable interior circular sections is exported.
Multiple passing candidates remain ambiguous.

Focused X10 spacer tests passed 15/15 (193 deselected, 32.65s). They include
an oblique bore through a rectangular profile, a no-axis control and a rotated
composite whose exterior contains two cylindrical axes. The full-service
205/205 result belongs to the preceding cardinal-axis checkpoint; the full
service suite was not rerun for competing-axis work. The converter remained
mocked, so no real STEP file or OpenCascade conversion was exercised. Source/test commit `36b0499` is protected by
`refs/codex/recovery-stageb-x10-competing-axis` and was published with docs
checkpoint `0be533d` by normal fast-forward.

## X10 stable non-circular STEP opening report, 2026-12-29

Circular classification now checks both sampled vertex radii and polygon-edge
sagitta, preventing regular polygon openings such as squares from being
misreported as circular bores. Stable non-circular openings are tracked through
two near-end and five interior sections and report count, center, area,
perimeter, width/depth, and axis drift. The fit report explicitly states that
this is shape-only evidence and does not contain a circular bore diameter or
fit verification. Synthetic square-hole geometry verifies closed scaled output.

Validation: `studio-service/.venv/Scripts/python.exe -m pytest -q
tests/test_service.py -k "spacer" --basetemp=.pytest-x10-noncircular-final`
passed 17/17 (193 deselected, 38.69s). The locally available locked STEP fixture
used the configured converter; the added square-opening fixture uses a mocked
conversion of synthetic Manifold geometry. No full service suite, slicer, or
physical fit check was run.

## X12 relative-unit and restricted CSS recovery, 2026-12-29

The working tree contained no uncommitted X12 parser changes; the requested
relative shape/path units and restricted inline/local class CSS for fill and
fill-rule, including rejection of unsupported properties and duplicate fill
declarations, were already committed on the active branch. Focused recovery
validation passed 4/4 (206 deselected, 3.32s): class CSS validation, relative
shape units, bounded path units/percentages with exported mesh, and CSS class
plus viewport percentage integration. No production change was needed.

## X10 mixed circular and polygonal sections; X14 recovery — 2026-12-29

X10 now matches circular and polygonal openings across sections, reporting each
opening type and shape measurements while keeping nominal fit unverified for
mixed/non-circular profiles. Automated section tests passed for a synthetic
circular-plus-square pair. The full focused X10 selection passed 18/18
(193 deselected, 32.27s). The optional locked fixture used the local STEP
converter; synthetic geometry conversion was mocked.

The X14 service selection passed 5/5 (206 deselected, 9.85s). Existing
implementation covers tilted profile geometry, declared device width/thickness
clearance, centered cable-notch output, closed topology, unchanged dimensions,
STL/3MF, legacy recipes, rejected bounds and cancellation. Physical device,
connector, stability and slicer acceptance remain external and unclaimed.

## X10 near-end opening type consistency — 2026-12-29

The non-circular/mixed-section analyzer now matches both near-end opening
contours against interior sections and requires stable opening types at each
end, in addition to count and five-section shape checks. Validation rerun:
`studio-service/.venv/Scripts/python.exe -m pytest -q tests/test_service.py -k
"spacer" --basetemp=.pytest-x10-end-shape-check` passed 18/18 (193 deselected,
31.34s). This remains tessellation-based shape evidence and does not certify
nominal or physical fit.

## X12 solid filled-plus-stroke SVG composition, 2026-12-29

The bounded SVG engine now accepts a closed polygon/path/rect/circle/ellipse
with both a visible solid fill and visible stroke. It unions the filled area
with the bounded stroke section before returning contours, so the extrusion
represents one continuous 2D solid. Solid and dashed outlines with `fill=none`
remain supported. Filled shapes with dashed strokes are explicitly rejected:
the current bounded contour union can produce self-touching contours that the
extruder correctly refuses. Gradient paints remain unsupported.

Validation: the focused SVG selection passed 28/28 (184 deselected, 50.37s),
including class-based fill/stroke resolution, dimensional outer bounds, and a
closed manifold exported from a solid filled-and-stroked shape. The first
attempt exposed and corrected legacy expectations and dashed-fill topology;
those failed runs were not counted as validation.

## X03 shared licensed-font recovery — 2026-12-29

The existing shared font path was verified across SVG text contours, nameplate
embossing, T28 font-to-3D output, supported bundled families/weights,
multiline limits, and accented glyph validation. Selection passed 6/6
(206 deselected, 16.94s). Font licensing/provenance, selected-font glyph
coverage, and closed geometry checks remain as implemented; native Bézier
font outlines and unsupported glyphs remain outside scope.

## P21 bounded three-family theme composition, 2026-12-29

Dice-tray theme descriptions can now deterministically combine up to three
recognized motif families in stable lexical order. Requests that resolve to
four or more families, no supported family, or unsupported selectors still
reject. The existing 512-cutter geometry limit applies across the composition;
no generative inference is implied.

Validation: `studio-service/.venv/Scripts/python.exe -m pytest -q
tests/test_service.py -k "dice_tray_prompt or dice_tray_wall_themes"
--basetemp=.pytest-p21-three-motifs-verified` passed 3/3 (209 deselected,
10.90s). Tests cover each individual theme, deterministic three-family output,
closed STL/3MF service behavior, and rejection of four recognized families.

P21 integration follow-up: `studio-service/.venv/Scripts/python.exe -m pytest
-q tests/test_service.py -k "dice_tray" --basetemp=.pytest-p21-all-focused`
passed 6/6 (206 deselected, 17.97s), including theme, multi-line label,
service export, and cancellation-related dice-tray coverage.

## X12 explicitly positioned multiline SVG text — 2026-12-29

SVG `<text>` now accepts up to four direct `<tspan>` children when every line
provides bounded x and y positions. Lines share the parent’s explicitly
selected licensed font family/weight and inherited fill; each may set a bounded
size, anchor, style/class, and transform. Nested tspans, implicit line flow,
missing positions, and more than four lines reject. The existing font engine
rasterizes the glyph contours and provenance remains attached to the artifact.

Validation: the complete SVG-focused selection passed 29/29 (184 deselected,
54.43s). It includes two positioned IBM Plex Sans lines, a closed STL export,
font-license provenance, and rejection tests for absent positions, nesting and
the five-line boundary. No full Studio suite, slicer, or physical acceptance
was run.
