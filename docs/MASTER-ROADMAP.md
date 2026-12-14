# Model-Vault / Meshory master roadmap

Audit baseline: 2026-12-14, branch `codex/meshory-development`, upstream `main` at `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`. Package, Cargo, and Tauri config all report version 1.2.0. See [implementation audit](IMPLEMENTATION-AUDIT.md), [feature inventory](FEATURE-INVENTORY.md), [release checklist](RELEASE-CHECKLIST.md), [AI Studio requirements](AI-STUDIO-REQUIREMENTS.md), [architecture](AI-STUDIO-ARCHITECTURE.md), [template catalog](TEMPLATE-CATALOG.md), and [progress](PROGRESS.md).

Statuses mean: **implemented** = source is present; **verified** = the relevant automated or manual acceptance evidence exists; **partial** = some required behavior exists; **planned** = no implementation found; **blocked** = cannot proceed until a named dependency is available. Source presence alone is not release validation.

## Stage A — existing Model-Vault

| Milestone | Scope and acceptance | Status | Evidence / next action |
|---|---|---|---|
| A0 | Reconcile original phases 1–10 and later v1.x work against source, migrations, tests, and history; establish a clean baseline. | partial | README implementation journal, `docs/validation-plan.md`, migrations 001–022, and commit history provide evidence. The ten v1.2 milestone commits are individually mapped in `docs/IMPLEMENTATION-AUDIT.md`; continue checking earlier phases and v1.x requirements against full history. Local baseline commands were blocked by missing npm/Rust toolchains; later PR CI passed frontend and Rust tests but did not close full validation. |
| A1 | Exact hashes plus versioned approximate geometry signatures; transform invariance; cross-format/tessellation behavior; persistent cache and invalidation; progress, pause, cancel, retry, review; adversarial mesh coverage; no automatic merging. | partial | Windows CI run `49325456422` passed 28 frontend and 26 Rust tests; 9 geometry tests include a six-negative primitive set with 0/6 candidates at 80%. This small fixture result does not establish a library false-match rate. Local follow-ups add OBJ/PLY parser fixtures, 3MF archive structure/size/count fixtures and bounded 3MF indexing, algorithm-version cache selection, source-content SHA-256, same-size/same-timestamp invalidation, and worker termination tests; none have run in CI yet. ThreeMFLoader parser equivalence still needs a browser test; broader retessellation/corpus evidence remains open. |
| A2 | Reliable library indexing, background work, archives, thumbnails/cache, recovery, backups, relocation/reconnect, metadata undo, organization/search, semantic metadata, printing and relationships. | partial | Broad implementation exists across Rust modules and React screens; see feature inventory. Local follow-ups validate archive snapshots around extraction/preview and clean partial archive outputs; tests are unrun. Archive member index/hash cache identity still needs content-hash invalidation for same-size/same-timestamp replacements. Outstanding format/sidecar, archive resource, large/offline library and failure-injection validation remains. Verify requirements against original history. |
| A3 | Read-only organization plans, rules, conflict review, copy-only consolidation, explicit approval, verified cross-volume transfers, durable journal, recovery/undo; never overwrite/delete silently. | partial | A local branch follow-up adds a read-only destination planner for up to 100 selected models, with optional project grouping, safe Windows path components, source metadata checks and existing/in-plan conflict detection. No folder creation, copying, overwrite, or deletion is wired. Frontend/Rust checks are unrun; continue with persisted plan review, explicit copy approval, verified transfers and a durable recovery/undo journal using disposable fixtures. |
| A4 | Validation plan, migrations/recovery/security/archive/format/performance gates, Windows clean install/upgrade/rollback, signed updater and Authenticode readiness. | blocked | PR CI passed frontend build/tests and 26 Rust tests; `docs/validation-plan.md` is otherwise unexecuted. Local npm/Cargo are unavailable; format, installer/WebView2 runtime, signing, archive, migration, recovery, and performance gates remain open. |
| A5 | Stable v1.x implementation candidate with all feasible regression gates passing and external gates named. | blocked | Current 1.2.0 is explicitly a candidate. Keep production readiness open. Resume after toolchains are available; AI work may proceed only in isolated modules while this baseline is provisional. |

### Stage A validation gates

Use the commands in [the validation plan](validation-plan.md). Required evidence includes frontend build/tests, Rust tests/format, IPC argument audit, all schema upgrades, archive abuse cases, restore failure injection, format fixtures, synthetic 10k/100k/500k database benchmarks, representative runtime measurements, and Windows EXE/MSI install/upgrade/rollback. PR CI run `49325456422` passed frontend build/tests and 26 Rust tests; local baseline attempts for npm, cargo test, and cargo fmt could not launch because executables were missing. The newer cross-format and worker lifecycle checks have not run; all other gates remain open.

## Stage B — integrated Meshory AI Studio

Reference research was captured on 2026-12-14 from [3D AI Studio tools](https://www.3daistudio.com/Tools), its [template catalog](https://www.3daistudio.com/templates), [Flow docs](https://docs.3daistudio.com/flow/overview), and [API docs](https://www.3daistudio.com/Platform/API/Documentation/overview). The detailed template list enumerates 77 entries: 35 printing, 32 game development, 5 product/e-commerce, and 5 branding/marketing, while an earlier navigation CTA says 73. That page inconsistency is recorded for follow-up. See individually tracked rows in [TEMPLATE-CATALOG.md](TEMPLATE-CATALOG.md) and individually tracked named tools in [AI-STUDIO-REQUIREMENTS.md](AI-STUDIO-REQUIREMENTS.md). Names and broad input/output modalities are cataloged as public reference facts; proprietary artwork, prompts, implementation, and branding are not copied.

All B milestones are currently **planned** unless a row states otherwise in [AI-STUDIO-REQUIREMENTS.md](AI-STUDIO-REQUIREMENTS.md). Stage B may begin in isolated modules once Stage A implementation is stable and only external validation is blocked. It must not weaken the offline library path or change existing catalog behavior. Milestones are:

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
