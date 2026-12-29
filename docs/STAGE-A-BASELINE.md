# Model-Vault provisional Stage A baseline

## Baseline identity

- **Status:** provisional functional baseline; production release acceptance
  remains open.
- **Application:** Model-Vault `1.2.0`.
- **Exact source commit:** `26e9dcee84b84681184d977c505b4601a525af21`.
- **Development branch at baseline:** `codex/meshory-development`.
- **Protected local reference:** `codex/model-vault-stage-a-provisional-1.2.0`.
- **Source state:** clean committed tree at the identified commit. The test-only
  `jsdom`/`parse5` dependency fix is included. Runtime application source in
  the packaged `2c0c80a` snapshot is unchanged through the baseline; see the
  applicable build and validation evidence below.
- **Synchronization:** baseline commit is on the authorized GitHub development
  branch. At establishment, the branch was synchronized with zero unpublished
  commits and draft PR #1 was current. No merge or production release is
  implied.

This baseline closes the **Stage A functional completion gate** under the
user's explicit approval. It does not close production acceptance and does not
claim that the installers have been installed or exercised.

## Functional completion

The fixed original Model-Vault register is complete: **19/19 functional
packages; zero original functional requirements outstanding**. The package
crosswalk, acceptance criteria and evidence are in
[STAGE-A-COMPLETION.md](STAGE-A-COMPLETION.md). The recovered v1.2 requirements
include exact identity, versioned geometry fingerprints, transform-invariant
review, background analysis/cancellation/progress, archive duplicate review,
content-based archive invalidation, and the original library, recovery and
safe file-management requirements. Similarity remains review-only; it does
not automatically merge or delete assets.

## Automated validation evidence

Recorded results applicable to this source baseline:

- Locked offline Windows Rust suite: **216 passed**, eight optional/network
  diagnostics ignored, and one MockRuntime event test passed. `cargo check`,
  formatting and Clippy passed; Clippy reports six existing warnings.
- Frontend: **146 Vitest tests across 42 files** passed; the TypeScript/Vite
  production build, IPC/CSP checks and STEP/IGES smoke checks passed.
- Windows validation workflow #105 passed on `6da8325`; Dependency audit #100
  passed on `6da8325`, including the Node.js 22 frontend job. The subsequent
  baseline commits are documentation-only.
- `npm audit --audit-level=high` passed locally with zero vulnerabilities
  after pinning test-only `jsdom` 31.3.0 (which resolves `parse5` to 8.1.1).
- A clean committed Stage A source snapshot built the isolated Windows
  executable and both installers. MSI metadata checks and elevated MSI
  administrative extraction passed. Installer registration, startup,
  upgrade, rollback and uninstall were not tested.

## Protected Windows artifacts

These unsigned, isolated preview artifacts are retained locally under
`artifacts/preview/`; they are not source-controlled release assets.

| Artifact | Source build | Size | SHA-256 |
|---|---|---:|---|
| `ModelVault-Preview-StageA-2c0c80a.exe` | `2c0c80a` | 24,782,336 bytes | `0C37E6AB255AD750F45B5DCDD877E61B6FE18B5DE7AA7FAD918A7793B9F9F017` |
| `ModelVault-Preview-StageA-2c0c80a-setup.exe` | `2c0c80a`, NSIS 3.13 | 8,969,145 bytes | `8EA488788953FA5BE0155115445776BF3777F93BF1F150E613FFDBC92CE684A0` |
| `ModelVault-Preview-StageA-2c0c80a.msi` | `2c0c80a`, WiX 3.14.1.8722 | 12,455,936 bytes | `2AE3BFC96CA3E7C7CFD8C40BC61D15304F8EFB8E8C89C05A6C3449CD96C79643` |

All packages use preview app identifier `app.modelvault.preview` and
application version `1.2.0`. The preview catalog is isolated from the normal
Model-Vault app data. The preview was launched and showed no configured library
root; no production catalog, library, or settings were accessed.

## Independent build and test

Use a fresh worktree so local Studio edits and the active checkout remain
untouched:

```powershell
git worktree add ..\Model-Vault-StageA codex/model-vault-stage-a-provisional-1.2.0
Set-Location ..\Model-Vault-StageA
npm.cmd ci
npm.cmd test
npm.cmd run build
Push-Location src-tauri
cargo test --locked
cargo fmt --all -- --check
cargo clippy --locked --all-targets
Pop-Location
.\scripts\Build-Preview.ps1
```

The branch reference is local and points to the exact published baseline
commit; the commit itself is available from GitHub. Remove the worktree only
after reviewing its resolved path and confirming no output or test data needs
preservation. Do not run this cleanup against the active checkout or protected
artifact directory.

## Production acceptance still open

See [EXTERNAL-ACCEPTANCE-CHECKLIST.md](EXTERNAL-ACCEPTANCE-CHECKLIST.md) for
the exact commands and fixtures. Open checks include MSI and NSIS installation
and startup, a source-identified compatible upgrade with data preservation,
failure recovery/rollback, uninstall/reinstall, clean-profile WebView2,
network-share and reconnect behavior, junction/reparse-point tests, and
controlled low-space testing on a disposable volume. Independently labeled
similarity-corpus precision, representative slicer checks, signing/updater
validation and hardware/provider acceptance are also not asserted here.

The provisional baseline is not production-ready. If external tests expose a
critical security, data-integrity or core functionality defect, fix it, rerun
the affected gates, and create a new protected baseline commit while retaining
this one.
