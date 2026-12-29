# Development history

This file preserves prior progress checkpoints and validation records. The live checkpoint is maintained in [PROGRESS.md](PROGRESS.md).

# Development progress

## Current A3 recovery checkpoint, 2026-12-17

Branch `codex/meshory-development` has latest source/test commit
`5e2c404ffa8e01fcbf479d6ec1947804fffda33d`. The preceding source change pins
destination ancestor directories during copy review and undo and rejects
journal recovery paths outside the reviewed destination folder. The latest
commit adds a local regression showing that undo remains retryable when the
destination folder is temporarily unavailable. The source and copied file
remain unchanged until the folder returns and the explicit retry succeeds.

At parent source commit `34cb1632ec2adaf3c869677cf0cb26b8ca6a4054`, the full
locked all-target suite passed 187 unit tests, with eight opt-in diagnostics
ignored, plus the MockRuntime event test. At the current source commit, the
new destination-outage retry regression passed in isolation. The preceding
focused copy suite passed 21 tests with two network tests ignored, and the
recovery-path tampering regression passed. Four junction fixture tests were
separately run with output enabled and self-skipped because Windows denied
disposable junction creation. Formatting, all-target Cargo check and Clippy
passed on the parent source. Clippy reports six existing warnings.

`npm.cmd test -- --run` passed 139 tests across 40 files. The Windows Tauri
no-bundle build passed and produced unsigned v1.2.0 `modelvault.exe`,
24,566,272 bytes, SHA-256
`AD4385F7A0374B0FA32CAF78793F243C01F53EA68966EAA534AB999F536F99BF`.
Authenticode reports `NotSigned`. The frontend build retains existing
OpenCascade externalization and large-chunk warnings. The 500k synthetic
duplicate-candidate benchmark passed with 1.071 seconds insertion, 366 ms
size-snapshot creation, 144 ms candidate count, and 771 ms paging across
425,000 candidates in 1,661 pages. This is a local SQLite fixture, not a
network or disk-backed catalog benchmark.

The authorized network test folder is not mounted in this shell, so no network
fixture was accessed. The prior Auto-review denial for GitHub `create_blob`
remains unresolved. No remote read, write, push, or alternate publication
attempt was made. The current source commit is 356 commits beyond `main` and
352 ahead of cached `origin/codex/meshory-development`; three commits in the
cached ref are remote-only. The outgoing tree contains 194 paths. This
documentation checkpoint adds one local commit and no new paths, bringing the
expected local counts to 357 beyond `main` and 353 ahead of the cached ref.
Preserve the branch locally.
The fresh public-safe scan checked all 194 outgoing paths, including 192
text-like files and both binary icons, and found zero tracked sensitive-data
pattern matches. The sync inventory matched all 194 paths exactly.

Next, continue Stage A with bounded restore/rollback failure-injection tests,
then close the remaining A1/A2 implementation gaps and execute their
regression gates. After feasible Model-Vault milestones meet A5, transition
through the remaining Stage B milestones in order. Keep junction, network,
installer, signing, WebView2, Node 22 CI and production-scale runtime gates
open until supported evidence exists.

## Master assignment status, 2026-12-17

### Stage A

| Milestone | Status | Evidence and remaining scope |
|---|---|---|
| A0 | Partial | Original phases 1–10 and v1.x plans have been reconciled against code and history. Baseline, upstream CI and external runtime/release gates remain open. |
| A1 | Partial | Exact hashes, versioned geometry fingerprints, transform invariants, retessellation-aware similarity, cross-format candidates, cancellation, progress and cache invalidation are implemented. Corpus-level false-match measurement, supported-runtime validation and review UX remain. |
| A2 | Partial | Library indexing, archive content identity, background work, monitoring/schedules, metadata, backup/restore and print-management features exist. Whole-library, live network-root, remaining format/sidecar, tray/startup and external runtime acceptance remain. |
| A3 | Partial | Read-only plans, reviewed copy, checksum verification, durable journaling, recovery, outage retry and undo are implemented. Junction assertions, live share loss, blocked reads, real disk-full and broad disposable-library acceptance remain. |
| A4 | Partial | Frontend/Rust suites, IPC checks, dependency checks, performance diagnostics and an unsigned Windows executable pass locally. Installer generation, install/upgrade/rollback, Node 22 CI, WebView2, signing and release security gates remain. |
| A5 | Provisional | Recorded local regression gates pass at their stated commits. This is not a stable or production-ready baseline while A1–A4 implementation and external gates remain open. |

### Stage B

| Milestone | Status | Current scope |
|---|---|---|
| B0 | Partial | Public reference research and 77 catalog rows exist. Per-template engine, license, hardware and end-to-end acceptance evidence remains incomplete. |
| B1 | Partial | Optional integrated workspace and source/derived links exist. Several studios, accessibility, provenance breadth and availability workflows remain. |
| B2 | Partial | Authenticated durable Python service, bounded queue/storage/history, diagnostics, local provider inventory and maintenance exist. GPU scheduling, model installation, license verification, remote deployment and complete operational scripts remain. |
| B3 | Partial | Optional TripoSR and ComfyUI text-image-to-3D chains exist. Real inference, multi-view, sketch, refinement, other providers and hardware checks remain. |
| B4 | Partial | Validated workflow/gallery primitives and selected executable print presets exist. Most catalog templates and complete rerun/history workflows remain. |
| B5 | Partial | STL validation/transforms, smoothing, hole fill, segmentation and clustering exist. Broad format conversion, retopology and repair remain. |
| B6 | Partial | STL/3MF primitives, relief, SVG extrusion and print checks exist. Lettering, thickness analysis, multicolor geometry and representative slicers remain. |
| B7 | Partial | Bounded image operations, optional rembg and local ComfyUI image generation/editing exist. Real inference, pose and consistent multi-view tools remain. |
| B8 | Partial | Derived color/normal/roughness map packages exist. UV, painting and full material-preview/export workflows remain. |
| B9 | Planned | The 35 reference printing templates are not implemented as a complete executable catalog. |
| B10 | Planned | The 32 gaming templates, including audio and voice, are not implemented as a complete executable catalog. |
| B11 | Planned | Product and branding reference templates are not implemented as a complete executable catalog. |
| B12 | Partial | Executable portions exist for X01–X03, X05–X06, X10, X12, X14 and X15. Other templates and acceptance checks remain. |
| B13 | Partial | Visual workflow editing, conditions, batches and schedules exist. Broader typed nodes, durable restart recovery and style profiles remain. |
| B14 | Planned | Rigging, animation, audio/TTS, video, splats, live sculpting and AR engines are not implemented. |
| B15 | Partial | Local REST, catalog import and optional authenticated MCP exist. Remote registry, cost controls and broader integration documentation remain. |
| B16 | Planned | Full tool/template acceptance, representative outputs, provider matrix, installer and final security/release validation remain. |

Estimated completion is 68% for Stage A, 25% for Stage B and 38% overall.
These are planning estimates based on implemented acceptance breadth. They
discount unverified tests, external gates and unfinished executable templates.
The overall estimate weights the extensive Stage B surface, including 77
reference templates and 15 additions, rather than averaging two stage scores.

### Implemented functionality since the assignment began

- A1 exact content hashing, persistent versioned geometry fingerprints,
  translation/rotation/uniform-scale invariance, transformed and retessellated
  comparison, cross-format candidates, review-only similarity, cancellation,
  progress and source-content-bound cache invalidation.
- A2 archive SHA-256 identity, same-size/same-time invalidation, safe bounded
  indexing/extraction, cache and thumbnail invalidation, offline/reconnect
  handling, companion/sidecar reads, background work, schedules, scan recovery,
  metadata and batch operations, semantic metadata search, backups/restore,
  print histories, collections/tags and version/companion relationships.
- A3 read-only organization plans, collision review, copy-only execution,
  streamed checksum verification, explicit recovery review, durable operation
  journals, interrupted-copy retry, durable undo quarantine, undo recovery,
  unresolved-journal discoverability and Windows destination-directory
  pinning.
- B1 an optional AI Studio workspace and local service connection that leave
  the Model Library usable offline.
- B2 an authenticated FastAPI service with durable jobs, progress/events,
  cancellation/retry/resume, bounded queue and artifact storage, history
  retention, diagnostics, a read-only provider inventory and offline database
  maintenance. No live deployment or GPU inference has been verified.
- Selected B3 generation paths, B4 validated templates and workflow editing,
  B5 mesh transforms/smoothing/hole filling/segmentation, B6 printable STL and
  3MF primitives/reliefs/SVG extrusion, B7 image transforms/removal/inpainting,
  B8 derived texture-map packages, partial B12 templates, B13 visual workflows
  and schedules, and B15 local REST/MCP integration.
- Automated frontend, Rust, Python-service, IPC/CSP, CAD fixture, archive,
  geometry, file-recovery, benchmark and security regressions. The full
  inventory and limits remain in the milestone and template documents.

### Environment, verification and blockers

The assignment started from upstream baseline
`18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. The branch currently contains 356
commits beyond `main`, 352 commits ahead of the cached development remote and
three cached remote-only commits. The latest known cached remote commit is
`beb21ca0ded1e99951225e97080851b2c167c492` from 2026-12-14. No fresh remote
query was made. The current app version is 1.2.0.

Node v26.15.0 and npm 11.21.3 are accessible. Rust and Cargo 1.100.1 and
rustup 1.29.3 are accessible. Visual Studio 2022 Build Tools and Windows SDK
10.0.26100.0 are installed. `cl.exe` is absent from the default shell PATH,
but the supported Visual Studio setup and Tauri build successfully compiled
the Windows app. The Tauri no-bundle executable was produced. No MSI or NSIS
installer has been generated. Node 22 remains the CI target and has not been
run locally.

At parent source commit `34cb1632ec2adaf3c869677cf0cb26b8ca6a4054`, the full
locked Rust suite passed 187 unit tests, with eight ignored diagnostics, plus
one MockRuntime event test. At current source commit
`5e2c404ffa8e01fcbf479d6ec1947804fffda33d`, the destination-outage undo retry
regression passed in isolation. The Vitest suite passed 139 tests across 40
files, and the Windows Tauri no-bundle build passed before this test-only
follow-up. Cargo formatting, check and Clippy passed at the parent source.
Clippy reports six existing warnings. Offline npm audit previously reported
zero known vulnerabilities from its local cache. The 500k synthetic catalog
diagnostic passed but does not measure cold-disk or network throughput.

No critical failing automated core test is known. Important unresolved
acceptance risks include unexecuted junction assertions, unavailable live
network-share tests, representative-corpus similarity precision, and
incomplete A4 installer/runtime validation. These are test and release gaps,
not reproduced application regressions. Noncritical improvements include six
existing Clippy warnings, existing frontend externalization/chunk-size
warnings, and the Node 22 local validation gap.

GitHub synchronization remains blocked by the prior Auto-review denial for a
`create_blob` publication. The latest local source range is
`beb21ca0ded1e99951225e97080851b2c167c492..5e2c404ffa8e01fcbf479d6ec1947804fffda33d`,
352 commits ahead of the cached remote. The outgoing inventory is 194 paths
and is listed in `docs/SYNC-REVIEW.md`. A fresh scan found no tracked
sensitive-data pattern matches. Manual security review or explicit clearance
of the prior denial is needed before synchronization. Reconcile the three
cached remote-only commits before any push. No GitHub operation was attempted.

User involvement is not needed for ordinary local work. The approved network
test folder must be visible to this execution environment for live share
acceptance. Junction fixture creation requires a permitted Windows test
context. A manual security reviewer must clear the publication denial.
Production signing, real T4 hardware, slicer and WebView2 checks require their
respective external environments.

Recent A3 work consumed disproportionate time in repeated path, junction and
undo-race audits. These checks protect destructive file operations, but the
runner repeatedly denies the same junction fixture capability. Further
fixture attempts here are stopped. Remaining validation will be batched with
functional work, and denied external cases will stay documented as blockers.

The next five major tasks are:

1. Finish A3/A4 recovery validation with bounded restore rollback and outage
   regressions, then execute the remaining required local validation plan.
2. Close high-impact A1/A2 implementation gaps and run archive, geometry and
   large-library regression gates.
3. Establish the A5 provisional baseline with supported Node 22 CI and clearly
   separated installer, WebView2, network-share and signing gates.
4. Complete B0 engine/license mapping and B1/B2 provider, deployment and
   artifact acceptance before adding generation modes.
5. Implement and test the remaining B3–B16 engines and verified template
   entries while keeping per-entry status truthful.

Estimated remaining effort is about 2–4 engineer-weeks for feasible Stage A
implementation and automated validation, followed by roughly 4–8 engineer-
months for Stage B at one experienced developer, excluding external wait time.
This broad range assumes reuse of current primitives and licensed providers.
GPU, licensing, remote deployment and manual installer/runtime acceptance may
extend calendar time substantially.

## A4 bounded 3MF XML validation, 2026-12-17

Source/test commit `1a6d10c94af84f39f7cffbc6a8db695e54020f89` validates 3MF model XML and package/model relationship XML before invoking ThreeMFLoader's DOM parser. XML parts are size-bounded at 64 MiB per model and 1 MiB per relationship part, and `DOCTYPE` declarations are rejected. Metadata inspection retains its tighter 8 MiB canonical-model limit and uses the same validator. Regressions cover declarations in the canonical model, root relationships and model relationships, alongside the A2 malformed-part, canonical-selection and size cases. Focused 3MF suites passed 12/12; full Vitest passed 125 tests across 36 files. The production build and Windows no-bundle Tauri build passed. The unsigned executable is 24,414,720 bytes with SHA-256 `F7D45AAE0E5FD7DFB798809ABF3EF111E327F5DB3C2AA4CF6B521FBD7AE907CA`, Authenticode `NotSigned`. Locked offline Cargo tests on this branch passed 174 tests with eight opt-in diagnostics ignored, plus one MockRuntime event test. `cargo fmt --check`, all-target Cargo check and Clippy correctness checks passed; six existing non-correctness warnings remain. The approved network fixture path is not mapped in this shell, and no private fixture data was accessed. The exact next task is continue auditing A2 archive/sidecar caches, then tackle remaining core requirements.

## A2 bounded 3MF metadata inspection, 2026-12-17

Source/test commit `0da46ed2fde4994f2700efd521249ad8484943dc` applies the shared `validate3mfArchive` size, entry-count and required-part checks before the inspector's metadata extraction. It expands only the canonical `3D/3dmodel.model` member and rejects duplicate canonical parts and metadata XML larger than 8 MiB. Synthetic tests cover missing required package parts, choosing the canonical model when unrelated `.model` entries exist, and the metadata size bound. Focused 3MF metadata/preview tests passed 5/5, the full frontend suite passed 122 tests across 36 files, and `npm.cmd run build` passed with existing OpenCascade externalization and large-chunk warnings. The exact next task is to continue auditing A2 archive-backed metadata and companion paths for bounds and cache identity, then tackle the next unresolved core requirement.

## A2 filesystem OBJ sidecar freshness, 2026-12-17

Test commit `69724b7` verifies that reopening an unchanged OBJ rereads its MTL file and applies changed material bytes. Commit `a64ba2d` extends this to glTF and FBX. The glTF regression reopens unchanged GLB bytes with changed same-length buffer bytes and observes changed geometry. The FBX regression verifies each reopen rereads same-length texture bytes and creates a fresh texture blob at the loader boundary. Its Three.js FBX parser is mocked to isolate that handoff, so runtime texture decoding remains unverified. The thumbnail policy keeps visible filesystem OBJ, glTF, GLB and FBX previews out of persistent thumbnail reuse because companion identity is outside the model file's thumbnail revision.

Focused OBJ sidecar and thumbnail-policy tests passed 10/10. Focused glTF/FBX loader tests passed 5/5. Full Vitest passed 119 tests across 35 files, and `npm.cmd run build` passed. The build retains existing OpenCascade externalization and large-chunk warnings. These increments add regression coverage only. The exact next task is to continue the A2 source audit for archive/sidecar cache freshness, then select the next unresolved implementation requirement from the roadmap.

## B12 X05 valid rim boundary, 2026-12-17

Source/test commit `2e918c5` removes an unreachable rim-width validator condition. The schema already bounds coaster diameter to at least 50 mm and rim width to at most 12 mm, so the previous `rim_width * 2 >= diameter` rejection could never be true. A regression generates a 50 mm coaster with a 12 mm raised rim and checks mesh closure and reported dimensions. The existing total-height rejection remains.

The focused coaster tests passed 2/2. The complete Studio service suite passed 49/49 using `--basetemp .pytest-x05-full`, and Python `compileall` passed. The two repository-local pytest temporary directories were removed after the run. Ruff and Black are unavailable. This Python service-only increment did not change the frontend, Rust sources or Tauri executable, so those gates were not rerun. Network-share, slicer and physical fit checks remain open.

**A4 typed IPC helper checks, 2026-12-17.** After manually tracing the five
dynamic IPC helper groups to their Rust handlers, extended
`scripts/check-ipc-arguments.mjs` to resolve closed TypeScript command unions
and validate helper call-site payloads. `npm.cmd run check:ipc` passed with
172 registered commands, 145 literal calls, 200 literal payloads, 26
typed-helper payloads, and zero unresolved dynamic calls. A negative test
changed a portable export payload to an invalid key and confirmed that the
checker reports both the unexpected and missing key, then restored the file.
The checker still has no Tauri runtime coverage. Application source/test
commit is `72a5315`; validation-tooling commit is
`2fd6d096d1e5107a6334314edbb281b7288bcc14`. The preceding documentation
checkpoint was `52bac4e`. The filesystem sidecar audit and changed-companion regressions are now recorded above. Network-library validation
is unavailable because the user-approved synthetic test root is not mapped in
this execution environment. GitHub synchronization remains blocked by the
previous Auto-review decision.

**Current application checkpoint, 2026-12-17.** Branch `codex/meshory-development`, latest application source/test commit `1a6d10c94af84f39f7cffbc6a8db695e54020f89`, latest Studio service source/test commit `2e918c53a14e4d2ad681d4f87ee1ea44fc5d8761`, Tauri/frontend source checkpoint `1a6d10c94af84f39f7cffbc6a8db695e54020f89`, and validation-tooling commit `2fd6d096d1e5107a6334314edbb281b7288bcc14`. B12 X05 has a bounded parametric raised-rim coaster preset with STL/3MF output and provenance fields. Focused coaster service checks passed 2 tests, the workspace preset-filter suite passed 3 tests, and the complete frontend suite passed 125 tests across 36 files on Node 26.15.0/npm 11.21.3. The Python 3.12.16 service suite passed 49 tests with a short repository-local pytest base directory. The default long temporary path previously passed 43 tests and failed 4 artifact renames with Windows path errors. Python `compileall` passed. Ruff and Black are not installed. `npm.cmd run build`, `npm.cmd run check:ipc`, `npm.cmd run test:cad`, and `npm.cmd run tauri -- build --no-bundle` passed at the recorded source checkpoints. The latest frontend build and Windows Tauri no-bundle build both passed at `1a6d10c`. The IPC checker validated 172 registered commands, 145 literal frontend calls, 200 literal payloads, and 26 typed-helper payloads with zero unresolved dynamic calls. A negative helper-payload check rejected the deliberate mismatch. The build retains known OpenCascade browser-externalization and oversized-chunk warnings. The unsigned v1.2.0 `modelvault.exe` is 24,414,720 bytes with SHA-256 `F7D45AAE0E5FD7DFB798809ABF3EF111E327F5DB3C2AA4CF6B521FBD7AE907CA`; Authenticode reports `NotSigned`. No installer was generated. The locked offline Rust suite rerun at `1a6d10c` passed 174 tests with eight opt-in diagnostics ignored and one MockRuntime event integration test. Formatting, all-target Cargo check and Clippy correctness checks also passed, with six existing non-correctness warnings. The user-approved synthetic network test root is not mapped in this shell, and no fixture files were accessed or created. Node 22 CI, live WebView2, installer/signing, physical slicer and network-share validation remain open. GitHub synchronization remains blocked by the previous Auto-review denial, and all commits remain local. X05 remains partial because artwork/text embossing and physical slicer/fit acceptance are not implemented. Next, continue the A2 archive and filesystem cache invalidation audit against implementation and regression evidence, then implement the next outstanding A2 gap. See `validation-plan.md` for exact commands and results.

## B12 X05 raised-rim coaster, 2026-12-17

Commit `72a5315` adds a schema-bounded circular coaster with an optional shallow rim to the executable print gallery and Printing Studio editor. STL and single-material 3MF exports use the existing artifact/provenance pipeline. Regression coverage verifies gallery schema exposure, maximum diameter, rim and total-height rejection, reported dimensions, closed consistent STL edges, positive volume, and oriented 3MF topology. The implementation does not add text or image relief. Slicer, material, physical fit and production-print acceptance remain open.

The focused Python service tests passed 2/2. The complete Python suite passed 48/48 using `--basetemp .pytest-coaster-full`; the default sandbox temp root produced four Windows rename failures because generated artifact paths exceeded the environment's path limit. The workspace test passed 3/3, the full frontend suite passed 116/116, TypeScript/Vite build and Windows no-bundle Tauri build passed, IPC/CSP/argument checks and STEP/IGES smoke tests passed, and Python `compileall` passed. The Windows executable is unsigned. Build warnings and external validation gates are recorded above.

**Previous checkpoint before worker-safe format parsing, 2026-12-17.** Branch `codex/meshory-development`, latest source/test commit `6387b8fd374b0222ac11f727630c4bbada0e9f19`. Focused 3MF and geometry tests passed 15/15, and the full frontend suite passed 109 tests across 33 files on Node 26.15.0/npm 11.21.3. Production build, IPC/CSP and argument checks, STEP/IGES smoke checks, and cached offline npm audit passed. IPC checks reported 172 registered commands, 145 literal frontend commands, 200 literal payloads, and five dynamic helper groups for manual review. The Windows no-bundle Tauri build completed and produced unsigned v1.2.0 `modelvault.exe`, 24,373,760 bytes, SHA-256 `2A46E689367D08D65094DE4036BC47692CE2DE6E8D35CB0EFC99701B50C456F3`; Authenticode reports `NotSigned`. Rust source is unchanged since verified commit `e41af461b41be582dd0525a2b353a3ec1f867df0`, where locked offline all-target tests passed 174 tests with eight opt-in diagnostics ignored, plus one Tauri MockRuntime integration test. Formatting, all-target Cargo check and Clippy correctness checks passed there, with six existing non-correctness warnings. 3MF archive bounds now run in the shared parser path for both interactive preview and geometry analysis. A malformed-package regression confirms validation runs before ThreeMFLoader parsing. AMF bounds remain covered and background AMF thumbnail generation remains deferred because Three.js requires DOMParser. Build warnings include OpenCascade externalization and oversized frontend chunks. The authorized disposable network root does not resolve in this shell, and no fixture files were accessed or created. Node 22 CI, live network-root acceptance, WebView2 behavior, installer generation/signing, and remaining A1/A2/A3/A4 gates remain open. GitHub synchronization remains blocked by the earlier Auto-review denial. All commits remain local. Next, continue the A2 background-thumbnail format and archive/sidecar audit, then implement and verify the next concrete gap. See `validation-plan.md` for exact commands and results.


**Previous checkpoint before 3MF preview validation, 2026-12-17.** Branch `codex/meshory-development`, latest source/test commit `b9dcbe11b09ac4d81c780e94db6bcb9b210af084`. The frontend suite passed 108 tests across 33 files. The production build, IPC/CSP and argument checks, STEP/IGES CAD smoke checks, and cached offline npm audit passed. IPC checks reported 172 registered commands, 145 literal frontend commands, 200 literal payloads, and five dynamic helper groups for manual review. Rust source is unchanged since verified commit `e41af461b41be582dd0525a2b353a3ec1f867df0`, where locked offline all-target tests passed 174 tests with eight opt-in diagnostics ignored, plus one Tauri MockRuntime event integration test. Rust formatting, all-target Cargo check and Clippy correctness checks passed there, with six existing non-correctness warnings. The current Windows no-bundle build at b9dcbe1 produced unsigned v1.2.0 `modelvault.exe`, 24,373,760 bytes, SHA-256 `6E6EBC914755B611B8AD1564959986F13BD615E6A64A73FC99DF98AAC28903EE`, Authenticode `NotSigned`. A1 algorithm 3 backend scoring consumes all four shape moments and AMF geometry eligibility matches the supported parser. A2 AMF input now bounds ZIP entries and expanded content, selects exactly one AMF member, and rejects document-type declarations before XML parsing. AMF remains on-demand for thumbnail generation because Three.js AMF loading depends on DOMParser and the background worker has no DOM. The frontend suite covers these bounds and the explicit worker capability boundary. Build warnings include OpenCascade externalization and oversized frontend chunks. The authorized disposable network root is not mapped here, so opt-in mapped-share tests were not run. An attempt to add the current XML parser ponyfill was blocked by DNS failure reaching the configured npm registry; no dependency or lockfile change was made. Node 22 CI, live network-root acceptance, WebView2 behavior, installer generation/signing, and remaining A1/A2/A3/A4 gates remain open. GitHub synchronization remains blocked by the earlier Auto-review denial. All commits remain local. The next implementation task is to enforce the existing `validate3mfArchive` limits in the interactive 3MF loader and add a regression proving malformed packages are rejected before Three.js parsing. Then continue the remaining A2 format/sidecar and A3/A4 regression work. See `validation-plan.md` for the exact commands and results.

Commit `beb6669` adds executable template X01 to the print gallery. It converts
a bounded PNG/JPEG into closed STL or 3MF relief with a flat back. The UI states
that a glue-on magnet or adhesive magnetic sheet is supplied separately. The
service validates a 150 mm maximum width, a 1–10 mm base and up to 5 mm relief.
Regression tests check both exports, closed mesh edges, dimensions and rejected
out-of-range or non-relief requests.

Commit `468af9c` reuses the source scanner's stable archive digest during
indexing to avoid a second immediate hash pass. When that digest matches the
existing cache identity, the indexer performs a fresh content read before
cache reuse, closing the stale-digest race. New or changed indexes are still
verified after archive member enumeration and before transactional
publication. The tests ensure changed bytes with identical size and timestamp
are indexed, and that stale scan digests do not preserve obsolete members.

Commit `6ff096b` bounds folder-monitor debouncing. Events still coalesce until
15 seconds of quiet, and continuous activity can no longer defer a scan beyond
five minutes from the first event. The first-event window resets when a scan is
accepted if newer events arrived during that scan. Event state remains in
memory, and no database migration was required.

The destination-junction regression remains unverified because Windows denied
creation of its temporary junction. The 2026-12-16 frontend rerun passed 57
tests across 19 files, production build, IPC/CSP checks, and STEP/IGES CAD
smoke tests; it emitted known OpenCascade externalization and large-chunk
warnings. The Studio service suite passed 47 tests when pytest used the short
repository-local `studio-service/.pytest-tmp` directory. The default sandbox
temporary path is too long for Windows to rename some content-addressed
artifacts. Node 22 CI validation remains outstanding. The no-bundle Tauri build
previously stopped at static-library generation with OS error 112. NSIS and
WiX were unavailable, so no installer was produced. See [validation](validation-plan.md)
for exact commands and the open release gates.
The read-only archive benchmark supports local and network
archive paths, compares buffer sizes and emits path-redacted JSON. Its two
unit tests passed. A generated 32 MiB local ZIP measured a median 351.25 MiB/s
with 64 KiB reads, 317.11 MiB/s with 1 MiB reads, and 318.62 MiB/s with 4 MiB
reads. These Python measurements are not application timings and do not
represent a network share. The latest all-target check and Clippy run passed
on `6ff096b` with debug symbols and incremental compilation disabled.
The latest frontend code
increment at `8a96d0f` adds an accessible disclosure that OBJ thumbnail cards
omit MTL materials and textures. The frontend suite passed 57 tests across 19
files, the production build and IPC/CSP checks passed, and STEP/IGES CAD smoke
tests passed. The Python Studio suite passed 46 tests. A default-profile
all-target check hit the disk limit before succeeding with generated files
cleaned, debug symbols off and incremental compilation disabled. The junction
test reports the environment's documented access-denied skip. The current
static-library and installer attempt details are recorded below. See
[validation](validation-plan.md) for exact commands and limits.

The development shell reports Node.js 26.15.0, npm 11.21.3, Rust/Cargo
1.100.1, Visual Studio 2022 Build Tools, and Windows SDK 10.0.26100.0. These
tools are accessible here. The repository documents Node.js 22 LTS, so Node
26 results are useful local evidence and still require the supported Node 22
CI gate.

Frontend gates were rerun on 2026-12-16 at documentation HEAD `7e0ccbc` with
Node 26.15.0/npm 11.21.3. Vitest passed 57 tests across 19 files, the
production build passed, static IPC/CSP checks passed with 167 registered
commands and seven dynamic calls left for manual review, and STEP/IGES CAD
smoke checks each loaded one mesh. The build emitted the existing OpenCascade
externalization and large-chunk warnings. No frontend source changed in this
revalidation. Node 22 CI validation remains outstanding.

## A2 cancellable archive member extraction

Commit `8935368` adds a cancel command keyed by archive asset ID and an
accessible cancel action in the archive inspector. ZIP member extraction
checks cancellation between 64 KiB reads and writes. External listing and
7-Zip extraction receive the same cancellation token, which terminates the
child process. A cleanup guard removes partial cache output on cancellation,
size mismatch, or write failure. Regression tests verify cancellation and
partial-file cleanup. Full Windows Rust tests passed 76/76. The frontend suite,
production build and IPC/CSP checks passed. All-target Clippy passed with eight
existing warnings, and Rust formatting passed. A blocked operating-system
read on an unavailable network path remains uninterruptible until it returns.

Follow-up commit `393114e` closes a post-extraction validation gap. If the
archive becomes unavailable or its content check fails after bytes were fully
written, the unverified cached copy is now removed. The new injected
revalidation-failure regression passed in the full 77-test Windows suite.
All-target Clippy still reports eight existing warnings and no warning from
the cleanup fix. The no-bundle Tauri build was attempted on `8935368`, before
this follow-up, and failed at static-library archive creation with OS error
112 due to the sole C: volume. NSIS and WiX remain unavailable. Next, audit A2
offline-source and reconnect behavior, then extend A3 reparse-point and
permission fault injection where the environment permits.

Follow-up commit `8068bbc` adds malformed and truncated ZIP coverage. Both
cases leave no archive index, member rows, member hashes, or archive thumbnail
cache entries. The full 78-test Windows Rust library suite passed, along with
formatting and all-target Clippy. This closes the local malformed-parse cache
publication regression. External archive-tool, decompression-resource, and
network-root performance acceptance remain open. Next, finish A2 offline-root
and reconnect coverage, then add A3 reparse-point and permission fault
injection where the environment supports the fixtures.

## A3 destination reparse-point race regression

Commit `413cfdb` adds a Windows test that changes the reviewed destination
directory into a junction before copying. The copy path resolves and checks
the destination root again before writing. The full 79-test locked Windows
Rust suite passed. The focused test reported an access-denied skip while
creating the junction, so the assertion still needs a Windows runner with
permission to create disposable junctions. Existing injected disk-full,
permission-denied, unavailable-destination, interruption, collision and undo
tests passed in the same suite. All-target Clippy and all-target `cargo check`
passed with the low-debug profile. Next, audit A2 offline-source/reconnect and
worker recovery, then continue A3 real network, reparse, permissions and
disk-full checks on disposable libraries.

## A2 archive cache recovery after reconnect

Commit `6d7aeea` adds an offline/reconnect regression around an already
indexed archive. While the file is unavailable, the last verified index and
derived cache rows remain unchanged. After a replacement archive reconnects
with identical size and modification time but different member content, the
full SHA-256 check detects the change, reindexes the member, and clears stale
member hashes, thumbnails and thumbnail retry failures. The full 80-test
locked Windows Rust suite passed. This is a local path-availability fixture,
not a live UNC/network-share test. Next, measure hashing and validate actual
offline/reconnect behavior on a reachable network library, then continue A2
worker recovery and A3 external failure cases.

## A2 scheduled scan recovery after restart

Commit `b27e869` tests startup recovery after a running or cancelling scan was
left in the catalog by process termination. Reopening the database marks both
jobs `interrupted`, sets their schedules due immediately, removes the active
scan lockout, and preserves previously indexed file locations for unavailable
sources. The focused test and full 81-test locked Windows Rust suite passed.
All-target Clippy passed with the same eight existing warnings. This verifies
catalog/job recovery logic, while an actual abrupt process termination and
Windows tray/background runtime remain manual gates. Next, measure archive
hashing and test offline/reconnect behavior on an authorized live network
library, then inspect thumbnail worker retries and scheduler runtime behavior.

## A2 thumbnail retry and cache-key recovery

Commit `c898bf9` adds direct catalog tests for persisted thumbnail failures.
They verify the three-attempt bound, retry eligibility before the bound,
resetting attempts when the file cache key changes, rejecting a stale worker
success, accepting a success for the current key, and clearing failures on a
manual retry. The full locked Windows Rust library suite passed 82 tests.
All-target Cargo check, all-target Clippy, formatting and whitespace checks
also passed. Clippy reported the same eight existing warnings. These tests
exercise catalog behavior with a disposable local fixture. Worker execution
in WebView2, actual retry timing and scheduler runtime remain unverified. Next
add deterministic scheduler decision tests, then continue network-root and
large-library validation when a disposable reachable share is available.

## A2 scheduled scan decision and interval tests

Commit `a5c9625` extracts the due-source selection and next-interval update
into small database functions used by the background scheduler. Regressions
verify earliest-due ordering, disabled-source exclusion, deferral while a scan
is running or cancelling, selection of the next due source, and advancement
by the configured interval. The full locked Windows Rust library suite
passed 84 tests. Commit `91d2288` adds persisted pause/resume coverage across
a catalog reopen and validates the accepted schedule interval endpoints and
neighboring rejections. The full locked Windows Rust suite passed 86 tests.
All-target Cargo check, all-target Clippy, formatting and whitespace checks
passed. Clippy reported the same eight existing warnings. These deterministic
tests cover scheduler decisions and pause persistence, while tray startup,
pause/resume timing, real scan launch and abrupt process termination remain
runtime gates. Next inspect reachable mapped-share availability without
accessing user library data, continue offline and large-catalog checks, and
then proceed through A3 failure cases. Five mapped network drives were
detected through .NET, but no destination was designated as a disposable
fixture. No mapped share contents were read or changed. The SMB mapping query
was unavailable in this shell. Real network throughput remains blocked on an
authorized disposable target path.

The Windows Tauri no-bundle debug build on `8935368` ran the frontend build, then failed
archiving `modelvault_lib.lib` with OS error 112. C: is the only available
filesystem volume. The Cargo target was cleaned, returning the volume to 1.71
GB free. `makensis.exe`, `candle.exe`, `light.exe` and `wix.exe` were not found
in PATH or checked standard locations. No installer was produced. Next, finish
remaining A2 and A3 regression gates and revisit Tauri linking when additional
disk capacity and packaging tools are available.

## Archive scan cancellation

The scan cancellation token now reaches content hashing, archive snapshot
verification, ZIP member enumeration, external 7-Zip listing and transactional
cache publication. Hashing checks the token between 64 KiB reads. Cancellation
during a database publication drops the SQLite transaction, so it cannot leave
a partial index. Cancelled 7-Zip listings terminate their child process. An
operating-system read blocked on an unavailable network path cannot be
interrupted until that read returns. At the time of this earlier implementation
increment, user-triggered extraction remained uncancellable. The later
cancellation increment above adds token checks and child-process termination.

The Windows rlib-only Rust suite passed 66 tests at `f05b947`, including
deterministic cancellation between hash chunks and external process
termination. The junction
fixture reports a skip because this execution environment denies creating the
temporary junction. The focused `--nocapture` run confirms that reason. Rust
formatting, `git diff --check` and
`cargo check --locked --manifest-path src-tauri/Cargo.toml --all-targets`
passed through `20fbbf2`. The check used the original manifest and finished
without warnings. An initial rebuild exhausted disk space, so Cargo-generated
artifacts were removed before retrying. The default static-library link and
installer checks remain unverified in this increment.

The A2 archive audit confirmed that a cache lookup streams the full archive
through SHA-256 to detect same-size, same-timestamp replacements. This is
correct but costs one full sequential read on each lookup, including network
roots. Changed archives are hashed again after member listing before their
replacement index is committed. Throughput still needs real network
measurement. Archive-member search now uses the catalog's Unicode-lowercase
SQLite function. The 67-test Windows suite passed with accented and Cyrillic
search regressions. OBJ thumbnail cards now disclose that MTL and texture
sidecars are omitted; the interactive viewer continues to load supported
sidecars. The 46-test Studio service suite passed using its project-local
Python 3.12 virtual environment and a short pytest temporary root. An initial
run under the sandbox's deep default temporary path had four Windows
`os.replace` failures, which did not recur with the short temporary root.

OBJ background thumbnails intentionally render geometry without MTL or texture
sidecars and disclose that limitation. Since sidecars are not thumbnail
inputs, their content is not part of the thumbnail key. Avoid introducing
sidecar cache identity until a material-aware background renderer exists and
can hash precisely the resources it consumes. Next, continue A2 backup/restore
failure injection and format validation, then A3 network/reparse-point
acceptance and A4.

## A2 Unicode search and folder matching

Geometry-reference search and archive-folder comparison now use the registered
Unicode lowercase SQLite function. The folder query preserves path-component
boundaries, so `Étage2` does not match an `Étage` folder. Regression coverage
includes accented Latin and Greek text, case-insensitive path matching, an
unrelated term, and sibling-folder exclusion. The full Windows Rust suite
passed 71 tests on commit `2e97f74` using the original manifest and
`CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0`, and two build jobs. An
initial run could not write the 32 MiB archive fixture because only 8 MB was
free on C:. Removing 1.6 GiB of repository-local Cargo build output allowed a
clean rerun to pass. All-target Clippy passed with the same nine existing
warnings and no new findings. Rust formatting, `git diff --check`, and
all-target `cargo check` passed with low-debug settings. The remaining Unicode
search limitation is full canonical normalization and locale-specific case
folding.

## A2 archive hash throughput diagnostic

Added `scripts/benchmark_archive_hash.py` to compare streaming SHA-256 read
sizes for one or more archive paths. It reports only each basename by default,
checks that metadata and digest remain stable during the run, and does not
write to the measured files. The standard-library test suite passed two tests.

A 33,554,548-byte ZIP fixture stored locally on 2026-12-15 measured median
throughput of 351.25 MiB/s for 64 KiB reads, 317.11 MiB/s for 1 MiB reads, and
318.62 MiB/s for 4 MiB reads over five repeats. The result supports retaining
the current 64 KiB hash buffer for now. It is a Python local-filesystem
diagnostic, not a Rust application benchmark. No network root was available,
so actual UNC performance and blocked-read cancellation remain open. Run the
script against representative local and network archives before setting scan
schedules or changing the content-verification policy.

## A2 scheduled backup staging

Scheduled backup snapshot creation now uses a focused helper with the same
RAII cleanup guard as production. A validation-failure injection test confirms
that a failed staged snapshot is removed. A successful snapshot test confirms
that excluding thumbnails removes generated images and retry records while
preserving catalog settings. A retention regression confirms that expired
snapshots beyond the newest two are removed and unrelated recovery copies are
preserved. The complete Windows Rust library suite passed 74 tests, including
these cases, using the locked manifest and low-debug test profile. Full
disk-full, backup I/O interruption, restore corruption and
installer rollback gates remain open. The first test build attempt was
stopped before exhausting C: when free space reached 103 MB. Cleaning only the
verified Cargo target restored space, and the clean retry passed.

## A1 derived-cache invalidation

Commit `34b5bf2` extends same-size, same-timestamp source-content verification
to remove asset thumbnails and location-specific thumbnail retry failures
when the source hash changes. The regression seeds stale geometry results,
geometry failure state, a generated thumbnail and a thumbnail failure record,
then verifies all four derived caches are cleared after a replacement scan.
The complete 74-test Windows Rust library suite and Rust formatting passed.
All-target Clippy passed with nine existing warnings and no new findings.
The latest all-target `cargo check` predates this scanner change, while Clippy
compiled all targets after it. User-triggered extraction cancellation and
partial-cache cleanup were implemented in the later A2 increment above. Next,
continue A2 format, restore and offline-root acceptance, then A3 network,
reparse-point and storage-failure cases.

## A4 synthetic catalog benchmark repeat

`scripts/benchmark_catalog.py` completed at 10,000, 100,000 and 500,000
synthetic models on Windows x64 with Python 3.12.16, SQLite 3.55.0 and an
Intel Xeon Gold 6248R with six visible logical processors. The 10k run inserted
records in 0.341s into a 2.6 MiB database. Count, first page, last page,
substring and quick-check queries took 0.001s, 0.001s, 0.001s, 0.003s and
0.010s. The 100k run inserted in 4.974s into 24.4 MiB, with query times of
0.007s, 0.001s, 0.006s, 0.026s and 0.099s. The 500k run inserted in 28.653s
into 124.4 MiB, with query times of 0.032s, 0.001s, 0.025s, 0.133s and
0.494s. These synthetic SQLite timings do not cover application startup,
search indexing, rendering, model-file I/O, network shares or memory peaks.
The restricted environment denied CIM access, so RAM size was not captured
for this repeat.

## A2 Unicode print-history search

Print-history filtering now applies the registered Unicode lowercase function
to model names, printer names and notes, matching the behavior of library and
archive-member search. The Rust regression verifies mixed-case accented Latin,
Cyrillic and Greek queries, empty search, and a nonmatching term. The full
Windows Rust suite passed 68 tests with the original manifest and
`CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0`, and two build jobs. The
all-target check and Clippy passed with `CARGO_PROFILE_DEV_DEBUG=0`,
`CARGO_INCREMENTAL=0`, and two build jobs. Clippy reported the same nine
existing warnings. Rust formatting passed. Next, convert the portability
asset lookup to Unicode lowercase and review the remaining geometry search
path, with migration and query regressions where needed. The portability and
geometry lookups were completed and tested in the later sections above.

## A1 retessellation-aware similarity and synthetic precision sample

The anisotropic fixture exposed an A1 false negative. The same box with 2-by-3-
by-5 face subdivisions received only 17.6% edge-histogram overlap. Algorithm 2
adds three normalized eigenvalues from area-weighted surface covariance and
combines 20% edge-histogram overlap with 80% exponential log-ratio moment
similarity. The unevenly subdivided box now stays at or above the UI's 80%
manual-review threshold. The algorithm version bump excludes version-1 cache
records from active candidate and similarity queries so they are reanalyzed.

The local synthetic negative sample compares the 2-by-3-by-4 box reference
with 16 unrelated meshes, including multiple box proportions, two sphere
resolutions, cylinder variants, cone, torus, torus knot, four polyhedra, a
plane, capsule and lathe geometry. No candidate exceeded 80%. The frontend
suite passed 55 tests across 18 files and the Rust suite passed 67 tests. The
in-memory fingerprint path processed synthetic 120,000 and 480,000 triangle
boxes in 236 ms and 912 ms on Node 26.15.0. Those timings omit source reads,
model parsing and worker transfer. Neither the local shapes nor the six
unrelated Windows CI fixtures estimate library-wide precision. Similarity
remains review-only.

The production frontend build and static IPC/CSP checks passed. Vite reported
existing OpenCascade Node `path`/`crypto` externalization warnings and chunks
larger than 500 kB. Next, measure precision against a representative licensed
geometry corpus and continue A2 sidecar and A3 network/reparse-point
acceptance, then proceed through A4.

## Local checkpoint selection

The service health response now lists installed ComfyUI checkpoint filenames.
AI Studio can select a checkpoint for text generation, image-to-image,
inpainting and text-to-3D. API and queue validation restrict selections to
filenames reported by the configured local ComfyUI service, and the worker
rechecks the selected model before execution. Licenses remain the user's
responsibility and inference remains unverified.

The frontend build, 54 Vitest tests, IPC/CSP checks, 46 service tests and the
disk-bounded 63-test Windows rlib suite passed. Default static-library linking
and installer validation remain blocked by workspace disk capacity. The
original Cargo manifest was restored byte for byte after the Windows tests.
Continue Stage A before adding Stage B scope. The next core task is to audit and
test remaining A2 archive/network and sidecar behavior, then finish A1/A3
acceptance and execute the feasible A4 release gates. Model inference, network
throughput and installers remain explicitly unverified.

## Seeded image-to-image transformation

Image Studio now exposes local text-guided image transformation with bounded
denoise strength, seed and step count. A fixed ComfyUI VAE-encode and sampling
graph produces a new PNG while preserving the uploaded source. The selected
checkpoint is recorded. Synthetic server tests verify request validation,
graph wiring and source immutability. Real checkpoint inference is not verified.

The frontend build and 54 Vitest tests passed. Static CSP and IPC checks passed.
All 46 Studio service tests passed. The disk-bounded rlib-only Windows Cargo
suite passed 63 tests. Default static-library linking and installer validation
remain open. The selected filename is revalidated against the local checkpoint
list for each queued image generation job.

## Local masked image editing

Image Studio now accepts a source image, a same-size mask, and a prompt for
local ComfyUI inpainting. The adapter uploads normalized copies, restricts
processing to a fixed core-node graph and composites output over the original
so unmasked pixels remain unchanged. Synthetic-server tests cover protocol,
dimensions, mask wiring and compositing. ComfyUI retains its uploaded inputs.
Real generation remains unverified.

Validation completed with a successful frontend build, 54 Vitest tests, static
IPC/CSP checks and 45 service tests. The rlib-only Windows Cargo suite passed
63 tests with bounded concurrency. The manifest was restored exactly after
testing. Default Windows static-library linking remains blocked by workspace
disk capacity. Stage A release gates are still open.

## Text-to-3D through a local image

The ComfyUI text-to-image provider is committed as `30418f5`. The next
increment chains it with TripoSR in a single bounded job, records the checkpoint
and intermediate image checksum, and exposes GLB and intermediate PNG export.
Both providers must be available. Protocol tests use synthetic providers.
Real inference and hardware performance remain unverified.

The frontend build, 54 Vitest tests, IPC checks and 44 service tests passed.
The default Windows Cargo test build exhausted disk space while creating the
static library. With a temporary rlib-only crate configuration, 63 Rust tests
passed. The original manifest was restored byte for byte. Default packaging
and installer validation remain open. The next milestone was local image
inpainting through a bounded, opt-in ComfyUI workflow.

## Local text-to-image provider

The Studio service now supports an opt-in local ComfyUI checkpoint through a
fixed built-in graph. AI Studio records prompts, settings and checkpoint and
exports a checksum-verified PNG. The provider rejects arbitrary graphs and
unexpected output paths. Real inference and hardware performance remain unverified.

The frontend build, 54 Vitest tests, IPC checks, Rust formatting and 62 Windows
Cargo tests passed. All 43 service tests passed after removing generated Cargo
artifacts to resolve a disk I/O failure on the first run. Synthetic HTTP tests
cover the provider protocol. Next connect generated images to the optional
image-to-3D engine with explicit provenance and bounded processing.

## Connected-component segmentation

Versioned workflow recipes are committed as `7c3fa75`. Model Workshop now
exports edge-connected binary STL parts in a ZIP with bounds and checksums.
The source triangle records are preserved. The operation supports up to
50,000 triangles and 128 parts. Semantic segmentation remains open.

The frontend build, 54 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 41 service tests passed. Next evaluate a local ComfyUI
text-to-image provider with a fixed, bounded workflow and explicit opt-in.

## Saved workflow recipes

Image upscaling is committed as `26b6069`. Automation Studio can save
validated custom workflows, append immutable versions, load earlier versions
and exchange portable JSON documents. The service persists up to 100 recipes
and 32 versions per recipe.

The frontend build, 54 Vitest tests, IPC checks, Rust formatting and 62
Windows Cargo tests passed with bounded build and test concurrency. All 40
service tests passed, including recipe persistence and version validation.
Next implement connected-component segmentation for binary STL models.

## Bounded image upscaling

The optional rembg provider is committed as `5db00eb`. Image Studio now
supports 2× and 4× Lanczos upscaling with alpha preservation and output limits.
Learned upscaling remains open.

The frontend build, 53 Vitest tests, IPC checks, Rust formatting and 39
service tests passed. The first Windows Cargo run had one disk-full failure
during migration testing. The complete rerun with `--test-threads=2` passed
all 62 tests. Next add persistent, versioned user workflow recipes.

## Optional semantic background removal

Recessed lettering is committed as `756d443`. Image Studio now offers an
opt-in local rembg U²-Net CPU provider. The subprocess verifies a configured
model SHA-256 and returns a new PNG with preserved alpha. The service never
downloads model weights. Setup is documented in [studio-service.md](studio-service.md).

The frontend build, 53 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 38 service tests passed. Provider protocol and local model
validation use synthetic fixtures. The locked rembg environment installed,
its U²-Net session imported with CPU ONNX Runtime, and dependency checks
passed. The temporary environment was removed to restore build space. The
locked dependency audit found no known vulnerabilities. Real inference
remains unverified because no model weights were provisioned.

Next implement a bounded image upscaling operation and test its dimensions,
alpha preservation and output limits.

## Recessed nameplates

The searchable preset gallery is committed as `b2f8834`. X03 now supports
recessed lettering with a specified material thickness beneath the text.
The regression checks the inverted height field. Font selection and physical
print acceptance remain open.

The frontend build, 53 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 36 service tests passed. Next integrate an opt-in, locally
provisioned semantic background-removal provider.

## Executable print gallery

Recurring workflows are committed as `77f2872`. Printing Studio now lists
seven versioned presets with parameter schemas, search and favorites. Opening
a preset selects its editor without starting processing. The gallery covers
the currently implemented portions of P11, P31, X02, X03, X10, X14 and X15.

The frontend build, 53 Vitest tests, IPC checks and 35 service tests passed.
Rust source was unchanged from the preceding 62-test Windows run. Next add
recessed nameplate lettering and verify its closed geometry.

## Recurring workflows

The decorative insert is committed as `53205bb`. Automation Studio can
create, pause, resume and delete recurring custom workflows. The service
persists schedules and job history, coalesces missed intervals and prevents
overlap. Scheduled exports retain the source association. Schedules run only
while the service is active.

The frontend build, 52 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 34 service tests passed. Next expose executable print recipes
in a searchable gallery with clear capability limits.

## Decorative insert

The spacer is committed as `7a43656`. X15 creates a rectangular insert from
opening dimensions with per-side clearance and diamond or ribbed relief.
STL and 3MF outputs include the intended fit dimensions. Physical fit remains
unverified.

The frontend build, 52 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 32 service tests passed. Next add durable, bounded recurring
workflow schedules that run only while the Studio service is active.

## Dimension-driven spacer

The offset-hole keychain is committed as `88639a8`. X10 now supports a
cylindrical spacer with nominal bore, diametral clearance and minimum wall
validation. STL and 3MF are available. The result reports intended bore and
wall dimensions. STEP, sketch input and physical fit checks remain open.

The frontend build, 52 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 31 service tests passed. Next implement a dimensioned
decorative insert with clearance and a reproducible surface pattern.

## Offset-hole keychain

Single-material 3MF export is committed as `1efbd6e`. X02 now creates a
dimensioned rectangular keychain blank with an offset attachment hole and
minimum edge clearance in STL or 3MF. Text and logo integration and physical
strength testing remain open. The keychain regression checks closed topology,
dimensions, both formats and invalid clearances.

The frontend build, 52 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 30 service tests passed.

Next implement a dimension-driven cylindrical replacement spacer with bore
clearance and explicit dimensional validation.

## Single-material 3MF export

Branch `codex/meshory-development` builds on `4054099`. Printing Studio
can export primitives, SVG extrusions, cutters and image relief as STL or
single-material 3MF. Conversion checks closed, consistently wound edges and
rejects duplicate or non-finite faces. Multimaterial recipes retain their
existing 3MF assembly output. Slicer and physical print acceptance remain open.

The frontend build, 52 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 29 service tests passed. Next implement a dimensioned
keychain with an offset attachment hole and validate its mesh.

## Lithophane and cookie cutter presets

The nameplate is committed as `aedb6fe`. The P11 preset creates an inverted
image height field. P31 creates a hollow tapered cutter from a strictly convex
SVG outline. Both retain their input checksum and settings and export STL.
Physical printing, lighting, food-contact suitability and slicer acceptance
remain open. Concave cutter outlines are currently rejected.

The frontend build, 52 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 27 service tests passed. Next implement single-material 3MF
export for generated print templates.

## Embossed nameplate

The optional local MCP bridge is committed as `79a43d9`. Printing Studio now
creates X03 nameplates from text and dimensions using a bounded height field
and Pillow's bundled Aileron font. The STL is closed and retains the recipe.
Font selection, recessed lettering and 3MF remain open.

The frontend build, 52 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 25 service tests passed. The nameplate test checks topology and
dimensions. Next add the lithophane preset and more print templates.

## Local MCP integration

SVG extrusion is committed as `e1b08ed`. The optional MCP bridge uses the
official SDK, a separate bearer token and a fixed loopback Studio API endpoint.
It exposes health, job status and confirmed STL inspection. The bridge rejects
untrusted origins and hosts. Local setup and REST routes are documented in
[studio-mcp.md](studio-mcp.md) and [studio-api.md](studio-api.md).

The service suite passed 24 tests with the MCP extra, including protocol,
authentication and a temporary loopback service test. The locked dependency
audit found no known vulnerabilities. Independent client setup remains unverified.
Next extend executable print templates.

## Restricted SVG extrusion

Texture preparation is committed as `75e2133`. Printing Studio can extrude a
single simple SVG polygon or straight-line closed path to STL. The parser rejects
unsupported commands, transforms, declarations and self-intersections. Complex
artwork, holes and connected stencil generation remain open.

The frontend build, 52 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 21 service tests passed. Next implement the optional authenticated
MCP integration and expand executable print templates.

## Texture preparation

Conditional workflows are committed as `331f671`. Image Studio now exports a
ZIP with square color, OpenGL normal and roughness maps plus a derivation
manifest. Opposing color borders are blended for tiling. Roughness is a
luminance-based estimate. UV unwrapping and painting remain open.

The frontend build, 52 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 20 service tests passed. Texture tests cover matching borders,
map dimensions and repeatable output. Next implement bounded SVG extrusion.

## Conditional mesh workflows

Batch submission is committed as `6b09d3c`. Workflow nodes can now run based on
triangle or degenerate-triangle counts from an earlier analysis. Skipped
transforms pass their input through, and skipped analyses provide no measurement.
The visual editor protects nodes referenced by conditions.

The frontend build, 52 Vitest tests, IPC checks and 19 service tests passed.
Native code is unchanged from the preceding 62-test Windows Cargo run.
Next implement texture preparation and PBR map export.

## Batch workflow submission

The visual editor is committed as `7343627`. Custom workflows can run against
up to 32 selected STL assets. The service validates the batch before enqueueing
and retains its identifier on retries. The Processing Center supports pagination.
Individual jobs remain independently cancellable.

The frontend build, 51 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 18 service tests passed. One service test initially had a
misplaced assertion and passed after correction. Next add conditional workflow
execution using prior analysis results.

## Visual workflow editing

The phone stand template is committed as `9625f0a`. Automation Studio now
edits mesh workflows as connected nodes with typed inputs, branching, parameter
controls and safe reconnection on removal. JSON editing remains available.
Conditional execution and batch submission remain open.

The frontend build, 51 Vitest tests and IPC checks passed. The native and
service code is unchanged from the preceding validated increment.
Next add batch submission and persistent grouping.

Branch `codex/meshory-development` continues from the existing local history.
The outgoing inventory and publication review blocker are recorded in
[Synchronization review](SYNC-REVIEW.md). No remote write was attempted.

## Dimensioned phone stand

The image-processing increment is committed as `807b797`. Printing Studio now
includes the X14 phone stand profile with slot, wall, base, lip and tilt inputs.
The service validates profile fit and exports a closed STL. Physical stability,
device fit and 3MF output remain unverified.

The frontend build, 49 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 17 service tests passed. Next add a visual workflow editor.

## Image Studio and relief

The synchronization review is committed as `ef11a83`. Image Studio now offers
bounded PNG/JPEG resizing, color adjustment, solid-color keying and closed STL
height fields. Results retain source checksums and settings. Relief ignores
alpha and requires print inspection. Semantic removal and generation remain open.

The frontend build, 49 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 16 service tests passed. The locked Python dependency audit
reported no known vulnerabilities. The service tests emitted a Starlette warning.
Next implement texture preparation and expand executable templates.

## Bounded mesh reduction

The two-material 3MF increment is committed as `9ceae65`. Model Workshop now
offers vertex clustering with a configurable cell size. It drops collapsed,
duplicate and inverted faces, reports the number removed and rejects empty
results. This operation can change topology and requires inspection.

The frontend build, 49 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 15 service tests passed. Slicer and WebView checks remain open.
Next implement image-derived relief geometry and expand the executable catalog.

## Two-material print assemblies

The mesh editing increment is committed as `88b7db9`. Printing Studio can now
export a plate or disc as a two-solid 3MF assembly with separate base materials.
Tests check package structure, closed oriented edges, layer heights and invalid
parameters. Slicer import and physical filament assignment remain unverified.

The frontend build, 49 Vitest tests, IPC checks and 14 service tests passed.
The first Rust build exposed an ownership error in recipe submission. It was
corrected, and 62 Windows Cargo tests and Rust formatting passed. Next implement bounded
mesh reduction and extend the executable print workflows.

## Mesh editing and printable primitives

The workflow and generation increment is committed as `e372250` on
`codex/meshory-development`. The next increment adds bounded binary STL
smoothing, triangular hole repair, and dimension-driven closed plates and discs
with optional through holes. Studio jobs retain the source recipe and settings.
Smoothing rejects inverted triangles and pins boundary and nonmanifold edges.
Larger holes, general repair, thickness and slicer validation remain open.

The frontend build, 49 Vitest tests, IPC checks, Rust formatting, 62 Windows
Cargo tests and 13 service tests passed. The service test runner emitted a
Starlette deprecation warning. Desktop interaction remains unverified.
Next implement bounded mesh reduction and printable material geometry.

## Studio workflows, generation adapter and print checks

The catalog provenance increment is committed as `f07786e`. Automation Studio
now runs three versioned STL recipes or a validated JSON workflow with up to
16 typed steps. Search and favorites are available. The service retains
intermediate artifact checksums and job history.

An opt-in TripoSR subprocess adapter and desktop image submission are present.
Its protocol was tested with a synthetic subprocess. No NVIDIA utility or
provisioned model environment is available here. Real inference, GPU memory,
quality and T4 performance remain unverified. The service also checks STL edge
topology and dimensions up to 100,000 triangles. Wall thickness and intersection
checks remain open.

The frontend build, 49 Vitest cases, IPC checks, 62 Windows Cargo tests,
Rust formatting and 11 service tests passed. The PowerShell launcher test and
Git shell syntax check passed. Linux runtime execution remains unverified.
Next implement mesh editing and print geometry tools, then expand the
executable template catalog.

## Studio catalog provenance

The desktop connection is committed as `098e82b`. Schema 25 records Studio
runs and derived assets. A transformed STL can be saved and imported into an
enabled library source with explicit destination selection. Model details show
source and derived relationships and recorded settings. The original remains
unchanged. A failed catalog registration leaves the saved file for scanning.

Windows Cargo tests passed 62 cases including source scope, checksum linkage,
collision protection and the full migration matrix through schema 25.
Formatting, frontend build, 49 Vitest tests and IPC checks passed. WebView
interaction remains unverified. The next increment is the versioned workflow
runner and its desktop template gallery.

## Experimental desktop Studio workspace

The isolated service is committed as `eebf1d9`. Its seven tests passed after
updating FastAPI and pytest to resolve the advisories identified by pip-audit.
The final audit reported no known vulnerabilities.

The opt-in workspace connects to the fixed local service endpoint, searches
indexed STL files, submits reviewed copies and displays job status and events.
It supports cancellation, retry, resume and checksum-verified export to a new
file. Printing reuses the existing workspace. Tokens remain in memory. The
frontend build and 49 Vitest tests passed, along with 170 literal IPC payload
checks. Windows Cargo tests passed 61 cases and Rust formatting passed.
Desktop WebView interaction remains a manual acceptance gate.

Next add catalog import with durable source and derived relationships, then
implement executable versioned workflows. Generation providers remain unavailable.

## Isolated Studio service

The format and validation increment is committed as `c5d4143` on
`codex/meshory-development`. Stage A remains a provisional implementation
candidate with installer, hardware, real network and WebView acceptance open.
No production release or remote write was performed.

The isolated `studio-service` now provides an authenticated versioned FastAPI
API, a durable single-CPU job queue, cancellation, retry and restart recovery,
checksummed artifacts and binary STL analysis/transforms. It has no GPU or
generation adapter and is not connected to the desktop UI. See
[service setup and limits](studio-service.md). A checksum-verified uv release
and managed Python 3.12.16 were installed in the ignored project validation
directory without changing system tools. The service uses `uv.lock`.

Next implement the opt-in desktop connection and job review, followed by
source/derived catalog relationships and the remaining Studio capabilities.

## Latest Windows verification

On `codex/meshory-development`, the current format and validation increment
passed `npm run build`, `npm test` (47 tests), `npm run check:ipc` (163
literal payloads, seven dynamic calls for manual review), `npm run test:cad`
(STEP and IGES), `cargo fmt --manifest-path src-tauri/Cargo.toml --check`
and `cargo test --manifest-path src-tauri/Cargo.toml --locked` (59 tests).
The Rust checks used the Visual Studio developer environment and disabled
debug symbols and incremental compilation to conserve disk space. Vite
reported existing CAD externalization and chunk-size warnings. Browser GPU
and Windows WebView rendering remain unverified.

The next task is isolated Studio backend development with a project-local
Python runtime. The Windows Store Python aliases do not provide an installed
interpreter in this execution environment. The existing catalog remains usable
without Python. Stage A release acceptance remains provisional.

## Windows validation and archive content identity

- Branch `codex/meshory-development`, starting commit `e57bdc304a0c4ca15bfa4340e98cba3443203703`.
  Archive and Windows validation increment `31289cb97efe799d3fa39baca1b0f68bf7c515ee`.
- The installed Node 26.15.0, npm 11.21.3, Rust and Cargo 1.100.1 work in
  Windows PowerShell. Initialize the Visual Studio 2022 developer environment
  for MSVC builds. No system tools were installed.
- The repository lacked tracked lockfiles and the Windows icon. Generated
  project lockfiles and the icon using the repository script. Corrected a
  duplicate restore command that prevented Rust compilation. Applied Rust
  formatting across the existing source.
- Initial debug test compilation exhausted the system drive. Cleaned the
  verified project Cargo target directory and rebuilt with
  `CARGO_PROFILE_DEV_DEBUG=0`, `CARGO_PROFILE_TEST_DEBUG=0` and
  `CARGO_INCREMENTAL=0`. This reduced build output sufficiently.
- A clean `npm ci --no-audit --no-fund`, `npm run build` and `npm test`
  passed with 38 tests. `npm audit --audit-level=high` reported zero
  vulnerabilities. Vite reported externalized Node modules in the CAD
  dependency and a large chunk warning.
- Migration 23 binds archive indexes and member hashes to streamed source
  SHA-256. Source changes invalidate member and thumbnail caches. Archive
  reads verify the indexed content before returning it. See
  [archive cache verification](archive-cache.md) for performance tradeoffs.
- Windows Cargo tests passed 40 cases after correcting the simulated v18
  upgrade fixture. This includes same-size and same-timestamp replacements,
  unavailable sources, interrupted publication, stale geometry caches and a
  32 MiB archive reuse test.
- `cargo check --locked`, `cargo test --locked`, `cargo fmt --check` and
  `cargo clippy --locked --all-targets` completed. Clippy reported seven
  warnings. An unsigned debug Windows build generated both NSIS and MSI
  installers under `src-tauri/target/debug/bundle`. These omit bundled
  7-Zip and do not establish release readiness.
- Debug installer SHA-256 values were
  `73FEF71F26006B8B0C91E531C579E8D05ED26FBB00C1C3785059AB85C8781EB7`
  for EXE and `8B5148D9A2B89C74E9920709030E2F3F38F9ABEDA1AD1CEE10B0C6C50CC77BD3`
  for MSI. Installation and upgrades remain untested.
- A3 now has persisted copy reviews, configurable naming and folder rules,
  explicit approval, cancellation, verified copy, interruption review and
  individually approved undo. See [file organization](file-organization.md).
  Windows validation passed 45 Cargo tests, 38 Vitest tests, frontend build,
  Cargo check and Rust formatting. Copy tests cover collisions, changed
  sources, interrupted outputs, undo safeguards and destination rules.
- The A3 increment was committed as
  `56a338c3e3a3ea3bbf24830defa0be3137ea8ae4`.
- Full installer packaging requires the 7-Zip redistribution files used by
  `scripts/Build-Windows.ps1`. They were absent from the standard location.
- The A4 follow-up passed 50 Cargo tests, formatting, Clippy with seven
  warnings, and the static IPC/CSP check. The DOM-backed 3MF loader test
  passed alongside 38 other Vitest tests. The frontend build passed.
- Project-local cargo-audit 0.23.0 reported six advisory warnings and no
  vulnerabilities. Only the direct chrono maintenance warning applies to
  the Windows dependency tree. See [validation](validation-plan.md) for
  the advisory IDs and remaining review.
- Publication remains subject to review of the previously denied implementation
  audit upload. No remote write has been retried.
- The A2 interactive OBJ preview now reads bounded local MTL and texture
  companions through the native path validator. Windows tests passed 51 Cargo
  and 42 Vitest cases, frontend build and Rust formatting. Background
  thumbnail sidecars and real WebView2 texture rendering remain open.
  See [model sidecars](model-sidecars.md).
- Library text search now uses Unicode lowercase matching for names, paths,
  notes, descriptions and tags. The SQLite function is registered on catalog
  open. Windows regression coverage includes accented, Cyrillic, Greek and
  CJK text. Locale-specific case folding and normalization remain separate
  enhancements.
- Scans support cooperative pause, resume and cancellation at directory and
  file boundaries. An interrupted scan can be restarted from the library.
  Windows tests cover pause/cancel and rejection of a disposable junction.
- GLB previews now inspect their JSON chunk and load bounded local external
  resources. A synthetic GLB fixture exercises the actual Three.js loader.
- The Windows suite passed 57 tests including every schema upgrade from
  version 1 through 24, injected storage failures and copy recovery.
  Static IPC validation checks 162 literal payloads, with seven dynamic
  calls requiring manual review. STEP and IGES OpenCascade smoke tests passed.
- The glTF viewer now configures the bundled Basis transcoder when the
  KHR_texture_basisu extension is present. GPU and WebView2 validation
  remains open.
- FBX preview discovers bounded local texture references in ASCII and
  binary files. Reference-discovery fixtures cover both binary node
  widths and embedded content. WebView2 rendering remains unverified.
- Copy tests inject storage, permission and network failures. Semantic
  index tests check metadata fingerprint changes and local embedding
  response validation.

### Next implementation

Validate A3 on real network shares and with Windows permission and disk-full
failures. Continue format and runtime validation, including actual WebView
and installer upgrade checks.
Stage B remains provisional until the Stage A implementation gates are met.

Updated: 2026-12-14 (America/Chicago)

## Repository state

- Upstream `main` verified via `git ls-remote`: `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`.
- Starting branch was clean `main` at the same commit; application version is 1.2.0 in package, Cargo and Tauri metadata.
- Development branch: `codex/meshory-development`, based directly on that upstream commit.
- Latest implementation commit is `0bd11b4` (`fix: clean partial archive outputs`), following archive snapshot validation `1065a8e`, exact-hash cancellation `bcf0303`, exact-path hash checks `6fb7ea2`, source-identity failure cache `cf15f95`, earlier source-hash test `bcbe7ec662a59299588d546d901ec6e746543a1a`, helper `15b7b18`, subdivision coverage `36c7bb065cedd98862d057365aa373ea1c00f145`, A1 source-content cache fix `028c6282fd1d8a1c9e5793d12d8aecfe143bf2bd`, A3 planner `c673bd1ce0da7b27321fff8e6148a98a7da07fc6`, backup/restore staging cleanup `bb6457d`, archive inspection safeguard `b7b1317`, and bounded 3MF implementation/test commits `d23eea6` and `ebef7cb`. The preceding geometry cache regression is `8b8a853`; the candidate workflow fix is `783b862a6e399cdb42967232915bec990877500c`, and the A1 worker/cache implementation is `7e876b5c1cbae68958e7c6e4b640a73de7a97e68`. The branch is `codex/meshory-development`, based on `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. Local additions after `beb21ca` and the candidate workflow change have not run in CI. The remote branch and draft PR were last observed at `beb21ca0ded1e99951225e97080851b2c167c492`. An attempted GitHub blob write for the implementation audit was blocked by automated review. No further remote write was attempted; local commits remain intact.
- No user changes were present when the original audit began. The current follow-up includes geometry worker and versioned-cache code changes; exact verification remains open.

## Stage and milestone

Stage A, A1 geometry identity regression coverage and the initial A3 read-only planning slice. A0 audit documentation is committed. The source has broad phase 1–10 and v1.1/v1.2 implementations, but source presence is not verification. A1 and A2 still have implementation/acceptance gaps; A3 has no copy execution, persistent plan, or operation journal yet. A4/A5 gates remain open. Meshory B1–B16 is absent; B0 public research and row-by-row tool/template inventories have been documented as a baseline.

## Work completed in this session

- Read root `AGENTS.md` and the supplied request in full. No nested AGENTS.md file was found.
- Confirmed the current upstream default branch hash with the remote; created a dedicated branch from it.
- Audited package/Cargo/Tauri versions, source tree, migration list, test locations, current CI workflows, validation plan and v1.2 release notes.
- Recovered the exact ten v1.2 milestone titles and commit IDs from upstream history and mapped each to current source, CI evidence and remaining acceptance in `docs/IMPLEMENTATION-AUDIT.md`.
- Reconciled original phases 1–10 to their historical commit subjects, current modules and remaining acceptance; added a separate v1.1/v1.8/v1.9 status summary to the implementation audit. A0 remains partial pending full v1.x test/release evidence.
- Expanded A1 negative-case measurement to compare a box reference against six known nonidentical primitive fixtures at the UI's 80% threshold. Windows CI observed 0/6 candidates; treat this as a small fixture sample, not a library-wide rate.
- Expanded the cross-format geometry equality fixture from STL/OFF to OBJ and PLY as well; this additional parser coverage is awaiting CI before its result is counted.
- Added review-only 3MF geometry indexing across Rust candidate/progress/byte access and the analysis worker. The worker preflights required package parts, ZIP metadata, 128 MiB expanded data, and 4,096 entries; archive structure/size/count fixtures and Rust candidate-query coverage are pending execution. Parser equivalence remains a browser/WebView gate.
- Re-attempted `npm test`, `npm run build`, `cargo test --manifest-path src-tauri/Cargo.toml`, and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` after the 3MF increment. Each stopped before execution because `npm` or `cargo` is not recognized; `git diff --check` passed.
- `pnpm` is present, but `pnpm install --offline --lockfile=false` stopped before installation with EPERM while registering the workspace via a symlink under its default store outside the writable roots. No dependencies, lockfile, or node_modules were created; the blocked path was not retried through another store.
- Found that geometry cancellation only set a flag, leaving an active worker running until completion or its 60-second deadline. Added a worker lifecycle helper that terminates immediately on cancellation, worker errors, unreadable messages, or deadline; added focused cancellation/deadline tests. These changes are unverified because npm and package dependencies are unavailable locally.
- Found `geometryAlgorithm` was declared in TypeScript but unused: Rust persisted and queried a hardcoded algorithm 1. Added algorithm identity to the worker result, require Rust to accept only its active algorithm constant, and use that constant across candidate, match, reference, similarity, progress and failure queries. This makes a deliberate algorithm-version bump trigger reindexing; the code is unverified.
- A1 source-content cache increment committed as `028c6282fd1d8a1c9e5793d12d8aecfe143bf2bd`: migration 022 records source-content SHA-256 for geometry successes/failures and clears old metadata-only results. The worker hashes the exact bytes it parses; Rust verifies that hash before saving success/failure. Source scans rehash cached geometry and geometry-eligible exact-hash entries (at most 64 MiB), replacing stale exact hashes and clearing stale geometry results when bytes changed even if size and modification time are unchanged. Added migration, cache-version, worker error-hash, and same-metadata replacement regression tests. None of these tests have run in CI; scan-time hashing cost and Windows runtime behavior remain to verify.
- Added uniform-subdivision fixture levels 2, 4, and 8 in `36c7bb065cedd98862d057365aa373ea1c00f145`, checking that exact triangle signatures change while approximate edge distributions remain similar. This frontend test is pending because npm is unavailable locally.
- Extracted worker source hashing into `GeometrySourceHash.ts` and added Vitest known-answer and same-length-content tests. Direct Node WebCrypto command `node -e "crypto.subtle.digest('SHA-256',new TextEncoder().encode('abc')).then(d=>console.log(Array.from(new Uint8Array(d),v=>v.toString(16).padStart(2,'0')).join('')))"` returned `ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad`; the new Vitest cases remain unrun because npm is unavailable.
- Committed the source-hash helper and known-answer test as `15b7b18` and `bcbe7ec662a59299588d546d901ec6e746543a1a`, respectively. The direct Node check above is the only executed verification for this pair; Vitest remains open.
- A1 follow-up committed as `cf15f95` tightens geometry failure caching: only a valid lowercase SHA-256 for a bounded supported source can be persisted, Rust rechecks the current file and catalog path/source before insert, and frontend errors without a verified content hash remain uncached and retryable. Rust and frontend regression tests were added; `npm test` and `cargo test --manifest-path src-tauri/Cargo.toml` could not start because those executables are unavailable. Node's built-in SQLite smoke checks executed all 22 migrations and the failure-insert SQL shape. Node 24's experimental TypeScript transform directly exercised four source-hash validator cases; these checks do not replace the Rust/frontend suites.
- Exact hashing safety increment committed as `6fb7ea2`: scanner and exact-duplicate hashing now validate the indexed path as a regular file before and after hashing, rejecting symbolic links and Windows reparse points. `git diff --check` passed. Cargo tests and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` were attempted and stopped before execution because Cargo is unavailable; verify this change in Windows CI.
- Exact hashing cancellation committed as `bcf0303`: the shared SHA-256 reader checks the duplicate-hash cancellation flag between 64 KiB reads, and cancellation marks the report cancelled instead of recording a failed file. A focused Rust cancellation test was added. `git diff --check` passed; `cargo test` and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` could not start because Cargo is unavailable.
- A2 archive snapshot checks committed as `1065a8e`: ZIP/external archive extraction and archive-preview reads now verify the indexed size/timestamp before opening, confirm the opened regular file, and recheck the path after reading. Failed ZIP extraction removes its partial cache file. `git diff --check` passed; Rust tests and formatting were attempted but Cargo is unavailable. Verify changed-archive, symlink/reparse, and interrupted extraction behavior in Windows CI.
- A2 archive cleanup committed as `0bd11b4`: archive extraction, extracted-model export, and external archive output use the existing RAII cleanup guard so partially written files are removed on errors or unwinding. Rust tests and formatting could not start because Cargo is unavailable; `git diff --check` passed. Exercise interrupted writes and recovery in Windows CI.
- Added a Rust regression fixture around the shared candidate query to verify both size-change invalidation and that a previous algorithm's fingerprints and failed-analysis records no longer block work after a version bump. This case is unverified because Cargo is unavailable.
- Added bounded 3MF geometry candidate indexing to Rust candidate/progress/byte access and the analysis worker. Before ThreeMFLoader expands a package, the worker checks required model/relationship entries, a maximum of 4,096 entries, and 128 MiB total declared expanded size. Archive structure/size/count fixtures and a Rust candidate-query fixture were added across commits `d23eea6` and `ebef7cb`; none have run. ThreeMFLoader geometry equivalence still requires browser/WebView testing because Node 24 has no global `DOMParser` and the repo does not include a DOM test runtime.
- Static review of [Three.js r170 `3MFLoader`](https://github.com/mrdoob/three.js/blob/r170/examples/jsm/loaders/3MFLoader.js) showed that valid fixtures must include `_rels/.rels`; the synthetic 3MF test archive now includes package relationship and content-type entries. This is a fixture correction, not test evidence.
- Archive safety review found that ZIP inspection opened indexed paths without the regular-file/reparse check used by extraction and did not compare current metadata with the catalog. Added regular-path checks plus catalog size/timestamp checks before opening and after listing; added a focused snapshot-mismatch Rust fixture. Pending Cargo verification.
- A2 archive inspection safety increment committed locally as `b7b1317`; `cargo test --manifest-path src-tauri/Cargo.toml` and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` were retried afterward and still could not start because Cargo is not installed/on PATH.
- Added a shared RAII cleanup guard and used it for scheduled-backup `.partial` databases and restore staging databases so failed writes/validation/rename no longer strand the temp path. A focused guard test covers removal on scope exit; end-to-end backup failure injection and Cargo verification are still pending.
- Committed A3 preview slice `c673bd1ce0da7b27321fff8e6148a98a7da07fc6`: a selected-model UI and read-only Rust plan command support flat destinations or grouping under an existing Model Set, verify indexed source metadata and destination path safety, sanitize Windows filename components (including reserved names and bounded UTF-16 length), and report existing or in-plan collisions. It performs no folder creation, copying, overwriting, or deletion. Three Rust unit tests were added but not run; the implementation has not run in frontend/Rust CI. Persisted plans, explicit copy approval, verified transfer, journal, recovery and undo remain outstanding.
- `pnpm test` and `pnpm run build` stopped before running scripts because pnpm attempted project registration under its default store and the sandbox denied the symlink operation with EPERM. No dependencies or lockfile were installed; no alternate store was tried. `cargo test --manifest-path src-tauri/Cargo.toml` and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` also could not start because Cargo is unavailable. `git diff --check` passed.
- After the A1 content-hash increment, `npm test`, `npm run build`, `cargo test --manifest-path src-tauri/Cargo.toml`, and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` again stopped before executing tests because npm and Cargo are unavailable. `git diff --check` passed. No test result is claimed for the new migration, source-hash, or same-size/same-timestamp cases.
- After the staging cleanup change, `cargo test --manifest-path src-tauri/Cargo.toml` and `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` again stopped before execution because Cargo is unavailable; `git diff --check` passed.
- Reviewed the implementation audit and development docs for credentials, tokens, private infrastructure addresses, personal data and local file paths before any proposed upload. The audit contains project source/evidence and public CI links. Removed local workstation path and push-auth troubleshooting from the progress record. No further upload was attempted after automated review blocked the audit blob write.
- Read the remaining AI Studio, template, deployment and release docs and checked the release workflow/source. GitHub's releases endpoint and local tags are empty. Corrected the stale stable-release version statement and changed candidate dispatch validation from hardcoded `v1.0.0-rc.N` to a unique `v{package-version}-rc.N` tag gate. This separate workflow increment has not run.
- Recorded baseline attempts and blockers below.
- Committed the required roadmap, feature inventory, implementation audit, release checklist, AI Studio requirements/architecture, and reference template catalog in `fb569ba`.
- Recorded 77 individually listed public reference templates (35/32/5/5) and the 15 extra required templates. The source page's earlier navigation CTA says 73 while its detailed listing totals 77; the discrepancy is recorded rather than silently resolved. Added a per-tool matrix for 60 named reference workflows; the site advertises 100+ image tools but does not publicly enumerate all of them.
- A1 source increment `fcf93a8` added geometry fixtures for reflected signatures, uniformly subdivided boxes, degenerate-only geometry, unrelated sphere/box geometry, equivalent STL/OFF triangles, a real file-hash byte-change check, and a negative aspect-ratio candidate constrained below the default 80% overlap threshold. UI wording separates approximate candidates from exact SHA-256 duplicates.
- Draft PR [#1](https://github.com/kurtchief/Model-Vault/pull/1) remains open for validation. Latest Windows validation run `49325456422` succeeded on `beb21ca0ded1e99951225e97080851b2c167c492`: frontend install/build and 28 Vitest tests passed; Windows `cargo test` passed (26 tests). Dependency audit run `49325456374` passed its configured exit gate and traced the six Rust advisory paths; the audit warnings remain open. These checks predate local commits `bb99cd6` and `7e876b5`.

## CI verification update

| Workflow / exact command | Result on PR head `beb21ca0ded1e99951225e97080851b2c167c492` |
|---|---|
| Windows validation #77 / `npm install --no-audit --no-fund` | Passed on `windows-latest` with Node 22. |
| Windows validation #77 / `npm run build` | Passed. |
| Windows validation #77 / `npm test` | Passed: 28 tests across 8 files, including 9 geometry fingerprint tests. The six known negative fixtures yielded 0 candidates at 80%. |
| Windows validation #77 / `cargo test --manifest-path src-tauri/Cargo.toml` | Passed: 26 tests; 0 failed. |
| Dependency audit #72 / `npm audit --audit-level=high` | Passed at the configured high-severity threshold. |
| Dependency audit #72 / advisory dependency tree traces + `cargo audit --file src-tauri/Cargo.lock` | Tree traces and audit command passed; audit reports six warnings. `chrono` is direct; Linux GTK/Tauri paths contain `glib`/`proc-macro-error`, and `tauri-plugin-single-instance` brings in zbus/zvariant warnings. Exact chains are in `docs/RELEASE-CHECKLIST.md`. |

The `glib` advisory concerns `VariantStrIter` and the tree trace shows it on the transitive GTK/Linux stack; the app's current bundle targets are Windows NSIS/MSI. This is not a blanket resolution: supported-target dependency review remains open. The audit workflow generates `Cargo.lock` transiently; no lockfile is tracked, so resolution is not yet reproducible. The trace confirms `chrono` is a direct dependency; RustSec recommends assessing `jiff` or `time`. No dependency upgrade has been made pending compatibility and target review.

## Initial environment probe, superseded

| Command | Result |
|---|---|
| `node --version` | `v24.24.0` |
| `npm test` | Not run: `npm` executable is missing. |
| `npm run build` | Not run: `npm` executable is missing. |
| `cargo test --manifest-path src-tauri/Cargo.toml` | Not run: `cargo` executable is missing. |
| `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` | Not run: `cargo` executable is missing. |
| Python benchmark | Not run: Python WindowsApps alias exists but interpreter was not confirmed. |
| Windows build/install | Not run in this environment. Existing CI workflows are available. |

These attempts record the isolated shell state during the initial audit. They are superseded by the PowerShell toolchain validation and local frontend, service and Rust runs recorded at the top of this document. Packaging, installer and runtime gates remain open.

## Historical outstanding requirements, superseded by the current checkpoint below

1. Finish A1 acceptance: run the pending OBJ/PLY/3MF, source-content invalidation, migration, and worker lifecycle tests in CI when permitted; add broader retessellation and measured candidate false-match fixtures; keep similarity review-only.
2. Continue reconciling original phases 1–10 and subsequent v1.x plans against full git history and source; v1.2 milestones 1–10 are now individually mapped in the implementation audit.
3. Windows npm, Cargo, Rust and MSVC tools are installed and usable. The frontend passed 57 Vitest tests, production build and IPC/CSP checks; the Studio service passed 46 tests before the X01 template increment. The Rust library suite passed 94 tests with formatting, all-target Cargo check and all-target Clippy under low-debug settings. Clippy reports eight existing warnings. Default-profile Clippy exhausted C: and failed with PDB error 1318 and OS error 112, then passed after cleaning the verified project target and retrying with low-debug settings. Full static-library packaging still exceeds available disk.
4. A2 archive content verification, malformed/truncated ZIP handling, extraction cancellation, cache cleanup and local offline/reconnect revalidation are covered. The 32 MiB local archive benchmark measured 351.25 MiB/s with 64 KiB reads; no UNC measurement is available. Continue actual network-root throughput and offline/reconnect validation, worker-recovery audits, large-catalog validation, format gaps, and manual disk-full/interrupted-backup testing. Background thumbnails omit OBJ sidecars and disclose this, so sidecar cache identity is deferred until thumbnails consume those resources.
5. A3 plans, verified copy, journaling, recovery and confirmed undo are implemented. A post-review destination-junction regression is present, but the local Windows fixture was skipped because junction creation was denied. Run it on a junction-capable Windows runner and finish real network-loss, permission and disk-full validation on disposable libraries.
6. A4/A5: execute `docs/validation-plan.md`, benchmarks and Windows installer/update gates. Keep release status at implementation candidate until evidence exists.
7. Assess a compatible `chrono` migration and check Tauri plugin upgrades for Linux GTK/D-Bus warnings. Both npm and Cargo lockfiles are now tracked and local checks use locked resolution.
8. Complete the remaining feasible Stage A milestones before adding further Stage B scope. Previously committed Stage B work stays provisional behind local availability controls until A5 permits the transition.
9. Complete B0 engine/code/model/output license investigation and hardware compatibility before selecting providers; validate each Tesla T4 independently. Do not deploy to Proxmox or publish production releases without authorization.
10. Completed in `31289cb97efe799d3fa39baca1b0f68bf7c515ee` with regression follow-up in `147cebf1da69017101db64ec6a0b01270a42c2de`. Migration 023 uses source-content SHA-256, and the Windows suite now passes the archive invalidation, interruption, outage and large-fixture tests. Network and external archive-tool acceptance remain open.

## Historical resume instructions, superseded by the current checkpoint below

Resume text is retained as the original-session record. Use the latest
checkpoint for the active commit, validation results, synchronization boundary
and next task.

## Current continuation checkpoint, 2026-12-16

Latest source commit `5d25c37b10ec43a5781a60ae33af5d46448af7fc` on
`codex/meshory-development` is the regression follow-up to the X01 workflow.
Feature commit `beb6669ad1178886c268943f3ef89f140446beef` adds the custom photo
magnet gallery flow. It produces a
bounded flat-backed image relief in STL or 3MF and requires the user to attach
a separate adhesive magnet. It does not create a magnet insert or compose text
and logos onto photos.

Validation at this source passed `npm.cmd test -- --reporter=dot` (57 tests in
19 files), `npm.cmd run build`, `npm.cmd run check:ipc` (167 registered
commands, 138 literal frontend commands, 191 literal payloads and seven
dynamic calls left for manual review), and the Studio suite (47 tests) using
the short local pytest base directory. The build retains known OpenCascade
externalization and large-chunk warnings. Python compileall passed. Ruff is not
installed and is not declared by `studio-service/pyproject.toml`. The complete
47-test service suite passed again after the source-preservation assertion
commit `5d25c37`, and that focused X01 test passed independently as well.

Rust validation is unchanged from `6ff096b`: 94 library tests, formatting,
all-target check and Clippy passed with low-debug settings. Clippy reports
eight existing warnings. A Tauri static-library link exceeded available disk,
and NSIS/WiX are unavailable. The junction test's Windows fixture was denied.
No live network share, Node 22 CI, installer or WebView2 acceptance was run.

The latest cached remote branch is `beb21ca0ded1e99951225e97080851b2c167c492`.
The common ancestor is `68d3c6b9f50387d337cfd35bb4efc84e4cd0e160`. The local
branch contains 141 commits unavailable remotely after this documentation
checkpoint, while the cached remote contains three commits unavailable
locally, across 143 changed paths. The
previous Auto-review denial for the audit blob remains in force. No sync
operation was attempted. Review details and the complete file inventory are
in [SYNC-REVIEW.md](SYNC-REVIEW.md).

Next continue remaining Stage A acceptance and implementation gaps, beginning
with local offline/source recovery and background retry audits, then proceed
through A3/A4 and the remaining verified B12 templates. Keep network, junction,
installer, Node 22 and hardware gates open until tested. Do not synchronize
without a manual security review clearing the prior denial and the outgoing
branch range.

## Latest implementation checkpoint, 2026-12-16

Branch `codex/meshory-development`, implementation commit `3ecfb25`
(`fix: retry failed scheduled scans`) and test commit `3ea98c9`
(`test: cover offline library reconnect`) and schedule-reset follow-up
`010fd75` (`test: cover schedule retry reset`). Migration 026 persists bounded
retry state for scheduled scans and records which active scan jobs were created
by the scheduler. Failed, partial, and interrupted scheduled scans retry after
30, 60, and 120 seconds, up to three retries, then return to the configured
interval. Successful or cancelled scheduled scans clear the retry count.
Manual scan failures and interruptions do not affect the schedule. Scan
creation, schedule advancement, startup recovery, completion status, retry
updates, and marker cleanup use transactions. Changing or removing a schedule
clears stale retry state, and invalid intervals leave it untouched. Startup
recovery preserves existing indexed locations. The reconnect regression takes
an indexed local library offline, verifies the partial scan preserves the
location and asset identity, then reconnects the root and verifies a completed
scan reuses the asset without duplication. This is a local filesystem
simulation, not a live network-share test.

The final source passed
`cargo test --locked --manifest-path src-tauri/Cargo.toml --profile test --lib`
with 98 passed and 0 failed, using `CARGO_PROFILE_TEST_DEBUG=0`,
`CARGO_INCREMENTAL=0`, and two build jobs. The migration matrix, interrupted
scheduled and manual scan recovery, three-retry backoff, success/cancellation
reset, schedule reconfiguration, local source outage/reconnect, and prior archive content invalidation
regressions all passed.
`cargo check --locked --manifest-path src-tauri/Cargo.toml --profile test
--all-targets` passed. `cargo clippy --locked --manifest-path
src-tauri/Cargo.toml --profile test --all-targets` passed with eight existing
warnings and no new findings. Cargo formatting and `git diff --check` passed.
The regular dev-profile all-target check ran out of C: disk space. Clearing
only `src-tauri/target` restored space, and the test-profile check completed.
Generated Cargo outputs were cleaned after verification.

The frontend remains at 57 Vitest tests across 19 files, production build,
IPC/CSP checks, and the Studio service at 47 tests, as verified on the
preceding source checkpoint. Node 22 CI, WebView2, installer generation,
network-share throughput, and junction creation remain external or unavailable
gates. The earlier Tauri static-library link failed with OS error 112, and
NSIS/WiX are absent. No upload or push was attempted. The prior GitHub
Auto-review denial remains in force. See [SYNC-REVIEW.md](SYNC-REVIEW.md) for
the outgoing range and required review.

Next audit A2 print profiles, spool reconciliation, history, and slicer launch
against source, UI, and existing tests. Add local validation for gaps that can
be exercised without a printer, and retain slicer/printer runtime checks as
open gates. Then continue the remaining A2 work before A3/A4/A5 and Stage B.

## Current validation checkpoint, 2026-12-16

The latest validated source commit is `d3373592f93c0add2685ae7cc409e040216c5932`
on `codex/meshory-development`, after scheduled retry and offline/reconnect
work. Direct PowerShell checks resolve Git 2.56.1.windows.2, Node v26.15.0,
npm 11.21.3, rustup 1.29.3, rustc 1.100.1 and Cargo 1.100.1. Visual Studio
2022 Build Tools and Windows SDK 10.0.26100.0 are detected. The installed
stable MSVC Rust toolchain builds in this execution environment. No system
toolchain reinstall or PATH change was needed. The repository Windows workflow
uses Node 22, while the current Node 26 toolchain passed the local frontend
gates. Node 22 CI remains open.

This increment adds accounting correction tests and isolates slicer command
construction for testing. The locked Rust library suite passed 101 tests,
including two multi-spool regressions for historical-rate corrections and
atomic rollback, plus a focused slicer test for executable/model validation
and a single model-path argument containing spaces and `&`. A fresh low-debug
test-profile all-target `cargo check`, all-target Clippy and `cargo fmt --check`
passed. Clippy reports eight existing warnings and no new findings. The
frontend passed 57 Vitest tests in 19 files, `npm.cmd run build`, CAD
STEP/IGES smoke checks and IPC/CSP validation. Build warnings remain for
OpenCascade browser externalization and large bundles. The Python Studio suite
passed 47 tests and `compileall` passed. Cargo-generated target files were
cleaned after validation, restoring about 1.65 GiB on C:.

The slicer unit test inspects the constructed `Command` and does not start a
slicer process. Printer hardware/accounting UI, representative slicers, Node
22 CI, WebView2 runtime and installer packaging remain unverified. The earlier
Tauri no-bundle build stopped at static-library generation with OS error 112,
and NSIS/WiX were unavailable. Live UNC/network throughput and the junction
fixture remain unavailable. GitHub writes remain paused due to the previous
Auto-review denial for the implementation-audit blob. The cached remote is
still three commits ahead. Before this documentation checkpoint, the local
branch contained 147 commits beyond the recorded common ancestor and 144
changed repository paths. No synchronization was attempted.

Next audit A2 companion-file and model-version relationships plus metadata
import/export path validation and lifecycle behavior. Add regression coverage
for the first local gap found, then continue remaining A2 acceptance before
starting A3. Keep external, runtime and sync gates open until reviewed or
actually verified.

## A2 portability checkpoint, 2026-12-16

Source commit `937e3ba7fb27f25699e0ae518fc6d5c40d77f2f9`
(`fix: validate portable metadata paths and writes`) hardens portable
metadata import/export. Prefix remapping now requires an absolute source and
destination pair and rejects suffixes with parent, root or prefix components.
An unmatched source prefix remains unchanged for the existing missing-path
report. The shared JSON writer retains create-new/no-overwrite behavior and
cleans a partial output if writing or syncing fails. Portable metadata export
and the general metadata export both use it.

The full locked Windows Rust library suite passed 105 tests. A clean, low-debug
test-profile all-target `cargo check`, all-target Clippy, Rust formatting, and
`git diff --check` passed. Clippy reported eight existing warnings. Cargo
outputs were cleaned afterward, leaving about 1.65 GiB free on C:. The added
path tests exercise the remapping helper and the export helper. They do not
exercise a full preview/apply database import, transfer companion/version
relationships, or simulate process termination or disk exhaustion.

Node v26.15.0/npm 11.21.3, Rust 1.100.1/Cargo 1.100.1, rustup 1.29.3, Git
2.56.1.windows.2, Visual Studio 2022 Build Tools and Windows SDK 10.0.26100.0
remain directly available in PowerShell. No toolchain installation or PATH
adjustment was needed. The earlier full frontend and Studio checks remain
current because this increment changed Rust-only files.

At this source checkpoint, the branch is `codex/meshory-development`; the
validated source commit is `937e3ba`. The cached remote still has three
remote-only commits. The local source branch contains 149 commits beyond the
recorded common ancestor across 144 changed repository paths. A documentation
checkpoint is pending. No remote write was attempted because the earlier
Auto-review denial for the implementation-audit blob remains uncleared.

Next add database-level integration tests for portable metadata preview/apply
and companion/model-version retention across backup/restore. Verify whether
these relationships belong in portable JSON or should remain documented as
catalog-backup-only. Then continue other A2 gaps, especially semantic index
rebuild/cancellation and format/sidecar acceptance, before proceeding to A3.

## A2 portable metadata integration checkpoint, 2026-12-16

Source commit `0f231c8f179502f749266c02e55b51b04145434d` on
`codex/meshory-development` completes the documented database integration
test task. Portable import preview is verified as non-mutating. Apply replaces
descriptive metadata and merges tags and collections in a transaction. An
out-of-prefix path is counted as missing, while an invalid escaping record
causes all earlier updates in that import transaction to roll back. Full
SQLite catalog backup/restore preserves companion and model-version
relationship rows. Portable JSON remains descriptive metadata and does not
include those relationship records.

The full locked Windows Rust library suite passed 107 tests. The fresh
test-profile all-target `cargo check`, all-target Clippy, `cargo fmt --check`,
and `git diff --check` passed. Clippy reported the same eight existing warnings
and no new findings. One initial full-suite run hit an existing archive test
fixture name collision at Windows clock resolution. A process-wide atomic
sequence now makes those temp names unique, and the complete rerun passed.
Cargo-generated outputs were removed after verification. Frontend and Studio
checks remain as recorded at the previous source checkpoint because this
increment changed Rust-only files.

The execution environment directly resolves Git 2.56.1.windows.2, Node
v26.15.0, npm 11.21.3, rustup 1.29.3, rustc 1.100.1 and Cargo 1.100.1.
Visual Studio 2022 C++ Build Tools and Windows SDK 10.0.26100.0 are present.
The repository workflow uses Node 22, so its current-branch result remains
pending. WebView2, real slicer/printer behavior, installer generation,
disk-full and process-termination restore failure injection, live UNC
throughput, and Windows case-insensitive path matching remain unverified.

At the source checkpoint the branch is clean at `0f231c8`; the cached remote
tracking branch still has three remote-only commits. The local side is 151
commits ahead and 144 repository paths differ from the recorded common
ancestor. A docs checkpoint is being prepared, which will add one local commit.
No synchronization was attempted. The earlier Auto-review denial for the
implementation audit remains uncleared. See [SYNC-REVIEW.md](SYNC-REVIEW.md)
for required review before any future publication.

Next inspect semantic index pagination, cache invalidation, provider failures
and cancellation. Add deterministic tests around the first verified gap, then
continue A2 format and sidecar coverage before A3. A2 remains partial.

## A2 semantic indexing cancellation checkpoint, 2026-12-16

Source commit `0b02069` (`fix: cancel semantic indexing requests promptly`)
updates `local_ai.rs` to run indexing through a cancellable async provider
request. Cancellation drops the active client future and returns promptly
instead of waiting through the 90-second request timeout. Completed batches
remain transactionally stored. The current batch is applied only after its
response is complete, validated and checked against the latest metadata
fingerprint. Streaming response bodies remain capped at 4 MiB. The synchronous
AI request and indexing request share a request guard, which the cancellation
test verifies is released. Added dependencies are direct, version-locked
`futures-util` and Tokio time, plus Reqwest's stream feature.

The targeted mock-provider cancellation test passed. The mock server held its
response for 700 ms, while cancellation returned under a 400 ms assertion. Mock
HTTP 503 errors are tested on the synchronous and indexing request paths. The
full locked Windows Rust library suite passed 108 tests. Fresh all-target
test-profile `cargo check` and Clippy passed with offline locked resolution,
debug info and incremental compilation disabled, and one build job. Clippy
reported seven existing warnings and no new findings. `cargo fmt --check` and
`git diff --check` passed. The first default-debug compile exceeded the
available C: disk space before compiling the crate. Removing only the
generated Cargo target and rerunning with reduced debug output resolved it.
After verification, about 590 MiB remained free on C:.

The validated source commit is `0b02069` on `codex/meshory-development`. The
cached remote remains three commits ahead. There are 153 local-only commits
beyond the recorded common ancestor across 144 changed repository paths before
this documentation checkpoint. Its commit will raise the local-only count to
154. No synchronization was attempted. The prior Auto-review denial for a
GitHub `create_blob` upload of the implementation audit remains uncleared.
Manual explicit security clearance is required for the sanitized audit and
complete outgoing range before synchronization. The local added-line scan and
the separate audit scan each found zero sensitive-pattern matches.

Next continue A2 semantic index large-catalog and corrupt-vector recovery,
desktop progress reporting, and format/sidecar acceptance. Then finish all A2
items before Stage A3, A4 and A5. Do not treat the semantic index or Stage A as
complete based on this increment.

## A2 semantic-index progress and cache validation checkpoint, 2026-12-16

Source commit `4acd0795ff1e17debac8a0e688f27f707ab84ef5` on
`codex/meshory-development` adds the registered `semantic_index_progress`
command and an accessible React progress view that polls every 500 ms. Status
includes processed and total items, indexed and skipped counts, and requested
cancellation. A shared index-control lock closes the startup/cancel race.
Stored vectors are size-bounded and dimension-checked before reuse. Invalid or
stale rows are excluded from results and conditionally removed using their
observed asset, provider profile and fingerprint. Missing or invalid vectors
are scheduled for re-embedding. Unit tests cover profile/fingerprint mismatch,
malformed and zero-norm vectors, and accessible progress rendering.

The full locked Rust library suite passed 109 tests. Test-profile all-target
Cargo check and Clippy passed offline with one job, reduced debug output and
incremental compilation disabled. Clippy retained seven existing warnings and
reported no new warnings. `cargo fmt --check` and `git diff --check` passed.
Vitest passed 60 tests across 20 files; the production frontend build, IPC/CSP
check, and CAD STEP/IGES smoke tests passed. IPC/CSP found 168 registered
commands, 139 literal frontend calls, 192 literal payloads, and seven dynamic
calls that still need manual review. Studio's 47 service tests were not rerun
because this Rust and React increment does not change the service. No live
provider call was made.

Node v26.15.0/npm 11.21.3, Rust/Cargo 1.100.1, Git 2.56.1.windows.2, Visual
Studio 2022 Build Tools, and Windows SDK 10.0.26100.0 are available. The
repository's Node 22 CI environment remains to be verified. A full Tauri static
link previously failed with OS error 112 on the only available C: volume. NSIS
and WiX are absent. Installer generation, WebView2 runtime acceptance, real
provider behavior, database-level stale-vector purge/rebuild tests, large
semantic-index benchmarks and endpoint-consent review remain open.

The latest source commit is `4acd0795ff1e17debac8a0e688f27f707ab84ef5`.
The local branch contains 155 commits beyond the recorded common ancestor and
146 changed repository paths. The cached remote-tracking branch remains three
commits ahead, with no fresh remote check. No remote write was attempted due to
the prior Auto-review denial of the implementation-audit blob operation.
Manual security clearance for the sanitized audit and complete outgoing range
is required before synchronization. This documentation checkpoint follows the current source checkpoint
and adds one local commit. Continue A2 with database-level vector invalid
cache rebuild and format/sidecar acceptance, then complete remaining A2 before
A3, A4 and A5. Stage B remains after the applicable Stage A regression gates.
## A2 semantic cache database recovery checkpoint, 2026-12-16

Source commit `ed499410020453fb9424a9529a3822569612457f` on
`codex/meshory-development` factors semantic-index batch reads, cache
classification, transactional vector storage and conditional stale-row
cleanup into helpers shared by the production commands and database tests.
Three regressions verify that stale and malformed vector rows are rebuilt,
invalid output rolls back the entire current write batch, and cleanup preserves
a concurrent newer row for the same asset while removing the observed invalid
row.

The clean locked Windows Rust library suite passed 112 tests. The clean test-
profile all-target Cargo check passed after generated Cargo output was removed
following an initial OS error 112 from disk pressure. All-target Clippy passed
with seven existing warnings and no new warning. `cargo fmt --check` and
`git diff --check` passed. The rebuild used offline locked dependencies,
`CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0` and one build job. It took
about ten minutes to compile the cleared target, so avoid repeating a clean
build unless source changes require it. The current C: volume had about 634 MiB
free after validation. Frontend, Studio service and CAD evidence remains at the
previous checkpoint because those inputs did not change.

The latest source commit is
`ed499410020453fb9424a9529a3822569612457f`. The local branch contains 157
commits beyond the recorded common ancestor across 146 changed repository
paths. The cached remote still has three remote-only commits, and no fresh
remote check was possible. No remote write was attempted due to the prior
Auto-review denial. The documentation checkpoint adds one local commit. Next
continue A2 format and sidecar coverage, semantic-index large-catalog timing
and provider consent boundaries, then finish remaining A2 requirements before
A3, A4 and A5. Stage B remains after the applicable Stage A regression gates.
## A2 byte-bounded semantic cache reads checkpoint, 2026-12-16

Source commit `f0bb6cde3b02e322926084dddbf499e5497f589e` on
`codex/meshory-development` bounds vector selection in both semantic indexing
and search using SQLite BLOB byte length. Oversized persisted JSON is not
materialized as a Rust string and is selected for index rebuild. Search marks
it invalid and uses the existing profile/fingerprint-conditional cleanup. The
database integration regression stores an oversized vector, verifies the
indexing query returns no vector payload, and verifies a valid replacement is
stored.

The exact-source locked Windows Rust library suite passed 112 tests. Test-
profile all-target Cargo check passed from a clean target. All-target Clippy
passed with seven existing warnings and no new warning. `cargo fmt --check` and
`git diff --check` passed. Validation used offline locked dependencies,
`CARGO_PROFILE_TEST_DEBUG=0`, `CARGO_INCREMENTAL=0`, and one build job. The
first all-target check attempted after a test build was interrupted to avoid
C: disk exhaustion. After removing generated Cargo output, the clean check
completed. No frontend or Studio source changed, so prior frontend and Studio
results remain current.

The latest source commit is
`f0bb6cde3b02e322926084dddbf499e5497f589e`. The local branch has 159 commits
beyond the recorded common ancestor and 146 changed repository paths. The
cached remote remains three commits ahead, no fresh remote check was made, and
no remote write was attempted due to the prior Auto-review denial. The docs
checkpoint adds one local commit. Continue A2 with format/sidecar acceptance,
semantic-index large-catalog timing, and provider-consent boundaries. Complete
remaining A2 before A3, A4 and A5, then enter Stage B after the applicable
Stage A regression gates.
## A2 synthetic large-archive throughput checkpoint, 2026-12-16

The read-only archive hash diagnostic measured a generated 256 MiB ZIP using
three repeats at each buffer size. Median local throughput was 343.27 MiB/s
with 64 KiB reads, 311.43 MiB/s with 1 MiB reads and 320.12 MiB/s with 4 MiB
reads. All nine runs returned the same SHA-256
`9455be3cf1654d653c3d236d74842848d482dc5150cb37c1225f630c3ddf1842`. The two
diagnostic unit tests passed. Results are warm-cache Python file hashing and
do not represent application archive indexing or UNC performance. UNC remains
unmeasured. A 1 GiB fixture attempt filled the remaining C: space before
completion. The task-created temporary fixture was removed, generated Cargo
output was cleaned to restore process capacity, and the 256 MiB diagnostic
completed without leaving a fixture in the workspace or temp folder.

The latest source remains
`f0bb6cde3b02e322926084dddbf499e5497f589e`. The local branch contains 160
commits beyond the recorded common ancestor across 146 changed repository
paths. This documentation checkpoint adds one local commit. The cached remote
remains three commits ahead and no remote operation was attempted because the
prior Auto-review denial remains uncleared. Continue with A2 format/sidecar
acceptance, semantic-index large-catalog timing and consent review, then finish
A2 before A3, A4 and A5. Stage B remains gated by applicable Stage A regression
requirements.
## A2 AMF XML and package preview checkpoint, 2026-12-16

Source commit `47d4e9b7bbb377395d0d7f17966f104cfe23af6e` on
`codex/meshory-development` adds an AMF format regression for plain XML and
ZIP-packaged `.amf` input. Both use the app's format dispatcher, parse one
triangle, and produce a geometry fingerprint. This verifies the parser path
for those two AMF encodings. It does not complete the broader advertised
format or sidecar acceptance matrix.

`npm.cmd test -- --reporter=dot` passed 61 tests across 21 files. The first
production build failed on TypeScript narrowing in test geometry cleanup.
Explicit Three.js object type guards corrected the test. The rerun of
`npm.cmd run build` passed. Existing OpenCascade externalization warnings for
`path` and `crypto`, and the large-chunk warning, remain. `git diff --check`
passed. Rust source and Studio service inputs did not change in this increment.

The latest source commit is
`47d4e9b7bbb377395d0d7f17966f104cfe23af6e`. The local branch contains 162
commits beyond the recorded common ancestor across 147 changed repository
paths. This documentation checkpoint adds one local commit. The cached remote
remains three commits ahead. No remote operation was attempted because the
prior Auto-review denial remains uncleared. Continue A2 format/sidecar
acceptance and semantic-index large-catalog/consent review, then finish A2
before A3, A4 and A5. Stage B remains gated by applicable Stage A regression
gates.
## A2 semantic-index scale benchmark, 2026-12-16

Source commit `579dae1` adds an ignored, provider-free benchmark that exercises
the production semantic-index batch reader and cached-vector validation. It
creates an in-memory SQLite fixture with all vectors already valid, then
measures the page reads, metadata fingerprinting and vector decoding. One run
processed 10,000 rows in 0.181 seconds (55,223 rows/second), 100,000 in 1.855
seconds (53,905 rows/second), and 500,000 in 9.135 seconds (54,737
rows/second). Fixture insertion is excluded. This single warm in-memory run is
a diagnostic and does not establish disk-backed catalog behavior, uncached
embedding throughput, provider latency or endpoint consent.

`cargo check --manifest-path src-tauri/Cargo.toml --locked --offline
--all-targets --tests` passed with the original manifest and all test targets.
`cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` passed. A standard
locked offline Cargo test attempt failed while creating `modelvault_lib.lib`
with OS error 112 because the C: volume had about 240 MiB free. Removing only
the generated Cargo target restored space. The 112-test library suite and the
ignored scale benchmark then passed with an ephemeral test-only `rlib` crate
type. The original three-type `Cargo.toml` was restored and verified byte for
byte afterward. This workaround exercises the same Rust library and tests but
does not validate static-library packaging. Clippy was not rerun after this
test-only addition. The previous Clippy result remains historical evidence.

`npm.cmd test -- --reporter=dot` passed 61 tests across 21 files.
`npm.cmd run build`, `npm.cmd run check:ipc`, and `npm.cmd run test:cad` passed.
The build retains the existing OpenCascade externalization and large-chunk
warnings. The Studio service suite passed 47 tests using its repository-local
Python 3.12 environment, and the archive hash diagnostic tests passed two
cases. Rust generated output was cleaned after test execution. No dependency,
production behavior, frontend source or Studio service source changed in this
increment.

The latest source commit is `579dae1`. The local branch now contains 164
commits beyond common ancestor `68d3c6b9f50387d337cfd35bb4efc84e4cd0e160`
across 147 changed paths. This documentation checkpoint adds one local commit.
The cached remote ref remains three commits ahead and no remote operation was
attempted. The previous Auto-review denial still requires authorized review of
the sanitized audit and full local range before synchronization. Continue A2
with endpoint-consent review and outstanding format, sidecar, network and
large-library acceptance. Then complete A3, A4 and A5 before Stage B.
## A2 remote AI consent and transport checkpoint, 2026-12-16

Source commit `e7a8fd2` adds per-request authorization for non-loopback AI
endpoints. The UI now describes AI as session-enabled rather than local-only,
identifies the data sent by metadata suggestions, indexing and search, shows
the endpoint host, and requests confirmation before each remote operation.
Remote endpoints require HTTPS, including requests without a token. Rust
request validation independently rejects non-loopback HTTP endpoints and
remote requests without the transient `remote_consent` flag. Loopback Ollama
and OpenAI-compatible endpoints continue to support HTTP. Consent and API
tokens are omitted from local storage. Cloud cost notices are shown before a
remote request. This does not provide provider billing telemetry or validate
live user-configured provider behavior.

Frontend consent helpers have six tests for default/local loopback, remote
classification, HTTPS requirements, explicit grant, decline and local-index
confirmation. `npm.cmd test -- --reporter=dot` passed 67 tests across 22 files.
After correcting a missing TypeScript field in the transient config type,
`npm.cmd run build` passed with existing OpenCascade externalization notices
and the large-chunk warning. `npm.cmd run check:ipc` passed with 168 registered
commands, 139 literal frontend commands, 192 literal payloads and seven
dynamic calls requiring review. CAD STEP/IGES smoke checks passed. Rust
formatting passed.

`cargo test --manifest-path src-tauri/Cargo.toml --locked --offline --lib
-- --test-threads=1` passed 114 tests with one ignored benchmark under a
temporary test-only rlib crate type. The original `Cargo.toml` was restored
and checked byte-for-byte. Normal-manifest `cargo clippy --manifest-path
src-tauri/Cargo.toml --locked --offline --all-targets --tests` passed with
seven existing warnings and no warning from this consent increment. The
standard static-library test link remains constrained by the C: volume and
previously failed while producing `modelvault_lib.lib` with OS error 112. This
run did not generate a production static library or installer. The temporary
build profile is not committed.

The latest source commit is `e7a8fd2`. The local branch contains 166 commits
beyond common ancestor `68d3c6b9f50387d337cfd35bb4efc84e4cd0e160` across 149
paths. This documentation checkpoint adds one local commit. The cached remote
ref remains three commits ahead. No remote write was attempted because the
prior Auto-review denial has not been cleared. Continue A2 with broader format
and sidecar acceptance, live network/offline validation and restore failure
testing. Then complete A3, A4 and A5 before starting gated Stage B work.

## A2 archive-backed companion previews and mapped-share verification, 2026-12-16

Source commit `320e9a2` adds bounded archive companion reads for interactive
OBJ, glTF/GLB and FBX previews. It validates relative paths against the
selected safe member and checks the full source SHA-256 again before returning
a batch. Archive OBJ thumbnail rendering uses this material-aware path. Follow-
up `39db613` describes archive thumbnails differently from ordinary filesystem
OBJ cards, which still omit MTL materials and textures in the geometry worker.

The Rust archive tests verify path containment, permitted sidecar formats,
unambiguous ZIP members and binary batches. `npm.cmd test -- --reporter=dot`
passed 73 tests across 24 files. `npm.cmd run build`, `npm.cmd run check:ipc`,
and `npm.cmd run test:cad` passed. The frontend build retains existing
OpenCascade externalization notices and the large-chunk warning. IPC validation
reported 169 registered commands, 140 literal frontend commands, 193 literal
payloads and seven dynamic calls for manual review.

With debug symbols and incremental compilation disabled, the original-manifest
locked offline Cargo suite passed 116 tests, with 0 failures and 2 ignored
diagnostics. All-target Cargo check, all-target Clippy, rustfmt and
`git diff --check` passed. Clippy reported seven existing warnings. An opt-in
network test created and removed a unique fixture folder under the approved
synthetic-test share. The 32 MiB archive replacement had identical size and
timestamp but a changed member name and digest. The production index cleared
stale member-hash and thumbnail rows, recovered after the test archive was
temporarily renamed, and rejected pre-cancelled work. One replace-and-reindex
run took 4.17 seconds. This did not simulate a disconnection of the share or
interrupt a blocked operating-system network read.

A separate synthetic mapped-share ZIP exercise confirmed same-size,
same-timestamp changes produce a different SHA-256. A two-repeat warm-cache
diagnostic measured 348.51 MiB/s with 64 KiB reads, 311.88 MiB/s with 1 MiB
reads and 317.46 MiB/s with 4 MiB reads. These are not cold-share or
application-window measurements.

`npm.cmd run tauri -- build --no-bundle` succeeded at `320e9a2` and produced a
23.2 MiB `modelvault.exe`. Installer generation was not possible because
`makensis.exe`, `candle.exe` and `light.exe` are unavailable on the current
PATH. The focused A3 junction-race test reported `SKIPPED` because Windows
denied creating its disposable junction, so that race remains unverified. Two
early Cargo attempts while the isolated shell reported less than 1.5 GiB free
stopped on disk exhaustion. After confirming no compiler remained active, only
generated output in the repository Cargo target was removed. Later checks,
tests and the release build completed successfully. The Cargo manifest and
commit history were preserved.

The source checkpoint is `39db613` on `codex/meshory-development`. The cached
remote still has three remote-only commits. The previous Auto-review denial of
the GitHub `create_blob` operation remains uncleared. No fetch or remote write
was attempted. Continue A2 with the remaining format and network-offline
acceptance, then finish A3, A4 and A5 before progressing into Stage B. The
exact next implementation task is to extend the existing archive companion
regressions to cover 7-Zip-backed archives when the bundled or installed tool
is available, then continue A2 reconnect and companion-cache validation.

## A3 network copy journal and recovery validation, 2026-12-16

The current source branch is `codex/meshory-development`. This increment
started from local HEAD `06c2624` and the source/test changes were committed as
`5dfc76d`. The current progress and synchronization checkpoint follows that
commit and records the full branch state through `HEAD`. A new ignored opt-in
Rust regression exercises the existing
copy-only physical organization flow on the explicitly authorized synthetic
network test location. The test creates a uniquely named fixture folder, writes
a 16 MiB synthetic model, prepares a reviewed plan, simulates an unavailable
source, retries after recovery, injects a partial destination file to model an
interrupted transfer, rejects that unverified output during review, retries
and verifies the complete copy, then confirms undo removes only the copied
destination while retaining the original. The fixture's `Drop` cleanup removes
only its unique test folder. The private network location is omitted here and
from all project documentation.

The ignored network test passed. The verified copy and checksum sequence took
3.77 seconds for 16 MiB in this run. This synthetic test does not represent a
whole-share outage, a blocked operating-system network read, simultaneous
remote writers, or a real permission/disk-full condition. A separate Windows
run of `destination_junction_swap_after_review_is_rejected` passed, so the
reparse-point assertion that previously skipped now has local evidence.

The complete locked offline Windows Cargo library suite passed 116 tests with
0 failures and 3 ignored diagnostics. The two network tests and cached semantic
benchmark are intentionally ignored in an ordinary run. `cargo check
--manifest-path src-tauri/Cargo.toml --locked --offline --all-targets`,
all-target Clippy, Rust formatting and `git diff --check` passed. Clippy
reported seven existing warnings and no warning from this increment.

`npm.cmd test -- --reporter=dot` passed 73 tests across 24 files.
`npm.cmd run build`, `npm.cmd run check:ipc` and `npm.cmd run test:cad` passed.
The frontend build retains existing OpenCascade `path`/`crypto`
externalization notices and the large-chunk warning. IPC checks reported 169
registered commands, 140 literal frontend commands, 193 literal payloads and
seven dynamic calls for manual review. STEP and IGES smoke checks each loaded
one mesh.

No remote synchronization was attempted. The previous GitHub Auto-review
denial is still unresolved, and local commits remain preserved. `makensis.exe`,
`candle.exe` and `light.exe` remain unavailable for installer generation. The
next A2 task is to add/run 7-Zip-backed archive companion regressions if a
supported executable becomes available. No 7-Zip executable or bundled tool
was found in this environment, so continue other A2 acceptance work and the
remaining A3 failure cases without installing an unrelated system tool.

## A2 mapped-share scanner offline and reconnect validation, 2026-12-16

An opt-in ignored Rust regression
`scanner::tests::network_share_source_scan_preserves_catalog_during_unavailability_and_reconnects`
uses a uniquely named fixture folder under the authorized synthetic-test
location. It indexes an 8 MiB synthetic STL file and records its asset ID and
content hash. The test temporarily renames only its own library directory to
simulate an unavailable source root. The scan is marked partial with one
error, while the last verified file location remains available, retains its
original scan marker and keeps its asset identity. After restoring the folder,
the next scan completes and reuses the same asset and SHA-256. The initial
8 MiB share scan took 0.47 seconds in this run. Fixture cleanup removes only
the test's unique parent directory. This does not simulate a server outage or
an operating-system read blocked on a network failure.

The complete locked offline Windows Cargo library suite after this test passed
116 tests with 0 failures and 4 ignored diagnostics. The archive, copy and new
scanner share tests plus the synthetic cached-index benchmark are opt-in. The
scanner share test passed separately. All-target Cargo check, all-target
Clippy, rustfmt and `git diff --check` passed. Clippy retained seven existing
warnings and no new warning from this test.

The latest source/test increment is committed as `2b76fdd`, with its
documentation checkpoint following in `HEAD`. The current exact branch and
sync range are recorded in `docs/SYNC-REVIEW.md`. No GitHub fetch or write was
attempted. Continue A2 with format/sidecar coverage and resilient archive
tooling when a supported 7-Zip executable is available. Continue independent
A3 recovery tests while keeping actual whole-share loss, permissions and
disk-full acceptance open.

## Stage B service regression rerun, 2026-12-16

The repository-local Python 3.12 Studio service suite was rerun. The first
attempt used pytest's default sandbox temporary root and produced four
`FileNotFoundError` failures at Windows `os.replace` calls after trying to
create content-addressed artifacts in the long temporary path; 43 other tests
passed. The failures were environmental path-length failures, consistent with
the existing validation note, rather than provider assertion failures.

The complete suite then passed 47 tests in 94.20 seconds with pytest
`--basetemp` set to a short temporary directory inside `studio-service`. The
test-only directory was verified as a newly created repository child and
removed after the run. This records service regression health only and does not
complete Stage A or mark any Meshory tool/template as complete. Continue the
remaining Model-Vault milestones before expanding Stage B.

## A2 filesystem OBJ thumbnail companions, 2026-12-16

Visible filesystem OBJ gallery cards now bypass both the in-memory thumbnail
map and persistent geometry-only cache, then use the main-thread preview path
that loads OBJ and safe filesystem companions. The existing native companion
reader enforces root containment, rejects links/reparse points and limits each
resource; the parser caps aggregate referenced companions. Material-aware
renders for visible filesystem cards are not persisted. Off-screen background
jobs remain on the worker geometry path, and their cached thumbnails can omit
MTL and texture sidecars. Archive OBJ thumbnails retain their bounded,
content-revalidated archive path.

The new thumbnail policy tests verify that visible filesystem OBJ cards use
the companion path, off-screen jobs retain worker rendering, archive models
retain their archive path and other formats are unchanged. A new loader test
invokes the production filesystem model path and verifies an MTL-defined red
material from `model_companion`. The focused preview tests passed 13 tests
across four files. The full frontend suite passed 79 tests across 26 files.
The production build passed with the existing OpenCascade externalization and
large-chunk warnings. IPC/CSP checks passed with 169 registered commands, 140
literal frontend commands, 193 literal payloads and seven dynamic calls left
for manual review. STEP and IGES smoke checks each loaded one mesh.

`npm.cmd run tauri -- build --no-bundle` passed with the updated frontend and
produced a 24,331,776-byte `modelvault.exe`. No installer was generated
because NSIS and WiX tools remain unavailable. WebView2 rendering, real image
texture decode behavior, persistent companion-aware thumbnail caching and
repeated-open performance remain unverified. The source changes are committed
as `ef57427`. The following documentation checkpoint records the expanded
local range and updated outgoing file inventory in `docs/SYNC-REVIEW.md`.

## A3 durable interrupted-copy journal recovery, 2026-12-16

The existing interrupted-output regression now closes the SQLite catalog and
reopens it before asking the copy journal to recover. It confirms that the
`copying` state and partial destination survive the database reopen, that the
output is first classified for explicit review, and that verification can
complete the journal before undo removes only the copied file. The original
source remains intact. This exercises durable catalog recovery in addition to
the mapped-share recovery test and the injected network/disk-full error cases.

The focused journal test passed. The full locked offline Windows Cargo suite
passed 116 tests with 0 failures and 4 ignored diagnostics. All-target Cargo
check, all-target Clippy, rustfmt and `git diff --check` passed. Clippy
reported the same seven existing warnings and no warning from this regression.
No production code behavior changed in this increment. Continue A3 with
whole-share loss and real permission/disk-full validation where safely
simulatable, then continue A4 release gates while 7-Zip and installer tools
remain unavailable.
The regression and evidence were committed as `b3ada5b`. The following
documentation checkpoint records the expanded branch range in
`docs/SYNC-REVIEW.md`.

## A3 cross-volume network-to-local copy validation, 2026-12-16

The opt-in synthetic-share copy recovery test now places its destination in a
unique scratch directory under the repository's Rust target folder. This
exercises a real mapped-share-to-local-volume transfer while keeping cleanup
scoped to the test-created source fixture and destination. The test passed with
a 16 MiB payload in 2.79 seconds for copy and checksum verification. It also
verified source unavailability, interrupted partial-output review, successful
retry, source preservation and undo of only the destination. The test removed
its unique local scratch directory and network fixture.

The focused test command passed with `--locked --offline`. A full locked
offline Windows Rust library suite passed 116 tests with 0 failures and 4
ignored diagnostics. The fixture cleanup ordering was then hardened, and the
network-copy and durable-journal tests both passed again. All-target Cargo
check and Clippy, Rust formatting, and `git diff --check` passed. Clippy
reported seven existing warnings and no new warning. No production behavior
changed. Next, continue A3 permission and interruption acceptance plus the
open A4 gates.

## A3 permission probe and A4 dependency checks, 2026-12-16

A local Windows ACL probe used a uniquely named directory beneath the Rust
target folder. Adding an `icacls` deny-write rule did not block a write in this
execution environment, so the probe was invalid as real permission-denial
acceptance. Its folder was removed. No ACL rule was left behind and no
permission-handling test is claimed from this attempt. Actual permission
denial remains an open A3 validation gate.

`npm.cmd audit --offline --audit-level=high` returned `found 0
vulnerabilities` on the tracked frontend lockfile using npm's local advisory
cache. `cargo audit --file src-tauri/Cargo.lock` could not run because the
`cargo audit` subcommand is unavailable. The previous CI report still lists
six Rust advisories that require review against the development lockfile.
Do not treat the offline npm result as a current online advisory refresh.

The implementation checkpoint is `e1c0a0b`, followed by documentation
checkpoint `535622c`. The source/test commit and documentation remain local.
GitHub synchronization is still paused under the prior Auto-review denial.
Next, continue A3 failure-case validation where the environment can provide
reliable evidence, then close feasible A4 gates and reconcile dependency
advisories before A5 assessment.

## A4 dynamic IPC call review, 2026-12-16

The IPC argument checker now uses the TypeScript program to resolve string-
literal command unions, checks each union member against registered Rust
command signatures, and prints the source location and review reason for
remaining dynamic calls. Background thumbnail selection uses two literal IPC
commands, and the geometry save call now lists every payload field explicitly
instead of spreading a worker result. Dynamic helper command parameters in the
portability, catalog export, model extras, print history and printing
components are restricted to closed unions of registered command names. Their
call-site payload keys were compared with the Rust command signatures. This is
a targeted helper review and does not complete the broader IPC, file-path,
process-launch or AI-data security review.

The first production build after narrowing helper types found three strict
callback-type mismatches in `JobEditor` and `HistoryRow`. Their callback
contracts were narrowed to the same command unions, and the final build passed.
`npm.cmd test -- --reporter=dot` passed 79 tests across 26 files. The build
retained the existing OpenCascade `path`/`crypto` externalization notices and
large-chunk warning. `npm.cmd run check:ipc` passed static CSP and capability
checks with 169 registered commands, 142 literal frontend calls, 195 checked
literal payloads and five dynamic helper calls requiring manual payload review.

The source/test increment is committed as `23e2d1f`. At that checkpoint, the
host ACL probe did not provide a real permission-denial result. This was later
resolved with the mapped-share ACL regression documented below. Installer
tools and the `cargo audit` subcommand remain unavailable, and the previous
GitHub Auto-review denial still blocks synchronization.

## A4 current Windows no-bundle build, 2026-12-16

`npm.cmd run tauri -- build --no-bundle` completed successfully on the current
branch after running the TypeScript check and production frontend build. It
produced `src-tauri/target/release/modelvault.exe`, 24,331,776 bytes, with
ProductVersion and FileVersion `1.2.0`. The SHA-256 is
`221f333e6be95bb2d2fc1a30fb8fe64856174e4687cf57ff669ba7c250c607ea`. The
existing OpenCascade `path`/`crypto` externalization notices and Vite large-
chunk warning remain. This verifies a no-bundle Windows build only. It does
not verify launching the application, clean installation, upgrades, rollback
or WebView2 runtime behavior. `Get-AuthenticodeSignature` reported
`NotSigned`. NSIS/WiX executables are absent, so no installer was generated.

The implementation source remains at `23e2d1f`; the preceding documentation
checkpoint is `dd2eb44`. The new executable is a local ignored build artifact,
not committed. Continue with remaining feasible A3/A4 acceptance, then assess
the provisional A5 baseline without claiming production readiness.

## A3 mapped-share permission-denial recovery, 2026-12-16

The opt-in Windows test
`file_operations::copy::tests::network_destination_permission_denial_is_journaled_and_retryable`
uses a local synthetic source and a unique destination folder under the
authorized test share. It applies a temporary deny-write ACL only to that new
destination folder. The real copy operation returns a failed journal item and
creates no destination while preserving the source. The test restores the
folder's inherited ACL, retries the copy, verifies the bytes, undoes only the
copy and removes the fixture folder. Cleanup ran successfully with no leftover
folder.

The focused ignored test passed twice. The full locked offline Windows Rust
suite passed 116 tests with 0 failures and 5 ignored diagnostics. All-target
Cargo check, Clippy, rustfmt and `git diff --check` passed. Clippy reported the
same seven existing warnings and no warning from the test. The test is
committed as `33e831e`. Remaining A3 gates include whole-share loss, blocked OS
reads, concurrent remote writers and real disk-full behavior. Continue A4
release review and assess A5 only after the remaining feasible core gates are
addressed.

## A3 competing-writer copy race, 2026-12-16

Commit `2e8b928` adds a deterministic test seam immediately before the
production exclusive destination create. The regression simulates another
writer creating the reviewed destination after the catalog check. The atomic
create fails, the competing bytes remain unchanged, the copy journal requires
review, hash review rejects the unrelated output, and an explicitly removed
conflict can be retried and undone without changing the source. The focused
test passed, and `cargo test --locked --offline --manifest-path
src-tauri/Cargo.toml --all-targets -- --test-threads=2` passed 117 tests with
5 opt-in diagnostics ignored. Rust formatting, all-target check and Clippy
passed. Clippy retained seven existing warnings.

The mapped-share permission regression was extended to inject the same
competing-writer race within a uniquely named destination folder. That
combined opt-in test could not run in this execution environment because
Windows returned network access denied while creating its unique fixture
folder. No existing share content was opened or changed. The earlier
permission-denial, retry and undo run remains recorded at `33e831e`, but the
new network-writer extension is unverified.

`npm.cmd run tauri -- build --no-bundle` passed after the source change and
rebuilt version 1.2.0. The executable is 24,332,288 bytes with SHA-256
`b416ca786fb0fec6a4dfce888e563505720938a810e20a689c1a139b054226bd` and is
unsigned. NSIS/WiX, installer and application-runtime gates remain open.
Continue with feasible A3/A4 core validation, then reassess the provisional
A5 baseline. GitHub synchronization remains paused under the earlier
Auto-review denial.


## A2 Windows portable-prefix matching, 2026-12-16

Commit 9ec72d8 changes portable metadata path remapping to compare path components using Windows case-insensitive matching while preserving the imported suffix spelling. Component comparison retains path boundaries, and parent-directory escape rejection remains active. Regressions cover drive and directory case differences, Unicode case, similarly named sibling folders, relative prefixes, unpaired mappings, and parent escapes. The focused path-remapping suite passed all four tests.

The locked offline all-target Windows Cargo suite passed 119 tests with 0 failures and 5 opt-in diagnostics ignored. All-target Cargo check, Clippy, rustfmt, and git diff --check passed. Clippy retained seven existing warnings. npm.cmd run tauri -- build --no-bundle completed successfully after the source change and invoked the TypeScript and Vite production build. Version 1.2.0 modelvault.exe is 24,281,600 bytes, SHA-256 5df9f586101d50e64b2df28be0e4bc8552ae2e03edb515bc3fff8db92a956c44, and unsigned. NSIS/WiX, installer, runtime, and upgrade gates remain open.

The case-insensitive source-prefix behavior is implemented and locally verified. Exact database lookup still uses the remapped path string, so catalogs whose stored suffix casing differs from the imported suffix need further review. Continue the remaining A2 runtime and metadata lifecycle gates, then finish A3/A4 and reassess A5. GitHub synchronization remains paused under the prior Auto-review decision.


## A2 companion relationship access, 2026-12-16

The companion viewer, unlink command and label editor now require the owning asset ID alongside the companion ID. This prevents a stale or mismatched UI action from reading or changing another model's linked record. Unlink removes only the catalog relationship and leaves the underlying document or image untouched. Regression tests cover owner-scoped read, edit and unlink, valid operations and the label byte limit.

The source increment is committed locally as `48fa5806355022dbe35c34905ce32703ba7f90f4` on `codex/meshory-development`. Frontend tests passed 79 tests across 26 files. `npm.cmd run build` and `npm.cmd run check:ipc` passed. IPC validation reported 170 registered commands, 142 literal frontend calls and 195 checked payloads, with five closed-union helper calls still requiring manual review. Locked offline all-target Rust tests passed 122 tests with five opt-in diagnostics ignored. All-target Cargo check, `cargo fmt --check`, Clippy and `git diff --check` passed. Clippy reported the same seven existing warnings. `npm.cmd run tauri -- build --no-bundle` passed and produced version 1.2.0 `modelvault.exe`, 24,323,072 bytes, SHA-256 `ee857b17d7554455533c309ad954023e0fcddb253d26447f69dd64886f11ba07`, Authenticode `NotSigned`. Existing Vite OpenCascade externalization and large-chunk warnings remain. No installer was generated.

The dedicated network fixture location could not be accessed by this execution environment during the prior extended competing-writer test, before a fixture was created. No existing library files were read or changed. The mapped-share ACL and archive checks recorded in prior checkpoints are separate earlier evidence and do not validate this new race extension. This blocker is recorded without the private share path.

Continue A2 with exact stored-path case reconciliation and companion/sidecar lifecycle coverage, then address the remaining A2 acceptance and A3/A4 gates. Do not claim the provisional v1.x baseline or installer/runtime readiness. Stage B remains provisional under the roadmap's A5 ordering.


## A2 portable import path reconciliation, 2026-12-16

Portable JSON import now matches existing Windows catalog paths case-insensitively when an exact indexed path misses. It first runs indexed exact lookups. If any unmatched absolute paths remain, it streams the catalog locations once and compares normalized path components. Multiple model IDs with the same Windows-style path are reported as ambiguous and rejected. Input records that differ only by path case are treated as duplicates. Relative paths retain exact-match behavior. This avoids per-record full-catalog rescans and never updates metadata for an ambiguous target.

The source implementation and three Windows-only regression tests are committed as `4b5dd20b770b7e9837aafea264e4c1f515506f16`. The tests verify suffix case mismatch applies metadata to the intended model, ambiguous case-insensitive catalog rows reject the import without changes, and duplicate records differing only by case are rejected without changes. The focused portable-import suite passed all five tests. The full locked offline all-target Rust suite passed 125 tests with five opt-in diagnostics ignored. All-target Cargo check, Clippy, rustfmt and `git diff --check` passed. Clippy reported the same seven existing warnings. Frontend tests passed 79 across 26 files, IPC/CSP checks passed, and `npm.cmd run tauri -- build --no-bundle` completed. The version 1.2.0 executable is 24,433,152 bytes, SHA-256 `bb24804e983c62030940a2efc4ccc5ff57b4cd1d7b62917d83225a9f556bd598`, and unsigned. Vite emitted its existing OpenCascade externalization and large-chunk warnings. No installer was generated.

Continue Stage A2 with sidecar and portable relationship lifecycle gaps, and review remaining local/UNC, offline, malformed-input and large-catalog acceptance. Do not advance the stable-baseline status. Stage B remains provisional until feasible core regression gates are resolved.


## A2 reversible relocation metadata merge, 2026-12-16

Relocation metadata consolidation now shares the durable before/after snapshots used by duplicate-review copies. The original target's favorite, description, notes, tags, collections and project memberships are captured before merge, conflicts continue to preserve target values, and the source asset remains unchanged. Each applied merge is visible in a history panel on the relocation screen. Undo requires explicit confirmation and restores the previous target snapshot only when it still equals the recorded post-merge state and no later merge to that target remains. A later user edit blocks undo without changing the edited metadata.

The source is committed as `aee71dd` on `codex/meshory-development`. Targeted metadata-history tests passed three tests, including source preservation and rejection of undo after a later edit. The full locked offline all-target Rust suite passed 127 tests with five opt-in diagnostics ignored. All-target Cargo check, Clippy, rustfmt and `git diff --check` passed. Clippy retained the same seven existing warnings. Frontend tests passed 79 tests across 26 files, the TypeScript/Vite build passed, and IPC/CSP checks passed with 170 registered commands, 142 literal frontend commands, 197 checked payloads and five helper-call groups left for manual review. The Tauri no-bundle Windows build completed and produced version 1.2.0 `modelvault.exe`, 24,414,720 bytes, SHA-256 `8f3e81ee3f3e342bd34cfbc938ea17d79112f611cdcd7733f3b313ff7d9c98ef`, Authenticode `NotSigned`. Existing Vite externalization and large-chunk warnings remain. No installer was generated.

The earlier network fixture access limitation remains relevant only to the mapped-share race extension. No network test was run for this metadata increment. Continue A2 sidecar, local/UNC, offline, malformed-input and large-catalog gaps, then proceed through A3/A4. Keep A5 provisional and Stage B expansion queued behind feasible core acceptance.


## A2 conservative relocation eligibility tests, 2026-12-16

Test-only commit `7a6fa95b6dd590cc751d02723bbd5b8246828a2b` adds in-memory database tests for the reconnect pair eligibility used by manual relocation. They verify matching indexed identity across enabled roots and reject changed content hashes, changed sizes, unsupported archive format, disabled source, active scan, and assets with multiple file locations. The focused suite passed three tests. The full locked offline all-target Cargo suite passed 130 tests with 0 failures and five opt-in diagnostics ignored. All-target Cargo check, Clippy, rustfmt and `git diff --check` passed. Clippy reports the same seven warnings.

This was a test-only increment. No frontend or production Rust code changed, so the previously successful frontend suite and no-bundle build at `aee71dd` remain the latest source-build evidence. Live filesystem reconnect and undo still need runtime acceptance, and the share-backed diagnostics remain unavailable in this execution environment. Next inspect `thumbnail_jobs.rs`, `Thumbnail.worker.ts` and their consumers to determine whether external OBJ material or texture changes can leave a persisted background thumbnail visible. Add cache-identity invalidation tests or document and enforce that stale entries are never displayed. Then continue the remaining local/UNC, offline, malformed-input, large-catalog and A3/A4 gates.


## A2 visible filesystem OBJ cache policy, 2026-12-16

Commit `0abc566a6e346a599f457a84871cfb61953a2e01` centralizes the decision to
reuse a thumbnail cache entry. A visible filesystem OBJ card never reads an
in-memory or persistent geometry-only preview. It continues through the
bounded OBJ companion loader, and its sidecar-aware render is not persisted.
Off-screen background OBJ jobs, archive-member cache keys and other formats
retain their existing behavior. Existing background OBJ cache entries may be
stale after an MTL or texture change, but the visible filesystem card path does
not consume them.

On Windows with Node.js 26.15.0, `npm.cmd test -- --reporter=dot` passed 80
tests across 26 files. The Tauri no-bundle build reran the TypeScript/Vite
production build and succeeded. IPC/CSP checks passed with 170 registered
commands, 142 literal frontend commands, 197 checked payloads and five helper
call groups left for manual review. STEP and IGES smoke checks each loaded one
mesh. The locked offline all-target Cargo suite passed 130 tests, with five
opt-in network and benchmark diagnostics ignored. Cargo check, Clippy,
`cargo fmt --check` and `git diff --check` passed. Clippy retained seven
existing warnings. The Python 3.12 Studio service suite passed 47 tests.

`npm.cmd run tauri -- build --no-bundle` produced the version 1.2.0
`modelvault.exe`, 24,414,720 bytes, SHA-256
`961b1b36b16aa7ce6e28e9081e4c353137852c67c97b110e8147b8fd44d27c9e`.
Authenticode status is `NotSigned`. The generated local pytest temporary
files were removed after the run. The approved network test share was not
accessed in this isolated execution environment, so no new share-backed test
result is claimed. Continue A2 offline, malformed-input, sidecar lifecycle and
large-catalog acceptance, then close feasible A3 and A4 gates. A5 remains
provisional and Stage B expansion remains queued.


## A2 OBJ background job eligibility, 2026-12-16

Commit `0e5a33ab164715c7f8f3716ee0dafb040b8f2c7b` removes filesystem OBJ
locations from background thumbnail candidates and shared thumbnail-worker
eligibility. Visible filesystem OBJ cards already load supported MTL and image
sidecars on demand and bypass geometry-only cache entries. Archive OBJ members
are filtered from background archive sweeps because their previews also need
the sidecar-aware path. The settings panel now describes this behavior. Other
worker-supported formats retain background generation.

On Windows, `npm.cmd test -- --reporter=dot` passed 82 tests across 27 files.
The production TypeScript/Vite build, IPC/CSP checks, STEP/IGES smoke checks,
all-target locked offline Rust tests, Cargo check, Clippy, rustfmt and
`git diff --check` passed. Rust reported 131 passed and five opt-in diagnostics
ignored. Clippy retained seven existing warnings. The Rust regression verifies
that the background candidate query omits OBJ while retaining STL. Frontend
tests verify OBJ worker exclusion and worker support for STL, PLY and OFF.

The Tauri no-bundle build produced version 1.2.0 `modelvault.exe`,
24,414,720 bytes, SHA-256
`996af382b8b2752da071e673e686a5f306468d6199fe76fc3822569cad999303`.
Authenticode reports `NotSigned`. The 47-test Studio service suite passed in
the preceding A2 cache-policy increment and was not rerun because this change
does not touch the service. The precise next task is A2 validation of offline
roots, malformed inputs, sidecar lifecycle and large catalogs, followed by
remaining feasible A3/A4 acceptance. A5 remains provisional.


## A2 model-version relationship lifecycle, 2026-12-16

Commit `8dcb37079ac45cba15fbc0e80778f7c284468df4` factors version-link
operations through tested database helpers. Two regressions verify self-link,
missing-model and over-200-byte label rejection, upserted label changes without
duplicate rows, directional unlink, and cascade cleanup when a linked asset is
deleted.

The focused `power::version_relationship_tests` passed two tests. The full
locked offline all-target Rust suite passed 133 tests, with five opt-in
diagnostics ignored. All-target Cargo check, Clippy, `cargo fmt --check`, and
`git diff --check` passed. Clippy retains seven existing warnings. The 82-test
frontend suite and 47-test Studio service suite were not rerun for this
Rust-only increment. `npm.cmd run tauri -- build --no-bundle` reran the
TypeScript/Vite production build and produced the version 1.2.0 executable,
24,422,400 bytes, SHA-256
`432721ec5995a906243d415ae9bfa56e7080c51e2ec079b5337d63fb558121a2`.
Authenticode reports `NotSigned`. Continue A2 offline-root, malformed-input,
sidecar lifecycle and large-catalog validation. Keep A3/A4 release gates open,
and do not advance A5 or Stage B.

## A2 companion-file preservation and scale/network checks, 2026-12-16

Commit `ed60fd2` adds a synthetic companion-file regression. It rejects unlink
through a different owner asset, permits the valid relationship unlink, and
checks that the underlying fixture bytes still exist unchanged. An RAII guard
removes only the exact temporary file it created. Three focused companion
relationship tests passed. The full locked offline all-target Rust suite
passed 134 tests with five opt-in diagnostics ignored. Cargo check, Clippy,
`cargo fmt --check`, and `git diff --check` passed. Clippy retains seven
existing warnings. This test-only increment did not change production code,
so the 82-test frontend suite, 47-test service suite, and no-bundle build at
`8dcb370` remain the latest applicable frontend/service/build evidence.

With explicit authorization, the existing ignored archive, scanner, and copy
tests ran against a dedicated synthetic network test folder. The archive test
replaced a 32 MiB archive while preserving size and timestamp, changed its
member name/content, and verified hash, thumbnail, and member-cache
invalidation. Replacement plus reindex took 4.290 seconds. Its unavailable
path, reconnect, and cancellation assertions passed. The 8 MiB scanner test
passed offline/reconnect and preserved catalog identity, taking 0.489
seconds. The 16 MiB copy-journal test passed unavailable-source recovery,
interrupted partial-output review, verified retry, source preservation, and
undo. Copy and checksum verification took 2.654 seconds. Tests cleaned their
uniquely named synthetic folders. These timings include test setup and mapped
filesystem effects and are not general network performance guarantees.

The repository's Node SQLite catalog benchmark also completed at 10k, 100k,
and 500k synthetic records on Node 26.15.0. Insertion took 0.445, 5.690, and
29.576 seconds, with database sizes 2.6, 24.4, and 124.4 MiB. At 500k, count,
first-page, last-page, substring, and `quick_check` queries took 0.035,
0.001, 0.032, 0.117, and 0.560 seconds. The script used an isolated database
and removed its temporary directory. These measurements do not substitute for
application UI, memory, startup, or representative library measurements.

Next, finish A2 format/sidecar lifecycle and worker recovery review, then
continue the remaining A3 fault cases and A4 release validation. Keep A5
provisional and Stage B expansion queued until Stage A is complete.

## A2 stale-thumbnail and sidecar cache correction, 2026-12-16

Commit `13aef584aea9dbf4b93dd610cd165ee4e59c3a81` fixes two stale-preview
paths. Source scanning now compares the current SHA-256 against the stored
location hash even when geometry fingerprints are absent, and clears generated
thumbnails and retry failures when content changed without a size or timestamp
change. A new regression creates a cached thumbnail without geometry cache
rows, replaces the bytes at identical size and modification time, rescans, and
verifies the old digest, thumbnail and retry state are discarded.

Visible filesystem OBJ, glTF, GLB and FBX cards now load supported sidecars on
demand and neither reuse nor persist geometry-only thumbnail entries. Archive
members continue to use the archive SHA-256 cache identity. Background
thumbnail SQL now returns only STL, PLY and OFF, the formats supported by the
geometry worker. Legacy cache rows for sidecar formats may remain stored but
are not read by visible cards. A same-metadata worker completion racing with a
rescan has not yet been tested, so cached worker-result publication remains an
open cache-consistency gate.

On Windows with Node 26.15.0, the full frontend suite passed 82 tests across
27 files. The production frontend build passed, followed by IPC/CSP checks
(170 registered commands, 142 literal calls, 197 payloads and five dynamic
groups for manual review) and STEP/IGES checks that each loaded one mesh. The
locked offline all-target Rust suite passed 135 tests with five opt-in
diagnostics ignored. All-target Cargo check, Clippy, rustfmt and
`git diff --check` passed. Clippy retained seven existing warnings. The
47-test Studio service suite was not rerun because its source was unchanged.

The no-bundle Windows Tauri build completed in release mode and produced
`src-tauri/target/release/modelvault.exe`, version 1.2.0, 24,424,448 bytes,
SHA-256 `dac25fb2bb0bcacfb7d6a9599ef560e9044600c4e9c7a93657a0dbe9309530b6`.
Authenticode reports `NotSigned`. No installer was produced.

The authorized synthetic mapped-folder SHA-256 diagnostic read a 33,554,572
byte ZIP fixture three times at each buffer size. The 64 KiB median was
0.087384 seconds (366.20 MiB/s), with run times 0.440748, 0.086487 and
0.087384 seconds. The 1 MiB median was 0.099624 seconds (321.21 MiB/s), and
the 4 MiB median was 0.097512 seconds (328.17 MiB/s). The large first-to-later
64 KiB difference indicates warm-cache or variable-latency effects, so this
does not establish cold network throughput. The Rust 32 MiB unchanged-archive
verification regression measured 1.483 seconds in the Windows test profile.
These measurements do not justify changing the 64 KiB production buffer and
are not release-grade application or representative-library timings.

The exact next task is to add a deterministic regression for a thumbnail
worker result that completes after same-size/same-timestamp content changes
and a scan invalidates the cache. Then continue the remaining A2 format,
sidecar and worker recovery acceptance before feasible A3/A4 tasks.

The branch remains local. No push or alternative publication route was
attempted. The earlier Auto-review denial for the audit-document upload still
requires explicit security/repository review before any synchronization.

## A2 stale background-worker result and archive retry follow-up, 2026-12-16

Source commit `9fd7842` adds migration 027 with a persisted thumbnail revision
per file location. Scanner content invalidation advances the revision before
removing derived cache state. Background filesystem thumbnail candidates
include the revision, and cache insertion checks the current location, asset,
format, metadata and revision in the same SQLite transaction. A deterministic
Windows regression captures a worker candidate, replaces bytes while
preserving size and timestamp, rescans, and confirms a late thumbnail write
and retry failure are rejected. A fresh candidate can be stored successfully.
Backup restore validation now accepts schema 27, and the full migration matrix
plus the v18 upgrade regression pass.

Follow-up source commit `0223d8a` preserves archive-thumbnail retry tracking
under its existing archive metadata key. The focused regression confirms
archive failures are recorded, suppress a retry during the backoff period and
clear on success. Scheduler status recognizes both current filesystem
revision keys and archive keys.

The focused thumbnail-job group passed three tests. The full locked offline
all-target Rust suite passed 137 tests with five opt-in diagnostics ignored.
All-target Cargo check, Clippy, rustfmt and `git diff --check` passed. Clippy
retains seven pre-existing warnings. Frontend tests passed 82 tests across 27
files. The TypeScript/Vite build, IPC/CSP checks, STEP/IGES CAD checks and
47-test Studio service suite passed. Studio tests first encountered four
`FileNotFoundError` failures when pytest used the sandbox system temp path.
Rerunning with a disposable repository-local pytest base passed all 47 tests,
and that fixture directory was removed.

The Windows no-bundle Tauri release build passed. The resulting unsigned v1.2.0
`modelvault.exe` is 24,448,512 bytes with SHA-256
`dec9df1eb66ddd46c1cdbb2671ba15411dc0ec61a950321419896ce438488a86`.
Authenticode status is `NotSigned`. No installer was generated. Network
fixture results remain as recorded in the prior increment and were not rerun
for this thumbnail-only code change.

The background service race is covered. The separate visible interactive
worker preview still uses its metadata-only key and needs an equivalent
in-flight cache-invalidation regression. Then continue remaining A2 format,
sidecar, offline-root and worker recovery acceptance, followed by feasible A3
and A4 gates. Keep A5 provisional and defer further Stage B implementation
until core regression gates close.

### Visible filesystem thumbnail revision propagation, 2026-12-16

Source commit `bd14448deb1718545b9b390f91bc1a3690601b82` carries
`location_id` and `thumbnail_revision` through library-page, search-library
and duplicate-review model responses. Frontend filesystem preview keys now
match the backend `filesystem-v3` key shape and include the location revision.
The thumbnail component reruns when the revision changes. The cache writer
already rejects a completed render whose key no longer matches the current
database revision, so visible interactive workers cannot republish a stale
thumbnail after a detected content replacement and rescan.

Two frontend regressions verify backend/frontend key shape and revision
changes. A Rust regression exercises `search_library` and confirms it returns
the file-location ID and current revision. The full locked offline all-target
Rust suite passed 138 tests with five opt-in diagnostics ignored. Frontend
tests passed 84 tests across 27 files. The TypeScript/Vite build, IPC/CSP,
STEP/IGES checks, all-target Cargo check, Clippy, rustfmt, and whitespace
checks passed. Clippy retains seven pre-existing warnings. The 47-test Python
Studio service suite passed with the repository-local pytest base described
above.

The latest no-bundle Windows build produced unsigned v1.2.0
`src-tauri/target/release/modelvault.exe`, 24,449,536 bytes, SHA-256
`b3e4ae60925ac72725424896110472a8a22cc7cce26f1d5ce5e60b5714650d5a`.
No installer was generated. The next A2 task is to propagate the archive
index source hash through library search, inspector entries and all preview
models so workers cannot publish stale archive results under metadata-only
keys. Add hash-propagation and late-result regression coverage. Continue
afterward with remaining format, sidecar, offline-root and malformed-library
acceptance.

### Archive preview and background retry content identity, 2026-12-16

Source commit `3538a6415342d67bc138ac0c43657dddd3ca9d9e` carries the indexed
archive SHA-256 through library search, archive-inspector entries, direct
single-member opens and visible archive thumbnails. A shared preview-model
helper keeps member name, format, index and source digest aligned across these
routes. Viewer effects reload when archive content identity changes, while
matching already-indexed identities avoid redundant archive hashing.

Background archive thumbnail retries now use an archive-content key whenever
an indexed digest is available. The candidate query and failure display ignore
failures from an earlier archive digest. Recording a worker failure requires
the digest to still match the current index. The thumbnail cache writer also
rejects a late archive thumbnail after reindexing. Regressions cover library
digest propagation, metadata-mismatch suppression, same-index member identity
changes, stale thumbnail writes, stale failure rejection and current-content
retry behavior.

The final frontend run passed 87 tests across 28 files. The TypeScript/Vite
build passed as part of `npm.cmd run tauri -- build --no-bundle`, which built
the v1.2.0 Windows application. Static IPC/CSP checks passed with 170 commands
and 197 payloads checked, leaving five dynamic groups for manual review. STEP
and IGES smoke tests each loaded one mesh. The locked offline all-target Rust
suite passed 140 tests with five opt-in diagnostics ignored. All-target Cargo
check, Clippy, rustfmt and whitespace checks passed. Clippy retains seven
pre-existing warnings. The 47-test Studio service suite result is from the
prior increment and was not rerun because this change touched no service code.
The application executable is unsigned and measures 24,454,144 bytes with
SHA-256 `629adf31a49eaae7b3d61a355222fb008b7d56c29c015314cb4cf3ec7c408d66`.
No installer was produced.

The synthetic network fixture folder approved for this assignment was not
available to this execution shell, so no network-root test ran in this
increment. Earlier synthetic archive-cache, reconnect and copy-journal tests
remain evidence from prior increments. The next task is to inspect the
remaining advertised format and sidecar acceptance gaps, then validate
offline roots, malformed library trees, background worker recovery and large
catalog behavior under A2. Continue through A3 and A4 afterward. Keep A5 and
the release posture open until the full acceptance gates have evidence.

### Archive preview format coverage, 2026-12-16

Source commit `f5c232d7a16514cfed0e7a74a49195c54d87cd5f` expands archive
preview access. Gallery archive thumbnails now include glTF and FBX, using the
existing bounded, source-hash-verified companion readers. A single-model
archive opens whenever its format is supported by the viewer and its member is
safe and within the existing 64 MiB preview limit. The archive inspector now
offers explicit on-demand preview actions for supported formats outside the
automatic thumbnail set, including STEP and IGES. CAD remains on demand so
inspecting an archive does not eagerly start multiple CAD workers. Automatic
archive thumbnails stay limited to four eligible members.

The new Vitest cases cover case-insensitive glTF/FBX thumbnail selection and
exclude CAD from automatic archive thumbnails. The full frontend suite passed
89 tests across 28 files. TypeScript and the production Vite build passed after
a build check caught and prompted correction of a missing `supported` import.
Static IPC/CSP checks passed with 170 commands, 197 literal payloads and five
dynamic helper groups requiring manual review. STEP and IGES smoke checks each
loaded one mesh. The no-bundle Windows Tauri build passed at version 1.2.0 and
produced a 24,454,144-byte unsigned executable with SHA-256
`254868616d50af4a88bc2b0b051d3c972c00224776cae06674fe99bc71bab10b`.

No Rust source changed in this increment and the full Cargo suite was not
rerun. Its latest recorded result remains 140 passed and five opt-in diagnostics
ignored. The Studio service suite was also not rerun. The mapped network test
folder was unavailable in this shell, and no share tests ran. Next continue A2
with malformed/offline library behavior, worker recovery and broader
organization acceptance. Keep A3, A4 and A5 gates open.

### Archive glTF companion integration regression, 2026-12-16

Test commit `1c4161b7b9469e5eaa49087b3b8d5a9b68b2fad1` adds a browser-event
shim scoped to the Vitest file and a minimal archive glTF triangle whose binary
buffer comes from the archive companion batch. The regression confirms the
viewer produces one Three.js mesh and requests the buffer with the archive
member index and verified source SHA-256. This exercises actual loader and
companion integration in addition to format-selection coverage.

The complete frontend suite passed 90 tests across 28 files. TypeScript and
the production build passed. The no-bundle Windows build and IPC/CAD checks
remain the results from the preceding implementation commit because this
increment changed test code only. No Rust source changed and the Cargo suite
was not rerun. The exact next task remains A2 validation of malformed/offline
library roots and background worker recovery.

### Malformed archive behavior during source scans, 2026-12-16

Test commit `f8b4876` adds a synthetic library scan containing one valid STL
and one truncated ZIP. The scan completes, retains both file locations, keeps
the valid model available, leaves archive index state unpublished, and writes
a diagnostic warning for the malformed archive. The malformed archive does
not prevent neighboring models from appearing in the catalog.

The focused regression passed. The full locked offline all-target Windows
Rust suite then passed 141 tests with five opt-in diagnostics ignored. All-
target Cargo check and Clippy passed; Clippy continues to report seven
pre-existing warnings. Rust formatting passed after rustfmt corrected one
assertion layout. The new test does not change production code, so the existing
no-bundle executable remains the one built at `f5c232d`. No share or Studio
service checks ran in this increment. Continue A2 with offline or unreadable
root state, worker recovery, broader organization coverage and large-catalog
application measurements.
### Cancelled scans preserve unvisited catalog locations, 2026-12-16

Test commit `4e440bbaea6520b4f0e8e7514f311f68a8e232b0` adds a scan job
already marked cancelling, an existing available catalog entry that the scan
has not visited, and a new model file. The scan finishes as cancelled, leaves
the prior entry available and does not index the unvisited file. This protects
the catalog from interpreting cancellation as a complete scan.

The focused regression passed. The full locked offline all-target Rust suite
passed 142 tests, with five opt-in diagnostics ignored. Rust formatting, all-
target Cargo check and Clippy passed. Clippy reported seven pre-existing
warnings. This increment changed tests only, so the production binary remains
the unsigned version 1.2.0 build from `f5c232d`. The next A2 task remains
offline/unreadable library acceptance and background worker recovery.
### Current frontend dependency advisory check, 2026-12-16

`npm.cmd audit --offline --audit-level=high` ran against the checked-in lock
and local advisory cache and returned `found 0 vulnerabilities`. No package
files changed. This does not replace the Node 22 GitHub Actions validation,
which cannot be run from the local branch while synchronization remains
blocked.

### Reconnect cache invalidation and thumbnail retry, 2026-12-16

Source/test commit `8ed0a9eed89b6b27e83613c58f17229a7f482eab` removes an
availability-state filter from same-metadata content verification. A model
that reappears after being marked unavailable is rehashed before derived
geometry and thumbnail caches are reused. If its bytes changed while size and
timestamp remained the same, the source digest changes and stale fingerprints,
analysis failures, thumbnails and thumbnail retry records are invalidated.
When the catalog had marked the location unavailable and the bytes are
unchanged, a successful re-observation clears prior thumbnail failures so
bounded background work can try again.

The two focused scanner regressions passed. The full locked offline Windows
Rust library suite passed 143 tests with five opt-in diagnostics ignored.
All-target Cargo check, Clippy, Rust formatting and whitespace validation
passed. Clippy reports seven existing warnings. No frontend or Studio service
code changed, and those suites were not rerun. The user-approved network test
folder was not mapped in this execution shell, so no network fixture was
created or read. The latest no-bundle executable remains the unsigned
version 1.2.0 build from `f5c232d`.

Next continue A2 with unreadable nested-directory and background-thumbnail
restart/retry acceptance. Then proceed through remaining A3 and A4 work,
keeping A5 provisional and Stage B incomplete until its prerequisites and
per-tool acceptance evidence are met.

### A2 unreadable scan and thumbnail restart recovery, 2026-12-16

Test commit `647996fb73edbe57b2d40c97f37877b12c6afd17` injects a
`PermissionDenied` result at the nested-directory read boundary. The scan
records an error, ends as partial, and preserves the previously indexed model
as available. A Windows ACL probe was not treated as evidence because the
running process could still enumerate the test directory after the deny rule
was applied. The regression uses deterministic I/O injection instead. Real
filesystem ACL enforcement remains unverified.

Test commit `5c18a5209fbc16423c3ea796b3453920badc787e` verifies that thumbnail
work with no persisted result remains eligible after closing and reopening the
catalog database. The desktop mounts the background thumbnail service on
startup, so its sweep can rediscover the candidate. This verifies catalog
eligibility, while abrupt app termination and actual WebView worker restart
remain runtime checks.

The full locked offline all-target Windows Rust suite passed 145 tests, with
five opt-in diagnostics ignored and no tests in the binary target. All-target
Cargo check, Clippy, rustfmt and whitespace validation passed. Seven existing
Clippy warnings remain. No frontend or service source changed. A subsequent
no-bundle build at test commit `5c18a52` passed and produced the unsigned
v1.2.0 executable at `src-tauri/target/release/modelvault.exe`, 24,446,464
bytes, SHA-256 `1825eebe68a53859164a2f57da6f4cfef774c227a34314b4f0fe299c7a8ee9dc`.
Authenticode reports `NotSigned`, and no installer was produced.

Next A2 work is real network-root and whole-share outage acceptance on the
approved fixture location when it is mapped in the execution environment,
followed by remaining A3/A4 gates. The latest execution shell exposed only
the local filesystem volume, so this increment used no network fixture.


### Frontend and Studio service revalidation, 2026-12-16

At test commit `5c18a52`, `npm.cmd test -- --reporter=dot` passed 90 tests across 28 files. The `studio-service/.venv/Scripts/python.exe` interpreter reported Python 3.12.16, and `studio-service/.venv/Scripts/python.exe -m pytest studio-service/tests -q --basetemp=studio-service/.pytest-tmp` passed all 47 tests in 89.69 seconds. The temporary pytest directory created for this run was removed.

The shell-level `python.exe` resolves to an inaccessible Windows Store launcher. The project virtual environment works, so no installation was needed. The Tauri no-bundle command on the same commit also reran the TypeScript/Vite production build and completed the optimized Windows build. The frontend and service tests were executed separately.

### A3 copy verification and interrupted recovery, 2026-12-16

Source commit `aa1195cc428499517581c96d259d9b86afa621c6` adds a regression that changes source bytes after review and after the pre-copy verification read, while preserving both file size and modification timestamp. The streamed digest rejects the copied output and the journal leaves it in review. Commit `ee797e1c8be5a51923b325c628a4eba113c80dbb` adds a second regression that simulates process interruption after a partial destination write, reopens the persistent catalog, rejects the unverified output, then retries and undoes after that output is explicitly removed. Both tests use isolated disposable fixtures.

The focused tests passed. The complete command
`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=1`
passed 147 tests with five opt-in diagnostics ignored. It ran with
`CARGO_PROFILE_TEST_DEBUG=0` and `CARGO_INCREMENTAL=0`. All-target Cargo check
and Clippy passed with the same seven existing warnings. Rust formatting and
`git diff --check` passed.

The current-source `npm.cmd run tauri -- build --no-bundle` passed, including
the TypeScript check, Vite production build and optimized Windows executable.
The output is version 1.2.0, 24,446,464 bytes, SHA-256
`0C2685811196E0814B496E68325865BC0765A4A381CE918BBEC53D3C7FA37FC2`, and
Authenticode reports `NotSigned`. The known OpenCascade browser-externalization
and large-chunk warnings remain. No installer was produced. The current
execution shell does not expose the user-approved network fixture directory,
so the opt-in network-root archive, scanner, and copy tests remained ignored.

Next continue the remaining A2 operational and scale gates, then A3 network,
permission, disk-full and broader organization acceptance. Keep A4/A5 open
until release and runtime evidence is collected. Do not publish the local
branch while the prior Auto-review denial remains unresolved.

### A2 bounded exact-duplicate hashing, 2026-12-16

Source commit `bf4c8d1759c5e2f25a52d02250678416e5e1e5bf` changes exact-duplicate hash work from one unbounded candidate vector to ordered pages of at most 256 rows. The run captures a maximum location ID before processing so later inserts remain for the next run. The catalog lock is released between page reads and file hashing. Persisting a result now requires the candidate's path, size, timestamp, and available state to remain unchanged, preventing a hash computed for an earlier path from being attached after a relocation.

The new regressions create 520 same-size catalog candidates and verify page sizes of 256, 256, and 6, ordered IDs, exclusion of an already-hashed and unavailable row, and exclusion of a later ID above the run's ceiling. Another test verifies a catalog path changed during hashing cannot receive the earlier digest. The focused tests passed.

With `CARGO_PROFILE_TEST_DEBUG=0` and `CARGO_INCREMENTAL=0`, the full locked offline all-target Windows Rust suite passed 149 tests with five opt-in diagnostics ignored. All-target Cargo check, Clippy, `cargo fmt --check`, and `git diff --check` passed. Clippy reports six existing warnings, down from seven because the edited hash command was reformatted and its style warning disappeared.

`npm.cmd run tauri -- build --no-bundle` passed the current TypeScript/Vite and optimized Windows build. The version 1.2.0 executable is 24,448,000 bytes, SHA-256 `D9261D0328420D1B2338FEF5EA04A96524D1C4A3CDE6C4B57F8846D719E0F847`, and `Get-AuthenticodeSignature` reports `NotSigned`. OpenCascade externalization and large-chunk warnings remain. No installer was produced. Network-root diagnostics remain unrun because the approved fixture location is not available in this execution shell.

Next A2 work is large-library exact-hash runtime/cancellation measurement, reachable offline/reconnect testing, and background worker/runtime gates. Continue A3/A4 after the feasible A2 regressions, keeping production readiness and all Stage B completion claims open.
### A2 duplicate-size snapshot performance correction, 2026-12-16

Commit `a1a1d8c9f8ca2ab68cbdc9929298dfda1ffcf2be` completes the bounded candidate iteration by materializing duplicate sizes once into a temporary indexed table. The ID ceiling is captured before that snapshot, and candidate pages query the temporary table. This keeps memory per page bounded without rerunning the whole-catalog grouping query for each page. Cancellation and error unwinding drop the temporary table through a scoped guard. The focused paging and snapshot-cleanup regressions passed.

The full locked offline all-target Windows Rust suite passed 150 tests with five opt-in diagnostics ignored. All-target Cargo check and Clippy passed. Six pre-existing Clippy warnings remain. Rust formatting and whitespace checks passed.

The current-source no-bundle Windows Tauri build passed its TypeScript/Vite production build and optimized link. It produced a 24,445,952-byte version 1.2.0 executable with SHA-256 `BEC0BA9DAEEDC5525CB0812C870A9E8A19BEEE64FF8DA61AC944492824DA0CDD`. Authenticode reports `NotSigned`; no installer was generated. The approved network fixture directory was not visible in this shell, so share-based diagnostics remained unrun.
### Duplicate snapshot cleanup test, 2026-12-16

Test-only commit `e236c98d2fe58dfaafd79edc2408d5f4b5bef0fb` verifies that the temporary duplicate-size table exists inside the hashing worker scope and is removed when that scope ends. The focused regression and full locked offline all-target Windows Rust suite passed. The suite passed 150 tests with five opt-in diagnostics ignored. All-target Clippy, formatting and whitespace checks passed, with six pre-existing Clippy warnings. No application code changed after build commit `a1a1d8c`, so its recorded no-bundle Windows artifact remains the current application build.

### A1 exact duplicate hashing progress, 2026-12-16

Source/test commit `456f8a83d5e472ef18423fc3502432b301016653` adds a Tauri progress event for exact duplicate hashing. The initial candidate count uses the same duplicate-size snapshot and stable ID ceiling as paged processing. Updates carry processed, total, successful, failed and cancelled counts, emit at start/end and are throttled to roughly 150 ms during work. The React panel displays accessible status text and a bounded progress element. The Rust paging regression now also verifies the candidate count, and three Vitest cases cover progress text, accessibility, cancellation labels and bounds.

`npm.cmd test -- --reporter=dot` passed 93 tests across 29 files. `npm.cmd run build` and the `beforeBuildCommand` production frontend build passed with the existing OpenCascade externalization and large-chunk warnings. The full locked offline all-target Windows Rust suite passed 150 tests with five opt-in diagnostics ignored. Cargo check, Clippy, rustfmt, IPC/CSP checks and CAD smoke checks passed. Clippy retained six existing warnings. The no-bundle Tauri build produced an unsigned 1.2.0 executable, 24,363,520 bytes, SHA-256 `820D21A60ACD1D743CF770ABA5148EC7CC9028F411E285BD3DDC2BF6E3E6DB05`. No installer was generated. The approved disposable network location was unavailable in this shell. The next task is an application-level exact-hash timing and in-progress cancellation check, followed by remaining A2 offline/reconnect and worker-runtime acceptance.

### Exact-hash completion state and archive measurement, 2026-12-16

Source/test commit `bb83d37dc522b26d4dae694dfdf79c735eeaa1c8` distinguishes incomplete progress from a completed run and labels the denominator as the candidate count captured at start. A Rust serialization test verifies the event contract used by the React view. The focused contract test and all three progress-view cases passed. The full locked offline Windows suite passed 151 tests with five opt-in diagnostics ignored, and the frontend suite passed 93 tests across 29 files. Cargo check, Clippy, formatting, IPC/CSP, CAD and offline npm audit passed, with six existing Clippy warnings.

The focused `archive_catalog::content_tests::large_archive_is_streamed_and_unchanged_index_is_reused` regression passed. Its 32 MiB unchanged archive content verification measured 1.543 seconds in the Windows test profile. This is a test-fixture timing and does not measure the release build or network throughput. The no-bundle Windows build passed and produced an unsigned 1.2.0 executable, 24,363,520 bytes, SHA-256 `72B8B05AD096AE7A7D9B2571207B7A894EDD703B39894796BC2259B69BF88C17`. The next A2 task is app-level exact-hash timing and cancellation during active hashing; network acceptance remains blocked because the authorized location is not available in this shell.

### Exact-hash active cancellation regression, 2026-12-16

Source/test commit `bc7e8ebc5fddf9bfb6da303c1c06490fd3064621` isolates the worker loop behind an injectable hashing callback and progress publisher. The regression requests cancellation from within the candidate hash callback, verifies the partial candidate is not counted as processed, and confirms the final event is both cancelled and complete. The focused test passed. The full locked offline Windows suite passed 152 tests with five opt-in diagnostics ignored. The 93-test frontend suite, Cargo check, Clippy, formatting, IPC/CSP and CAD checks passed. Clippy retained six existing warnings. The Tauri no-bundle build passed and produced an unsigned 1.2.0 executable, 24,416,768 bytes, SHA-256 `951C8EB1743AB091C5611804A7A662AB4F7367C178E615928BADBE023A9A7481`. The 32 MiB archive fixture measurement remains 1.543 seconds in the test profile. Reachable network-root acceptance and real UI timing remain open.

## A2 exact-hash candidate paging benchmark, 2026-12-16

Test commit 2f166a3 adds an opt-in in-memory diagnostic using 500,000
synthetic catalog rows. It exercises the production duplicate-size snapshot,
candidate count and ordered 256-row paging helpers. The fixture contained
425,000 eligible rows and completed snapshot creation in 356 ms, candidate
count in 136 ms and page iteration in 750 ms across 1,661 batches. The
measurement excludes file-content reads and hashing, disk-backed SQLite,
concurrent desktop work and network storage. The fixture inserts only
synthetic records into an in-memory database.

The focused ignored diagnostic passed when explicitly selected. The regular
locked offline all-target Windows Rust suite passed 152 tests with six
opt-in diagnostics ignored. Rust formatting and git diff --check passed.
The exact commands and environment are recorded in validation-plan.md.

Environment discovery in this shell resolved Node.js 26.15.0, npm 11.21.3,
Rust/Cargo 1.100.1 and the installed Windows MSVC toolchain. The approved
network fixture drive is not mapped to this process, so no network files
were accessed. A2 live desktop event-bus cancellation, actual large-library
hash throughput, network outages, and remaining Windows runtime checks stay
open. The next task is to verify the event publication path in a permitted
desktop test environment, then continue outstanding A2/A3 failure cases.

## A2 Tauri progress event-bus smoke test, 2026-12-16

Source/test commit f3534c8 adds a Windows integration test using Tauri 2
MockRuntime. A registered listener received a serialized application event.
The production progress publisher is generic over Tauri Runtime, while its
event payload contract and worker cancellation remain covered by the unit
tests. This validates Tauri event dispatch in the test runtime. It does not
exercise WebView2 rendering or a live desktop cancellation interaction.

The first unit-test mock-runtime attempt terminated before the test runner
started because that executable lacked the Common Controls v6 activation
manifest required by linked tray dependencies. The smoke test now runs as an
integration target with a manifest embedded only into Windows test targets.
The production application manifest is unchanged.

The full locked offline Windows suite passed 152 unit tests, with six ignored
opt-in diagnostics, and one integration test. Cargo check, Clippy, formatting,
and whitespace checks passed. Clippy retained six pre-existing warnings.
The no-bundle Tauri build passed and produced an unsigned version 1.2.0
executable, 24,416,768 bytes, SHA-256
BE9500C0A9D30605DF691B5EF18F38FB5D75672408B2E10E39318B4D002E01A0.

Next, measure actual exact-hash worker throughput on synthetic local files,
then continue outstanding A2 and A3 acceptance. Actual WebView2 event
rendering, network fixtures, installer and release checks remain open.

## A2 duplicate-hash worker throughput diagnostic, 2026-12-16

Test commit bd89e8a adds an opt-in diagnostic that creates 256 synthetic
256 KiB files and processes all 64 MiB through the production exact-duplicate
worker and cancellable SHA-256 path. The fixture setup took 862 ms. In the
optimized Windows release test profile, hashing took 3.878 seconds,
approximately 16.50 MiB/s. The unoptimized test profile took 6.198 seconds,
approximately 10.33 MiB/s. The test verifies all hashes were saved, no
candidate failed, and the final progress event was complete.

These are single-run measurements on generated local files. The Windows file
cache may affect reads. They do not measure a cold disk, WebView2 overhead,
large-library scheduling or network-share throughput. The worker benchmark,
regular Rust suite, formatting and Clippy passed. The suite passed 152 unit
tests and one integration test, with seven opt-in diagnostics ignored.
Clippy retained six pre-existing warnings.

Next, validate cold local and reachable network throughput, then continue the
remaining A2 worker/runtime and A3 recovery acceptance. The network fixture
drive is still unavailable to this shell.

## A2 batch text validation and rollback, 2026-12-16

Source/test commit 06a4889d96afb624de319a14a2a792ca0263018f adds atomic batch description and notes edits. Requests validate size limits, a non-empty change, unique positive IDs and the existence of every selected asset before mutation. Appends and replacements retain existing behavior. A transaction rolls back earlier model edits if a later resulting value exceeds the metadata limit. Three focused tests passed for append/replace, deleted-model rejection and duplicate-ID or size-limit rollback.

The full locked offline Windows all-target Cargo suite passed 160 unit tests with eight opt-in diagnostics ignored and one Tauri MockRuntime integration test. cargo fmt --manifest-path src-tauri/Cargo.toml -- --check, all-target cargo check, and all-target Clippy passed. Clippy retains six existing warnings. The no-bundle Tauri build passed TypeScript, Vite and optimized Rust compilation. The resulting executable is unsigned v1.2.0, 24,304,128 bytes, SHA-256 0183D30A91D53574F9334C9E0C5E0D9040E3EF9D31F6131AD4B7842F41B4A53A. Frontend Vitest and Studio service tests were not rerun because their sources did not change. The approved network test drive was unavailable. Continue A2 network and WebView2 acceptance, then close remaining A3/A4 gates before establishing the provisional A5 baseline and proceeding through Stage B.

## A2 batch text UI feedback and single-flight requests, 2026-12-16

Source/test commit 7273d499a4971b58dc2ea8275c88bdf19eedd655 extracts the batch text editor into a focused component, disables submission while a request is active, and presents success and backend failure with accessible status/alert semantics. The confirmation step remains explicit. Four jsdom component tests cover empty-input disabling, selected-ID payload and confirmation, duplicate-click prevention while a request is pending, and backend error announcement without a blocking browser alert.

The complete frontend suite passed 97 tests across 30 files. TypeScript/Vite production build, static IPC/CSP checks, argument checks, CAD smoke test, and offline npm audit passed. The no-bundle Windows Tauri build passed and produced an unsigned 1.2.0 executable of 24,304,128 bytes, SHA-256 ED169E503055D611D4144A6B0ADCB612866F08BC9C0203CB74785F5E15708FE1. The build reports the existing OpenCascade browser externalization and large-chunk warnings. Rust code was unchanged from the previous Rust validation checkpoint at 06a4889.

## A2 request-scoped archive indexing cancellation, 2026-12-16

Source/test commit `21fc438f7288775c06f3268449952731d94cc4d8` adds validated
request IDs for direct and cached archive indexing. Cancellation reaches
streamed hashes, archive listing, external 7-Zip processes, member insertion
and the transactional cache boundary. The registry entry is removed by an
RAII guard when work ends. Archive preview unmounts and replacements, library
request replacement/unmount and background pause/unmount issue cancellation.
The regression suite verifies request scoping, malformed IDs, cancelled cache
publication preserving the previous index, and the preview unmount IPC call.

Validation passed on Node 26.15.0, npm 11.21.3 and Rust/Cargo 1.100.1. The
complete frontend suite passed 98 tests across 31 files. `npm.cmd run build`,
`npm.cmd run check:ipc`, `npm.cmd run test:cad` and
`npm.cmd audit --offline --audit-level=high` passed. IPC validation reported
171 registered commands, checked 202 literal payloads, and retained five
dynamic helper groups for manual review. The CAD smoke fixture loaded one STEP
mesh and one IGES mesh. Offline npm audit reported zero vulnerabilities from
the local advisory cache. The Rust command
`cargo test --locked --offline --manifest-path src-tauri/Cargo.toml --profile test --all-targets -- --test-threads=2`
passed 163 tests, with eight opt-in tests ignored, and one MockRuntime
integration test. Rust formatting and all-target Cargo check passed. Clippy
passed with six existing warnings and no correctness findings. The Windows
Tauri command `npm.cmd run tauri -- build --no-bundle` passed. It produced an
unsigned 1.2.0 executable of 24,414,720 bytes with SHA-256
`886A5D77F1EDEA6DA202E279D9A499254840A66ED6073580659D66B36196E699`.
OpenCascade browser externalization and large-chunk warnings remain. Installer
tools `makensis.exe`, `candle.exe` and `wix.exe` were not found, so no
installer was generated. The authorized network test share is not mounted in
this shell. Next, make the archive inspector reuse a content-verified member
index instead of rebuilding the index and invalidating thumbnails on every
open. Then continue A2/A3/A4 and retain external runtime and network acceptance
as open gates.

## A2 bounded on-demand archive indexing, 2026-12-16

Source commit `93a1dc1aebcd8c5420f8297bc2af65fae19962f4` places a shared
two-slot semaphore around the direct archive-index and cached-member commands.
Queued requests retain their acquisition future while checking cancellation,
so a cancelled waiter releases its slot registration without repeatedly
re-entering the semaphore queue. Focused tests verified the two-worker bound
and queued cancellation.

`cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` passed. The full
locked offline all-target Rust suite passed 165 tests, with eight opt-in
diagnostics ignored, plus one Tauri MockRuntime integration test. All-target
Cargo check passed. Clippy passed with the same six pre-existing warnings and
no correctness findings. `npm.cmd run tauri -- build --no-bundle` passed the
TypeScript/Vite production build and optimized Windows Rust build. It produced
an unsigned v1.2.0 executable of 24,430,592 bytes with SHA-256
`ED1A459767512180EB841C2AF3AEAC5F61113E284CC6633359E792371B47A061`.
OpenCascade externalization and large-chunk warnings remain. Frontend source
did not change in this increment, so Vitest, IPC, CAD and npm audit were not
rerun. The previous source checkpoint passed all 98 frontend tests and those
gates. The authorized network share is unavailable in this shell.

Next, add cancellation during the current archive in the archive-member
duplicate hashing workflow. Its existing stop control currently waits for one
archive operation to finish before the loop stops. Then continue the remaining
A2 library and background requirements.

## A2 archive inspector content-verified cache reuse, 2026-12-16

Source commit `31a5b6f8d7c62c3dff4c421f834677184e787ee8` routes direct archive
inspection through the same content-verified cache path as cached member
queries. A full archive SHA-256 read still occurs on each request, so changing
bytes with the same size and timestamp invalidates old members and thumbnails.
Unchanged content retains indexed member rows and generated thumbnails. The
regression verifies both reuse and invalidation. Focused archive tests passed
16 tests with one opt-in test ignored, plus four archive request tests. The
full Rust suite passed 166 tests, with eight opt-in diagnostics ignored, plus
one MockRuntime integration test. Formatting, all-target check, Clippy and the
Windows no-bundle Tauri build passed. Clippy retains six existing warnings.
The build artifact is unsigned v1.2.0 `modelvault.exe`, 24,421,888 bytes,
SHA-256 `051C7F13F920098A7FA06936E6ACFA993E0A5616BC39DCEE106CEBB88098F2D2`.
The Tauri build reran TypeScript/Vite. Vitest, IPC/CSP, CAD and npm audit were
not rerun in this Rust-only increment. OpenCascade externalization and large
bundle warnings remain. The approved network fixture was unavailable and no
installer was generated.

Next, make archive-member duplicate hashing cancellable during the active
archive, including streamed ZIP member reads and external 7-Zip processing.
Preserve transaction rollback on cancellation and cover the current review
workflow with a regression. Then continue A2 background/recovery and A3
physical file management requirements.

## A2 archive duplicate hashing cancellation, 2026-12-16

Source commit `6934a58945ba15ae7c5a1135a678a5875efd9843` adds request-scoped
cancellation to archive duplicate analysis. ZIP member content is hashed in
64 KiB reads with cancellation checks. Archive digest verification, member
index checks, and external 7-Zip listing and extraction receive the cancellation
signal. Results remain buffered until content verification and transactional
publication. The review UI cancels the current archive, stops the remaining
loop and cancels on unmount. Completed archive batches remain usable.

Focused tests passed 3/3 Rust regressions and 1/1 UI regression. The full locked
offline Rust suite passed 169 tests with eight opt-in diagnostics ignored and
one MockRuntime integration test. All 99 frontend tests passed across 32
files. Cargo formatting, all-target check and Clippy passed. Clippy retains six
existing warnings without correctness findings. The frontend build, IPC/CSP
and argument checks, CAD smoke test and offline npm audit passed. IPC checking
reported 172 registered commands, 145 literal frontend commands, 204 literal
payloads and five dynamic helper groups requiring manual review. The Windows
Tauri no-bundle build passed and produced an unsigned v1.2.0 `modelvault.exe`
of 24,479,232 bytes with SHA-256
`B45FC1D65F3087AB76C8A1784915B00842EEBEBBACE00A983DD551FA60298E13`.
Existing OpenCascade externalization and large-chunk warnings remain. The
network fixture was unavailable in this shell. Installer generation, WebView2,
Node 22 CI and signing were not verified.

Next, add an archive duplicate worker limit and an end-to-end backend
cancellation regression that proves a cancelled active archive does not add
partial hash rows. Then continue A2 background recovery and A3 acceptance.

## A2 bounded archive duplicate hashing and interrupted-work recovery, 2026-12-17

Source commit `3e55350` bounds archive duplicate jobs with a separate
two-worker semaphore. Requests queued for a slot remain cancellable without
re-entering the semaphore queue. Commit `f93960d` adds a ZIP-level regression
that cancels between two members and proves the preexisting member hash remains
while no partial hash for the interrupted archive is stored. A second
publication-boundary test verifies SQLite rollback after cancellation during
transaction staging. The shared hashing code retains 64 KiB cancellation
checkpoints and passes the request signal through archive snapshot validation
and external 7-Zip processes.

Seven focused archive duplicate cancellation tests passed. The full locked
offline all-target Rust suite passed 173 tests with eight opt-in diagnostics
ignored, plus one Tauri MockRuntime integration test. Formatting, all-target
check and Clippy passed. Clippy reported six existing warnings and no
correctness findings. The latest frontend suite passed 99 tests across 32
files at the preceding UI checkpoint. Frontend files were unchanged here, and
the Tauri build reran the production TypeScript/Vite build successfully. The
Windows no-bundle build produced unsigned v1.2.0 `modelvault.exe`, 24,342,016
bytes, SHA-256
`542219A56D549507B0F98644B165E36FDCA7419734E9741F1ABA437111270D73`.
OpenCascade and large-chunk warnings remain. Network fixture, installer,
WebView2, Node 22 CI and signing gates remain open.

Next, close the remaining A1 implementation gaps, beginning with a source-backed
cross-format geometry comparison audit and regression fixtures. Continue A2
format/sidecar and real runtime acceptance afterward. Keep external validation
gates and GitHub synchronization status open.

## A2 archive duplicate hashing progress, 2026-12-17

Source/test commit `1bd1ec6bf78378de8ca9331a17231385393eec63` emits
request-scoped archive member progress while streaming ZIP contents. Events
are throttled to approximately 4 MiB or 100 ms, with initial and completed
member updates. External 7-Zip reports member-level start and completion
because its current process wrapper does not expose streaming output. The
review UI shows the active member and byte progress and ignores events from
older requests. Follow-up source commit `3394808` adds an explicit verified
state only after the member reaches EOF and matches its declared size. The ZIP
interruption integration test cancels from that verified event and confirms no
partial hashes are published. A UI
regression checks visible byte progress and stale-request filtering.

The focused UI suite passed two tests. All 100 frontend tests across 32 files
passed, as did the production build, IPC/CSP and argument checks, STEP/IGES CAD
smoke checks, and offline npm audit. The full locked offline Rust suite passed
173 tests with eight opt-in diagnostics ignored and one Tauri MockRuntime
integration test. Formatting, all-target Cargo check and Clippy passed with
the same six pre-existing warnings and no correctness findings. The no-bundle
Windows Tauri build produced an unsigned 24,434,688-byte v1.2.0 executable,
SHA-256 `88AD0FB01DD2E8044D45925E486A24940651163903928B1B4BE3B3F767649E0D`.
OpenCascade externalization and large-chunk warnings remain. Authenticode
reports `NotSigned`. The approved network fixture location does not resolve in
this shell, so network read responsiveness and WebView2 event delivery remain
unverified.


## A1 translation-stable geometry moments, 2026-12-17

Source commit `417900f` centers transformed triangle vertices on a fixed geometry-local anchor before accumulating area-weighted covariance moments. The previous calculation accumulated large world coordinates and centered afterward, which failed with `Invalid geometry moments` for a simple box translated to 1e9 units. The regression now checks that translation preserves the exact normalized triangle-edge signature and approximate score. This change retains the existing reflection, rotation, uniform-scale, degenerate, cross-format and retessellation cases. The unrelated-shape threshold fixture currently evaluates 17 deterministic synthetic model types, with no candidates at the default 80% threshold. It does not estimate real-library false-match rates.

The focused geometry suite passed 11 tests, including the regression. The complete frontend suite passed 100 tests across 32 files. TypeScript/Vite production build, IPC/CSP and argument checks, STEP/IGES CAD smoke tests, and offline npm audit passed. Tauri no-bundle build produced unsigned v1.2.0 `modelvault.exe`, 24,434,688 bytes, SHA-256 `F6BBCCB82F0D916A310C599B0E919CFE3AA01F1428AD413B8BB5B29B3B6D3DC4`. OpenCascade browser externalization and large-chunk warnings remain. Rust source was unchanged in this increment. The locked Rust suite, formatting, all-target check and Clippy most recently passed at source commit `3394808` with 173 tests, eight ignored diagnostics, one event integration test, and six pre-existing Clippy warnings.

Next, assess whether component-aware features can reduce repeated-pattern false candidates without damaging transform invariance or retessellation tolerance. Keep the manual-review gate in place. Then close remaining A1 runtime and corpus acceptance and continue A2 format/sidecar gaps. WebView2 and migration-upgrade checks remain external gates.


## A1 repeated-component hard-negative measurement, 2026-12-17

Source/test commit `ed4fe3a7e9541bad6e58c6d92f45b1ef9858dabd` adds a deterministic comparison of two assemblies made from identical box components whose spacing differs by 5%. Their normalized triangle-edge signatures are equal, and the approximate score is 0.921808658495187, above the 80% UI threshold. This is one known false candidate among a deliberate hard-negative pair. The existing 17 unrelated primitive fixtures remain below the threshold. These synthetic results do not estimate real-library precision. The UI labels all geometry results as candidates and requires manual review. No merge or file operation follows from similarity.

`npm.cmd test -- src/GeometryFingerprint.test.ts --reporter=verbose` passed 12 tests and reported the score above. `npm.cmd test` passed 101 tests across 32 files. The production build, IPC/CSP and argument checks, STEP/IGES smoke tests and offline npm audit passed. The existing no-bundle executable built from unchanged production code at `417900f` is unsigned v1.2.0, 24,434,688 bytes, SHA-256 `F6BBCCB82F0D916A310C599B0E919CFE3AA01F1428AD413B8BB5B29B3B6D3DC4`. The commit only adds the measurement test.

## A2 selected-location preview and sidecar consistency, 2026-12-17

Source/test commit `a7c7bcffd598bc0fe472db0b9f66fac3ffdebc3a` binds model reads, 3MF metadata, thumbnail workers, print-volume preview and OBJ/glTF/FBX companions to the selected file-location ID. This prevents duplicated asset paths from mixing geometry and sidecar material or texture data. The Rust regression uses two synthetic locations with different MTL contents, verifies the selected location's bytes and rejects a mismatched asset ID. Two focused frontend tests passed. The full frontend suite passed 101 tests across 32 files. Production build, IPC/CSP and argument checks, STEP/IGES smoke checks and offline npm audit passed. The locked offline Rust suite passed 174 tests, with eight opt-in diagnostics ignored, plus one Tauri MockRuntime event test. Formatting, all-target Cargo check and Clippy passed with six pre-existing warnings and no correctness findings. The Windows no-bundle build produced unsigned v1.2.0 `modelvault.exe` of 24,391,680 bytes, SHA-256 `7378013739A1559A67C39497C1CD83574CC70AECA7BC538868CB565906D5E493`; Authenticode reports `NotSigned`. Existing OpenCascade externalization and large-chunk warnings remain. No installer was generated.

The approved synthetic network fixture folder is unavailable in this execution shell. No existing library files were accessed. GitHub synchronization remains paused because the prior Auto-review denial covered a GitHub `create_blob` upload. This increment is committed locally on `codex/meshory-development`, and no alternate synchronization path was attempted. The source commit is 278 commits beyond local base `68d3c6b`; the branch diff contains 172 paths. This checkpoint will add only documentation paths already present in that inventory. A fresh remote comparison and manual/security review of the prior denial remain required before publication.

Next task: assess a component-aware geometry comparison signal against the repeated-component hard negative scoring 0.921808658495187, while retaining transform invariance and retessellation tolerance. Add deterministic paired positive/negative tests before changing the score or threshold. Then continue remaining A1/A2 gates, A3 acceptance, A4 validation and the provisional A5 boundary. Network share, WebView2, installer/upgrade, signing and Node 22 CI remain open.
## A1 geometry algorithm 3 spatial moment evaluation, 2026-12-17

Source/test commit 36483598c5462b2f11d044498307552129d025b4 versions the stored geometry descriptor to algorithm 3 in TypeScript and Rust. The descriptor includes a bounded area-weighted radial fourth moment calculated using degree-four triangle quadrature. The score also responds more strongly to spatial-moment differences. An initial fourth-moment-only trial did not reduce the repeated-component hard negative. The final version moved that 5% spacing fixture below the 80% threshold, and retains passing transformed, mirrored, scaled, far-translated and retessellated positives. All 17 earlier unrelated primitive negatives remain below threshold. These deterministic fixtures do not measure real-library precision or false-negative rates.

The focused geometry suite passed 13 tests. The full frontend suite passed 102 tests across 32 files. Build, IPC/CSP and argument checks, STEP/IGES CAD smoke checks and offline npm audit passed. Rust passed 174 tests, eight opt-in diagnostics ignored, plus one Tauri MockRuntime event test. Formatting, all-target check and Clippy passed with six existing warnings and no correctness findings. A same-process 199,692-triangle synthetic box benchmark took 400 ms at algorithm 2 and 482 ms at algorithm 3. The no-bundle Windows executable is unsigned v1.2.0, 24,391,680 bytes, SHA-256 633E8461088D4B2B9D6B23614F320E952F3CA747AAB16EF49B702BD13B2CC094, Authenticode NotSigned. Existing OpenCascade and large-chunk warnings remain. Broader model corpora, cross-format distortion, renderer behavior, live network and supported Node 22 CI remain open.

AMF geometry eligibility and the AMF/OFF regression were completed in source commit `e41af46`. Continue the remaining A2 format/sidecar, A3 organization and A4 release validation gates. Network fixture access, WebView2, installers, upgrades, signing and CI remain open.


## A1 Rust score consistency and AMF eligibility, 2026-12-17

Source/test commit `e41af461b41be582dd0525a2b353a3ec1f867df0` aligns backend similarity with the algorithm 3 frontend descriptor. Rust now validates 36 entries and scores all four area-weighted shape moments. The regression changes only the fourth moment to prove it is no longer silently ignored. AMF is included in geometry candidate selection, byte reads, source validation, failure identity and progress accounting. Synthetic backend candidate selection and equivalent AMF/OFF browser parsing both pass.

Validation passed with 15/15 focused geometry and AMF tests, 103 frontend tests across 32 files, frontend production build, IPC/CSP and argument checks, STEP/IGES smoke checks, and cached offline npm audit. Rust passed 174 all-target tests with eight ignored diagnostics, plus one Tauri MockRuntime event test. Formatting, all-target Cargo check and Clippy correctness checks passed, with six existing non-correctness warnings. The Windows no-bundle executable is unsigned v1.2.0, 24,369,664 bytes, SHA-256 `A1C2DBCBB69CF56593E070F97F827C3846B0AD42A5F6295D027B6C5DA73F31CA`; Authenticode reports `NotSigned`. No installer was generated.

The authorized disposable network fixture directory does not resolve in this shell, so share-based archive, scan and copy tests were not run. No existing library files were accessed and no fixture was created. Node 22 CI, WebView2 runtime, installer packaging, upgrade/rollback and signing remain external gates. Continue with A2 background thumbnail format support, then the remaining A2/A3/A4 work. Keep the A5 release baseline provisional until feasible core gates pass.


## A2 bounded AMF package parsing, 2026-12-17

Source/test commit `b9dcbe11b09ac4d81c780e94db6bcb9b210af084` adds bounded preparation for plain and ZIP-backed AMF inputs. ZIP packages are restricted to 4,096 entries and 128 MiB expanded data and must contain one AMF member. DTD declarations are rejected before Three.js parses XML. The thumbnail settings now explain that AMF previews are on-demand. AMF remains excluded from worker background generation because the current Three.js loader needs DOMParser. Adding a worker-safe XML dependency was not feasible here because the npm registry DNS lookup returned `ENOTFOUND`. The failed install left `package.json` and `package-lock.json` unchanged, and no alternate registry was used.

Focused AMF and thumbnail tests passed 9/9. The full frontend suite passed 108 tests across 33 files. Frontend build, IPC/CSP and argument checks, STEP/IGES smoke checks and cached offline npm audit passed. The Windows no-bundle executable is unsigned v1.2.0, 24,373,760 bytes, SHA-256 `6E6EBC914755B611B8AD1564959986F13BD615E6A64A73FC99DF98AAC28903EE`; Authenticode reports `NotSigned`. Rust source was unchanged and its latest full suite passed at `e41af46`. OpenCascade and large-chunk warnings remain. No installer was produced.

The approved network fixture directory remains unavailable to this shell. GitHub synchronization is still gated by the prior Auto-review denial. Continue the A2 format/sidecar inventory, then complete remaining A2 and A3/A4 work. Keep A5 provisional until feasible core and regression gates pass.


## A2 conditional GLB background thumbnails, 2026-12-17

Application source/test commit `5b9103000941da67fcdfb4472a8109c0134e5d45` adds background thumbnail rendering for self-contained GLB geometry. The background sweep checks the GLB JSON before dispatching work. Inputs with external buffers or images and inputs requiring `KHR_texture_basisu` are deferred to visible previews, which have catalog companion and renderer support. Malformed containers continue through the normal parser path so they remain visible as failed jobs. Preloaded bytes are reused by the thumbnail worker, and the deferral set was initially capped at 512 keys, then moved into the worker and increased to 8,192 keys as recorded below. Archive members retain their verified source digest in the cache identity.

The focused GLB/resource/thumbnail tests passed 8 tests across 3 files. The full frontend suite passed 127 tests across 36 files. `npm.cmd run build` passed with existing OpenCascade browser-externalization and oversized-chunk warnings. IPC/CSP and argument checks passed with 172 registered commands, 145 literal frontend commands, 201 literal payloads, 26 typed-helper payloads and no unresolved dynamic calls. STEP and IGES smoke checks each loaded one mesh. Cached offline npm audit reported zero vulnerabilities. The source-only change did not modify Rust or the previously built Windows executable. Rust tests, formatting, Cargo check and Clippy most recently passed at `1a6d10c` with 174 tests, eight ignored diagnostics, one MockRuntime event test and six pre-existing non-correctness warnings.

The approved synthetic network folder is unavailable to this execution shell. No fixture or library files were accessed. Live WebView2 behavior, network reads and worker-memory timing remain unverified. GitHub synchronization remains paused under the prior Auto-review denial. No remote operation was attempted. All development commits remain local.

Next task is to audit the remaining A2 format and sidecar paths against parser, companion-reader and cache behavior, then implement and test the next source-confirmed gap. Keep the A5 baseline provisional and continue the outstanding A3 and A4 gates.

## A2 worker-safe embedded GLB and glTF coverage, 2026-12-17

Application source/test commit `8f10f7fb21965dca5890c74b6188da870d10ac50` extends background thumbnails to self-contained GLB and data-embedded glTF models. The background sweep sends source bytes directly to a worker. The worker classifies external resources and `KHR_texture_basisu` as deferred outcomes before loading, so those jobs do not block the interface or consume retry attempts. The in-memory deferral set is capped at 8,192 cache identities. Visible filesystem previews retain the selected-location companion reader. Visible archive previews retain archive companion loading. The earlier GLB increment's 512-key cap and main-thread preflight were replaced by this worker-side design.

The focused GLB/glTF/resource/thumbnail tests passed 11 tests across three files. The full frontend suite passed 130 tests across 36 files. The production build passed with existing OpenCascade browser-externalization and oversized-chunk warnings. IPC/CSP and payload checks passed with 172 registered commands, 145 literal frontend commands, 200 literal payloads, 26 typed-helper payloads and no unresolved dynamic calls. Node.js 26.15.0 and npm 11.21.3 were used. The Rust code was unchanged. Its latest full validation at `1a6d10c` passed 174 tests, with eight ignored diagnostics and one MockRuntime event test. Formatting, all-target check and Clippy correctness checks passed there, with six existing non-correctness warnings.

The approved synthetic network folder remains unavailable to this shell. No network test fixtures or model-library data were accessed. WebView2 behavior, network-source timing and worker memory usage remain unverified. GitHub synchronization remains paused under the previous Auto-review denial, and no remote operation was attempted. The development branch and commits remain local.

Next task is to continue the source-backed audit of A2 sidecar and background-format support, then fix the next validated gap. Preserve the provisional A5 boundary and proceed through outstanding A3/A4 gates before Studio transition unless only external validation remains.

## A2 worker-safe FBX thumbnail coverage, 2026-12-17

Application source/test commit `6ed09c4e124874abfbf20a55728fe6de9d0ecd9c` adds worker thumbnails for FBX files without external texture references. The worker inspects bounded FBX video nodes before loading. Files that depend on external images return a typed deferral outcome and do not accumulate failed-job retries. Embedded image content remains eligible because it travels with the primary file and its existing revision/hash cache identity. Visible archive previews continue to use the archive companion reader. The settings panel now describes the actual format boundary.

The focused FBX, geometry-worker and format suite passed 12 tests across three files. The complete frontend suite passed 132 tests across 36 files. The production build passed with existing OpenCascade externalization and oversized-chunk warnings. IPC/CSP and argument checks passed with 172 registered commands, 145 literal frontend commands, 200 literal payloads, 26 typed-helper payloads and no unresolved dynamic calls. The complete frontend validation used Node.js 26.15.0/npm 11.21.3. Rust was unchanged. Its latest full validation at `1a6d10c` passed 174 tests, with eight opt-in diagnostics ignored and one MockRuntime event test. Rust formatting, all-target check and Clippy correctness checks passed there, with six existing non-correctness warnings.

The approved synthetic network folder is unavailable in this execution shell, so live share and WebView2 tests remain open. No network fixture or model-library data was accessed. GitHub synchronization remains blocked by the previous Auto-review decision. No remote write was attempted. All commits remain local.

Next task is to continue the A2 sidecar and background-format audit, then implement the next source-confirmed gap. Continue A3 and A4 validation before moving past the provisional A5 boundary unless the remaining core gates are exclusively external.

## Resumed validation, A3 local acceptance and provisional A5, 2026-12-17

Branch `codex/meshory-development` was clean at `c6c794f371a1491b0e2ed53c052d5bf6e045ab21` before this documentation checkpoint. Node 26.15.0/npm 11.21.3 passed all 132 Vitest tests across 36 files, the production build, IPC/CSP and typed payload checks, STEP/IGES smoke tests, and offline npm audit. Cargo 1.100.1 passed the locked offline all-target suite with 174 tests, eight ignored opt-in diagnostics, and one MockRuntime event test. Formatting, all-target check and Clippy correctness checks passed, with six existing non-correctness warnings. Python 3.12.16 passed all 49 Studio tests and compileall. Focused A3 results were 11 copy tests passed and two network tests ignored, 14 file-operation tests passed with those same two ignored, and three relocation tests passed.

The Windows release executable compiled at optimized profile. Tauri then failed to generate the NSIS installer because DNS could not resolve the GitHub host needed for its bundler download. The unsigned executable is 24,414,720 bytes, SHA-256 `39B289695885522BF9FABE08500783DF82CF4FE46C983C54285B434C29C9B424`. No installer was generated. The approved disposable share is not mapped in this shell, so its opt-in tests were not run. No remote or existing model-library data was accessed. GitHub synchronization remains paused under the prior Auto-review denial, and no alternate publication route was attempted.

The detailed current public template page still enumerates 77 entries across four categories while its navigation retains older 73 and 31-printing labels. `TEMPLATE-CATALOG.md` and B0 source notes were refreshed on 2026-12-17. The local automated Stage A gates pass, while A4 production validation remains open for WebView2, Node 22 CI, network behavior, installer lifecycle, signing and representative-corpus precision. A5 is provisional for isolated Stage B work only. Continue Stage B behind its optional service boundary, starting with the next unfinished additional print template, while resuming any newly identified core regression ahead of AI work.

Exact commands, output, build warning details and skipped external checks are recorded in `docs/validation-plan.md`. Repository synchronization still requires an explicit security review of the outgoing branch after the previous Auto-review denial. Current local commit and exact resume task must be updated after each subsequent implementation checkpoint.

## B12 X06 lightbox diffuser panel, 2026-12-17

Application source/test commit `c0158e2` adds the optional Image Studio X06 workflow. It converts bounded PNG/JPEG images to a grayscale height field with a thick continuous perimeter, exposes width, border, base, relief and resolution settings, and exports closed STL or 3MF with deterministic content hashes and a dimensional fit report. The report describes the panel and actual pixel-grid border. UI and job results state that an enclosure, light source, power, cable routing and mounting hardware are separate. It does not generate a housing or claim slicer/physical fit acceptance.

The focused X06 service regressions passed 3 tests, covering closed topology and dimensions, repeatable STL/3MF output, source preservation, invalid settings, a 4-megapixel source bounded to under 40,000 triangles, and cancellation without leftover artifacts. The print gallery schema test passed. The complete Python 3.12.16 service suite passed 52 tests, and `compileall` passed. The full Vitest suite passed 132 tests across 36 files. TypeScript/Vite production build and IPC/CSP/argument checks passed. Existing OpenCascade externalization and large-chunk warnings remain. Rust application sources did not change in the X06 increment.

After the user authorized synthetic fixtures in a dedicated network folder, the existing archive-cache replacement test passed with a 32 MiB archive, unchanged size/timestamp, changed member content/name, stale member-hash and thumbnail invalidation, unavailable-path recovery and cancellation. The source scan/reconnect test passed with an 8 MiB fixture in 0.881 seconds. The copy-journal recovery test passed with a 16 MiB fixture in 5.065 seconds. These tests created and cleaned unique fixtures. A separate 32 MiB SHA-256 benchmark kept the current 64 KiB hash buffer: warm medians were 359.31 MiB/s at 64 KiB, 361.06 MiB/s at 256 KiB, 311.28 MiB/s at 1 MiB and 317.04 MiB/s at 4 MiB. Its first 64 KiB pass was a slower 0.556-second read, while later passes were cache-warm. Do not interpret the archive test's printed 7.629-second interval as pure indexing time because its timer also includes replacement ZIP construction and writing. Correct that timing instrumentation before using it for performance decisions.

## A2 archive cache verification timing, 2026-12-17

Test-only commit `f53c550` moves ZIP construction outside the timing window and reports network replacement write, changed-content reindex and unchanged-content verification/cache reuse separately. The optimized release test profile measured 0.570 seconds, 1.691 seconds and 0.228 seconds on the 32 MiB synthetic archive. The debug test profile measured 0.533 seconds, 6.829 seconds and 3.124 seconds. The locked offline full Rust suite passed 174 tests with eight opt-in diagnostics ignored, plus one Tauri MockRuntime event test. `cargo fmt --check` passed. The release-profile archive-cache regression passed again with same-size/same-timestamp content and member changes, stale member-hash/thumbnail invalidation, unavailable-path recovery and interruption assertions. The release-profile network destination permission-denial and safe-retry test also passed, restoring inherited access before cleanup.

The 33.5 MB SHA-256 sample showed 64 KiB and 256 KiB warm medians effectively tied, with 1 MiB and 4 MiB slower. No application hash change was justified. Full-content verification remains necessary to detect same-metadata edits, and cache reuse still hashes the archive. The measurements are synthetic test evidence, not cold-server or production-corpus performance claims.

The cache-invalidation regression and its large-archive behavior have now been exercised on the available authorized network test location. Continue the remaining source-backed A2 format and sidecar gap audit, implement the next confirmed core requirement, then work through outstanding A3/A4 gates. The network fixture tests create and remove only their own unique test folders. They do not simulate a server that stops responding during an operating-system read. GitHub synchronization remains paused under the previous Auto-review denial.

## A2 stale thumbnail result after rescan, 2026-12-17

Frontend test commit `949a98e` adds a React regression for a worker completion that races a same-size/same-timestamp rescan. The asset revision changes while the original worker is pending. The test injects a stale cache-write rejection, verifies the old image is never displayed, and confirms the result for the new revision is shown. The separate Rust scanner regression verifies persisted stale writes are rejected by the backend.

The focused test passed. The full Vitest suite passed 133 tests across 37 files on Node 26.15.0/npm 11.21.3. TypeScript/Vite build passed with existing OpenCascade externalization and large-chunk warnings. IPC/CSP and argument checks passed with 172 registered commands, 145 literal calls, 200 literal payloads, 26 typed-helper payloads and no unresolved dynamic calls. Rust and Python sources were unchanged. Latest Rust all-target validation remains 174 passing tests, eight ignored diagnostics and one MockRuntime event test. Authorized synthetic network archive, source-scan, copy-journal and ACL regressions passed in this continuation.


## A2 geometry-only OBJ background thumbnails, 2026-12-17

Source/test commit `d412ba6` adds OBJ to the worker thumbnail format set. The worker parses geometry-only OBJ files and returns a typed deferral when the file references an `mtllib` companion. Deferred OBJ files do not count as failed background jobs. Visible filesystem and archive previews retain the bounded companion-aware readers. Visible archive sidecar formats bypass the worker so an MTL reference reaches the archive companion loader. Empty material directives and commented text do not trigger deferral. A first focused run caught a regular-expression boundary bug where `\s` crossed OBJ lines; the directive matcher now uses horizontal whitespace and the regression passes.

Focused OBJ, archived format, worker eligibility and preview policy tests passed 13 tests across four files. The complete frontend suite passed 137 tests across 38 files using Node.js 26.15.0 and npm 11.21.3. `npm.cmd run build` passed with existing OpenCascade browser-externalization and oversized-chunk warnings. `npm.cmd run check:ipc` passed with 172 registered commands, 145 literal frontend calls, 200 literal payloads, 26 typed-helper payloads and no unresolved dynamic calls. `git diff --check` passed. Rust and Python sources did not change in this increment, so their prior test results remain the latest for those components.

Next task: continue the A2 implementation audit across source monitoring, scheduling, archive previews and persistent thumbnail retry/cache behavior. Select the next concrete uncovered acceptance case and add a regression before changing behavior. Keep the A5 release baseline provisional. GitHub synchronization remains paused under the prior Auto-review denial, and no remote operation was attempted.

## A2 OBJ deferral retry-path regression, 2026-12-17

Test commit `951804b` mounts the background-thumbnail settings and exercises the actual sweep error path with an MTL-referencing OBJ. The typed deferral displays the companion-reader availability message, writes no thumbnail cache entry, records no failed result, and leaves the failure count at zero. This supplements commit `d412ba6`'s parser, raw/archive source and preview-routing tests.

The focused service regression passed. The complete frontend suite passed 138 tests across 39 files. TypeScript/Vite build, IPC/CSP and argument checks, and `git diff --check` passed. The production build retains the existing OpenCascade externalization and oversized-chunk warnings. No Rust or Python source changed.

Next task: inspect the remaining A2 library and background-processing acceptance against implementation and tests, then implement the next uncovered behavior. Preserve A3/A4 release gates and the provisional A5 status. GitHub remains unsynchronized under the previous Auto-review decision.

## Current branch validation, 2026-12-17

Latest local commit: `45e82b3` on `codex/meshory-development`. The complete frontend suite passed 138 tests across 39 files with Node.js 26.15.0 and npm 11.21.3. The TypeScript/Vite production build passed with the existing OpenCascade browser-externalization and oversized-chunk warnings. IPC/CSP and typed argument checks passed with 172 registered commands, 145 literal calls, 200 literal payloads, 26 typed-helper payloads and zero unresolved dynamic calls.

Cargo 1.100.1 and rustc 1.100.1 passed `cargo fmt --check`, the locked offline all-target suite (174 passed, 8 ignored diagnostics, plus 1 Tauri MockRuntime event test), and `cargo check --all-targets`. `cargo clippy --all-targets` completed with six existing warnings and no errors. This frontend-only increment did not change Rust or Python source. Studio tests were not rerun in this validation pass. A Tauri release executable has not yet been rebuilt from the OBJ-thumbnail source commits.

Continue A2 source and integration audit, with attention to durable/background lifecycle behavior and activity-center reporting. Then work through remaining A3 and A4 implementation or validation gaps. Keep A5 provisional until every feasible core gate is complete. GitHub synchronization remains blocked by the earlier Auto-review denial. No remote write was attempted.

## Current Windows release executable, 2026-12-17

`npm.cmd run tauri -- build --no-bundle` passed on the current source. The release executable at `src-tauri/target/release/modelvault.exe` is 24,414,720 bytes with SHA-256 `6CC33692620E0EC958B22083EC60228324CE940F43DB148C5AD279FE18A79956`. Authenticode reports `NotSigned`. The production frontend build completed as part of this command and retained the OpenCascade externalization and oversized-chunk warnings. The no-bundle command did not create an installer. Prior NSIS bundling remains blocked on an unavailable download host.

Continue with the next source-confirmed A2 library/background acceptance gap, then complete feasible A3/A4 implementation and validation. Preserve the exact next task in this file at each checkpoint. Do not attempt GitHub synchronization while the earlier Auto-review denial remains unresolved.

## A2 activity-center active scan reporting, 2026-12-17

Source/test commit `c227624` separates active and completed scan queries in the background activity response. Active scan totals include all running and cancelling jobs. Up to 100 active rows are listed separately from the 20 most recent completed or otherwise inactive scans. The activity view reports omitted active-row counts when there are more than 100. This prevents an older long-running scan from disappearing when newer scan history accumulates. No schema migration was needed.

The two focused Rust scheduler regressions passed. They verify an old active scan remains visible outside the 20-row history window and the result remains bounded while its active total stays exact. The frontend activity-center regression passed and verifies the separate rows and count. The full frontend suite passed 139 tests across 40 files. The locked offline Cargo suite passed 176 tests, with eight ignored diagnostics, plus one Tauri MockRuntime event test. Rust formatting, all-target check and Clippy passed. Clippy has six pre-existing warnings and no new warnings. IPC/CSP and argument checks passed with 172 registered commands, 145 literal calls, 200 literal payloads, 26 typed-helper payloads and zero unresolved dynamic calls. The Windows no-bundle Tauri build passed. The unsigned `modelvault.exe` is 24,443,392 bytes, SHA-256 `42B70E6FD494F0BEC18E3BB38E7153EBAAD120F2D44BA049E2B79FB77175C302`; Authenticode reports `NotSigned`. The no-bundle build generated no installer. Existing frontend externalization and large-chunk warnings remain.

Next task: continue the A2/A3 source audit, prioritizing remaining core acceptance gaps and concrete regression coverage. Keep the exact next task current in this file, keep A5 provisional, and do not synchronize with GitHub while the previous Auto-review denial is unresolved.

## A3 copy-loop storage-exhaustion regression, 2026-12-17

Source/test commit `b65c18a` injects a deterministic storage-exhaustion error through the production copy writer after a partial destination write. The journal retains the output in `review`, verification rejects the incomplete file, and the original remains intact. After removing the partial test output, a normal verified retry completes and explicit undo removes only the copied destination. This validates the copy-loop write-error and recovery path without filling a volume. Real disk-full behavior remains an external acceptance gate.

The focused storage-exhaustion regression passed. The copy module passed 11 tests with two authorized-share tests ignored by default. The locked offline all-target Rust suite passed 176 tests with eight opt-in diagnostics ignored, plus one Tauri MockRuntime event test. `cargo fmt --check` and all-target `cargo check` passed. Clippy completed with the same six existing warnings. `git diff --check` passed.

`npm.cmd run tauri -- build --no-bundle` passed against this source. Its frontend build retained the existing OpenCascade externalization and large-chunk warnings. The unsigned executable is 24,436,224 bytes with SHA-256 `B7C784D7F216AB26A182BEA84E3CA65ADD588B06C5660087FF3FFABF5503DC7A`. Authenticode reports `NotSigned`. No installer was generated.

Next task: continue the remaining A2 source and acceptance audit, then close feasible A3 recovery and A4 regression gaps. Keep external real-disk-full, installer, WebView2 and CI gates open. GitHub synchronization remains paused under the prior Auto-review denial.

## A3 storage-failure restart recovery, 2026-12-17

Test commit `4501bb8` strengthens the copy-loop storage-exhaustion regression by closing and reopening the persistent SQLite catalog before checking the journal. The recovered item remains in `review` with its write error, and the incomplete destination is still rejected. A verified retry and explicit undo still pass. The focused test passed again, with Rust formatting and `git diff --check` passing. The complete locked Rust suite and no-bundle Windows build were run immediately before this assertion-only test strengthening. The approved mapped-share fixture root is unavailable in the current execution shell, which exposes only its local filesystem drive. Earlier recorded synthetic-share results remain unchanged. No network fixture operation was attempted in this shell.

Next task: continue A2 source audit with a specific archive/member-cache regression or repair gap, then proceed through remaining A3 and A4 gates. The archive/member cache invalidation remains covered by existing local same-size/same-timestamp, member-change, cancellation, interrupted-publication, offline-reconnect, and large-archive tests. Keep A1/A2 external acceptance and A5 provisional status open. GitHub synchronization remains paused under the prior Auto-review denial.

## B2 local service removal workflow, 2026-12-17

Source/test checkpoint adds guarded `Uninstall` actions to the Windows PowerShell and Linux shell service scripts. Both target only the project-local Studio virtual environment, preserve service data and content-addressed artifacts, refuse symlink/reparse-point environments, and require explicit confirmation. PowerShell also supports `-WhatIf`; the shell script supports `--dry-run`. Install and update now select Python 3.12 through uv. The scripts still require the service to be stopped first and do not register or remove a system service.

The PowerShell parser and `Uninstall -WhatIf` checks passed, and the existing virtual environment remained intact. The full Python 3.12.16 service suite passed 52 tests in 108.20 seconds when run from `studio-service` with a short repository-local pytest temporary directory. An earlier default-temp run passed 48 tests and four image/artifact tests failed when the long sandbox temporary path disappeared during artifact replacement. The initial pytest command from the repository root also failed collection because the service package import root was wrong. The successful run used the correct service working directory and removed its temporary directory afterward. `uv` is absent from this execution shell, so Install, Update and Start were not executed. Git Bash could not initialize under the execution sandbox, so the Linux shell syntax and dry-run commands remain unverified here. No real uninstall was run.

Next task: continue B2 by adding bounded admission for durable queued work and batch submissions, with tests for saturation, rollback, retry and scheduled jobs. GPU-specific capabilities and remote deployment remain separate external gates.

## Stage B2 service lifecycle increment, 2026-12-17

Source commit `e264db1` adds guarded Windows and Linux uninstall actions. They remove only the project-local service virtual environment, preserve the data directory and content-addressed artifacts, and reject link/reparse-point targets. Install/update select Python 3.12. PowerShell parser and uninstall dry-run passed. The full Studio service suite passed 52 tests using the short repository-local temp directory. Linux script execution, uv-based Install/Update/Start and real Uninstall remain unverified in this shell.

The A5 baseline remains provisional. The core local automated regression gates pass, while installer generation, release signing, WebView2, CI synchronization, the unavailable mapped-share fixture root and hardware/provider acceptance remain open. The current execution environment cannot run uv or Git Bash. No system-wide dependencies were installed, no network fixture was accessed, and no service data was removed.

Next task: implement and test bounded admission for the durable Meshory job queue, covering individual submissions, batches and scheduled submissions. Preserve existing retry/resume semantics and return a documented capacity response. Continue B2 resource, diagnostics and hardware work after that increment.

## B2 durable queue admission, 2026-12-17

Source/test commit `14d1a6c` bounds the active durable queue at 100 jobs and batch submissions at 32. Individual submissions and batches count queued, running and cancellation-requested jobs inside an immediate SQLite transaction before insertion. A rejected batch inserts no partial jobs. Retry submissions and resume actions use the same capacity check. Due scheduled work stays due while capacity is full and is enqueued after a slot opens. Health reports active and maximum queue counts. Capacity rejection returns HTTP 429.

The four focused admission tests passed. They cover atomic individual/batch limits, resume at capacity, scheduled deferral without advancing the due time, and 429 handling for both individual and batch endpoints. The full Python 3.12.16 service suite passed 56 tests in 111.17 seconds with the short repository-local pytest temporary root. `compileall` passed for `meshory` and `tests`. The temporary directory was removed. Artifact-store growth and historical job/event retention remain unbounded and are next in the B2 resource audit.

Next task: implement a configurable total artifact-store quota with atomic admission, concurrent-upload safety and tests for duplicate content, full storage, interrupted upload cleanup and retained job provenance. Keep remote/GPU limits separate from local service limits.

## B2 bounded artifact store, 2026-12-17

Source/test commit `b49b1f5c8528b471a86545e414ef97e9ee30c8cc` adds a configurable artifact quota with a 10 GiB default. `MESHORY_ARTIFACT_QUOTA_BYTES` sets a positive byte limit. The store counts existing files at startup, streams uploads through atomic quota reservations, reports used/reserved/available/maximum bytes in health, and returns HTTP 507 when upload capacity is unavailable. Existing content reuses its stored file. Processing jobs reserve maximum output capacity before starting, including workflow and text-to-3D intermediate artifacts. Results transfer reservation into stored-byte accounting when atomically published. Quota failures remain in job history with the original request. On service startup, recognized UUID partials are removed only after acquiring the data-directory lock. The store assumes no external program writes into its artifact directory while the service runs.

Five focused storage/API regressions passed. Seven adjacent quota, accounting and API checks passed after the final assertions. The complete Python 3.12.16 service suite passed 61 tests in 116.24 seconds. `compileall` passed, and the short repository-local pytest temporary directory was removed. No GPU inference or network-share fixture was run during this increment. Historical job/event retention remains unbounded. No Rust, frontend or native application sources changed.

The source branch is 336 commits beyond `main` and 332 commits ahead of the cached development remote ref. Three commits from that cached ref are absent locally. No remote query or push occurred because the earlier Auto-review denial remains unresolved. The uncommitted documentation checkpoint will add one local commit. A repeat sensitive-data scan of 185 outgoing text paths found zero credential, token, personal-address or private-path pattern matches. No private network path or fixture contents were included in these documentation changes.

Next task: add configurable retention and cleanup for completed job/event history while preserving request, result and source/derived provenance required by active jobs, recipes and review. Add migration, interrupted-cleanup and retention regressions before continuing B2 diagnostics and model registry work.

## B2 bounded job and event history, 2026-12-17

Source/test commit `d6e1d131c4b2ec4707009298f75bb3ddc5628e8d` adds job-history maintenance. Defaults retain terminal job rows for 90 days and target at most 10,000 terminal jobs. `MESHORY_JOB_RETENTION_DAYS` and `MESHORY_MAX_JOB_HISTORY` accept positive integer overrides. Active and interrupted jobs are kept. A retry parent remains while a child job references it, even if that means the configured terminal count is exceeded. The 100 most recent events per job are kept. Cleanup runs at service startup and hourly. It removes event rows with deleted jobs and retains artifact files and recipe records. Health exposes the policy, last-run counts and sanitized maintenance error. New indexes support age cleanup and event lookup. No schema migration is required.

Three focused history tests plus the health configuration check passed. They cover age/count pruning, active and resumable job preservation, retry-parent preservation, event cleanup, the event cap and health settings. The full Python 3.12.16 service suite passed 64 tests in 118.43 seconds. Byte-compilation and `git diff --check` passed. The repository-local test temporary folder was removed. SQLite cleanup deletes rows for page reuse. The database file's existing high-water allocation is not guaranteed to shrink, and no `VACUUM` was run.

The source branch is 338 commits beyond `main` and 334 commits ahead of the cached development remote ref. Three commits from that cached ref remain absent locally. The documentation checkpoint will add one local commit and preserve the 189-path outgoing inventory. No remote query or synchronization was attempted while the prior Auto-review denial remains unresolved. A fresh sensitive-data screen covered 186 outgoing text paths and found zero credential, token, private-key, private-IP, email or specified private-path pattern matches. The authorized network fixture was not used in this increment.

Next task: inspect B2 worker health/diagnostics and implement durable per-job logs or failure context with bounded retention, redaction and restart tests. Then continue the model registry, artifact transfer and independent CPU/local provider work. GPU, remote worker and deployment acceptance remain blocked on unavailable hardware, service credentials and external review.

## B2 authenticated worker diagnostics, 2026-12-17

Source/test commit `54f47b2af94968a5ca574c02e5a43ff07ef6bd93` adds `GET /v1/diagnostics`. It reports whether the worker thread is alive, job counts by status, oldest queued wait, oldest running idle time, queue capacity, artifact usage and history-maintenance status. The running metric uses time since the last persisted update. The route uses the existing authentication dependency and returns no data-directory path or API token. Detailed per-job requests and errors remain available only through the authenticated job routes, subject to history retention.

The full Python 3.12.16 service suite passed 66 tests in 121.77 seconds. `compileall` and `git diff --check` passed. Two focused diagnostics tests passed again after renaming the running metric to make its meaning precise. No frontend, Rust or native application sources changed. This did not run GPU inference, remote workers or external network fixtures.

The source branch is 340 commits beyond `main` and 336 commits ahead of the cached development remote ref, with three cached remote-only commits. The source checkpoint adds no paths to the 189-path outgoing inventory. The docs checkpoint will add one local commit. No remote query or synchronization was attempted while the previous Auto-review denial remains unresolved. A fresh sensitive-data scan covered 186 outgoing text paths and found zero credential, token, private-key, private-IP, email or specified private-path pattern matches.

Next task: audit and implement a real local model/provider registry with explicit installed, configured and unavailable states, version/capability metadata and tests that use synthetic providers without downloading weights. Keep remote GPU deployment and actual T4 inference as external gates. Also revisit SQLite physical compaction so row retention can reclaim high-water disk allocation safely.

## B2 local model/provider registry, 2026-12-17

Source/test commit `91fb4845af3fcc38cb286c8535cd2d44723e30e6` adds authenticated `GET /v1/models` with schema version 1. It reports TripoSR, ComfyUI and rembg states as available, disabled or unavailable. Ready providers expose validated capabilities, CPU/CUDA device IDs, a validated Torch runtime version where available, selected/discovered ComfyUI checkpoint names, and the verified rembg model digest. The response contains no local paths or credentials. Every current model row marks its license status `unverified`. The inventory is read-only. It does not install, update or download weights.

Three synthetic provider tests passed. They cover disabled providers, configured providers whose probe fails, ready providers and checkpoint-name filtering. The full Python 3.12.16 service suite passed 69 tests in 126.88 seconds. `compileall` and `git diff --check` passed, and the repository-local pytest temp directory was removed. No model weights were downloaded and no GPU inference ran.

The source branch is 342 commits beyond `main` and 338 commits ahead of the cached development remote ref. Three cached remote-only commits remain. This source increment adds two paths, bringing the outgoing inventory to 191. The docs checkpoint adds one local commit. No remote query or push occurred under the prior Auto-review denial. The latest sensitive-data scan covered 186 text paths before this model-registry commit and the next documentation update, so the scan will be refreshed before the docs commit.

Next task: add an explicit offline SQLite compaction utility that requires the service lock to be free, checkpoints the WAL, vacuums the service database and verifies integrity. Test size reduction, active-service refusal, retained artifacts and failure handling. Model weights installation, licensing verification, remote workers and GPU-specific telemetry remain open.

## B2 offline SQLite compaction, 2026-12-17

Source/test commit `938f9d3bf8f77de0356894ff3215b316eca093ef` adds `python -m meshory.maintenance compact`. The offline command acquires the service's exclusive data-directory lock, checks integrity, truncates the WAL, vacuums the job database and checks integrity again. It refuses to run while the service holds the lock and does not inspect or remove artifact content. Errors are returned without the local data path. An operator should make and verify a backup and confirm free disk capacity before using it on a real catalog.

Four focused tests passed, covering a 4.9 MB database shrinking, retained artifacts, refusal while the service is active, injected VACUUM failure with lock release, and missing-database refusal. The complete Python 3.12.16 service suite passed 73 tests in 120.33 seconds. The focused suite was rerun after tightening WAL checkpoint verification and passed four tests in 2.74 seconds. Direct CLI success and sanitized failure smoke checks passed. The first smoke harness failed cleanup because its setup process left a SQLite handle open. The harness was corrected, both CLI cases passed, and its temporary fixture was removed. `compileall` passed. The temporary test directory was removed. No live service database, low-space volume or network-mounted data directory was used. Package, frontend, Rust and native installer validation did not run during this Python-only increment.

The latest implementation source commit is `938f9d3bf8f77de0356894ff3215b316eca093ef` on `codex/meshory-development`. Documentation commit `0f882b58697f642f87351f32184106e84369159f` records the registry and compaction implementation. This follow-up documentation update records the completed scan and current checkpoint. The source checkpoint was 343 commits beyond `main` and 339 commits ahead of the cached development ref. The first documentation commit brought the branch to 344 commits beyond `main` and 340 ahead. This follow-up adds one local docs commit, bringing it to 345 and 341, with three cached remote-only commits and 193 outgoing paths. No remote query or push was made because the prior Auto-review denial remains unresolved. The approved synthetic test folder is not mapped in this PowerShell environment, as `Test-Path` returned false. No fixture was accessed.

Next task: continue the B2 service acceptance audit with failure-safe model and artifact lifecycle operations, then advance through remaining A3/A4 and Stage B requirements. Keep the service inventory honest about missing provider installation, license verification, GPU inference, remote deployment and end-to-end template coverage. Do not synchronize while the prior security decision remains unresolved.

## B2 provider inventory path filtering, 2026-12-17

Source/test commit `ff18ee459340b5cd4574bad45fad95488ce57891` closes a privacy gap in the authenticated `/v1/models` response. Discovered and selected ComfyUI checkpoint values now pass the same safe-filename validator. Path-like names are omitted from the model rows and selected-model field. The reported checkpoint count uses only safe discovered names.

The focused provider-registry and compaction suites passed eight tests. A new synthetic regression includes a path-like selected value plus a mixed safe and path-like discovered list. The full Python 3.12.16 service suite passed 74 tests in 122.68 seconds. `compileall` and `git diff --check` passed. The test temp directory was removed. This Python-only change did not rerun frontend, Rust, Tauri or installer gates.

The source checkpoint is 346 commits beyond `main` and 342 ahead of the cached development remote reference. Three cached remote-only commits remain. The net outgoing inventory remains 193 paths. Documentation commit `18568d1` records the model-registry privacy fix and brings the branch to 347 commits beyond `main` and 343 ahead of the cached ref. This release-checklist and sync-review update adds one further local documentation commit, bringing the branch to 348 and 344, respectively. A repeat scan is pending. No remote query or push was made under the prior Auto-review denial.

Next task: resume Stage A release and physical-file-management audit by locating an untested copy or recovery invariant, add a focused regression, and validate it in Rust before returning to outstanding B2 model and artifact lifecycle work. Keep A5 provisional and all unverified external gates open.

## A3 source reparse-point replacement regression, 2026-12-17

Test commit `6ee3269ccb0278b7e41c15b1dce31c4372bbd1a0` adds a Windows source-directory junction swap case after copy review. The disposable test fixture moves the reviewed source directory and attempts to replace it with a junction to a second synthetic directory containing identical bytes. The expected behavior is a failed copy with both source files preserved and no destination output. This runner denied junction creation, so the test self-reported `SKIPPED` and returned before those assertions. The existing destination-junction test also self-skipped. The runner denied symbolic-link and junction fixture creation. No alternate mechanism was attempted.

The complete locked offline Rust suite reported 177 successful test functions, eight ignored diagnostics, and one passing MockRuntime event test. The copy module reported 12 successful functions and two ignored network-share tests. Its source and destination junction tests self-skipped, so ten tests actually exercised their assertions in that focused run. `cargo fmt --check`, all-target check and Clippy passed. Clippy reported six existing warnings after one explicit auto-deref warning in the touched test module was corrected. The full suite completed before that one-line test-only cleanup. The focused copy suite and all-target checks completed afterward. Reparse-point behavior remains unverified in this runner. The mapped synthetic network folder was unavailable, and no fixture data was accessed.

The latest source commit is `6ee3269ccb0278b7e41c15b1dce31c4372bbd1a0` on `codex/meshory-development`. At this source checkpoint the branch is 349 commits beyond `main` and 345 commits ahead of the cached development reference, with three cached remote-only commits. The outgoing inventory remains 193 paths. This documentation checkpoint adds one local commit, for 350 commits beyond `main` and 346 ahead of the cached reference. The outgoing sensitive-data scan is pending. No remote query or push was made under the prior Auto-review denial.

Next task: continue A3 recovery review by testing whether undo can delete a destination path replaced after its content check. Preserve a competing writer's bytes on all injected failure paths. Then continue other feasible A3/A4 gates while reparse-point and network-share runtime requirements remain open.

## A3 durable copy-undo recovery, 2026-12-17

Source commit `6a76a5de195ebec6b951bb0a8fab7d74bb8942f1` closes the delete-by-path race in confirmed copy undo. Migration 028 adds a durable recovery path and phase to each copy item. Undo validates the source and catalog identity, persists the recovery name, moves the destination to that same-directory path, verifies the moved bytes against the reviewed SHA-256, and removes only the verified recovery file. If content changes between the initial check and quarantine, the moved file remains at the journal-visible path for manual review. The UI shows that path, and retries resume the prepared or verified phase. Once a verified phase is durable, restart recovery no longer depends on catalog-location state that may have changed during the interruption. A file created later at the original destination is left intact.

New regressions cover a replacement before quarantine, a competing writer after verification, interruptions after quarantine and verification, and catalog-location changes before resume. The locked offline Windows command `cargo test --locked --offline --all-targets` passed 181 Rust unit tests, with eight ignored diagnostics, zero main-binary tests, and one MockRuntime event test. Migration-matrix, fresh/reopen, v18 upgrade and backup restore tests passed through schema 28. The restore tests first found that backup validation still capped accepted catalogs at 27. That check and its message were raised to 28 before the final passing run. `cargo fmt --check`, `cargo check --locked --offline --all-targets`, and `cargo clippy --locked --offline --all-targets` passed. Clippy retains six unrelated warnings.

On Node.js 26.15.0 and npm 11.21.3, `npm.cmd test -- --run` passed 139 tests across 40 files. `npm.cmd run build` passed with the existing OpenCascade `path` and `crypto` externalization notices and large-chunk warning. `npm.cmd run check:ipc` reported 172 registered commands, 145 literal frontend calls, 200 literal payloads, 26 typed-helper payloads and zero dynamic calls requiring review. `npm.cmd run test:cad` loaded one STEP and one IGES mesh. `npm.cmd audit --offline --audit-level=high` reported zero vulnerabilities from the available cache. Node 26 passed although repository CI targets Node 22.

`npm.cmd run tauri -- build --bundles msi` built an unsigned version 1.2.0 executable at 24,475,136 bytes with SHA-256 `68924BFB24BF3187B97B9A1C3A7DC43535EBAA0A15C36118565A013CD610AD7E`. MSI packaging then failed because the isolated runner could not resolve GitHub while downloading WiX. No installer was produced. The approved mapped network test folder was not visible through this shell, so no network fixtures were created or read. The prior junction fixture self-skips remain unverified.

The current source branch is `codex/meshory-development` at `6a76a5de195ebec6b951bb0a8fab7d74bb8942f1`, 350 commits beyond `main` and 346 ahead of the cached development remote, with three cached remote-only commits. The source commit adds one path, bringing the outgoing inventory to 194 paths. Screening all 194 outgoing paths, including 190 text files, found zero matches for the recorded credential, private-address, email, user-profile-path and fixture-path patterns. The sync inventory matched all 194 paths. No remote read or write was attempted under the earlier Auto-review decision. This documentation checkpoint adds one local commit, bringing the counts to 351 and 347. A repeat scan after the last documentation edit also found zero pattern matches and an exact inventory match.

Next task: continue A3/A4 acceptance with the remaining journaled file-operation invariants, prioritizing interrupted cross-volume transfers, recovery on unavailable destinations, permission/collision preservation, reparse-point behavior where fixtures are permitted, and failure injection for restore/rollback. Keep A4 installer, signing, WebView2 and full performance gates open. Continue B2 provider and artifact acceptance after A3/A4 checks. The network-share test gate remains blocked until the authorized folder is mapped in the execution environment.


## A3 persistent journal discoverability, 2026-12-17

Source commit 794f74d79960206deec0f69900da29b88d6460c8 keeps all prepared, running, review and undoing copy plans discoverable alongside the 20 most recent plans. The new regression creates 21 later completed plans and confirms an older interrupted undo remains visible and can be resumed.

The focused regression passed. The complete Windows command cargo test --locked --offline --all-targets passed 182 Rust unit tests, with eight opt-in diagnostics ignored, zero main-binary tests and one MockRuntime event test. cargo fmt --check, cargo check --locked --offline --all-targets and cargo clippy --locked --offline --all-targets passed. Clippy retains six existing warnings. The current source checkpoint has no frontend changes, so the prior 139 Vitest tests across 40 files and frontend, IPC/CSP, CAD and offline npm audit results remain the applicable frontend evidence.

npm.cmd run tauri -- build --no-bundle passed against this source checkpoint. It produced an unsigned version 1.2.0 executable of 24,474,624 bytes, SHA-256 F97B82AE4AA4560C22296627D0F92C44D8B4BABEEA04AC10A2DB3C09CC4328E6. Authenticode reports NotSigned. The earlier MSI attempt remains blocked because the isolated runner could not resolve GitHub to download WiX. No installer was produced.

The current source branch is codex/meshory-development at 794f74d79960206deec0f69900da29b88d6460c8, 352 commits beyond main and 348 ahead of the cached development remote, with three cached remote-only commits. The outgoing inventory remains 194 paths. No remote read or write was attempted under the earlier Auto-review decision. The documentation checkpoint adds one local commit, bringing the counts to 353 and 349. Screening all 194 outgoing paths, including 190 text files, found zero matches for the recorded sensitive-data patterns and an exact inventory match.

Next task: audit destination-ancestor reparse-point races between plan review and file creation. Extend the safe-copy regression where the runner permits disposable junction creation, and harden the pre-create path validation without writing outside the reviewed destination. Then continue A3 interrupted-transfer, permission, outage and disk-full acceptance.
