# Development progress

## Current status — 2026-12-17

### At a glance

- Branch `codex/meshory-development`, package version 1.2.0. Latest tested
  source commit `36058d5ca38a83c3073b46c09e78e8961f340d06` adds bounded Studio
  resource lanes. Reconciliation checkpoint
  `bdc119b3b992939c7b8cef4c88ea9b4d06db0907` merges the three formerly
  remote-only commits without rewriting history. At that checkpoint the
  branch has 373 commits beyond `main`, 366 commits ahead of cached
  `origin/codex/meshory-development`, and none behind. The 210-path inventory
  has 208 UTF-8 text files and two icon assets. A recovery ref and verified
  local Git bundle preserve the current history. No push has occurred.
- Estimated functional implementation is 68% for Stage A, 25% for Stage B,
  and 38% overall. Acceptance and release validation is estimated at 40% by
  scope, with 0 of 18 external checklist items cleared. These are broad
  scope-weighted estimates. Incomplete or unverified functionality remains
  open.
- Executable portions exist in 2 of 77 reference templates and 11 of 15
  additional templates. Three optional AI provider adapters are cataloged for
  TripoSR, ComfyUI, and rembg. None has completed real inference or hardware
  acceptance. X07 is an additional deterministic image-to-3MF engine.
- The latest applicable Studio service run passed 94 tests in 135.06 seconds,
  including resource-lane concurrency and health-capacity checks. Python
  byte-compilation and `git diff --check` passed. The latest frontend gate
  remains 139 Vitest tests across 40 files. The focused geometry suite passed
  13 tests after remote-history reconciliation. The latest locked Rust gate remains
  194 unit tests with eight opt-in diagnostics ignored plus one MockRuntime
  event test. Rust formatting, all-target checking, and TypeScript/Vite builds
  passed at their recorded checkpoints. Clippy reported six existing warnings.
- The isolated Windows no-bundle preview rebuilt successfully at
  `artifacts/preview/ModelVault-Preview.exe`, 24,492,544 bytes, SHA-256
  `A991C6269421465DE7216139AA5DEDA50A3B2213C3ADFD83FD6F90EFD8EEB122`.
  It is unsigned and has no installer. MSI/NSIS packaging was not generated.
- B2 now has a configurable 1–4 worker CPU lane and a serialized provider
  lane that can overlap CPU work. Per-GPU scheduling and memory reservation
  remain open. Current task is P0 restore/rollback failure injection, then
  residual A2/A3 functionality and reusable B2 provider, model, and remote
  worker foundations. The preview and systemd deployment increment remain
  committed, with Linux execution still open.
- Node.js 26.15.0, npm 11.21.3, Rust/Cargo 1.100.1, MSVC and the Windows SDK
  are accessible. A full Python test run needs a short repository-local
  `--basetemp` in this sandbox because the default temporary path exceeds the
  Windows limit when artifact names are expanded. Python 3.12.16 is accessible
  through the existing service virtual environment. `py`, `uv`, WiX and NSIS
  are not available through this shell. Its visible C: volume reports about
  7.95 GiB free, but host-level volume queries are denied, so physical-host
  capacity cannot be confirmed. Network-share, desktop, installer, Node 22,
  Linux and GPU acceptance remain unavailable here.
- The read-only GitHub view confirms draft PR #1 remains open at remote head
  `beb21ca0ded1e99951225e97080851b2c167c492`; its latest Dependency audit and
  Windows validation runs passed. After the owner changed permissions to
  “Ask for approval,” a `require_escalated` read-only fetch completed and the
  remote commits were merged locally. That fetch did not publish files or clear
  the earlier create_blob denial. A new manually reviewed push request is the
  next sync action. User involvement is needed to approve it if presented.
  Manual preview and external acceptance, plus WiX/VBScript setup if MSI
  packaging is required, remain external gates.

### Repository and synchronization

The development branch is based on upstream `main`
`18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. A read-only GitHub connector
lookup of open draft PR #1 confirmed remote head
`beb21ca0ded1e99951225e97080851b2c167c492`. A manually reviewed fetch updated
the cached remote ref, and merge commit `bdc119b` preserves the three
remote-only commits as ancestors. The development branch is now fast-forward
publishable from that remote head. See `docs/SYNC-REVIEW.md` for the outgoing
inventory, sanitized-content findings, and remaining publication approval.
Local commits and recovery refs are preserved.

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
| B2 | Partial | Authenticated durable local service, bounded jobs/artifacts, health, provider inventory, configurable CPU workers, and a serialized provider lane exist. The systemd unit and Linux lifecycle script have static tests only. Model installation, per-GPU scheduling, actual Linux deployment, and T4 validation remain. |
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

- The full Python 3.12.16 Studio suite passed 94 tests in 135.06 seconds using
  the existing `studio-service/.venv` and a short repository-local pytest temp
  directory. Python byte-compilation passed. The suite includes static
  systemd checks and CPU/provider lane concurrency and health tests. No shell
  parser or Linux systemd validator is available here, so deployment lifecycle
  commands were not executed.
- Vitest last passed 139 tests across 40 files. The production frontend build
  passed with existing OpenCascade externalization and large-chunk warnings.
  Neither frontend source nor Rust source changed in the current deployment
  increment, so those commands were not repeated.
- The locked Rust all-target suite last passed 194 tests, with eight optional
  diagnostics ignored, plus one MockRuntime event test. Formatting, all-target
  check, and Clippy passed. Clippy reported six existing warnings.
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
  shell-visible C: volume reports 7.95 GiB free, while host-level CIM and
  `fsutil` queries are denied. Physical-host capacity is unknown. This shell
  cannot reach the authorized mapped test folder.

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
1. Add abrupt interruption and rollback failure-injection coverage to the
   first-install restore path while verifying the staged backup stays intact.
2. Close residual A2 format, sidecar, search, and full-library functionality.
3. Continue locally executable A3 recovery cases, then establish the
   provisional A5 preview baseline and close feasible A4 gates.
4. Extend B2 with provider/model setup, remote-worker lifecycle, and
   resource-aware CPU/GPU scheduling foundations.
5. Build reusable B3–B8 processing engines, then implement all verified
   reference and extra templates with per-entry evidence.

Estimated effort is about 2–4 engineer-weeks for remaining Stage A work and
4–8 engineer-months for Stage B. This broad estimate assumes one experienced
developer and excludes hardware, review, licensing, and external-environment
waits.

### Current task and exact resume point

The application baseline `663c8df4afea9c445f645bb744685dcb73231910` adds X07
layered filament relief. Commit `0d72f60289db300bb113bc3dc559b872c6a39a1a`
adds a statically tested Linux systemd unit and lifecycle script, deployment
documentation, and a Windows preview guide. The full Studio suite passes 91 tests. Linux host
execution, desktop launch, slicer output, installer packaging, and production
acceptance remain open. Continue with the A2 format and sidecar matrix, then
advance A3 recovery and feasible A4/A5 gates.

For complete historical checkpoints, see
[development history](DEVELOPMENT-HISTORY.md). For external manual and hardware
gates, see [the acceptance checklist](EXTERNAL-ACCEPTANCE-CHECKLIST.md).
