# Development progress

## Current status — 2026-12-23

### Live checkpoint

- **Branch/commit:** `codex/meshory-development`; latest published head
  `183f1ae1f7134c604bdc21ccc34c63713a64de46`; application version `1.2.0`.
  Local and remote are synchronized at this commit. Recovery
  refs/bundle and protected installer artifacts remain preserved; generated
  `artifacts/` stays untracked and excluded.
- **Remote/sync:** X12 and X11 increments are published and draft PR #1 is
  current at `183f1ae`. The connected Actions lookup returned no run/status
  records on its first check. The subsequent PR diagnostic reports JavaScript
  passed; frontend, backend, studio-service and Rust jobs are still running.
  Prior green runs are recorded below.
  The
  earlier `create_blob` denial did not block the later approved pushes.
  The older `create_blob` denial was specific to that action and is not a
  blanket ban on Git synchronization. That denied action will not be retried.
- **Stage A countdown:** **19/19 finite functional acceptance packages
  complete; zero original functional packages remain outstanding.** The
  sidecar-aware visible preview path and typed background deferral satisfy the
  original thumbnail contract; rendering those sidecars inside background
  workers is tracked separately as an optional optimization. The exact
  register and evidence are in
  [STAGE-A-COMPLETION.md](STAGE-A-COMPLETION.md). The **functional completion
  gate is closed** at 100% by count. The provisional baseline is recorded in
  [STAGE-A-BASELINE.md](STAGE-A-BASELINE.md). Stage A production acceptance
  remains open for manual installer, clean-profile, network, reparse-point,
  low-space, corpus and signing/provider checks.
- **Stage B:** implementation resumed under the user's explicit authorization.
  Its finite register is in `STAGE-B-COMPLETION.md`: 0/17 milestones and 0/60
  named tool capabilities are fully accepted; all 92 templates have explicit
  classifications (76 not started, 12 partial, 4 with automated validation
  complete for their implemented workflows). Reference templates split as
  75 not started, 1 partial and 1 automated-validation complete; additional
  templates split as 1 not started, 11 partial and 3 automated-validation
  complete. Shared-engine register: 12 capabilities (3 not started, 9 partial,
  0 complete); AI integrations: 3 registered and 0 real-inference accepted;
  infrastructure B2/B13/B15: 3 partial, 0 complete. Overall Stage B has 0/17
  milestone scopes fully accepted. Scope-weighted implementation estimate remains approximately 25%;
  overall project estimate is approximately 44% across the larger Studio
  scope. These are implementation estimates, separate from acceptance. Three
  provider integrations are registered (TripoSR, ComfyUI and rembg); real
  inference remains unverified. X12 now uses a shared extrusion engine for up
  to 16 disjoint closed contours. X11 now has per-cell foot bands matching the
  documented dimensions and 7 mm total height units. The stacking interface,
  hardware recesses, tolerance control and external fit remain open.
- **Latest actual local validation:** On clean committed snapshot
  `2c0c80a`, Vitest passed 146 tests across 42 files; TypeScript/Vite production
  build and the isolated Windows Tauri no-bundle build passed. The preview is
  `artifacts/preview/ModelVault-Preview-StageA-2c0c80a.exe` (24,782,336 bytes,
  SHA-256 `0C37E6AB255AD750F45B5DCDD877E61B6FE18B5DE7AA7FAD918A7793B9F9F017`).
  On the current working tree, locked offline Cargo tests passed 216 unit tests
  and one MockRuntime event test; eight optional/network diagnostics were
  ignored. Cargo check and formatting passed; Clippy passed with six existing
  warnings. The clean-snapshot IPC/CSP and STEP/IGES smoke checks passed.
  The preview was launched in the current Windows desktop profile. Its Settings
  view reported a catalog directory under the distinct `app.modelvault.preview`
  identifier; the welcome screen showed zero models and prompted for a source,
  confirming no library root was configured or scanned. The exact profile path
  is kept local. GitHub Windows validation #105 and Dependency audit #100
  passed on `6da8325`. The clean `2c0c80a` Stage A snapshot also produced an
  unsigned isolated NSIS preview installer (8,969,145 bytes; SHA-256
  `8EA488788953FA5BE0155115445776BF3777F93BF1F150E613FFDBC92CE684A0`) and
  matching MSI (12,455,936 bytes; SHA-256
  `2AE3BFC96CA3E7C7CFD8C40BC61D15304F8EFB8E8C89C05A6C3449CD96C79643`). The
  package acceptance script verified both hashes, unsigned status, app id and
  versions. An elevated MSI administrative extraction passed and verified the
  extracted executable as ModelVault Preview 1.2.0. Install/upgrade/rollback
  acceptance remains open.
  The JavaScript audit found high-severity `parse5` advisories through pinned
  `jsdom 26.1.0`; upgrading the exact test dependency to `jsdom 31.3.0` removed
  the finding. On Node 26.15.0, all 146 Vitest tests, the production build and
  `npm audit --audit-level=high` passed. Windows validation #105 and Dependency
  audit #100 both passed on `6da8325`, including the Node.js 22 frontend job.
- **Latest Stage B validation:** X11/gallery-focused service tests passed 6/6.
  They cover profile dimensions, closed foot edge incidence, total
  footprint/height, deterministic STL bytes and STL-to-3MF report. Python
  `compileall` passed. The complete service suite reported **104 passed, 6
  failed**: each failure was WinError 3 during `ArtifactStore.publish_existing`
  when a `.partial` upload disappeared before `os.replace` in the sandbox
  pytest temp tree. That test passed in isolation, and rerunning the full suite
  with an explicitly fresh temporary root inside the workspace passed **110/110
  in 135.20s**. The owned workspace temp root was removed after the run.
  X12-focused Vitest passed 3/3; frontend
  production build passed with existing OCCT externalization and large-chunk
  warnings. Five focused Python service tests passed, including multi-contour
  closed 3MF output, nested-hole rejection, cookie-cutter regression and
  reproducible export; Python `compileall` passed. The initial frontend check
  asserted Printing Studio copy in an AI Studio-only server render; that
  misplaced assertion was removed and the focused test passed on rerun. The prior
  X13 full validation remains: Vitest 146/146; Python service tests 105/105
  (4m33s) and `compileall` passed using the
  existing Python 3.12.16 `.venv`; `uv` is not on PATH. `cargo test --locked
  --offline` passed 216 tests, eight optional/network diagnostics ignored, and
  one MockRuntime event test. The targeted X13 Rust test passed 1/1. Rust
  formatting, check and Clippy passed; Clippy reports six existing warnings.
- **Cargo storage:** after the full Rust validation, `src-tauri/target` is
  **11.11 GiB** (debug 8.25 GiB, release 2.85 GiB). This is above the 10 GiB
  target but below the 15 GiB cleanup-review threshold; no cleanup ran. The
  largest generated directories are debug/build 7.10 GiB (2.83 GiB under
  Model-Vault build hashes, including a 1.17 GiB `.lib`) and debug/incremental
  0.91 GiB; release/build is 2.58 GiB. No Cargo/rustc process was active during
  measurement. The earlier approved Cargo cleanup recovered 16.56 GiB. Protected
  preview/install artifacts and automatic threshold checks remain in place.
- **Current task:** Update the live validation record after the X11 increment
  and full service suite pass. Stage A is
  baselined for functional development; external production acceptance remains
  open and is not blocking Stage B.
- **Next major tasks:** (1) implement and test X11 stacking socket/lip and
  tolerance control; (2) add supported hole/bridge semantics and raster
  vectorization to the shared SVG engine, then integrate X12; (3) advance other
  high-priority shared-engine and template requirements in
  `STAGE-B-COMPLETION.md`; (4) continue the consolidated Stage A external
  acceptance checklist separately.
- **External blockers:** Stage A clean install, upgrade/rollback, uninstall,
  clean-profile WebView2, mapped network, junction/reparse-point, controlled
  low-space, independent corpus, slicer and hardware checks remain open for
  production acceptance. The user will perform or authorize these separately.
  They do not block functional Stage B work. No current security denial is
  active; publication still uses reviewed GitHub operations.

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
