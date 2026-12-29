# GitHub synchronization review

## Stage B E12 inclusive condition gates — 2026-12-29

Durable workflow conditions now support inclusive `gte` and `lte` comparisons
alongside `gt`, `lt` and `eq`. Python and the visual-workflow parser validate
the same bounded operator set. Tests exercise true inclusive boundaries and a
false strict boundary. The conditional service selection passed 1/1 (216
deselected, 5.59s); `WorkflowEditor.test.ts` passed 12/12.

## Stage B E12 Boolean step rerun — 2026-12-29

Completed Boolean workflow steps now rerun as a standalone durable operation
using the previously recorded primary and secondary artifact hashes. The API
validates availability of both immutable inputs, the service executes the saved
Boolean operation, and Tauri stores the operand hash in run parameters. The
focused service selection passed 2/2 (215 deselected, 6.70s), the Studio
workspace file passed 29/29, Rust library check and formatting passed, and the
frontend production build passed with existing OCCT externalization and
chunk-size warnings. The outgoing ten-file inventory is `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/PROGRESS.md`, `docs/STAGE-B-COMPLETION.md`, `docs/SYNC-REVIEW.md`,
`src-tauri/src/studio.rs`, `src/StudioWorkspace.tsx`,
`src/StudioWorkspace.test.tsx`, `studio-service/meshory/api.py`,
`studio-service/meshory/workflows.py`, and `studio-service/tests/test_service.py`.
The outgoing code and tests preserve both recorded inputs and permit rerunning a
Boolean rerun job. Commit `779ce4d9e33bd2c708ca3e4888acacf452d1d25e` was pushed
from fetched head `b11ac13`; the outgoing ten-file inventory was reviewed and
contained no credential-pattern matches. PR #1 was updated. Windows validation
and Dependency audit are in progress for this head.

## Stage B P21 motif prompt safety — 2026-12-29

The bounded P21 description resolver now rejects negative prompt wording
(`no`, `not`, `without`, `avoid`, `exclude`, `excluding`, `except`, and
`instead of`) before motif classification. This prevents a description from
activating details the user asked to omit. Existing positive one-to-three-family
resolution is unchanged. The focused selection passed 3/3 (214 deselected,
10.95s). The outgoing increment touches the six P21/engine/progress/sync
register documents and `studio-service/meshory/print_primitives.py` plus
`studio-service/tests/test_service.py`. Existing untracked output remains
untouched. The public-safe diff was reviewed against `f01818e`, contained no
credential-pattern matches, and was fast-forward pushed as `3f4a68f` and
`996a6c7`. PR #1 remains open/draft/unmerged. No hosted workflow runs were
returned for `996a6c7`; the two runs for `f01818e` were in progress at the
previous check. The P21 workflow-status checkpoint `874b819` was then pushed
with no remote divergence.

## Stage B X12 automatic tspan flow — 2026-12-29

X12 now accepts up to four tspan lines either with paired explicit x/y positions
or with automatic line flow from the parent text position at 1.2 times the
selected font size. Mixed explicit and automatic positions reject. A focused
regression compares flowed output with equivalent explicit baselines and retains
licensed per-line font and provenance coverage. The focused tspan/filled-stroke
focused selection passed 2/2 and the full SVG selection passed 29/29 (187 deselected, 57.39s).

A separate filled-plus-dashed experiment remained unsafe: the Boolean output
contained one expected main contour and four detached fragments. The explicit
rejection and its regression remain. Existing user artifacts and pytest
basetemp directories were preserved. Commit `da0fec101397f8871c6bf24596048ed686f33632`
was reviewed against the fetched remote head `09b6504c43cc79ef32c215524555fde25f54e8b5`;
its eight-file inventory contains the two service files and six requirement,
engine, catalog, progress and sync documents. A credential-pattern scan over
the outgoing diff returned no matches. Both commits were fast-forward pushed;
PR #1 was updated and remains open/draft/unmerged. Windows validation and
Dependency audit are in progress for `f01818e73328d4ab643a8df06f4e60f88abad73b`.
The workspace remains otherwise free of tracked changes; existing untracked
artifacts were left untouched.

## Stage B P15 relief wall art — 2026-12-29

The P15 grayscale relief plaque workflow is recorded in commit
`1dbe46070bcf6caf23195d8b89e4d0e3b71aeecd`, protected by
`refs/codex/recovery-stageb-p15-relief-wall-art`. It was pushed after fetching
`origin/codex/meshory-development` and confirming the remote was an ancestor.
The local and remote development branch heads now match. PR #1 was updated and
remains open, draft and unmerged. Its Windows validation and Dependency audit
were running for this head at checkpoint time.

The public outgoing inventory was reviewed and contains only these ten
tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/TEMPLATE-CATALOG.md
    src-tauri/src/studio.rs
    src/StudioWorkspace.test.tsx
    src/StudioWorkspace.tsx
    studio-service/meshory/image_tools.py
    studio-service/meshory/print_gallery.py
    studio-service/tests/test_service.py

No credential-like key or private-key marker was found in the outgoing diff.
P15, T55 and print-gallery service selection passed 3/3 (190 deselected,
17.47s); the focused Rust recipe test passed 1/1 (242 filtered), the workspace
file passed 23/23, the production frontend build passed with the existing OCCT
externalization and chunk-size warnings, Rust formatting passed, and Python
compileall passed. Existing `artifacts/`, `.pytest-tmp/`, and pytest basetemp
directories were preserved and not staged. The earlier GitHub `create_blob`
denial was not retried.

## Stage B X10 sampled STEP bore checks — 2026-12-29

The X10 STEP path now uses the shared Manifold sectioner to check a unique
circular bore at five interior Z planes and confirm an opening near both ends.
It reports an approximate diameter, sampled minimum wall, diameter spread,
and axis shift. If the detected bore differs from the requested size beyond
0.15 mm or 0.5% of target (whichever is greater), the job fails rather than
publishing a spacer with the wrong declared fit. A cube fixture has no detected
bore and remains explicitly unchecked; ambiguous/multiple/non-circular bore
sections also remain unverified. The locked `sg1-c5-214.stp` fixture measured
20.957 mm for the 20.96 mm target with 0.018 mm section spread and about
9.45 mm sampled minimum wall. This is a tessellation estimate, not analytic CAD
measurement or physical fit evidence.

Validation: X10 service selection passed 4/4 (188 deselected, 15.97s), covering
SVG compatibility, cancellation, no-bore reporting, the circular-bore STEP
fixture, STL/3MF output and mismatch rejection. The focused workspace test
passed 1/1 (22 skipped); `npm run build` passed with existing OCCT
externalization and large-chunk warnings. The focused service/test/build checks
ran after the five-section change. Implementation commit `a1bbba6` is protected
by `refs/codex/recovery-stageb-x10-step-bore`. The section contour and
bidirectional wall-distance work are capped to 512 points per contour in the
follow-up safety commit `10f34a8`.

## Stage B X10 bounded STEP profile input — 2026-12-29

X10 now accepts an optional STEP/STP artifact through the local service when
Node.js and the existing locked `occt-import-js==0.0.23` package are available.
Tauri hashes and uploads only the selected file and stores that source digest in
the job provenance. The child process is limited to a 64 MiB source, 120
seconds, 512 MiB Node heap and 250,000 output triangles. The service requires a
closed oriented solid, scales radial dimensions to the requested outer width
and its Z axis to requested height, and returns STL or 3MF. The source bore must
already lie along Z. STEP and SVG profiles cannot be combined with one another
or with a flange. The user interface reports the engine capability and says
plainly that STEP bore diameter and radial wall are not measured from
triangulation.

Validation: `studio-service/.venv/Scripts/python.exe -m pytest
tests/test_service.py -k 'spacer_profile or spacer_cancellation' -q
--basetemp=.pytest-x10-step-profile-validate` passed 4/4 (187 deselected,
18.14s). This includes actual conversion of the locked STEP fixture using the
local Node/OCCT adapter and closed output in STL/3MF. The focused native recipe
test passed 1/1 (242 filtered); `npm test -- --run
src/StudioWorkspace.test.tsx` passed 23/23; `npm run build` passed with existing
OCCT externalization and chunk-size warnings; Cargo formatting and `git diff
--check` passed. This is synthetic fixture coverage, not a real user part,
verified bore measurement, slicer acceptance or physical fit.

Source implementation commit `77191e1` (`feat(studio): import bounded STEP
profiles for X10`) is protected by
`refs/codex/recovery-stageb-x10-step-profile`. The catalog, engine map and B12
completion row now record the limits and remaining acceptance. Existing user
artifacts and pytest directories remain preserved and unstaged. Both commits were
pushed after fetching the branch and confirming the remote was an ancestor;
the branch is synchronized at `44a837a`. A credential-marker scan of the
outgoing files found no matches. Draft PR #1 was updated to this head;
Windows validation and Dependency audit are in progress.


## Stage B P21 bounded theme descriptions and wall motifs — 2026-12-29

P21 now offers scale, wave and rivet wall relief in addition to the prior
brick, rune, panel and chevron motifs. A description up to 160 characters can
select exactly one recognized motif family through a local bounded vocabulary;
conflicting, blank, unsupported and overlong prompts reject. Geometry stays
inside the wall thickness/edge/height limits and reports the selected motif
and original trimmed description. This is deterministic local processing and
does not call an AI provider. P21 remains partial because unrestricted
prompt-to-sculpted geometry and slicer/physical acceptance remain open.

Validation: `studio-service/tests/test_service.py -k dice_tray` passed 5/5,
including all seven detailed themes at minimum dimensions, prompt selection,
prompt provenance, closed geometry, and STL/3MF output. The focused native
recipe test passed 1/1 (242 filtered); the focused workspace file passed
23/23; the production build passed with existing OCCT externalization and
chunk-size warnings; Cargo fmt and diff checks passed. The first focused run
exposed an ambiguous `armor` synonym; it was removed from both service and
native vocabularies before the passing rerun.

Outgoing tracked inventory: `studio-service/meshory/print_primitives.py`,
`studio-service/meshory/print_gallery.py`,
`studio-service/tests/test_service.py`, `src/StudioWorkspace.tsx`,
`src/StudioWorkspace.test.tsx`, `src-tauri/src/studio.rs`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/MESH-PROCESSING-ENGINES.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/TEMPLATE-CATALOG.md`, and this review.
The tested source increment is committed as
`7a8075d39512e6263df6cd24c734f4526e877fee` and protected by
`refs/codex/recovery-stageb-p21-theme-prompts`. It is one commit ahead of the
last confirmed remote and PR head `83b75ec`; publication review is pending.
Untracked artifact and pytest directories remain untouched.

## Stage B X09 multiline licensed-font plaques — 2026-12-29

X09 trophy plaques now accept up to four centered lines in the selected
licensed font. The shared overlay applies the same glyph checks and multiline
layout as P21, X03, X04 and T28, and the fit report records line count, font
identifier and license for raised or recessed lettering. The UI and typed
Tauri recipe use the same 99-character/four-line limit. The template remains
automated-validation complete; strength, slicer and physical acceptance remain
separate open gates.

Outgoing tracked inventory: `studio-service/meshory/font_masks.py`,
`studio-service/meshory/trophy.py`, `studio-service/tests/test_trophy.py`,
`src-tauri/src/studio.rs`, `src/StudioWorkspace.tsx`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/MESH-PROCESSING-ENGINES.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/TEMPLATE-CATALOG.md`,
`docs/PROGRESS.md`, and this review. Focused trophy service tests passed 5/5
in 15.90s, including raised/recessed two-line STL and service 3MF output plus
blank-line, five-line and overlong rejection. The native licensed-font recipe
test passed 1 with 242 filtered; the workspace test file passed 23/23; the
frontend build passed with existing OCCT externalization and chunk-size
warnings; Cargo fmt check and `git diff --check` passed. The complete Studio
suite remains recorded at 299/299 from the P21 multiline-label checkpoint.
No font assets or dependencies were added.

This change is commit `83b75ec948df7532f9a7bb186d84c08a24b47701`, protected by
`refs/codex/recovery-stageb-x09-multiline-plaque`, published to the authorized
development branch, and reflected in open draft PR #1. It follows synchronized
checkpoint `4a9b2e6`. No production release or merge was made.

## Stage B P21 multiline licensed-font labels — 2026-12-29

P21's optional raised and recessed tray label now accepts up to four centered
lines through the shared bundled-font mask. The same selected font, glyph
validation, line bounds and line-count/font/license provenance used by X03,
X04 and T28 apply to P21. Tauri typed recipe validation and the print UI expose
the same four-line limit. Existing blank-line, five-line and per-line length
rejections remain enforced. P21 stays partially implemented because
prompt-driven sculpted exterior themes and representative slicer/physical
acceptance remain open.

Outgoing tracked source/register inventory: `studio-service/meshory/print_primitives.py`,
`studio-service/meshory/text_overlay.py`, `studio-service/tests/test_service.py`,
`studio-service/tests/test_multicolor_sign.py`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/MESH-PROCESSING-ENGINES.md`, `docs/TEMPLATE-CATALOG.md`, and
`docs/STAGE-B-COMPLETION.md`. The checkpoint also updates `docs/PROGRESS.md`
and this review. Untracked `artifacts/`, `.pytest-tmp/`, and all pre-existing
pytest output directories remain unstaged and untouched.

Validation passed: the full service test directory passed 299/299 in 467.80s
with `studio-service\.venv\Scripts\python.exe -m pytest -q
studio-service/tests --basetemp studio-service/.pytest-all-modules-multiline`;
focused P21 cases passed 4/4; full Vitest passed 174/174; the frontend build
passed with existing OCCT externalization and large-chunk warnings; the
focused Rust licensed-font/P21 recipe test passed 1 with 242 filtered; Cargo
format check, Python compileall and `git diff --check` passed. Hosted Studio
service CI for previously published head `6591444` exposed one stale X04
schema assertion (`maxLength == 24` rather than the new multiline maximum 99);
the assertion is updated and the complete local service suite passes. The
other four hosted checks on that head passed. No real inference, slicer or
physical acceptance is claimed.

The source increment was committed as `6820a2c` and is protected by
`refs/codex/recovery-stageb-p21-multiline-labels`. Its published base
`6591444e63479678da1b5cf8b05d9a8f4ef69ebe` remains protected by
`refs/codex/recovery-stageb-multiline-fonts`. A fresh `git ls-remote` attempt
failed because github.com could not be resolved; cached origin remains at
6591444, so live remote sync must be confirmed before publication. The prior
`create_blob` denial was not retried. No user data or generated artifacts were
staged.

## Stage B X10 SVG profile guidance — 2026-12-29

The X10 spacer editor now accurately describes the existing SVG profile
contract: one closed outer contour and one to four circular bores, matching
the nominal bore plus diametral clearance, with at least 0.8 mm radial wall.
It also explains that SVG profiles cannot be combined with the optional flange
and that the profile is scaled to the selected width. The template remains
partially implemented; STEP input and physical fit remain open.

Outgoing tracked inventory: `src/StudioWorkspace.tsx`,
`src/StudioWorkspace.test.tsx`, `docs/PROGRESS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/TEMPLATE-CATALOG.md`, and this review.
Automated validation passed: `npm test -- --run src/StudioWorkspace.test.tsx`
reported 23/23; `npm run build` passed with existing OCCT browser
externalization and large-chunk warnings; `git diff --check` passed. The
existing four-bore service regression remains covered by the full local
Studio suite at the preceding P21 checkpoint (299/299).

The X10 workspace change was committed as `84474cf` and is protected by
`refs/codex/recovery-stageb-x10-svg-guidance`; it follows P21 source checkpoint
`6820a2c`, protected by `refs/codex/recovery-stageb-p21-multiline-labels`.
The most recent confirmed remote is still `6591444`; a fresh remote query
failed because github.com could not be resolved. Untracked user artifacts and
pytest output remain unstaged. No publication or PR update is claimed for
these local changes.

## Stage B P21 bounded chevron wall relief — 2026-12-29

P21 now offers a bounded chevron-carving exterior theme alongside plain,
brick, rune and inset-panel walls. The two angled cutter legs use the shared
Manifold geometry, and rotated extents are checked against wall, edge and
vertical clearances before subtraction. The theme feature count is included
in the fit report. Its supported dimension range, STL/3MF pipeline and native
recipe validation remain aligned. P21 is still partial because arbitrary
prompt-driven sculpted themes and slicer/physical acceptance remain open.

Outgoing tracked inventory: `studio-service/meshory/print_primitives.py`,
`studio-service/tests/test_service.py`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/MESH-PROCESSING-ENGINES.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/TEMPLATE-CATALOG.md`, `docs/PROGRESS.md`, and this review. The focused
service selection `python -m pytest -q studio-service/tests/test_service.py
-k dice_tray` passed 4/4 in 21.35s, covering both output formats and minimum
dimensions. The focused Tauri recipe test passed 1 with 242 filtered, the
workspace test file passed 23/23, `npm run build` passed with existing OCCT
externalization and chunk-size warnings, and Cargo formatting plus
`git diff --check` passed. The complete Studio suite remains recorded at
299/299 for the immediately preceding P21 multiline-font increment; the
current change has focused geometry and export coverage.

This increment follows `84474cf` (X10 profile guidance) and `6820a2c` (P21
multiline labels), protected by `refs/codex/recovery-stageb-x10-svg-guidance`
and `refs/codex/recovery-stageb-p21-multiline-labels`. The most recent
confirmed remote at the implementation review was `6591444`. A credential and
private-key marker scan over the outgoing diff returned no matches; the
inventory contained only the tracked implementation, tests and documentation
listed above. User `artifacts/`, `.pytest-tmp/` and pytest output directories
were excluded. Commits `6820a2c`, `84474cf` and `23ab5d4` were pushed by normal
fast-forward from `6591444` to `23ab5d4`; local and cached remote refs now
match. Draft PR #1 was updated and remains open, draft and unmerged at
`23ab5d4`. Hosted JavaScript and frontend checks passed; backend, Studio service
and Rust checks were still running at the last check inspection.

## Stage B T54 mirrored hand stamp — 2026-12-28

T54 now builds a horizontally mirrored stamp impression from bounded SVG or
raster line art, fuses the raised contours to a rectangular head and centered
handle, and reports the mirror axis, face footprint, relief and total height.
SVG and raster jobs produce closed STL/3MF with one fused component. Plaque and
stamp requests reject island bridges in the UI, Tauri bridge and service
schemas so an optional bridge cannot add unintended raised relief. Source
artwork remains unchanged. T54's automated validation is complete; slicer,
physical impression and print-fit acceptance remain open. The X12 relative
unit and restricted CSS-class implementation already present in the branch
was revalidated during this increment.

Outgoing tracked files: `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `src/StudioWorkspace.test.tsx`,
`studio-service/meshory/api.py`, `studio-service/meshory/print_gallery.py`,
`studio-service/meshory/queue.py`, `studio-service/meshory/svg_extrude.py`,
`studio-service/tests/test_service.py`, `docs/AI-STUDIO-ARCHITECTURE.md`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/MESH-PROCESSING-ENGINES.md`, and
`docs/STAGE-B-COMPLETION.md`. The committed file inventory contained no
private-key or GitHub-token patterns. Untracked `artifacts/` and
`.pytest-tmp/` were not staged or modified.

Validation passed: full Studio service suite `262 passed in 511.69s` before
the final bridge guard; after that guard, SVG/raster stamp cases passed `2/2`,
the plaque service regression passed `1/1`, and recovered X12 relative-unit/
CSS-class cases passed `3/3`. Full Vitest passed `164/164`; `npm run build`
passed with existing OCCT browser externalization and large-chunk warnings;
`npm run check:ipc` passed with 178 registered commands, 151 literal frontend
commands, 213 literal payloads, 26 typed-helper payloads and no unresolved
dynamic calls. Full Cargo validation passed `229 passed; 8 ignored`, plus the
event-bus integration test. `npm run cargo:fmt` and `git diff --check` passed.
Cargo target usage was `11.02 GiB` before and after, below the `15 GiB`
cleanup-review threshold; no cleanup was run.

Source commit `ffd7249` (`feat(studio): add mirrored T54 hand stamps`) is
protected by `refs/codex/recovery-stageb-t54-stamp`. A fresh fetch found no
remote-only commits; the three reviewed implementation/checkpoint commits
were pushed fast-forward from `6511440` to `8bad14a`. A separately reviewed
sync-status checkpoint was then pushed fast-forward to `90b8a08`. Draft PR #1
body was updated and remains open/draft/unmerged at head `90b8a08`. Hosted
Windows validation run `52418462327` and Dependency audit run `52418462316`
are in progress for this head. The previously denied GitHub `create_blob`
action was not retried.

## Stage B T54 bounded contour editor — 2026-12-28

T54 now has a bounded local-worker SVG preview that returns parser-derived
contour points, nesting depths and parents. The UI selects a contour or point,
applies bounded coordinate edits, and serializes a polygon-only derived SVG
copy for revalidation through the restricted parser. Source SVG files remain
unchanged. T54 remains partial: stamp composition and slicer/physical
acceptance are open.

Outgoing tracked-file inventory: `src-tauri/src/lib.rs`,
`src-tauri/src/studio.rs`, `src/StudioWorkspace.tsx`,
`src/StudioWorkspace.test.tsx`, `studio-service/meshory/api.py`,
`studio-service/meshory/svg_extrude.py`,
`studio-service/tests/test_service.py`, `docs/AI-STUDIO-ARCHITECTURE.md`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/MESH-PROCESSING-ENGINES.md`, and
`docs/STAGE-B-COMPLETION.md`. User-owned untracked `artifacts/` was not staged
or changed. A targeted credential/private-key scan on these tracked files
returned no matches.

Validation passed: full Studio service suite `260 passed in 498.83s` using
`studio-service\.venv\Scripts\python.exe -m pytest -q --basetemp
C:\Source\GitHub\Model-Vault\.pytest-tmp`; the task-created temp directory
was removed after the process exited. Full Vitest passed `162/162`; `npm run
build` passed with existing OCCT browser externalization and large-chunk
warnings; `npm run check:ipc` passed (178 registered commands, 151 literal
frontend commands, 213 literal payloads, 26 typed-helper payloads, no
unresolved dynamic calls). Full Cargo validation passed 227 Rust unit tests
and one event-bus integration test; 8 environment/benchmark-gated tests were
ignored. `npm run cargo:fmt` and `git diff --check` passed.

Cargo artifact usage was `11.02 GiB` both before and after validation. The
largest `debug/build` outputs were `modelvault` `2.90 GiB`, `windows` `0.48
GiB`, and `windows-sys` `0.27 GiB`; use remains below the `15 GiB` cleanup
review threshold, so no cleanup was run. The outgoing source commit is
`03361a4` (`feat(studio): add T54 contour editing`) and is protected by
`refs/codex/recovery-stageb-t54-contour-editor`. A fresh fetch confirmed remote
checkpoint `6047615` and found no remote-only commits. The three reviewed
commits were pushed as a fast-forward from `6047615` to `eeefb38`; local and
remote branches are synchronized. Draft PR #1 was updated and remains
open/draft/unmerged. Windows validation run `52411956906` and Dependency audit
run `52411956920` are in progress for head `eeefb38`.

## Stage B T54 raised line-art plaque — 2026-12-28

T54 now has a third composition for SVG and raster-derived line art: a raised
plaque with a fused rectangular backing and fixed 2 mm border. The base is
bounded to 0.8–5 mm and relief to 0.2–5 mm. Disconnected contours fuse to the
backing as one component. STL/3MF results report footprint, base and relief
thickness, border and total height. The UI exposes these settings and reports
the geometry without implying slicer or physical acceptance.

Outgoing source inventory: `studio-service/meshory/api.py`,
`studio-service/meshory/print_gallery.py`, `studio-service/meshory/queue.py`,
`studio-service/meshory/svg_extrude.py`,
`studio-service/tests/test_service.py`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `src/StudioWorkspace.test.tsx`,
`docs/AI-STUDIO-ARCHITECTURE.md`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/MESH-PROCESSING-ENGINES.md`, and `docs/STAGE-B-COMPLETION.md`.
User-owned untracked `artifacts/` was not staged or changed.

Validation passed: full Studio service suite 259/259 in 393.12 seconds using
`--basetemp C:\Source\GitHub\Model-Vault\.pytest-tmp`; the earlier default
sandbox temp path triggered Windows `WinError 3` during an atomic artifact
move, and the affected inpaint test passed 1/1 with the shorter path. Full
Vitest passed 161/161. `npm run build` passed with existing OCCT browser
externalization and large-chunk warnings. `npm run check:ipc` passed (177
registered commands, 212 literal payloads, 26 typed-helper payloads, no
unresolved dynamic calls). Full Cargo validation passed 226 Rust unit tests
and one event-bus integration test; 8 environment/benchmark-gated tests were
ignored. `cargo fmt --all -- --check` passed. Cargo target usage was 11.01 GiB
before validation, above the 10 GiB target but below the 15 GiB cleanup review
threshold. Routine Cargo validation used reduced debug symbols and disabled
incremental compilation; no cleanup was run.

Source commit `84afebe` (`feat(studio): add raised line-art plaques`) is
protected by `refs/codex/recovery-stageb-t54-plaque`, now at `856cd52`. A fresh
fetch found no remote-only commits. The outgoing implementation inventory had
zero credential-pattern matches and excluded user-owned `artifacts/`. The
feature and progress commits were pushed as a fast-forward from `e75c4b3` to
`00db578`, then the sync record was pushed from `00db578` to `856cd52`; the
local and remote branches are synchronized. Draft PR #1 was updated and remains
open/draft/unmerged. Windows validation run `52407299163` and Dependency audit
run `52407299129` are in progress for head `856cd52`. Slicer and physical
plaque acceptance remain open.

## Stage B T54 fused keychain composition — 2026-12-28

T54 now supports a fused keychain loop for connected SVG line art and
raster-derived line art. The shared Manifold cross-section engine adds a
5 mm clear hole and a ring/connector at least 3 mm wide, or wider when the
requested line-art minimum is larger. STL and 3MF jobs report the hole, wall,
connector and final bounds. SVG/raster request validation and the Tauri bridge
carry the composition choice; stencil remains the default. Plaque/stamp
variants, interactive path cleanup, slicer validation and physical acceptance
remain open.

Outgoing files: `studio-service/meshory/svg_extrude.py`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
`studio-service/meshory/print_gallery.py`,
`studio-service/tests/test_service.py`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `src/StudioWorkspace.test.tsx`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/AI-STUDIO-ARCHITECTURE.md`, and `docs/MESH-PROCESSING-ENGINES.md`.
User-owned untracked `artifacts/` is excluded.

Validation passed: focused T54 service cases 4/4 in 12.52 seconds, recovered
X12 CSS/class cases 2/2 in 3.84 seconds, full Vitest 159/159, focused workspace
Vitest 7/7, `npm run build` (existing OCCT browser externalization and large
chunk warnings), `npm run check:ipc` (176 commands, 211 literal payloads, 26
typed-helper payloads, no unresolved dynamic calls), Cargo validation (224
unit tests and one event-bus harness test; 8 ignored), `cargo fmt --all --
--check`, and `git diff --check`. Cargo target usage measured 11.19 GiB before
and 11.01 GiB after validation; no cleanup was run. No slicer, printer or
physical keychain acceptance is claimed.

Source commit `bff98d4` (`feat(studio): add fused line-art keychains`) and
checkpoint `1a25af3` are protected by
`refs/codex/recovery-stageb-t54-keychain`. A fresh fetch found no remote-only
commits; the two commits were reviewed and pushed as a fast-forward from
`376ff02` to `1a25af3`. The outgoing file inventory excluded user-owned
`artifacts/`; a credential-pattern scan found no matches. Draft PR #1's body
was updated and remains open/draft/unmerged. No hosted workflow runs have been
returned for head `1a25af3` yet. The previous denied `create_blob` action was
not retried.

## Stage B T54 editable SVG source — 2026-12-28

The T54 UI now loads a selected SVG through a native bounded file-read command
and presents its UTF-8 markup in an editable source panel. Submitted text is
limited by UTF-8 byte count, sent to the existing authenticated artifact/job
path as the exact displayed copy, and parsed by the same restricted SVG engine
as X12/T54 source files. A failed editor read clears the current selection;
the app never writes editor changes to the selected file. The visual UI does
not yet provide point dragging, contour selection or geometry repair.

Outgoing files: `src-tauri/src/lib.rs`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `src/StudioWorkspace.test.tsx`,
`studio-service/meshory/print_gallery.py`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/AI-STUDIO-ARCHITECTURE.md`, and
`docs/MESH-PROCESSING-ENGINES.md`. User-owned untracked `artifacts/` is
excluded.

Validation passed: Studio workspace Vitest 8/8, full Vitest 160/160,
`npm run build` (existing OCCT browser externalization and large-chunk
warnings), IPC check (177 registered commands, 212 literal payloads, 26
typed-helper payloads, no unresolved dynamic calls), and all 16 `studio::tests`
including UTF-8/size rejection and reading without source mutation.
`cargo fmt --all -- --check` and `git diff --check` passed. No visual editing,
slicer or physical acceptance is claimed.

Implementation commit `0e18fc9` (`feat(studio): add editable line-art SVG
source`) and checkpoint `3ae2807` are protected by
`refs/codex/recovery-stageb-t54-svg-editor`. A fresh fetch found no remote-only
commits; the two commits were reviewed and pushed as a fast-forward from
`f7be99c` to `3ae2807`. The outgoing inventory listed only the files above; a
credential-pattern scan found no matches and user-owned `artifacts/` stayed
excluded. Draft PR #1 was updated and remains open/draft/unmerged. GitHub has
not returned workflow runs for head `3ae2807`. The prior denied `create_blob`
action was not retried.

## Stage B E14 multilingual fonts and X11 native recipe bridge — 2026-12-28

The shared licensed font engine now accepts bounded Basic Latin, Latin
U+00C0–U+017F, Greek U+0370–U+03FF/U+1F00–U+1FFF, and Cyrillic
U+0400–U+052F/U+2DE0–U+2DFF/U+A640–U+A69F text. Every explicit font selection
is checked against the actual glyph map; missing glyphs fail before rendering
or enqueue, without fallback. Service geometry tests exercise multilingual
X01, X03 and X04 output, T28 masks, and a Greek X09 trophy inscription. The
Tauri image and print payloads preserve the selected font for X01/X02/X03/X04/
X05/X09/T28.

The native Tauri print enum also accepts X11 Gridfinity parameters from the
existing UI. Its defaults and validation mirror the service's bounds for grid
cells, height units, mating clearance, compartment counts, walls and floor.
The trophy recipe now accepts the UI's reduced payload and restores the same
parametric defaults as the service. Serialization tests cover multilingual
font selection, trophy defaults, a multi-cell Gridfinity recipe, service
defaults and rejected out-of-range inputs. No physical baseplate fit is
claimed.

Outgoing source and tests: `studio-service/meshory/font_masks.py`,
`studio-service/meshory/nameplate.py`, `studio-service/meshory/trophy.py`,
`studio-service/tests/test_service.py`, `studio-service/tests/test_trophy.py`,
`src-tauri/src/studio.rs`, and `src/StudioWorkspace.tsx`. Catalog, requirements,
font licensing, completion evidence and progress updates are in
`docs/FONT-CATALOG.md`, `docs/TEMPLATE-CATALOG.md`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`, and
`docs/PROGRESS.md`. User-owned untracked `artifacts/` remains excluded.

Validation passed: full Studio service suite 253/253 in 429.97 seconds;
`cargo test --lib` 224 passed, 0 failed, 8 ignored in 111.14 seconds, including
the UI-shaped trophy payload/default test;
`cargo fmt -- --check`; `npm test -- --run` 156/156; `npm run build` (existing
OCCT browser externalization and large-chunk warnings); `npm run check:ipc`
(176 commands, 211 literal payloads, zero unresolved dynamic calls); and
`npm run test:cad`. Earlier hosted Windows validation run `52377396604` and
Dependency audit run `52377396638` passed on the X14 source checkpoint; the
new increment has not yet run in hosted CI. No external font provider, AI
inference, slicer or physical acceptance is claimed.

Commit `020bbd4a75a9e770e4ad85987a11efc6003c61d1`
(`feat(studio): add multilingual fonts and gridfinity bridge`) is protected by
`refs/codex/recovery-stageb-font-unicode-x11`. A fresh fetch confirmed remote
head `00b24d7a3724ba43ef0c89dd20ed49b7e20f72c1` was an ancestor with no
remote-only commits. Public-safe review included only the listed source, tests
and docs; the normal fast-forward push published `020bbd4`. Draft PR #1 was
updated at source commit `020bbd4`; follow-up progress/sync checkpoint
`ffed4f3ca72373127fee259f43708c87660dcfcb` keeps the latest branch state
documented. The PR remains open/draft/unmerged. Hosted Windows validation run
`52383743739` and Dependency audit run `52383743667` passed. No
production release or `main` merge is authorized.

## Stage B X10 SVG profile input — 2026-12-28

The X10 spacer now accepts an optional bounded SVG cross-section with exactly
one enclosing contour and one near-circular through-bore. The requested profile
width scales the outline; bore diameter must match nominal bore plus diametral
clearance within the configured tolerance, and the nearest wall must remain at
least 0.8 mm. The generated closed STL reports measured bounds, bore and wall
dimensions and the SVG digest. The same STL can be packaged as millimeter 3MF.
SVG profile plus flange is rejected; legacy cylindrical and flanged recipes
retain their defaults. The native command checks regular-file status, extension
and size before uploading. The backend validates the geometry before queueing.
STEP input and physical fit remain open.

Outgoing source and tests: `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `studio-service/meshory/api.py`,
`studio-service/meshory/print_primitives.py`,
`studio-service/meshory/queue.py`, new `studio-service/meshory/svg_spacer.py`,
and `studio-service/tests/test_service.py`. Register updates are in
`docs/TEMPLATE-CATALOG.md`, `docs/AI-STUDIO-REQUIREMENTS.md` and
`docs/STAGE-B-COMPLETION.md`; this checkpoint and live status are recorded in
`docs/PROGRESS.md`. User-owned untracked `artifacts/` is excluded.

Validation passed: full Studio suite 251/251 in 356.54 seconds using
`--basetemp studio-service/.venv/.pytest-x10-full`; focused X10 spacer/profile
tests 5/5 (136 deselected); Vitest 156/156; `npm run build`; `cargo fmt
--check`; and the targeted Rust spacer recipe test 1/1. The first full service
run with pytest's default temp base had seven artifact publication failures at
Windows `os.replace`; the source temporary remained present and a target path
was 267 characters, exceeding this process's path limit. The same seven tests
plus the X10 cases passed 9/9 with a shorter base, followed by the clean full
suite. This is an invocation-path limitation and did not require application
changes. Optional engine execution, real AI inference, slicer use and physical
fit are not claimed.

Commit `fac8a3b` (`feat(studio): add SVG profile spacers`) is protected by
`refs/codex/recovery-stageb-x10-svg-profile`. Fetch confirmed remote head
`237372a6d4ce2d9ff2f3df64b24194966b8cc5c4` was an ancestor, with no
remote-only commits. The reviewed public-safe range was pushed normally to
`c57872737905d6b96d21b9f2427145905110ab7b`; draft PR #1 remains open and in
draft state at that head. Windows validation run `52364301606` and Dependency
audit run `52364301642` are in progress. The earlier denied `create_blob`
action was not retried.

## Stage B E04/E14 checked Latin font coverage — 2026-12-28

The shared licensed-font renderer now accepts Basic Latin plus precomposed
alphabetic Latin-1 and Latin Extended-A characters, validates each selected
font's actual glyph coverage, and reports a missing code point before rendering
or job enqueue. It does not substitute fonts. The service schemas for X01, X02,
X03, X04, X05, X09 and T28 use the shared check. X03 and X09 now have accented
Latin generation coverage; the UI identifies the IBM Plex Sans choice for
available Latin accents.

The outgoing source and test files are `studio-service/meshory/font_masks.py`,
`image_tools.py`, `multicolor_sign.py`, `nameplate.py`,
`print_primitives.py`, `trophy.py`, `tests/test_service.py`,
`tests/test_trophy.py`, and `src/StudioWorkspace.tsx`. Font catalog, template,
requirements and completion evidence is in `docs/FONT-CATALOG.md`,
`docs/TEMPLATE-CATALOG.md`, `docs/AI-STUDIO-REQUIREMENTS.md` and
`docs/STAGE-B-COMPLETION.md`. The untracked user-owned `artifacts/` directory
is excluded. Only the five exact pytest basetemp directories created during
this increment were removed after confirming no Python or pytest process was
active; Cargo output and protected artifacts were not cleaned.

Focused font/API regressions passed 3/3; the service API module passed 138/138
in 314.32 seconds; the full Studio test directory passed 247/247 in 346.40
seconds, including the recovered X12 CSS and relative-unit cases and accented
X09 plaque geometry. `npm test -- --run` passed 156/156. `npm run build` passed
with existing OCCT browser externalization and large-chunk warnings. Real font
provider use, GPU inference, slicer acceptance and physical print acceptance
are not involved in these tests.

Hosted Windows validation run `52343964621` passed frontend, Studio service and
backend jobs at the prior source checkpoint. Hosted dependency audit run
`52343964566` passed JavaScript and Rust jobs after the zbus patch. After a
fresh fetch confirmed `e2ee85a` was the remote head and an ancestor of the
local branch, the normal fast-forward push published this increment as
`b49905c00e48726c42e347b41a330cf10765ae9f`. Draft PR #1 was refreshed to that
head. Current Windows validation run `52349293052` and Dependency audit run
`52349293086` are pending; their conclusions will be recorded after completion.

## Stage B X14 phone-stand fit dimensions — 2026-12-28

The phone-stand template accepts optional declared device width and thickness,
checks per-side clearances against the stand width and slot, and reports a
dimension-only compatibility result. The result does not claim physical
stability. Changed files in commit `d5cdb0a` are `src-tauri/src/studio.rs`,
`studio-service/meshory/phone_stand.py`,
`studio-service/meshory/print_primitives.py`,
`studio-service/tests/test_service.py`, `docs/STAGE-B-COMPLETION.md` and
`docs/PROGRESS.md`. The untracked user-owned `artifacts/` directory is
excluded; no user models, catalog data, credentials, private paths or
generated artifacts are included in the commit.

The focused service tests passed 2/2 and the Rust bridge test passed 1/1 at
that checkpoint. The later full Studio service suite passed 243/243 with the
X14 changes present. Slicer and physical stability acceptance remain open.
Commit `d5cdb0a` was included in the subsequent reviewed fast-forward push to
the development branch recorded below.

## Stage B X12 SVG CSS and relative units — 2026-12-28

The existing SVG parser now accepts bounded percentage shape lengths against
the `viewBox` or a deterministic standalone viewport, plus `em`, `ex` and
`rem` lengths. It accepts inline declarations and local simple class rules for
`fill` and `fill-rule`, including inheritance from groups. Duplicate
declarations, unknown classes, selectors outside the class subset, external
paint URLs, unsupported CSS properties and nonpositive viewports are rejected.
Unit-bearing path data and other unsupported SVG elements remain rejected.

Outgoing source/test files are `studio-service/meshory/svg_extrude.py` and
`studio-service/tests/test_service.py`; requirement, template, external
acceptance and progress evidence is in the related docs. The existing
untracked `artifacts/` directory is user-owned and excluded. The increment
contains no user models, catalog data, credentials, private paths, generated
artifacts or deployment information.

The focused SVG service suite passed 13/13 and the full Studio service suite
passed 243/243 in 354.93 seconds. The outgoing local history also contains the
previous X14 phone-stand commit. This X12 increment is committed at `a0bd78e`;
the progress checkpoint is `19f8a7d`. The prior `create_blob` denial was not
retried and is not covered by this review.

The outgoing range was reviewed and fetched before publication; the remote
was unchanged at `673022c`, with no remote-only commits. The non-force push
advanced `codex/meshory-development` to `e779604`. Draft PR #1 remains open
against `main`; its checkpoint body was refreshed with the new template counts
and validation evidence. At the post-push check query, Rust, Studio service,
frontend and JavaScript checks were in progress, with backend queued. Hosted
checks have not been claimed as passed.

## Stage B T22 segmentation manifest lineage

Edge-connected STL segmentation now includes the exact source SHA-256 and
source/output triangle totals in the deterministic ZIP manifest and job result.
The Processing Center reports that the segmentation is based on exact shared
edges and shows the source hash. A synthetic service regression checks the
source checksum, triangle reconciliation, per-part checksums/bounds and
triangle-record preservation. Semantic segmentation and other mesh formats
remain incomplete. Commit 3c390bb contains the service, UI, test and T22
progress/requirement updates; no user models, private paths, credentials or
generated artifacts were included. Windows validation #152 reached 150 passing
service tests and then hit the stale curve-rejection assertion documented
below; a fresh run is required to verify the source-hash test.

## Stage B E01 curved SVG path support — 2026-12-24

The shared SVG parser accepts absolute quadratic and cubic path segments and
elliptical arcs. Bézier curves flatten to eight line segments; arcs use at
most 22.5-degree angular segments. Contours remain bounded to 256 flattened
vertices; transforms remain unsupported. X12 Stencil and T27 SVG workflows
inherit this shared capability. Synthetic service regressions check closed
manifold curved extrusions, invalid arc flags and vertex-limit rejection. Outgoing files are
studio-service/meshory/svg_extrude.py, studio-service/tests/test_service.py,
and the related T27/E01/X12 requirement and completion evidence in the shared
architecture, template, and progress documents. No user models, credentials,
private paths, or generated artifacts are included.

Windows validations #151 and #152 both found the same obsolete negative test
that still rejected a valid cubic path; 150 other service tests passed in each
run. The local correction changes that fixture to an incomplete curve command.
Python 3.12 and uv remain unavailable locally, so corrected curve/arc cases
and vertex-limit behavior await Windows CI.

## Stage B T23 configurable compression level — 2026-12-24

Adds a user-selected ZIP DEFLATE level from 1 through 9 to the GLB batch job,
passing it through the typed Tauri request, service API and queue. The selected
level is retained in the result and package manifest, and level 10 is rejected.
This changes ZIP packaging effort only; it does not reduce mesh geometry.
Outgoing files are `src/StudioWorkspace.tsx`, `src-tauri/src/studio.rs`,
`studio-service/meshory/api.py`, `studio-service/meshory/glb_batch.py`,
`studio-service/meshory/queue.py`, the synthetic service test, and the T23
requirement/progress evidence. They contain no model-library data, credentials,
private paths or unrelated user information.

Vitest passed 152/152, production build passed, Cargo format and check passed,
and `npm run cargo:test` passed 217 Rust tests plus one MockRuntime test (8
ignored); IPC checks passed. The earlier T23 metrics change passed the Windows
Studio suite 149/149 at `397a5de`; the new level-selection regression awaits
Windows CI. Local Python 3.12 and uv are unavailable.

## Stage B T23 lossless GLB package metrics — 2026-12-24

The existing bounded GLB/ZIP job now exposes a validated DEFLATE level from 1
through 9 and reports actual per-member archive byte counts/ratios as well as
aggregate input bytes, ZIP output bytes, savings (which can be negative), and
archive ratio. Processing Center wording states this is lossless ZIP
packaging. It does not claim mesh geometry optimization. The regression covers
deterministic packaging, exact reopened GLB members, unchanged source, partial
failures, compression-level validation and byte metrics.
Outgoing source files are `studio-service/meshory/glb_batch.py`,
`studio-service/tests/test_service.py`, and `src/StudioWorkspace.tsx`, with
status updates in `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md`, and this review. No user
models, production catalog, credentials, personal data, private paths,
infrastructure details, or generated artifacts are included.

Vitest passed 152/152 after the UI edit. The focused service test has not yet
run: Python 3.12 and `uv` are not available in this Windows execution
environment. The prior full service result was 149/149 before this change.
Run `uv run --frozen pytest -q tests/test_service.py -k glb_batch_compression`
from `studio-service` once the supported Python environment is available.

## Stage B T23 opt-in lossless GLB JSON compaction — 2026-12-24

The GLB batch operation now has an opt-in JSON chunk compaction setting. It
validates GLB v2 input, rejects duplicate JSON keys and non-finite numeric
constants during compaction, minifies and four-byte pads the JSON chunk, and
copies every remaining chunk payload without changing its bytes. The output
records per-file source/output SHA-256, JSON bytes saved, and aggregate
compaction totals. The Processing Center makes the option explicit. This does
not optimize mesh geometry. A synthetic service regression checks parsed JSON
equivalence, binary chunk identity, output/source checksums and unchanged
uploaded input. Outgoing files are `src/StudioWorkspace.tsx`,
`src-tauri/src/studio.rs`, `studio-service/meshory/api.py`,
`studio-service/meshory/glb_batch.py`, `studio-service/meshory/queue.py`,
`studio-service/tests/test_service.py`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md`, and this review. No model
library content, credentials, personal data, private paths, infrastructure
details or generated artifacts are included.

Vitest passed 152/152, the production frontend build passed with existing
OCCT externalization and chunk-size warnings, IPC/CSP checks passed, Cargo
format/check/tests passed (217 unit tests and one MockRuntime test; 8 ignored),
and the service suite passed 153/153 in Windows validation #154. Dependency
audit #149 passed. Local Python 3.12/uv remain unavailable.

## Stage B X11 invariant Gridfinity body footprint — 2026-12-24

The X11 parametric bin previously used the adjustable foot-clearance value to
change body and lip dimensions too, which changed the documented inter-bin gap
outside the nominal setting. The body now remains 42 mm pitch minus the fixed
0.5 mm nominal gap per cell; the 0.1–0.5 mm per-side setting affects only the
mating-foot envelope. The report exposes body, mating-foot and overall
footprints separately, and the UI names the setting accordingly. Synthetic
regressions cover the full clearance range and non-nominal body/foot report.
No baseplate or physical fit is claimed. Changed files are `studio-service/
meshory/gridfinity.py`, `studio-service/tests/test_service.py`,
`src/StudioWorkspace.tsx`, `docs/TEMPLATE-CATALOG.md`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/EXTERNAL-ACCEPTANCE-CHECKLIST.md`, `docs/PROGRESS.md`, and this review.
All validation inputs are synthetic; no user models, private paths,
credentials, infrastructure details or generated artifacts are included.

The dimension rule was cross-checked against the [Gridfinity community
reference](https://gridfinity.xyz/specification/) and the [independent
dimension summary](https://kapycad.com/en/academy/standards/gridfinity), which
lists 42 mm pitch, a nominal 41.5 mm bin body, and a 0.5 mm adjacent-bin gap.
The focused service regressions await Windows validation because local Python
3.12/uv are unavailable. The current UI passed Vitest 152/152, the production
frontend build passed with existing OCCT externalization and chunk-size
warnings, and IPC/CSP checks passed. No Rust source changed in this increment.

## Stage B T28 shared font-to-geometry increment — 2026-12-24

Adds a shared bounded text mask and printable heightfield-relief engine. T28
accepts up to 24 restricted Latin letters/digits/punctuation, dimension and
relief bounds, and the bundled Pillow Aileron Regular subset; it reports the
font family and CC0 1.0 provenance. Existing X03 nameplates and X04 multicolor
signs reuse the shared text renderer. The Automation Studio printing UI exposes
the T28 output as STL or 3MF through the existing print pipeline. T28 remains
partial because curved vector glyph outlines and additional font families are
not part of this increment. Outgoing files are `src/StudioWorkspace.tsx`,
`studio-service/meshory/text_geometry.py`, `studio-service/meshory/nameplate.py`,
`studio-service/meshory/multicolor_sign.py`,
`studio-service/meshory/print_primitives.py`,
`studio-service/meshory/print_gallery.py`,
`studio-service/tests/test_service.py`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md`, and this review.

The font source and license were reviewed against Pillow's
[ImageFont documentation](https://pillow.readthedocs.io/en/stable/reference/ImageFont.html)
and the [Aileron font creator's page](https://dotcolon.net/fonts/aileron/).
Tests use synthetic text only; no model-library files, production catalog,
credentials, private infrastructure or unrelated environment information were
accessed. User-owned generated artifacts, installers and recovery refs are
excluded. The full Studio service suite passed 149/149, full frontend tests
passed 152/152, and the production build and Python compileall passed. Focused
T28/X03/X04 tests passed 3/3. Existing OCCT externalization and large-chunk
warnings remain.

## Stage B X11 bounded 3×3 Gridfinity increment — 2026-12-24

Gridfinity generation now accepts bounded footprints from 1×1 through 3×3
cells. The 3×3 synthetic API run reports a 125.5 mm square footprint at the
nominal 0.25 mm per-side clearance, reports 36 magnet-pocket centers, stays
under the output triangle limit and passes closed-manifold inspection. Existing
baseplate, slicer and physical fit acceptance remains open. Outgoing files are
`studio-service/meshory/gridfinity.py`, `studio-service/tests/test_service.py`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/TEMPLATE-CATALOG.md`, `docs/PROGRESS.md`, and this review.

Tests use synthetic dimensions and generated meshes only. No model-library
files, production catalog, credentials, private infrastructure or unrelated
environment information were accessed. User-owned generated artifacts,
installers and recovery refs are excluded. Focused service tests passed 2/2,
covering 3×3 generation and invalid dimensions. The full service suite passed
146/146 before this isolated X11 change; no claim is made that the full suite
was rerun after it. The exact prior create_blob denial was not retried.

## Stage B B6-T27 SVG-first workflow increment — 2026-12-23

This increment connects the existing bounded SVG parser and Boolean extrusion
engine to reusable mesh workflows. A first-node SVG workflow can be selected
and submitted in Automation Studio, followed by supported mesh analysis. Native
submission limits inputs to regular `.svg` files no larger than 256 KiB; the
service independently enforces the same size limit. The workflow retains the
source, stages and checksums its output, and rejects invalid operation order.
T27 remains partial because curved paths, broader export workflows and external
slicer acceptance are not implemented. Outgoing files are `AGENTS.md`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/PROGRESS.md`, `src-tauri/src/lib.rs`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `src/WorkflowEditor.tsx`,
`src/WorkflowEditor.test.ts`, `studio-service/meshory/api.py`,
`studio-service/meshory/queue.py`, `studio-service/meshory/workflows.py`,
`studio-service/tests/test_service.py`, and this review.

Tests use generated synthetic SVG and mesh data only. No model-library files,
production catalog, credentials, private infrastructure or unrelated
environment information were accessed. User-owned generated artifacts,
installers and recovery refs are excluded. Full Studio service tests passed
146/146 with a workspace-local temporary base; full Vitest passed 152/152;
the production frontend build and Python compileall passed. Cargo check and
format checks passed. Existing OCCT externalization and large-chunk warnings
remain. The exact prior create_blob denial was not retried; publication, if
permitted, will use the regular reviewed fast-forward workflow.

## Stage B B6-T26 printable Boolean base workflow increment — 2026-12-23

This increment adds a workflow step that attaches a rectangular or circular
base to a closed binary STL through the shared Manifold Boolean engine. Base
footprint is derived from model XY bounds with a bounded per-side margin and
thickness; settings and reported dimensions use the source STL coordinate
units, since STL contains no unit metadata. Output carries a measured footprint,
volume and checksum, is manifold-validated by the shared engine, and never
overwrites the source. T26 remains partial pending circular-base validation,
broader formats and representative slicer/physical acceptance. Outgoing files
are new `studio-service/meshory/mesh_base.py`,
`studio-service/meshory/workflows.py`, `studio-service/meshory/queue.py`,
`studio-service/tests/test_service.py`, `src/WorkflowEditor.tsx`,
`src/WorkflowEditor.test.ts`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md`, and this review.

Tests use generated closed tetrahedron STL geometry only. No model-library
files, production catalog, credentials, private infrastructure or unrelated
environment information were accessed. Generated `artifacts/`, installers and
recovery refs are excluded. Public-safety review of the named diff found no
sensitive content. Full Studio service suite passed 84/84 using a disposable
workspace-local pytest temp base; the T26 test verifies base bounds, source
coordinate-unit report, manifold output and source preservation. Focused
WorkflowEditor Vitest passed 8/8; `npm run build` and Python compileall passed
with existing OCCT externalization and large-chunk warnings. No Rust source
changed, so Cargo was not rerun. The exact prior create_blob denial was not
retried; publication uses the normal reviewed fast-forward process.

## Stage B B6-T25 conservative STL repair workflow increment — 2026-12-23

This increment adds a durable workflow step that composes existing binary STL
engines: consistent/outward winding repair followed by bounded simple planar
hole filling. Results include reoriented-face, closed-component, added-triangle
and unresolved-hole counts. The generated mesh is separately checksummed and
importable; inputs are preserved. The visual editor can add the repair node and
connect downstream checks. T25 remains partial because broad topology repair,
other formats and representative slicer acceptance are outstanding. Outgoing
files are `studio-service/meshory/workflows.py`,
`studio-service/meshory/queue.py`, `studio-service/tests/test_service.py`,
`src/WorkflowEditor.tsx`, `src/WorkflowEditor.test.ts`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/PROGRESS.md`, and this review.

Tests use generated tetrahedron STL fixtures only. No model-library files,
production catalog, credentials, private infrastructure or unrelated
environment information were accessed. Generated `artifacts/`, installers and
recovery refs are excluded. Public-safety review of the named diff found no
sensitive content. Validation: full Studio service suite 83/83 passed with a
workspace-local pytest temp base; the focused T25 regression verifies an
inconsistently wound closed tetrahedron is repaired, a planar opening is capped,
the output passes manifold inspection and both sources remain unchanged.
Focused WorkflowEditor Vitest passed 7/7; `npm run build` and Python compileall
passed, with existing OCCT externalization and large-chunk warnings. No Rust
source changed, so Cargo was not rerun. The exact prior create_blob denial was
not retried; publication uses the normal reviewed fast-forward process.

## Stage B B5-T21 sequential LOD workflow increment — 2026-12-23

This increment reuses the bounded STL simplifier to generate two to eight
progressively lower-resolution STL artifacts from one source in a durable
workflow. Levels are processed sequentially, staged before publication, then
reported with per-level target, measured triangle count and SHA-256 checksum.
Queue reservation accounts for each bounded output. Cancellation or a failed
level removes staged output; the source stays unchanged. The visual workflow
editor exposes strictly descending target ceilings. T21 remains partial because
formats beyond binary STL, comparison/export packaging and external DCC/slicer
acceptance remain outstanding. Outgoing files are `studio-service/meshory/workflows.py`,
`studio-service/meshory/queue.py`, `studio-service/tests/test_service.py`,
`src/WorkflowEditor.tsx`, `src/WorkflowEditor.test.ts`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/PROGRESS.md`, and this review.

Tests use generated synthetic STL geometry only. No model-library files,
production catalog, credentials, private infrastructure or unrelated
environment information were accessed. `artifacts/` and installers are
excluded. Public-safety review of the named diff found no sensitive content.
Validation: full Studio service suite passed 82/82 with a disposable
workspace-local pytest temp base. T21 tests verify target validation,
decreasing actual triangle counts, persisted readable level artifacts, source
preservation and cleanup when cancelled before publication. Focused
WorkflowEditor Vitest passed 6/6; `npm run build` and Python compileall passed.
Frontend build retains existing OCCT externalization and large-chunk
warnings. No Rust source changed, so Cargo was not rerun. Previous Cargo target
measurement remains 11.15 GiB, below the 15 GiB cleanup-review trigger. The
exact prior create_blob denial was not retried; publication uses the normal
reviewed fast-forward process.

## Stage B B5-T20 batch remesh workflow increment — 2026-12-23

This increment integrates the existing bounded STL simplifier into the
durable workflow editor and batch queue. A workflow can simplify up to 32
binary STL inputs to a common bounded triangle ceiling and then run downstream
mesh steps. Each item retains its own result; malformed inputs fail
independently; original sources remain unchanged. A regression exposed and
fixed queue artifact reservation that previously omitted simplify outputs.
T20 remains partial: quad remesh, broader formats and external DCC validation
are not implemented. Outgoing files are `studio-service/meshory/workflows.py`,
`studio-service/meshory/queue.py`, `studio-service/tests/test_service.py`,
`src/WorkflowEditor.tsx`, `src/WorkflowEditor.test.ts`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/PROGRESS.md`, and this review.

Tests use generated synthetic binary STL data only. No model library,
production catalog, credentials, private infrastructure details or unrelated
environment information were accessed. The user-provided untracked
`artifacts/` directory and generated test output are excluded. Public-safety
review found no sensitive content in the named source/documentation diff.
Validation: focused batch-remesh service regression 1/1 passed (two success
items and one malformed item); the full Studio service suite passed 80/80 with
pytest's temporary base set to an isolated workspace-local directory. The
default Windows sandbox temp base produced two artifact-path failures, and the
generation protocol test passed when rerun with the local temp base. The full
Vitest suite passed 148/148 across 42 files, and `npm run build` passed with
existing OCCT externalization and
large-chunk warnings. Python compileall passed. No Rust source changed in this
increment, so Cargo was not rerun. The previous documented Cargo storage
measurement remains 11.15 GiB; the 15 GiB cleanup review trigger is not met.
The exact previous create_blob denial was not retried. Publication is limited
to the normal reviewed fast-forward workflow if permitted.

## Stage B B5-T24 binary PLY conversion increment — 2026-12-23

This increment adds a bounded binary STL-to-little-endian-PLY conversion and
a reverse conversion for the exact PLY schema it emits. Both are integrated
with the local Studio service, Tauri source lineage/import path and Model
Workshop controls. The round trip retains triangle coordinates and winding;
PLY contains per-face geometric normals and explicit vertex indices. Output
checksums and sizes are reported, and sources are preserved. Arbitrary PLY
schemas and a complete cross-format matrix are unsupported. Outgoing files are
`studio-service/meshory/mesh_convert.py`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
`studio-service/tests/test_service.py`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `src/Formats.test.ts`,
`docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md`, and this review.

Tests use generated binary STL fixtures only. No user model, catalog,
credential or network path was accessed. `artifacts/`, installers, recovery
bundles and local Cargo output are excluded. Public-safety review of this diff
found no credentials, personal information, private infrastructure,
production model data or unrelated environment details. Validation passed:
focused PLY service regressions 2/2, including round-trip record equality and
invalid-index handling; Vitest 147/147 including the Three.js binary PLY
preview test; frontend production build; Cargo format
and the focused operation allowlist test. The prior T48 increment
had 138/138 full Studio service tests and 217 Cargo unit tests plus the
MockRuntime test passing. `Invoke-CargoValidation.ps1 -Task fmt` reported
11.15 GiB total and performed no cleanup (review threshold: 15 GiB). The prior
create_blob denial was not retried; this increment will use only the regular
reviewed fast-forward workflow if permitted.

## Stage B T48 GLB batch increment — 2026-12-23

This increment adds a bounded local service operation and integrated UI path
for standalone GLB files and GLB-only ZIP archives. It validates GLB v2
structure, rejects unsafe names, duplicate names, excessive item/size/ratio
limits and unsupported formats, preserves valid GLB bytes, reports per-file
failures with sizes/checksums, supports cancellation, and produces
deterministic ZIP output. It does not optimize GLB geometry. Outgoing files are
`src-tauri/src/studio.rs`, `src/StudioWorkspace.tsx`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`, new
`studio-service/meshory/glb_batch.py`, `studio-service/tests/test_service.py`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/PROGRESS.md`, and this review.

Tests use generated in-memory GLB and ZIP fixtures. They do not read user
models, catalogs, credentials or network paths. `artifacts/`, installers,
recovery bundles and local Cargo outputs remain excluded. Public-safety review
of the named diff found no credentials, tokens, personal information, private
infrastructure, production model data or unrelated environment details.
Validation: workspace-local service suite 138/138; focused final T48 suite
4/4; Vitest 146/146; frontend build passed with existing OCCT/large-chunk
warnings; Cargo format check passed; locked offline Cargo tests passed 217 unit
tests plus one MockRuntime harness test (8 ignored); Clippy passed with eight
existing warnings. Cargo target measured 11.15 GiB, below its 15 GiB cleanup
review threshold; no generated output was cleaned. T48 remains partial because
GLB geometry optimization and external viewer acceptance remain outstanding.
The previous exact `create_blob` denial was not retried. Publish only this
reviewed increment through the normal fast-forward workflow if permitted.

## Provisional Stage A baseline review — 2026-12-23

The user approved closure of Stage A functional completion and authorized
Stage B to resume while external production acceptance remains open. The
protected baseline is commit `26e9dcee84b84681184d977c505b4601a525af21`,
version 1.2.0, with local ref
`codex/model-vault-stage-a-provisional-1.2.0`. This reviewed documentation-only
increment is based on that synchronized commit. Its outgoing files are
`AGENTS.md`, `docs/MASTER-ROADMAP.md`, `docs/PROGRESS.md`,
`docs/RELEASE-CHECKLIST.md`, `docs/STAGE-A-COMPLETION.md`, this file, and new
`docs/STAGE-A-BASELINE.md`.

Sensitive review found no credentials, access tokens, private infrastructure
addresses, personal information, model-library data, or unrelated environment
details. Local installer artifacts, Cargo outputs, recovery bundles, generated
`artifacts/`, and all dirty Studio source are excluded from this publication.
This does not mark installer-use, WebView2, network/reparse-point, low-space,
signing, provider, slicer, or other external checks as passed. Windows
validation #105 and Dependency audit #100 passed on source-equivalent commit
`6da8325`; no app/runtime source changed between that commit and the baseline.
The exact previous `create_blob` operation remains denied and will not be
retried; normal Git push uses the existing supported reviewed workflow.

## Stage B X13 increment review — 2026-12-23

The next reviewed increment adds the deterministic X13 multicolor-logo 3MF
workflow, its Tauri/React/service integration and fixture tests, and the finite
Stage B register covering B0–B16, all 60 named tool capabilities, all 77
reference templates and all 15 additional templates. The public-safe outgoing
files are `src-tauri/src/studio.rs`, `src/StudioWorkspace.tsx`,
`src/StudioWorkspace.test.tsx`, `studio-service/meshory/api.py`,
`studio-service/meshory/image_tools.py`, `studio-service/meshory/print_3mf.py`,
`studio-service/meshory/print_gallery.py`, new
`studio-service/meshory/multicolor_logo.py`,
`studio-service/tests/test_service.py`, new
`studio-service/tests/test_multicolor_logo.py`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/DEVELOPMENT-PREVIEW.md`, `docs/TEMPLATE-CATALOG.md`,
`docs/STAGE-B-COMPLETION.md`, and `docs/PROGRESS.md`.

The X13 test uses only a generated synthetic PNG and a visibly fake test token;
it reads no user image, model library or production catalog. Sensitive review
found no credentials, personal information, private infrastructure, user data
or unrelated environment information. The untracked generated `artifacts/`
tree (including local installers, Cargo output, pytest output and recovery
bundles) is excluded. Validation passed: Vitest 146/146; Python service tests
105/105 and compileall; Cargo 216 passed, eight optional/network diagnostics
ignored, plus one MockRuntime event test; frontend production build; Cargo
format, check and Clippy (six existing warnings). Focused X13 topology,
cancellation/authenticated endpoint and Rust validation tests also passed.
The previous exact `create_blob` denial remains respected; this regular Git
publication will use normal reviewed push and will not call that operation.

## Stage B X12 stencil increment review — 2026-12-23

This increment surfaces the existing bounded straight-line SVG extrusion as
the X12 Stencil gallery preset, selects 3MF output from that preset, and
documents the actual single-contour/concave-notch capability and limitations.
The outgoing source and test files are `src/StudioWorkspace.tsx`,
`src/StudioWorkspace.test.tsx`, `studio-service/meshory/api.py`,
`studio-service/meshory/print_gallery.py`, and
`studio-service/tests/test_service.py`; documentation files are
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/TEMPLATE-CATALOG.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/SYNC-REVIEW.md`, and
`docs/PROGRESS.md`. Service tests use synthetic SVG strings only. They do not
read user files, model libraries, or production catalogs. `artifacts/` remains
untracked and excluded.

Focused verification passed: the workspace Vitest file passed 3/3 tests;
three targeted Python service tests passed, covering gallery schemas, the X12
schema and closed/reproducible 3MF output. Python compileall passed, and the
frontend production build passed with existing OpenCascade externalization and
large-chunk warnings. A first test attempt exposed a fixture routed a concave
outline through the intentionally convex cookie-cutter endpoint; the fixture
was corrected to separately test a convex cookie-cutter and concave SVG
extrusion. This was a test-fixture correction, not a runtime defect. Outgoing
diff review found only project source, generated test fixtures and project
documentation, with no credentials, personal data, private infrastructure,
model-library data or unrelated environment information. The earlier exact
`create_blob` denial remains respected and is not retried.

## X12 hosted validation and live checkpoint refresh — 2026-12-23

The local and remote development branch were verified equal at
`55063605dcbb49d96847b2933a41c45247e45147`; draft PR #1 was updated with the
X12 feature and focused validation evidence. On that commit, hosted frontend
and studio-service jobs passed, as did the Rust and JavaScript dependency
audits. The Windows backend job was still in progress at the latest check and
had not advanced beyond its `New-Item ... dist` setup step, so no Windows
backend result is claimed.
This progress refresh corrects the earlier pre-commit X12 status in
`docs/PROGRESS.md`. It changes no application code and excludes generated
artifacts.

## Shared SVG extrusion and finite-classification increment — 2026-12-23

This increment adds bounded support for up to 16 disjoint closed SVG polygon
or straight-line path contours in the shared local extrusion engine. It rejects
intersecting, touching and nested contours, explicitly leaving holes and
automatic stencil bridges incomplete. The engine advances X12 and preserves
the existing one-contour P31 path; B6-T54 line-art remains a future consumer.
A catalog-only preset is not counted as a functional result.

Outgoing source/tests are `studio-service/meshory/svg_extrude.py`,
`studio-service/tests/test_service.py`, and `src/StudioWorkspace.tsx`.
Permanent instructions and registers are
`AGENTS.md`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/TEMPLATE-CATALOG.md`,
`docs/PROGRESS.md`, and this review. The register now gives each of the 92
templates a primary classification: 76 not started, 12 partial and 4 with
automated validation complete for their implemented workflows; zero are
externally accepted. It separately maps 12 shared engine families and their
consumers. The small finite-register rewrite preserves all 92 requirement IDs.

Verification passed: focused Vitest 3/3; five targeted Python service tests
passed, including disjoint two-contour STL-to-3MF closed-mesh validation,
nested-hole rejection, and P31/single-material-3MF regressions; Python
`compileall` passed; frontend production build passed with existing OCCT
externalization and large-chunk warnings. The initial frontend assertion was
removed after it targeted copy in a panel not rendered by that test; the
focused frontend tests then passed. This review uses synthetic SVG strings
only. It includes no credentials, user files, private paths, model-library data
or generated artifacts. The earlier exact `create_blob` denial is not retried.

## X11 Gridfinity foot profile increment — 2026-12-23

This increment adds the documented per-cell Gridfinity foot cross-section to
X11: 42 mm cell spacing, 35.6 mm bottom width, 37.2 mm intermediate width,
41.5 mm top width, and 0.8/1.8/2.15 mm profile bands totaling 4.75 mm. Overall
height remains in 7 mm units. The fit report records actual minimum base floor
depth and the requested floor value separately. STL and 3MF continue to be
supported. Stacking socket/lip, magnet/screw recesses, tolerance adjustment and
physical/baseplate acceptance remain open; the app does not claim physical fit.

The register and gallery description were updated for X11. Tests cover closed
edge incidence for each generated foot, foot profile dimensions, grid pitch,
footprint and total height, deterministic STL bytes, and an authenticated STL
to 3MF job. `compileall` passed and the focused Gridfinity/gallery service
selection passed 6/6.

A full service run using pytest's default sandbox temporary root reported 104
passed and 6 failed with `FileNotFoundError [WinError 3]` from
`ArtifactStore.publish_existing()` during unrelated fixture uploads. An
isolated affected test passed with a fresh temporary root inside the repository
workspace. The complete suite then passed **110/110 in 135.20 seconds** using
that same explicitly configured workspace temp root; all owned test files were
removed afterward. The failures were caused by the sandbox's default temp
location and did not require an application change. The outgoing files
are `studio-service/meshory/gridfinity.py`,
`studio-service/meshory/print_gallery.py`,
`studio-service/tests/test_service.py`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/TEMPLATE-CATALOG.md`, `docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md`,
and this review. They contain project code and sanitized dimensions only, no
credentials, user files, private paths, model data or generated artifacts.

## X11 configurable XY clearance increment — 2026-12-23

X11 now accepts a bounded 0.1–0.5 mm per-side XY clearance, defaulting to
0.25 mm to retain the nominal 42n − 0.5 mm footprint. The generated foot
profile and dimensions change reproducibly with the selected clearance, and
the fit report exposes the chosen value. Tests cover the alternate profile,
footprint and rejected out-of-range values. The default remains the documented
nominal profile. Stacking lip/socket, hardware recesses and external fit remain
open. This increment adds source/tests and sanitized register/status changes;
it contains no user data, private infrastructure information, credentials or
generated artifacts.

## X11 stacking lip and Studio controls — 2026-12-23

X11 now offers an optional closed rectangular stacking interface with the
documented 0.7 mm lower chamfer, 1.8 mm straight band and 1.9 mm upper chamfer
(4.4 mm total); its tip is truncated to a 0.6 mm flat in the generated mesh.
The Studio gallery preset opens the Gridfinity parameter controls, selects 3MF
and exposes the lip toggle, XY clearance, grid cells, compartments, wall and
floor values. The fit report separates the 7 mm height-unit envelope from the
optional added lip height. Hardware recesses and slicer/baseplate/physical
acceptance remain open; generated geometry is not represented as physically
verified.

Validation passed: focused X11 tests 6/6; Python `compileall`; the full
studio-service suite 111/111 in 188.19 seconds with a workspace-local pytest
temp root; full Vitest 146/146; and the frontend production build (with the
existing OCCT externalization and large-chunk warnings). Test temp files were
removed after the run. Outgoing files are `studio-service/meshory/gridfinity.py`,
`studio-service/meshory/print_gallery.py`, `studio-service/tests/test_service.py`,
`src/StudioWorkspace.tsx`, `src/StudioWorkspace.test.tsx`, and the Stage B
register, catalog, progress and this review. They contain sanitized project
code and public dimensions only, no user or production data, private paths,
credentials or generated artifacts.

## Previous synchronization checkpoint — 2026-12-21

The authorized destination is [kurtchief/Model-Vault](https://github.com/kurtchief/Model-Vault),
branch `codex/meshory-development`; draft PR #1 remains open and draft. Before
this increment, local and remote matched at `701e791b0427f491b65087fb84beeee86f20ee63`
with zero unpublished commits.

The reviewed outgoing increment contains only:

- `package.json`
- `package-lock.json`
- `docs/PROGRESS.md`
- `docs/SYNC-REVIEW.md`

It upgrades pinned test-only `jsdom` from 26.1.0 to 31.3.0 to remove the high
severity parse5 advisory reported by Dependency audit #98. Local Vitest (146
tests), production build, and `npm audit --audit-level=high` passed after the
update. The prior #98 JavaScript audit failed on vulnerable parse5; its Rust
audit passed. Windows validation #105 and Dependency audit #100 both passed on
corrected commit `6da8325`, including Node.js 22 tests. Sensitive review found
no credentials, personal or private infrastructure data, model-library data,
or unrelated changes. `git diff
--check` passed. Installer binaries, Cargo output, recovery data, generated
artifacts, and all dirty Studio files are excluded.

Regular development publication remains permitted through the normal
command-specific approval flow. The older `create_blob` Auto-review denial was
specific to that action; successful later pushes corroborate this, and that
denied action was not retried. Before this increment, the remote was refreshed,
the outgoing range was reviewed as fast-forward-only, and affected package
checks were run. The existing draft PR is updated after synchronization. Stage
B implementation remains paused until the Stage A baseline gate passes.

For each future publication, refresh remote state, review the complete outgoing
range and file contents, run affected tests, use the normal command-specific
approval flow, verify synchronization, update the draft PR, and review its
workflows. Do not retry the old `create_blob` action or include excluded local
data.

### Prior synchronization checkpoint (superseded)

The following historical review records the prior remote state at `829e155`.
It is retained to preserve the audit trail; its old unpublished-commit count
and inventory are superseded by the latest checkpoint above.

The local source range at that time included source-removal lifecycle, scan
recovery and retention, portable metadata and thumbnail support, AMF cache
invalidation, and OFF parsing safety. Stage B working-tree edits and generated
`artifacts/` were excluded. A separately reviewed documentation commit later
closed the range and was pushed as `2c0c80a`.

## A2 scheduled-retry source review

Source commit `ce8374a` changes five paths: the schema-30 migration, catalog
migration/backup version handling, scanner resume routing, scheduler recovery
selection and cleanup, and Rust migration/scheduler regressions. All test data
uses synthetic source names and paths. Review found no credentials, private
infrastructure, personal information, model-library content, or unrelated
environment details. The change does not include the local Studio work or
generated artifacts. Local validation passed 207 Rust unit tests (eight
optional diagnostics ignored), one MockRuntime event test, all-target Cargo
check, formatting, and Clippy with six existing warnings. At the time of this
checkpoint the Tauri no-bundle build had not been rerun for this schema
revision; the subsequent committed-source A4 build is recorded below.

## A2 scheduled-retry queue retention review

Local source commit `337dbf5` changes only `src-tauri/src/scanner.rs`. It
preserves older interrupted, partial or failed scheduled scan queues with
remaining work when a new scan prunes history, while retaining cleanup for
ordinary old queues. Its regression verifies both paths. The complete local
Rust suite passed 208 tests, with eight optional diagnostics ignored, plus one
MockRuntime event test; Cargo check and formatting passed, and Clippy passed
with six existing warnings. Sensitive-content review found no private data in
this source-only change. Its documentation checkpoint contains only public-safe
project progress, feature, audit, validation and sync-review files. It was
pushed in `fb8e67d`; `2a2819e` records the observed passing workflow results.

The A2 Unicode search, Cargo storage-management, filesystem sidecar-cache and
resumable scan increments were pushed by normal fast-forward Git operations.
The latest completed hosted workflows passed on `4a47429` (Windows validation
#92 and Dependency audit #87). The source commit `337dbf5` and documentation
commit `fb8e67d` were reviewed and pushed as a fast-forward. Windows validation
#93 and Dependency audit #88 also passed on `fb8e67d`. The outgoing
increment contains only
`src-tauri/src/scanner.rs` plus six public-safe project documents. No secrets,
private paths, model data or unrelated artifacts were found.

## A4 committed-source Windows no-bundle build

The committed source snapshot `2a2819e` passed
`npm.cmd run tauri -- build --no-bundle`. The clean build excluded uncommitted
local Studio edits, reused the existing Cargo target directory, and produced an
unsigned 24,799,744-byte executable with SHA-256
`89ED7FA22CEA366A4A6808CD4381063B635992B63DE5754D6BA2EFBF785D3723`. A
checksum-verified preview copy is under `artifacts/preview/` and is not part
of the outgoing Git change. The prior executable and a separately labeled
working-tree build remain preserved. No installer was generated; interactive
launch, clean install, upgrade, rollback, WebView2 and signing remain open.

## A2 bounded scan-history maintenance review

Source commit `829e155` adds transactional retention for scan activity outside
the newest 100 jobs. Active jobs and every job with persisted recovery work
remain untouched; eligible old terminal jobs have diagnostic rows removed
before their parent rows. The regression covers saved scheduled work, active history,
recent diagnostics and removal of an old terminal job. The complete outgoing
increment is `src-tauri/src/scanner.rs` and the related audit, roadmap,
feature, progress, release-checklist, validation and synchronization documents.
Review found no credentials, private infrastructure information, personal data,
model-library content, or generated build artifacts in the outgoing change.
The working-tree Studio edits and all of `artifacts/` are excluded.

## A2 source-removal lifecycle, artifact discovery, and storage guard follow-up

Commit `201aaf6` clears saved scan-work and automatic-resume rows for a source
in the same transaction that removes it. It retains job/error history,
indexed locations and original files; active scans block the operation. The
confirmation text states these effects. Vitest configuration now appends the
generated-artifacts exclusion to the standard default excludes. This prevents
the isolated validation source snapshot from being discovered as duplicate
test files. Validation passed 210 locked Rust tests (eight optional diagnostics
ignored) plus the MockRuntime event test, 144 Vitest tests / 41 files, frontend
build, IPC/CSP, STEP/IGES CAD smoke test, Cargo check, formatting and Clippy
(six existing warnings). Cargo usage stayed at 7.48 GiB. The outgoing source
paths are `src-tauri/src/lib.rs`, `src/main.tsx`, `vite.config.ts`, and
`scripts/Invoke-CargoValidation.ps1`, plus the related feature, audit, roadmap,
progress, release, sync and validation docs.
The cleanup wrapper also hashes every preview and baseline file and all
named installer packages under the approved artifact directory before a
threshold cleanup. It checks for active Cargo/Rust/Tauri and Windows compiler
processes before calling Cargo cleanup. Synthetic process guard cases and
PowerShell parsing passed; the actual cleanup path did not run because target
usage remains below threshold. Cargo metadata/manifest discovery
found one active target at 7.48 GiB, so this increment reclaimed no additional
space. The local Studio edits and generated `artifacts/` remain excluded. The
source change received a sensitive-pattern review with no matches.

Local recovery refs `codex/meshory-recovery-2026-12-17`,
`codex/meshory-recovery-b2-capabilities`, and
`codex/meshory-recovery-2026-12-17-deployment`, and
`codex/meshory-recovery-2026-12-17-resource-lanes`, and
`codex/meshory-recovery-2026-12-17-prepublish` preserve earlier and current
checkpoints. A verified local all-refs bundle is also kept outside tracked
source files under `artifacts/recovery/`.

## Previous denied operation and review scope

A previous Auto-review denied a GitHub `create_blob` operation for
`docs/IMPLEMENTATION-AUDIT.md`. The repository owner authorized publication of
reviewed project files and changed the permission mode to “Ask for approval.”
Fresh Git push requests have since been submitted through the normal
command-specific approval flow and explicitly permitted. A prior fetch and
ancestry check preceded the fast-forward push. This current increment still
requires its own reviewed push request. The earlier `create_blob` action was
not retried. Approval for a Git push does not clear the separate denial for
that content. The earlier denial had no reason code or content finding in the
available session record, so its trigger remains unknown.

The earlier full-history content review covered 210 outgoing paths, including
208 UTF-8 text files and two icon assets, plus 61,488 added lines across local
commits at the pre-merge source checkpoint. The three incoming remote commits were
separately reviewed and contain CI configuration, test fixtures, and project
documentation. No credential, private path, private
IP, private domain, personal email, private key, or approved test-share path
was found in the current outgoing tree. A synthetic test API token is formed
from the clear test label `synthetic-test-` plus deterministic filler to meet
the service's minimum test-token length. The historical commit range contains
an earlier constructed dummy token in
`studio-service/tests/test_multicolor_sign.py`. It was assembled from a test
label and repeated `x` characters and is not a credential. Existing history is
preserved. Local commit identities use the repository owner's GitHub noreply
address. The sanitized audit contains repository findings and no unrelated
library or infrastructure data. The denied operation's specific trigger
remains unknown because its reason was not supplied in the session.

The outgoing tree now contains 213 paths, including 211 UTF-8 text files and
two icon assets. The two additional paths are the X09 source module and its
synthetic test file.

The earlier X11 source review covers the four tracked files changed by commit
`1f5d7f3`. They contain a bounded Gridfinity-dimensioned organizer prototype,
its STL/3MF gallery integration, and synthetic service tests. The prototype
does not implement mating feet, a stacking socket, or hardware recesses and is
not baseplate-compatible. The earlier A2 source review covers four tracked
files changed by commit `dbaa380`. They add the pinned Unicode normalization
dependency and update shared search and folder-prefix behavior with synthetic
regressions. A targeted scan of the A2 source diff found no credentials,
private infrastructure addresses, personal data, private paths, or
model-library content. That increment was later published in the fast-forward
to `e8d5c31`.

The current X09 source review covers five changed paths from commit `8f914dd`.
They define the original bounded CPU trophy geometry, schema/gallery
integration, and synthetic topology, bounds, cancellation and API tests. The
model intentionally has no handles or engraving. A targeted scan of the X09
source and accompanying documentation diff found no credentials, private
infrastructure addresses, personal data, private paths, or model-library
content. The local test outputs, recovery bundle, virtual environment, and
other `artifacts/` content are excluded from staging and publication.

At the X09 review checkpoint, the synchronized branch head was
`022cb714ace8cb6517f34a924ac73dcaf6c19e0c`. The X09 source and documentation
were published by a normal fast-forward Git push and draft PR #1 was updated.
Windows validation #86 and Dependency audit #81 passed on that head. The later
Unicode search increment was also pushed and its current hosted checks passed.
Prior permitted Git pushes do not clear the separate earlier `create_blob`
denial.

## Public-safe scan

A fresh pattern scan covered all 208 outgoing UTF-8 text files and found no
matches for home-directory paths, private IPv4 addresses, email addresses,
private-key headers, likely credential assignments, or the approved test
share path. The outgoing tree contains two non-text assets. This scan does
not substitute for supported human review of the sanitized implementation
audit and complete outgoing range. Private test locations, credentials,
personal information, unrelated environment details, and private local file
paths are excluded from repository documentation.

For the X11 increment, a separate scan of the source commit and pending
documentation diff found no drive paths, credential assignments, private IPv4
addresses, private-key headers, or email addresses. Manual review confirmed
that the fixture data is synthetic and contains no model-library content.

For the A2 increment, a separate scan of the source commit and documentation
diff found no drive paths, credential assignments, private IPv4 addresses,
private-key headers, or email addresses. Manual review confirmed the
regression fixtures are synthetic and the documentation contains no private
infrastructure or model-library details.

For the X09 increment, a separate scan of the source commit and documentation
diff found no drive paths, credential assignments, private IPv4 addresses,
private-key headers, or email addresses. Manual review confirmed the fixture
is synthetic and the documentation includes no private user or system data.

For the Unicode search increment, the outgoing pair changes nine tracked
files. The three source/configuration files add a pinned Rust dependency, the
shared text normalizer and synthetic tests. Six documentation files update the
progress checkpoint, feature inventory, audit, roadmap, validation record and
synchronization review. The files contain no user library data or private
infrastructure paths. A fresh diff and pattern review found no configured
sensitive-pattern matches.

## Outgoing file inventory relative to main

- .github/workflows/dependency-review.yml
- .github/workflows/publish-candidate.yml
- .github/workflows/windows-validation.yml
- .gitignore
- AGENTS.md
- docs/AI-STUDIO-ARCHITECTURE.md
- docs/AI-STUDIO-REQUIREMENTS.md
- docs/DEVELOPMENT-HISTORY.md
- docs/DEVELOPMENT-PREVIEW.md
- docs/EXTERNAL-ACCEPTANCE-CHECKLIST.md
- docs/FEATURE-INVENTORY.md
- docs/IMPLEMENTATION-AUDIT.md
- docs/MASTER-ROADMAP.md
- docs/PREVIEW-GUIDE.md
- docs/PROGRESS.md
- docs/RELEASE-CHECKLIST.md
- docs/SYNC-REVIEW.md
- docs/TEMPLATE-CATALOG.md
- docs/advanced-duplicates.md
- docs/archive-cache.md
- docs/deployment.md
- docs/file-organization.md
- docs/meshory-linux-deployment.md
- docs/model-sidecars.md
- docs/studio-api.md
- docs/studio-mcp.md
- docs/studio-service.md
- docs/validation-plan.md
- package-lock.json
- package.json
- scripts/Build-Preview.ps1
- scripts/Build-Windows.ps1
- scripts/New-Icon.ps1
- scripts/Studio-Service.ps1
- scripts/benchmark_archive_hash.py
- scripts/benchmark_catalog.mjs
- scripts/benchmark_catalog.py
- scripts/check-cad-engine.cjs
- scripts/check-ipc-arguments.mjs
- scripts/check-ipc.mjs
- scripts/meshory-systemd.sh
- scripts/studio-service.sh
- scripts/test_benchmark_archive_hash.py
- src-tauri/Cargo.lock
- src-tauri/Cargo.toml
- src-tauri/build.rs
- src-tauri/capabilities/main.json
- src-tauri/icons/icon.ico
- src-tauri/icons/source.png
- src-tauri/migrations/022_geometry_content_hash.sql
- src-tauri/migrations/023_archive_content_hash.sql
- src-tauri/migrations/024_copy_journal.sql
- src-tauri/migrations/025_studio_provenance.sql
- src-tauri/migrations/026_scheduled_scan_retries.sql
- src-tauri/migrations/027_thumbnail_revisions.sql
- src-tauri/migrations/028_copy_undo_recovery.sql
- src-tauri/src/archive_catalog.rs
- src-tauri/src/archive_duplicates.rs
- src-tauri/src/archives.rs
- src-tauri/src/auto_backup.rs
- src-tauri/src/background.rs
- src-tauri/src/cache.rs
- src-tauri/src/duplicate_review.rs
- src-tauri/src/duplicates.rs
- src-tauri/src/file_operations.rs
- src-tauri/src/file_operations/copy.rs
- src-tauri/src/file_safety.rs
- src-tauri/src/geometry_analysis.rs
- src-tauri/src/lib.rs
- src-tauri/src/local_ai.rs
- src-tauri/src/main.rs
- src-tauri/src/model_sets.rs
- src-tauri/src/monitor.rs
- src-tauri/src/organization.rs
- src-tauri/src/portability.rs
- src-tauri/src/power.rs
- src-tauri/src/preview.rs
- src-tauri/src/print_details.rs
- src-tauri/src/printing.rs
- src-tauri/src/relocation.rs
- src-tauri/src/scanner.rs
- src-tauri/src/scheduler.rs
- src-tauri/src/studio.rs
- src-tauri/src/thumbnail_jobs.rs
- src-tauri/src/updates.rs
- src-tauri/tauri.preview.conf.json
- src-tauri/tests/common-controls-v6.manifest
- src-tauri/tests/event_bus_harness.rs
- src/Advanced.tsx
- src/AiConsent.test.ts
- src/AiConsent.ts
- src/AmfGeometry.test.ts
- src/AmfGeometry.ts
- src/AmfLoader.test.ts
- src/ArchiveCompanions.test.ts
- src/ArchiveCompanions.ts
- src/ArchiveDuplicateReview.test.tsx
- src/ArchiveDuplicateReview.tsx
- src/ArchiveFormat.test.ts
- src/ArchivePreview.test.tsx
- src/ArchivePreview.tsx
- src/ArchivePreviewModel.test.ts
- src/ArchivePreviewModel.ts
- src/BackgroundActivity.test.tsx
- src/BackgroundActivity.tsx
- src/BackgroundObjDeferral.test.tsx
- src/BackgroundThumbnails.tsx
- src/BatchText.test.tsx
- src/BatchText.tsx
- src/DuplicateHashProgress.test.tsx
- src/DuplicateHashProgress.tsx
- src/Duplicates.tsx
- src/FbxResources.test.ts
- src/FbxResources.ts
- src/FileOrganizationPlanner.tsx
- src/FilesystemObjThumbnail.test.ts
- src/Formats.ts
- src/GeometryAnalysis.worker.ts
- src/GeometryAnalysisClient.test.ts
- src/GeometryAnalysisClient.ts
- src/GeometryDuplicates.tsx
- src/GeometryFingerprint.test.ts
- src/GeometryFingerprint.ts
- src/GeometrySourceHash.test.ts
- src/GeometrySourceHash.ts
- src/GltfLoader.test.ts
- src/GltfResources.test.ts
- src/GltfResources.ts
- src/Library.tsx
- src/ObjMaterials.test.ts
- src/ObjMaterials.ts
- src/ObjWorker.test.ts
- src/Organization.tsx
- src/Power.tsx
- src/Preview.tsx
- src/PrintDetails.tsx
- src/Printing.tsx
- src/RelocationReview.tsx
- src/Safe3mf.ts
- src/SafeAmf.test.ts
- src/SafeAmf.ts
- src/SemanticIndexProgress.test.tsx
- src/SemanticIndexProgress.tsx
- src/StudioLineage.tsx
- src/StudioWorkspace.test.tsx
- src/StudioWorkspace.tsx
- src/ThreeMfGeometry.test.ts
- src/ThreeMfGeometry.ts
- src/ThreeMfLoader.test.ts
- src/ThreeMfMetadata.test.ts
- src/Thumbnail.worker.ts
- src/ThumbnailCacheKey.test.ts
- src/ThumbnailCacheKey.ts
- src/ThumbnailDescription.test.ts
- src/ThumbnailDescription.ts
- src/ThumbnailGeometry.test.ts
- src/ThumbnailGeometry.ts
- src/ThumbnailRender.worker.ts
- src/ThumbnailRenderPolicy.test.ts
- src/ThumbnailRenderPolicy.ts
- src/ThumbnailStaleResult.test.tsx
- src/WorkflowEditor.test.ts
- src/WorkflowEditor.tsx
- src/main.tsx
- studio-engines/rembg/pyproject.toml
- studio-engines/rembg/uv.lock
- studio-service/deploy/systemd/meshory-studio.service
- studio-service/meshory/__init__.py
- studio-service/meshory/api.py
- studio-service/meshory/artifact_store.py
- studio-service/meshory/background_removal.py
- studio-service/meshory/comfy_image.py
- studio-service/meshory/cookie_cutter.py
- studio-service/meshory/decorative_insert.py
- studio-service/meshory/generation.py
- studio-service/meshory/gridfinity.py
- studio-service/meshory/image_tools.py
- studio-service/meshory/layered_relief.py
- studio-service/meshory/maintenance.py
- studio-service/meshory/mcp_bridge.py
- studio-service/meshory/mesh.py
- studio-service/meshory/mesh_edit.py
- studio-service/meshory/models.py
- studio-service/meshory/multicolor_sign.py
- studio-service/meshory/nameplate.py
- studio-service/meshory/phone_stand.py
- studio-service/meshory/print_3mf.py
- studio-service/meshory/print_checks.py
- studio-service/meshory/print_gallery.py
- studio-service/meshory/print_primitives.py
- studio-service/meshory/queue.py
- studio-service/meshory/rembg_runner.py
- studio-service/meshory/segmentation.py
- studio-service/meshory/svg_extrude.py
- studio-service/meshory/textures.py
- studio-service/meshory/trophy.py
- studio-service/meshory/triposr_runner.py
- studio-service/meshory/workflows.py
- studio-service/pyproject.toml
- studio-service/tests/test_artifact_store.py
- studio-service/tests/test_comfy_image.py
- studio-service/tests/test_maintenance.py
- studio-service/tests/test_mcp_bridge.py
- studio-service/tests/test_model_registry.py
- studio-service/tests/test_multicolor_sign.py
- studio-service/tests/test_queue_history.py
- studio-service/tests/test_queue_resources.py
- studio-service/tests/test_layered_relief.py
- studio-service/tests/test_service.py
- studio-service/tests/test_systemd_deployment.py
- studio-service/tests/test_trophy.py
- studio-service/uv.lock
- vite.config.ts

## Cargo storage-management increment, 2026-12-18

The commits `b68263c5fcfcffb2e93d01c2dc72e4bbfe6b20f6` and
`60dcc23b4344632956187d3f0f601ff2bce8f604` record the storage policy,
validation wrapper and threshold-safety follow-up. Both are synchronized to
the authorized development branch. Windows validation #88 and Dependency
audit #83 passed. Formatting wrapper invocations passed; a forced low-threshold
check preserved protected release output and skipped cleanup. The active Cargo
target measured 4.62 GiB, below the 10 GiB target at the last recorded scan.

## A2 sidecar-cache increment review, 2026-12-18

The reviewed commit `a920ab9bcc6b65a1e8db599906179ff0a0e45c8c` and status
checkpoint `15327c35a22304e989e70fb6ef4b6f80e3312371` are synchronized on the
authorized branch. The source commit was based on head
`60dcc23b4344632956187d3f0f601ff2bce8f604`. Its Stage A source, tests and
documentation paths are `src-tauri/src/cache.rs`,
`src/FilesystemObjThumbnail.test.ts`, `src/Formats.ts`,
`src/ModelContentFingerprint.test.ts`, `src/ModelContentFingerprint.ts`,
`src/Preview.tsx`, `src/ThumbnailCacheKey.test.ts`,
`src/ThumbnailCacheKey.ts`, `src/ThumbnailRenderPolicy.test.ts`,
`src/ThumbnailRenderPolicy.ts`, `docs/FEATURE-INVENTORY.md`,
`docs/IMPLEMENTATION-AUDIT.md`, `docs/PROGRESS.md`,
`docs/validation-plan.md`, and `docs/SYNC-REVIEW.md`.

These changes hash exact primary and companion bytes for persisted filesystem
preview cache identity and validate the active location revision before cache
writes. The outgoing diff was reviewed for credentials, access tokens,
personal information, private paths, private network addresses,
model-library data and unrelated environment information; none was found.
Generated outputs, recovery bundles and all uncommitted Stage B files are
excluded. Publication used the authorized normal fast-forward Git workflow;
the denied `create_blob` operation was not used. GitHub confirms PR #1 at the
new head. Inspect Actions runs #89 and #84 before the next release gate.

## A2 durable scan-resume increment review, 2026-12-18

Local commit `ea632a0699153964cff9261e839c5d2f5275ca67` is a direct child of
the synchronized remote head `8a424e8714900f3156831edc6e7f8ac190d26a0e`.
The reviewed outgoing paths are:

- `src-tauri/migrations/029_resumable_scan_work.sql`
- `src-tauri/src/lib.rs`
- `src-tauri/src/portability.rs`
- `src-tauri/src/scanner.rs`
- `src/Library.tsx`
- `docs/FEATURE-INVENTORY.md`
- `docs/IMPLEMENTATION-AUDIT.md`
- `docs/MASTER-ROADMAP.md`
- `docs/validation-plan.md`

The increment adds a durable per-scan work queue, resume controls, bounded
queue writes, archive and geometry cache revalidation, and regression coverage.
The staged diff and commit history were reviewed. A targeted sensitive-pattern
scan found no credentials, access tokens, private paths, private network
addresses, personal information, proprietary model-library content, or
unrelated environment data. Synthetic archives and tests are generated at
runtime; no user model files or network-share paths are published. Preserved
dirty Studio files, virtual environment, build output, recovery bundles, and
`artifacts/` are excluded.

Publication has not yet been attempted for this commit. Use the authorized
normal Git fast-forward flow and supported command review, then update PR #1
and inspect the new Windows validation and dependency audit results. Do not use
the separately denied `create_blob` operation.

## Current local A2 portable relationship increment

The reviewed Stage A paths for the current local increment are
`src-tauri/src/portability.rs`, `src/Advanced.tsx`, and the related roadmap,
audit, feature inventory, progress, sync review and validation documentation. The change
serializes companion basenames/labels and version target paths/labels. The
import path accepts no filesystem path for companions, copies no model or
sidecar bytes, and applies relationship changes transactionally only after
catalog resolution. Test records use synthetic temporary database paths; the
approved network test share and user library are not read. A targeted source
review found no credentials, tokens, personal data, private infrastructure
addresses or proprietary library data. Pending Stage B files, generated
artifacts and recovery/build outputs are excluded. The complete locked Rust
suite passes 213 tests plus one MockRuntime event test (8 opt-in diagnostics
ignored), with the focused portable suite at 8/8.

This local review does not clear the earlier denied publication operation.
There is no supported approval control available in this session, so the
increment remains local and must not be pushed through another API or route.

## Current local A2 scan-crash recovery regression

`src-tauri/src/scanner.rs` adds a test-only post-commit hold point and a child
process regression. The parent kills the child after durable scan work is
written, verifies production startup recovery, then resumes the synthetic
catalog. No user files or network shares are read. The full locked Rust suite
passed 214 tests, eight opt-in diagnostics were ignored, and the MockRuntime
event test passed. This local change remains subject to the same uncleared
publication denial; do not attempt synchronization through another route.

## Current local A2 portable-thumbnail increment

The Stage A paths are `src-tauri/src/portability.rs`, `src/Advanced.tsx`, and
the portable metadata sections of the roadmap, feature inventory, audit,
progress, validation plan and this review. PNG/JPEG bytes are limited to 4 MiB
per image and 24 MiB total and are validated before import writes. Tests use
synthetic signatures and bytes; no real user images, models or library were
read or published. The outgoing diff scan found no credentials, tokens,
personal information, private paths, infrastructure addresses or proprietary
library data. Pending Stage B files and generated artifacts remain excluded.
The focused portable suite passed 9/9, and the full locked Rust suite passed
215 tests plus one MockRuntime event test (eight opt-in diagnostics ignored).

This review does not clear the earlier denied GitHub publication. The local
commit must remain unpublished until the supported approval mechanism clears
that decision.

## Current local A2 portable import-preview follow-up

This increment changes only `src-tauri/src/portability.rs`, `src/Advanced.tsx`, and the project roadmap, feature inventory, implementation audit, progress, validation, and synchronization review documents. Import results contain counts derived from synthetic catalog records and generated test bytes. No user library, network share, credentials, private paths, model data, or generated artifacts are included. Pending Studio files remain excluded. The focused portable suite passed 9/9; the full offline Rust suite, Vitest, frontend build, Cargo check, formatting, and Clippy passed as recorded in `PROGRESS.md`.

This review is a content inventory only and does not clear the previous publication denial. The increment remains local and must not be synchronized through another route.

## Current local A2 AMF cache-invalidation fix

The implementation diff is limited to `src-tauri/src/scanner.rs` and the related public-safe progress, roadmap, feature inventory, audit, validation, and synchronization review documents. It adds AMF to the existing 64 MiB bounded geometry-content verification and resume policy, with synthetic regression fixtures only. No user models, network-share files, private paths, credentials, or generated artifacts are included. The complete locked Rust suite passed 216 tests, with eight opt-in diagnostics ignored, plus one MockRuntime event test; Cargo check, Clippy, and formatting passed. The earlier GitHub publication denial remains uncleared; this local review does not authorize synchronization.

## Current local A2 OFF parser follow-up

The increment changes `src/Formats.ts`, adds synthetic regression fixtures in `src/Formats.test.ts`, and updates the public-safe roadmap, feature inventory, audit, progress, validation, and synchronization review. It validates concave OFF triangulation and Float32 coordinate bounds; no library data, model files, private paths, credentials, generated build output, or Stage B files are included. Focused tests passed 2/2; the full Vitest suite passed 146 tests across 42 files; the production build passed with existing warnings. This review does not clear the previous GitHub publication denial, so the increment remains local.

## X11 Boolean assembly and X12 nested-contour increment — 2026-12-23

The reviewed implementation commit is `a135707` (based on the cached remote
head `5b138fb`). It updates the permanent continuous-execution rule, the
finite Stage B register/catalog/architecture/progress, the printing UI copy,
the X11 generator, the shared Boolean wrapper, the SVG extrusion engine, and
the pinned service dependency/lock. Added automated tests use only generated
tetrahedra and synthetic SVG/Gridfinity geometry. The outgoing increment
contains no credentials, tokens, user model/library data, private paths,
personal information, production settings, or infrastructure addresses.
`artifacts/` is untracked and excluded from the commit. `manifold3d==3.5.4`
uses a published Apache license and a hash-locked dependency; no external
model weights or assets are bundled.

Validation on this source: Python `compileall`; full studio-service suite
113/113; focused SVG/Gridfinity suite 10/10 and pocket-center test 1/1;
Vitest 146/146; production frontend build; `git diff --check`. The implementation
commit is one local commit ahead of the cached remote at review time. Fetch and
inspect for remote divergence before publishing. Historical sections above
record the denial state at their respective checkpoints; later regular pushes
were permitted, so the denial is not treated as a blanket ban. Do not retry
the denied `create_blob` action.

## X12 user-controlled stencil bridges — 2026-12-23

This increment adds an optional 0.6–10 mm bridge width to the authenticated
SVG extrusion request, carries it through the Tauri command and durable service
job, and adds a Printing Studio control. A bridge connects each depth-two
island to surrounding material; the service returns closed-manifold and
connected-component evidence. Synthetic nested-contour fixtures verify no
bridge (two components), a selected bridge width (one component), volume, and
out-of-range rejection. Changed files are `src/StudioWorkspace.tsx`,
`src-tauri/src/studio.rs`, `studio-service/meshory/api.py`,
`studio-service/meshory/queue.py`, `studio-service/meshory/svg_extrude.py`,
`studio-service/tests/test_service.py`, plus the public-safe Stage B register,
catalog, architecture, progress and synchronization review. No private paths,
user images/models, provider credentials, production data or generated files
are included; generated `artifacts/` remains untracked. Full Python (113/113),
frontend (146/146), Cargo (216 unit tests + 1 MockRuntime event test, 8 ignored),
frontend build, Python compileall and Rust formatting all passed. The full
Python and Rust wall times were 267.62 and 140.79 seconds respectively.

## E02 bounded raster-to-SVG increment

This local increment adds a bounded, deterministic raster contour engine and
connects it to the authenticated service queue, Tauri bridge, and Printing
Studio. It supports thresholding and component filtering for PNG/JPEG images,
downsamples large input to a 1024-pixel maximum edge, writes reviewable SVG,
reports nested holes, rejects diagonal/overly complex contours, and preserves
cancellation without publishing partial output. Direct raster-to-X12 STL/3MF
submission remains an explicit follow-up.

Changed project files: `studio-service/meshory/raster_vector.py`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
`studio-service/tests/test_raster_vector.py`,
`studio-service/tests/test_service.py`, `src-tauri/src/studio.rs`,
`src-tauri/src/lib.rs`, `src/StudioWorkspace.tsx`,
`docs/STAGE-B-COMPLETION.md`, `docs/TEMPLATE-CATALOG.md`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/AI-STUDIO-ARCHITECTURE.md`, and
`docs/PROGRESS.md`. No user model images, production databases, provider keys,
private paths, or generated preview files are included. Untracked generated
`artifacts/` is excluded.

Validation: Python compileall passed; the full studio-service suite passed
120/120 in 146.17 seconds using a short repository-local pytest temp root. A
run using the sandbox default deep temp root had seven unrelated Windows
artifact-path failures; the clean short-root rerun confirmed the environmental
path cause. The final focused raster/API suite passed 10/10 in 4.76 seconds.
Frontend tests passed 146/146 across 42 files; the frontend production build
passed with the existing OCCT externalization and large-chunk warnings. Rust
formatting passed and Cargo passed 216 unit tests plus one MockRuntime event
test, with eight opt-in tests ignored, in 141.75 seconds. `git diff --check`
passed. The next implementation task is one-step raster-to-X12 STL/3MF
processing and manifold regression coverage.

## Direct raster-to-X12 stencil increment

This local increment adds an authenticated `/v1/print/raster-stencil` job that
reuses the bounded raster tracer, nested SVG Boolean extrusion, optional island
bridges and existing STL/3MF packaging. A one-step Tauri command and Printing
Studio action expose raster, threshold, noise filter, simplification, width,
depth, bridge and output settings. Export/import lineage recognizes the raster
source. The intermediate SVG is cleaned and never retained as an artifact.

Changed project files: `studio-service/meshory/api.py`,
`studio-service/meshory/queue.py`, `studio-service/tests/test_service.py`,
`src-tauri/src/lib.rs`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `docs/STAGE-B-COMPLETION.md`,
`docs/TEMPLATE-CATALOG.md`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/AI-STUDIO-ARCHITECTURE.md`, `docs/PROGRESS.md`, and this review. Synthetic
tests verify ring/island contour counts, two separate solids without bridges,
one connected solid with a 2 mm bridge, STL and 3MF output, and preservation of
the original input. No user data or generated `artifacts/` are included.

Validation: `studio-service` compileall passed; focused raster, API and stencil
tests passed 11/11 in 12.98 seconds. Frontend Vitest passed 146/146 and the
production build passed with the existing OCCT externalization and large-chunk
warnings. `cargo fmt --check` passed; locked offline Cargo passed 216 unit tests
and one MockRuntime event test with eight opt-in tests ignored in 145.50
seconds. GitHub Windows validation and dependency audit passed for the previous
published head `52f999a`; CI for this local increment will run after publication.

## B5/E07 shared manifold validation increment

Bounded binary STL print inspection now passes a streamed triangle view through
the shared `manifold3d` backend. Reports include a Boolean manifold-valid flag,
component count and volume in the selected millimeter scale, alongside existing
exact edge/winding/dimension data. Open or inconsistently oriented STL input
still returns a diagnostic job result; this check does not mutate or repair the
source. The Processing Center displays these validation results.

Changed project files: `studio-service/meshory/print_checks.py`,
`studio-service/tests/test_service.py`, `src/StudioWorkspace.tsx`,
`docs/STAGE-B-COMPLETION.md`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/AI-STUDIO-ARCHITECTURE.md`, and `docs/PROGRESS.md`. Tests cover a valid
scaled closed tetrahedron, an open tetrahedron, and the existing triangular-hole
repair follow-up. No user meshes, databases, private paths or generated outputs
are included; `artifacts/` remains untracked.

Validation: focused service tests passed 3/3 in 9.16 seconds and Python
compileall passed. Frontend Vitest passed 146/146; the production build passed
with existing OCCT externalization and large-chunk warnings. The preceding full
Cargo suite remains 216 unit + 1 MockRuntime test (8 opt-in ignored); no Rust
source changed in this increment. Full studio-service validation will run at
the next integration boundary.

## B5/E07 bounded planar-hole repair increment

The existing binary STL repair operation now fills simple planar boundary loops
with ear-clipped triangles, capped at 256 boundary vertices. Nonplanar,
self-intersecting, malformed, oversized, or otherwise unsupported loops are
reported in `unfilled_holes`; no geometry is silently claimed repaired. The
Processing Center displays the unresolved-hole count. Synthetic cases cover a
quad opening, a concave six-edge opening, a nonplanar opening, manifold closure
and volume, and original artifact preservation.

Changed files: `studio-service/meshory/mesh_edit.py`,
`studio-service/tests/test_service.py`, `src/StudioWorkspace.tsx`,
`docs/STAGE-B-COMPLETION.md`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/PROGRESS.md`, and this review. The changes contain no user models,
production catalog/settings, credentials, private network details, personal
information, or generated build artifacts. `artifacts/` and local test temp
directories are excluded.

Validation: focused Python mesh-edit/print-topology tests passed 4/4 in 9.98
seconds on project Python 3.12.16; compileall passed. Vitest passed 146/146 and
the production frontend build passed with the existing OCCT externalization and
large-chunk warnings. Rust sources did not change. The latest prior Cargo run
passed 216 unit tests plus one MockRuntime test, with eight ignored. Run the
full studio-service suite at the next integration boundary. This commit is
reviewed as public-safe; fetch and inspect the remote branch before publishing.

## B5/E07 boundary regression follow-up

The repair contract now has direct tests for collinear boundary vertices,
self-intersecting planar loops and degenerate loops. An API-level synthetic
star-prism test confirms that a self-intersecting opening remains unfilled,
the job reports one unresolved hole and the uploaded source artifact is
unchanged. This increment changes only `studio-service/tests/test_service.py`
and the corresponding status/review documentation. No user data, credentials,
private infrastructure data or generated outputs are present.

Validation: focused triangulator and API tests passed 3/3 in 2.62 seconds on
Python 3.12.16. The prior focused mesh-edit/print-topology run passed 4/4;
frontend and build results are unchanged from the preceding increment. Run the
full service suite at the next integration boundary. `artifacts/` and pytest
temporary directories are excluded from publication.

## B5/E07 consistent triangle winding repair

The Studio mesh-edit API adds an explicit `orient_stl` operation. It propagates
face flips over shared manifold edges, rejects nonmanifold edges or
contradictory winding constraints, and uses scaled signed volume to orient
closed components outward. Open components are made consistently wound while
retaining the first face's direction. Processing Center reports adjusted face
and closed-component counts. Synthetic tests verify repair of an inconsistent
closed tetrahedron, positive signed volume, manifold validity, idempotency,
nonmanifold rejection and source preservation. The first test run exposed that the new
operation needed artifact publication registration; that queue path was fixed
before the passing regression run.

Changed source: `studio-service/meshory/mesh_edit.py`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
`studio-service/tests/test_service.py`, and `src/StudioWorkspace.tsx`, with
the Stage B register and progress updates. The source and synthetic test data
contain no user models, credentials, private infrastructure details or
generated files.

Validation: focused mesh-orientation and hole-repair tests passed 5/5 in 5.74
seconds on Python 3.12.16; Python compileall passed. Frontend tests passed
146/146 and the production build passed with the existing OCCT externalization
and large-chunk warnings. The full service suite passed 128/128 in 154.96
seconds immediately before adding the orientation operation. No Rust files
changed. `artifacts/` and test temp directories are excluded.

## B5 vertex-clustering displacement report

The existing bounded STL vertex-clustering decimator now reports each welded
vertex's distance to its output cluster centroid as maximum and RMS
displacement. Processing Center displays the values next to the job result so
users can compare geometry changes with the selected cell size. A synthetic
fixture verifies both values are positive for a reducing case and that maximum
displacement does not exceed the voxel diagonal. This is a local geometric
deviation measure, not a surface-distance or slicer-quality guarantee.

Changed source: `studio-service/meshory/mesh_edit.py`,
`studio-service/tests/test_service.py`, and `src/StudioWorkspace.tsx`, plus
the Stage B requirement/progress documents. No private data, user meshes,
credentials, paths or generated outputs are included.

Validation: focused clustering, winding, hole and topology tests passed 6/6
in 10.06 seconds on Python 3.12.16; compileall passed. Vitest and the frontend
build passed, with 146/146 Vitest tests. The full service suite passed
130/130 in 154.93 seconds with both winding repair and displacement reporting
present. No Rust files changed.
`artifacts/` and pytest temp output remain excluded.

## B5 lossless binary STL archive

The Studio service now validates a bounded binary STL and packages the original
bytes into a deterministic ZIP containing `model.stl` and a canonical manifest
with source checksum, byte count, triangle count and lossless flag. The
authenticated `compress_stl` operation streams input in bounded 1 MiB chunks,
supports cancellation before publication, and returns the archive checksum and
sizes. Processing Center exposes the action and reports archive details.

Changed files: `studio-service/meshory/mesh_archive.py`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
`studio-service/tests/test_service.py`, `src/StudioWorkspace.tsx`,
`src-tauri/src/studio.rs`,
`docs/STAGE-B-COMPLETION.md`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/PROGRESS.md`, and this review. The source and synthetic STL contain no
user data, credentials, private paths, infrastructure details or generated
artifacts.

Validation: the archive regression passed 1/1 in 3.40 seconds. It verifies
deterministic repeated output, ZIP integrity, exact extracted source bytes,
manifest checksum/count, source preservation, transform rejection and
cancellation without creating a partial destination. Python compileall passed.
Vitest passed 146/146 and the production frontend build passed with existing
OCCT externalization and large-chunk warnings. `cargo fmt --check` passed;
locked offline Cargo passed 217 unit tests and one MockRuntime test, with eight
ignored. The full service suite passed 131/131 in 154.01 seconds with archive
support and cancellation tests included.
Generated `artifacts/` and pytest temp output are excluded.

## B5 deterministic STL-to-OBJ conversion review — 2026-12-23

This increment adds a bounded, deterministic binary STL-to-Wavefront OBJ
conversion through the existing authenticated Studio job pipeline and
Processing Center. It validates the source STL, preserves triangle winding,
deduplicates identical coordinate tuples, writes geometric per-face normals,
records source SHA-256 and output counts, supports cancellation, and leaves the
source artifact unchanged. Tauri recognizes and validates OBJ exports and
retains source lineage for catalog import.

Outgoing files: `studio-service/meshory/mesh_convert.py`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
`studio-service/tests/test_service.py`, `src/StudioWorkspace.tsx`,
`src-tauri/src/studio.rs`, `docs/STAGE-B-COMPLETION.md`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/PROGRESS.md`, and this review. The
regression fixture is synthetic; no user models, credentials, personal data,
private infrastructure details, private paths, or generated build artifacts
are included. Untracked `artifacts/` and local pytest temporary directories are
excluded from publication.

Focused OBJ/archive tests passed 2/2 and Python compileall passed. Vitest passed
146/146; the production frontend build passed with existing OCCT externalization
and chunk-size warnings. Cargo formatting passed and locked offline Cargo
passed 217 unit tests plus one MockRuntime event test, with eight ignored. The full `studio-service/tests` suite passed 132/132 in 166.05 seconds on Python 3.12.16; the focused OBJ/archive file passed 2/2. This increment is ready for commit after the final diff review.

## B5-T49 bounded target-triangle simplification review — 2026-12-23

Processing Center adds a Smart Low Poly job for binary STL. It reuses the
bounded vertex-clustering decimator and performs at most 18 cell-size search
steps to find a nonempty result at or below the requested triangle ceiling.
The output remains a derived copy and reports source/output triangle counts,
removed triangles, and maximum/RMS vertex displacement. Silhouette error and
quad output are explicitly still missing; B5-T49 is classified partial.
Search candidates live in an automatically removed temporary directory under
the service's artifact workspace and are not published as intermediate outputs.

Outgoing files: `studio-service/meshory/mesh_edit.py`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
`studio-service/tests/test_service.py`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md`, and this review. The fixture
is generated synthetic geometry. It contains no user models, credentials,
personal data, private paths, private infrastructure details, or generated
build artifacts. The untracked `artifacts/` directory is excluded.

Validation: focused simplification and clustering tests passed 2/2; the full
workspace-local service suite passed 133/133 in 168.77 seconds. An initial full
run using the sandbox's process-default temp root reported six unrelated
missing temporary artifact paths; those six cases passed on isolated rerun with
a workspace-local temp root, and the complete suite passed with that same
root. Python compileall passed in the focused run. Vitest passed 146/146 and
the frontend production build passed with existing OCCT externalization and
large-chunk warnings. `cargo fmt --check` and locked offline Cargo passed 217
unit tests plus one MockRuntime event test, with eight ignored.

## X11 Gridfinity dimensional-report validation — 2026-12-23

The X11 fit report now distinguishes the documented nominal 6 mm diameter ×
2 mm thick magnet from the chosen 6.5 mm × 2.4 mm pocket, exposing the 0.5 mm
diameter and 0.4 mm depth allowances. Synthetic generation tests exercise
0.1, 0.25 and 0.5 mm per-side XY clearance and verify 42 mm grid/foot spacing,
41.8/41.5/41.0 mm mating-foot widths, 8 × 7 mm height reporting, closed edge
consistency and manifold validity. This is dimensional and automated geometry
evidence only; no slicer, baseplate or physical compatibility claim is made.
The public community reference is a work-in-progress and lists nominal 6 mm ×
2 mm magnets: https://gridfinity.xyz/specification/ .

Outgoing files: `studio-service/meshory/gridfinity.py`,
`studio-service/tests/test_service.py`, `docs/TEMPLATE-CATALOG.md`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/PROGRESS.md`, and this review. The fixtures are generated geometry only;
no user models, credentials, personal information, private infrastructure or
local paths are included. Untracked `artifacts/` remains excluded.

Validation: all eight Gridfinity-focused tests passed in 4.50 seconds on
Python 3.12.16, including STL/3MF packaging, dimensions, repeatability, cavity,
foot and stacking-lip manifold checks. Existing physical/baseplate/slicer
acceptance remains open.

## Stage B X11 optional M3 mounting bores — 2026-12-24

X11 now offers optional 3 mm diameter, 6 mm deep bores at the documented four
±13 mm positions per 42 mm cell. They are disabled by default and share the
magnet-pocket centers, so the user can choose screw mounting without changing
the standard body/foot dimensions. The fit report states exact centers,
diameter, depth and bore count; a synthetic regression validates a 2×1 layout
and closed manifold output. No external physical fastener acceptance is
claimed. The 3 mm/6 mm values are an implementation convention, not a dimension
shown on the work-in-progress community drawing. The service regression awaits
Windows CI; local frontend checks passed 152/152 with production build and
IPC/CSP checks. No private or user content is included.

## Stage B X11 baseplate socket dimensional report — 2026-12-24

The X11 fit report now exposes the corresponding nominal baseplate socket
profile (42 mm mouth, 37.7 mm middle, 36.3 mm bottom; 0.7, 1.8 and 2.15 mm
bands; 4.65 mm depth) and the nominal 0.25 mm per-side foot clearance. A
synthetic regression compares each foot/socket width pair and checks the
expected 0.35/0.25/0.25 mm per-side gaps. This is an automated dimensional
comparison only; there is no modeled baseplate, slicer acceptance or physical
fit claim. The values were checked against the [Gridfinity community
drawing](https://gridfinity.xyz/specification/) and [independent dimension
summary](https://kapycad.com/en/academy/standards/gridfinity). This regression
has not run because local Python 3.12/uv and permitted publication are
unavailable in the current usage window. No private or user content is
included.

## X10 flanged spacer and X15 failure cleanup — 2026-12-24

X10 can now generate a spacer with an optional manifold-fused annular flange.
Bounded parameter validation reports the bore, radial wall, flange diameter and
height, and total envelope. Synthetic service coverage confirms closed
consistent edges, positive volume and the expected 24×24×10 mm bounds; the base
spacer path remains covered. X15 now removes partial STL output on cancellation
or post-write validation failure. The full Studio suite passed 228/228 in
300.90 seconds using a unique repository-local pytest temporary directory;
Vitest passed 156/156 and the frontend build passed in 15.52 seconds.
Neither change establishes physical acceptance. Outgoing source is limited to
the print recipe/editor/gallery, X10 geometry branch, X15 cleanup, tests, and
sanitized template/progress records. Optional Blender STEP conversion remains
unavailable and is not represented as executed.

## Stage B T24 bounded OBJ import — 2026-12-24

The service now has an `obj_to_stl` queue operation for UTF-8 OBJ files with
bounded XYZ vertices and triangular faces. It supports positive and relative
vertex indices, hashes the source, writes deterministic STL, rejects malformed
or degenerate faces, and removes partial output after cancellation. A synthetic
workflow regression covers deterministic output, relative indices, malformed
indices, convex polygon validation and cancellation cleanup. The focused test
and full 96/96 service suite pass after the polygon extension. This source
increment remains local. No proprietary assets, credentials or private
infrastructure data are included.

### OBJ convex polygon support

OBJ faces can now contain up to 32 vertices. The converter fan-triangulates
only simple, planar, convex polygons and rejects concave, non-planar,
self-intersecting, degenerate or over-limit faces. A synthetic quad fixture
verifies deterministic two-triangle output; negative relative indices are
covered. The full 96/96 service suite passed after this polygon extension.

## Stage B T24 bounded ASCII PLY conversion — 2026-12-24

The shared conversion service accepts a strict ASCII PLY subset with XYZ and
up to 13 additional scalar vertex properties, followed by indexed triangle
faces. It validates declared counts, property types/ranges, finite bounded
coordinates, row sizes, indices, declared end-of-file, cancellation and source
stability, then writes deterministic binary STL while preserving the source
artifact and reporting its SHA-256. Existing binary PLY conversion remains
unchanged. Synthetic regressions check repeatable output, normal/RGB scalar
fields and invalid-index rejection; the full service suite passes locally.
List-valued vertex properties and non-convex polygon faces remain unsupported.
No user data or private infrastructure information is included.

### ASCII PLY convex polygons

ASCII PLY faces may now contain 3–32 vertex indices. The converter reuses the
bounded polygon validator and accepts only simple, planar, convex faces before
fan triangulation. A synthetic quad produces two STL triangles; a concave
polygon is rejected. The full 97-test service suite passed. No user data or
private infrastructure information is included.

### Shared-index binary PLY support

The existing `ply_to_stl` operation also accepts a bounded little-endian PLY
schema with shared XYZ float vertices and indexed triangle faces. It checks
declared body size, finite coordinate bounds, triangle indices, degeneracy,
cancellation and source checksum. Synthetic output and invalid-index cases
pass; the full 97-test service suite passes. The indexed binary schema now
accepts up to 13 additional scalar properties as well; other element layouts
remain unsupported. Its face indices now support signed or unsigned 32-bit
integer types, rejecting negative signed values. This local increment contains
no user data or private system details.

### Indexed binary PLY convex polygons

Indexed binary PLY faces now support 3–32 indices for signed or unsigned
32-bit integer schemas. Only simple, planar, convex polygons are
fan-triangulated; malformed, concave, self-intersecting and out-of-range faces
are rejected. A synthetic signed-index quad produces two triangles and a
concave fixture fails safely. The full service suite passed 97/97 in 178.03
seconds on Python 3.12.16 with the short workspace-local pytest base path.
The bounded face count and output triangle count remain capped at 50,000; no
private paths, credentials, model data or user data are included.

## Stage B E01 shape-level SVG affine transforms — 2026-12-24

The shared contour engine parses `matrix`, `translate`, `scale`, `rotate` with
optional center, `skewX` and `skewY` on the SVG root, nested groups and shapes.
It composes coordinate transforms using the [W3C SVG transform-list
semantics](https://www.w3.org/TR/SVG11/coords.html), caps the tree at 64 nodes
and eight group levels, and bounds each composed transform chain at 32
functions. CSS and unit-bearing values remain unsupported. X12 and T27 consume
this parser. Synthetic tests cover list order, root/group composition, centered
rotation, matrix coordinates, malformed arguments, singular skew and
transformed STL output. The implementation and tests were committed as
`36a61fe`; the service suite passed 94/94 at that increment. The commit remains
unpublished because the Codex usage-limit approval error blocked the prior
publication request. No user assets or private system details are included.

## Stage B T22 segmentation cancellation cleanup — 2026-12-24

The binary STL segmentation writer now removes its own incomplete ZIP if
cancellation or another exception occurs after packaging begins. The
regression cancels after the first part is written and confirms that no
destination remains; the focused service test passed 1/1 in 4.23 seconds.
The change is a local synthetic-fixture test and contains no model-library or
private infrastructure data.

## Stage B E01 rectangular SVG contours — 2026-12-24

The shared SVG contour parser now accepts sharp and rounded rectangle
elements, applies the existing bounded affine transforms, and feeds the same
multi-contour extrusion path used by X12 and T27. Synthetic geometry tests
cover dimensions, rounded-corner bounds, transforms, and invalid dimensions;
an authenticated workflow test verifies manifold STL output. All 10
SVG-focused service tests passed locally. CSS, unit-bearing values, other SVG
shape elements, and external slicer acceptance remain incomplete. The change
contains synthetic test data only and no private environment details.

## Stage B E01 SVG circles and ellipses — 2026-12-24

The shared SVG parser now flattens circles and ellipses to bounded 64-vertex
contours, validates positive radii, and preserves the existing per-shape
affine-transform path. Synthetic tests cover bounds, transforms and invalid
radii; an end-to-end print job extrudes separate circle/ellipse contours. The
SVG-focused service suite passed 10/10. The change contains no user files or
private infrastructure details.

## Stage B E01 absolute SVG shape lengths — 2026-12-24

Numeric rectangle, circle and ellipse attributes now accept bounded unitless,
px, in, cm, mm, pt, pc and q lengths, normalized to SVG pixels before the
existing transforms and extrusion. Relative units, percentages, CSS styles and
units in polygon/path point data remain rejected. Synthetic unit conversion
and unsupported-unit tests plus an authenticated extrusion job passed in the
10-test SVG-focused suite. No user content or private paths are included.

## Stage B E13 optional mesh-engine provider scaffold — 2026-12-24

The engine evaluation and comparison are recorded in
`MESH-PROCESSING-ENGINES.md`. A shared provider record, environment/PATH and
standard Blender-root discovery, path-safe capability response, and isolated
subprocess runner now enforce input/output byte limits, a timeout, cancellation,
validation-before-publish, checksum provenance and temporary cleanup. The
provider plumbing/API tests passed 9/9 on Python 3.12.16. No Blender,
AutoRemesher or Instant Meshes executable is configured or present in the
current environment, and tests do not imply real engine execution. Outgoing
content is source, synthetic fixtures and public-safe project documentation;
no user models, credentials, or local executable paths are included.

The reviewed provider scaffold was committed as `a926e6f` and pushed to the
authorized development branch. A following local-only AutoRemesher adapter
increment adds a documented CLI argument builder with bounded parameters;
its 17 focused synthetic tests pass. No executable, generated mesh, private
configuration value or model-library data is part of this increment.

The optional OBJ queue integration and quad-output validation were committed as
`09e1421` and `58173ed` and pushed to the authorized branch. The operation
validates bounded source/output OBJ, reports parsed face/quad counts and target
delta plus topology, and publishes a derived artifact. The focused provider,
conversion and API regression set passes 22/22 with synthetic output, including
job cancellation cleanup and unavailable-engine behavior. The real
external executable and geometric deviation acceptance remain unverified. No
user models, executable binaries, credentials or private paths were included.

The current local Blender increment adds a headless, whitelisted OBJ script
adapter for QuadriFlow, decimation, smoothing, transforms and UV unwrap and
exposes it through an optional durable service job. The job reuses configured
engine discovery, validation, timeout, cancellation, provenance and cleanup.
Its latest filtered synthetic provider/API suite passed 29/29. Blender itself
is not installed here and has not run. No engine binaries, local paths, models
or credentials are included in this diff.

Both external OBJ paths validate and strip material-library references from
isolated inputs and outputs before processing or publication. MTL files and
textures are not followed or included in the published geometry artifact.

The Instant Meshes deterministic CLI increment is committed locally as
`254d969` and is the current `origin/codex/meshory-development` head. The
provider status documentation checkpoint is committed locally as `9f0e2e6`.
The working increment exposes discovered AutoRemesher, Instant Meshes and
Blender QuadriFlow providers in Model Workshop, adds bounded queue submission
parameters, and returns safe provider capability records in the worker health
response. The outgoing source and documentation inventory is `src/StudioWorkspace.tsx`,
`src-tauri/src/studio.rs`, `studio-service/meshory/api.py`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md` and
`docs/PROGRESS.md`. The files contain application code and public-safe
development documentation only; no credentials, private infrastructure paths,
user model data or executable binaries are included. Validation: frontend build,
Vitest 152/152, IPC checks, focused service tests 35/35, focused Rust tests 7/7,
`cargo check --lib`, and `cargo fmt --check` passed. The local preview worker
has no external mesh engine installed; no real remeshing was performed.

The current working increment expands Model Workshop's Blender selector to
QuadriFlow, decimation, smoothing, transforms and UV unwrap with per-operation
parameters validated by the service. Worker health tests assert that optional
engine status is exposed without executable paths. Outgoing inventory for this
increment: `src/StudioWorkspace.tsx`, `studio-service/tests/test_service.py`,
`docs/PROGRESS.md`, and `docs/STAGE-B-COMPLETION.md`. No user assets,
credentials, private infrastructure addresses or binaries are included. The
frontend build and Vitest (152/152) passed; IPC checks passed; focused service
tests passed 31/31 on the serial rerun. One concurrent run hit a Windows
temporary-directory cleanup lock in the existing timeout test; its isolated
rerun and serial focused rerun both passed. External engine execution is still
unavailable and not claimed.

The next local follow-up adds a typed, bounded Blender parameter builder for
QuadriFlow, decimation, smoothing, uniform transform and UV unwrap, with unit
tests for valid payloads and rejected values. Outgoing files are
`src/StudioWorkspace.tsx` and `src/StudioWorkspace.test.tsx`, plus this progress
and review record. The production frontend build passed and the focused UI test
passed 4/4; no external execution is claimed.

The current local B5 diagnostic increment adds a bounded symmetric sampled
surface-distance report for quad-remesh output. It samples source/output
vertices plus triangle centroids against the opposite surface using a CPU AABB
tree, reports sampled maximum/RMS distance with model units, and explicitly
labels the method as non-certified. Inputs over 50,000 triangles return a
bounded `not_computed` status. Outgoing files are `studio-service/meshory/mesh_deviation.py`,
`studio-service/meshory/queue.py`, `studio-service/tests/test_mesh_deviation.py`,
`studio-service/tests/test_service.py`, `src/StudioWorkspace.tsx`,
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md` and
`docs/PROGRESS.md`. The focused deviation/queue tests passed 7/7; the optional
provider suite passed 37/37; frontend build and focused UI tests passed. No
external engine or user model data is part of the increment.

Integration checkpoint before publication: the complete Studio service suite
passed 200/200 in 226.45 seconds; the complete frontend suite passed 153/153
in 12.06 seconds; production frontend build passed with existing OCCT
externalization and chunk-size warnings. `artifacts/` remains untracked and
excluded from outgoing files.

The latest local follow-up adds cancellation checks while parsing bounded STL
deviation inputs and constructing the BVH, so a cancelled remesh does not stay
busy through diagnostic preparation. The seven focused deviation/queue tests
passed after this change. Outgoing inventory is the deviation module, its
service integration/regression tests, Processing Center reporting and progress
documentation already listed above. No secrets or user data are involved.

This cancellation follow-up also conditions Blender-only controls on the
selected engine, so stale hidden values do not block AutoRemesher or Instant
Meshes submissions. The focused deviation/queue suite passed 7/7; frontend
build and Studio UI tests passed 4/4. `studio-service/.pytest-service40-deviation-cancel`
is temporary test output and excluded from source publication.

Current local follow-up displays the selected worker's safe engine name,
version and declared capabilities in Model Workshop. It omits executable
paths. The production frontend build passed and the focused Studio test file
passed 4/4 after the change. Outgoing file: `src/StudioWorkspace.tsx` plus this
progress/sync record; generated user-owned `artifacts/` remains excluded.

Publication status update: local commit `6bd5bd9` adds that capability display.
The outgoing source is `src/StudioWorkspace.tsx` and public-safe progress/sync
records. A normal fetch/push attempt failed with GitHub HTTPS connection
unavailable; the subsequent connected PR read still reported remote head
`9575deb`. The local commit is preserved and must be published when normal Git
connectivity returns. No alternate publication mechanism was used.

## Stage B durable quad-remesh workflow integration — 2026-12-24

This local increment adds an optional `quad_remesh` node to the validated
visual workflow schema/editor. The queue passes the worker's already-detected
provider records and timeout to the workflow runner. AutoRemesher, Instant
Meshes and Blender QuadriFlow share the existing isolated provider boundary;
the output is converted and checked as STL, includes topology and sampled
surface-deviation diagnostics plus provider/version provenance, and can feed
later mesh steps. The source artifact is retained. Unavailable optional
providers return a clear step failure. No real external engine was available
or executed.

Focused verification: `pytest -q tests/test_service.py -k workflow` passed
7/7; `npm.cmd test -- src/WorkflowEditor.test.ts` passed 10/10; and
`npm.cmd run build` passed. The build emitted existing OCCT browser
externalization and large-chunk warnings. The complete service suite was not
rerun for this worktree change. Public-safe outgoing inventory is the workflow
schema/runner, queue, editor and tests, plus this file, the engine comparison,
the Stage B register, tool requirements and progress. No user assets,
credentials, private infrastructure details, executables or model data are
included. The unrelated untracked `artifacts/` directory is user-owned and
excluded.

Follow-up regression: a durable Blender selection dispatches through the
Blender adapter with the requested face target, retains provider/version
metadata in the synthetic result, and leaves the source unchanged. A no-engine
case confirms clear failure and source preservation. The focused workflow
suite now passes 9/9. These cases test adapter routing only; no Blender process
ran. Follow-up outgoing files are `studio-service/tests/test_service.py`, this
sync record and `docs/PROGRESS.md`.

## Stage B optional-engine process-tree cleanup — 2026-12-24

The shared local engine runner now terminates descendants on cancellation and
timeout: Windows uses the operating-system `taskkill /T /F` utility resolved
from `SYSTEMROOT`/`WINDIR`, while POSIX signals the runner's isolated process
group. It waits for termination before the temporary workspace is removed.
`pytest -q tests/test_mesh_engines.py tests/test_service.py -k 'mesh_engines or engine or workflow'`
passed 36/36, including a Windows child-process regression. CPU/memory quotas,
Windows Job Object limits and an untrusted-process sandbox remain unimplemented;
do not claim resource isolation beyond byte/time bounds and process-tree
cleanup. No external engine binary or private data is included. Outgoing
inventory is `studio-service/meshory/mesh_engines.py`,
`studio-service/tests/test_mesh_engines.py`, this review, the provider
comparison, the Stage B register and progress.

## Stage B provider capability reporting correction — 2026-12-24

Blender discovery previously advertised Boolean, format conversion and mesh
cleanup capabilities even though the service adapter currently wires only
QuadriFlow, decimation, smoothing, transforms and UV unwrap. The advertised
capability list now matches those five exposed operations. Native Blender
possibilities remain in the evaluation as future work and are not reported as
available features. `pytest -q tests/test_mesh_engines.py` passed 26/26.
Outgoing inventory: `studio-service/meshory/mesh_engines.py`, its provider
tests, this file, `docs/MESH-PROCESSING-ENGINES.md`,
`docs/STAGE-B-COMPLETION.md` and `docs/PROGRESS.md`.

## Stage B Blender geometry-cleanup adapter — 2026-12-24

The optional Blender provider now exposes `cleanup`: a bounded merge-by-
distance operation followed by consistent normal recalculation. Its source
unit setting is validated in the service, constructed by the Studio UI and
allowed by the Tauri request boundary. It does not fill holes. The adapter
script/settings and service routing are synthetically tested; Blender is not
installed here, so no real execution or geometry acceptance is claimed. The
full provider adapter files passed 33/33, focused Blender/workflow service
cases passed 18/18, Studio settings passed 4/4, the frontend build passed,
and `cargo fmt --check` plus `cargo check --lib` passed. Outgoing files are
`studio-service/meshory/blender_adapter.py`, `mesh_engines.py`, API and tests,
`src/StudioWorkspace.tsx` and test, `src-tauri/src/studio.rs`, this review,
the engine assessment, Stage B register and progress.

Integration validation after the cleanup increment: the full Studio service
suite passed 206/206 in 239.60 seconds; the full frontend suite passed 154/154
in 12.08 seconds; Rust library tests passed 217 with 8 ignored in 114.62
seconds; `cargo check --lib` and `cargo fmt --check` passed. The frontend
production build passed with existing OCCT browser-externalization and
large-chunk warnings. Blender was not available for real execution.

## Stage B shared Boolean workflow capability — 2026-12-24

The existing `manifold3d` solid backend now has bounded binary STL import and
output helpers and explicit union, difference and intersection operations.
Durable workflow steps can combine two earlier closed mesh outputs; each input
is limited to 50,000 triangles and both source artifacts are preserved. The
visual editor validates the two distinct connections and exposes all three
operations. Partial output is removed on cancellation. Synthetic engine and
workflow tests passed 16/16, including pre-existing output preservation and
interrupted partial cleanup. The writer reopens the serialized STL and checks
its declared triangle count and degenerate-triangle count before publication.
WorkflowEditor tests passed 11/11; production
frontend build passed with existing OCCT and chunk-size warnings. No user mesh
data or external engine binaries are included. Outgoing inventory is
`studio-service/meshory/mesh_boolean.py`, workflow runner/queue and tests,
`src/WorkflowEditor.tsx` and tests, plus the Stage B requirement, register,
progress and sync review.

Post-integration full validation: the Studio service suite passed 212/212 in
229.60 seconds and the full frontend suite passed 155/155 in 13.12 seconds.
The earlier Rust library suite passed 217 with 8 ignored; the Boolean change
did not modify Rust sources. The frontend production build passed with the
existing OCCT browser-externalization and large-chunk warnings.

The Boolean follow-up adds an end-to-end batch regression with two valid
synthetic operands and one malformed source. It confirms completed/completed/
failed per-item outcomes while the valid jobs publish validated outputs. The
focused Boolean/workflow selection passed 17/17. No user meshes, credentials,
private network details or machine-specific paths are in this increment.
The outgoing files for this follow-up are `studio-service/tests/test_service.py`,
`docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md` and this review. The last
full-suite results above predate this final focused test change and are not
represented as rerun for it.

## Optional Blender workflow steps — 2026-12-24

The durable workflow schema now accepts optional Blender cleanup, decimation,
smoothing, transform and UV-unwrapping operations. It validates settings with
the adapter's existing bounds, routes through the same isolated runner,
converts validated output to STL for later workflow nodes, and reserves output
quota before execution. The source remains unchanged. `pytest -q
--basetemp=.pytest-temp` in `studio-service` passed **214/214 in 236.64
seconds**. The focused Blender/QuadriFlow workflow selection passed 4/4.
An initial full run using the sandbox's default Windows temp location had
seven `FileNotFoundError` artifact-path failures; all seven passed when rerun
under the repository-local pytest temp root, and the complete suite then
passed. No Blender binary or user mesh is included. Remote worker transport
and real Blender acceptance remain incomplete.

Outgoing files: `studio-service/meshory/workflows.py`,
`studio-service/meshory/queue.py`, `studio-service/tests/test_service.py`,
`docs/MESH-PROCESSING-ENGINES.md`, `docs/AI-STUDIO-ARCHITECTURE.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md` and this review.

## Blender workflow editor controls — 2026-12-24

Automation Studio now offers a Blender processing workflow node for cleanup,
decimation, smoothing, transforms and UV unwrap. The editor validates each
operation's settings and treats its result as a mesh for later workflow
connections. `npm.cmd exec vitest run src/WorkflowEditor.test.ts` passed
12/12; `npm.cmd test` passed 156/156; `npm.cmd run build` passed with the
existing OCCT browser externalization and large-chunk warnings. No external
Blender process was run.

Outgoing files: `src/WorkflowEditor.tsx`, `src/WorkflowEditor.test.ts`,
`docs/STAGE-B-COMPLETION.md`, `docs/PROGRESS.md` and this review.

The Blender transform panel now exposes bounded translation, radian rotation
and nonzero per-axis scale settings, with client-side shape/range validation.
`npm.cmd exec vitest run src/WorkflowEditor.test.ts` passed 12/12 and
`npm.cmd run build` passed with the existing externalization and chunk-size
warnings. The test rejects zero scale before submission. This UI-only change
does not establish real Blender execution.

The versioned `transform_inspect` template now optionally inserts the shared
Blender cleanup node with a bounded merge distance. A service regression checks
step construction, unavailable-engine reporting, source preservation and
parameter rejection. The focused service test passed 1/1; the full service
suite result of 214/214 predates this template wrapper update. No real Blender
execution is claimed.

UV unwrap workflow output was corrected to preserve its required OBJ texture
coordinates. The workflow validates the converted geometry plus `vt` records,
publishes the OBJ as a terminal artifact, and rejects any downstream step that
would otherwise discard UV data. Focused Python service tests passed 3/3 and
WorkflowEditor tests passed 12/12. The full Studio service suite passed
215/215 in 238.35 seconds using the project-local pytest temp root, and the
frontend production build passed with existing OCCT externalization and
large-chunk warnings. Synthetic tests do not establish real Blender execution.

Blender workflow validation now reports source/output triangle counts, delta,
dimensions, degenerates, manifold state, component count and topology edges
for a completed geometry result. These are diagnostic metrics; no tolerance or
quality threshold is claimed. The full service suite passed 215/215 in 235.03
seconds, and the focused Blender/template tests passed 3/3 before that run.

The external engine comparison was checked against current primary project
pages. Blender's official listing reports 5.3.0 and download sizes of 366 MB
for the Windows installer, 406 MB for portable Windows and 388 MB for Linux;
these are package sizes, not installed-size measurements. CGAL documents
triangle-focused isotropic remeshing and package-specific LGPL/GPL terms.
OpenMesh 4+ uses BSD-3-Clause but remains a low-level mesh library, not a
quad-remesh provider. No external software was installed or executed.

## Stage B sampled-deviation workflow gate — 2026-12-24

Quad-remesh and Blender workflow steps now accept an optional user-specified
maximum sampled surface deviation. An over-limit sample or unavailable sample
fails output publication; no default tolerance is claimed. The metric remains
sampled, not a certified Hausdorff bound. The Automation Studio editor validates
and exposes the field. Regression coverage includes passing, exceeding and
unavailable gates plus a workflow synthetic remesh acceptance. Full Studio
service tests passed 216/216 in 242.24 seconds; full Vitest passed 156/156 in
12.90 seconds; the frontend production build passed in 15.22 seconds with the
existing OCCT path/crypto externalization and chunk-size warnings. Blender and
other optional mesh binaries were not executed. Outgoing inventory for this
increment: `src/WorkflowEditor.tsx`, `src/WorkflowEditor.test.ts`,
`studio-service/meshory/mesh_deviation.py`, `studio-service/meshory/mesh_engines.py`,
`studio-service/meshory/workflows.py`, `studio-service/tests/test_mesh_deviation.py`,
`studio-service/tests/test_service.py`, and the related public-safe progress,
completion-register and engine-assessment documentation. No user models,
production data, machine paths, credentials or generated artifacts are included.

## Stage B template processing dataflow correction — 2026-12-24

`transform_inspect` now routes final inspection through the optional Blender
cleanup artifact instead of inspecting the earlier transform. Its versioned
request accepts the same optional sampled-deviation limit as the cleanup
workflow step and rejects a limit unless cleanup is enabled. Regression checks
cover the generated step input, limit propagation and invalid parameter use.
Focused service validation passed 8/8 (the prior full suite passed 216/216
before this change). The optional Blender executable is still unavailable, so
engine execution and geometry acceptance remain open. Outgoing increment is
limited to `studio-service/meshory/workflows.py`,
`studio-service/tests/test_service.py`, and the Stage B completion and sync
review documents; it contains no user model data or host-specific paths.

## Stage B simplification quality gate — 2026-12-24

The built-in `simplify_stl` workflow step now supports the same opt-in maximum
sampled surface-deviation limit as external remesh and Blender operations.
The service computes the bounded bidirectional sample before publishing the
artifact and fails closed if the requested limit is exceeded or cannot be
verified. Automation Studio validates and exposes the optional setting.
Regression coverage verifies the accepted path; shared unit coverage checks
pass, exceed and unavailable results. Full Studio service tests passed 217/217
in 240.73 seconds; the focused WorkflowEditor tests passed 12/12; the frontend
production build passed with the existing OCCT path/crypto externalization and
large-chunk warnings. No external engine or physical geometry acceptance is
claimed. Outgoing files are `src/WorkflowEditor.tsx`,
`src/WorkflowEditor.test.ts`, `studio-service/meshory/workflows.py`,
`studio-service/tests/test_service.py`, and this register/review progress.

## Stage B LOD deviation gate — 2026-12-24

`generate_lods` can now take an optional sampled-deviation maximum. Each level
is compared with the original input to that workflow step rather than with only
the preceding LOD. The service stages the entire set and publishes only after
all requested samples pass. The Automation Studio editor documents the source
comparison and fail-closed behavior. A synthetic workflow test verifies both
levels are checked against the same source path; full Studio tests passed
218/218 in 248.07 seconds, full Vitest passed 156/156 in 11.85 seconds, and the
frontend production build passed in 13.41 seconds with existing OCCT and chunk
warnings. Synthetic coverage does not establish real-engine or slicer
acceptance. Outgoing files: `src/WorkflowEditor.tsx`,
`src/WorkflowEditor.test.ts`, `studio-service/meshory/workflows.py`,
`studio-service/tests/test_service.py`, plus the completion register, engine
assessment and sync review documentation. No user model or host configuration
is included.

## Stage B fail-closed LOD publication regression — 2026-12-24

Added failure-injection coverage for a multi-level LOD set whose later sampled
deviation exceeds the requested maximum. The test verifies that no earlier
staged level is published and temporary outputs are removed. The test-only
increment passed 2/2 focused workflow tests; the preceding complete integration
run passed 218/218 service tests, 156/156 Vitest tests and the frontend build.
No actual mesh engine ran. Outgoing files are limited to
`studio-service/tests/test_service.py` and this sanitized sync record.

## Stage B X01 custom magnet insert-pocket integration — 2026-12-24

The shared bounded image-relief path now supports one to four backside magnet
insert pockets cut by the existing manifold Boolean engine. Diameter is bounded
to 3–12 mm; pocket depth is 0.5–5 mm and must remain shallower than the relief
base; pocket spacing must fit the selected width. STL and 3MF outputs retain the
closed geometry and report measured pocket count, dimensions, centers and
volume. The Studio controls expose the same constraints. Text/logo composition
and physical insert-fit acceptance remain incomplete. Full Studio tests passed
219/219 in 389.33 seconds, full Vitest passed 156/156, and the production build
passed in 25.69 seconds with the known OCCT and chunk warnings. No external
engine was involved. Outgoing files: `studio-service/meshory/image_tools.py`,
`studio-service/tests/test_service.py`, `src/StudioWorkspace.tsx`,
`docs/STAGE-B-COMPLETION.md`, `docs/TEMPLATE-CATALOG.md`, and
`docs/PROGRESS.md`. The GitHub API read confirmed remote head `9575deb`; direct
`git ls-remote` failed because `github.com` DNS did not resolve. No GitHub write
was attempted. User-owned `artifacts/` was excluded.

## Shared font-overlay integration for X02 and X05 — 2026-12-24

Added `text_overlay.py` as a reusable local processing capability. It renders
bounded text from the bundled Aileron font into a shallow relief, applies an
intersecting closed-mesh union through Manifold, and reports text, font license,
relief height and output volume. Keychain text is kept clear of its attachment
hole; coaster text stays inside the open rim. Automation Studio now exposes
optional text and height fields for both templates. Synthetic service tests
verify text and blank STL/3MF paths and re-open the fused meshes as closed
positive-volume geometry. Full Studio tests passed 220/220 in 327.88 seconds,
full Vitest passed 156/156 and the production build passed in 21.10 seconds
with existing OCCT/chunk warnings; after a small coaster-layout bound update,
the two focused keychain/coaster tests passed 2/2. External strength, fit and
slicer acceptance remain distinct and unclaimed. Outgoing files include the
shared engine, primitive schema/integration, UI, service tests and the two
public-safe template registers. No user data or credentials are included.

## B5 external mesh quality-gate correction — 2026-12-24

Synthetic workflow regressions exercise both quad-remesh and Blender paths for
exceeded and unavailable sampled-deviation results. They exposed a Blender
validator omission: Blender output validity did not include the sampled quality
gate. The validator now rejects invalid, over-limit or unverified output before
publication. Four regression cases verify both providers fail and publish no
artifact. Full Studio service tests pass 224/224 in 265.16 seconds. The tests
use synthetic runner doubles; neither Blender nor another remesher executed.
The frontend suites/build were unchanged since their previous pass: Vitest
156/156 and production build passed, with existing warnings. Outgoing files are
`studio-service/meshory/workflows.py`, `studio-service/tests/test_service.py`
and `docs/STAGE-B-COMPLETION.md`. No credentials, models or host paths are
included.

## Windows engine cancellation cleanup race — 2026-12-24

The complete service suite exposed a Windows file-handle race in external
process cancellation: `taskkill /T /F` had returned and the parent process was
waited, but a child briefly retained the isolated scratch directory. The
provider boundary now retries only Windows sharing-violation cleanup for up to
one second; unrelated cleanup errors still surface. The existing cancellation
and timeout regression passed eight consecutive focused runs and the full
Studio service suite then passed 224/224 in 300.08 seconds. This tests synthetic
process cancellation, not a real mesh engine. No frontend or Rust changes are
part of this fix.

## Shared font-mask extraction and X01 photo-text composition — 2026-12-24

Font mask rendering now lives in `font_masks.py`, shared by X03 nameplates,
X02/X05 fused relief overlays and X01 photo reliefs. X01 can add optional
bounded Aileron text to the relief image while preserving configured backside
magnet pockets. The text API requires a 24-cell-or-larger relief grid and
reports font/license/layout provenance. STL output is checked for closed
geometry, and the uploaded source remains unchanged. Full Studio service tests
passed 224/224 in 300.08 seconds; focused X01/X02/X05 tests passed 2/2; full
Vitest passed 156/156; frontend production build passed in 19.02 seconds with
existing OCCT/chunk warnings. This is synthetic local geometry validation, not
physical insert fit, logo-art, slicer or print acceptance. Outgoing files:
`studio-service/meshory/font_masks.py`, `studio-service/meshory/text_geometry.py`,
`studio-service/meshory/text_overlay.py`, `studio-service/meshory/image_tools.py`,
`studio-service/tests/test_service.py`, `src/StudioWorkspace.tsx`, and the
sanitized X01 template register/catalog/progress entries. No proprietary model
assets or host paths are included.

## X09 fused trophy handles — 2026-12-24

The X09 editor and recipe now support optional paired swept handles with
bounded projection and tube diameter. Closed handle meshes are fused to the
existing cup through the already-pinned Apache-2.0 Manifold backend. The
focused service regression checks a closed, nondegenerate STL and the expanded
handle envelope; frontend TypeScript/Vitest and production build passed. The
full Studio suite passed 225/225 in 305.83 seconds using repository-local test
temporary storage. This does not establish
physical strength, slicer compatibility, engraving, or print acceptance.
Outgoing source is limited to `studio-service/meshory/trophy.py`,
`studio-service/meshory/print_gallery.py`, `studio-service/tests/test_trophy.py`
and `src/StudioWorkspace.tsx`, with public-safe template and progress records.
No private paths, credentials, model assets, or host settings are present.

## X15 interrupted-output cleanup — 2026-12-24

Decorative insert STL creation now removes the output if cancellation or
post-write STL precision validation fails. A focused synthetic cancellation
test confirms no partial destination remains; both X15 service tests passed
with repository-local pytest temporary storage. This is failure-recovery
coverage, not physical insert-fit acceptance. Outgoing files are
`studio-service/meshory/decorative_insert.py`,
`studio-service/tests/test_service.py`, and sanitized catalog/register/progress
entries. No user files, production data, credentials or host paths are
included.

## X06 diffuser mounting holes — 2026-12-24

X06 can optionally fuse a bounded rear shell and subtract four corner
through-holes from its grayscale diffuser panel using the shared Manifold
engine. The synthetic API test checks shell depth/wall fit, closed STL output,
hole volume, unchanged uploaded bytes, and parses 3MF to verify every indexed
edge is shared by two faces. Focused lightbox service coverage passed 2/2; the
frontend suite passed 156/156 and its build passed in 15.05 seconds. The full
service suite passed 229/229 in 292.66 seconds for the shell integration. LEDs, electrical design,
cable access, and physical enclosure fit remain unimplemented or unaccepted. Outgoing
files are the image processor, X06 UI, service tests, E06/X06 register and
catalog records, progress, and this sanitized review. No personal data,
credentials or model-library content is included.

## X09 raised and recessed inscription plaque — 2026-12-24

X09 accepts a bounded ASCII inscription and supports bundled Aileron text
raised on or recessed into a small plaque fused to the trophy base through
Manifold. The STL regression checks text/font provenance, closed edges and zero
degenerate facets; a FastAPI integration job combines recessed text with
optional handles and completes 3MF output. Structural and physical acceptance
remain open. The last full Studio suite passed 230/230 before this increment;
focused trophy tests pass 4/4. Frontend validation for the style control is
pending. Outgoing code is
limited to the trophy schema/mesh, existing Studio editor, gallery and focused
test, with sanitized catalog/register/progress entries. It contains no user
data, private paths, credentials or proprietary model assets.

## Blender portable setup instructions — 2026-12-24

The current host has no discovered Blender executable, so no external engine
was run. The engine document now gives a no-admin, user-profile extraction
procedure for Blender 5.2.5 LTS Portable and a headless version check. It does
not download software, modify the host, or hard-code a local executable path.
The version and package size are linked to the official Blender archive index.
This documentation makes no claim of Blender output acceptance.

## Stage B X02/X05 recessed text — 2026-12-24

Keychains and coasters now reuse the shared bounded font mask for either raised
lettering (Manifold union) or recessed lettering (Manifold difference). Synthetic
tests exercise both styles on both templates, inspect the closed STL topology,
and verify corresponding 3MF artifacts. The outgoing files are the primitive
schema/geometry, Studio controls, service regression and template/progress
records. No user models, credentials, private paths, or generated artifacts are
included. Physical strength, cup fit, and slicer acceptance remain open.

## Stage B typed print bridge — 2026-12-24

The native Rust print request now accepts X05 coaster recipes and optional
raised/recessed text parameters for X02 keychains and X05 coasters. Bounds and
style-without-text combinations are checked before the API request. A Rust
unit test covers the coaster payload, recessed keychain payload, and invalid
style-only coaster. The public-safe change contains application code and tests
only; no user data, credentials, private paths, or generated artifacts are
included.

## Stage B X05 coaster artwork relief — 2026-12-24

The X05 request accepts an optional content-addressed PNG/JPEG. The local
Studio bridge validates and uploads the selected bounded image, and the service
creates an aspect-preserving grayscale height field sized inside the coaster
rim, then fuses it to the body with Manifold. The job reports image hash,
placement dimensions, relief depth and Boolean status. Synthetic tests verify
closed STL topology, 3MF artifact creation, source preservation, missing-source
rejection, and the existing no-art coaster path. No user image, model, local
path, credential or generated artifact is included in the source change.

## Stage B X02 keychain logo relief — 2026-12-24

The X05 bounded image-to-mesh relief was extracted into a shared provider and
connected to the X02 keychain. A content-addressed PNG/JPEG is fitted in the
body area clear of the attachment hole and fused as grayscale relief; the UI
chooses either logo artwork or text. Service tests cover source preservation,
closed STL, 3MF, attachment clearance, and rejection of text/logo combinations
or insufficient relief area. The Rust request validates the hash and clear
area. No user image, private path, credential, or generated artifact is part of
this source change.

## Stage B P31 concave and nested SVG cutter contours — 2026-12-24

P31 cookie cutters now use the bounded shared SVG parser with Manifold miter
offsets for concave and nested contours. The output keeps tapered wall geometry;
offsets that collapse or change contour vertex topology are rejected before
writing. Synthetic API regressions verify a reopened concave STL has closed
edges and positive volume, nested-contour 3MF has two-face edge incidence and
positive signed volume, and original SVG bytes remain unchanged. Focused SVG
and cutter tests passed 12/12; the final STL/3MF geometry tests passed 2/2.
Only the cutter implementation, gallery description, tests, template catalog,
completion register, and this review are included. No user designs, private
paths, credentials, or generated artifacts are included. Slicer and physical
cutter acceptance remain external.

## Stage B typed image-template bridge controls — 2026-12-24

The Tauri Rust `ImageRecipe` used `deny_unknown_fields` but did not model the
X01 magnet pocket/text settings or the X06 mounting-hole/rear-enclosure
settings already submitted by the Studio UI. The typed bridge now accepts
those bounded fields, supplies backward-compatible defaults, and validates
the template-specific constraints before posting to the service. Focused Rust
tests deserialize the representative UI payloads, check defaults, and reject
an enclosure that cannot contain its wall. This validates the native request
boundary only; the existing service tests cover generated geometry. Outgoing
files are the Rust bridge, its unit tests, and this review. No user data,
private paths, credentials, or generated artifacts are included.

## Stage B X01 composited logo relief — 2026-12-24

X01 photo magnets can now accept a separate content-addressed PNG/JPEG logo.
The Tauri bridge uploads and hashes the file, the service verifies the hash,
and the bounded alpha overlay is composed in the photo's upper-left region
before relief generation. Results include placement and provenance without a
local source path. A synthetic service regression compares the output against
an uncomposited photo, inspects the closed mesh and positive volume, verifies
both original image bytes remain unchanged, and rejects missing or invalid logo
references and use on non-X01 templates. Focused magnet/lightbox regressions
passed 6/6; the final logo regression passed 1/1. The Rust image bridge tests
passed 2/2, Vitest 156/156, and the production frontend build passed with
existing OCCT externalization and chunk-size warnings. Outgoing files are the
X01 UI, typed Rust bridge, image schema/API/queue, image tests and sanitized
catalog/register/progress records. No user image, private path, credential or
generated artifact is included. Physical insert fit and slicer acceptance
remain external.

## Stage B X06 optional enclosure cable opening — 2026-12-24

The optional rear-shell cable opening is a bounded rectangular subtraction
through the right enclosure wall. Width and height must be supplied together;
the service rejects a missing enclosure, undersized opening, excessive depth,
or an opening wider than the actual panel side. The report records side and
dimensions without exposing a local source path. Synthetic service coverage
compares volume against the closed shell, verifies unchanged outer bounds,
closed consistent mesh edges, original image preservation and invalid-input
rejection. Focused X06 service tests passed 5/5; Rust typed bridge tests passed
2/2; Vitest passed 156/156; the frontend production build passed with existing
OCCT externalization and chunk-size warnings; Rust formatting passed. X06 stays
partial because electrical design, strain relief, service access and physical
or slicer acceptance remain open. The outgoing files are the bounded image
recipe, Rust request validation, Studio controls, synthetic geometry tests and
sanitized catalog/register/progress documentation. No user images, credentials,
private paths, artifacts or proprietary model data are included.

## Stage B direct mesh source conversion and output gates — 2026-12-24

Direct external mesh jobs now convert their catalog STL input to bounded OBJ
before calling AutoRemesher, Instant Meshes or Blender. The prior direct queue
path copied input bytes to an OBJ-named file and did not match the desktop
STL contract. Direct quad-remesh and Blender requests can also set an optional
maximum sampled surface deviation. The service rejects over-limit or
unmeasurable output in the provider validation callback, before publication;
with no limit, existing workflows retain diagnostic reporting behavior. The
Tauri bridge and UI carry the optional limit and report its gate status.
Synthetic direct-job regressions cover both provider families and both failure
states; the external executables remain mocked and are not claimed as engine
acceptance. `python -m pytest -q tests/test_service.py -k "quad_remesh_job_validates or direct_mesh_quality_gate or quad_remesh_job_cancellation or blender_mesh_job_routes or instant_meshes_selection or authentication_and_validation"` passed 9/9. The broad service run in the
sandbox-managed temp root had 232 passes and 7 unrelated artifact-upload
failures where `.partial` source files disappeared at `os.replace`; all seven
failed cases passed again with a workspace-local pytest temp root using
`python -m pytest -q --basetemp .pytest-b5-diagnostic` and the seven named
failed cases. `cargo test --manifest-path src-tauri/Cargo.toml --lib
mesh_engine_options_accept_optional_surface_deviation_gate` passed 1/1;
`cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` passed. `npm.cmd
test -- --run` passed 156/156; `npm.cmd run build` passed with existing OCCT
externalization and large-chunk warnings. The
outgoing files are the queue/API, typed Tauri options, Studio UI, synthetic
tests and sanitized B5/register/progress documentation. No user model data,
credentials, private paths, or generated artifacts are included.

## Stage B licensed font catalog and X14 fit UI — 2026-12-28

The shared text renderer now offers the existing Aileron CC0 subset plus the
unmodified IBM Plex Sans variable font from the cited Google Fonts commit,
with its SIL OFL 1.1 license included. Supported weights are explicit, and
generated outputs report the selected font ID, family and license. The X03,
X04, T28, X01, X02, X05 and X09 text paths use this shared engine; the X14 UI
now accepts optional device dimensions and displays the backend's
dimension-only clearance report.

Outgoing inventory: `studio-service/meshory/font_masks.py`, the IBM Plex Sans
TTF and OFL license copy, text geometry/overlay and consuming template modules,
the service API and tests, `src/StudioWorkspace.tsx`, and the font/catalog,
template, requirements, completion, progress and service documentation. The
font asset SHA-256 is recorded in `docs/FONT-CATALOG.md`. Review found only
public application source, tests, documentation and the licensed font asset;
no credentials, personal paths, model-library data or generated preview files
are included. The user-owned `artifacts/` directory is excluded.

Focused font/X03/X04 service tests passed 4/4, the full Studio service suite
passed 244/244, and follow-up X01/X02/X05/X09 font-provenance regressions
passed. Vitest passed 156/156, and the frontend production build passed with
existing OCCT browser-externalization and large-chunk warnings. Slicer,
physical fit/stability,
remote/GPU inference and real-provider acceptance remain separate.
A simultaneous focused `test_trophy.py` run under the sandbox-managed shared
temporary root hit a `FileNotFoundError` while moving a generated `.partial`
artifact. The same module passed 4/4 with a project-local `--basetemp`, and
the full Studio suite passed 244/244 with its own project-local `--basetemp`.

## Stage B X12 user-facing SVG capability description — 2026-12-28

The Printing Studio help text and AI Studio architecture page now describe the
implemented bounded curves, transforms, relative shape lengths and restricted
local fill/fill-rule CSS. They also identify unsupported elements, CSS,
external resources and unit-bearing path coordinates. The active requirements
and completion records now reference the latest 244-test suite result; older
history remains unchanged. The outgoing diff is limited to UI help text and
sanitized SVG architecture/requirements/completion/catalog documentation.
`npm run build` and Vitest passed 156/156. No generated artifacts or user data
are included.

## Rust dependency vulnerability remediation — 2026-12-28

The previously published lockfile pinned `zbus 5.19.0`, which the hosted Rust
dependency audit reported as RUSTSEC-2026-0724. The primary RustSec record says
`^5.19.1` is patched and describes a local denial-of-service where an unknown
D-Bus message header field stops a connection from reading further messages:
[RUSTSEC-2026-0724](https://rustsec.org/advisories/RUSTSEC-2026-0724.html).
The targeted Cargo update resolved `zbus 5.19.1` and `zbus_macros 5.19.1`; the
outgoing lockfile diff contains only those package versions and checksums.

Validation completed locally: `cargo update --manifest-path
src-tauri/Cargo.toml -p zbus --precise 5.19.1` succeeded,
`cargo fmt --manifest-path src-tauri/Cargo.toml --all -- --check` passed, and
`git diff --check` passed. `cargo audit` is not installed in this environment.
Full `cargo metadata --manifest-path src-tauri/Cargo.toml --locked
--format-version 1` could not complete because the environment could not
resolve `static.crates.io`; the lockfile-only remediation remains pending the
hosted dependency-audit result after publication. No audit warning is ignored.

Outgoing inventory is limited to `src-tauri/Cargo.lock` plus this security
review and the live progress checkpoint. User-owned `artifacts/` remains
excluded. Local Cargo resolution and missing audit tooling are environmental;
hosted validation is the next verification step.

## X14/X15 fit and export validation — 2026-12-28

The phone stand result view now shows both measured per-side clearance and the
minimum clearance requested by the user. The report still labels the check as
dimension-only and does not imply device stability. New service coverage
accepts a device exactly at the requested clearance boundary, confirms the
fit report survives 3MF conversion, parses the packaged model to check its
61 × 120 × 55 mm bounds, and confirms cancellation removes partial output.
X15 service coverage now parses and verifies the diamond and ribbed 3MF
packages, checks their 39.4 × 29.4 × 3 mm bounds and clearance report, and
retains the cancellation cleanup check. Both template rows advance to
automated validation complete; physical stability, representative slicer and
physical opening-fit acceptance remain open.

Validation: `studio-service/.venv/Scripts/python.exe -m pytest
tests/test_service.py -k "phone_stand or decorative_insert"
--basetemp=.pytest-temp-x14-x15` passed 6/6 (131 deselected) in 17.22 seconds.
From `studio-service/`, `.\.venv\Scripts\python.exe -m pytest
--basetemp=.pytest-temp-x14-x15-full` passed the full suite, 246/246, in
345.16 seconds. Vitest passed 156/156. `npm run build` passed with the existing OCCT
browser-externalization and large-chunk warnings. The outgoing source change is
limited to X14 fit-result wording; the other changed files are service tests
and Stage B/progress/synchronization documentation. No user data or generated
preview is included. Ruff is not installed in the local Studio service venv,
so Python lint could not run; the full service tests and TypeScript build
passed.

## X11 Gridfinity geometry validation — 2026-12-28

The existing Gridfinity service tests now explicitly require identical hashes
for two 3MF exports of the same recipe. The focused X11 suite passed 10/10
after that assertion, confirming 42 mm pitch, 42n−0.5 mm body footprints,
socket/foot profiles and per-side clearances, 7 mm height units, floor and
stacking-lip geometry, 3×3 bounds, closed/manifold checks, optional M3 bores,
cancellation, STL and valid 3MF packaging. X11 advances to automated
validation complete. Baseplate, slicer and physical fit acceptance remain
open; the documented dimensional report is not a physical-compatibility claim.

Validation: from `studio-service/`, `.\.venv\Scripts\python.exe -m pytest
tests/test_service.py -k gridfinity --basetemp=.pytest-temp-x11` passed 10/10
(127 deselected) in 10.30 seconds. The full suite passed 246/246 in 345.16
seconds immediately before this test-only 3MF determinism assertion. The
outgoing increment changes the test and sanitized catalog/requirements,
completion and progress documentation only; `artifacts/` remains excluded.

## X06 dimensioned light-strip channel — 2026-12-28

X06 accepts paired light-strip width and thickness settings only when the rear
enclosure is enabled. The 2–15 mm width and 0.5–4 mm thickness bounds include
0.6 mm lateral and 0.4 mm depth fit allowances; channel depth must leave at
least 0.8 mm of enclosure floor. The channel follows the longer inside-floor
axis and is cut with the existing Apache-2.0 Manifold Boolean engine. The fit
report gives orientation, requested strip profile, channel dimensions, length
and retained floor. Results state that actual strip and wiring fit needs
hardware verification. No electrical or power design is implied.

The new service test compares the channelled solid with a no-channel baseline,
checks the closed manifold and unchanged envelope, and parses the 3MF package
and model XML to verify millimeter units and mesh records. It also checks
unpaired dimensions, absent enclosure and insufficient floor rejection, plus
source preservation. Rust recipe validation rejects unsupported or
nonconforming channel settings, and the UI provides the controls and reports
the dimension-only geometry.

Validation from `studio-service/`: the initial `pytest tests -k lightbox`
attempt under parallel Cargo/Vite compilation hit the old 15-second helper
timeout in one 3MF fixture (5 passed, 1 failed); after setting that fixture's
wait bound to 60 seconds, `pytest tests -k lightbox
--basetemp=.pytest-temp-x06-strip-2` passed 6/6 (242 deselected) in 66.12
seconds. After strengthening the new test to parse the 3MF XML,
`pytest tests/test_service.py -k
lightbox_declared_strip_channel_is_bounded_and_closed` passed 1/1 (138
deselected) in 14.20 seconds. The final full `pytest tests` run passed 248/248
in 351.29 seconds. Vitest passed 156/156 and `npm run build` passed with the
existing OCCT browser externalization and large-chunk warnings. The targeted
Rust recipe test and `cargo fmt --check` passed. These checks validate local
geometry and package structure; strip/wiring fit, slicer behavior, physical
fit, electrical design and service access remain unaccepted.

Outgoing files are the image recipe/Boolean operation, Studio request and
result UI, Rust typed recipe validation, its service regression, and the X06
catalog, requirement, completion, progress and synchronization records.
Generated pytest temp directories were removed after confirming no Python or
pytest process remained. User-owned `artifacts/` remains excluded.

## X09 measured trophy envelope — 2026-12-28

The trophy fit report previously used the requested base + stem + cup heights
for every model. Fused handles can extend above the rim on the supported short
cup geometry, so the report could understate the actual printed height. X09
now derives width, depth and height from the generated mesh bounds and returns
the same envelope through the existing `dimensions_mm` result field so the
Processing Center displays the actual output size. A small-cup/max-handle test
covers the overhang case (72 × 48 × 41.8 mm); default and regular-handle cases
also match mesh bounds. No structural-strength claim is made.

The existing X09 suite covers default and optional handles, raised and recessed
plaque text, accented IBM Plex Sans provenance, combined handles/engraving 3MF,
closed topology, invalid proportions and cancellation cleanup. The X09 row
advances to automated validation complete; structural, slicer and physical
acceptance remain open.

Validation: from `studio-service/`, `.venv\Scripts\python.exe -m pytest
tests/test_trophy.py --basetemp=.pytest-temp-x09-envelope-3` passed 5/5 in
11.48 seconds. The full Studio suite passed 248/248 in 351.29 seconds on the
preceding X06 commit; the next full integration run will include this X09 test.

Outgoing files are `studio-service/meshory/trophy.py`,
`studio-service/tests/test_trophy.py`, the X09 template and completion rows,
B12 summary, live progress checkpoint and this synchronization record.
User-owned `artifacts/` remains excluded.

## X10 measured spacer fit report — 2026-12-28

The dimension-driven spacer now returns the actual width/depth/height envelope
from the generated mesh for both plain and flanged parts. Its fit report names
the nominal and target bore, requested diametral clearance, outer diameter,
radial wall, optional flange dimensions and final envelope. The Processing
Center displays the measured bounds and labels bore/mating information as a
dimension-only report that still needs a test print. The X10 catalog and
completion rows retain sketch/STEP input and physical fit as open requirements.

Regression coverage checks the plain spacer and flanged spacer reports against
mesh inspection, rejects a too-small flange, parses the 3MF package and XML,
verifies millimeter units, and compares its vertex bounds with the report. The
X10 focused service tests passed 3/3 (136 deselected) in 10.36 seconds. The
full Studio test directory, including X06, X09 and X10, passed 249/249 in
361.27 seconds. Vitest passed 156/156; `npm run build` passed with the existing
OCCT browser externalization and large-chunk warnings. `git diff --check`
passed. These are automated local checks only; physical mating, slicer and
sketch/STEP acceptance remain open.

Outgoing X10 files are the primitive result report, Processing Center summary,
spacer service regressions, template/requirements rows, live progress and this
synchronization record. Generated X10 pytest temp directories were removed
after confirming no Python or pytest process remained. User-owned `artifacts/`
remains excluded.

## X06 bounded left-side service opening — 2026-12-28

X06 accepts an optional paired service-opening width and height for the left
side wall opposite the cable exit. The opening is bounded by the generated
panel height and enclosure depth, preserves the enclosure floor and produces
closed STL and millimeter 3MF output. The result reports its side and dimensions
and states that no cover is included. The UI presents the same limitations.

The focused X06 service tests passed 7/7, including paired/dynamic bounds,
closed topology, no-cover reporting, 3MF packaging, source preservation and a
failed oversized request without a result artifact. Cancellation cleanup is
exercised with the new service-access fields. The targeted Rust typed-recipe
test passed 1/1; `cargo fmt --check` passed. Vitest passed 156/156 and
`npm run build` passed with existing OCCT browser externalization and large
chunk warnings. The focused X12 SVG selection passed 15/15, and the shared
font/X14 selection passed 11/11. The full Studio service suite has not yet been
rerun after this X06 change.

The source and UI inventory is `studio-service/meshory/image_tools.py`,
`studio-service/tests/test_service.py`, `src-tauri/src/studio.rs` and
`src/StudioWorkspace.tsx`; X06/E06, catalog, requirements, progress and this
record document the increment. User-owned `artifacts/` remains excluded.
Publication checkpoint: local commit `59629660a9c0b476009b34d7a7f27add057ff95d`
was protected at `refs/codex/recovery-stageb-x06-service-access`, then pushed
normally after fetching `origin` and confirming no remote-only commits. The
local branch, origin and draft PR #1 match at `3f4768e`. The PR body was
updated to the new head and records Windows validation run `52368426851`
passed on source commit `5962966` and Dependency audit run `52368427011`
passed. No run was returned for the later test/register checkpoint. No merge or
production release was performed.

The 7/7 template-specific X06 service selection and typed Rust bridge test
passed, so X06 advances from partial to `Automated validation complete` in the
finite register. The exclusive 92-template counts are now 76 not started, 1
partial and 15 automated-validation complete (0 functionally complete without
automated validation; 0 externally accepted). Subtotals: reference 75 not
started and 2 automated; additional 1 not started, 1 partial and 13 automated.
X06 electrical/hardware, slicer and physical acceptance remain open.

## X12 filled polyline support — 2026-12-28

The shared SVG extrusion engine now accepts filled `polyline` elements and
closes their contour according to SVG fill semantics. Existing fill/fill-rule,
local CSS class, transform and vertex limits continue to apply. Unsupported
stroke-only lines, text, unit-bearing path data and other SVG features remain
rejected.

The focused test was added to the bounded SVG workflow regression and passed
end to end: the class-styled, implicitly closed polyline exports a closed
manifold with expected 20×20×3 mm bounds, and its source SVG remains unchanged.
The complete SVG-focused service selection passed 15/15. The full Studio
service suite has not been rerun after this change.
Publication checkpoint: X12 polyline commit `17df201cfe1e7924a3279f0b521d926a37255f3c`
was protected at `refs/codex/recovery-stageb-x12-polyline` and pushed after
fetching `origin` and confirming no remote-only commits. Local and remote
branches match; draft PR #1 is updated to `17df201`. Hosted Windows validation
and Dependency audit passed on prior head `f97b768`; no run was returned yet
for this X12 commit.

## X14 centered cable notch — 2026-12-28

The phone-stand print recipe now accepts an optional bounded notch width. The
local Manifold difference cuts a centered opening through the front lip into
the slot while preserving a closed mesh and at least 5 mm of stand material on
each side. The UI validates and reports the opening and retains the existing
dimension-only device-fit report. No device, cable, stability or slicer fit is
claimed.

Changed source files: `studio-service/meshory/phone_stand.py`,
`studio-service/meshory/print_primitives.py`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, and `studio-service/tests/test_service.py`.
Changed registers: `docs/STAGE-B-COMPLETION.md`, `docs/TEMPLATE-CATALOG.md`,
and `docs/AI-STUDIO-REQUIREMENTS.md`. `docs/PROGRESS.md` records this
checkpoint. The user-owned untracked `artifacts/` directory was excluded.

Validation on the current working tree: complete `studio-service/tests`
passed 253/253 in 403.09 seconds; `npm test` passed 156/156; `npm run build`
passed with existing OCCT browser externalization and large-chunk warnings;
`cargo fmt -- --check` passed; the targeted Rust phone-stand recipe test
passed 1/1; `git diff --check` passed. The project environment does not include
Ruff. The X14 template remains `Automated validation complete`; device,
connector, stability and representative slicer acceptance remain open.

Commit `4796cb85f6feb2cea31518e01bd781da17694943` was protected at
`refs/codex/recovery-stageb-x14-cable` and pushed to
`codex/meshory-development` after the remote branch was verified at its parent
`17df201cfe1e7924a3279f0b521d926a37255f3c`; no remote-only commits were
present. Draft PR #1 now points to `4796cb8` and its body records the exact
validation. The pull request remains open and unmerged. The earlier denied
`create_blob` route was not used.

## B6-T54 checked line-art flow — 2026-12-28

The local T54 increment is committed as `58908b5` and protected at
`refs/codex/recovery-stageb-t54`. The worker accepts SVG or PNG/JPEG input,
uses the shared bounded vectorizer/parser and Manifold extrusion path, validates
a requested minimum width with 2D offset/restoration plus sampled boundary
deviation, and returns closed STL/3MF with the check report. Generated bridges
below the same width are rejected. T54 remains partial: keychain/plaque/stamp
composition, an interactive path-cleanup editor, slicer and physical print
acceptance remain open.

Public-safe outgoing inventory reviewed for this increment:

- `studio-service/meshory/svg_extrude.py`, `api.py`, `queue.py`,
  `print_gallery.py`
- `studio-service/tests/test_service.py`
- `src-tauri/src/studio.rs`, `src/StudioWorkspace.tsx`,
  `src/StudioWorkspace.test.tsx`
- `docs/AI-STUDIO-ARCHITECTURE.md`, `docs/AI-STUDIO-REQUIREMENTS.md`,
  `docs/MESH-PROCESSING-ENGINES.md`, `docs/STAGE-B-COMPLETION.md`,
  `docs/studio-api.md`, `docs/studio-service.md`, `docs/PROGRESS.md`,
  `docs/SYNC-REVIEW.md`

No generated artifact, local data or credential file is part of the outgoing
set. `artifacts/` remains untracked and excluded. Full service validation
passed 256/256 before the final sample-report/bridge guard refinement; the
final focused SVG/raster selection passed 12/12. Vitest passed 157/157, the
frontend build passed with existing OCCT/chunk warnings, Rust library tests
passed 224 with 8 ignored, Rust formatting, IPC/CAD checks and diff checks
passed. The local branch was at `e53fef9` before the implementation commit;
fetch and inspect remote divergence before the regular non-force publication.
Do not use the previously denied GitHub `create_blob` action. Draft PR #1
remains open and unmerged.

Publication result: a fresh `git fetch origin codex/meshory-development` found
the remote at `e53fef9`, with no remote-only commits (`0` behind, `2` local
commits ahead). The reviewed source and checkpoint were pushed by ordinary
fast-forward to `67f31b9`; no force push or alternate blob route was used. The
draft PR #1 body was updated to the T54 implementation and exact local test
results. Hosted Windows validation run `52391117405` and Dependency audit run
`52391117438` started for `67f31b9` and were still in progress when recorded.

## B6-T55 grayscale relief — 2026-12-28

The validated T55 implementation is `b28e92e`; its progress checkpoint is
`0b1a765`, protected at `refs/codex/recovery-stageb-t55`. The local service
reuses the bounded grayscale height field, writes STL or 3MF, and reports
aspect-preserving dimensions, base thickness, relief amplitude, sampled
surface-height range, maximum configured height, grid and pitch. It is labeled
as deterministic grayscale 2.5D; hidden photo depth is not inferred. T55 stays
partial pending learned depth estimation and external slicer acceptance.

Public-safe outgoing inventory reviewed for this increment:

- `studio-service/meshory/image_tools.py`, `studio-service/meshory/print_gallery.py`
- `studio-service/tests/test_service.py`
- `src/StudioWorkspace.tsx`, `src/StudioWorkspace.test.tsx`
- `docs/AI-STUDIO-ARCHITECTURE.md`, `docs/AI-STUDIO-REQUIREMENTS.md`,
  `docs/MESH-PROCESSING-ENGINES.md`, `docs/STAGE-B-COMPLETION.md`,
  `docs/PROGRESS.md`, `docs/SYNC-REVIEW.md`

Focused service regressions passed 14/14 in 28.91 seconds; Studio UI tests
passed 6/6; the production frontend build passed with the existing OCCT
externalization and large-chunk warnings. IPC/CSP checks passed with 176
commands, 211 literal payloads, 26 typed-helper payloads and no dynamic calls
requiring review. `git diff --check` passed. No Rust or IPC interface changed.
No inferred-depth model, GPU inference, slicer result or physical acceptance is
claimed. The user-owned `artifacts/` directory is untracked and excluded.

Before publication, `git fetch origin` found `origin/codex/meshory-development`
at `d0b7a5a` with 0 remote-only and 2 local commits ahead. The outgoing files
were reviewed and contain no generated artifacts or credentials. Publish only
through the ordinary fast-forward Git workflow; do not use the previously
denied `create_blob` action. Draft PR #1 remains open and unmerged.

## B6 X08 photo bust and X10 multi-bore profile — 2026-12-28

The X08 implementation is committed as `c034ac7` and its measured-output
report as `d2794ca`; X10's one-to-four-bore SVG profile is committed as
`1f60158`. Recovery refs protect X08 at
`refs/codex/recovery-stageb-x08-photo-bust` and X10 at
`refs/codex/recovery-stageb-x10-multibore`. The local branch is three commits
ahead of the last verified remote `9a25180`; fetch and outgoing-history review
must precede publication. PR #1 was last verified open, draft and unmerged at
that cached head.

Reviewed outgoing source/document inventory:

- X08: `studio-service/meshory/photo_bust.py`,
  `studio-service/meshory/generation.py`,
  `studio-service/meshory/triposr_runner.py`,
  `studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
  `studio-service/tests/test_service.py`, `src-tauri/src/studio.rs`,
  `src/StudioWorkspace.tsx`, `src/StudioWorkspace.test.tsx`,
  `docs/AI-STUDIO-ARCHITECTURE.md`, `docs/AI-STUDIO-REQUIREMENTS.md`,
  `docs/STAGE-B-COMPLETION.md`, `docs/TEMPLATE-CATALOG.md`.
- X10: `studio-service/meshory/svg_spacer.py`,
  `studio-service/meshory/print_gallery.py`,
  `studio-service/tests/test_service.py`, `src/StudioWorkspace.tsx`,
  `docs/AI-STUDIO-REQUIREMENTS.md`, `docs/STAGE-B-COMPLETION.md`,
  `docs/TEMPLATE-CATALOG.md`.

Validation: full Studio service suite passed 266/266 in 431.56s. Final X10
multi-bore tests passed 2/2 after that suite had started; X08 adapter/API
tests passed 4/4. Vitest passed 164/164; frontend build passed with existing
OCCT/chunk warnings; IPC checks passed with 179 registered commands, 152
literal frontend commands, 214 literal payloads, 26 typed-helper payloads and
no unresolved dynamic calls. Cargo tests passed 229 plus one event-bus
integration test, with eight environment/benchmark tests ignored; formatting
and diff checks passed.

X08 uses an opt-in TripoSR adapter; the repository and model card identify
MIT licensing. The tested synthetic service path does not establish actual
model inference. X08 remains partial pending real inference and external print
acceptance. X10 remains partial pending STEP input and physical-fit evidence.
No slicer or physical acceptance is claimed. User-owned `artifacts/` and
task-local `.pytest-tmp/` are untracked and excluded from this inventory and
from commits. The previously denied GitHub `create_blob` action is not used.
Complete outgoing tracked-path inventory against the last verified remote:

- docs/AI-STUDIO-ARCHITECTURE.md
- docs/AI-STUDIO-REQUIREMENTS.md
- docs/PROGRESS.md
- docs/STAGE-B-COMPLETION.md
- docs/SYNC-REVIEW.md
- docs/TEMPLATE-CATALOG.md
- src-tauri/src/lib.rs
- src-tauri/src/studio.rs
- src/StudioWorkspace.tsx
- studio-service/meshory/api.py
- studio-service/meshory/generation.py
- studio-service/meshory/photo_bust.py
- studio-service/meshory/print_gallery.py
- studio-service/meshory/queue.py
- studio-service/meshory/svg_spacer.py
- studio-service/meshory/triposr_runner.py
- studio-service/tests/test_service.py

This includes the progress and sync checkpoint itself. No untracked output is
in the outgoing set.

## B5-T24 OBJ↔PLY cross-conversion — 2026-12-28

The local T24/E07 increment adds authenticated durable OBJ→binary PLY and
ASCII/binary PLY→OBJ conversions. Each direction composes existing bounded
format validators and exporters through a temporary binary STL inside a
private temporary directory that is removed on success, failure or
cancellation. Inputs remain unchanged; the result reports the original source
SHA-256, output dimensions and the attributes omitted by the geometry-only
conversion. Convex polygons are triangulated and normals are recomputed.
Materials, texture coordinates, groups and non-XYZ PLY properties are not
preserved. The Processing Center now exposes the new actions and also exposes
the existing OBJ→STL service operation.

Automated validation:

- OBJ↔PLY API regression passed 1/1; the test checks deterministic hashes,
  triangle/vertex counts, source preservation, conversion-loss reporting,
  cancellation cleanup and transform rejection.
- Full Studio service suite passed 267/267 in 398.52s using a fresh pytest
  temp base within the workspace.
- Vitest passed 164/164; npm build passed with existing OCCT externalization
  and chunk-size warnings; IPC/CSP passed (179 registered commands, 152
  literal frontend commands, 214 literal payloads and 26 typed-helper
  payloads, with no unresolved dynamic calls).
- Cargo formatting passed; the focused Rust operation and source-extension
  test passed 1/1. Full Cargo suite was not rerun for this increment.
- The default pytest temp path outside the workspace produced nine WinError 3
  artifact-rename failures in one full run. A previously failing ComfyUI
  upload test passed with workspace-local pytest temp, and the full suite
  passed on the same workspace-local approach.

T24 remains partial: support is limited to the existing bounded OBJ and PLY
subsets; material/texture/non-XYZ attribute preservation, additional schemas,
GLB conversion and external DCC interoperability remain open.
Fresh fetch found no remote-only commits and one local T24 source commit.
The public-safe inventory and credential/private-key scan were reviewed; no
matches or sensitive-looking paths were found. The ordinary fast-forward push
advanced the branch from ac677ef to 7d8f07a. PR #1 was updated and remains open,
draft and unmerged. Windows validation run 52428979390 is in progress and
Dependency audit run 52428979381 is queued for 7d8f07a.
The outgoing tracked inventory excludes user-owned artifacts/ and task-local
.pytest-tmp/.

Outgoing tracked-path inventory for the local T24 increment:

- docs/AI-STUDIO-REQUIREMENTS.md
- docs/MESH-PROCESSING-ENGINES.md
- docs/PROGRESS.md
- docs/STAGE-B-COMPLETION.md
- docs/SYNC-REVIEW.md
- docs/studio-api.md
- src-tauri/src/studio.rs
- src/StudioWorkspace.tsx
- studio-service/meshory/api.py
- studio-service/meshory/mesh_convert.py
- studio-service/meshory/queue.py
- studio-service/tests/test_service.py

Generated pytest data remains in the excluded task-local .pytest-tmp directory;
user artifacts remain excluded. Nothing from either untracked directory is
part of this inventory.

## T20/T21 — mixed-format workflows and retained LOD exports

The local increment extends durable batch and single custom workflows to
validated OBJ/PLY sources using temporary STL conversion, preserves source
artifacts, adds an Automation Studio format picker and batch comparison, and
adds separately scoped save/import controls for each retained LOD. Tauri checks
that an individual LOD checksum appears in the completed job before download.
No user data, library files, protected builds or user-owned artifacts were
changed. `.pytest-tmp/` and `artifacts/` remain untracked and excluded.

Automated validation passed: full Studio service suite 270/270 in 445.61s;
full Cargo suite 230 library tests plus one integration test, with 8 ignored;
the focused LOD export-scope Rust test 1/1; Vitest 166/166; production build;
Cargo formatting; IPC/CSP (179 registered commands, 152 literal frontend
commands, 214 literal payloads, 26 typed-helper payloads and no unresolved
dynamic calls); and `git diff --check`. The build retains existing OCCT browser
externalization and large-chunk warnings. No real external remesher ran, and
no DCC, slicer or physical acceptance is claimed.

One earlier full service run under concurrent Cargo load had a single X05
queue job exceed its 15-second test wait; that test passed in isolation and
the final full service run passed. The latest Cargo target measurement is
11.22 GiB: debug 8.37 GiB, release 2.85 GiB, debug/build 7.18 GiB,
debug/incremental 0.95 GiB, release/build 2.58 GiB, release/bundle 0.02 GiB.
No cleanup ran; usage remains below the 15 GiB review threshold.

Outgoing tracked-path inventory for this increment:

- docs/AI-STUDIO-REQUIREMENTS.md
- docs/MESH-PROCESSING-ENGINES.md
- docs/PROGRESS.md
- docs/STAGE-B-COMPLETION.md
- docs/SYNC-REVIEW.md
- docs/studio-api.md
- src-tauri/src/studio.rs
- src/StudioWorkspace.test.tsx
- src/StudioWorkspace.tsx
- src/style.css
- studio-service/meshory/api.py
- studio-service/meshory/workflows.py
- studio-service/tests/test_service.py

The implementation is committed as `e0956b3` (`feat(studio): add mixed-format
remesh and LOD exports`) and protected by
`refs/codex/recovery-stageb-t20-t21-mixed-formats`. The outgoing inventory
above was reviewed; a credential/private-key pattern scan found no matches.
The branch was fetched with no remote-only commits, and the implementation plus
documentation checkpoint were pushed fast-forward from `7d8f07a` to `4cc8fae`.
PR #1 is updated at `4cc8fae`, remains open/draft/unmerged, and hosted Windows
validation run `52434867271` and Dependency audit run `52434867255` both passed.
The previous GitHub `create_blob` denial was not retried.

## B5-T49 sampled silhouette report — 2026-12-29

Bounded triangle simplification and each retained LOD now report a 96×96
orthographic raster IoU mismatch for each nondegenerate principal-axis view,
plus maximum and mean mismatch. The source/output share a projected frame;
unavailable and degenerate projections return explicit not-computed reasons.
The Processing Center shows direct simplification summaries, batch maximum
mismatch, and each LOD maximum beside its independently retained output. The
measurement is a finite raster estimate; it does not guarantee continuous
silhouette preservation, Hausdorff distance or physical suitability. T49
remains partial because quad output and external DCC comparison remain open.

Validation passed: full Studio service suite `271 passed in 436.72s` before the
final progress-pacing-only adjustment; the affected simplification, mixed
STL/OBJ/PLY batch, workflow and LOD regressions then passed `10/10`. Focused
StudioWorkspace tests passed `15/15`; `npm run build` passed with the existing
OCCT externalization and large-chunk warnings. No real external engine or DCC
was run. `git diff --check` passed and the outgoing credential/private-key
scan found no matches. User-owned `artifacts/` and task `.pytest-tmp/` remain
excluded.

Source commit `c85be21` (`feat(studio): report sampled simplification
silhouettes`) is protected by `refs/codex/recovery-stageb-t49-silhouette-report`.
The reviewed outgoing inventory is the 11 tracked paths listed in this T49
increment. No credential/private-key patterns were found. Origin was freshly
fetched at `4cc8fae` with no remote-only commits. T49 source and the follow-up
status checkpoints were pushed fast-forward, and PR #1 was refreshed on the
development branch, remaining open/draft/unmerged. The latest observed hosted
Windows validation run `52438229580` and Dependency audit run `52438229472` are
in progress. The earlier GitHub `create_blob` denial was not retried.

## B5-T22 geometric segmentation — 2026-12-29

The default exact-edge STL grouping remains compatible. An opt-in mode now
groups adjacent triangles into geometric regions using a winding-corrected
dihedral threshold bounded to 1–90 degrees. A deterministic ZIP manifest
records the mode, angle, source and output triangle totals, per-part hashes and
bounds. The mode reports geometric regions only; semantic object labels remain
unimplemented. The source is preserved.

Validation passed: from `studio-service`,
`pytest -q tests/test_service.py -k segmentation` returned 2 passed and 160
deselected; `cargo test --locked --manifest-path src-tauri/Cargo.toml
segmentation_options_allow_exact_edges_or_a_bounded_crease_angle` passed 1/1;
`npm test -- --run src/StudioWorkspace.test.tsx` passed 16/16; `npm run build`
and `npm run check:ipc` passed; `npm run cargo:fmt` completed; and
`git diff --check` passed. The app build retains existing OCCT externalization
and large-chunk warnings. Routine Cargo output measured 11.22 GiB before and
after validation; it is above the 10 GiB target and below the 15 GiB review
threshold, so no cleanup ran. User-owned `artifacts/` and task `.pytest-tmp/`
remain excluded.

T22 remains partial: semantic labels, broader formats and Windows CI are open.
Source commit `698b37f` is protected by
`refs/codex/recovery-stageb-t22-geometric-segmentation`. The reviewed outgoing
inventory from fetched origin `64dcec4` is exactly: `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/MESH-PROCESSING-ENGINES.md`, `docs/PROGRESS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/SYNC-REVIEW.md`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.test.tsx`, `src/StudioWorkspace.tsx`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
`studio-service/meshory/segmentation.py`, and
`studio-service/tests/test_service.py`. Fetch found no remote-only commits.
The outgoing credential/private-key scan found no matches. The previous GitHub
`create_blob` denial was not retried.
## Stage B P16 photo ornament — 2026-12-29

The P16 photo ornament uses the existing bounded image-relief workflow and
Manifold boolean operations to fuse an integrated hanging loop to the relief.
The loop retains a 4 mm through-hole; the result report identifies the fixed
12 mm outer diameter and 4 mm connector. Source bytes and provenance remain
preserved. The automated mesh checks verify a closed single component, two
contours at the loop section, the open hole, image-dependent relief, expected
bounds and STL/3MF output. No slicer or physical strength test was available.

Validation evidence:

- Focused P16 service selection: 3 passed, 191 deselected, 16.94 seconds.
- Full Studio service suite: 194 passed in 572.43 seconds.
- `npm test`: 176 passed across 42 files. `npm run build` passed with the
  existing OCCT externalization and large-chunk warnings.
- Full locked Cargo suite: 235 unit tests passed, 8 ignored, and 1 event-bus
  integration test passed. Focused P16 native recipe test: 1 passed, 242
  filtered. Rust formatting and Python compileall passed.
- `git diff --check` passed. The outgoing diff was reviewed and scanned for
  common credential markers; no matches were found.

Outgoing source increment `5cc03696d15c1e56c13c504e1c8aa8870e9ed7d2`
(`feat(studio): add validated photo ornament workflow`) is protected by
`refs/codex/recovery-stageb-p16-photo-ornament` and
`refs/codex/recovery-stageb-x10-step-checkpoint`. It changes exactly these ten
tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/TEMPLATE-CATALOG.md
    src-tauri/src/studio.rs
    src/StudioWorkspace.test.tsx
    src/StudioWorkspace.tsx
    studio-service/meshory/image_tools.py
    studio-service/meshory/print_gallery.py
    studio-service/tests/test_service.py

The source commit is one commit ahead of freshly fetched
`origin/codex/meshory-development` at `64ead78`, with no remote-only commits.
The documentation checkpoint is pending. The existing GitHub `create_blob`
denial was not retried. User-owned `artifacts/`, `.pytest-tmp/`, and all
pytest artifact directories remain unchanged and unstaged.

## Stage B P22 bounded tabletop token — 2026-12-29

P22 adds an executable round-token workflow to the existing Printing Studio
and versioned template gallery. It accepts exactly one PNG/JPEG image or a
short selected licensed-font inscription, uses existing circular print
geometry, bounded image relief, Manifold validation and print exports, and
reports measured token bounds. It does not infer hidden character depth or
generate a full 3D character. The register classifies P22 as partially
implemented; full image/description-to-character generation and slicer/physical
acceptance remain open.

Validation evidence:

- Focused P22/gallery service selection: 2 passed, 193 deselected, 16.87s.
- The full Studio service suite ran 305 tests: 304 passed and one existing X05
  report-shape test failed because P22-only design/font fields had also been
  added to X05. The fields were scoped to P22; the affected P22 and X05 service
  selection then passed 3/3, 192 deselected, 24.23s. The complete service
  suite was not rerun after this correction, so it is not recorded as passed.
- `npm test`: 177 passed across 42 files. `npm run build` passed with the
  existing OCCT externalization and large-chunk warnings.
- Full locked Cargo suite: 235 unit tests passed, 8 ignored, and 1 event-bus
  integration test passed. After a final Tauri bridge input guard,
  `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` and the focused
  native print-recipe test passed (1 passed, 242 filtered).
- Python compileall passed before the final report-scope correction; the
  subsequent P22/X05 pytest selection imported and exercised the corrected
  module. `git diff --check` passed. Common credential-marker scan returned no
  matches.

Outgoing source increment `d4eac79f915a958ae3a4902d167ec23286b9bb36`
(`feat(studio): add bounded tabletop character token`) is protected by
`refs/codex/recovery-stageb-p22-token-maker` and
`refs/codex/recovery-stageb-x10-step-checkpoint`. It changes exactly these 11
tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/TEMPLATE-CATALOG.md
    src-tauri/src/studio.rs
    src/StudioWorkspace.test.tsx
    src/StudioWorkspace.tsx
    studio-service/meshory/api.py
    studio-service/meshory/print_gallery.py
    studio-service/meshory/print_primitives.py
    studio-service/tests/test_service.py

The P22 source commit was based directly on published `34489bb`. A fresh fetch
found no remote-only commits; the 11-file source increment and this review
checkpoint were published by a normal fast-forward to `533b5bc`. Windows
validation and Dependency audit are running for that head. User-owned
`artifacts/`, `.pytest-tmp/`, and all pytest artifact directories remain
unchanged and unstaged. The earlier GitHub `create_blob` denial was not
retried.

## Stage B P21 bounded motif composition — 2026-12-29

P21's local deterministic theme parser now combines one or two of its
recognized shallow wall-motif families. Family ordering and reported relief
metrics are stable; requests matching three or more families reject. The
service has no freeform sculptor or provider-backed model path, so unrestricted
prompt sculpting remains incomplete and P21 remains partially implemented.

Validation evidence:

- Focused dice-tray service selection: 6 passed, 190 deselected, 21.08s.
  Coverage includes one-family motif/label jobs, two-family composition,
  three-family rejection, byte-identical repeated STL exports and 3MF route
  packaging.
- Full JavaScript suite: 177 passed across 42 files. `npm run build` passed
  with existing OCCT externalization and large-chunk warnings. Python
  compileall passed.
- Full Cargo validation at the preceding P22 increment passed 235 unit tests,
  8 ignored, plus 1 event-bus integration test. P21 changes do not touch Rust.
- Earlier focused work found a missing `relief_depth_mm` field in the combined
  motif report and an insufficiently specific three-family rejection fixture;
  both were corrected before the passing selection above. `git diff --check`
  passed and the outgoing diff was scanned for common credential markers with
  no matches.

Outgoing source commit `2ef02a94fa6cee1167ce56c51754bb1b02552351`
(`feat(studio): compose bounded dice tray themes`) is protected by
`refs/codex/recovery-stageb-p21-motif-composition` and
`refs/codex/recovery-stageb-x10-step-checkpoint`. It changes exactly these
seven tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/TEMPLATE-CATALOG.md
    src/StudioWorkspace.tsx
    studio-service/meshory/print_primitives.py
    studio-service/tests/test_service.py

This source commit is based directly on published `83640ce`. Docs checkpoint
`add69882626b8375ea0b97da4c8ec4269dc92098` was published by normal fast-forward
from `83640ce`; a final fetch found no remote-only commits. The workflow-run
connector returned no hosted runs for the P21 source or docs commit, so hosted
P21 validation remains unverified here. PR #1 is open, draft and unmerged at
`add6988`. User-owned `artifacts/`, `.pytest-tmp/`, and all pytest artifact
directories remain unchanged and unstaged. The earlier GitHub `create_blob`
denial was not retried.

Source commit `698b37f` and sync checkpoint `b2b6961` were pushed fast-forward
to `codex/meshory-development` after the final fetch and review. Hosted Windows
validation run `52440671074` and Dependency audit run `52440671087` passed for
`b2b6961`. PR #1's description has since been refreshed with T22 and subsequent
T20/T25 evidence; it remains open, draft and unmerged.

## T20/T25 cross-format custom workflow repair — 2026-12-29

Automation Studio now enables a single custom workflow only when the selected
model format matches its STL/OBJ/PLY source-format control. Built-in templates
remain STL-only. This restores the UI route to existing bounded OBJ/PLY
conversion and workflow execution. T25 repair now has end-to-end service
regressions for open OBJ and PLY tetrahedra: each converts to STL, caps its
simple planar opening, passes manifold reinspection and preserves the uploaded
source bytes. T25 remains partial for broad topology repair, other formats and
representative slicer acceptance.

Validation passed: from `studio-service`,
`.\.venv\Scripts\python.exe -m pytest -q tests/test_service.py -k
conservative_repair_workflow --basetemp ..\.pytest-tmp\t25-format-repair`
returned 2 passed and 162 deselected in 6.21s. `npm test -- --run
src/StudioWorkspace.test.tsx` passed 17/17. `npm run build` passed with the
existing OCCT externalization and large-chunk warnings. `git diff --check`
passed. The repository venv supplied pytest; the bare `pytest` command was not
on this shell's PATH.

Source commit `039c999` is protected by
`refs/codex/recovery-stageb-t25-cross-format-repair`. The reviewed inventory
from fetched origin `867f1e4` was exactly `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/MESH-PROCESSING-ENGINES.md`, `docs/PROGRESS.md`,
`docs/STAGE-B-COMPLETION.md`, `docs/SYNC-REVIEW.md`,
`src/StudioWorkspace.test.tsx`, `src/StudioWorkspace.tsx`, and
`studio-service/tests/test_service.py`. Fetch found no remote-only commits;
`git diff --check` passed; the outgoing credential/private-key scan had no
matches. Commit `039c999` was pushed fast-forward and PR #1's description was
refreshed. Windows validation run `52441983462` and Dependency audit run
`52441983459` are in progress for the source head; hosted results are not yet
available.

## B5-T22 supported OBJ/PLY segmentation — 2026-12-29

The direct segmentation operation now accepts STL, OBJ or PLY model assets.
OBJ/PLY uses the existing bounded T24 converter, verifies the uploaded digest,
removes its temporary STL after processing, and records source format/hash,
converted-geometry hash, triangle count and byte sizes in both the result and
manifest. Exact-edge and angle-bounded region modes work on the converted
geometry. The UI and Tauri path checks expose only these supported formats.
Semantic object labels and additional formats remain open.

Validation passed: from `studio-service`,
`.\.venv\Scripts\python.exe -m pytest -q tests/test_service.py -k
"segmentation_exports or geometric_segmentation" --basetemp
..\.pytest-tmp\t22-cross-format-retry` returned 4 passed and 162 deselected
in 12.53s. `cargo test --locked --manifest-path src-tauri/Cargo.toml
segmentation_source_paths_accept_only_stl_obj_and_ply` passed 1/1.
`npm test -- --run src/StudioWorkspace.test.tsx` passed 18/18;
`npm run build` and `npm run check:ipc` passed; `cargo fmt --manifest-path
src-tauri/Cargo.toml -- --check` passed. Existing OCCT externalization and
large-chunk build warnings remain.

Source commit `2de4ff1` is protected by
`refs/codex/recovery-stageb-t22-cross-format-segmentation`. The reviewed
outgoing inventory from fetched origin `71c88e7` was exactly
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/MESH-PROCESSING-ENGINES.md`,
`docs/PROGRESS.md`, `docs/STAGE-B-COMPLETION.md`, `docs/SYNC-REVIEW.md`,
`docs/studio-api.md`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.test.tsx`, `src/StudioWorkspace.tsx`,
`studio-service/meshory/api.py`, `studio-service/meshory/queue.py`,
`studio-service/meshory/segmentation.py`, and
`studio-service/tests/test_service.py`. Fresh fetch found zero remote-only
commits; the outgoing credential/private-key/private-path/private-IP/email
scan found no matches. The source commit was pushed as a fast-forward to
`codex/meshory-development`, and PR #1 was updated at the new head while
remaining open, draft and unmerged. On source head `2de4ff1`, JavaScript and
frontend checks pass; studio-service, backend and Rust runs `52444613514` and
`52444613501` are still in progress.

## B6-T26 circular base report and cross-format regressions — 2026-12-29

The circular base report now gives the actual circumscribed diameter and
radius, separately from the source model's footprint. Rectangular and circular
base workflows are covered for STL, OBJ and PLY. Processing Center displays
the base envelope, model footprint, margin, thickness and joined volume in
source coordinates. Source bytes remain unchanged, and physical/slicer fit
remain external acceptance.

Validation passed from `studio-service`:
`.\.venv\Scripts\python.exe -m pytest -q tests/test_service.py -k
workflow_adds_dimensioned_manifold_print_base --basetemp ..\.pytest-tmp\t26-base-final` returned 6 passed and 165
deselected in 14.84s. `npm test -- --run src/StudioWorkspace.test.tsx` passed
19/19 and `npm run build` passed with existing OCCT browser externalization
and large-chunk warnings. `git diff --check` passed.

Source commit `931376d` is protected by
`refs/codex/recovery-stageb-t26-circular-base-report`. The reviewed outgoing
inventory from fetched origin `f2b4fbf` was exactly
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/MESH-PROCESSING-ENGINES.md`,
`docs/PROGRESS.md`, `docs/STAGE-B-COMPLETION.md`, `docs/studio-api.md`,
`src/StudioWorkspace.test.tsx`, `src/StudioWorkspace.tsx`,
`studio-service/meshory/mesh_base.py`, and
`studio-service/tests/test_service.py`. Fresh fetch found zero remote-only
commits; the outgoing credential/private-key/private-path/private-IP/email
scan found no matches. The commit was pushed as a fast-forward to
`codex/meshory-development` and PR #1 was updated; it remains open, draft and
unmerged. Hosted JavaScript, frontend, studio-service, backend and Rust checks
for `931376d` are queued in runs `52446289368` and `52446289435`.

## T23 exact GLB vertex deduplication — 2026-12-29

Source commit `358d60d33c8104a1764819cf727bda6ec771c479` adds opt-in,
lossless exact vertex deduplication for the bounded static/untextured GLB
triangle subset. It remaps triangle indices, reports the exact byte and vertex
counts with `visual_error: 0`, preserves source artifacts, and isolates
unsupported or malformed ZIP members. Lossy simplification, visual-tolerance
settings, animation/skinning/texture support and broad GLB interoperability
remain out of scope for this increment.

Focused validation passed:

- From `studio-service`, `.\.venv\Scripts\python.exe -m pytest -q
  tests/test_service.py -k glb_batch --basetemp
  ..\.pytest-tmp\t23-glb-dedup-final`: 6 passed, 166 deselected.
- The fixture proves every emitted vertex attribute and expanded triangle are
  byte/value exact, equal-position vertices with different normals remain
  distinct, animation and malformed-node members fail independently, and the
  uploaded source archive remains unchanged.
- The recovered X12 relative-unit, CSS-class and extrusion selection passed
  3/3 (169 deselected).
- `npm test -- --run src/StudioWorkspace.test.tsx`: 20/20 passed.
- `npm run build`: passed with the existing OCCT browser-externalization and
  large-chunk warnings. `npm run check:ipc` passed (179 commands, 152 literal
  frontend commands, 214 literal payloads, 26 typed-helper payloads, no
  dynamic calls). Cargo formatting passed and the targeted segmentation
  `EditOptions` Rust test passed 1/1.
- `git diff --check` and staged `git diff --cached --check` passed.

The source commit is protected by
`refs/codex/recovery-stageb-t23-exact-glb-dedup`. Before publication, a fresh
fetch found no remote-only commits and exactly one outgoing commit over
`d3eabdb`. The outgoing file inventory was exactly:

```text
docs/AI-STUDIO-REQUIREMENTS.md
docs/MESH-PROCESSING-ENGINES.md
docs/PROGRESS.md
docs/STAGE-B-COMPLETION.md
docs/studio-api.md
src-tauri/src/studio.rs
src/StudioWorkspace.test.tsx
src/StudioWorkspace.tsx
studio-service/meshory/api.py
studio-service/meshory/glb_batch.py
studio-service/meshory/glb_geometry.py
studio-service/meshory/queue.py
studio-service/tests/test_service.py
```

The outgoing credential, private-key, private-path, private-IP and email scan
found zero matches. Commit `358d60d` was pushed as a fast-forward from
`d3eabdb` to `codex/meshory-development`. PR #1 was updated at that source
head and remains open, draft and unmerged. Hosted JavaScript, frontend,
studio-service, backend and Rust checks were in progress in runs
`52450017251` and `52450017187` at the last query. User-owned untracked
`artifacts/` and `.pytest-tmp/` were preserved and excluded from the outgoing
inventory.

## Stage B P21 bounded dice tray — 2026-12-29

P21 now generates one closed, bounded Manifold tray with 1–4 compartments on
each axis, validated walls/floor/cavity dimensions, and optional raised or
recessed text using the existing explicit-license font engine. The UI and
typed Tauri recipe preserve the same parameter bounds. The entry remains
partially implemented: the reference's theme-to-geometry behavior and physical
or slicer acceptance are not claimed.

Validation completed before this review entry:

- From `studio-service/`: `.\.venv\Scripts\python.exe -m pytest -q
  tests/test_service.py -k dice_tray --basetemp ..\.pytest-tmp\p21-dice-tray-final`:
  3 passed, 172 deselected.
- `npm test -- --run src/StudioWorkspace.test.tsx`: 21/21 passed.
- `cargo test --locked --manifest-path src-tauri/Cargo.toml
  dice_tray_recipe_matches_service_bounds_and_preserves_font_selection`:
  1 passed, 241 filtered.
- `cargo fmt --check`, `npm run check:ipc`, and `npm run build` passed. The
  frontend build retains the existing OCCT externalization and large-chunk
  warnings.
- `git diff --check` passed. Untracked user `artifacts/` and `.pytest-tmp/`
  are preserved and excluded.

Planned outgoing file inventory for the local P21 source and register update:

```text
docs/AI-STUDIO-REQUIREMENTS.md
docs/MESH-PROCESSING-ENGINES.md
docs/PROGRESS.md
docs/STAGE-B-COMPLETION.md
docs/SYNC-REVIEW.md
docs/TEMPLATE-CATALOG.md
src-tauri/src/studio.rs
src/StudioWorkspace.test.tsx
src/StudioWorkspace.tsx
studio-service/meshory/print_gallery.py
studio-service/meshory/print_primitives.py
studio-service/tests/test_service.py
```

Before publication, a fresh fetch found no remote-only commits and one outgoing
commit over `e646b3c`. The staged file set matched the inventory above. The
outgoing credential, private-key, private-path, private-IP and email scan found
zero matches. Commit `c5dcd3c` was pushed as a fast-forward to
`codex/meshory-development`; PR #1 was updated at that head and remains open,
draft and unmerged. Hosted Windows validation and dependency audit runs
`52453125507` and `52453125600` are in progress. No production release or merge
is requested.

Register reconciliation during the next-work audit counted all 92 individual
template rows and compared each catalog state with the completion register and
automated evidence. The catalog had marked P11, X07 and X13 partial only
because external lighting, slicer or physical acceptance remains open, while
the completion register already classified them as automated-validation
complete. Focused tests passed 23/23 across the P11, X07, X13, X03-font and
X14 stand paths. After correcting those labels, the current exclusive counts
are 74 Not started, 3 Partially implemented, 15 Automated validation complete,
and 0 in each other class. Reference subtotals are 74 not started, 1 partial
and 2 automated; additional subtotals are 0 not started, 2 partial and 13
automated. The partial rows are P21, X08 and X10. Physical and slicer evidence
remains separate and open.

## X12 absolute and relative closed-path commands — 2026-12-29

The shared bounded SVG parser now accepts lowercase relative move, line,
horizontal, vertical, quadratic, cubic and arc commands in closed paths, in
addition to the existing uppercase absolute commands. Relative point groups
are accumulated from the current point; arc radii, rotation and flags retain
their SVG absolute semantics. Cumulative coordinates remain subject to the
existing finite coordinate limit. Open paths, multiple subpaths, unit-bearing
path tokens, SVG line elements and text are still rejected.

Validation:

- From `studio-service/`, `.\.venv\Scripts\python.exe -m pytest -q
  tests/test_service.py -k svg --basetemp
  ..\.pytest-tmp\x12-svg-relative-regressions-final` passed 18/18, 158
  deselected. This includes the direct absolute/relative line, quadratic,
  cubic and arc equivalence test plus rejection of accumulated coordinates
  beyond the parser limit. `.\.venv\Scripts\python.exe -m compileall -q
  meshory/svg_extrude.py tests/test_service.py` passed.
- The adjacent font/phone and printing-template audit passed 23/23 before this
  parser change; no font or phone-stand implementation was duplicated.

Candidate outgoing file inventory for the SVG source, tests and reconciled
template register:

```text
docs/AI-STUDIO-REQUIREMENTS.md
docs/MESH-PROCESSING-ENGINES.md
docs/PROGRESS.md
docs/STAGE-B-COMPLETION.md
docs/SYNC-REVIEW.md
docs/TEMPLATE-CATALOG.md
studio-service/meshory/font_vectors.py
studio-service/meshory/svg_extrude.py
studio-service/tests/test_service.py
```

The source and test passed the focused SVG selection (18/18) and Python
compileall. The outgoing scan found no credential-shaped values, private keys,
private email addresses or private-network addresses in the listed files; the
untracked user `artifacts/` and `.pytest-tmp/` directories were excluded. A
final pre-publication fetch found no remote-only commits. Commit `4f70180` is
protected by `refs/codex/recovery-stageb-x12-relative-paths`; documentation
checkpoints `936111b` and `c75b7ad` cover the validation and sync-state review.
The final pre-publication fetch found no remote-only commits. P21 remains
published at the prior checkpoint; this
increment does not change the open external slicer,
printer, GPU or X10 STEP acceptance gates.

## P21 gallery expectation CI correction — 2026-12-29

The Windows validation workflow for P21 commit `c5dcd3c9adfa42e9173d6b6f185761114f033f93`
(run `52453125507`) failed in `test_print_gallery_exposes_versioned_schemas`:
the expected gallery ID set omitted `P21`, although the published gallery
correctly returns it. Windows validation for the later X12 head `5fbb041`
failed on the same stale assertion. The dependency audit `52453125600` passed.

The test expectation now includes `P21`. Local validation passed the focused
test 1/1 and the complete Studio service suite 286/286. The fix changes no
runtime behavior. The listed outgoing files are `studio-service/tests/test_service.py`,
`docs/PROGRESS.md` and `docs/SYNC-REVIEW.md`; the full-suite temporary directory
is under the existing untracked user `.pytest-tmp/` directory and is not staged.
The outgoing diff scan found no credential-shaped values, private keys, private
email addresses or private-network addresses. A fresh fetch found no
remote-only commits; the validated fix was published by fast-forward as
`d2fb295`.

## X12 bounded stroked SVG lines — 2026-12-29

The shared SVG parser now converts a direct `<line>` element with a visible
stroke into a bounded four-point filled contour. Coordinates and stroke width
use the existing viewport/unit handling; root, group and line transforms apply
to the resulting contour. The supported line cap is SVG's default butt cap.
Inline/class CSS still accepts only fill and fill-rule; stroke CSS, dashes,
joins and other stroke effects remain rejected. A missing/none/external stroke,
zero-length segment, or width outside `(0, 500]` is rejected. Filled shapes
with `fill="none"` remain invalid.

Validation: the two new parser/integration tests passed 2/2; the complete SVG
focused selection passed 20/20 (158 deselected), including relative paths and
CSS classes; Python compileall passed. The service integration verifies closed
manifold output with an exact `[80, 6, 3]` mm envelope. The full Studio service
suite had passed 286/286 after the separate P21 gallery expectation fix.

Outgoing tracked files:

```text
docs/AI-STUDIO-REQUIREMENTS.md
docs/MESH-PROCESSING-ENGINES.md
docs/PROGRESS.md
docs/STAGE-B-COMPLETION.md
docs/SYNC-REVIEW.md
docs/TEMPLATE-CATALOG.md
studio-service/meshory/svg_extrude.py
studio-service/tests/test_service.py
```

The X12 line implementation and listed docs were committed at `4dd2b42`,
protected by `refs/codex/recovery-stageb-x12-line-strokes`, and published in
documentation checkpoint `19d91b4` after a clean final fetch and outgoing
content scan. The P21 gallery expectation fix is
published at `d2fb295`; Windows validation run `52458106586` and dependency
audit run `52458106464` both passed.

## X12 licensed SVG text contours — 2026-12-29

X12/T27 now accept one bounded SVG `<text>` run with x/y, font-size, text-anchor,
font-family and font-weight attributes. Families resolve only to bundled
Aileron Regular or IBM Plex Sans weights from the shared licensed font
catalog. Font size is limited to 4–128 SVG user units; anchors are start,
middle or end. The 4× rasterized licensed glyphs are simplified into closed
outer/counter contours, use the existing transform and Manifold export path,
and return family, font identifier, license and source in job metadata.
Multiple lines, tspan, broad CSS typography, unsupported families/weights,
font sizes outside bounds and native Bézier glyph contours remain unsupported.

Validation: the SVG text integration passed 1/1, checking an IBM Plex Sans
Bold “O” produces one hole, closed manifold output, a 20 mm width and font
license provenance. Invalid family, Aileron weight, anchor, size, fill and
nested tspan cases reject. The complete SVG-focused selection passed 21/21
(158 deselected) and Python compileall passed after those bounds checks. The
full Studio service suite passed 289/289 after initial text integration.
No external font download or model inference is involved.

Commit `3e658fa` contains this reviewed increment and is protected by
`refs/codex/recovery-stageb-x12-licensed-text`. Candidate outgoing files are:

```text
docs/AI-STUDIO-REQUIREMENTS.md
docs/MESH-PROCESSING-ENGINES.md
docs/PROGRESS.md
docs/STAGE-B-COMPLETION.md
docs/SYNC-REVIEW.md
docs/TEMPLATE-CATALOG.md
studio-service/meshory/font_vectors.py
studio-service/meshory/svg_extrude.py
studio-service/tests/test_service.py
```

The source uses only bundled Aileron and IBM Plex Sans assets. The test checks
closed manifold output and font provenance. The diff contains no credentials,
private data, user library assets or generated output.

## P21 bounded outer-wall themes — 2026-12-29

P21 now accepts four finite theme choices: plain, brick grooves, rune marks
and inset panels. Nonplain styles subtract shallow, bounded features from the
exterior walls while preserving the original envelope and positive remaining
wall. The service reports the selected style, exterior surface, cutter count
and maximum relief depth. The existing one-cell font label continues to work
with either raised or recessed geometry. Prompt-driven sculpted themes remain
outside this deterministic theme catalog.

Validation: focused P21 service tests passed 4/4, including the minimum 60 ×
60 × 8 mm tray bounds and all decorated styles. Rust passed 234 tests with 8
ignored; StudioWorkspace passed 21/21, the production frontend build and IPC
checks passed, and `cargo fmt --check --manifest-path src-tauri/Cargo.toml`
passed. Cargo measured 11.22 GiB before and 11.03 GiB after validation; no
cleanup ran.

Outgoing tracked files:

```text
docs/AI-STUDIO-REQUIREMENTS.md
docs/MESH-PROCESSING-ENGINES.md
docs/PROGRESS.md
docs/STAGE-B-COMPLETION.md
docs/SYNC-REVIEW.md
docs/TEMPLATE-CATALOG.md
src-tauri/src/studio.rs
src/StudioWorkspace.test.tsx
src/StudioWorkspace.tsx
studio-service/meshory/print_gallery.py
studio-service/meshory/print_primitives.py
studio-service/tests/test_service.py
```

The outgoing files contain source, synthetic tests and documentation only;
there are no credentials, user library assets, private data or generated
meshes.

Commit `dcd2b3a` contains this increment and is protected by
`refs/codex/recovery-stageb-p21-themed-walls`. The outgoing inventory above
matches the committed change and the working diff was checked for whitespace
errors before commit.

## Stage B X12 bounded SVG line caps and stroke CSS — 2026-12-29

X12/T27 line elements now resolve bounded `stroke`, `stroke-width` and
`stroke-linecap` from SVG attributes, inline style declarations or simple
local class rules. Butt-capped strokes remain the default; square caps extend
by half the stroke width and round caps use a bounded contour. The values
inherit through supported root and group styles, while stroke styling on
filled shapes and text remains rejected. Unsupported declarations, duplicate
inline paint properties, invalid cap names, absent/none stroke, zero-length
lines and widths outside `(0, 500]` still fail closed. Dash patterns and joins
remain unsupported.

Validation: `.venv\Scripts\python.exe -m pytest -q tests\test_service.py -k
svg` passed 22 tests with 159 deselected. The new test checks exact bounds for
all three caps, direct attributes, inline CSS and class CSS, plus rejection of
invalid caps, duplicate properties, unsupported dashes and CSS stroke on a
polygon. The integration case exports a round-cap line as a closed manifold.
Python compileall and `git diff --check` passed. The full Studio service suite
was not rerun for this increment.

Outgoing tracked files:

```text
docs/AI-STUDIO-REQUIREMENTS.md
docs/MESH-PROCESSING-ENGINES.md
docs/STAGE-B-COMPLETION.md
docs/TEMPLATE-CATALOG.md
studio-service/meshory/svg_extrude.py
studio-service/tests/test_service.py
```

Commit `7ff9bfd` contains the source and register changes and is protected by
`refs/codex/recovery-stageb-x12-line-css`. A fresh fetch found no remote-only
commits; the reviewed commit was pushed fast-forward from `2e941da` to
`7ff9bfd`. The commit inventory contains no credential markers, private data,
user library files or generated output. PR #1's draft body was refreshed at
`7ff9bfd`. Windows validation and dependency audit for predecessor `2e941da`
passed; hosted checks for `7ff9bfd` had not appeared when recorded. Untracked
user `artifacts/` and `.pytest-tmp/` were not staged or modified.

## Stage B X12 bounded SVG dash arrays — 2026-12-29

X12/T27 line strokes now accept a restricted `stroke-dasharray` through direct
attributes, inline CSS and simple local classes. Values are positive lengths
from `1e-6` through `1000` user units, with at most 16 input values and a
maximum pattern sum of 4000. Odd value lists repeat to create alternating dash
and gap phases; `none` keeps the stroke solid. One line may emit at most 16
contours, the parser caps dash-loop work at 512 steps, and patterns that cannot
advance at the current line scale reject. For square or round caps, every
pattern gap must exceed stroke width so separate contours do not touch. CSS
stroke-dashoffset and stroke styling on non-line shapes remain unsupported.

Validation: `.venv\Scripts\python.exe -m pytest -q tests\test_service.py -k
svg` passed 23 tests with 159 deselected. Coverage includes class CSS and
comma/space list syntax, odd-list repetition, `none`, exact dash bounds,
invalid and excessive patterns, 16-contour/work bounds, collision rejection
for round caps, non-line rejection, and a round-dash closed-manifold export.
Python compileall and `git diff --check` passed. The full Studio service suite
was not rerun for this parser increment.

Outgoing tracked files:

```text
docs/AI-STUDIO-REQUIREMENTS.md
docs/MESH-PROCESSING-ENGINES.md
docs/STAGE-B-COMPLETION.md
docs/TEMPLATE-CATALOG.md
studio-service/meshory/svg_extrude.py
studio-service/tests/test_service.py
```

Commit `8939ce9` is protected by
`refs/codex/recovery-stageb-x12-dash-arrays`. A fresh fetch found no
remote-only commits; the reviewed source/register increment was pushed
fast-forward from `71b1a8c` to `8939ce9`. Credential-marker scan found none in
the outgoing files. Windows validation run `52470973094` was in progress and
dependency audit run `52470973218` was queued at publication. PR #1 remains
open, draft and unmerged. Untracked user `artifacts/` and `.pytest-tmp/` were
not staged or modified.

## Stage B X12 signed SVG dash offsets — 2026-12-29

The restricted line-stroke subset now accepts signed `stroke-dashoffset`
lengths through direct attributes, inline CSS and local class rules. The
parser normalizes the offset into the repeated dash pattern, including
negative values, following the [W3C SVG 1.1 stroke property
definition](https://www.w3.org/TR/SVG11/painting.html). Offsets are bounded to
±10000 user units; percentage values, multi-value offsets and unsupported
stroke properties reject. An offset has no geometry effect when
`stroke-dasharray` is `none`. Existing dash-length, contour-count, loop-work
and cap-gap bounds remain in force.

Validation: `.venv\Scripts\python.exe -m pytest -q tests\test_service.py -k
svg` passed 23 tests with 159 deselected. Added exact positive `1` and
negative `-1` phase-boundary checks through class CSS and inline style, plus
offset bound/type rejection and `none` behavior. The service integration
continues to export a bounded round-dash line as a closed manifold. Python
compileall and `git diff --check` passed. The full Studio suite was not rerun
for this parser increment.

Outgoing tracked files:

```text
docs/AI-STUDIO-REQUIREMENTS.md
docs/MESH-PROCESSING-ENGINES.md
docs/STAGE-B-COMPLETION.md
docs/TEMPLATE-CATALOG.md
studio-service/meshory/svg_extrude.py
studio-service/tests/test_service.py
```

Commit `a81bc07` is protected by
`refs/codex/recovery-stageb-x12-dash-offset`. It was pushed fast-forward from
`0c2debd` after a fresh fetch found no remote-only commits; the reviewed file
inventory contained no credential markers. Windows validation run
`52472048907` and dependency audit run `52472048838` were in progress at this
checkpoint. PR #1 remains open, draft and unmerged. Untracked user
`artifacts/` and `.pytest-tmp/` were not staged or modified.

## Stage B T23 tolerance-bounded GLB simplification — 2026-12-29

T23 now offers separate exact vertex deduplication and lossy simplification.
The lossy path uses the locked Manifold3D implementation for bounded static,
closed, untextured GLB solids with POSITION-only triangle primitives. A user
sets a maximum surface movement of 0.000001–1000 mesh-local scene units.
Results report reduced triangles and geometry bytes and retain the backend's
movement bound. Unsupported members fail independently; exact deduplication
and lossy simplification cannot be requested together. Source artifacts remain
unchanged. Textures, materials, animation, non-manifold solids, scaled/matrix
transforms and broader GLB interoperability remain unsupported, so T23 stays
partially implemented.

Outgoing tracked files: `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/MESH-PROCESSING-ENGINES.md`, `docs/STAGE-B-COMPLETION.md`,
`src-tauri/src/studio.rs`, `src/StudioWorkspace.test.tsx`,
`src/StudioWorkspace.tsx`, `studio-service/meshory/api.py`,
`studio-service/meshory/glb_batch.py`, `studio-service/meshory/glb_geometry.py`,
`studio-service/meshory/queue.py`, and `studio-service/tests/test_service.py`.
The tracked diff contains no user data, credentials, generated binaries, or
model-library files. Untracked user `artifacts/` and `.pytest-tmp/` remain
unstaged and unchanged.

Validation passed: complete `studio-service/tests/test_service.py` suite
`184 passed in 412.11s` with a repository-local pytest temp root; the focused
T23 selection passed 7/7; Python compileall passed. `npm test -- --run
src/StudioWorkspace.test.tsx` passed 22/22 and `npm run build` passed with
existing OCCT externalization and large-chunk warnings. The new Tauri option
validator test passed, `cargo fmt --check --manifest-path src-tauri/Cargo.toml`
passed, and `git diff --check` passed. The default sandbox-managed pytest temp
path reproduced artifact-upload replace failures; the complete local-temp run
passed. No claim is made for real inference or external viewer acceptance.

Source commit `994bbe9` (`feat(studio): add tolerance-bounded GLB
simplification`) is protected by
`refs/codex/recovery-stageb-t23-glb-simplification`. `994bbe9` and `7778523` were two commits ahead at review time; a fresh fetch
found no remote-only commits. The outgoing diff contained zero known private-
key, GitHub-token or AWS-key markers. Command-specific push review and draft
PR #1 update remain pending. The previous
GitHub `create_blob` denial was not retried. No merge or production release
was performed.
## Stage B X12 percentage dash lengths and offsets — 2026-12-29

SVG stroke dash lengths and signed offsets now accept bounded percentages.
Each percentage resolves against the normalized viewport diagonal
`sqrt((width² + height²) / 2)` from the viewBox or effective viewport. Resolved
values pass the same 1e-6–1000 per-length, 4000 pattern-sum and ±10000 offset
limits as user-unit values. Existing 16-visible-contour and 512-loop-work
bounds remain. Direct attributes, inline CSS and local class rules share the
same parser. This increment closes the percentage dash gap; joins, non-line
strokes, unit-bearing path data and broader SVG support remain open.

Outgoing tracked files: `docs/AI-STUDIO-REQUIREMENTS.md`,
`docs/MESH-PROCESSING-ENGINES.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/TEMPLATE-CATALOG.md`, `studio-service/meshory/svg_extrude.py`, and
`studio-service/tests/test_service.py`. The outgoing review found zero known
private-key, GitHub-token or AWS-key markers. Untracked user `artifacts/` and
`.pytest-tmp/` remain unchanged and unstaged.

Validation passed: focused SVG selection `23 passed, 161 deselected in
44.21s`; complete `tests/test_service.py` suite `184 passed in 415.03s`; Python
compileall and `git diff --check` passed. Percentage tests verify normalized
diagonal math, class CSS and inline phases, over-limit rejection and a
percentage-dashed closed-manifold export. No real slicer or physical print was
performed.

Source commit `7a9e773` (`feat(svg): support percentage dash lengths and
offsets`) is protected by
`refs/codex/recovery-stageb-x12-percent-dashes`. The published base was
`dfe2b84`; fresh fetch, command-specific push review, remote synchronization,
draft PR #1 update and hosted checks are pending. The prior GitHub
`create_blob` denial was not retried.
Publication checkpoint: a fresh fetch found no remote-only commits. Commits
`7a9e773` and `fb7fcb6` were pushed fast-forward from `dfe2b84` to
`codex/meshory-development`. The outgoing source/documentation inventory had
zero known credential markers. PR #1 remains open and draft; its body was
refreshed to head `fb7fcb6`. GitHub reported no push-triggered workflow runs
yet, and the commit status endpoint returned `pending` with zero status
records. Hosted validation remains pending, not passed.

## Stage B X12 stroked open-polyline joins — 2026-12-29

X12/T27 now converts supported open SVG polyline strokes into one bounded
closed contour. Butt, square and round caps combine with miter, bevel and round
joins; miter is the default and uses a fixed 4× limit with bevel fallback.
Direct attributes, inline CSS and restricted local class rules are supported.
Self-intersections, repeated adjacent points, disconnected results, dashed
polyline strokes, and excessive contour/vertex output are rejected. Existing
filled polylines and line-element dash support remain intact. The miter default
and fallback follow the [W3C SVG Strokes specification](https://www.w3.org/TR/svg-strokes/).

Validation passed: focused tests/test_service.py -k svg passed 24/24 with
161 deselected; the full tests/test_service.py suite passed 185/185 in
422.29s; Python compileall and git diff --check passed. Tests compare bevel,
round and miter contour areas and bounds, exercise class and inline CSS, check
acute miter fallback and reject invalid joins, dashed strokes, self-intersection,
duplicate points and excessive dash offsets. An authenticated SVG print job
exported a closed-manifold STL. Slicer and physical acceptance were not run.

Outgoing tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/MESH-PROCESSING-ENGINES.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/SYNC-REVIEW.md
    docs/TEMPLATE-CATALOG.md
    studio-service/meshory/svg_extrude.py
    studio-service/tests/test_service.py

Source commit fddb05adc465286ccdf446ee6c9d89fa3a2b1264
(feat(svg): support bounded polyline stroke joins) is protected by
refs/codex/recovery-stageb-x12-polyline-joins. The reviewed outgoing diff from
a1a437789ec04375cba7d3394285964bbd768dd7 contains the eight tracked files
listed above and no known private-key, GitHub-token or AWS-key markers. The
full service suite's temporary roots are task-owned under
studio-service/.pytest-x12-joins-*; the user-owned repository-root .pytest-tmp/
and artifacts/ remain unstaged and unchanged. A fresh fetch found no
remote-only commits; fddb05a and fb9fdb7 were pushed fast-forward from a1a4377.
The outgoing inventory had no known credential markers. PR #1 remains open,
draft and unmerged with its body refreshed to fb9fdb7. At that head, JavaScript
passed; Rust, frontend, backend and studio-service checks were still in
progress when this checkpoint was written. No merge or release was performed.


## Stage B X12 dashed open-polyline strokes — 2026-12-29

Open SVG polylines now support the same bounded positive dash arrays and signed
offsets as line elements. Dash phase follows cumulative path length across
segments, so a visible dash that crosses a vertex retains the selected miter,
bevel or round join. Butt, square and round caps remain supported; square and
round dash gaps must exceed stroke width. Parsing keeps the 1–16 positive
length, 4000-unit sum, ±10000 offset, 16-contour and 512-step bounds. Direct
attributes, inline CSS and restricted local classes share the parser.
Unsupported, excessive or non-advancing patterns fail without partial output.

Validation passed: focused tests/test_service.py -k svg passed 25/25 with
161 deselected; the complete tests/test_service.py suite passed 186/186 in
426.90s. Python compileall and git diff --check passed. Regression coverage
checks a dash that crosses a mitered turn, percentage dash lengths and offsets
through class and inline CSS, round caps and joins, contour limits, invalid
patterns, and authenticated STL output with closed-manifold geometry. No
slicer or physical print was run.

Outgoing tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/MESH-PROCESSING-ENGINES.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/SYNC-REVIEW.md
    docs/TEMPLATE-CATALOG.md
    studio-service/meshory/svg_extrude.py
    studio-service/tests/test_service.py

Source commit 7be183e02f85e860758200e1d0daf151f87ecc15
(feat(svg): support bounded polyline dashes) is protected by
refs/codex/recovery-stageb-x12-dashed-polyline. The outgoing diff from
fa0f08156b6e6acf42a7db667f768738b962a851 contains the eight tracked files
listed above and no known private-key, GitHub-token or AWS-key markers. The
previous head fa0f081 passed all five hosted checks and PR #1 was current at
that head. Fresh fetch, divergence review, push, PR refresh and new hosted
checks remain pending. User artifacts/ and .pytest-tmp/ remain unstaged and
unchanged.


## Stage B X12 solid closed-shape outlines — 2026-12-29

The SVG extrusion parser now supports solid stroke outlines for closed
polygons, paths, rectangles, circles and ellipses. A locked Manifold3D
CrossSection offset expands and contracts each contour by half the stroke width;
their difference forms the outline ring, preserving the inner contour for
downstream hole detection. Miter, bevel and round joins use bounded 2D
operations, with a fixed 4× miter limit. The parser rejects self-intersecting
closed contours, dashed closed strokes, visible fill combined with stroke,
invalid joins and contour/vertex output beyond its limits.

Validation passed: focused tests/test_service.py -k svg passed 26/26 with
161 deselected; the complete tests/test_service.py suite passed 187/187 in
420.13s. Python compileall and git diff --check passed. Coverage includes
rectangles, polygons, circles, ellipses and closed paths, CSS class styling,
exact outer/inner bounds, invalid composition, self-intersection rejection
and authenticated STL output with closed-manifold geometry. No slicer or
physical print was run.

Outgoing tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/MESH-PROCESSING-ENGINES.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/SYNC-REVIEW.md
    docs/TEMPLATE-CATALOG.md
    studio-service/meshory/svg_extrude.py
    studio-service/tests/test_service.py

Source commit 335b4c14a730c2cf64468a048af54d2bca130938
(feat(svg): support solid closed-shape strokes) is protected by
refs/codex/recovery-stageb-x12-closed-shape-strokes. The outgoing diff from
af4c4ede636d9ec3991a9a99f4edab8a815b7dbc contains the eight tracked files
listed above and no known private-key, GitHub-token or AWS-key markers. The
previous head af4c4ed passed all five hosted checks and PR #1 was current at
that head. A fresh fetch found no remote-only commits; 335b4c1 and 3cab1c4 were
pushed fast-forward from af4c4ed. The outgoing inventory had no known
credential markers. PR #1 remains open, draft and unmerged with its body
refreshed to 3cab1c4. The check-diagnostics query returned no hosted checks for
that head yet. User artifacts/ and .pytest-tmp/ remain unstaged and unchanged.


## Stage B X12 unit-bearing SVG path coordinates — 2026-12-29

SVG path data now accepts bounded unit suffixes on coordinate-bearing
arguments: px, in, cm, mm, pt, pc, q, %, em, ex and rem. Absolute percentage
coordinates include the viewBox origin; relative percentages use the x/y
extent for their axis. The conversion applies to M/L/H/V, quadratic/cubic
control and endpoint coordinates, and elliptical-arc radii/endpoints. Arc
rotation and flags remain numeric. Unsupported units and malformed token
sequences reject, while the existing 2,048-token, 256-flattened-vertex and
1,000,000-coordinate bounds remain.

Validation passed: focused tests/test_service.py -k svg passed 27/27 with
161 deselected; the complete tests/test_service.py suite passed 188/188 in
422.99s. Python compileall and git diff --check passed. Tests verify inch and
millimeter conversion, relative em/ex/rem, viewBox-origin percentages, cubic
controls, arc radii, invalid units and an authenticated closed-manifold STL
export. No slicer or physical print was run.

Outgoing tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/MESH-PROCESSING-ENGINES.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/SYNC-REVIEW.md
    docs/TEMPLATE-CATALOG.md
    studio-service/meshory/svg_extrude.py
    studio-service/tests/test_service.py

The path-unit source and register changes are committed as
40a043fe6fe2e2c9b9e224ffc37494e9e304f5a7 and protected by
refs/codex/recovery-stageb-x12-path-units. This implementation commit is one
commit ahead of published 787bbc5; the checkpoint update is pending. No push
attempt has been made for this increment. User artifacts/, .pytest-tmp/ and the
pytest artifact directories remain unstaged and unchanged. The earlier GitHub
create_blob denial was not retried.

## Stage B X03/X04/T28 multiline licensed text — 2026-12-29

The shared text mask engine now lays out up to four centered lines for X03
Nameplate, X04 Multicolor Wall Sign and T28 Font to 3D. Each line is limited
to 24 supported characters, the complete mask is fitted to requested width and
depth, invalid/empty/overlong lines are rejected, and the result reports line
count with the selected font ID/family/license. The existing Aileron CC0 and
IBM Plex Sans OFL catalog and selected-font glyph checks remain in use. No
font asset or dependency was added. Native Tauri recipe validation and the
studio UI use the same line/character bounds.

Validation evidence:

- The first focused command used the long Windows app-container `$env:TEMP`
  path and failed while atomically publishing test output with `WinError 3`;
  no assertion failed. Re-running with a fresh short repository-local temp
  root passed the six selected tests: 6 passed, 183 deselected, 19.08s.
- Complete `studio-service/tests/test_service.py` passed 189/189 in 419.13s
  using `studio-service/.pytest-x03-multiline-full`.
- `npm test`: 174 passed across 42 files. `npm run build` passed; Vite emitted
  existing `occt-import-js` browser externalization and large-chunk warnings.
- Focused native recipe check passed: `cargo test --locked --manifest-path
  src-tauri/Cargo.toml --lib
  licensed_font_recipes_accept_unicode_and_preserve_selected_font` — 1
  passed, 242 filtered. `cargo fmt --manifest-path src-tauri/Cargo.toml --
  --check`, Python compileall and `git diff --check` passed.

Outgoing source increment, commit
793b95438b2dc0727af5b9174959fe4216787ab8 (`feat(fonts): support bounded
multiline print lettering`), is protected by
`refs/codex/recovery-stageb-multiline-fonts`. It changes the following 13
tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/MESH-PROCESSING-ENGINES.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/TEMPLATE-CATALOG.md
    src-tauri/src/studio.rs
    src/StudioWorkspace.tsx
    studio-service/meshory/font_masks.py
    studio-service/meshory/multicolor_sign.py
    studio-service/meshory/nameplate.py
    studio-service/meshory/print_primitives.py
    studio-service/meshory/text_geometry.py
    studio-service/tests/test_service.py

This source commit is one commit ahead of the published e68aef8; the live
documentation checkpoint is pending. No push has been attempted yet. A fresh
fetch and safe outgoing diff/credential-marker review are required before
publication. User-owned artifacts/ and `.pytest-tmp/`, along with all existing
pytest directories, remain unchanged and unstaged. The earlier GitHub
`create_blob` denial was not retried.

## Stage B X10 multi-bore STEP measurements — 2026-12-29

X10 now measures one to four circular through-bores from the bounded STEP
mesh. The service requires the same bore count at both near-end checks and all
five interior Z sections, matches section contours without depending on their
returned order, and reports per-bore diameter, center, axis shift and the
minimum outer or between-bore wall. Detected nominal-size mismatches reject.
Ambiguous assignments, non-circular/tapered profiles and changed section
counts remain explicitly unverified. STEP measurements remain tessellation
estimates, and X10 remains partial pending broader profile interpretation and
real-part, slicer and physical-fit acceptance.

Validation evidence:

- Complete Studio service suite passed 198/198 in 478.09s before the final
  stable-order correction and four-bore fixture refinement.
- The final focused STEP selection passed 4/4 (194 deselected, 13.42s),
  covering the locked single-bore STEP fixture, a maximum-four-bore synthetic
  Manifold section fixture, mismatch rejection and ambiguous contour matching.
  An initial four-bore assertion exposed unstable ordering among nearly equal
  X coordinates; output ordering now rounds centers to six decimal places
  before sorting, and the final assertion also checks measured geometry without
  depending on raw contour order.
- Focused `src/StudioWorkspace.test.tsx` passed 25/25. `npm run build` passed;
  Vite retained the existing OCCT browser-externalization and large-chunk
  warnings. Rust files were unchanged.
- `git diff --check` passed. The common credential-marker scan found no
  matches in the outgoing diff.

Outgoing tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/SYNC-REVIEW.md
    docs/TEMPLATE-CATALOG.md
    src/StudioWorkspace.test.tsx
    src/StudioWorkspace.tsx
    studio-service/meshory/step_spacer.py
    studio-service/tests/test_service.py

Source commit `7a842a0` (`feat(studio): measure multiple STEP spacer bores`)
is protected by `refs/codex/recovery-stageb-x10-multibore`. Docs checkpoint
`67727fc293056e49c8f923fc06fef0d90d11205a` was published by normal fast-forward
from `51aedaf` after a fresh fetch found no remote-only commits. The workflow
connector returned no hosted runs for either X10 commit; hosted X10 validation
is unverified here. User-owned `artifacts/`, `.pytest-tmp/`, and all prior
pytest directories remain untouched and unstaged. The earlier GitHub
`create_blob` denial was not retried.

## Stage B B4/B13 checked intermediate workflow STL outputs — 2026-12-29

The Processing Center now lists unique earlier STL outputs from completed
workflow steps and offers a saved copy or import into the Model Library for
inspection. The final output stays in its existing action, and LOD levels keep
their existing export table. The Rust bridge accepts an intermediate digest
only when it belongs to that completed workflow (including declared LOD
artifacts), downloads it through the authenticated worker, enforces the
64 MiB bound and verifies SHA-256 before save/import. OBJ, image previews,
direct comparison and rerunning selected steps remain open. B4/B13 remain
partial; T41 advances to partial. Template classifications are unchanged at
71 not started / 4 partial / 17 automated. Tool classifications are 44 not
started / 15 partial / 1 automated.

Validation evidence:

- Focused `src/StudioWorkspace.test.tsx` passed 26/26. Coverage verifies valid
  unique STL intermediates are listed, while duplicate hashes, skipped nodes,
  final outputs, LOD outputs and OBJ outputs are excluded from the new table.
- Focused Rust membership test passed 1/1 (242 filtered), including direct
  workflow STL outputs, LOD artifacts, non-STL rejection and unrelated-job
  rejection. `cargo fmt --check` passed.
- `npm run build` passed with the existing OCCT browser-externalization and
  large-chunk warnings. No service code changed in this increment.
- `git diff --check` passed. The common credential-marker scan found no
  matches in the outgoing source diff.

Outgoing tracked files:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    docs/SYNC-REVIEW.md
    src-tauri/src/studio.rs
    src/StudioWorkspace.test.tsx
    src/StudioWorkspace.tsx

Source commit `5d3faf7` is protected by
`refs/codex/recovery-stageb-workflow-step-artifacts`; it was published in
checkpoint `5e46181` by normal fast-forward. User-owned `artifacts/`, `.pytest-tmp/`, and all prior pytest
directories remain untouched and unstaged. The earlier GitHub `create_blob`
denial was not retried.

## Stage B B6 X12 bounded dashed closed-shape SVG strokes — 2026-12-29

The checked-in X12 parser already had the recovered restricted class CSS and
relative-unit behavior. The focused class-CSS and viewport-unit selection
passed 2/2. This increment extends its shared stroke engine to dashed closed
rectangles, circles, ellipses, polygons and paths. Closed contours retain dash
phase across the source seam, honor local class CSS plus percentage lengths and
signed offsets, and produce bounded 2D unions before extrusion. Patterns with
more than 16 visible contours or closed-shape gaps no wider than stroke width
are rejected. X12 remains automated-validation complete; external slicer and
physical acceptance remain open.

Validation evidence:

- From `studio-service/`, `.\.venv\Scripts\python.exe -m pytest -q
  tests/test_service.py -k "svg_" --basetemp=.pytest-x12-svg-dashed-closed-verified`
  passed 27/27 in 49.52 seconds. Coverage includes the recovered
  CSS/relative-unit paths, all five closed-shape dash consumers, seam crossing,
  percentage CSS values, signed offsets, contour/work bounds, gap rejection and
  closed-manifold STL export.
- `git diff --check` and the common credential-marker scan passed for the
  outgoing source changes. No service fixture or user artifact was staged.

Source commit `fbc354e` is protected by
`refs/codex/recovery-stageb-x12-closed-dashes`. A fresh fetch found the remote
branch at `89f8abb` with no remote-only commits; local source commits
`5d3faf7` and `fbc354e` were two commits ahead before this docs checkpoint.
Outgoing tracked files are the four current docs checkpoint files, the three
workflow-output Rust/React files, and `studio-service/meshory/svg_extrude.py`
plus `studio-service/tests/test_service.py`. The earlier GitHub `create_blob`
denial was not retried. Existing `artifacts/`, `.pytest-tmp/`, and all prior
pytest directories remain preserved and unstaged.

The three commits were published at `5e46181` by normal fast-forward. The
workflow-run connector returned no push runs for that head, so hosted checks
are unverified. PR #1 remains open, draft and unmerged; its body update to the
new branch head is pending.

## Stage B B4/B13 selected-step workflow reruns — 2026-12-29

Commit `fa71d78` adds a guarded rerun path for completed durable workflows.
The service rebuilds a one-step workflow from the selected step's recorded
input artifact and stored settings, keeps template provenance, validates that
the persisted step history matches the original request, and refuses skipped
steps and Boolean steps that need two inputs. The Tauri bridge records the new
job's lineage in `studio_runs`. The Processing Center offers supported steps
from completed jobs and discloses that conditional gates are bypassed for the
rerun. Style profiles, Boolean-step editing and broader typed workflow ports
remain open; B4 and B13 remain partial and template classifications do not
change.

Validation evidence:

- From `studio-service/`, the focused pytest selection passed 2/2 (198
  deselected, 3.10s):

      .\.venv\Scripts\python.exe -m pytest -q tests/test_service.py -k "completed_workflow_can_rerun_a_step_from_its_recorded_input or workflow_step_rerun_rejects_skipped_and_two_input_steps" --basetemp=.pytest-b4-rerun-verified
- `npm test -- src/StudioWorkspace.test.tsx` passed 27/27.
- `npm run build` passed with the existing OCCT browser-externalization and
  large-chunk warnings.
- `cargo fmt --check` passed and `cargo test --locked
  workflow_step_ids_match_the_service_path_bounds` passed 1/1 (243 filtered).
- `npm run check:ipc` passed: 180 registered commands, 153 literal frontend
  commands, CSP/capability checks, and 215 literal plus 26 typed-helper payloads.
- `git diff --check` passed. The outgoing diff contained no private-key or
  credential-token marker matches. The full Cargo and service suites were not
  rerun for this increment.

The outgoing tracked inventory is:

    docs/AI-STUDIO-REQUIREMENTS.md
    docs/PROGRESS.md
    docs/STAGE-B-COMPLETION.md
    src-tauri/src/lib.rs
    src-tauri/src/studio.rs
    src/StudioWorkspace.test.tsx
    src/StudioWorkspace.tsx
    studio-service/meshory/api.py
    studio-service/meshory/workflows.py
    studio-service/tests/test_service.py

The source checkpoint is protected by
`refs/codex/recovery-stageb-b4-step-reruns`. A fetch found no remote-only
commits; normal fast-forward published `fa71d78`, and local and remote heads
now match. PR #1's body was updated to that head and it remains open, draft and
unmerged. The workflow-run connector returned no push runs or combined statuses
for `fa71d78`, so hosted validation is unverified. Existing `artifacts/`,
`.pytest-tmp/`, and all pytest basetemp directories, including
`.pytest-b4-rerun-verified/`, remain preserved and unstaged. The earlier GitHub
`create_blob` denial was not retried.

## Stage B B13 local generation style profiles — 2026-12-29

Commit `4724e21` adds bounded reusable generation profiles to local catalog
settings. The profile schema is versioned; the desktop rejects invalid IDs,
duplicates, oversized suffixes, control characters, and total storage beyond
the configured limits. Local ComfyUI text-to-image and text-to-3D requests can
append positive and negative style suffixes. The selected profile and resolved
generation recipe are persisted in job provenance. Profile editing remains
available when no text provider is configured. B13 and B7 remain partial; the
template classifications do not change.

Validation evidence:

- `npm test -- src/StudioWorkspace.test.tsx` passed 28/28.
- `npm run build` passed with existing OCCT browser-externalization and
  large-chunk warnings.
- `cargo fmt --check` passed; `cargo test --locked style_profile` passed 3/3
  with 244 filtered.
- `npm run check:ipc` passed with 181 registered commands, 154 literal
  frontend commands, CSP/capability checks, and 218 literal plus 26 typed
  helper payloads.
- The focused B4/B13 selected-step service tests passed 2/2 in the preceding
  increment. Full Cargo and service suites were not rerun for profiles.
- `git diff --cached --check` passed. The eight-file outgoing source/docs
  inventory contained no known private-key or credential-token markers.

The source commit is protected by
`refs/codex/recovery-stageb-b13-style-profiles`. Fetch found remote head
`e5a19fc` with no remote-only commits. Normal fast-forward published
`4724e21`; local and remote now match. PR #1's body was refreshed and remains
open, draft, and unmerged. GitHub returned no push runs or combined statuses
for `4724e21`, so hosted validation is unverified. Existing user artifacts and
all pytest directories remain preserved and unstaged. The earlier GitHub
`create_blob` denial was not retried.

## Stage B P22 optional full-character generation — 2026-12-29

Commit `7052e0d` adds a P22 image-to-3D path through the existing opt-in
TripoSR adapter. The generated watertight mesh is dimensioned and fused to a
bounded round token base. STL and 3MF outputs retain the source digest and
record template, device and seed provenance; results explicitly report that
source color and texture are not retained. Existing grayscale image-relief and
licensed-font inscription paths remain available. P22 stays partially
implemented because the model has not run in this environment and slicer and
physical acceptance remain open.

Validation evidence:

- From `studio-service/`, the focused selection passed 6/6 (196 deselected,
  17.14s):

      .\.venv\Scripts\python.exe -m pytest -q tests/test_service.py -k "token or photo_generation or photo_bust_reports_provider_unavailable" --basetemp=.pytest-p22-final-focused
- `npm test -- src/StudioWorkspace.test.tsx` passed 29/29.
- `npm run build` passed with the existing OCCT browser-externalization and
  large-chunk warnings.
- `cargo fmt --check` passed and `cargo test --locked
  photo_generation_defaults_to_x08_and_allows_p22_only` passed 1/1 (247
  filtered).
- `npm run check:ipc` passed with 181 registered commands, 154 literal
  frontend commands, CSP/capability checks, and 218 literal plus 26 typed
  helper payloads.
- The test provider wrote synthetic geometry; no real TripoSR inference ran.
  Full Cargo and Studio service suites were not rerun for this increment.
- `git diff --cached --check` passed. The outgoing 12-file inventory had no
  known private-key or credential-token marker matches.

The source checkpoint is protected by
`refs/codex/recovery-stageb-p22-full-character-token`. Fetch found remote head
`7ee4db6` with no remote-only commits; normal fast-forward published
`7052e0d`. PR #1's body was updated and it remains open, draft and unmerged.
The workflow-run connector returned no push runs or combined statuses for
`7052e0d`, so hosted validation is unverified. The focused pytest output and
all older user artifacts remain preserved and unstaged. The earlier GitHub
`create_blob` denial was not retried.


## X10 STEP cardinal-axis bore inspection — 2026-12-29

X10 now detects stable circular through-bores aligned with source X, Y or Z.
When the bore is measured on X or Y, the inspected solid is reoriented to print
Z before the output triangles are scaled and exported. A regression exposed
that measuring the rotated Manifold solid while exporting the original
triangles produced incorrect envelopes; export now uses the inspected solid.
Ambiguous, arbitrary angled and non-circular bore cases remain unverified.

Validation from `studio-service/`:

- `.\.venv\Scripts\python.exe -m pytest -q tests/test_service.py -k "step_spacer" --basetemp=.pytest-x10-cardinal-bore-axis-final` passed 7/7 (198 deselected, 15.16s).
- `.\.venv\Scripts\python.exe -m pytest -q tests/test_service.py --basetemp=.pytest-x10-cardinal-full` passed 205/205 in 590.97s.
- Both source X/Y/Z synthetic Manifold bore fixtures verify source axis, the
  detected diameter and the closed output envelope. The converter is mocked;
  no external OpenCascade conversion or real STEP file was exercised.

The reviewed source and test files are `studio-service/meshory/step_spacer.py`
and `studio-service/tests/test_service.py`. Register/progress updates are in
`docs/AI-STUDIO-REQUIREMENTS.md`, `docs/TEMPLATE-CATALOG.md`,
`docs/MESH-PROCESSING-ENGINES.md`, `docs/STAGE-B-COMPLETION.md`,
`docs/IMPLEMENTATION-AUDIT.md`, and `docs/PROGRESS.md`. Generated pytest
directories and existing user artifacts remain unstaged and preserved. Source/test commit `2839179` is protected by
`refs/codex/recovery-stageb-x10-cardinal-bore-axis`. Documentation checkpoint
`26061da` is protected by `refs/codex/recovery-stageb-x10-cardinal-bore-docs`.
The final progress/sync docs checkpoint `ac91b2a` is protected by
`refs/codex/recovery-stageb-x10-cardinal-sync-review`. Fetch found remote head
`3587e90` with no remote-only commits. The nine tracked outgoing files were
reviewed for private-key and credential-token markers; none matched. A normal
fast-forward published the three commits through `ac91b2a`, and PR #1's body
was refreshed; it remains open, draft and unmerged. GitHub returned no push
workflow runs and a pending combined status with zero reported statuses for
`ac91b2a`, so hosted validation is unverified.


## X10 oblique STEP bore-axis inference — 2026-12-29

X10 now estimates an oblique axis by clustering bounded unique tessellation
face normals and solving the symmetric 3×3 covariance matrix. Low-confidence
axes and normal sets above the 50,000-direction cap remain unverified. The
existing bore analyzer still must confirm both end openings and stable circular
geometry at five interior sections before reorientation/export.

Validation from `studio-service/`:

- `.\.venv\Scripts\python.exe -m pytest -q tests/test_service.py -k "spacer" --basetemp=.pytest-x10-oblique-verified` passed 14/14 (193 deselected, 31.66s).
- The synthetic matrix includes source X/Y/Z and an oblique cylindrical source
  with scaled closed STL output. An additional rectangular-profile test proves
  normal inference does not depend on a cylindrical exterior and a box control
  produces no candidate axis.
- The STEP converter was mocked; no actual STEP file or OpenCascade conversion
  ran. The full service suite was not rerun; the 205/205 result is from the
  preceding cardinal-axis checkpoint. No physical or slicer acceptance is
  claimed.

Implementation/test commit `d355db3` is protected by
`refs/codex/recovery-stageb-x10-oblique-axis`; docs checkpoint `ce384cb` is
protected by `refs/codex/recovery-stageb-x10-oblique-docs`. Fetch found remote
head `28380da` with no remote-only commits. The nine-file outgoing inventory
passed marker review and was published by normal fast-forward. PR #1 remains
open, draft and unmerged, with its body refreshed for `ce384cb`. GitHub returned
no push workflow runs and pending combined status with zero reported statuses.
Sync-state commit `93ae8af` and docs ref
`refs/codex/recovery-stageb-x10-oblique-published` record that result. No
generated pytest or user artifacts were staged.


## X10 competing bore-axis candidates — 2026-12-29

The normal-based X10 detector now generates and ranks up to eight competing
axis hypotheses from a deterministic sample capped at 128 representatives. A
unique candidate must still pass two end-opening and five interior section
checks. Multiple candidates that pass remain explicitly ambiguous.

Validation from `studio-service/`:

- `.\.venv\Scripts\python.exe -m pytest -q tests/test_service.py -k "spacer" --basetemp=.pytest-x10-competing-axis-focused` passed 15/15 (193 deselected, 32.65s).
- A rotated synthetic composite with two cylindrical exterior axes retains
  both hypotheses; a separate rectangular-profile bore test confirms the
  inferred oblique axis and a plain box yields no axis.
- The STEP converter remained mocked. The preceding cardinal checkpoint passed
  the full Studio suite 205/205; it was not rerun for this change. Physical
  fit, slicer, and real STEP conversion remain unverified.

The implementation and tests are `studio-service/meshory/step_spacer.py` and
`studio-service/tests/test_service.py`. Register changes are recorded in the
requirements, catalog, engine, Stage B completion, audit and progress files.
Source/test commit `36b0499` is protected by
`refs/codex/recovery-stageb-x10-competing-axis`; docs checkpoint `0be533d` is
protected by `refs/codex/recovery-stageb-x10-competing-axis-docs`. Fetch found
remote head `5362616` with no remote-only commits. The nine-file outgoing
inventory passed marker review and was published by normal fast-forward. PR #1
remains open, draft and unmerged; its body was refreshed for `0be533d`. GitHub
returned no push workflow runs and pending combined status with zero reported
statuses. Existing pytest output and user artifacts were not staged.

## X10 stable non-circular STEP openings — 2026-12-29

The X10 section analyzer now distinguishes stable polygon openings from
circular bores. It reports measured opening shape and section stability while
explicitly leaving fit unverified. Circle recognition also rejects regular
polygon corners whose edges do not follow the fitted circle.

Validation: the focused spacer suite passed 17/17 (193 deselected, 38.69s),
including the locally available locked STEP fixture and synthetic square-hole
Manifold geometry. The latter uses a mocked STEP converter. Full service,
slicer and physical fit acceptance were not run. Source/test and register
documentation are pending review and publication.

## X12 CSS and relative-unit recovery — 2026-12-29

Inspection found the requested X12 restricted fill/fill-rule CSS and relative
unit functionality already committed in the active branch; no uncommitted X12
source diff existed. The focused recovery selection passed 4/4 (206 deselected,
3.32s), including unsupported/duplicate CSS declarations and path-unit export.
No X12 source files were staged as part of the X10 increment.

## X10 mixed opening sections and X14 recovery — 2026-12-29

X10 section matching now includes mixed circular and polygonal openings and
reports typed shape measurements without a fit claim. Validation passed 18/18
(193 deselected, 32.27s). X14's existing phone-stand selection passed 5/5
(206 deselected, 9.85s), covering geometry, clearances, cable-notch STL/3MF,
legacy requests, invalid dimensions and cancellation. Physical acceptance
remains open. Both increments are pending source/docs review and publication.

## Publication checkpoint — 2026-12-29

The outgoing commits through `2cfe333` were pushed by normal fast-forward after
fetch found no remote-only commits. The eight-file inventory comprised X10
implementation/tests and related audit, engine, template, completion, progress,
and synchronization records. Marker review found no private-key or common
token patterns. PR #1 remains open, draft and unmerged, and its body was
refreshed for `2cfe333`. GitHub returned no push workflow runs and zero
reported status checks for the published head; hosted validation is unverified.
No generated pytest output, `artifacts/`, or other user artifacts were staged.

## X10 near-end shape consistency — 2026-12-29

Section analysis now matches opening contours at both near-end sections to the
interior set and rejects opening-type changes. Focused X10 tests passed 18/18
(193 deselected, 31.34s). No circular or physical fit claim is added.

## B2 deployment documentation and sync — 2026-12-29

Updated `docs/meshory-linux-deployment.md` to point at the synchronized
`codex/meshory-development` branch and require exact-commit verification on
the deployment host. The Linux service, Proxmox, TLS proxy, GPU, model setup,
and real inference remain untested. Commit `a35bdbb` was fast-forwarded after
fresh fetch and outgoing marker review. PR #1 remains open/draft/unmerged with
its body refreshed. GitHub returned no push workflow runs and zero status
checks for the head; hosted validation is unverified.

## X12 solid filled-plus-stroke composition — 2026-12-29

Closed filled shapes can now union their solid fill with the bounded outline
before extrusion. Filled plus dashed stroke remains explicitly rejected after
an integration test showed self-touching contours at the join. Focused SVG
selection passed 28/28 (184 deselected, 50.37s). Gradient paints and external
slicer/physical acceptance remain unsupported/open.

## X12 solid fill/stroke publication — 2026-12-29

The bounded X12 solid fill-plus-stroke implementation and its 28-test SVG
selection were published through commit `79d509d` by normal fast-forward after
fresh fetch found no remote-only commits. The nine-file outgoing inventory
passed marker review. PR #1 remains open, draft, and unmerged; its body was
refreshed. GitHub returned no push workflow runs and zero reported status
checks for this head. Filled dashed-stroke composition remains unsupported.

## X03 shared licensed-font recovery — 2026-12-29

Existing font consumers passed 6/6 focused tests (206 deselected, 16.94s),
covering SVG contours, X03 nameplates, T28 font-to-3D, licensed catalog weights,
multiline bounds, and accented glyph validation. No source edit was needed.

## P21 three-family theme composition — 2026-12-29

The bounded deterministic dice-tray theme resolver now supports up to three
recognized motif families, retaining the 512-cutter cap and rejecting four or
more. Focused theme tests passed 3/3 (209 deselected, 10.90s), including stable
ordering and reproducible STL output. Unrestricted sculpted prompts remain
outside this deterministic path.

## P21 three-family motif publication — 2026-12-29

The three-family P21 change was pushed in `b89651d` after fresh fetch and
outgoing marker review. PR #1 remains open, draft and unmerged, with the new
capability and 3/3 focused test result recorded. GitHub returned no push
workflow runs and zero status checks for the head. Four-family prompts and
unrestricted sculpted geometry remain unsupported.

## X12 bounded tspan text — 2026-12-29

The SVG parser now supports up to four explicitly positioned `<tspan>` lines
with shared licensed family/weight selection, bounded per-line size/anchor,
and inherited style/transform. It rejects nested spans, missing x/y, and more
than four lines. The full SVG-focused selection passed 29/29 (184 deselected,
54.43s), including closed mesh output and font provenance.

## X12 multiline text publication — 2026-12-29

The bounded tspan support and updated SVG engine description were published at
`17e7a9a` by normal fast-forward. Outgoing marker review found no common
private-key or token patterns. PR #1 remains open, draft, and unmerged with the
four-line feature and 29/29 SVG result recorded. GitHub returned no push
workflow runs and zero reported status checks for this head. Automatic text
flow and filled dashed strokes remain unsupported.
## X12 per-line licensed font selection — 2026-12-29

SVG text now permits each of up to four explicitly positioned `<tspan>` lines
to select a family and weight from the bundled licensed font catalog. The
parent text family/weight supplies defaults; unsupported family/weight pairs
still fail closed. Provenance lists are emitted once per used font in stable
ID order. The regression mixes IBM Plex Sans Medium and Aileron Regular in one
SVG, then checks authenticated extrusion, closed output and both license
records. The complete SVG-focused selection passed 29/29 (184 deselected,
53.78s). This does not add automatic text flow or native glyph outlines.

The source/test changes are in `studio-service/meshory/svg_extrude.py` and
`studio-service/tests/test_service.py`; this entry and the public B0/T27/X12
register refresh describe the increment. No user assets, model files,
credentials or generated outputs are included.
The coherent feature commit is `44ca80088c86cca92ab69aa019b542953c4b97fe`.
It was published with checkpoint commit `94a918d794fec309d9008b74d60db569b33115dc`
after a fresh fetch showed no remote-only commits. The outgoing seven-file
inventory contained only the documented SVG implementation, its regression,
and public project registers; diff checks were clean and no credential-shaped
matches were found. PR #1 remains open/draft/unmerged and now points to this
head. Windows validation and Dependency audit are running.
## Stage B E15 rigid GLB node transforms — 2026-12-29

Lossy GLB simplification now preserves finite rigid node matrices, including
translation and rotation or reflection, while retaining the existing
mesh-local movement tolerance. The matrix validator checks the homogeneous
row and orthonormal linear columns; scaled and projective transforms continue
to reject. The focused selection passed 3/3, covering simplification and
deterministic output, per-member unsupported-attribute isolation, exact matrix
preservation, and scale/perspective rejection. The current valid fixture uses
a 90-degree rotation and translation. This is synthetic GLB evidence;
material, texture, animation, broader viewer interoperability and external
acceptance remain open.

Changed files: `studio-service/meshory/glb_geometry.py`,
`studio-service/tests/test_service.py`, `docs/STAGE-B-COMPLETION.md`,
`docs/AI-STUDIO-REQUIREMENTS.md`, and `docs/MESH-PROCESSING-ENGINES.md`.
No user files or generated artifacts are part of the increment.
The feature commit is `af52aeaeacf7e8eb90379323bb6b3dfd047b5981`.
## X10 explicit STEP source-axis selection — 2026-12-29

The X10 Printing Studio form can now constrain STEP bore measurement to a
user-identified source X, Y or Z axis. Automatic mode is unchanged and still
rejects ambiguous candidates; selecting an axis does not bypass the existing
five-section, two-end, bore-clearance or wall checks. A selected axis with no
stable measurable through-bore fails closed. The service model rejects axis
hints unless a STEP profile is supplied, while Tauri retains an `automatic`
default for older recipes.

Validation: the Studio service spacer selection passed 20/20 (196 deselected,
34.31s), including explicit-axis and fail-closed synthetic tests, existing
cardinal/oblique STEP paths and the locked fixture through the configured local
converter. The Tauri recipe test passed 1/1 (247 filtered); StudioWorkspace
tests passed 29/29; `npm run build` passed with the existing OCCT externalization
and chunk-size warnings; `cargo fmt --manifest-path src-tauri/Cargo.toml --
--check` passed. The mocked axis-selection unit test does not establish a
physical part fit. External slicer/part acceptance remains open.

Changed files: `studio-service/meshory/step_spacer.py`,
`studio-service/meshory/print_primitives.py`,
`studio-service/tests/test_service.py`, `src-tauri/src/studio.rs`,
`src/StudioWorkspace.tsx`, and the X10 requirements/catalog registers.
The implementation commit is `36b8222bbf620b3409ce72cb9a8b783824754aad`.
The locked single-bore STEP fixture was additionally run with
`profile_step_axis: "z"` through the authenticated print API and configured
local converter; its report retained `bore_axis_source: "z"`. This integration
selection passed 1/1 (215 deselected, 9.72s) in test commit
`494dbe6fbf3c87366d917334de788b86fa6ba864`.
The test and progress checkpoints were published in `4c326ce` after fetching
the authorized branch and confirming no remote-only commits. PR #1 was updated
and remains open/draft/unmerged. Windows validation and Dependency audit passed
for `94fa680`; the GitHub connector returned no workflow runs for `4c326ce`.

## E12 inclusive condition controls — 2026-12-29

The visual workflow editor now exposes the `gte` and `lte` operators already
supported by the condition validator and execution engine. This closes the UI
gap where saved JSON could express inclusive comparisons but the visual control
offered only strict comparisons and equality. `npm test -- --run
src/WorkflowEditor.test.ts` passed 12/12; `git diff --check` passed. No
generated or untracked artifacts are included. The latest hosted runs for
published head `57bfce2` are Windows validation #315 and Dependency audit #310;
both were in progress when checked. The local code and progress checkpoint are
ready for the next reviewed publication.

The operator labels are held in the same exported immutable list used by the
visual selector. The workflow-editor test asserts all five operator/label
pairs, including both inclusive comparisons; the focused 12-test selection
passed again after this coverage change. A fresh `npm run build` after the UI
edit passed TypeScript checking and transformed 1,671 Vite modules. Existing
OCCT `path`/`crypto` externalization and large-chunk warnings remain.
