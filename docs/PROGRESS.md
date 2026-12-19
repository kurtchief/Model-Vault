# Development progress

## Current status — 2026-12-18

### At a glance

- **Sequence gate:** Stage B implementation remains paused. The mandatory
  Stage A completion gate is open; preserve every existing Meshory file and
  commit until Model-Vault reaches the standalone baseline.
- Branch `codex/meshory-development`, application version 1.2.0. The latest
  remote commit is `829e155dc16b8be8e2f46a8403bc3962d592f579`. Local commit
  `201aaf6dc1d2664175e83daa07b505a3135f09d9` adds the A2 source-removal
  lifecycle fix directly on the remote. Subsequent progress/sync checkpoints
  and the current storage-guard follow-up are local only. Draft PR #1 remains
  open against `main`. The
  previous `create_blob` denial remains uncleared and has not been retried.
- Stage A source commit `ce8374a` adds schema 30 and durable scheduler-origin
  tracking so bounded retries resume saved scheduled scan work. Focused
  regressions and the full Rust suite pass. Commit `337dbf5` prevents ordinary
  scan-history pruning from evicting eligible scheduled-retry queues, while
  retaining pruning for obsolete manual queues. Both increments are locally
  committed. Source commit `337dbf5` and its documentation checkpoint were
  published by a normal fast-forward push. Existing
  uncommitted Studio files and `artifacts/` remain preserved and excluded.
- Source commit `829e155` bounds scan-job activity history to the latest 100
  entries while preserving active jobs and every job with saved recovery work.
  Old scan-error rows are removed before eligible terminal job rows, inside
  the scan-start transaction. Its focused regression and full Rust suite pass.
- The following A2 lifecycle change clears saved work and scheduled-resume
  markers when a source is removed, because detached jobs cannot be resumed.
  It preserves scan errors, activity rows, catalog locations and original
  files. The UI confirmation explains the effect; active scans still block
  removal. A separate follow-up also excludes generated `artifacts/` snapshots
  from Vitest discovery while retaining Vitest's default exclusions.
- The A2 portability increment exports companion filename
  and label metadata, plus model-version target paths and labels in portable
  JSON. Import only updates same-owner companion links already present by an
  unambiguous filename match and restores version edges after both catalog
  assets resolve. Missing targets contribute to the missing count; ambiguity,
  duplicate edges, and self-links reject the transactional batch. Legacy JSON
  remains valid. No companion files or arbitrary imported paths are copied or
  stored. Portable JSON includes validated custom PNG/JPEG thumbnails within
  4 MiB per image and 24 MiB total; apply replaces an existing thumbnail only
  when a matching imported record supplies one.
- A2 crash-recovery coverage now starts a child process on a synthetic catalog,
  waits for the scan queue's file batch to commit, forcibly terminates the
  process, reopens the real SQLite database, and resumes that exact queued
  work to completion. The checkpoint is test-only. The full locked Rust suite
  passed 214 tests with eight optional diagnostics ignored plus one
  MockRuntime event test.
- Scope-weighted functional estimates remain 68% for Stage A, 25% for Stage B,
  and 38% overall. Automated validation estimates remain 65% for Stage A and
  35% for Stage B. These planning estimates do not imply completion. The Stage
  A gate remains unsatisfied.
- A2 persists bounded per-scan work in migration 029 and exposes Resume and
  Start over controls. Resuming re-enumerates directories, revalidates
  same-metadata archives and bounded geometry, retries failed items, and delays
  availability changes until a complete pass. Six focused Rust regressions
  cover same-metadata archive/member and geometry/cache changes, catalog reopen,
  unavailable-source reconnect, 16 MiB archive revalidation and 10,000 queued
  files. The current increment adds migration 030 and routes scheduled retries
  to the newest eligible interrupted/partial/failed scheduled job with saved
  work. Manual scans are not selected. This remains partial A2 work, not
  completion of the milestone.
- Current local validation: 210 locked offline Rust unit tests passed, eight
  optional diagnostics were ignored, and the MockRuntime event test passed.
  Cargo check, formatting and Clippy passed; Clippy has six existing warnings.
  Vitest passed 144 tests across 41 files with generated artifact snapshots
  excluded. The frontend production build, IPC/CSP checks and STEP/IGES CAD
  smoke test passed. A no-bundle Tauri build from committed snapshot `2a2819e`
  passed after schema 30 and scheduled-queue retention, but predates the
  current scan-history/source-removal changes. The clean-source
  executable is 24,799,744 bytes, SHA-256
  `89ED7FA22CEA366A4A6808CD4381063B635992B63DE5754D6BA2EFBF785D3723`; its
  checksum-verified preview is under `artifacts/preview/`. The prior executable
  is preserved. A separate working-tree build that included pending local
  Studio edits is clearly labeled and is not Stage A baseline evidence. No
  installer was generated, and interactive launch remains unverified.
- The threshold-aware Cargo workflow measured the target at 7.48 GiB after
  validation (debug 4.65 GiB, release 2.83 GiB), below the 10 GiB target. No
  cleanup ran. The permanent policy in `AGENTS.md` and
  `scripts/Invoke-CargoValidation.ps1` remains active; the earlier one-time
  cleanup recovered 16.56 GiB.
- Node.js 26.15.0/npm 11.21.3, Rust/Cargo 1.100.1, MSVC and Windows SDK
  10.0.26100.0 are accessible. Python 3.12.16 is available in the existing
  Studio environment. WiX/NSIS are unavailable here. The approved network test
  share does not resolve in this execution environment; no private path or
  unrelated share data was used.
- GitHub Windows validation #93 and Dependency audit #88 passed on source
  commit `fb8e67d`. Windows validation #97 and Dependency audit #92 passed on
  source commit `829e155`. Documentation-only heads `2a2819e` and `676b526`
  had no reported runs.
  Windows validation #92 and Dependency audit #87 passed on the earlier
  head `4a474292854a6b814f14e15017de8870638d1c78`. Windows validation #93 and

### Cargo build storage

The initial target measured 19.02 GiB: debug used 16.52 GiB (13.43 GiB under
`debug/build`, 2.85 GiB incremental), while release used 2.50 GiB (2.24 GiB
under `release/build`). The debug `build/modelvault` subtree alone consumed
8.41 GiB across old fingerprints. Cargo's supported dry-run and process checks
preceded `cargo clean --profile dev`; it removed 16,522 generated files and
recovered 16.56 GiB while preserving protected release and preview outputs.

The latest target measurement is 7.48 GiB: debug 4.65 GiB, release 2.83 GiB,
debug build 4.32 GiB, release build 2.58 GiB, and debug incremental 0.27 GiB.
Deps, bundle, examples and tmp subdirectories measure 0.00 GiB at the displayed
precision. This remains below the cleanup target. The optimized
last successful pre-schema-30 executable is 24,686,592 bytes with SHA-256
`7917EDAE288183B7FFF314EEF96DE3521D65C13A613A982F34A04C2A9C5F5EA8`. The
release directory also contains reproducible build-script outputs; no installer
was generated by this build.

Routine Rust validation uses reduced debug symbols and disables incremental
compilation; `npm.cmd run cargo:test:debug` preserves full symbols and
incremental compilation for diagnosis. `scripts/Invoke-CargoValidation.ps1`
uses Cargo metadata, a configurable 10 GiB target and 15 GiB cleanup review,
checks for active Cargo/Rust/Tauri and Windows compiler processes that may use
the target, uses Cargo's profile-scoped cleanup, and hashes the release
executable, all isolated previews, installer packages, and designated
milestone baselines. Synthetic process-guard checks recognize active Cargo,
rustc, and MSVC compiler processes while ignoring unrelated Node/Python
processes and the current formatter wrapper. The full
symbol compile was not run; the full-debug wrapper path was checked with
formatting earlier. The measured target remained under 10 GiB before and after
the latest validation, so no cleanup was needed and no build performance was
sacrificed.
### Repository and synchronization

The dedicated branch is `codex/meshory-development`, based on upstream `main`
`18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. Synchronized remote is
`829e155dc16b8be8e2f46a8403bc3962d592f579`; source commit `829e155` and its
public-safe implementation documentation are synchronized. Windows
validation #97 and Dependency audit #92 passed on this head; #93/#88
passed on source-containing `fb8e67d`. Draft PR #1 remains open against
`main`. No force push, rewrite, `main` merge or production release occurred.
The previous `create_blob` denial is separate and was not retried. The dirty
Studio source/tests and generated `artifacts/` remain excluded.
### Completion estimates and evidence

The implementation and validation estimates are scope-weighted planning
measures, not test pass rates. They account for all 77 reference and 15
additional templates and discount incomplete or unverified behavior. Stage A
automated validation is estimated at 65%, with regression suites and builds
  covering much of the implemented code while scale benchmarks and remaining
  failure-injection cases remain. Stage B
automated validation is estimated at 35%, with broad service/frontend tests
but limited end-to-end and real-engine coverage. External acceptance is counted
by the 19 checklist items in `EXTERNAL-ACCEPTANCE-CHECKLIST.md`, split into 12
Stage A and five Stage B items plus two publication-review items. All checklist
items remain open at this checkpoint.

The optional TripoSR inventory reports validated PyTorch and CUDA runtime
versions and up to two independently addressable CUDA devices with sanitized
compute capability and total VRAM. Real inference has not been verified.
Deterministic CPU processing exists in several mesh, image, texture and print
workflows. Production release readiness remains provisional.

### Milestone status

| Milestone | Status | Remaining work |
|---|---|---|
| A0 | Partial | Audit is reconciled with source and history. External runtime, upstream CI, and release evidence remain. |
| A1 | Partial | Identity, versioned fingerprints, transform invariance, similarity, cross-format parsing, cancellation, progress, and content-bound invalidation exist. Representative-corpus precision and supported-runtime review remain. |
| A2 | Partial | Indexing, archive processing, schedules, recovery, metadata, backups, printing records, and sidecar previews exist. Shared search uses NFC and full Unicode case folding. Migrations 029–030 add resumable scan work and durable scheduled-job origin tracking; scheduled retries resume saved work, while manual jobs remain excluded. Transactional history maintenance retains the latest 100 jobs plus active or recoverable jobs and their diagnostics. Removing a source clears its unrecoverable queue and retry marker while preserving catalog history and original files. Portable JSON carries companion/version metadata and bounded validated PNG/JPEG custom thumbnails; physical sidecar transfer remains outside it. Remaining format/sidecar gaps, Tauri-host, power-loss and network acceptance, and full-library behavior remain. |
| A3 | Partial | Reviewed copy plans, checksums, journal recovery, retry, and undo exist. Some physical-management scope and external filesystem acceptance remain. |
| A4 | Partial | Local builds, tests, static security checks, and diagnostics pass. Current installers, clean upgrade/rollback, signing, and Node 22 CI remain. |
| A5 | Partial | The mandatory Stage A gate is open. No standalone baseline commit is established. |
| B0 | Partial | Public reference research and per-template catalog exist. Engine, license, and acceptance evidence needs completion. |
| B1 | Partial | Integrated optional Studio workspace and local connection exist. Broader lineage, accessibility, and review workflows remain. |
| B2 | Partial | Authenticated durable local service, bounded jobs/artifacts, health, provider inventory, configurable CPU workers, individual GPU lanes, and multi-resource provider scheduling exist. The systemd unit and Linux lifecycle script have static tests only. Model installation, actual Linux deployment, real inference, GPU memory/throughput validation and T4 acceptance remain. |
| B3 | Partial | Optional TripoSR and ComfyUI paths exist. Real inference, multi-view, sketch, refinement, and hardware validation remain. |
| B4 | Partial | Workflow/gallery schemas and selected executable print presets exist. Most templates and complete history/rerun flows remain. |
| B5 | Partial | Bounded STL editing, segmentation, transforms, and repair primitives exist. Broad format conversion and retopology remain. |
| B6 | Partial | STL/3MF, relief, SVG extrusion, and print checks exist. Lettering, broad thickness checks, slicer validation, and remaining outputs remain. |
| B7 | Partial | Bounded image editing and optional rembg/ComfyUI paths exist. Real inference and several editing workflows remain. |
| B8 | Partial | Derived texture maps and exports exist. UV, painting, automatic PBR texturing, and broader material workflows remain. |
| B9 | Planned | Most of the 35 reference printing workflows remain unimplemented. |
| B10 | Planned | The 32 reference gaming workflows, including sound and voice, remain unimplemented. |
| B11 | Planned | Product and branding reference workflows remain unimplemented. |
| B12 | Partial | Stage B is paused. Preserve existing template implementation and unfinished local X13 changes. |
| B13 | Partial | Visual workflows, conditions, batches, recipes, and schedules exist. Broader typed nodes and restart recovery remain. |
| B14 | Planned | Rigging, animation, audio/TTS, video, splats, live sculpting, and AR engines remain. |
| B15 | Partial | Local REST, catalog import, and optional authenticated MCP exist. Remote registry, cost controls, and deployment guidance remain. |
| B16 | Planned | Full per-tool/template acceptance, compatibility matrix, installers, and release gates remain. |

### Implemented functionality since the assignment began

Model-Vault work includes versioned geometry identity and source hashing,
archive-content cache invalidation, stale thumbnail/fingerprint rejection,
bounded and cancellable archive work, local/source monitoring and scheduled
scan recovery including resumption of saved scheduled jobs, metadata search
and batch editing, backup/restore retention, print records, sidecar-aware
previews, conservative relocation, and reviewed copy operations with durable
recovery and undo.

Meshory work includes an isolated integrated workspace, authenticated durable
Python service, bounded job and artifact storage, job history and diagnostics,
provider inventory, workflow editing and execution, mesh and image processing,
printable STL/3MF primitives, selected templates, REST/MCP integration, the
X04 two-material wall sign, the X09 trophy cup and the X11 Gridfinity-dimensioned
organizer prototype. Template records distinguish partial local implementation
from real inference and external acceptance.

### Latest actual validation

- The full Studio service suite was not rerun in this Stage A increment. The
  previously recorded 105-test result remains historical evidence for preserved
  local X13 work; that code stays uncommitted and excluded.
- Full Vitest passed 144 tests across 41 files. `npm.cmd run build` passed with
  existing OpenCascade externalization and large-chunk warnings. IPC/CSP checks
  verified 173 registered commands, 207 literal payloads and 26 typed-helper
  payloads, with zero unresolved dynamic calls.
- `npm.cmd run cargo:test` passed 208 locked offline Rust unit tests, with eight
  optional diagnostics ignored, plus one MockRuntime event integration test.
  `npm.cmd run cargo:check` and `npm.cmd run cargo:fmt` passed.
  `npm.cmd run cargo:clippy` completed with six existing warnings.
- The no-bundle Tauri Windows build from committed snapshot `2a2819e` passed
  with Node 26.15.0 and Rust/Cargo 1.100.1. It produced an unsigned
  24,799,744-byte executable, SHA-256
  `89ED7FA22CEA366A4A6808CD4381063B635992B63DE5754D6BA2EFBF785D3723`.
  The prior 24,686,592-byte executable was preserved with SHA-256
  `7917EDAE288183B7FFF314EEF96DE3521D65C13A613A982F34A04C2A9C5F5EA8`.
  The new executable was copied and checksum-verified as an isolated preview.
  The intermediate working-tree build with local Studio edits was retained
  under a distinct label and excluded from Stage A evidence.
  No installer was generated. Manual launch and clean-install/upgrade/rollback
  checks remain open.
- Scheduled retry selection and startup recovery regressions passed. Migration
  upgrade tests include schema 30, preserve catalog relationships, and backfill
  scheduled-job origin markers from active schema-26+ catalogs. Six
  focused scanner regressions passed. A 16 MiB local synthetic archive was
  revalidated in 0.990 seconds; this does not characterize network performance.
- The newest recovery-queue regression verifies that starting later scans keeps
  eligible scheduled work resumable after its job falls outside the four newest
  history entries, while pruning obsolete manual work. The complete Rust suite,
  check, formatting and Clippy all passed on this change.
- Cargo target usage measured 7.48 GiB after validation, below the configured
  10 GiB target. No cleanup was necessary. The earlier cleanup
  recovered 16.56 GiB.
### Defects, blockers, and effort

No critical automated regression is reproduced after the passing full suite.
Stage A still has major A1–A4 functional and acceptance gaps. Stage B remains
paused. Noncritical warnings are the six existing Clippy findings and existing
frontend externalization/chunk-size warnings.

The main external blockers are real network-share and mapped-drive acceptance,
interactive preview/runtime checks, installer tools for current-source MSI/NSIS
packages, Node 22 CI, signing, and representative desktop/hardware validation.
The available execution shell cannot resolve the approved disposable test share.
No user involvement is needed for the local implementation. System-wide tool
installation and deployment remain outside this task.

Repeated A3 path and junction auditing previously consumed disproportionate
time. Do not rerun unchanged junction checks. Keep unavailable network and
installer acceptance in the external checklist while progressing implementable
Stage A work.
Next major tasks, all Stage A:
1. Continue the A2 format, sidecar and full-library gaps, including persistent
   recovery and activity behavior; the latest source head still needs hosted CI
   once publication is permitted.
2. Finish remaining A1 geometry-identity requirements and precision evidence
   without repeating already-passing synthetic negatives.
3. Complete implementable A2 and A3 functionality with focused regressions,
   especially physical file management and recovery gaps.
4. Run remaining feasible A4 security and scale checks. Keep installer, launch,
   upgrade, rollback and signing gates open until they can be verified safely or
   the required tools become available; establish A5 only after the gate passes.
Estimated effort is about 2–4 engineer-weeks for remaining Stage A work and
4–8 engineer-months for Stage B. This broad estimate assumes one experienced
developer and excludes hardware, review, licensing, and external-environment
waits.

### Current task and exact resume point

The latest read-only remote head is
`829e155dc16b8be8e2f46a8403bc3962d592f579`. Local source commit `8046016`
adds portable relationship metadata, and `516c2c0` verifies durable scan
recovery after a forced child-process exit. The current A2 increment carries
custom PNG/JPEG thumbnails with validated MIME, per-image and total byte caps;
preview is read-only and apply updates only a matching record's supplied
thumbnail. Existing local commits after the remote remain preserved. The full
locked offline Rust suite passed 215 tests, with eight optional diagnostics
ignored, plus one MockRuntime event test. Portable import/export passed 9/9;
the process-kill recovery test passed 1/1. Cargo check, formatting and Clippy
passed (six existing warnings); Vitest passed 144 tests across 41 files, and
the frontend build passed with existing OpenCascade externalization and chunk
size warnings. The Rust target measured 7.48 GiB before and after validation;
no cleanup ran. The Tauri executable preview predates these increments. The
earlier publication denial remains uncleared and no write retry or alternative
path was used. Stage A remains open. Do not stage preserved Stage B files or
`artifacts/`, and do not resume new Studio work.

Next task: continue implementable A2 format/sidecar gaps, then proceed through
outstanding A1 and A3 work. Do not repeat completed audits without a new source
or acceptance trigger.
For complete historical checkpoints, see
[development history](DEVELOPMENT-HISTORY.md). For external manual and hardware
gates, see [the acceptance checklist](EXTERNAL-ACCEPTANCE-CHECKLIST.md).

## Latest A2 portable import-preview follow-up — 2026-12-18

Portable import preview and apply now return named counts for matched models,
missing references, supplied thumbnail updates, unambiguous existing companion
label updates, and resolvable version links. Preview follows the same resolution
rules as apply and remains read-only. The UI displays the structured result.
Regression coverage asserts the full count object for relationship and
thumbnail imports, verifies preview and apply counts agree, and checks that
preview leaves destination data unchanged.

Verification on the current working tree: the focused portable suite passed
9/9; the complete locked offline Cargo suite passed 215 tests, with eight
opt-in diagnostics ignored, plus one MockRuntime event test; `cargo check`,
Clippy, and formatting passed. Clippy reported the same six existing warnings.
Vitest passed 144 tests across 41 files, and the frontend production build
passed with existing OpenCascade externalization and chunk-size warnings.
Cargo target usage stayed at 7.48 GiB before and after validation, so no
cleanup ran. A Windows Tauri build was not rerun for this UI/backend contract
change; no installer was generated.

The earlier GitHub publication denial remains uncleared. This A2 source and
documentation increment is local only; the separate pre-existing Studio work
and generated artifacts remain excluded. Stage A is still the active gate.
Next implementation task: continue an identified A2 format/sidecar gap with a
focused regression, then proceed to outstanding A1 and A3 requirements.

## Latest A2 scanner format invalidation fix — 2026-12-18

The scan cache paths now use one bounded geometry-format predicate for changed-content invalidation, interrupted-scan revalidation, and normal cached-file hashing. AMF had been accepted by the geometry analyzer but omitted from these scanner checks; a same-size/same-timestamp AMF edit could therefore preserve stale geometry fingerprints, thumbnail entries, or saved resume work. AMF is now included under the same 64 MiB bound as STL, OBJ, PLY, OFF, and 3MF.

Regression coverage exercises AMF replacement with identical size and modification time after a source is unavailable, during a normal scan with cached thumbnail data, and when resuming completed work after interruption. A format/bounds test covers all six supported geometry formats and rejects unrelated extensions and out-of-range sizes. The complete locked Rust suite passed 216 tests, eight optional diagnostics were ignored, and the MockRuntime event test passed. Cargo check, Clippy, and formatting passed; Clippy retained six existing warnings. Cargo target usage remained 7.48 GiB. Frontend sources did not change in this increment. Stage A remains open; the next task is continue the remaining A2 format/sidecar lifecycle gaps with a focused reproduction before advancing to A1/A3 work.

## Latest A2 OFF parser hardening — 2026-12-18

The OFF parser already uses Three.js polygon triangulation; the inventory had left concave-face correctness as an open format assumption. A synthetic concave L-shaped face now verifies the output triangles cover area 3 without filling the notch. Coordinates that are finite as JavaScript numbers but overflow the Float32 geometry buffer are now rejected instead of producing infinities. The focused suite passed 2/2, full Vitest passed 146 tests across 42 files, and `npm.cmd run build` passed with the existing OpenCascade externalization and large-chunk warnings. Rust and IPC contracts were unchanged in this increment. Stage A remains open; continue remaining A2 format/sidecar behavior with a concrete fixture, then advance to A1/A3 requirements.
