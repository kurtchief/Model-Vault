# Windows deployment
Use Windows x64, Node 22, Rust stable MSVC, Visual Studio C++ build tools, Windows SDK and WebView2. Run scripts/Build-Windows.ps1 from PowerShell. It generates icons, runs tests and builds NSIS EXE and MSI packages. Outputs are under src-tauri/target/release/bundle. Alternatively manually dispatch Package Windows candidate in GitHub Actions and retrieve artifacts.
## Installation and upgrades
NSIS is configured for current-user installation; MSI behavior requires validation. Keep the identifier app.modelvault.desktop unchanged. Before upgrade, close ModelVault and create a catalog backup using Library Tools. Do not run multiple versions concurrently. Do not downgrade a migrated database; restore a compatible backup instead.
## Uninstall and recovery
Use Windows Installed Apps. Verify catalog retention during testing; do not manually delete application data unless intentionally removing metadata. Original model folders are separate. If startup fails, preserve the database and all safety snapshots before attempting recovery. Review diagnostics and scan errors. Network scans require the interactive user's share permissions.
## Release controls
Candidate artifacts are unsigned until a signing identity is configured. No automatic public release or self-update is enabled. Validate installers, migrations, security audits and runtime behavior before publishing. Use SHA256 hashes to verify distribution integrity; hashes alone do not authenticate publishers.

## Silent deployment (validate on a test machine first)
NSIS: `ModelVault-setup.exe /S` (run in intended user context). MSI: `msiexec /i ModelVault.msi /qn /norestart /L*v install.log` (use actual artifact name). MSI removal: `msiexec /x ModelVault.msi /qn /norestart`. Do not mix installer types without testing. Upgrades from schema 1–11 create a pre-migration SQLite snapshot; insufficient space stops migration. Draft release workflow is manually triggered and requires review before publication. Private repository downloads require authorized GitHub access. No signing key or updater endpoint has been supplied; updates remain manual and no unsigned automatic updates are allowed.
