# Model-Vault / Meshory master roadmap

The current implementation and test results are recorded in [progress](PROGRESS.md).

## Mandatory development sequence, 2026-12-18

Stage A Model-Vault has exclusive functional priority. Stage B Meshory AI Studio
implementation is paused until the Stage A completion gate below is satisfied.
Preserve all existing Stage B files, tests, documents and commits. Do not remove
or revert them. During the pause, touch Stage B code only to fix a compilation
failure, security issue or regression that affects Model-Vault. The partial X13
multicolor-logo work in the local tree is preserved and is not counted as
complete or published.

The gate requires completion of all original Model-Vault functional
requirements and ten v1.2 milestones; remaining library-management and safe
physical-file-management work; passing feasible automated regression tests and
frontend/Rust production builds; no known critical security or data-integrity
defects; verified migration and recovery tests; a usable isolated Windows
preview; installer packages where the environment permits; reviewed commits
synchronized to the authorized development branch; reviewed GitHub Actions
results; and a named standalone Model-Vault baseline commit. Track functional
implementation, automated validation and external acceptance separately.
External hardware, network-share, signing, installer-tool and manual desktop
checks may stay open only when they truly require those external resources.
Missing implementable functionality cannot be labeled an external blocker.

The finite [Stage A functional register](STAGE-A-COMPLETION.md) records 19/19
functional acceptance packages complete and no original functional package
outstanding. This does not close the A4/A5 release gate: current-source Tauri
packaging, isolated preview and installer availability, manual desktop/network
acceptance, synchronization and hosted Actions still need evidence.

The latest live synchronized checkpoint is `829e155dc16b8be8e2f46a8403bc3962d592f579`
on `codex/meshory-development`; local source HEAD is
`0adecb45543bf50daf9eb7bb1b84f7af4020113b`, ten commits ahead before the
current documentation increment. The outgoing commits contain scan lifecycle
and recovery fixes, portable metadata, archive invalidation and OFF parser
safety. Windows validation #97 and Dependency audit #92 passed for `829e155`;
#93/#88 passed on `fb8e67d`. A no-bundle Tauri build from committed snapshot
`2a2819e` passed and the isolated preview is checksum-verified, but this is not
current-source build evidence. Installer and interactive-runtime gates remain
open. Earlier command-reviewed Git pushes succeeded after the original
`create_blob` denial; that denial is not a blanket prohibition on push. See the
current sync review and progress checkpoint. The latest source fix clears
unrecoverable saved scan work transactionally when a source is removed.
Historical Stage B scope and evidence remain below
and in [Studio requirements](AI-STUDIO-REQUIREMENTS.md).

## Development execution order

Work is prioritized by risk and functional value. P0 covers data loss, security
exposure, critical defects, and broken essential behavior. P1 covers missing
core functionality needed by the milestones. P2 covers acceptance tests that
need a desktop, installer toolchain, network share, external provider, or GPU.
P3 covers optional refinement and polish. P2 and P3 work must not hold up an
independent P0 or P1 increment. An unavailable acceptance check stays open in
the [external checklist](EXTERNAL-ACCEPTANCE-CHECKLIST.md).

The active development branch and all existing commits are preserved. Recovery
refs provide committed checkpoints. The three previously remote-only commits
were reviewed and reconciled without rewriting history. A fresh
command-specific approval permitted a reviewed fast-forward Git push to the
authorized development branch. This approval applied to that push and did not
clear the earlier denied `create_blob` operation. Keep the outgoing inventory
reviewed and use the supported approval mechanism for each new publication.

Implementation work favors shared engines and processing capabilities that
unlock multiple workflows, while preserving all verified reference templates,
the 15 additional templates, and planned integrations. Track each template's
catalog, implementation, local test, external validation, and blocker states
separately. Report implementation and acceptance evidence separately, including
synthetic provider tests, real inference, manual application checks, external
acceptance, and production release readiness. Placeholder cards and simulated
results do not count as executable functionality.

## A2 portable relationship metadata checkpoint, 2026-12-18

The current local A2 increment extends portable JSON with companion filename
and label metadata plus model-version target paths and labels. Preview remains
read-only. Apply resolves model paths under the existing root-remapping rules,
restores version links only when both models resolve, and updates labels only
for an already-linked companion with one unambiguous same-owner filename. It
never copies companion files or accepts imported file paths. Legacy JSON stays
compatible. The current focused tests cover round-trip, preview, remapping,
legacy input, self-links, ambiguous resolution, and transaction rollback.
The follow-up portable-thumbnail increment carries validated PNG/JPEG bytes
with a 4 MiB per-image and 24 MiB total cap. Preview does not mutate the
destination, and apply only replaces a matching record's thumbnail when one
is present. Physical companion-file transfer remains outside this format.
The A2 milestone remains partial.

## A2 portable custom thumbnails, 2026-12-18

Portable metadata now serializes user-selected custom thumbnails as Base64
PNG/JPEG bytes. Import verifies encoding, MIME signature, per-image size and
aggregate size before starting the catalog transaction; data is then upserted
only for matched models. Older records without thumbnails remain valid, and
absent thumbnail fields leave destination images unchanged. This does not
transfer companion files. The focused portable suite passes 9 tests and the
complete locked Rust suite passes 215 tests (eight optional diagnostics
ignored) plus one MockRuntime event test. The frontend suite and production
build pass. Larger image collections should use full catalog backup/restore.

## A2 abrupt scan-process recovery checkpoint, 2026-12-18

A test-only child process begins a scan over a synthetic catalog and library,
then pauses after a discovered-file batch commits to the work queue. The parent
forcibly terminates the child, reopens the catalog, verifies startup marks the
job interrupted and retains the committed file, and resumes that job to
completion. The focused test and full locked Rust suite pass. This covers a
real process exit at a durable queue boundary; it does not simulate power loss,
kernel failure, blocked network I/O, or an arbitrary interruption inside a
SQLite transaction. Those acceptance gates remain open.

## Development preview

The no-bundle preview is built with the separate Tauri identifier
`app.modelvault.preview`, which gives it its own app-data directory and
database. Its guide is [Development Preview](DEVELOPMENT-PREVIEW.md). The
preview is for manual testing with a disposable library and remains unsigned.
Interactive launch, WebView2 behavior, and the final data-directory identity
are external acceptance checks. Do not access a user's installed catalog or
model library while building or preparing the preview.

## Windows installer prerequisites

The repository is pinned to Tauri CLI 2.13.1 at this checkpoint. The current
Tauri v2 Windows bundler uses WiX Toolset v3 for MSI creation. WiX v3.14.1 is
the latest recommended maintenance version, and Windows VBSCRIPT must be
enabled for MSI builds. Tauri can download its pinned NSIS toolset into its
local tools cache on Windows when no compiler is found. The current official
NSIS release is 3.13. The live machine has neither WiX nor NSIS in the
standard locations checked during this checkpoint. No installer was built.
The user-facing setup and validation steps are in
[Development Preview](DEVELOPMENT-PREVIEW.md). These prerequisites were
checked against the [Tauri Windows installer guide](https://v2.tauri.app/distribute/windows-installer/),
[Tauri Windows prerequisites](https://v2.tauri.app/start/prerequisites/),
[WiX v3.14.1 release](https://github.com/wixtoolset/wix3/releases), and
[NSIS downloads](https://nsis.sourceforge.io/Download) on 2026-12-17.

Initial audit baseline: 2026-12-14, upstream main at
`18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. The earlier source/test checkpoint
was `5e2c404ffa8e01fcbf479d6ec1947804fffda33`. At that baseline, Node
26.15.0/npm 11.21.3 passed 139 Vitest tests across 40 files and the Windows
Tauri no-bundle build. The locked all-target Rust suite passed 187 unit tests
at parent source commit `34cb1632ec2adaf3c869677cf0cb26b8ca6a4054`, with eight
opt-in diagnostics ignored, plus one MockRuntime event integration test. A
focused outage-retry regression passed at the latest test commit. Formatting
and all-target Cargo check passed at the parent source. Clippy passed with six
existing warnings. The local 500k duplicate-candidate synthetic benchmark
passed. The unsigned v1.2.0 Windows executable was 24,566,272 bytes with
SHA-256 `AD4385F7A0374B0FA32CAF78793F243C01F53EA68966EAA534AB999F536F99BF`.
Installer, upgrade, signing, WebView2, Node 22 CI and representative-corpus
acceptance were open. A5 was provisional for isolated Stage B implementation,
while production readiness remained open.

Statuses mean: **implemented** = source is present; **verified** = the relevant automated or manual acceptance evidence exists; **partial** = some required behavior exists; **planned** = no implementation found; **blocked** = cannot proceed until a named dependency is available. Source presence alone is not release validation.

## Stage A — existing Model-Vault

| Milestone | Scope and acceptance | Status | Evidence / next action |
|---|---|---|---|
| A0 | Reconcile original phases 1–10 and v1.x work | partial | The historical mapping is in [the audit](IMPLEMENTATION-AUDIT.md). The current local frontend, Rust and Studio suites pass. CI, installer, runtime and external release acceptance remain open. |
| A1 | Exact identity, versioned geometry, approximate review and cancellation | partial | Exact hashing now reports start-counted candidate/processed/saved/failed progress, cancellation and completion state, with worker-level active-cancellation regression coverage. Algorithm 3 combines invariant triangle-edge histograms, area-weighted surface covariance and a bounded radial fourth moment. TypeScript and Rust now score all four moment features with matching sensitivity, with a regression that changes the fourth moment. AMF is included in backend geometry eligibility and cache validation. Source-content/cache tests, AMF/OFF equivalence, transforms, mirrors, regular and uneven subdivisions, and negative fixtures pass locally. Six CI negatives and 17 unrelated local synthetic negatives yielded no candidate at 80%. The known 5% repeated-component spacing pair now scores below the 80% candidate threshold while transformed and retessellated positive fixtures remain above it. This is a small synthetic calibration set, not a representative corpus false-match rate. WebView2 runtime and broader precision measurements remain open. Covariance moments are accumulated relative to a local anchor to remain numerically stable for translated meshes. |
| A2 | Complete library and background functionality | partial | Archive cache identity uses complete-source SHA-256 and invalidates members, hashes, thumbnails, retries and metadata for same-size/same-time replacements. Tests cover changed members, interrupted publication, unavailable paths, reconnect, and a 32 MiB archive. Migration 029 persists per-scan work in 256-item batches and the library offers Resume and Start over actions. Migration 030 retains scheduler-origin markers so bounded scheduled retries resume saved work; manual jobs remain excluded. Scan-work pruning preserves eligible scheduled queues and still prunes obsolete manual work. New transactional scan-history maintenance retains the 100 most recent jobs plus active jobs and any job with saved recovery work, deleting old diagnostic rows before job rows. Completed directories are re-enumerated; failed work, all completed archives, and bounded geometry are rechecked. Six archive/resume regressions cover same-size/same-time replacement and member changes, stale geometry/thumb caches, catalog reopen, offline recovery, a 16 MiB archive and 10,000 queued files. The local synthetic 16 MiB archive recheck took 0.990 seconds. Tauri-host termination behavior and network-share performance remain open. The reachable synthetic share regression passed in debug and optimized profiles. Optimized 32 MiB replacement-write, changed-content reindex and unchanged-content verification/cache-reuse timings were 0.570, 1.691 and 0.228 seconds. Sidecar, package, parser and background-thumbnail paths have bounded fixtures. Shared search now uses NFC and ICU4X 2.4.0 default full case folding with Unicode 18 data. A failed first restore removes only its partial catalog and sidecars while retaining the staged backup. A subprocess regression now terminates inside an uncommitted first-install restore, verifies the staged backup and hot journal survive, and confirms the next startup restores and validates the catalog. Real power-loss and disk-full recovery, whole-share outages, WebView2, large-library runtime and cold-server throughput gates remain. |
| A3 | Reviewed physical organization and recovery | partial | Copy plans, verified copy, durable journal, recovery and confirmed undo are implemented. Schema 28 journals a same-directory undo recovery path and phase, verifies content after quarantine, preserves changed output for manual review and resumes safely after interruption. Prepared, running, review and undoing plans remain visible beyond the 20-plan recent-history window. The latest locked all-target suite passed 199 library tests, with eight opt-in diagnostics ignored, plus one MockRuntime event test. Windows destination ancestors are held through review and undo, and recovery paths outside the reviewed folder are rejected. Mapped-share outage behavior, junction fixture assertions, blocked operating-system reads and real disk-full acceptance remain open. |
| A4 | Release validation, security, performance and packaging | partial | On 2026-12-17 the Tauri release executable compiled successfully. MSI packaging failed when the isolated runner could not resolve GitHub to download WiX. The executable is unsigned and no installer was produced. Local test, build, archive and IPC/security checks passed, while installer install/upgrade/rollback, Node 22 CI, WebView2, signing and external runtime gates remain. |
| A5 | Standalone stable v1.x baseline | partial | The mandatory Stage A functional and release gate remains open. No standalone baseline commit has been identified. |

The latest A2 scan-retention change keeps eligible scheduled retry queues when
older scan work is pruned and continues to remove obsolete manual queues. Its
local regression and Rust validation evidence are recorded in [progress](PROGRESS.md)
and [the validation plan](validation-plan.md).

Source removal now clears saved scan work and automatic-resume markers that
cannot be used once the source row is detached. It preserves the scan job,
diagnostics, indexed locations and original files, and refuses removal while a
scan is active. The confirmation explains these effects. Vitest now excludes
generated `artifacts/` snapshots while keeping its standard exclusions, so
disposable validation trees are not collected as a second test suite.

### Stage A validation gates

The latest local and hosted gate results are summarized in [PROGRESS.md](PROGRESS.md). Historical local gates include the full Studio, frontend, Rust, formatting, Clippy, build, IPC/CSP, CAD and restore-recovery tests described there. Hosted Windows validation #87 and Dependency audit #82 passed for synchronized head `62d6e153c1d1f57a2133470955f76b4309bded54`. After the Cargo debug-profile cleanup, the locked compact-profile all-target Rust suite passed 199 library tests, with eight optional diagnostics ignored, plus one MockRuntime event test. The locked Windows release build completed on the current tree. No installer was generated. Systemd installation, cold-server outage, real power-loss and disk-full restore, installer/upgrade/rollback, signing, Node 22 CI, WebView2, GPU and representative-output acceptance remain open. The standalone Stage A baseline has not been established.

## Stage B — integrated Meshory AI Studio

Reference research was refreshed on 2026-12-17 from [3D AI Studio tools](https://www.3daistudio.com/Tools), its [template catalog](https://www.3daistudio.com/templates), [Flow docs](https://docs.3daistudio.com/flow/overview), and [API docs](https://www.3daistudio.com/Platform/API/Documentation/overview). The detailed template list enumerates 77 entries: 35 printing, 32 game development, 5 product/e-commerce, and 5 branding/marketing, while the live navigation still says 73 and labels printing as 31. The detailed entries remain the counting basis, and the live page discrepancy is recorded. See individually tracked rows in [TEMPLATE-CATALOG.md](TEMPLATE-CATALOG.md) and individually tracked named tools in [AI-STUDIO-REQUIREMENTS.md](AI-STUDIO-REQUIREMENTS.md). Names and broad input/output modalities are cataloged as public reference facts; proprietary artwork, prompts, implementation, and branding are not copied.

Individual B milestone statuses and evidence are tracked in [AI-STUDIO-REQUIREMENTS.md](AI-STUDIO-REQUIREMENTS.md). Existing Studio work remains preserved and the offline library remains available without its service. New Stage B implementation is paused until the mandatory Stage A gate passes. Milestones are:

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
5. Keep Stage B implementation paused while any Stage A functional requirement or feasible automated gate remains open.
6. After the named standalone Stage A baseline passes the mandatory gate, resume the preserved B0–B16 plan without duplicating existing work.

## Priority and execution policy, 2026-12-17

Classify open tasks as P0 for data-loss, security, critical defects, or broken essential behavior; P1 for missing core functionality and milestone implementation; P2 for acceptance and release validation that requires external environments; and P3 for noncritical refinement. Resolve P0, then advance P1 work. A blocked P2 gate or P3 polish must not hold independent implementation work. Keep externally dependent acceptance cases in [the external acceptance checklist](EXTERNAL-ACCEPTANCE-CHECKLIST.md), and do not represent blocked cases as passed.

Batch related implementation and regression tests. Use focused tests while developing and run broader suites at integration points and milestone boundaries. Re-audit unchanged code only when a concrete defect, dependency update, or related code change calls for it. Stop retrying environment operations that the current runner has denied when no capability has changed. Preserve local history and a public-safe synchronization inventory. One GitHub `create_blob` request was denied and that exact action is not being retried. Later normal reviewed Git pushes were permitted, so the original denial was not a blanket synchronization restriction. Review and authorize each new push through command-specific approval. The three formerly remote-only commits have already been reconciled without rewriting history.

Maintain a separate Windows development preview using its own application identifier and application-data directory. Document the exact binary and support requirements, service launch, feature availability, known limitations, and cleanup steps. Do not read or modify a user's existing catalog or model-library contents during preview validation. A preview baseline may be identified as provisional when the essential core functionality and feasible local regression gates pass. Production release readiness remains open until every applicable A4/A5 external gate is completed.

For Meshory implementation, prefer reusable, actually executable providers, processing nodes, artifact provenance, template schemas, and editors that serve multiple catalog entries. Keep one evidence-backed status per reference and additional template. Do not count a template as implemented because a catalog card or placeholder exists. Real inference, synthetic adapter tests, manual desktop validation, and external acceptance are separate evidence classes.


## A2 current format checkpoint

The background thumbnail format matrix includes self-contained GLB geometry. Files with external resource URIs, MTL references, or BasisU transcoding needs are explicitly deferred to visible previews, preserving supported companion loading without miscounting a deferral as a failure. Visible filesystem and archive preview paths load supported sidecars under bounded path and content checks. This satisfies the finite background/sidecar functional contract; using those sidecars inside workers remains optional performance work. WebView2, network and runtime acceptance remains open.

## A2 current format checkpoint update

The background thumbnail matrix now covers self-contained GLB and data-embedded glTF geometry. External companion resources and BasisU texture transcoding are identified in the worker and deferred to visible preview. This keeps source inspection off the UI thread while retaining filesystem and archive sidecar behavior. A bounded in-memory set prevents repeated processing of deferred inputs. WebView2, network and memory acceptance remain outstanding.

## A2 FBX format checkpoint

Background thumbnails now include FBX geometry without external image references. External texture cases are deferred by the worker and remain available through visible companion-aware preview. Synthetic geometry and texture-reference tests pass. The A2 format inventory remains partial pending live WebView2 and network validation, plus broader reader and sidecar fixtures.

## A2 thumbnail revision checkpoint, 2026-12-17

Test commit `949a98e` adds a mounted-card regression for a worker result that completes after a same-size/same-timestamp rescan advances the thumbnail revision. The stale IPC write is mocked as rejected, and the old image is never displayed. A separate Rust scanner regression verifies persisted stale writes against the production cache guard. The full frontend suite now passes 133 tests across 37 files, the production build and IPC checks pass, and details are recorded in `PROGRESS.md`. The next code increment should extend background thumbnails to geometry-only OBJ files while deferring OBJ files with external MTL references to their companion-aware preview path.

## A2 geometry-only OBJ checkpoint, 2026-12-17

Source/test commit `d412ba6` adds geometry-only OBJ background thumbnails. `mtllib` references are deferred by the worker without consuming retries, while visible filesystem and archive previews use the bounded companion-aware loaders. Raw OBJ, archived sidecar, archive companion and preview-policy regressions pass. The full frontend suite passed 137 tests across 38 files. The build and IPC/CSP checks passed. WebView2 worker behavior and broader A2 runtime acceptance remain open.

Test commit `951804b` verifies the background sweep does not cache or record a failed attempt for a deferred OBJ. The latest full frontend run passed 138 tests across 39 files. Production build and IPC/CSP checks passed. Remaining A2 library, network and runtime acceptance is still open.

## Current local validation, 2026-12-17

At local commit `45e82b3`, the full frontend suite passed 138 tests across 39 files, the TypeScript/Vite production build passed, and IPC/CSP and typed-payload checks passed. The locked offline Rust suite passed 174 tests with eight ignored diagnostics and one MockRuntime event test. Formatting and all-target check passed. Clippy completed with six existing warnings and no errors. Studio tests were not rerun because Python source was unchanged. The release executable has not yet been rebuilt from the current OBJ-thumbnail commits. Full outcomes are in [PROGRESS.md](PROGRESS.md) and [validation-plan.md](validation-plan.md).

## A2 activity-center visibility checkpoint, 2026-12-17

Source/test commit `c227624` separates active scan reporting from recent scan history. All active scan totals remain visible, active details are bounded to 100 rows, and the 20 most recent inactive scans are listed separately. Regression tests cover the older-active-job case and bounded response shape. The latest full frontend suite passed 139 tests across 40 files. The locked offline Rust suite passed 176 tests with eight ignored diagnostics and one MockRuntime event test. The no-bundle Windows Tauri build passed. Existing build warnings and runtime validation gates remain. See [PROGRESS.md](PROGRESS.md) and [validation-plan.md](validation-plan.md).

## A3 write-failure checkpoint, 2026-12-17

At `b65c18a`, the copy journal regression now injects a partial-write storage exhaustion through the production copy loop. The output is retained for review, cannot be accepted until it matches the approved hash, and a safe retry followed by explicit undo succeeds. This improves injected failure coverage while leaving actual full-volume and controller-cache behavior open. See `PROGRESS.md` and `validation-plan.md` for exact results.

## B2 service lifecycle scripts, 2026-12-17

`Studio-Service.ps1` and `studio-service.sh` now include explicit project-local uninstall actions. Both preserve persistent service data, and their uninstall flows require confirmation. Install and update select Python 3.12. PowerShell syntax and `-WhatIf` passed. The Python 3.12.16 service suite passed 52 tests using a short repository-local temp root. `uv` and an executable POSIX-shell environment were unavailable in this sandbox, so script installation/update/start and Linux dry-run remain open. See `PROGRESS.md` and `validation-plan.md` for the precise test outcomes.

## B2 queue admission checkpoint, 2026-12-17

At `14d1a6c`, durable submissions now share a transactional queue limit. Up to 100 jobs may be queued, running or awaiting cancellation. Batches are limited to 32 and are inserted atomically. Resume and retries respect capacity. Schedules remain due until a slot becomes available. Capacity is reported by health and rejected requests receive 429. The 56-test Python service suite and compileall passed. Remaining local B2 resource work includes artifact storage and history retention.

## B2 artifact quota checkpoint, 2026-12-17

The Studio artifact store now enforces a configurable total quota, defaulting to 10 GiB. Streaming uploads reserve before writing, and processing jobs reserve bounded output space for files and intermediates. Full uploads return HTTP 507, and quota-denied jobs preserve request provenance. Duplicate content uses its existing stored copy. Startup removes recognized service-owned interrupted temporary files. Five focused regressions and all 61 Studio service tests passed, along with Python byte-compilation. Historical job and event retention remain unbounded. The quota assumes the service exclusively manages its artifact directory while running.

## B2 job-history retention checkpoint, 2026-12-17

Terminal job rows default to 90 days with a 10,000-record target. Operators can configure both limits. Active and interrupted jobs are kept, and retry parents stay while child records reference them. Event history is capped at 100 rows per job. Startup and hourly cleanup remove expired rows and associated events while leaving artifacts and recipes intact. Three focused tests and the full 64-test service suite passed. The change does not compact the existing SQLite file, so freed database pages may be reused without shrinking its current file size.

## B2 diagnostics checkpoint, 2026-12-17

An authenticated `/v1/diagnostics` route exposes worker liveness, job counts, queue wait and running idle ages, storage capacity and history cleanup outcome without local paths or tokens. Two focused tests passed, as did all 66 Studio Python tests and byte-compilation. GPU, remote worker and provider telemetry remain unverified.

## B2 local provider registry checkpoint, 2026-12-17

The schema-v1 `/v1/models` route inventories TripoSR, ComfyUI and rembg readiness and capabilities, with checkpoint names and available runtime metadata. It distinguishes disabled, unavailable and ready providers. It is read-only. Licensing is marked unverified, and no weight installation, update or download is provided. Three synthetic tests and all 69 Studio service tests passed. Real provider inference and GPU validation remain open.

## B2 offline database compaction, 2026-12-17

Source/test commit `938f9d3` provides a service-lock-protected SQLite maintenance command. It validates, WAL-checkpoints, vacuums and revalidates the job database without deleting artifacts. It refuses to run against an active service. Four targeted tests and the full 73-test service suite passed. Before operating on real data, provide a verified backup and confirm adequate free disk space. Low-space and network-filesystem behavior remain open validation.

## B2 provider inventory privacy, 2026-12-17

Source/test commit `ff18ee4` rejects path-like selected and discovered checkpoint names at the authenticated inventory boundary. The model list and provider summary use the same filtered name set. A targeted API regression and the full 74-test Python service suite passed. No engine or model installation was performed.

## A3 Windows source reparse-point test gate, 2026-12-17

Test commit `6ee3269` adds a source-directory junction replacement case to the copy-journal tests. This runner rejected junction creation and the test returned after recording a skip. The existing destination-junction test also self-skipped. The full Rust suite passed 177 test functions with eight ignored diagnostics and one MockRuntime event test. Reparse assertions remain unverified in this environment. No security restriction was bypassed.
### A3 durable undo recovery checkpoint, 2026-12-17

At source commit `6a76a5d`, copy undo records a recovery filename and phase in schema migration 028 before moving the destination. Undo verifies the moved bytes and removes only that verified recovery file. Changed bytes remain available through the journal-visible path for manual review. Resume tests cover interruption after quarantine and after verification. A third test removes the destination catalog row after verification and confirms recovery can still finish without deleting a new destination file. Schema 28 is included in restore validation. The rest of A3 physical-management validation remains in progress, including mapped-share outages, reparse-point fixtures, interrupted cross-volume transfers, permissions and real disk-full behavior.

## A2 structured portable import result, 2026-12-18

Portable import now returns named counts for matched and missing references, supplied thumbnail updates, existing companion-label updates, and resolvable version links. Preview and apply share the same resolution/count logic, with preview remaining read-only. Focused tests confirm exact counts and preview/apply parity. See [validation-plan.md](validation-plan.md) for command results. A2 remains partial.

## A2 AMF cache invalidation, 2026-12-18

AMF was included in geometry-analysis candidate selection but missing from scanner content verification and interrupted-resume eligibility. The scanner now shares a bounded supported-geometry predicate across normal scans, cached-content invalidation, and resume, so same-size/same-timestamp AMF edits invalidate geometry fingerprints and thumbnail cache data. Regressions cover source reconnection, ordinary scan, and interrupted resume; all use synthetic files. The locked Rust suite passed 216 tests with eight opt-in diagnostics ignored plus the MockRuntime event test. A2 remains partial.

## A2 OFF parser boundary and concave-face fixture, 2026-12-18

OFF coordinates are now checked against the actual Float32 representation used by `BufferGeometry`, preventing finite double-precision inputs from becoming infinite vertex data. A concave L-shaped face regression confirms triangulation preserves its area and notch. Focused tests passed 2/2, full Vitest passed 146 tests across 42 files, and the production frontend build passed. The A2 format matrix remains partial.
