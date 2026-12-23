# External acceptance checklist

This checklist holds validation that requires a user-visible desktop, hardware,
installer tools, or an external storage environment. An unchecked item remains
open and is not counted as a passed test.

## Windows application and release

- [x] Launch the isolated preview on the current Windows desktop and verify its
  reported catalog directory is under `app.modelvault.preview` (2026-12-19;
  exact profile path is kept local).
- [x] Confirm the preview uses its distinct Tauri application-data namespace
  and no library root is scanned until explicitly selected. The fresh welcome
  screen showed zero models and prompted to add a source; no production catalog
  or model-library path was inspected.
- [x] Generate and verify unsigned isolated MSI and NSIS preview installers
  from clean committed Stage A snapshot `2c0c80a`. The artifact hashes, WiX
  3.14.1.8722 and NSIS 3.13 versions are recorded in `DEVELOPMENT-PREVIEW.md`.
  Package metadata checks passed. MSI administrative extraction returned 1601
  because Windows Installer is unavailable in the sandbox; no installer was
  installed.
- [ ] Verify WebView2-dependent behavior on a clean supported Windows profile.
- [ ] In a native Windows test profile, install, upgrade, roll back, and
  uninstall both generated preview packages using disposable catalog data.
  Confirm user files and the separate installed Model-Vault catalog remain
  unchanged; reinstall the preview and confirm the isolated app id.
- [ ] Validate updater manifests and signing with externally managed keys only.
- [x] Run the pinned Node.js 22 Windows validation workflow and attach its
  result to the release record (workflow #101 on `c6d1ad8`, successful).

### Native Windows acceptance commands

Run these commands from the repository root in a native Windows PowerShell
session. The first verifies the preserved preview executable and both package
hashes. The second performs a non-registering MSI administrative extraction;
the Codex sandbox returned Windows Installer error 1601, so run it on the host
where Windows Installer is available.

```powershell
.\scripts\Test-PreviewInstallerAcceptance.ps1
.\scripts\Test-PreviewInstallerAcceptance.ps1 -ExtractMsi
```

For interactive install checks, use only the isolated preview packages:

```powershell
$previewMsi = Join-Path (Get-Location) 'artifacts/preview/ModelVault-Preview-StageA-2c0c80a.msi'
$previewNsis = Join-Path (Get-Location) 'artifacts/preview/ModelVault-Preview-StageA-2c0c80a-setup.exe'
Start-Process -FilePath 'msiexec.exe' -ArgumentList @('/i', $previewMsi) -Wait
```

Restore the clean VM snapshot before testing NSIS. In that snapshot, use:

```powershell
$previewNsis = Join-Path (Get-Location) 'artifacts/preview/ModelVault-Preview-StageA-2c0c80a-setup.exe'
Start-Process -FilePath $previewNsis -Wait
```

Use a clean Windows test profile or disposable VM. Before upgrade, create a
synthetic model folder and a setting in the preview, close it, and record the
isolated `app.modelvault.preview` data directory. Install a source-identified
earlier compatible preview, then upgrade to these packages and verify the
synthetic record and setting remain. Do not use the older preserved installers
whose source commit is unknown. For rollback testing, take a VM snapshot and
cancel or interrupt only a disposable installer operation; verify the VM can
return to its snapshot and that the production install and catalog are
untouched. Test uninstall and reinstall in that same disposable profile.
WebView2 bootstrapper installation needs internet if the runtime is absent.

## Storage and file operations

- [ ] Run synthetic archive replacement, indexing, extraction, thumbnail, and
  interrupted-processing fixtures on a reachable network location.
- [ ] Exercise offline/reconnect indexing and copy/undo recovery across mapped
  storage outages.
- [ ] Run junction and reparse-point fixtures in a Windows test environment
  that permits creating disposable links.
- [ ] Inject actual low-space and permission-denied conditions in a disposable
  volume, then verify recovery preserves source data.
- [ ] Validate representative similarity results against an independently
  labeled model corpus and record false-positive and false-negative rates.
- [ ] Measure cold-cache and concurrent throughput on representative local and
  remote libraries.

## Meshory and hardware

- [ ] Run licensed local inference and record exact model, runtime, driver,
  CUDA/PyTorch, precision, memory, latency, and output validation.
- [ ] Test each Tesla T4 independently. Record CPU fallback and out-of-memory
  recovery. Do not assume the two devices share VRAM.
- [ ] Validate outputs in representative slicers and supported DCC tools.
- [ ] Validate X11 organizer dimensions and drawer fit in a target slicer and
  with a physical test print. Treat baseplate compatibility as unsupported
  until mating feet and a stacking interface are implemented and separately
  verified.
- [ ] Validate authenticated remote processing and deployment scripts on the
  approved Linux/Proxmox test system without deploying from this development
  environment.

## Publication review

- [x] Reviewed and fast-forward-pushed the public-safe development increment
  through `c6d1ad8bae2159549c0a350679c6b0eae2d1d35b`; local and remote branch
  heads matched with zero unpublished commits before this documentation update.
- [x] Updated draft PR #1 and reviewed Windows validation #101 and Dependency
  audit #96; all reported jobs passed on the synchronized code checkpoint.
- [ ] Repeat outgoing-history/content review and command-specific push approval
  for the next increment. The completed review above does not pre-approve a
  future push.

The earlier `create_blob` denial was followed by successful, explicitly
approved Git pushes, so it is not recorded as a blanket synchronization ban.
The denied `create_blob` action itself remains unapproved and must not be
retried. No fresh denial has occurred for the current outgoing range. See
`SYNC-REVIEW.md` for the publication history and current approval route.
