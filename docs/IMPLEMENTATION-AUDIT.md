# Implementation audit

## Snapshot

- Audited: 2026-12-14 (America/Chicago).
- Upstream: `https://github.com/kurtchief/Model-Vault`, default `main` resolved with `git ls-remote` to `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`.
- Starting tree: clean `main`; dedicated branch created as `codex/meshory-development` from that exact commit.
- Application version: 1.2.0 in `package.json`, `src-tauri/Cargo.toml`, and `src-tauri/tauri.conf.json`.
- Stack: Tauri 2, React 19/TypeScript, Rust, SQLite, Three.js. Frontend has Vitest tests; Rust has inline unit tests; Windows validation and packaging workflows exist.
- Nested agent instructions: `rg --hidden --files -g AGENTS.md` found only root `AGENTS.md`.
- Lockfiles: no `package-lock.json`, npm shrinkwrap, or `src-tauri/Cargo.lock` is tracked at baseline. Dependency ranges and the generated Rust lock state therefore require release/security follow-up.

## History and implementation evidence

`README.md` contains an implementation journal for phases 1–10, v1.1 background/thumbnail/relocation work, a proposed safe-file-management v1.9, and later v1.2 work. Git history contains ten ordered v1.2 milestone commits (geometry fingerprint persistence through integration/regression follow-up) and earlier implementation commits. Phases 1–10 are largely represented in source, but README claims are not equivalent to a verified release. `docs/v1.2-release.md` explicitly calls the build a candidate and identifies no 3MF geometry fingerprint, no automatic physical cleanup, manual duplicate analysis, and archive/hash caveats.

The historical README also records known functional limits that remain relevant during validation: scan cancellation cannot interrupt a blocked network call; search uses ASCII case-folding rather than full Unicode/FTS; external OBJ/FBX sidecars and some GLB/KTX2 assets are unsupported; OFF triangulation assumes convexity; scheduled/background jobs do not form one durable resumable queue; interrupted scans restart rather than resume at a file cursor; manual interrupted scans require a manual restart; and Windows tray, hidden WebView workers, WebView2/WASM/PDF, format fixtures and installer behavior need runtime checks. Folder monitoring events are in memory and continuous changes may defer scans. These items must be tested and either fixed or retained as explicit limitations.

Current schema migrations 001–021 cover catalog, scan, archive, printing, organization, semantic embeddings, power, hardening, cache, scheduler, archive state, recursion, thumbnail jobs, relocation history, model sets, reconnect undo, geometry fingerprints, archive hashes, and duplicate review. Tests are present in `tests/`, frontend `src/*.test.ts`, and inline Rust modules. Their presence does not establish successful execution.

Detailed evidence and gaps are in [FEATURE-INVENTORY.md](FEATURE-INVENTORY.md). At a high level, the v1.2 library core is broad; A1 is partially implemented and lacks representative false-match evidence; A2 has substantial features but runtime/recovery/scale validation is incomplete; A3 has no physical organization implementation; A4/A5 have not passed their gates. PR CI later verified the frontend build/tests and Rust tests, but it does not cover the full release gates. Meshory B1–B16 has not been implemented. B0 research is recorded in [TEMPLATE-CATALOG.md](TEMPLATE-CATALOG.md).

## Baseline commands and results

| Command | Result |
|---|---|
| `git status --short --branch` | clean `main` at start; branch creation then succeeded on `codex/meshory-development`. |
| `git ls-remote origin refs/heads/main` | `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c refs/heads/main` (matched checked-out `origin/main`). |
| `node --version` | `v24.24.0`. |
| `npm test` | Could not start: `npm` is not recognized. |
| `npm run build` | Could not start: `npm` is not recognized. |
| `cargo test --manifest-path src-tauri/Cargo.toml` | Could not start: `cargo` is not recognized. |
| `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` | Could not start: `cargo` is not recognized. |
| Python benchmark / audit | Not run; only the WindowsApps Python execution alias was found, not a confirmed interpreter. |
| Windows installer / runtime | Not run in this environment. Workflows exist under `.github/workflows/`. |

These local baseline attempts are environment blockers, not successful checks and not evidence of code test failures. Later CI evidence is recorded below. The development branch is based on the unchanged upstream commit; subsequent audit and test commits are local branch work.

## CI verification since the local baseline

On PR head `68d3c6b9f50387d337cfd35bb4efc84e4cd0e160`, Windows validation run [#74](https://github.com/kurtchief/Model-Vault/actions/runs/49318431339) passed `npm install --no-audit --no-fund`, `npm run build`, `npm test`, and `cargo test --manifest-path src-tauri/Cargo.toml`. Vitest reported 27 tests across 8 files; Rust reported 26 tests, 0 failed. This includes the new A1 geometry fixtures. Formatting, installer packaging/runtime, and the full validation plan remain unverified.

Dependency audit run [#69](https://github.com/kurtchief/Model-Vault/actions/runs/49318431295) passed `npm audit --audit-level=high` and exited successfully from `cargo audit --file src-tauri/Cargo.lock`, but Rust audit reported six warnings. The run generated an untracked `Cargo.lock`; exact findings and follow-up are in [RELEASE-CHECKLIST.md](RELEASE-CHECKLIST.md). No npm lock or Cargo lock is committed, so dependency resolution is not reproducible. `glib 0.18.5` is flagged for unsound `VariantStrIter` behavior, fixed upstream at >=0.20.0; current Tauri bundle targets are Windows NSIS/MSI, while the finding is from the transitive GTK/Linux stack. This is platform-specific evidence, not permission to suppress or call the complete dependency graph clean.

## Risk and issue register

1. **Local toolchains unavailable:** no npm or Rust/Cargo executable; CI verified build and tests, but formatting and local packaging/runtime checks remain open.
2. **Reproducibility and audit warnings:** frontend package ranges are not backed by a checked-in npm lock; Rust dependencies are not backed by a checked-in Cargo lock. Audit reported six warnings (see release checklist). Identify viable upgrades or document target-specific limitations; generate and review committed locks in a fully provisioned environment.
3. **Geometry evidence:** existing signatures and similarity are heuristic. The initial mirrored, degenerate, subdivided, transformed, unrelated, and cross-format fixtures pass in CI. Add broader retessellation cases and measure candidate precision on representative fixtures. Never merge automatically.
4. **Physical file operations absent:** implement A3 only after a read-only plan and disposable fixtures cover conflicts, symlinks/reparse points, cross-volume copy verification, interruption, network loss, disk-full, recovery and undo.
5. **Release gates open:** validation plan has not been executed; signing, updater manifest, installer upgrades/rollback and benchmarks remain unverified.
6. **Meshory not present:** avoid claiming the existing catalog metadata assistant is an AI Studio. Engines, deployment, GPU compatibility, licenses and reference acceptance remain research/implementation work.

## Resume order

Read `AGENTS.md`, this audit, and `docs/PROGRESS.md`; verify branch/status; continue A1 and A2 evidence and implementation. Use CI for npm/Rust tests while local toolchains remain unavailable. Keep formatting, A4/A5 and security gates open until actual evidence is collected. Proceed to isolated Meshory work only under the explicit provisional-baseline condition in `AGENTS.md`.
