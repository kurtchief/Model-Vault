# Development progress

Updated: 2026-12-14 (America/Chicago)

## Repository state

- Upstream `main` verified via `git ls-remote`: `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`.
- Starting branch was clean `main` at the same commit; application version is 1.2.0 in package, Cargo and Tauri metadata.
- Development branch: `codex/meshory-development`, based directly on that upstream commit.
- Latest A1 test increment: local `8e03522` (`test: measure geometry candidate false positives`), mirrored remote head `8a505b7475e9db3671c55712b73321cacb91b98d`. Latest audit workflow/docs commit: local `646227a`, mirrored remote head `beb21ca0ded1e99951225e97080851b2c167c492`. At the start of this continuation, local HEAD was `5c37acc` and remote `codex/meshory-development` was `68d3c6b`; their file trees matched. Local merge commits connect the incremental history with the GitHub API mirror without rewriting commits. Base source commit remains `18679a9d3533fe4eaa1e3dce06c5b810fbd60c4c`.
- No user changes were present at start. This increment adds regression tests and documentation; it does not change production app code.

## Stage and milestone

Stage A, A1 geometry identity regression coverage. A0 audit documentation is committed. The source has broad phase 1–10 and v1.1/v1.2 implementations, but source presence is not verification. A1 and A2 still have implementation/acceptance gaps, A3 physical organization is absent, A4/A5 gates remain open. Meshory B1–B16 is absent; B0 public research and row-by-row tool/template inventories have been documented as a baseline.

## Work completed in this session

- Read root `AGENTS.md` and the supplied request in full. No nested AGENTS.md file was found.
- Confirmed the current upstream default branch hash with the remote; created a dedicated branch from it.
- Audited package/Cargo/Tauri versions, source tree, migration list, test locations, current CI workflows, validation plan and v1.2 release notes.
- Recovered the exact ten v1.2 milestone titles and commit IDs from upstream history and mapped each to current source, CI evidence and remaining acceptance in `docs/IMPLEMENTATION-AUDIT.md`.
- Expanded A1 negative-case measurement to compare a box reference against six known nonidentical primitive fixtures at the UI's 80% threshold. Windows CI observed 0/6 candidates; treat this as a small fixture sample, not a library-wide rate.
- Expanded the cross-format geometry equality fixture from STL/OFF to OBJ and PLY as well; this additional parser coverage is awaiting CI before its result is counted.
- Recorded baseline attempts and blockers below.
- Committed the required roadmap, feature inventory, implementation audit, release checklist, AI Studio requirements/architecture, and reference template catalog in `fb569ba`.
- Recorded 77 individually listed public reference templates (35/32/5/5) and the 15 extra required templates. The source page's earlier navigation CTA says 73 while its detailed listing totals 77; the discrepancy is recorded rather than silently resolved. Added a per-tool matrix for 60 named reference workflows; the site advertises 100+ image tools but does not publicly enumerate all of them.
- A1 source increment `fcf93a8` added geometry fixtures for reflected signatures, uniformly subdivided boxes, degenerate-only geometry, unrelated sphere/box geometry, equivalent STL/OFF triangles, a real file-hash byte-change check, and a negative aspect-ratio candidate constrained below the default 80% overlap threshold. UI wording separates approximate candidates from exact SHA-256 duplicates.
- Native `git push` could not authenticate (`fatal: unable to get password from user`). Published a GitHub API mirror on the same branch; remote snapshot `836b62e` was corrected in `54556db` to preserve root `AGENTS.md` and match local canonical blobs. Fetched and merged that remote history as `3617b3b` without rewriting commits; verified the local file tree matches the remote branch tree.
- Opened draft PR [#1](https://github.com/kurtchief/Model-Vault/pull/1) to run repository validation. Latest Windows validation run `49325456422` succeeded on `beb21ca0ded1e99951225e97080851b2c167c492`: frontend install/build and 28 Vitest tests passed; Windows `cargo test` passed (26 tests). Dependency audit run `49325456374` passed its configured exit gate and traced the six Rust advisory paths; the audit warnings remain open.

## CI verification update

| Workflow / exact command | Result on PR head `beb21ca0ded1e99951225e97080851b2c167c492` |
|---|---|
| Windows validation #77 / `npm install --no-audit --no-fund` | Passed on `windows-latest` with Node 22. |
| Windows validation #77 / `npm run build` | Passed. |
| Windows validation #77 / `npm test` | Passed: 28 tests across 8 files, including 9 geometry fingerprint tests. The six known negative fixtures yielded 0 candidates at 80%. |
| Windows validation #77 / `cargo test --manifest-path src-tauri/Cargo.toml` | Passed: 26 tests; 0 failed. |
| Dependency audit #72 / `npm audit --audit-level=high` | Passed at the configured high-severity threshold. |
| Dependency audit #72 / advisory dependency tree traces + `cargo audit --file src-tauri/Cargo.lock` | Tree traces and audit command passed; audit reports six warnings. `chrono` is direct; Linux GTK/Tauri paths contain `glib`/`proc-macro-error`, and `tauri-plugin-single-instance` brings in zbus/zvariant warnings. Exact chains are in `docs/RELEASE-CHECKLIST.md`. |

The `glib` advisory concerns `VariantStrIter` and the tree trace shows it on the transitive GTK/Linux stack; the app's current bundle targets are Windows NSIS/MSI. This is not a blanket resolution: supported-target dependency review remains open. The audit workflow generates `Cargo.lock` transiently; no lockfile is tracked, so resolution is not yet reproducible. The trace confirms `chrono` is a direct dependency; RustSec recommends assessing `jiff` or `time`. No dependency upgrade has been made pending compatibility and target review.

## Baseline checks

| Command | Result |
|---|---|
| `node --version` | `v24.24.0` |
| `npm test` | Not run: `npm` executable is missing. |
| `npm run build` | Not run: `npm` executable is missing. |
| `cargo test --manifest-path src-tauri/Cargo.toml` | Not run: `cargo` executable is missing. |
| `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check` | Not run: `cargo` executable is missing. |
| Python benchmark | Not run: Python WindowsApps alias exists but interpreter was not confirmed. |
| Windows build/install | Not run in this environment. Existing CI workflows are available. |

These local attempts are not application-code failures. Subsequent CI did pass the frontend build/tests and Rust tests; see the CI verification table. Local formatting and packaging/runtime checks remain blocked.

## Outstanding requirements

1. Continue A1 acceptance with broader retessellation and measured candidate false-match fixtures; keep similarity review-only.
2. Continue reconciling original phases 1–10 and subsequent v1.x plans against full git history and source; v1.2 milestones 1–10 are now individually mapped in the implementation audit.
3. Local environment still lacks npm, Cargo, Rust, and a confirmed Python interpreter. CI ran npm build/tests and Windows cargo tests; run `cargo fmt --manifest-path src-tauri/Cargo.toml -- --check`, Python benchmarks, and local packaging/runtime checks on a provisioned machine.
4. A2: close implementation gaps and run offline/UNC/malformed archive, backup/restore injection, worker cancellation/recovery, large-catalog and format fixture checks.
5. A3: design and implement safe organization plans/journal/copy verification/recovery/undo; test on disposable libraries only.
6. A4/A5: execute `docs/validation-plan.md`, benchmarks and Windows installer/update gates. Keep release status at implementation candidate until evidence exists.
7. Assess a compatible `chrono` migration, check Tauri plugin upgrades for Linux GTK/D-Bus warnings, and add npm/Cargo lockfiles only with reviewed resolution evidence.
8. Only when Stage A is stable and external validation is the sole blocker, continue isolated Stage B implementation behind availability and feature controls. Implement a real worker and templates, not gallery-only placeholders.
9. Complete B0 engine/code/model/output license investigation and hardware compatibility before selecting providers; validate each Tesla T4 independently. Do not deploy to Proxmox or publish production releases without authorization.

## Resume instructions

Start in `C:\Source\GitHub\Model-Vault`. Read `AGENTS.md`, `docs/MASTER-ROADMAP.md`, `docs/IMPLEMENTATION-AUDIT.md`, and this file. Run `git status --short --branch`, `git log -5 --oneline --decorate`, and inspect `git diff` before editing. Continue on `codex/meshory-development`; do not reset/rebase/force-push. Continue A1 acceptance and A2 audit, keep release gates open, and refresh this file with exact commit/test evidence after each increment.
