# Development progress

## Live checkpoint — 2026-12-29

- **Branch/version/sync:** branch `codex/meshory-development`, Model-Vault
  1.2.0. Local and origin HEAD are synchronized at `a81bc07`, adding bounded
  signed SVG dash offsets. PR #1 is open, draft and unmerged.
  P21 gallery correction at `d2fb295` passed Windows validation run
  `52458106586` and dependency audit run `52458106464`. Windows validation
  `52459877064` and dependency audit `52459877066` for `19d91b4` passed. The
  predecessor `2e941da` passed Windows validation `52466654059` and dependency
  audit `52466654063`; Windows validation run `52472048907` and dependency
  audit run `52472048838` are in progress for `a81bc07`. The prior
  GitHub `create_blob` denial remains in force and will not be retried.
  Untracked user `artifacts/` and `.pytest-tmp/` remain untouched.
- **Stage A:** 19/19 original functional packages complete (100% functional
  implementation); provisional baseline remains protected. Production
  acceptance is separately open.
- **Stage B:** 0/17 milestone scopes fully accepted. The 92 template
  classifications are 74 Not started, 3 Partially implemented, 15 Automated
  validation complete, 0 Functionally complete without automated validation,
  and 0 External acceptance complete. Subtotals: reference 74 not started,
  1 partial and 2 automated; additional 2 partial and 13 automated. The
  60-tool register is 45 not started, 14 partial, 1 automated. Shared engines
  are 2 not started, 12 partial and 1 automated. Functional estimates remain
  about 26% for Stage B and 45% overall; acceptance estimates are separate.
- **Latest validation:** the X12 SVG selection passed 23/23 (159 deselected),
  including CSS class line caps, dash arrays and signed offsets, exact
  cap/dash bounds, closed-manifold output
  and rejection cases; Python compileall and `git diff --check` passed. P21
  service selection passed 4/4, covering plain,
  brick, rune and panel themes, stable bounds, closed geometry and theme-label
  coexistence; StudioWorkspace passed 21/21; the Rust suite passed 234 tests
  with 8 ignored and no failures. `cargo fmt --check --manifest-path
  src-tauri/Cargo.toml`, `npm run check:ipc` and `npm run build` passed. The
  full Studio service suite last passed 289/289 after initial X12 text
  integration; it was not rerun for the SVG stroke increments.
  P21 gallery regression and earlier P21 tray tests passed. A focused audit
  run for X03 fonts, X14 phone stands,
  P11 lithophanes, X07 layered relief and X13 multicolor logos passed 23 tests
  (163 deselected). The build retains existing OCCT externalization and
  large-chunk warnings. Recovered X12 relative-unit, restricted CSS and
  extrusion regressions previously passed 3/3. After adding absolute/relative
  path-command equivalence, the X12 SVG-focused selection passed 18/18
  (158 deselected) and Python compileall passed. The direct new test compares
  line, quadratic, cubic and arc geometry and rejects cumulative coordinates
  beyond parser bounds.
- **Latest increment:** X12 line elements support butt, square and round caps,
  bounded positive `stroke-dasharray` patterns, and signed `stroke-dashoffset`
  through direct attributes, inline CSS and local classes. Odd dash lists
  repeat; one line emits at most 16 contours and dash-loop work is capped. The
  offset is limited to ±10000 user units and normalized into the pattern.
  Square/round dash gaps must exceed stroke width. Commit `a81bc07` is published
  and protected by `refs/codex/recovery-stageb-x12-dash-offset`.
- **Recent P21 increment:** P21 now supports plain, brick-groove, rune-mark and
  inset-panel exterior wall themes. The shallow relief is bounded to preserve
  the tray's external dimensions and minimum wall material; result metadata
  reports the selected style, feature count and depth. All three decorated
  meshes passed manifold/bounds checks, and rune relief works with either
  raised or recessed licensed-font labels. P21 remains partial because
  prompt-driven sculpted themes and external slicer/physical acceptance remain.
  Commit `dcd2b3a` is published within `2e941da` and protected by
  `refs/codex/recovery-stageb-p21-themed-walls`.
- **Recent X12 increment:** bounded one-line SVG text now uses bundled Aileron
  Regular or IBM Plex Sans catalog weights. Raster-derived glyph contours keep
  counters and report font/license provenance. Commit `3e658fa` is published
  in checkpoint `40f9189` and protected by
  `refs/codex/recovery-stageb-x12-licensed-text`.
- **Recent X12 increment:** direct visible-stroke `<line>` elements convert to
  closed rectangular contours with bounded width and butt caps. Commit
  `4dd2b42` is protected by `refs/codex/recovery-stageb-x12-line-strokes` and
  published within checkpoint `19d91b4`.
- **Recent X12 increment:** closed paths accept lowercase relative move, line,
  horizontal, vertical, quadratic, cubic and arc commands alongside uppercase
  absolute forms. Commit `4f70180` is published within checkpoint `5fbb041`.
- **Recent P21 work:** P21 builds bounded 1–4 by 1–4 compartment trays through
  the shared Manifold engine, with optional raised/recessed text using the
  explicitly licensed font engine. STL/3MF dimensions, label/font provenance,
  invalid bounds, closed geometry and cancellation cleanup have focused
  coverage. Source `c5dcd3c` and sync checkpoint `fa6e1f5`
  are protected by `refs/codex/recovery-stageb-p21-dice-tray` and
  `refs/codex/recovery-stageb-p21-sync-checkpoint` and published to the PR.
- **Register audit:** the 92 individual template rows in `TEMPLATE-CATALOG.md`
  were compared with the completion register and focused tests. Three catalog
  status labels had counted available automated functionality as partial only
  because physical/slicer acceptance was still open. After reconciling those
  labels, the exclusive states are 74 not started, 3 partial, 15
  automated-validation complete and 0 in the other three classes. Reference
  split: 74/1/2; additional split: 0/2/13. Partial rows are P21, X08 and X10.
- **Current task:** select and implement the next unblocked Stage B engine or
  template increment after completing the bounded X12 line-stroke path. X12
  native glyph outlines remain distinct from raster-derived licensed text;
  prompt-driven P21 themes and external acceptance remain open.
  X03's shared licensed font path and X14's angle, optional fit report and
  cable notch are already functionally covered and locally tested. Continue
  with the next independent P1 gap; X10 STEP processing
  has no local Blender/FreeCAD/Assimp runtime, and X08 real inference remains
  unavailable. External acceptance stays separately open.
- **Recent work:** T49 is published at c85be21: built-in simplification and
  every LOD report a bounded 96×96 orthographic raster IoU mismatch for valid
  principal-axis projections, with per-view and max/mean error. UI summaries
  cover direct jobs, batches and LODs. This finite raster estimate is not a
  continuous boundary or Hausdorff bound; quad output and external DCC review
  remain. T20/T21 mixed STL/OBJ/PLY batch and custom workflows, retained LODs,
  scoped export and provenance are also published; external engine/DCC
  acceptance and package comparison remain open. X03's shared licensed font
  engine is used by nameplates, text relief and other lettering workflows;
  X14's stand/cable-notch path is automated. Their remaining gates are external.
- **Next tasks:** finish bounded X12 line-stroke behavior; advance the next
  functional template/engine gap; monitor hosted checks for each source head.
- **Cargo artifacts:** before P21 Rust validation, `src-tauri/target` measured
  11.22 GiB: debug 8.36 GiB, release 2.85 GiB and temporary output rounded
  below 0.01 GiB. After validation it measured 11.03 GiB: debug 8.18 GiB,
  release 2.85 GiB and temporary output rounded below 0.01 GiB. Debug/build is
  7.18 GiB and debug/incremental 0.94 GiB; release/build is
  2.58 GiB and release/bundle 0.02 GiB. Examples and other listed generated
  directories round to 0.00 GiB. Prior detailed crate sizing identified
  modelvault, windows and windows-sys among the unusually large debug/build
  outputs. Usage is above the configurable 10 GiB target and below the 15 GiB
  review threshold. Routine validation used reduced debug symbols and
  disabled incremental compilation. No cleanup ran and no space was recovered.
- **Recovery:** X08 pipeline commits c034ac7 and d2794ca are covered by
  refs/codex/recovery-stageb-x08-photo-bust (pointing to d2794ca); X10
  multi-bore profile 1f60158 is protected at
  refs/codex/recovery-stageb-x10-multibore. Docs checkpoints are protected at
  refs/codex/recovery-stageb-x10-progress and
  refs/codex/recovery-stageb-x10-sync-review. T24 is protected at
  refs/codex/recovery-stageb-t24-cross-format. T23 is protected at
  refs/codex/recovery-stageb-t23-exact-glb-dedup. Existing X12, X14 and font
  recovery refs remain intact.
- **Blockers:** no provisioned TripoSR weights/worker inference or representative
  slicer/physical acceptance evidence is available here. X10 STEP conversion
  and physical fit remain open. Windows installer, network-share,
  reparse-point, signing and low-space acceptance remain external gates.
  No user decision blocks local software work.

## Historical checkpoint detail (superseded by the live checkpoint above)
## Current status — 2026-12-24

### Live checkpoint

- **Branch/commit:** `codex/meshory-development`; latest local commit
  `579bb46` (version `1.2.0`, Blender workflow engine integration). Local has
  sixteen
  unpublished commits; last verified remote/PR head is `9575deb`. Git HTTPS
  connectivity failed during fetch/push, so publication is pending. The
  outgoing increment includes public-safe app/docs only.
  Keep generated `artifacts/`
  untouched.
  T27 wires bounded SVG-first extrusion into reusable mesh workflows and the
  Automation Studio UI. T26 adds bounded dimensioned base attachment.
  T25 adds
  conservative binary STL repair through durable workflows. T21 adds bounded
  sequential LOD-set generation.
  T20 adds bounded batch simplification through
  durable workflows. Earlier `8040a6b` adds bounded deterministic
  GLB/ZIP batch validation and lossless packaging with per-file
  outcome/checksum reporting. GLB geometry optimization is not implemented.
  Keep generated `artifacts/` untouched.
- **Remote/sync:** Commits through `9575deb` are published to
  `codex/meshory-development`; draft PR #1 includes the provider and UI update.
  No push-triggered Actions run was returned for `9575deb`. The attempted
  `6bd5bd9` fetch/push failed to connect to GitHub on port 443; no publication
  was confirmed. Latest full Studio
  service tests passed **212/212** in 229.60 seconds and full Vitest passed
  **155/155** in 13.12 seconds. Rust library tests passed **217**, with 8
  ignored, in 114.62 seconds; `cargo check --lib` and `cargo fmt --check`
  passed. Frontend build passed with existing OCCT
  externalization and chunk-size warnings. Ruff is not installed in the venv,
  so lint/format checks were
  not run. T23 compaction validation #154 passed 153/153. No previous
  create_blob denial is being retried.
- **Stage A:** 19/19 original functional packages complete; zero functional
  requirements outstanding. The protected provisional baseline remains in
  `STAGE-A-BASELINE.md`; production acceptance remains separately open.
- **Stage B:** 0/17 milestone scopes and 0/60 named tool capabilities fully
  accepted; tool classifications are now 44 not started and 16 partial. Template
  classifications: 76 not started, 12 partial, 0 functionally
  complete, 4 automated-validation complete, 0 externally accepted. Reference
  split 75/1/1; additional split 1/11/3. Shared engines: 2 not started, 11
  partial (including E13 optional mesh providers); 3 AI providers registered,
  0 real-inference accepted. B5-T20, T21,
  T24, T25, T26, T48 and T49 are partial; template classifications are unchanged. Aggregate
  register counts: 124 not started, 41 partial, 4 automated-validation complete.
  Approximate scope estimates
  remain Stage A 100% functional, Stage B 25%, overall 44%; these are separate
  from external acceptance.
- **Current task:** B5 reusable optional mesh providers. Blender cleanup,
  decimation, smoothing, transforms and UV unwrap can now be workflow steps
  beside QuadriFlow; service jobs reserve output quota for each such step,
  validate outputs and keep inputs immutable. Full Studio service tests pass
  **214/214 in 236.64s** with `pytest -q --basetemp=.pytest-temp`; the focused
  Blender/QuadriFlow workflow selection passed 4/4. The earlier suite run
  using sandbox-managed temp paths showed seven artifact-path failures; all
  seven passed under the repository-local temp root, and the complete rerun
  passed. Full Vitest 156/156 and production build pass with existing warnings;
  Rust 217 passed with 8 ignored in the last run. No external engine is
  installed or executed. Next P1: integrate the Blender node into a concrete
  template workflow and define validated mesh output limits; remote worker
  transport remains B2 work.
  No external engine is installed or executed. Next P1: use the Blender
  workflow capability from a real template workflow and define validated mesh
  output limits; separately, remote worker transport remains B2 work.
  Model Workshop exposes
  detected AutoRemesher, Instant Meshes and Blender with operation-specific
  controls and sampled deviation results. Latest full suites are service
  206/206 and Vitest 154/154. IPC checks pass. One earlier concurrent run hit
  Windows temporary-directory cleanup contention in the existing timeout
  regression; isolated and serial reruns and the full suite passed. Rust format, 7
  focused Rust tests and `cargo check --lib` passed for the Tauri command
  boundary. No external engine has run. Next: test sampled deviation across
  varied geometry and define justified tolerance policy; real-engine acceptance
  remains unavailable. Current UI follow-up exposes safe engine version and
  capability details without executable paths; latest build and focused UI
  tests passed 4/4. Next P1: expose the shared remesh providers inside durable
  workflow/template execution when the service integration can be tested.
  The engine
  comparison, common metadata records, environment/PATH discovery, standard
  Blender install-root discovery, and isolated subprocess runner are in place.
  The filtered service/provider suite passes **38/38**, covering provider
  discovery, AutoRemesher and Instant Meshes queue selection, Blender adapter/job settings,
  Instant Meshes argument selection, timeout settings, cancellation,
  unavailable engines and OBJ validation. These tests do not prove real engine
  execution. No external engine has run. The parsed actual quad count and
  requested-count delta appear in job validation. Next: expose provider
  availability and bounded remesh/Blender controls in Model Workshop, then add
  geometric deviation reporting.
  The last full service/engine suite passed 114/114; the latest SVG-focused
  suite passed 10/10.
  E01 SVG parsing for X12/T27 has bounded root,
  group and shape transforms now compose under matrix/translate/scale/rotate/
  skew handling; root/group composition, transform-chain and nesting limits,
  mirrored extrusion and end-to-end service regressions pass locally.
- **Implemented this increment:** T28 adds shared, bounded Aileron text-mask
  and heightfield-relief processing. A new font-to-3D workflow emits an STL
  with dimensions and CC0 font provenance; existing X03 nameplates and X04
  multicolor signs now reuse the shared text renderer. T28 remains partial
  because curved glyph outlines and additional font families are not covered.
  B6-T27 adds a durable SVG-first workflow
  source using the shared multi-contour/hole extrusion engine, supports
  downstream mesh analysis, validates file size and node order, preserves the
  SVG source and records workflow provenance. The shared engine flattens
  quadratic/cubic curves with fixed bounded sampling and elliptical arcs and
  now has bounded root/group/shape affine transforms; the full service suite
  passed 96/96 locally before the latest focused OBJ cancellation check.
  CSS/unit values, broader export and external slicer
  checks remain. B6-T26 adds a durable
  workflow node that sizes
  rectangular or circumscribed circular bases for STL, OBJ and PLY through the
  shared conversion and manifold Boolean engines. The current increment
  corrects circular envelope reporting and adds six shape × format regressions.
  Representative slicer and physical-fit acceptance remain external.
- **Latest X11 increment:** preserve the standard 42n−0.5 mm body size and
  nominal 0.5 mm inter-bin gap independently from the exposed foot-clearance
  parameter. Body, mating-foot and overall footprints are reported separately;
  synthetic dimensional regressions passed Windows validation #155. Optional
  3 mm × 6 mm M3 bores and a 2×1 closed-manifold regression are in local commit
  `5cac6b1`; socket-profile comparison and test are local, uncommitted and
  unrun. Physical fit remains external.
- **Latest implementation increment:** T23 adds opt-in lossless GLB JSON
  chunk compaction to the existing batch package tool. It retains parsed JSON
  values, preserves binary/other chunk payloads byte-for-byte, emits source and
  output hashes, and reports bytes saved per file and in aggregate. The
  Processing Center exposes the option. GLB geometry optimization remains
  missing. The synthetic service regression is included in Windows validation
  #154; local Python 3.12/uv remain unavailable.
- **Latest closed increment:** shared SVG parsing now flattens quadratic/cubic
  contours into eight segments per curve and elliptical arcs into bounded
  angular segments, capped at 256 vertices per contour. X12 and T27 consume
  the same engine. Windows CI #153 and dependency audit #148 passed; its
  service suite passed 152/152, frontend/backend passed, and dependency audit
  passed. This also closed the updated T22 manifest regression.
- **T22 follow-on:** connected-part export now records source SHA-256 and
  reconciles source/output triangle totals in its deterministic manifest; the
  Processing Center shows the connectivity basis and source hash. Its updated
  synthetic regression passed in Windows validation #153.
- **Latest actual validation:** Windows CI #155 passed (153/153 service tests,
  frontend and backend jobs); dependency audit #150 passed. Windows #154
  also passed the T23 compaction suite 153/153. Current socket/affine service
  tests have not run because Python 3.12/uv are unavailable locally and
  publication is blocked by the review usage limit. For T23,
  `npm test -- --run` passed 152/152, `npm run build`
  passed with existing OCCT externalization and bundle-size warnings, and
  `cargo fmt --all -- --check`, `npm run check:ipc`, and `npm run cargo:check`
  passed. `npm run cargo:test` passed 217 Rust tests and one MockRuntime test;
  8 were ignored. No Rust source changed in the X11 socket or SVG work. Cargo
  target measured 10.97 GiB before and after these checks (debug 8.12 GiB,
  release 2.85 GiB); above the 10 GiB target and below the 15 GiB review trigger,
  so no cleanup ran. The visible C: volume had 25.70 GiB free at the latest
  read-only check; no Cargo/rustc/Python/uv/npm/Node processes were active.
  Prior full Vitest passed 152/152; `npm run build` and Python
  compileall passed. T28 tests verify Aileron/CC0 metadata,
  an 80×24×3 mm closed manifold text relief, and X04's shared-renderer 3MF
  output. Existing OCCT externalization and chunk-size warnings remain. The
  latest locked offline Cargo check and format check passed at T27; T28 changed
  no Rust files. X11 focused 3×3 and invalid-dimension tests passed 2/2.
  Frontend Vitest passed 152/152, the production frontend build passed, and
  `npm run cargo:check`, `npm run cargo:test`, Cargo formatting and IPC checks
  passed for T23 settings/wiring (217 Rust tests plus one MockRuntime test; 8
  ignored). Python 3.12 and `uv` remain unavailable locally (only a Microsoft Store Python shim
  is exposed), and no system-level installation was attempted.
  T27 regression verifies nested SVG holes, downstream analysis, source
  preservation, the 256 KiB limit and invalid node order. The prior T25 full
  suite passed 83/83, verifying correction of an
  inverted closed tetrahedron and capping of an open tetrahedron; output passed
  manifold checks and sources stayed unchanged. The
  preceding T20 batch regression and full 80-test Studio suite passed; T20's
  full Vitest passed 148/148. The default sandbox temp location caused two
  artifact-upload failures; affected tests passed with the workspace-local base. The prior
  T24 service regressions passed 2/2, including full STL↔PLY triangle-record
  round trip and invalid-index rejection; Cargo format check and focused Tauri
  operation allowlist test passed. The preceding T48 integration had 138/138 full service
  tests and 217 locked offline Cargo unit tests plus one MockRuntime test pass
  (8 ignored). Clippy passed with 8 existing warnings.
- **Cargo storage:** latest measured total 10.97 GiB (`debug` 8.12 GiB,
  `release` 2.85 GiB) after tests. The earlier `debug` 8.30 GiB / 11.15 GiB
  measurement predates this validation; no cleanup ran.
  Debug `build` is 7.15 GiB and `incremental` 0.91 GiB; release
  `build` is 2.58 GiB and `bundle` 0.02 GiB. This is above the configurable
  10 GiB target but below the 15 GiB cleanup-review trigger. Largest generated
  files are duplicate/debug modelvault `.lib` and `.pdb` outputs. The
  `Invoke-CargoValidation.ps1 -Task test` pass kept protected Stage A artifacts
  untouched.
- **Next exact task:** execute the local synthetic E01 affine-transform test
  on a supported Python 3.12/uv environment or hosted CI after permitted
  synchronization; fix results, then continue with the next unstarted Stage B
  template/engine. Local commit `5cac6b1`; remote `24c1bd2`; one committed
  outgoing change plus dirty X11 socket/E01 work.
- **Next major tasks:** continue shared mesh workflow capabilities and apply
  them across the relevant tools/templates; advance processing infrastructure
  and B2–B16. Keep Stage A external installer,
  network-share, junction, low-space, corpus, slicer, physical and signing
  acceptance visible but separate.
- **Blockers:** external Stage A release checks still need the Windows/manual
  acceptance environment. No user action is needed for the current local
  implementation.
### Recent completed increments

- `201aaf6` clears detached-source resume markers transactionally; `8046016`
  preserves companion/version edges in portable metadata; `516c2c0` tests
  interrupted scan recovery; `b9a2afc` adds bounded custom-thumbnail metadata;
  `34e3316` reports structured portable-import results; `bd3ad4b` includes AMF
  in archive/geometry cache invalidation; `0adecb4` rejects non-Float32 OFF
  coordinates and fixes concave polygon coverage.
- The reviewed tree and commit history must exclude uncommitted Studio files
  and generated `artifacts/`; these remain preserved in the working tree.

### GitHub hosted evidence

- Windows validation #101 and Dependency audit #96 passed for synchronized
  head `c6d1ad8bae2159549c0a350679c6b0eae2d1d35b`. The draft PR was updated to
  this head. Windows validation #100 and Dependency audit #95 also passed on
  the preceding preview-evidence checkpoint.

### Cargo build storage

The initial target measured 19.02 GiB: debug used 16.52 GiB (13.43 GiB under
`debug/build`, 2.85 GiB incremental), while release used 2.50 GiB (2.24 GiB
under `release/build`). The debug `build/modelvault` subtree alone consumed
8.41 GiB across old fingerprints. Cargo's supported dry-run and process checks
preceded `cargo clean --profile dev`; it removed 16,522 generated files and
recovered 16.56 GiB while preserving protected release and preview outputs.

The latest pre-packaging measurement was 7.48 GiB: debug 4.65 GiB, release
2.83 GiB, debug build 4.32 GiB, release build 2.58 GiB, and debug incremental
0.27 GiB.
Deps, bundle, examples and tmp subdirectories measure 0.00 GiB at the displayed
precision. This remains below the cleanup target. The optimized
last successful pre-schema-30 executable is 24,686,592 bytes with SHA-256
`7917EDAE288183B7FFF314EEF96DE3521D65C13A613A982F34A04C2A9C5F5EA8`. The
release directory also contains reproducible build-script outputs.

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
the latest automated validation, so no cleanup was needed. Isolated NSIS
NSIS packaging raised the target from 7.48 GiB to 7.49 GiB; MSI packaging
raised it to 7.50 GiB (debug 4.65 GiB, release 2.85 GiB), still below the
configured target. No cleanup ran and no
build performance was sacrificed.
### Repository and synchronization

The dedicated development branch remains `codex/meshory-development` and is
fast-forward synchronized at the Stage A transition checkpoint
`26e9dcee84b84681184d977c505b4601a525af21`; subsequent X13 implementation and
baseline/register documentation are currently uncommitted pending final
checks. Draft PR #1 remains open. Windows validation #105 and Dependency audit
#100 passed on `6da8325`. The earlier `create_blob`
denial was specific to that action; later approved pushes succeeded, and the
denied action was not retried. Existing recovery refs/bundle and dirty Meshory
source/tests remain preserved. Generated `artifacts/` and all dirty Stage B
files are excluded from Stage A publication.

### Finite requirements and milestone status

The Stage A scope is locked in `STAGE-A-COMPLETION.md`: **19/19 functional
acceptance packages complete; zero original functional packages outstanding.**
The count consolidates original phases 1–10, subsequent v1.x work, the ten
recovered v1.2 milestones, and A1–A3. Newly conceived optimizations are not
added to this count. Stage A functional implementation is 100%, and its
provisional baseline is established. Stage A production acceptance remains
open. Stage B implementation is authorized; the finite register in
`STAGE-B-COMPLETION.md` tracks 17 milestones, 60 named tool capabilities, and
92 templates separately. Its current implementation estimate remains
scope-weighted and is not a claim of external acceptance.

| Milestone | Status | Remaining gate |
|---|---|---|
| A0 | Complete | Audit and original requirement crosswalk are established. |
| A1 | Complete | Functional identity, fingerprint, cache, review, cancellation and migration packages pass deterministic tests; external corpus precision remains in A4 acceptance. |
| A2 | Complete | Finite catalog, indexing, archive, recovery, backup, metadata, print and companion-file packages pass deterministic tests; external environment checks remain. |
| A3 | Complete | Safe planning, copy-only execution, journal, recovery and undo packages pass deterministic tests; external filesystem checks remain. |
| A4 | Partial | Local Rust/frontend/security checks, clean Windows preview plus MSI/NSIS package generation, preview launch/isolation, Node 22 CI and dependency audit pass. Installer-use and real network/reparse-point acceptance remain open for production release. |
| A5 | Functional baseline established | Provisional v1.2.0 baseline `26e9dcee84b84681184d977c505b4601a525af21`, protected by `codex/model-vault-stage-a-provisional-1.2.0`; external production acceptance remains open. |

Stage B milestones B0–B16 and all per-tool/template rows are registered in
`STAGE-B-COMPLETION.md`. The preserved X13 increment is under full validation.

### Implemented functionality since the assignment began

Model-Vault includes versioned geometry identity and source hashing,
content-bound archive/member/thumbnail invalidation, stale fingerprint and
thumbnail rejection, bounded/cancellable archive work, local indexing and
monitoring, scheduled scan recovery, metadata search and batch editing,
backup/restore retention, print records, sidecar-aware previews, conservative
relocation, and reviewed copy operations with durable recovery and undo.

Preserved Meshory work includes the integrated workspace, authenticated durable
Python service, bounded jobs/artifacts, job history and diagnostics, provider
inventory, workflow editing/execution, mesh/image processing, printable
STL/3MF primitives, selected templates, and REST/MCP integration. The current
working-tree audit records executable portions in 2/77 reference templates
and 13/15 additional templates; three optional provider integrations are
registered, while real inference and external acceptance remain unverified.

### Latest actual validation

- Clean committed snapshot `2c0c80a`: Node.js 26.15.0/npm 11.21.3; Vitest
  passed 146 tests across 42 files; TypeScript/Vite production build passed;
  `npm.cmd run check:ipc` and `npm.cmd run test:cad` passed. The IPC checker
  reported 173 commands, 146 literal calls, 207 literal payloads, 26 typed
  helper payloads and zero unresolved dynamic calls. STEP and IGES each
  produced one mesh.
- The isolated Windows Tauri no-bundle build from the clean snapshot passed
  with Rust/Cargo 1.100.1 and the stable MSVC toolchain. Its 24,782,336-byte
  executable is preserved at
  `artifacts/preview/ModelVault-Preview-StageA-2c0c80a.exe`, SHA-256
  `0C37E6AB255AD750F45B5DCDD877E61B6FE18B5DE7AA7FAD918A7793B9F9F017`.
  The existing preview baseline was preserved. No MSI/NSIS was generated.
  The preview was then launched in the current Windows desktop profile.
  Settings reported a catalog directory under the distinct
  `app.modelvault.preview` identifier, and the welcome screen showed zero
  models with no configured library root. The exact profile path is kept local;
  clean-profile WebView2 acceptance remains open.
- Current working tree: `npm.cmd run cargo:test` passed 216 Rust unit tests
  plus one MockRuntime event test; eight optional/network diagnostics were
  ignored. `cargo:check`, `cargo:fmt`, and `cargo:clippy` passed; Clippy has six
  existing warnings and no correctness findings. Rust tests cover failed and
  interrupted first restore, migration/reopen, same-size/same-timestamp archive
  replacement, changed archive members, stale geometry and thumbnails,
  interrupted archive processing, unavailable-source recovery, large archive
  streaming, and safe copy/undo recovery.
- Hosted Windows validation #99 and Dependency audit #94 passed at `10112a7`;
  Windows jobs used Node.js 22. Six existing Clippy warnings and Vite's OCCT
  browser externalization/large-chunk warnings remain noncritical.
- Cargo target was 7.48 GiB before and after formatting, tests, check and
  Clippy: debug 4.65 GiB (build 4.32, incremental 0.27), release 2.83 GiB
  (build 2.58); deps/bundle/examples/tmp reported 0.00 GiB at two-decimal
  precision. No cleanup ran. The shell reported 30.00 GiB free on its visible
  C: volume; this is not a host-volume capacity claim.

### Defects, blockers, and estimated effort

No P0 security, correctness or data-integrity regression was reproduced in
the latest full Rust suite. Remaining issues are acceptance gates, not missing
functional packages: clean-profile WebView2 behavior, installation/upgrade/
rollback/reinstall checks, reachable network-share/ACL behavior, and permitted
reparse-point/low-space fixtures. MSI and NSIS packages are generated and
metadata-verified; an elevated MSI administrative extraction passed. The
approved network fixture location is not mounted, and managed-shell junction
creation is denied. User involvement is needed for native installer and
clean-profile checks and unavailable external storage checks. No current
GitHub publication denial is active.

The six Clippy warnings and known frontend bundling warnings are noncritical.
Do not repeat unchanged junction audits or pursue optional worker-side
sidecar rendering while Stage A's original functional count is complete.
Estimated remaining Stage A release work is 1–2 engineer-weeks after required
tools and desktop/storage access are available; Stage B remains approximately
4–8 engineer-months, excluding hardware, licensing, review, and external waits.

### Exact resume point

Continue A4/A5 only: (1) validate clean install, compatible upgrade,
rollback, uninstall, reinstall, and data preservation using disposable data;
(2) complete clean-profile WebView2 plus network, ACL, reparse-point and
controlled low-space checks
where the supported environment permits; (4) record the standalone baseline
only after every mandatory Stage A gate passes. Keep Stage B implementation
paused and preserve its existing uncommitted source. For complete historical
checkpoints, see [development history](DEVELOPMENT-HISTORY.md) and the entries
below; manual and hardware gates remain in
[`EXTERNAL-ACCEPTANCE-CHECKLIST.md`](EXTERNAL-ACCEPTANCE-CHECKLIST.md).

## Exact resume point

The current work is the preserved B12 X13 multicolor-logo implementation. Full
frontend (146/146), Python service (105/105) and Cargo (216 passed, eight
ignored plus one event test) suites passed; frontend production build and
`compileall` passed. `cargo fmt --check`, `cargo check` and Clippy are still
running when these results were written; capture their final result before
committing. The X13 implementation also has focused tests for closed
material-separated 3MF shells, validation, cancellation and the authenticated
job path. `uv` is unavailable in this environment; the existing Python 3.12
service virtualenv was used. Next: finish Rust checks, measure Cargo target
usage, update progress with final results, review the complete outgoing source
and docs diff, commit only intended files (never `artifacts/`), publish via the
authorized reviewed GitHub branch, then continue the next P1 Stage B
requirement. Stage A external acceptance remains open separately.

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

At this historical checkpoint, this A2 source and documentation increment was
local only. The earlier denied blob action was not cleared for retry; later
approved Git pushes are recorded in the live checkpoint above. The separate
pre-existing Studio work and generated artifacts remain excluded. Stage A is
still the active gate.
Next implementation task: continue an identified A2 format/sidecar gap with a
focused regression, then proceed to outstanding A1 and A3 requirements.

## Latest A2 scanner format invalidation fix — 2026-12-18

The scan cache paths now use one bounded geometry-format predicate for changed-content invalidation, interrupted-scan revalidation, and normal cached-file hashing. AMF had been accepted by the geometry analyzer but omitted from these scanner checks; a same-size/same-timestamp AMF edit could therefore preserve stale geometry fingerprints, thumbnail entries, or saved resume work. AMF is now included under the same 64 MiB bound as STL, OBJ, PLY, OFF, and 3MF.

Regression coverage exercises AMF replacement with identical size and modification time after a source is unavailable, during a normal scan with cached thumbnail data, and when resuming completed work after interruption. A format/bounds test covers all six supported geometry formats and rejects unrelated extensions and out-of-range sizes. The complete locked Rust suite passed 216 tests, eight optional diagnostics were ignored, and the MockRuntime event test passed. Cargo check, Clippy, and formatting passed; Clippy retained six existing warnings. Cargo target usage remained 7.48 GiB. Frontend sources did not change in this increment. Stage A remains open; the next task is continue the remaining A2 format/sidecar lifecycle gaps with a focused reproduction before advancing to A1/A3 work.

## Latest A2 OFF parser hardening — 2026-12-18

The OFF parser already uses Three.js polygon triangulation; the inventory had left concave-face correctness as an open format assumption. A synthetic concave L-shaped face now verifies the output triangles cover area 3 without filling the notch. Coordinates that are finite as JavaScript numbers but overflow the Float32 geometry buffer are now rejected instead of producing infinities. The focused suite passed 2/2, full Vitest passed 146 tests across 42 files, and `npm.cmd run build` passed with the existing OpenCascade externalization and large-chunk warnings. Rust and IPC contracts were unchanged in this increment. Stage A remains open; continue remaining A2 format/sidecar behavior with a concrete fixture, then advance to A1/A3 requirements.
