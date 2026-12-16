# Model-Vault / Meshory master roadmap

The current implementation and test results are recorded in [progress](PROGRESS.md).
Studio has an opt-in local workspace, a durable service, STL workflows and print
checks, and a TripoSR adapter awaiting real inference validation. See
[Studio requirements](AI-STUDIO-REQUIREMENTS.md) for remaining acceptance work.

Audit baseline: 2026-12-14, upstream `main` at `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. Development continues on `codex/meshory-development`, latest source commit `aee71dd`. Recent A2 work includes archive SHA-256 revalidation, bounded retries, offline/reconnect, semantic-index cancellation and progress, print accounting, shell-free slicer launching, portable path remapping, owner-scoped companion access, and undoable relocation metadata merges. The latest local gates passed 79 frontend tests across 26 files, 127 Rust tests with five opt-in diagnostics ignored, TypeScript/Vite build, IPC/CSP checks, all-target Cargo check/Clippy/format, and a no-bundle Windows Tauri build. Clippy retains seven existing warnings. The executable is unsigned, and installer generation, clean installation, upgrade, hardware, network and runtime gates remain open. See [progress](PROGRESS.md) for exact commands and status, and the linked audit, inventory, release and Stage B documents for scope.

Statuses mean: **implemented** = source is present; **verified** = the relevant automated or manual acceptance evidence exists; **partial** = some required behavior exists; **planned** = no implementation found; **blocked** = cannot proceed until a named dependency is available. Source presence alone is not release validation.

## Stage A — existing Model-Vault

| Milestone | Scope and acceptance | Status | Evidence / next action |
|---|---|---|---|
| A0 | Reconcile original phases 1–10 and v1.x work | partial | Historical mapping in [the audit](IMPLEMENTATION-AUDIT.md); current local runs include 79 Vitest and 119 Windows Cargo library tests, with five opt-in diagnostics ignored in the standard run, plus 47 Studio service tests. Release and runtime evidence remains open. |
| A1 | Exact identity, versioned geometry, approximate review and cancellation | partial | Algorithm 2 combines triangle-edge histograms with area-weighted surface covariance. Source-content/cache tests, transforms, mirrors, regular and uneven subdivisions, and negative fixtures pass locally. Six CI negatives and 16 local synthetic negatives yielded no candidates at 80%, which is not a representative corpus false-match rate. WebView2 runtime 3MF acceptance and broader precision measurements remain open. A local jsdom fixture verifies an equivalent one-triangle 3MF/OFF fingerprint. |
| A2 | Library, background work, archives, metadata, printing and relationships | partial | Archive indexing uses SHA-256 identity with stale-digest fallback, transactional revalidation and bounded extraction. Source indexing, scheduling, semantic metadata indexing, printing inventory and safe portable-path remapping have regression coverage. On Windows, portable import uses exact indexed paths and a single streamed case-insensitive path-component pass for unmatched absolute paths. Ambiguous matches and imported duplicates differing only by case are rejected. Relocation metadata merge now records before/after snapshots with explicit undo in the relocation view; later target edits block undo. The latest 127-test Rust suite passes archive cache invalidation, interruption, offline/reconnect, portable metadata matching and relationship lifecycle cases. Companion view/unlink/label edit is asset-scoped in Rust and React IPC. Remaining work includes broader A2 acceptance, real runtime and library-scale gates. See [feature inventory](FEATURE-INVENTORY.md) and [validation plan](validation-plan.md). |
| A3 | Reviewed physical organization and recovery | partial | Migration 024 and [file organization](file-organization.md) implement configurable plans, approved verified copies, cancellation, recovery and individually confirmed undo. The destination-junction swap regression passed in the latest Windows suite. An opt-in synthetic network-share regression passed a 16 MiB cross-volume transfer to a local workspace destination, temporary source unavailability, interrupted partial-output review, verified recovery, source preservation and undo. Copy and checksum verification took 2.79 seconds in the latest run. A local crash-recovery regression closes and reopens SQLite before explicit verification and undo of a completed partial output. A deterministic local competing-writer race test verifies the atomic destination create preserves external bytes and requires review. An opt-in Windows test now applies a temporary deny-write ACL to a unique share destination, verifies the production copy journal records access denied without creating output, restores inherited permissions, retries successfully and undoes only the copy. Whole-share outage, blocked OS reads, network-writer acceptance and real disk-full validation remain open. The current mapped-share race rerun was blocked before fixture creation by Windows network access denial. |
| A4 | Release validation, security, performance and packaging | partial | Unsigned debug NSIS/MSI packages were produced at `31289cb` but omit bundled 7-Zip and were not installed. A later no-bundle build at `320e9a2` succeeded; the current branch no-bundle build also passed and produced a 24,414,720-byte `modelvault.exe` at version 1.2.0. Its SHA-256 is recorded in [the release checklist](RELEASE-CHECKLIST.md). NSIS and WiX executables are unavailable, so no current installer was produced. Synthetic 10k/100k/500k benchmarks passed. Full bundled release, clean installation, upgrades, rollback and signing remain open. |
| A5 | Stable v1.x baseline | blocked | Core acceptance gaps and external release gates remain. Keep production readiness open; isolated AI work can proceed only after core regressions are resolved and the baseline is explicitly provisional. |

### Stage A validation gates

Use the commands in [the validation plan](validation-plan.md). The latest
local validation passed the frontend build and 79 Vitest tests across 26 files,
47 Studio service tests, CAD smoke tests, IPC/CSP checks, Rust formatting,
all-target Clippy and 117 Windows Rust tests with five ignored diagnostics. The
destination-junction race test passed in the latest full Rust run. A full
static-library link, clean installer generation, upgrades, hardware/runtime
measurements and external release gates remain open. The latest Cargo suite
used an ephemeral test-only rlib setting and does not validate static-library
packaging. Earlier results are recorded in the validation history.

## Stage B — integrated Meshory AI Studio

Reference research was captured on 2026-12-14 from [3D AI Studio tools](https://www.3daistudio.com/Tools), its [template catalog](https://www.3daistudio.com/templates), [Flow docs](https://docs.3daistudio.com/flow/overview), and [API docs](https://www.3daistudio.com/Platform/API/Documentation/overview). The detailed template list enumerates 77 entries: 35 printing, 32 game development, 5 product/e-commerce, and 5 branding/marketing, while an earlier navigation CTA says 73. That page inconsistency is recorded for follow-up. See individually tracked rows in [TEMPLATE-CATALOG.md](TEMPLATE-CATALOG.md) and individually tracked named tools in [AI-STUDIO-REQUIREMENTS.md](AI-STUDIO-REQUIREMENTS.md). Names and broad input/output modalities are cataloged as public reference facts; proprietary artwork, prompts, implementation, and branding are not copied.

Individual B milestone statuses and evidence are tracked in [AI-STUDIO-REQUIREMENTS.md](AI-STUDIO-REQUIREMENTS.md). Studio remains opt-in and the offline library remains available without its service. Stage A release acceptance is provisional. Milestones are:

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
5. Continue B0 and isolated B1/B2 design while external gates remain blocked; implement only behind explicit availability and feature controls.
6. Work through B3–B16 with real engines, per-entry acceptance evidence and honest blocked states. Do not claim gallery cards as implementations.
