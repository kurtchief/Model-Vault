# Windows development preview

This unsigned build is for manual evaluation. It uses Tauri identifier
`app.modelvault.preview`, so its SQLite catalog and settings are separate from
the installed Model-Vault application. A fresh preview has no configured model
library and does not scan a library until one is selected.

## Build and launch

From the repository checkout, run:

```powershell
.\scripts\Build-Preview.ps1
```

The executable is written to `artifacts/preview/ModelVault-Preview.exe`. The
preview build embeds its frontend assets and does not need extra application
files beside the executable. The desktop requires Microsoft Edge WebView2.
The local development computer already has the Windows C++ build tools used to
produce it. The preview is not an installer, is unsigned, and has no updater.

The latest clean committed Stage A preview was built from commit `2c0c80a`
using `src-tauri/tauri.preview.conf.json` and is preserved as
`artifacts/preview/ModelVault-Preview-StageA-2c0c80a.exe` (24,782,336 bytes,
SHA-256 `0C37E6AB255AD750F45B5DCDD877E61B6FE18B5DE7AA7FAD918A7793B9F9F017`).
The preview was launched in the current Windows desktop profile. Its Settings
view reported a catalog directory under `app.modelvault.preview`, and its
welcome screen showed zero models with no source configured. The exact profile
path is kept local. Preserve this named file as the checkpoint baseline when
rebuilding the generic preview path. Clean-profile WebView2 acceptance remains
open.

Close the installed app if desired, then launch the preview executable directly
or from PowerShell:

```powershell
Start-Process -FilePath (Join-Path (Get-Location) 'artifacts/preview/ModelVault-Preview.exe')
```

To launch the current committed checkpoint directly, use:

```powershell
Start-Process -FilePath (Join-Path (Get-Location) 'artifacts/preview/ModelVault-Preview-StageA-2c0c80a.exe')
```

The preview database is `modelvault.db` inside the Tauri app-data directory
for `app.modelvault.preview`. On a standard Windows profile this is expected
under `%APPDATA%\app.modelvault.preview`. The current desktop launch confirmed
the app-specific catalog directory. Do not point the preview at an existing
production library. Use a disposable folder and synthetic files.

## Available functionality

- The existing local Model-Vault catalog, search, tags, collections, viewer,
  archive previews, exact duplicate review, and similarity review.
- Reviewed organization plans and copy operations with checksums, recovery,
  and undo. Use disposable files when exercising physical file operations.
- The optional integrated Meshory workspace, its local STL processing,
  selected image and print workflows, job history, cancellation, and output
  provenance.
- Deterministic print outputs include the two-material wall sign and the
  layered filament relief. The relief exports bounded, closed 3MF geometry
  with facet material assignments.

The current catalog has partial executable portions in 2 of 77 public-reference
templates and 14 of 15 additional templates, including X13's locally tested
multicolor-logo 3MF workflow. Most catalog entries remain planned or partial;
none of these counts represents complete per-template external acceptance. The
three detected AI adapters are TripoSR, ComfyUI, and rembg. Their availability
checks do not prove real inference. No GPU model
weights are bundled, and live inference, two-device Tesla T4 scheduling,
installer behavior, WebView2 behavior, and representative slicer output remain
unverified.

## Optional local Meshory service

The Model-Vault library works when the service is stopped. To use the current
local processing jobs, install `uv` from the official Astral package source if
it is not already available, then reopen PowerShell:

```powershell
winget install --id=astral-sh.uv -e
```

From the repository root, prepare the locked service environment and start it
in a dedicated PowerShell window:

```powershell
uv --directory studio-service sync --locked --no-dev --python 3.12
$tokenBytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($tokenBytes)
$env:MESHORY_API_TOKEN = [Convert]::ToBase64String($tokenBytes)
$rng.Dispose()
$tokenBytes = $null
$env:MESHORY_DATA_DIR = Join-Path $env:LOCALAPPDATA 'ModelVault-Preview\studio-service'
uv --directory studio-service run --locked --no-dev uvicorn meshory.api:create_app --factory --host 127.0.0.1 --port 8765
```

The first sync may download Python 3.12 and locked wheels. Keep the token in
that shell only. In the preview, open Settings, enable the experimental Studio
workspace, and connect to `127.0.0.1:8765` with the token held by that shell.
Stop the service with Ctrl+C. The dedicated service-data directory contains
its jobs and artifacts, separately from both the installed Model-Vault catalog
and the preview catalog. This Windows service setup is for local development.
The Linux systemd package has only static tests so far and has not been
installed or run on a Linux host.

## Safe removal

Stop the service with Ctrl+C and close the preview. Preserve any synthetic
outputs you want to keep. The executable and preview data can then be removed
independently. Inspect each resolved target before removal:

```powershell
$repoRoot = [System.IO.Path]::GetFullPath((Get-Location).Path)
if (-not (Test-Path -LiteralPath (Join-Path $repoRoot 'src-tauri/tauri.preview.conf.json'))) {
    throw 'Run this cleanup from the Model-Vault repository root.'
}
$previewExe = [System.IO.Path]::GetFullPath((Join-Path $repoRoot 'artifacts/preview/ModelVault-Preview.exe'))
$previewData = [System.IO.Path]::GetFullPath((Join-Path $env:APPDATA 'app.modelvault.preview'))
Write-Output $previewExe
Write-Output $previewData
```

Review the printed paths. If they identify the preview executable and its
dedicated app-data folder, and no preview data needs to be retained, remove
only those exact targets with this guarded command:

```powershell
if (Get-Process -Name 'ModelVault-Preview' -ErrorAction SilentlyContinue) {
    throw 'Close the preview before removing its files.'
}
$expectedExe = [System.IO.Path]::GetFullPath((Join-Path $repoRoot 'artifacts/preview/ModelVault-Preview.exe'))
$expectedData = [System.IO.Path]::GetFullPath((Join-Path $env:APPDATA 'app.modelvault.preview'))
if ($previewExe -ne $expectedExe -or $previewData -ne $expectedData) {
    throw 'Preview paths did not match the expected isolated locations.'
}
$confirmation = Read-Host 'Type REMOVE PREVIEW to delete only the preview executable and its catalog'
if ($confirmation -ceq 'REMOVE PREVIEW') {
    foreach ($target in @($previewExe, $previewData)) {
        if (Test-Path -LiteralPath $target) {
            $item = Get-Item -LiteralPath $target -Force
            if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw "Refusing to remove a reparse point: $target"
            }
            Remove-Item -LiteralPath $target -Recurse -Force
        }
    }
}
```

This leaves the parent AppData directory and the service data untouched. The
service directory is `%LOCALAPPDATA%\ModelVault-Preview\studio-service` and
can be retained or removed separately after inspection.

## Windows installer tools

The checked-in configuration targets MSI and NSIS. The current locked Tauri
CLI is 2.13.1. MSI uses WiX Toolset v3 and requires the Windows VBSCRIPT
optional feature. WiX v3.14.1 is the recommended v3 maintenance release. If
your policy permits installing a system tool, use these commands to download
and launch the official [WiX v3.14.1 installer](https://github.com/wixtoolset/wix3/releases/download/wix3141rtm/wix314.exe).
Windows may request administrator approval:

```powershell
$wixInstaller = Join-Path $env:TEMP 'wix314.exe'
Invoke-WebRequest -Uri 'https://github.com/wixtoolset/wix3/releases/download/wix3141rtm/wix314.exe' -OutFile $wixInstaller
Start-Process -FilePath $wixInstaller -Verb RunAs -Wait
```

The default installation path is normally
`%ProgramFiles(x86)%\WiX Toolset v3.14\bin`. In the current PowerShell
session, add it to PATH and verify the tools:

```powershell
$wixBin = Join-Path ${env:ProgramFiles(x86)} 'WiX Toolset v3.14\bin'
$env:PATH = "$wixBin;$env:PATH"
candle.exe -?
light.exe -?
```

If MSI generation reports that `light.exe` cannot run, enable VBSCRIPT under
Settings, Apps, Optional features, More Windows features, then restart if
Windows requests it. This change may require an administrator.

An isolated NSIS preview package was generated from clean committed Stage A
snapshot `2c0c80a` with the repository's Tauri preview configuration and Tauri
CLI 2.13.1. The installer reports NSIS 3.13 in its embedded manifest and is
preserved locally as
`artifacts/preview/ModelVault-Preview-StageA-2c0c80a-setup.exe` (8,969,145
bytes; SHA-256
`8EA488788953FA5BE0155115445776BF3777F93BF1F150E613FFDBC92CE684A0`). This is
an unsigned development preview; it has not been installed or used for upgrade,
rollback, or uninstall acceptance.

The matching MSI was generated from the same clean snapshot with WiX Toolset
3.14.1.8722 and the same preview configuration. It is preserved locally as
`artifacts/preview/ModelVault-Preview-StageA-2c0c80a.msi` (12,455,936 bytes;
SHA-256 `2AE3BFC96CA3E7C7CFD8C40BC61D15304F8EFB8E8C89C05A6C3449CD96C79643`).
Windows Installer metadata reports product version 1.2.0; Authenticode reports
`NotSigned`.

The build log did not state whether Tauri fetched the NSIS tool. No standalone
`makensis.exe` remains in PATH or the standard Tauri cache paths checked after
the build, so the tool's network-fetch requirement for this build is not
confirmed. No system-wide NSIS tool was installed. Do not repeat the package
build unchanged just to resolve that logging gap.

The package verification script checks the protected executable, NSIS and MSI
hashes, unsigned status, preview identifier, NSIS version and MSI product
version. Run it from the repository root:

```powershell
.\scripts\Test-PreviewInstallerAcceptance.ps1
```

`-ExtractMsi` requests a disposable administrative image under the system
temporary directory and verifies that it contains the app executable. This
does not register or install the app. The normal sandbox call returned error
1601; the elevated run succeeded and verified the extracted executable's
product name and version. It does not validate startup or installer behavior:

```powershell
.\scripts\Test-PreviewInstallerAcceptance.ps1 -ExtractMsi
```

The default WebView2 installation mode downloads the bootstrapper when the
runtime is missing. Clean-install validation therefore needs internet access
unless the application configuration is deliberately changed to embed the
offline installer, which adds about 127 MB to each installer. The Tauri
documentation does not specify a minimum free-disk figure. In a native desktop
PowerShell session, inspect the volume visible to that session with
`Get-Volume -DriveLetter C | Select-Object DriveLetter,Size,SizeRemaining`.
Both installers are built and verified but have not been installed. Clean
install, upgrade from a source-identified earlier preview, settings/database
preservation, failed-operation recovery, rollback, uninstall, reinstall,
clean-profile WebView2, and production-installation isolation checks remain
open. No production signing keys are needed for local unsigned validation.

Installer prerequisites were checked on 2026-12-17 against the [Tauri Windows
installer guide](https://v2.tauri.app/distribute/windows-installer/), [Tauri
Windows prerequisites](https://v2.tauri.app/start/prerequisites/), [WiX
v3.14.1 release](https://github.com/wixtoolset/wix3/releases), [NSIS
downloads](https://nsis.sourceforge.io/Download), and [uv installation
documentation](https://docs.astral.sh/uv/getting-started/installation/).
