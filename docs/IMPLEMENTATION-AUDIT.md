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

Detailed evidence and gaps are in [FEATURE-INVENTORY.md](FEATURE-INVENTORY.md). At a high level, the v1.2 library core is broad; A1 is partially implemented and lacks required false-match evidence; A2 has substantial features but runtime/recovery/scale validation is incomplete; A3 has no physical organization implementation; A4/A5 have not passed their gates. Meshory B1–B16 has not been implemented. B0 research is recorded in [TEMPLATE-CATALOG.md](TEMPLATE-CATALOG.md).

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

These are environment blockers, not successful checks and not evidence of code test failures. No dependency installation or source-code test changes are represented as having occurred. The base commit is unchanged on the development branch at the time of this audit.

## Risk and issue register

1. **Toolchains unavailable:** no npm or Rust/Cargo executable, no local package install. Arrange Node 22/npm and stable Rust/MSVC/Windows SDK or use the existing Windows Actions workflow. Re-run exact commands and record logs.
2. **Reproducibility:** frontend package ranges are not backed by a checked-in npm lock; Rust dependencies are not backed by a checked-in Cargo lock. Generate and review locks in a fully provisioned environment before changing dependency policy.
3. **Geometry evidence:** existing signatures and similarity are heuristic. Add fixtures for mirrored, degenerate, retessellated, transformed, and unrelated geometry; measure candidate precision. Never merge automatically.
4. **Physical file operations absent:** implement A3 only after a read-only plan and disposable fixtures cover conflicts, symlinks/reparse points, cross-volume copy verification, interruption, network loss, disk-full, recovery and undo.
5. **Release gates open:** validation plan has not been executed; signing, updater manifest, installer upgrades/rollback and benchmarks remain unverified.
6. **Meshory not present:** avoid claiming the existing catalog metadata assistant is an AI Studio. Engines, deployment, GPU compatibility, licenses and reference acceptance remain research/implementation work.

## Resume order

Read `AGENTS.md`, this audit, and `docs/PROGRESS.md`; verify branch/status; provide the missing toolchains; run and diagnose the Stage A baseline; then close A1 gaps and A2 validation before A3. Keep A4/A5 open until actual evidence is collected. Proceed to isolated Meshory work only under the explicit provisional-baseline condition in `AGENTS.md`.
