# Development progress

## Current status — 2026-12-18

### At a glance

- **Sequence gate:** Stage B implementation is paused. The mandatory Stage A
  completion gate is open. Preserve all existing Meshory source, tests, docs
  and commits. Do not resume Stage B work before a standalone Model-Vault
  baseline commit passes the gate in `AGENTS.md`.
- Branch `codex/meshory-development`, package version 1.2.0. Latest A2 source
  commit is `a920ab9bcc6b65a1e8db599906179ff0a0e45c8c`; remote draft PR #1
  head is `60dcc23b4344632956187d3f0f601ff2bce8f604`. The reviewed A2 source
  and current sync-status documentation await fast-forward synchronization.
  Windows validation #88 and Dependency audit #83 passed on that head. The
  The A2 sidecar-cache implementation is committed locally. Local X13
  multicolor logo work is uncommitted and preserved, along with `artifacts/`; it is not
  counted as complete, committed or published. The earlier `create_blob`
  denial remains uncleared and has not been retried.
- Scope-weighted implementation estimates are 68% for Stage A, 25% for Stage
  B, and 38% overall. Automated validation estimates are 65% for Stage A and
  35% for Stage B, based on recorded regression coverage and build gates.
  External acceptance is 0 of 12 Stage A checklist items and 0 of 5 Stage B
  items. These estimates are separate from functional implementation. The
  Stage A gate is not satisfied.
- Executable portions exist in 2 of 77 reference templates and 13 of 15
  additional templates. Three optional AI provider adapters are cataloged for
  TripoSR, ComfyUI, and rembg. None has completed real inference or hardware
  acceptance. X07 is an additional deterministic image-to-3MF engine.
- Latest service checks for the preserved local X13 changes passed 105 tests in
  137.77 seconds, 139 Vitest tests across 40 files, the production frontend
  build, and Python byte-compilation. Rust formatting passed. After disk cleanup,
  the compact-profile locked all-target Rust suite passed 199 library tests,
  with eight optional diagnostics ignored, plus one MockRuntime event test.
  Rust compilation took 3 minutes 27 seconds and tests took 112.67 seconds.
  Clippy passed with six existing warnings. The locked optimized Windows Rust
  build completed in 1 minute 31 seconds. The release build is an application,
  not an installer.
- The isolated Windows no-bundle preview rebuilt successfully at
  `artifacts/preview/ModelVault-Preview.exe`, 24,492,544 bytes, SHA-256
  `A991C6269421465DE7216139AA5DEDA50A3B2213C3ADFD83FD6F90EFD8EEB122`.
  It is unsigned. Local v1.2.0 MSI and NSIS installer artifacts were found in
  `artifacts/validation/`, dated 2026-12-15. Their source commit is not
  established, and they have not been installed or tested. A newer optimized
  executable was built after those packages, so they do not represent the
  current source state.
- **Current task:** work exclusively on outstanding Stage A functional
  requirements. The active A2 change adds SHA-256 content manifests for
  filesystem sidecar previews (OBJ/glTF/GLB/FBX), allowing persistent cache
  reuse only for identical primary and companion bytes and current thumbnail
  revisions. Focused and full frontend tests, production build, full Rust
  tests/check/build, IPC/CSP, CAD smoke checks and offline npm audit passed.
  Cargo formatting's threshold-aware scan measured 4.96 GiB before and after;
  cleanup was not needed under the 10 GiB target.
  Next: sync this Stage A increment, then address the next A2
  functional gap. Continue A3 and feasible A4/A5 gates. Keep X13 files unchanged.
- Existing B2 worker scheduling remains preserved. Real inference, memory
  reservation and hardware measurements remain unverified while Stage B is
  paused.
- Node.js 26.15.0, npm 11.21.3, Rust/Cargo 1.100.1, MSVC and the Windows SDK
  are accessible. A full Python test run needs a short repository-local
  `--basetemp` in this sandbox because the default temporary path exceeds the
  Windows limit when artifact names are expanded. Python 3.12.16 is accessible
  through the existing service virtual environment. `py`, `uv`, WiX and NSIS
  are not available through this shell. Network-share,
  desktop, installer, Node 22, Linux and GPU acceptance remain unavailable
  here.
- Draft PR #1 remains open and draft against `main`. Windows validation #88 and
  Dependency audit #83 passed on synchronized head
  `60dcc23b4344632956187d3f0f601ff2bce8f604`. Earlier normal Git pushes were
  permitted through command-specific review. The prior `create_blob` denial
  remains uncleared and was not retried. Manual preview and external
  acceptance, plus WiX/VBScript setup if MSI packaging is required, remain
  external gates.

### Cargo build storage

The initial scan measured `src-tauri/target` at 19.02 GiB, matching the user’s
reported `src-tauri` total. Cargo debug output used 16.52 GiB, including 13.43
GiB under `debug/build` and 2.85 GiB under `debug/incremental`. The
`debug/build/modelvault` subtree alone used 8.41 GiB across multiple Cargo
fingerprints. Release output used 2.50 GiB, including 2.24 GiB under
`release/build`; it held a 20,783,616 byte Windows executable. No Cargo target
bundle directory existed. Separate MSI and NSIS packages were later found in
`artifacts/validation/`: `ModelVault_1.2.0_x64_en-US.msi` (12,324,864 bytes,
SHA-256 `8B5148D9A2B89C74E9920709030E2F3F38F9ABEDA1AD1CEE10B0C6C50CC77BD3`)
and `ModelVault_1.2.0_x64-setup.exe` (9,118,050 bytes, SHA-256
`73FEF71F26006B8B0C91E531C579E8D05ED26FBB00C1C3785059AB85C8781EB7`). Both
are dated 2026-12-15. Their originating commit and runtime behavior are
unknown. `debug/deps`, `release/deps`, and the release incremental directory
were absent or empty at the initial scan.

After checking that no Cargo, rustc or project test process was active, the
Cargo supported `cargo clean --profile dev` removed 16,522 generated files.
`target` fell from 19.02 GiB to 2.50 GiB, recovering 16.56 GiB. The clean was limited to the
debug profile. A cleanup-policy check verified the existing release executable
and preview survived. The current compact-profile Rust checks use 2.13 GiB for
`debug`, with zero incremental data, while `release` uses 2.50 GiB. The total
target is about 4.62 GiB. The refreshed optimized executable is 20,805,632 bytes
with SHA-256
`290761337E352B7FE71E3396185DE4FC65C4711AD65DDA1882CABD208B2AE2C6`.
Routine project validation now has a configurable 10 GiB target and a 15 GiB
cleanup review. See `scripts/Invoke-CargoValidation.ps1` and `package.json`.
`npm.cmd run cargo:test:debug` retains full debug symbols and incremental
compilation when diagnosis requires them. The `-FullDebug` wrapper path was
exercised with formatting only. A forced threshold review also confirmed that
the wrapper skips a dev-profile clean when protected/release output alone
exceeds the review limit. A full-symbol compile was not run.

### Repository and synchronization

The development branch is based on upstream `main`
`18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. Merge commit `bdc119b` preserves
the three formerly remote-only commits as ancestors. The latest synchronized
checkpoint is `60dcc23b4344632956187d3f0f601ff2bce8f604`. The Unicode search
and Cargo storage-management source/documentation were fast-forward pushed,
draft PR #1 was updated, and Windows validation #88 plus Dependency audit #83
passed. Source commit
`c631ec6` added A2 full Unicode case folding. The current tree also contains
preserved, unfinished X13 changes. Keep them out of Stage A commits and
publication while the sequence gate is open. See `docs/SYNC-REVIEW.md` for the
last outgoing inventory. Recovery refs and the verified local Git bundle
remain preserved.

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
| A2 | Partial | Indexing, archive processing, schedules, recovery, metadata, backups, printing records, and sidecar previews exist. Shared search applies NFC plus full Unicode case folding, including library folder filtering and archive-folder comparison. First-install restore failures now remove only their partial catalog output while retaining the staged backup. Core format/sidecar gaps and full-library behavior remain. |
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
scan recovery, metadata search and batch editing, backup/restore retention,
print records, sidecar-aware previews, conservative relocation, and reviewed
copy operations with durable recovery and undo.

Meshory work includes an isolated integrated workspace, authenticated durable
Python service, bounded job and artifact storage, job history and diagnostics,
provider inventory, workflow editing and execution, mesh and image processing,
printable STL/3MF primitives, selected templates, REST/MCP integration, the
X04 two-material wall sign, the X09 trophy cup and the X11 Gridfinity-dimensioned
organizer prototype. Template records distinguish partial local implementation
from real inference and external acceptance.

### Latest actual validation

- The full Python 3.12.16 Studio suite passed 97 tests in 131.16 seconds using
  the existing `studio-service/.venv` and a short repository-local pytest temp
  directory. Python byte-compilation passed. The suite includes static
  systemd checks and CPU, provider and device-lane concurrency tests. No shell
  parser or Linux systemd validator is available here, so deployment lifecycle
  commands were not executed.
- The subsequent X11 organizer increment passed the full service suite with 99
  tests in 135.03 seconds. A focused four-test gallery/organizer run passed,
  including closed 3MF topology, dimensional fit reporting, invalid-layout
  rejection, and cancellation before publication. Python byte-compilation
  passed. The generated organizer has no mating feet, stacking lip, or hardware
  recesses and is not baseplate-compatible.
- The X09 trophy increment passed the full Studio service suite with 102 tests
  in 140.97 seconds. Three focused trophy/gallery tests passed. They verify
  bounded proportions, cancellation cleanup, a closed STL mesh, closed 3MF
  topology and truthful fit-report fields. Python byte-compilation passed. The
  cup has no handles or engraving, and structural strength and physical fit
  were not validated.
- Vitest last passed 139 tests across 40 files. The production frontend build
  passed with existing OpenCascade externalization and large-chunk warnings.
  Frontend source did not change in this increment. Rust tests did change, and
  the full locked Cargo suite was rerun.
- The locked Rust all-target suite passed 197 tests, with eight optional
  diagnostics ignored, plus one MockRuntime event test. Formatting, all-target
  formatting passed. Clippy passed with six existing warnings. The A2 search
  tests cover canonical Unicode text, decomposed folder prefixes, and sibling
  component boundaries.
- IPC/CSP checks and STEP/IGES fixture smoke checks previously passed. Offline
  npm audit reported no high-severity findings from its cached advisory data.
- The isolated no-bundle Windows preview is at
  `artifacts/preview/ModelVault-Preview.exe`, 24,492,544 bytes, SHA-256
  `A991C6269421465DE7216139AA5DEDA50A3B2213C3ADFD83FD6F90EFD8EEB122`.
  Its separate Tauri identifier and manual launch remain unverified on the
  target desktop. No installer package was generated from this source.
- Node 26.15.0/npm 11.21.3, Rust/Cargo 1.100.1, MSVC, and Windows SDK
  10.0.26100.0 are accessible. Python 3.12.16 is available through the
  service virtual environment. The `py` launcher and `uv` are absent from this
  shell. WiX and NSIS are absent from the standard locations checked. The
  authorized mapped test folder is unavailable from this shell.

### Defects, blockers, and effort

No critical automated regression is currently reproduced. Stage A still has
substantial P1 functional gaps. Stage B also has substantial gaps, and its
implementation remains paused until the Stage A gate passes. Noncritical issues
include six existing Clippy warnings and frontend externalization/chunk-size
warnings.

The X09 source commit `8f914ddac0a51a13e7962be1b406ad8f9ce6668c` follows
synchronized checkpoint `e8d5c317b41126f7cf90d0d826cfe1883a704b0d`. Windows
validation #85 and Dependency audit #80 passed on that preceding checkpoint.
The local Studio suite passed 102 tests in 140.97 seconds, with three focused
X09/gallery tests and Python byte-compilation passing. The current source and
status documentation form the outgoing increment. The earlier denied blob
action was not retried and remains a separate unresolved review decision. A
manual preview launch, reachable
approved share, Node 22 CI, installer tools, production signing, T4 hardware,
representative slicers, and Linux/Proxmox validation are external gates.
Ordinary local implementation requires no further user approval. Future pushes
require their own command-specific approval when the platform requests it.
System-wide tool installation and external deployment require the user's
involvement.

Repeated A3 path and junction auditing consumed disproportionate time. The
full local Rust suite now passes its permitted junction tests. Do not repeat
unchanged junction checks. Keep blocked network-share and installer acceptance
in the external checklist while advancing independent P1 implementation.

Next major tasks, all Stage A:
1. Reconcile remaining A2 functional gaps from the implementation audit and
   feature inventory, then implement the highest-impact library requirement.
2. Finish remaining A1 geometry-identification requirements and precision
   evidence using the existing disposable fixture corpus.
3. Complete implementable A2 indexing, format, background, recovery and
   collection requirements.
4. Finish A3 planning, verified copy, journaling, recovery, review and undo
   functionality and its feasible regressions.
5. Run the A4 validation plan, prepare available standalone Windows artifacts,
   and establish the A5 baseline only after the gate passes.

Estimated effort is about 2–4 engineer-weeks for remaining Stage A work and
4–8 engineer-months for Stage B. This broad estimate assumes one experienced
developer and excludes hardware, review, licensing, and external-environment
waits.

### Current task and exact resume point

Latest A2 source commit is `a920ab9bcc6b65a1e8db599906179ff0a0e45c8c`; the latest synchronized
commit remains `60dcc23b4344632956187d3f0f601ff2bce8f604`. Windows validation
#88 and Dependency audit #83 passed on the synchronized commit. The current A2
sidecar thumbnail cache implementation and documentation are committed locally, with the
Stage B X13 work and `artifacts/` preserved and excluded. Focused frontend tests
passed 17 cases; the full frontend suite passed 144 tests across 41 files. The
frontend build, IPC/CSP and typed payload check, STEP/IGES smoke test and offline
npm audit passed. The compact-profile locked Rust suite passed 200 tests, with
eight optional diagnostics ignored, plus one MockRuntime event test. Formatting,
check, Clippy and locked optimized/no-bundle builds passed. Resume by pushing
the reviewed local commit when permitted, then implementing the next A2
functional gap. Stage B stays paused until the
standalone Stage A gate passes. Network-share, installer, desktop, signing,
Node 22, GPU and external acceptance remain open.

For complete historical checkpoints, see
[development history](DEVELOPMENT-HISTORY.md). For external manual and hardware
gates, see [the acceptance checklist](EXTERNAL-ACCEPTANCE-CHECKLIST.md).
