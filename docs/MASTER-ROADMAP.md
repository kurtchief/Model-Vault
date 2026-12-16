# Model-Vault / Meshory master roadmap

The current implementation and test results are recorded in [progress](PROGRESS.md).
Studio has an opt-in local workspace, a durable service, STL workflows and print
checks, and a TripoSR adapter awaiting real inference validation. See
[Studio requirements](AI-STUDIO-REQUIREMENTS.md) for remaining acceptance work.

Audit baseline: 2026-12-14, upstream `main` at `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. Development continues on `codex/meshory-development`. The latest A2 increments add persisted bounded scan retries and local offline/reconnect coverage, print-accounting correction and shell-free slicer argument regressions, safe portable path remapping with failed-export cleanup, and semantic-index cancellation, progress, stale-vector validation, and per-request remote endpoint consent. The 114-test Windows Rust library suite, formatting, all-target check, and Clippy pass under the low-debug test profile. Clippy reports seven existing warnings. The frontend suite passes 67 tests across 22 files, the Studio service suite passes 47 tests, and X01 generates bounded closed STL/3MF image relief with a flat back for a separately attached adhesive magnet. Folder monitoring bounds continuous-event debounce to five minutes while retaining its 15-second quiet period. Archive indexing reuses a stable scanner digest when available and rechecks cache-matching digests. The no-bundle debug build attempted on `8935368` reached static library generation and failed with OS error 112 from the sole C: volume. NSIS and WiX are absent, so no installer was produced. Synthetic catalog benchmarks cover 10k, 100k and 500k records on the Windows host. Archive hashing has a separate local-only throughput diagnostic. The expanded 16-shape A1 fixture and uneven-subdivision test passed. The destination-junction race test is present but its local fixture was skipped because Windows denied creating a disposable junction. See [progress](PROGRESS.md) for current validation and blockers, and the linked audit, inventory, release, and Stage B requirements documents for scope.

Statuses mean: **implemented** = source is present; **verified** = the relevant automated or manual acceptance evidence exists; **partial** = some required behavior exists; **planned** = no implementation found; **blocked** = cannot proceed until a named dependency is available. Source presence alone is not release validation.

## Stage A — existing Model-Vault

| Milestone | Scope and acceptance | Status | Evidence / next action |
|---|---|---|---|
| A0 | Reconcile original phases 1–10 and v1.x work | partial | Historical mapping in [the audit](IMPLEMENTATION-AUDIT.md); current local runs include 67 Vitest, 114 Windows Cargo tests, and 47 Studio service tests. The Rust suite used an ephemeral rlib-only test configuration because static-library linking exceeded the available C: space. Full static-library build, release and runtime evidence remains open. |
| A1 | Exact identity, versioned geometry, approximate review and cancellation | partial | Algorithm 2 combines triangle-edge histograms with area-weighted surface covariance. Source-content/cache tests, transforms, mirrors, regular and uneven subdivisions, and negative fixtures pass locally. Six CI negatives and 16 local synthetic negatives yielded no candidates at 80%, which is not a representative corpus false-match rate. WebView2 runtime 3MF acceptance and broader precision measurements remain open. A local jsdom fixture verifies an equivalent one-triangle 3MF/OFF fingerprint. |
| A2 | Library, background work, archives, metadata, printing and relationships | partial | Migration 023 binds archive indexes and member hashes to source SHA-256. Scan and user extraction cancellation reach archive hashing, ZIP member reads, transactional publication, scan-time and extraction-time 7-Zip processes. The scanner's stable archive digest is reused when available. A digest equal to the cached identity is re-read before cache reuse, and changed indexes are verified after member enumeration. Migration 026 persists scheduled retry state and scan-origin markers. Partial, failed, or interrupted scheduled scans retry after 30/60/120 seconds, capped at three attempts. Startup recovery and completion update scan status, retry state, and markers transactionally. Manual scans do not consume scheduled retries. Schedule changes clear retry state and reset the next due time. Portable metadata remapping rejects parent escapes, JSON export removes partial output after failure, and database tests verify preview/apply transaction behavior plus relationship preservation on full catalog restore. Regressions cover same-size/same-time archive replacement, stale digests, member/hash/thumbnail invalidation, extraction cleanup, malformed/truncated archives, local offline/reconnect, bounded retries, historical-rate multi-spool corrections, atomic rollback and shell-free slicer argument construction. The 114-test Rust library suite passes with prompt cancellation, provider HTTP error handling, stale/corrupt-vector rebuild, batch rollback, concurrent-refresh preservation, byte-bounded vector reads, progress-state coverage, and remote HTTPS/consent enforcement. The standard static-library Cargo test link remains blocked by the C: disk limit. A synthetic in-memory cached semantic-index sweep processed 500,000 rows in 9.135 seconds at about 54,737 rows per second. It excludes provider latency and disk-backed catalog behavior. Live network, background runtime, actual slicer process, broader format and restore gates remain. |
| A3 | Reviewed physical organization and recovery | partial | Migration 024 and [file organization](file-organization.md) implement configurable plans, approved verified copies, cancellation, recovery and individually confirmed undo. A Windows regression checks that a destination changed into a junction after review is rejected before writing, but the local junction fixture was skipped because creation was denied. Real reparse, network, permission and disk-full validation remain open. |
| A4 | Release validation, security, performance and packaging | partial | Unsigned debug NSIS/MSI packages were produced at `31289cb` but omit bundled 7-Zip and were not installed. A later no-bundle build at `8935368` failed during static-library generation with OS error 112. Synthetic 10k/100k/500k benchmarks passed. Full bundled release, clean installation, upgrades, rollback and signing remain open. |
| A5 | Stable v1.x baseline | blocked | Core acceptance gaps and external release gates remain. Keep production readiness open; isolated AI work can proceed only after core regressions are resolved and the baseline is explicitly provisional. |

### Stage A validation gates

Use the commands in [the validation plan](validation-plan.md). The latest
local validation passed the frontend build and 67 Vitest tests across 22 files, 47 Studio
service tests, CAD smoke tests, IPC/CSP checks, Rust formatting, all-target
Clippy and 114 Windows Rust tests. The destination-junction race test was
skipped because this environment denied junction creation. A full static-
library link, clean installer generation, upgrades, hardware/runtime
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
