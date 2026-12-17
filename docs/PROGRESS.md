# Development progress

## Current status — 2026-12-17

### Repository and synchronization

The development branch is codex/meshory-development. The current source
checkpoint is bc29965a56183fde64c765949cfed73b8074ea03, based on upstream
main 18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c. Before this documentation
update the branch contains 359 commits beyond that baseline, 355 commits ahead
of cached origin/codex/meshory-development at
beb21ca0ded1e99951225e97080851b2c167c492, and three commits present only
in the cached remote ref. GitHub was unreachable from the current shell during
this checkpoint. These are cached counts and may be stale.

A prior Auto-review denied publication of an implementation-audit blob. No
publication retry or alternate route was used. Synchronization requires
supported manual security review or explicit clearance of that denial, then
review and reconciliation of the three remote-only commits. The outgoing
public-safe path inventory is maintained in docs/SYNC-REVIEW.md. Local
commits remain preserved. Current package version is 1.2.0.

### Completion estimates and evidence

Stage A is estimated 68% complete, Stage B 25%, and the full project 38%.
These are scope-weighted planning estimates based on implemented acceptance
breadth. They discount incomplete functionality, unverified runtime behavior,
and external gates. The overall estimate accounts for all 77 reference and 15
additional templates, rather than averaging the two stages.

Two of 77 reference templates and ten of 15 additional templates have
executable portions. None has complete representative external acceptance.
Three optional AI provider adapters are present for TripoSR, ComfyUI, and
rembg. Real model inference has not been verified. Deterministic CPU processing
is available in several mesh, image, texture, and print workflows.

The 18-item manual and external acceptance checklist has not been cleared as a
whole. Local automated regression gates have passed at the recorded revisions.
Production release readiness remains provisional.

### Milestone status

| Milestone | Status | Remaining work |
|---|---|---|
| A0 | Partial | Audit is reconciled with source and history. External runtime, upstream CI, and release evidence remain. |
| A1 | Partial | Identity, versioned fingerprints, transform invariance, similarity, cross-format parsing, cancellation, progress, and content-bound invalidation exist. Representative-corpus precision and supported-runtime review remain. |
| A2 | Partial | Indexing, archive processing, schedules, recovery, metadata, backups, printing records, and sidecar previews exist. Core format/sidecar gaps and full-library behavior remain. |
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
| B12 | Partial | Ten additional templates have executable portions. Five remain planned and all external acceptance is open. |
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

- Python service suite: 77 passed in 131.70 seconds at source commit
  bc29965. Python byte-compilation also passed.
- Frontend: 139 Vitest tests across 40 files passed. npm.cmd run build passed
  TypeScript and Vite. Existing OpenCascade externalization and large bundle
  warnings remain.
- IPC/CSP checks passed. The IPC check found 172 registered commands, 145
  literal frontend commands, 200 literal payloads, and 26 typed-helper
  payloads. No dynamic command call required manual review.
- STEP and IGES CAD fixture smoke checks passed with one mesh each.
- Locked Rust all-target tests: 190 passed, zero failed, eight ignored, plus
  one MockRuntime event test. The main binary target had zero tests.
  cargo fmt --check and all-target cargo check passed. Clippy completed
  with six existing warnings.
- Offline npm audit reported zero vulnerabilities at high severity or above
  using the cached audit database.
- The isolated Windows preview build succeeded and produced
  artifacts/preview/ModelVault-Preview.exe, 24,497,152 bytes, SHA-256
  B54B290AC6881169D0051AB07BC161E6A9CA85F478D21AADE8AA604B7F4F2D0A.
  It is unsigned and has not been launched interactively.
- Older unsigned MSI and NSIS packages exist under ignored validation
  artifacts from December 15. They predate this source checkpoint and have
  not been install or upgrade tested. No installer package was built from
  the current source.

Node 26.15.0/npm 11.21.3, Rust/Cargo 1.100.1, MSVC 19.44, and Windows SDK
10.0.26100.0 are accessible after supported Visual Studio environment
initialization. Node 22, uv, WiX v3, and NSIS are unavailable in the current
shell. The shell exposes about 7.9 GiB free on C:. It cannot establish whether
that capacity is the physical computer's free space or an execution
environment quota. The approved mapped test folder is not visible here.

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
1. Finish the remaining A1/A2 core functionality and close any concrete
   source-content/cache defects with focused regression tests.
2. Complete A3 reviewed physical-management and recovery requirements without
   weakening source preservation or explicit approval.
3. Close feasible A4 local validation and establish an explicitly provisional
   A5 development-preview baseline.
4. Build reusable B2 provider, model-management, CPU/GPU, remote-worker,
   scheduling, artifact, and provenance foundations.
5. Implement and test B3–B16 workflows and all 77 reference plus 15 additional
   templates, recording each entry's status.

Estimated effort is about 2–4 engineer-weeks for remaining Stage A work and
4–8 engineer-months for Stage B. This broad estimate assumes one experienced
developer and excludes hardware, review, licensing, and external-environment
waits.

### Current task and exact resume point

The latest source increment adds X04, a bounded text-to-raised-sign generator
that emits a closed two-material 3MF and fit report. Its implementation, API,
editor, gallery, and regression tests are committed in bc29965. The current
uncommitted increment updates permanent development priorities and prepares
an isolated preview. Next, continue Stage A P1 work after this checkpoint.
Use focused tests while developing and run broader suites at the next
integration boundary.

For complete historical checkpoints, see
[development history](DEVELOPMENT-HISTORY.md). For external manual and hardware
gates, see [the acceptance checklist](EXTERNAL-ACCEPTANCE-CHECKLIST.md).
