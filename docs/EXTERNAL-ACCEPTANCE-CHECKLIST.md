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
  Package metadata checks and elevated MSI administrative extraction passed;
  the extracted executable reports ModelVault Preview 1.2.0. No installer was
  installed.
- [ ] Verify WebView2-dependent behavior on a clean supported Windows profile.
- [ ] In a native Windows test profile, clean-install both packages on separate
  VM snapshots, launch the app, and use disposable catalog data. Add a
  synthetic model and setting; upgrade from a source-identified earlier
  compatible preview and confirm both survive. Exercise failed-operation
  recovery and installer rollback, uninstall, then reinstall. Confirm user
  files and the separate installed Model-Vault catalog remain unchanged.
- [ ] Validate updater manifests and signing with externally managed keys only.
- [x] Run the pinned Node.js 22 Windows validation workflow and attach its
  result to the release record (workflow #105 on `6da8325`, successful).
- [x] Run dependency audit after the exact test-only jsdom upgrade; Rust and
  JavaScript audit jobs passed (workflow #100 on `6da8325`).

### Native Windows acceptance commands

Run these commands from the repository root in a native Windows PowerShell
session. The first verifies the preserved preview executable and both package
hashes. The second performs a non-registering MSI administrative extraction.
The non-elevated Codex shell returned Windows Installer error 1601; an elevated
run passed. Use an elevated native PowerShell session if the non-elevated run
returns the same error.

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

To prepare a uniquely named synthetic fixture on the user-approved test share,
run this from native PowerShell and enter that test folder when prompted. It
creates only its own folder and one minimal ASCII STL:

```powershell
$approvedRoot = Read-Host 'Approved synthetic test folder'
$fixture = Join-Path $approvedRoot ('ModelVault-Acceptance-' + [guid]::NewGuid().ToString('N'))
$source = Join-Path $fixture 'source'
New-Item -ItemType Directory -Path $source -Force | Out-Null
@'
solid fixture
facet normal 0 0 1
outer loop
vertex 0 0 0
vertex 1 0 0
vertex 0 1 0
endloop
endfacet
endsolid fixture
'@ | Set-Content -LiteralPath (Join-Path $source 'synthetic.stl') -Encoding ascii
$junction = Join-Path $fixture 'junction'
New-Item -ItemType Junction -Path $junction -Target $source
Write-Output "Fixture: $fixture"
Write-Output "Junction: $junction"
```

Use only these printed paths in the app. Remove the junction and fixture only
after confirming the fixture path:

```powershell
Remove-Item -LiteralPath $junction
Remove-Item -LiteralPath $fixture -Recurse
```

Run the junction commands in a Windows environment that permits reparse-point
creation. For low-space behavior, use a disposable VM with a separate test
volume or a controlled filesystem simulator; create a virtual disk only on a
non-system test volume. Never fill the physical Windows system drive.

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
- [ ] Validate X12 stencil STL/3MF exports in representative slicers and a
  physical print, including nested holes/islands, bridged islands, small
  printable details and fit against the intended use case.
- [ ] Validate X11 organizer dimensions in a target slicer and with a physical
  1×1 (or 2×1) bin/baseplate test pair. Mating feet and an optional stacking
  interface are implemented, with automated dimensional/manifold checks, but
  physical baseplate compatibility is not yet accepted.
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
