# Development progress

## Current status — 2026-12-17

### At a glance

- Branch `codex/meshory-development`, package version 1.2.0. The latest
  implementation commit is `663c8df4afea9c445f645bb744685dcb73231910`
  (`Implement layered filament relief template`). At that implementation
  commit, the branch is 363 commits beyond `main` and 359 commits ahead of
  cached `origin/codex/meshory-development`. This status checkpoint adds one
  local documentation commit, placing the branch at 364 beyond `main` and
  360 ahead of the cached remote. Three cached remote-only commits remain.
  The tracked outgoing inventory has 204 paths. Publication remains on hold
  under the earlier Auto-review denial. No alternate route was used.
- Estimated functional implementation is 68% for Stage A, 25% for Stage B,
  and 38% overall. Acceptance and release validation is estimated at 40% by
  scope, with 0 of 18 external checklist items cleared. These are broad
  scope-weighted estimates. Incomplete or unverified functionality remains
  open.
- Executable portions exist in 2 of 77 reference templates and 11 of 15
  additional templates. Three optional AI provider adapters are cataloged for
  TripoSR, ComfyUI, and rembg. None has completed real inference or hardware
  acceptance. X07 is an additional deterministic image-to-3MF engine.
- Latest full local gates passed 194 Rust unit tests with eight opt-in
  diagnostics ignored, plus one MockRuntime event test. The Studio service
  suite passed 86 tests and the eight focused X07 tests passed. Vitest passed
  139 tests across 40 files. Rust formatting, all-target checking, Python
  byte-compilation, and TypeScript/Vite production builds passed. Clippy
  completed with six existing warnings.
- The isolated Windows no-bundle preview rebuilt successfully at
  `artifacts/preview/ModelVault-Preview.exe`, 24,492,544 bytes, SHA-256
  `A991C6269421465DE7216139AA5DEDA50A3B2213C3ADFD83FD6F90EFD8EEB122`.
  It is unsigned and has no installer. MSI/NSIS packaging was not generated.
- Current task is to advance the remaining high-impact Stage A P1 gaps after
  the X07 increment. Then continue reusable Stage B processing and template
  engines. Next major work is the residual A2 format/sidecar requirements,
  A3 copy and recovery coverage, A4 release gates, and B2 provider/model and
  remote-worker foundations.
- Node.js 26.15.0, npm 11.21.3, Rust/Cargo 1.100.1, MSVC and the Windows SDK
  are accessible. A full Python test run needs a short repository-local
  `--basetemp` in this sandbox because the default temporary path exceeds the
  Windows limit when artifact names are expanded. Network-share, desktop,
  installer, Node 22 and GPU acceptance remain unavailable here.
- User involvement is needed for supported review clearance before GitHub
  publication, manual preview and external acceptance, and system-level
  installer-tool installation. Local implementation and tests can continue.

### Repository and synchronization

The development branch is based on upstream `main`
`18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. A read-only GitHub connector
lookup of open draft PR #1 confirmed remote head
`beb21ca0ded1e99951225e97080851b2c167c492`. Direct `git ls-remote` could not
resolve GitHub from this shell. The local recovery refs point to `6c39c17` and
`16c32c4`. The previous Auto-review denial concerned a GitHub blob write for
the implementation audit. Synchronization needs supported manual security
review or explicit clearance, followed by fetching and reconciling the three
remote-only commits. See `docs/SYNC-REVIEW.md` for the public-safe outgoing
inventory and precise review status. Local commits are preserved.

### Completion estimates and evidence

The implementation estimates are scope-weighted planning measures based on
implemented functionality. They account for all 77 reference and 15
additional templates and discount incomplete or unverified behavior. The
40% validation estimate reflects extensive local automation, build and static
checks while clean installers, upgrades, desktop acceptance, hardware,
network-share and representative-output checks remain open. External gates
are tracked separately in `docs/EXTERNAL-ACCEPTANCE-CHECKLIST.md`.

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
| A2 | Partial | Indexing, archive processing, schedules, recovery, metadata, backups, printing records, and sidecar previews exist. First-install restore failures now remove only their partial catalog output while retaining the staged backup. Core format/sidecar gaps and full-library behavior remain. |
| A3 | Partial | Reviewed copy plans, checksums, journal recovery, retry, and undo exist. Some physical-management scope and external filesystem acceptance remain. |
| A4 | Partial | Local builds, tests, static security checks, and diagnostics pass. Current installers, clean upgrade/rollback, signing, and Node 22 CI remain. |
| A5 | Partial | Isolated development preview is built. Core implementation and external release gates are still open. |
| B0 | Partial | Public reference research and per-template catalog exist. Engine, license, and acceptance evidence needs completion. |
| B1 | Partial | Integrated optional Studio workspace and local connection exist. Broader lineage, accessibility, and review workflows remain. |
| B2 | Partial | Authenticated durable local service, bounded jobs/artifacts, health, and provider inventory exist. Model installation, remote deployment, GPU scheduling, and T4 validation remain. |
| B3 | Partial | Optional TripoSR and ComfyUI paths exist. Real inference, multi-view, sketch, refinement, and hardware validation remain. |
| B4 | Partial | Workflow/gallery schemas and selected executable print presets exist. Most templates and complete history/rerun flows remain. |
| B5 | Partial | Bounded STL editing, segmentation, transforms, and repair primitives exist. Broad format conversion and retopology remain. |
| B6 | Partial | STL/3MF, relief, SVG extrusion, and print checks exist. Lettering, broad thickness checks, slicer validation, and remaining outputs remain. |
| B7 | Partial | Bounded image editing and optional rembg/ComfyUI paths exist. Real inference and several editing workflows remain. |
| B8 | Partial | Derived texture maps and exports exist. UV, painting, automatic PBR texturing, and broader material workflows remain. |
| B9 | Planned | Most of the 35 reference printing workflows remain unimplemented. |
| B10 | Planned | The 32 reference gaming workflows, including sound and voice, remain unimplemented. |
| B11 | Planned | Product and branding reference workflows remain unimplemented. |
| B12 | Partial | Eleven additional templates have executable portions. Four remain planned and all external acceptance is open. |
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
printable STL/3MF primitives, selected templates, REST/MCP integration, and
the X04 two-material wall sign. Template records distinguish partial local
implementation from real inference and external acceptance.

### Latest actual validation

- Python service suite: 79 passed in 125.69 seconds at source commit
  16c32c4. Python byte-compilation also passed. The focused model-registry
  suite passed 6 tests.
- Frontend: 139 Vitest tests across 40 files passed on the last test run.
  The latest `scripts/Build-Preview.ps1` run passed TypeScript and Vite under
  Node 26.15.0. Existing OpenCascade externalization and large bundle warnings
  remain. Vitest was not rerun because this increment changed Rust only.
- IPC/CSP checks passed. The IPC check found 172 registered commands, 145
  literal frontend commands, 200 literal payloads, and 26 typed-helper
  payloads. No dynamic command call required manual review.
- STEP and IGES CAD fixture smoke checks passed with one mesh each.
- Locked Rust all-target tests at `ebcd457`: 192 passed, zero failed, eight
  ignored, plus one MockRuntime event test. The main binary target had zero
  tests. `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` and
  `cargo check --locked --manifest-path src-tauri/Cargo.toml --all-targets`
  passed. Clippy completed with six existing warnings. The focused restore
  suite passed 7 tests.
- Offline npm audit reported zero vulnerabilities at high severity or above
  using the cached audit database.
- The isolated Windows preview build succeeded and produced
  `artifacts/preview/ModelVault-Preview.exe`, 24,452,608 bytes, SHA-256
  `ABE34C34F22ECB987FEABF14CB340EF99DB6397679DF43EB6BC5F7BD5E9D2BB4`.
  It is unsigned and has not been launched interactively. No installer bundle
  was generated from this source.
- Older unsigned MSI and NSIS packages exist under ignored validation
  artifacts from December 15. They predate this source checkpoint and have
  not been install or upgrade tested. No installer package was built from
  the current source.

Node 26.15.0/npm 11.21.3, Rust/Cargo 1.100.1, rustup 1.29.3, and the stable
MSVC Rust toolchain are available. The Windows preview build succeeded using
the installed Visual Studio 2022 Build Tools and Windows SDK 10.0.26100.0,
although `cl.exe` and `link.exe` do not resolve through this shell's current
command search. Node 22, `uv`, WiX v3, and NSIS are unavailable. The isolated
shell reports 7.96 GiB free on C:, while Windows CIM access is denied. It
cannot establish whether that figure is the physical computer's free space or
an execution-environment quota. The authorized mapped test folder is not
visible here.

### Defects, blockers, and effort

No critical automated regression is currently reproduced. Stage A and B still
contain substantial P1 functionality gaps. Noncritical issues include six
existing Clippy warnings and frontend externalization/chunk-size warnings.

GitHub publication needs explicit review clearance for the prior denial and
reconciliation of remote-only commits. A manual preview launch, reachable
approved share, Node 22 CI, installer tools, production signing, T4 hardware,
representative slicers, and Linux/Proxmox validation are external gates.
Ordinary local implementation does not require further user approval.
System-wide tool installation and external deployment require the user's
involvement.

Repeated A3 path and junction auditing consumed disproportionate time. The
full local Rust suite now passes its permitted junction tests. Do not repeat
unchanged junction checks. Keep blocked network-share and installer acceptance
in the external checklist while advancing independent P1 implementation.

Next major tasks:
1. Complete remaining A1/A2 functional gaps, starting with documented format,
   sidecar, search, and full-library requirements that remain partial.
2. Finish A3 reviewed file-management behavior and locally executable recovery
   cases while preserving original files and explicit approval.
3. Close feasible A4 regression gates and define the provisional A5 preview
   baseline. Keep installer, manual desktop, and external checks open.
4. Build reusable B2 provider/model configuration and remote-worker,
   CPU/GPU, scheduling, artifact, and provenance foundations.
5. Implement the verified B3–B16 tools and all 77 reference plus 15 extra
   templates, tracking each entry's implementation and acceptance state.

Estimated effort is about 2–4 engineer-weeks for remaining Stage A work and
4–8 engineer-months for Stage B. This broad estimate assumes one experienced
developer and excludes hardware, review, licensing, and external-environment
waits.

### Current task and exact resume point

Commit `663c8df4afea9c445f645bb744685dcb73231910` adds X07 layered filament
relief. It creates a bounded closed 3MF with actual facet material assignments,
validates colors and dimensions, reports progress, supports cancellation, and
does not publish partial or overwrite existing output. The full Python,
frontend, and Rust suites plus the Windows preview build pass at this source
checkpoint. The first full Python attempt exposed long-path failures in the
runner's default temp directory and an outdated template-ID expectation.
Those tests passed with a short repository-local pytest temp path after the
gallery expectation was updated. Slicer and physical print acceptance remain
open. Next inspect the A2 format/sidecar matrix and implement the next confirmed
local functionality gap, then continue A3 recovery and A4/A5 gates.

For complete historical checkpoints, see
[development history](DEVELOPMENT-HISTORY.md). For external manual and hardware
gates, see [the acceptance checklist](EXTERNAL-ACCEPTANCE-CHECKLIST.md).
