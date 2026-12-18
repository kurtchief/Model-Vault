# Development progress

## Current status — 2026-12-17

### At a glance

- Branch `codex/meshory-development`, package version 1.2.0. Latest local
  implementation commit `c631ec6443f589a6d31e506830bf226254416d1c` follows
  synchronized head `022cb714ace8cb6517f34a924ac73dcaf6c19e0c` and is 387
  commits beyond `main`. The remote includes the two X09 commits and the earlier
  history reconciliation. The X09 push fast-forwarded successfully, and draft
  PR #1 was updated. The current Unicode search increment consists of source
  commit `c631ec6` plus this progress, audit and validation update. These are
  the outgoing commits pending a fresh command-specific push review. Keep
  `artifacts/` untracked and out of publication. Recovery refs and the verified
  local Git bundle preserve the complete development history.
- Estimated functional implementation is 68% for Stage A, 25% for Stage B,
  and 38% overall. Acceptance and release validation is estimated at 40% by
  scope, with 0 of 19 external checklist items cleared. These are broad
  scope-weighted estimates. Incomplete or unverified functionality remains
  open.
- Executable portions exist in 2 of 77 reference templates and 13 of 15
  additional templates. Three optional AI provider adapters are cataloged for
  TripoSR, ComfyUI, and rembg. None has completed real inference or hardware
  acceptance. X07 is an additional deterministic image-to-3MF engine.
- The full Studio service suite passed 102 tests in 140.97 seconds. The focused
  X11/gallery suite passed four tests and the X09 suite passed three. Coverage
  includes cancellation, bounds, closed STL/3MF topology and fit disclosures.
  Python byte-compilation and `git diff --check` passed. The latest frontend gate
  remains 139 Vitest tests across 40 files. The focused geometry suite passed
  13 tests after remote-history reconciliation. Before this search change the
  Rust gate passed 197 tests, with eight opt-in diagnostics ignored, plus one
  MockRuntime event test. The latest Rust run on the Unicode case-folding
  increment passed 199 library tests, ignored eight optional diagnostics, and
  passed one MockRuntime event test. Formatting, Clippy, and the Windows
  optimized release build passed. Clippy reports the same six existing
  warnings. The release build was a Cargo application build, not an installer.
- The isolated Windows no-bundle preview rebuilt successfully at
  `artifacts/preview/ModelVault-Preview.exe`, 24,492,544 bytes, SHA-256
  `A991C6269421465DE7216139AA5DEDA50A3B2213C3ADFD83FD6F90EFD8EEB122`.
  It is unsigned and has no installer. MSI/NSIS packaging was not generated.
- B2 now has a configurable 1–4 worker CPU pool, one single-job lane per
  detected CUDA device, and a serialized provider lane. Provider work reserves
  every reported CUDA lane while local ComfyUI device affinity is unknown.
  Separate TripoSR requests can use different devices concurrently. Memory
  reservation, real inference and hardware measurements remain open. Resume
  with residual A2 format/runtime gaps, then A3 and feasible A4/A5 gates.
- Node.js 26.15.0, npm 11.21.3, Rust/Cargo 1.100.1, MSVC and the Windows SDK
  are accessible. A full Python test run needs a short repository-local
  `--basetemp` in this sandbox because the default temporary path exceeds the
  Windows limit when artifact names are expanded. Python 3.12.16 is accessible
  through the existing service virtual environment. `py`, `uv`, WiX and NSIS
  are not available through this shell. Its visible C: volume reports about
  7.95 GiB free, but host-level volume queries are denied, so physical-host
  capacity cannot be confirmed. Network-share, desktop, installer, Node 22,
  Linux and GPU acceptance remain unavailable here.
- Draft PR #1 remains open and draft against `main`. Windows validation #86 and
  Dependency audit #81 both passed for X09 head
  `022cb714ace8cb6517f34a924ac73dcaf6c19e0c`. Hosted
  validation for the Unicode search commit will start after its reviewed push.
  Earlier normal Git pushes were permitted through command-specific approval.
  The prior `create_blob` denial remains uncleared and was not retried. It does
  not block independently reviewed Git pushes. Manual preview and external
  acceptance, plus WiX/VBScript setup if MSI packaging is required, remain
  external gates.

### Repository and synchronization

The development branch is based on upstream `main`
`18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. Merge commit `bdc119b` preserves
the three formerly remote-only commits as ancestors. The latest synchronized
checkpoint is X09 documentation commit
`022cb714ace8cb6517f34a924ac73dcaf6c19e0c`. The X09 source and docs were
fast-forward pushed after the normal reviewed approval, without rewriting
history, and draft PR #1 was updated. Windows validation #86 and Dependency
audit #81 both passed on that head. Source commit `c631ec6` adds the current
A2 search implementation. This source increment and its status documents are
the outgoing range pending its own review. See `docs/SYNC-REVIEW.md` for the
inventory. Recovery refs and the verified local Git bundle remain preserved.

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
| A2 | Partial | Indexing, archive processing, schedules, recovery, metadata, backups, printing records, and sidecar previews exist. Shared search now applies NFC normalization plus Unicode lowercase, including library folder filtering and archive-folder comparison. First-install restore failures now remove only their partial catalog output while retaining the staged backup. Core format/sidecar gaps and full-library behavior remain. |
| A3 | Partial | Reviewed copy plans, checksums, journal recovery, retry, and undo exist. Some physical-management scope and external filesystem acceptance remain. |
| A4 | Partial | Local builds, tests, static security checks, and diagnostics pass. Current installers, clean upgrade/rollback, signing, and Node 22 CI remain. |
| A5 | Partial | Isolated development preview is built. Core implementation and external release gates are still open. |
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
| B12 | Partial | Thirteen additional templates have executable portions. X09 generates a dimensioned single-piece trophy cup in closed STL/3MF with an opening/wall fit report. Handles, engraving and physical strength acceptance remain open. X11 remains flat-bottomed and is not baseplate-compatible. X08 and X13 remain unimplemented, as does all external acceptance. |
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
  shell-visible C: volume reports 7.95 GiB free, while host-level CIM and
  `fsutil` queries are denied. Physical-host capacity is unknown. This shell
  cannot reach the authorized mapped test folder.

### Defects, blockers, and effort

No critical automated regression is currently reproduced. Stage A and B still
contain substantial P1 functionality gaps. Noncritical issues include six
existing Clippy warnings and frontend externalization/chunk-size warnings.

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

Next major tasks:
1. Continue residual A2 format, sidecar, search, and full-library
   functionality, prioritizing gaps with data-loss or indexing impact.
2. Continue locally executable A3 recovery cases and close feasible A4/A5
   gates. The preview remains provisional while installer and runtime acceptance
   are unavailable.
3. Implement the remaining feasible B12 templates X08 and X13, and improve
   X11 mating interfaces while preserving its explicit current limits.
4. Extend B2 with model setup and remote-worker lifecycle. Real inference,
   hardware and GPU memory validation need a reachable worker.
5. Build reusable B3–B8 processing engines, then implement verified reference
   templates with per-entry evidence.

Estimated effort is about 2–4 engineer-weeks for remaining Stage A work and
4–8 engineer-months for Stage B. This broad estimate assumes one experienced
developer and excludes hardware, review, licensing, and external-environment
waits.

### Current task and exact resume point

The latest implementation commit is `c631ec6443f589a6d31e506830bf226254416d1c`.
It adds full default Unicode case folding to the shared SQLite search function
while retaining canonical normalization and an ASCII fast path. Focused tests
cover sharp-s expansion, Greek sigma, ligatures and default dotted-I behavior.
The locked offline Rust suite passed 199 tests, with eight optional diagnostics
ignored, plus one MockRuntime event test. Formatting and Clippy passed, with six
existing warnings. The locked Windows release build succeeded. Continue with
remaining A2 format, sidecar and runtime gaps, then locally executable A3/A4
work. Locale-specific matching, network shares, installer packaging, desktop
launch and production acceptance remain open.

For complete historical checkpoints, see
[development history](DEVELOPMENT-HISTORY.md). For external manual and hardware
gates, see [the acceptance checklist](EXTERNAL-ACCEPTANCE-CHECKLIST.md).
