# Model-Vault / Meshory master roadmap

The current implementation and test results are recorded in [progress](PROGRESS.md).
Studio has an opt-in local workspace, a durable service, STL workflows and print
checks, and a TripoSR adapter awaiting real inference validation. See
[Studio requirements](AI-STUDIO-REQUIREMENTS.md) for remaining acceptance work.

Audit baseline: 2026-12-14, upstream main at `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. Development continues on `codex/meshory-development`, source/test commit `36483598c5462b2f11d044498307552129d025b4`. The current frontend suite passed 102 tests across 32 files, the production build and Tauri no-bundle build passed, IPC/CSP and argument checks passed, CAD smoke checks passed, and offline npm audit found zero vulnerabilities in its cached advisory data. The locked offline all-target Rust suite passed 174 tests with eight opt-in diagnostics ignored, plus one Tauri MockRuntime integration test. Formatting and all-target Cargo check passed. Clippy passed with six pre-existing warnings. The Windows no-bundle build produced an unsigned v1.2.0 executable (24,391,680 bytes, SHA-256 `633E8461088D4B2B9D6B23614F320E952F3CA747AAB16EF49B702BD13B2CC094`). Archive inspector requests reuse verified member rows and preserve thumbnails for unchanged content. Archive duplicate hashing supports request-scoped cancellation during streaming reads and external 7-Zip work, with a UI cancel action, a separate two-slot cancellation-aware queue, throttled per-member progress with an explicit post-verification event and transactional hash publication. The ZIP interruption regression verifies that stored hashes remain without publishing partial member rows, and the UI rejects stale progress events. Filesystem model bytes, 3MF metadata, thumbnails and OBJ/glTF/FBX companions are resolved against the exact selected file location, with two-location regression coverage. The approved disposable network fixture location does not resolve in this shell. Installer, signing, live WebView2, Node 22 CI, network throughput and hardware gates remain open. Continue A1, then A2/A3/A4 before documenting the provisional A5 boundary, then proceed through Stage B. See `PROGRESS.md` for exact commands and status, and the linked audit, inventory, release and Stage B documents for scope.

Statuses mean: **implemented** = source is present; **verified** = the relevant automated or manual acceptance evidence exists; **partial** = some required behavior exists; **planned** = no implementation found; **blocked** = cannot proceed until a named dependency is available. Source presence alone is not release validation.

## Stage A — existing Model-Vault

| Milestone | Scope and acceptance | Status | Evidence / next action |
|---|---|---|---|
| A0 | Reconcile original phases 1–10 and v1.x work | partial | Historical mapping in [the audit](IMPLEMENTATION-AUDIT.md); current local results include 101 Vitest tests, 174 Windows Rust unit tests, eight opt-in diagnostics ignored in the regular Rust run, and 47 Studio service tests from the previous Studio increment. Release and runtime evidence remains open. |
| A1 | Exact identity, versioned geometry, approximate review and cancellation | partial | Exact hashing now reports start-counted candidate/processed/saved/failed progress, cancellation and completion state, with worker-level active-cancellation regression coverage. Algorithm 3 combines invariant triangle-edge histograms, area-weighted surface covariance and a bounded radial fourth moment, with stronger moment-distance sensitivity. Source-content/cache tests, transforms, mirrors, regular and uneven subdivisions, and negative fixtures pass locally. Six CI negatives and 17 unrelated local synthetic negatives yielded no candidate at 80%. The known 5% repeated-component spacing pair now scores below the 80% candidate threshold while transformed and retessellated positive fixtures remain above it. This is a small synthetic calibration set, not a representative corpus false-match rate. WebView2 runtime 3MF acceptance and broader precision measurements remain open. A local jsdom fixture verifies an equivalent one-triangle 3MF/OFF fingerprint. Covariance moments are accumulated relative to a local anchor to remain numerically stable for translated meshes. |
| A2 | Complete library and background functionality | partial | Archive caches are keyed to verified source SHA-256 and invalidate member hashes, thumbnails, retry failures and metadata when content changes. Same-size/same-timestamp edits, changed members, cancellation, malformed inputs, unavailable paths and reconnect have local regression coverage. Request-scoped index cancellation reaches streaming hashes, member enumeration, 7-Zip processes and transactional publication. Preview removal, library replacement/unmount and background pause/unmount issue cancellation requests. Interactive archive-index and cached-member commands share a bounded two-slot queue with cancellation-aware waiting. Inspector requests reuse current verified member rows and preserve thumbnails when content is unchanged. Archive duplicate hashing now has a separate two-slot cancellation-aware queue and throttled per-member progress. The UI filters events by request ID. A ZIP integration regression cancels between members and verifies prior hashes remain without partial rows. A 32 MiB unchanged archive verification took 1.543 seconds in the Windows test profile. Earlier synthetic network tests covered archive reindex, source scan and copy recovery, but the approved disposable network fixture location does not resolve in this shell. Same-metadata mesh rescans invalidate geometry and thumbnail caches and reject stale worker writes. Filesystem model bytes, package metadata, preview thumbnails and OBJ/glTF/FBX companion files use the selected file-location row. Background thumbnail candidates survive database reopen. Scheduling, bounded retries, pause persistence, backup/restore, metadata merge/undo, print accounting, and relationship lifecycle have regression coverage. Batch group/favorite edits and description/notes edits validate all selected rows in a transaction and reject stale or duplicate IDs without partial updates. Remaining acceptance covers real UNC ACL/outage behavior, live WebView2 progress/cancellation, large and network-root cancellation responsiveness, broader malformed/offline library trees, additional A2 format and sidecar gaps, and network performance.
| A3 | Reviewed physical organization and recovery | partial | Migration 024 and [file organization](file-organization.md) implement configurable plans, approved verified copies, cancellation, recovery and individually confirmed undo. The destination-junction swap regression passed in the latest Windows suite. An opt-in synthetic network-share regression passed a 16 MiB cross-volume transfer to a local workspace destination, temporary source unavailability, interrupted partial-output review, verified recovery, source preservation and undo. Copy and checksum verification took 2.79 seconds in the latest run. A local crash-recovery regression closes and reopens SQLite before explicit verification and undo of a completed partial output. A deterministic local competing-writer race test verifies the atomic destination create preserves external bytes and requires review. New regressions verify source mutation after review despite identical size and timestamp, plus interrupted partial-output recovery after persistent catalog reopen. An opt-in Windows test now applies a temporary deny-write ACL to a unique share destination, verifies the production copy journal records access denied without creating output, restores inherited permissions, retries successfully and undoes only the copy. Whole-share outage, blocked OS reads, network-writer acceptance and real disk-full validation remain open. The current mapped-share race rerun was blocked before fixture creation by Windows network access denial. |
| A4 | Release validation, security, performance and packaging | partial | Unsigned debug NSIS/MSI packages were produced at `31289cb` but omit bundled 7-Zip and were not installed. The latest-source no-bundle build at `3648359` produced an unsigned 24,391,680-byte v1.2.0 `modelvault.exe` with SHA-256 `633E8461088D4B2B9D6B23614F320E952F3CA747AAB16EF49B702BD13B2CC094`. See [the release checklist](RELEASE-CHECKLIST.md). Node SQLite synthetic benchmarks passed at 10k/100k/500k, and earlier authorized synthetic network tests exercised archive reindex, scan reconnect, interrupted copy recovery and permission denial. NSIS and WiX executables are unavailable, so no current installer was produced. Full bundled release, clean installation, upgrades, rollback and signing remain open. |
| A5 | Stable v1.x baseline | blocked | Core acceptance gaps and external release gates remain. Keep production readiness open; isolated AI work can proceed only after core regressions are resolved and the baseline is explicitly provisional. |

### Stage A validation gates

Use the commands in [the validation plan](validation-plan.md). The latest
local validation passed the frontend build and 101 Vitest tests across 32 files
in the current frontend run, 47 Studio service tests at their previous
checkpoint, CAD smoke tests, IPC/CSP checks, Rust formatting, all-target Clippy
and 174 Windows Rust tests with eight ignored diagnostics. The
destination-junction race test passed in the latest full Rust run. A full
static-library link, clean installer generation, upgrades, hardware/runtime
measurements and external release gates remain open. The latest Cargo suite
used an ephemeral test-only rlib setting and does not validate static-library
packaging. Earlier results are recorded in the validation history.

## Stage B — integrated Meshory AI Studio

Reference research was captured on 2026-12-14 from [3D AI Studio tools](https://www.3daistudio.com/Tools), its [template catalog](https://www.3daistudio.com/templates), [Flow docs](https://docs.3daistudio.com/flow/overview), and [API docs](https://www.3daistudio.com/Platform/API/Documentation/overview). The detailed template list enumerates 77 entries: 35 printing, 32 game development, 5 product/e-commerce, and 5 branding/marketing, while an earlier navigation CTA says 73. That page inconsistency is recorded for follow-up. See individually tracked rows in [TEMPLATE-CATALOG.md](TEMPLATE-CATALOG.md) and individually tracked named tools in [AI-STUDIO-REQUIREMENTS.md](AI-STUDIO-REQUIREMENTS.md). Names and broad input/output modalities are cataloged as public reference facts; proprietary artwork, prompts, implementation, and branding are not copied.

Individual B milestone statuses and evidence are tracked in [AI-STUDIO-REQUIREMENTS.md](AI-STUDIO-REQUIREMENTS.md). Studio remains opt-in and the offline library remains available without its service. Stage A release acceptance is provisional. Milestones are:

| Milestone | Target |
|---|---|
| B0 | Verify current tools, pages, and each reference template; document sources, IO, workflow, engine/licensing questions, acceptance, and status. |
| B1 | Optional integrated studios and processing center; offline library remains usable; derived assets are non-destructive and linked to sources. |
| B2 | Versioned authenticated job API and durable Python/FastAPI worker, local or remote, with resource limits, logs, cancellation, retry, artifacts, and diagnostics. |
| B3 | Real image, multi-image, text, sketch, and refinement adapters with capability checks and honest model/hardware disclosures. |
| B4 | Declarative validated template engine, searchable gallery, custom workflows, previews, reruns, batch, and history. |
| B5 | Mesh repair/edit/conversion tools with explicit import/export capability and sandboxing. |
| B6 | Print preparation and slicer-compatible outputs, validated in representative slicers. |
| B7 | Image generation/editing tools and reproducible settings. |
| B8 | UV, texture, and PBR workflows with exportable material assets. |
| B9–B11 | Implement every verified printing, game, product, and branding reference template. |
| B12 | Implement the 15 additional templates listed in the catalog. |
| B13 | Visual durable automation, branching, retries, cancellation, and reproducible provenance. |
| B14 | Evaluate and implement actual rigging, animation, audio/TTS, video, splats, sculpting, and AR where engines and licenses allow. |
| B15 | Document REST API and optional authenticated MCP; provider, privacy, cost, and security controls. |
| B16 | Per-tool/template acceptance, representative outputs, hardware/license/accessibility/security matrix, release and installer verification. |

## Work order

1. Complete A0 inventory and baseline recovery; make tests runnable in a supported environment.
2. Close A1 geometry safety and regression gaps, then complete A2 outstanding items.
3. Implement A3 using explicit plans, copy verification, journaling, recovery and undo.
4. Execute A4 and establish the provisional/stable boundary for A5.
5. Continue B0 and isolated B1/B2 design while external gates remain blocked; implement only behind explicit availability and feature controls.
6. Work through B3–B16 with real engines, per-entry acceptance evidence and honest blocked states. Do not claim gallery cards as implementations.
