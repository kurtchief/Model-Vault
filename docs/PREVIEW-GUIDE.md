# Windows development preview

The preview is a local, unsigned no-bundle build. It uses the Tauri identifier
`app.modelvault.preview`, which gives it a separate application-data directory
from the installed `app.modelvault.desktop` application. The preview starts
with its own empty SQLite catalog. It does not copy or open an existing
Model-Vault database, and it does not select a model-library root until the
user explicitly chooses one in the preview.

## Build and launch

Open PowerShell at the repository root and run:

```powershell
.\scripts\Build-Preview.ps1
Start-Process .\artifacts\preview\ModelVault-Preview.exe
```

The build script runs the locked project dependencies already present in the
checkout and produces
`<repository-root>\artifacts\preview\ModelVault-Preview.exe`.
The only application file required for the no-bundle preview is that
executable. Windows WebView2 Runtime must be installed. Archive extraction
also needs the configured 7-Zip executable. Installer bootstrap, signing,
auto-update, and clean install/upgrade behavior are not part of this preview.

The app creates its separate catalog below `%APPDATA%\app.modelvault.preview`.
Use only a newly created disposable test-library folder when testing indexing
or file operations. Leave model-library roots empty until such a folder is
selected. Do not enable Windows startup for the preview.

## Features available

The preview includes the Model Library, catalog search and metadata, duplicate
and geometry review, archive indexing, thumbnail processing, background
monitoring and scan scheduling, backup and restore, reviewed copy operations,
print metadata, and the integrated AI Studio workspace. The AI Studio can
connect to the local Python service for the implemented mesh, print, image,
workflow, and optional provider operations described in
`AI-STUDIO-REQUIREMENTS.md`. Presence in the interface does not mean every
catalog template has an engine or that a real AI model has been run.

The X07 layered filament relief workflow is available through the template
gallery or Image Studio. It converts a selected PNG/JPEG into a bounded 3MF
with a base and discrete facet-assigned color layers. It is deterministic and
does not require AI weights. The user selects the image explicitly, reviews
the generated job and imports any result explicitly. Validate multicolor
material handling in the intended slicer before printing.

## Start the local Studio service

The repository includes a Python 3.12 virtual environment for local tests. Open
a second PowerShell window at the repository root and run:

```powershell
$tokenBytes = New-Object byte[] 32
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($tokenBytes)
$rng.Dispose()
$env:MESHORY_API_TOKEN = [Convert]::ToBase64String($tokenBytes)
$env:MESHORY_DATA_DIR = Join-Path $env:LOCALAPPDATA 'Meshory-Preview\service'
New-Item -ItemType Directory -Force -Path $env:MESHORY_DATA_DIR | Out-Null
Write-Host "Paste this session token into the preview. $env:MESHORY_API_TOKEN"
Push-Location .\studio-service
try { & .\.venv\Scripts\python.exe -m uvicorn meshory.api:create_app --factory --host 127.0.0.1 --port 8765 }
finally { Pop-Location }
```

If the service virtual environment is absent, install Python 3.12 and `uv`,
then run `uv --directory .\studio-service sync --locked --no-dev --python 3.12`.
Copy the generated token from the PowerShell session into the preview's Studio
connection form and connect to `http://127.0.0.1:8765`. The token is held in
the service process environment. Do not paste it into project files or public
logs.

For first checks, use deterministic mesh transforms and print primitives.
For X07, connect to the service, open the template gallery or Image Studio,
choose a disposable PNG/JPEG, set the base and relief palette, then create the
3MF and inspect its completed job in Processing Center. The optional generation
paths require separately installed model dependencies and weights. No live
inference on the Tesla T4 hardware has been verified. Cloud providers are not
silently selected.

## Known limitations

- The preview is unsigned and has no installer. Windows may display an
  unsigned-application warning.
- Installer, upgrade, rollback, Authenticode, WebView2 clean-install, and
  production-release acceptance remain open.
- The Python service runs locally on CPU by default. GPU scheduling, remote
  deployment, most generation modes, and most reference templates remain
  incomplete or unverified.
- A preview database is isolated by application identifier, but any library
  folder explicitly selected in the preview is still a real folder. Restrict
  tests to disposable copies.

## Installer build prerequisites

The repository config targets both MSI and NSIS installers. Tauri uses WiX
Toolset v3 for MSI and NSIS for the setup executable. MSI creation requires
the VBSCRIPT Windows optional feature. The current recommended WiX v3
maintenance release is 3.14. WiX's WinGet package version is 3.14.1.8722.
The current official NSIS release is 3.13. The configuration uses Tauri's
default x86 Unicode NSIS installer target for this x64 application. The
current checkout has neither `candle.exe`/`light.exe` nor `makensis.exe` on
its PATH or in the standard checked installation folders. Tauri's default
WebView2 install mode downloads a bootstrapper, so an installer test on a
clean profile without the WebView2 Runtime needs network access. Tauri's
prerequisites documentation says WebView2 is already included on supported
Windows 10 and later versions.

Current official references include the
[Tauri Windows installer guide](https://v2.tauri.app/distribute/windows-installer/),
[Tauri Windows prerequisites](https://tauri.app/start/prerequisites/),
[WiX v3 releases](https://github.com/wixtoolset/wix3/releases), and the
[NSIS download page](https://nsis.sourceforge.io/Download).

If these tools need to be installed, open an elevated PowerShell with access
to the configured WinGet source and run:

```powershell
winget install --id WiXToolset.WiXToolset --exact --version 3.14.1.8722 --source winget
winget install --id NSIS.NSIS --exact --version 3.13 --source winget
```

After installation, start a new terminal and verify `candle.exe`, `light.exe`,
and `makensis.exe` resolve. If VBSCRIPT is disabled, enable it in Windows
Settings under Apps, Optional features, then More Windows features. Tauri's
default installer builder may also download its NSIS bundle from GitHub if
`makensis.exe` is not found, so keep that path disabled or provide an
approved installer toolchain when external downloads are unavailable. No
package installation was attempted from this execution environment.

The previously generated
`ModelVault_1.2.0_x64_en-US.msi` and `ModelVault_1.2.0_x64-setup.exe` are older,
unsigned artifacts and have not been rebuilt from this preview revision.

The build computer needs network access to the configured WinGet source and
vendor package downloads. The repository's existing Visual Studio 2022 C++
toolset and Windows SDK satisfy compiler prerequisites after initializing
`VC\Auxiliary\Build\vcvars64.bat`. At this checkpoint on 2026-12-17, the
execution environment reports 7.96 GiB free on its visible C: volume. Its
Windows CIM query is denied, so this environment cannot determine whether
that reflects the physical development computer or a sandbox/quota. The
repository and the installer documentation define no exact build disk minimum.
To inspect the value from a normal Windows PowerShell session, run:

```powershell
Get-PSDrive -Name C | Select-Object Name, Used, Free
[System.IO.DriveInfo]::new('C:\') | Select-Object Name, TotalSize, AvailableFreeSpace
```

Check available capacity before installing the packaging tools or building
both installers. Do not repeat a failed automatic download until the required
package source is reachable.

## Remove the preview

Exit the preview and stop the Studio service with Ctrl+C. In PowerShell, remove
only the preview executable and its isolated data directories. Review the
resolved service-data path before deleting it if it contains anything beyond
disposable preview jobs:

```powershell
Remove-Item -LiteralPath .\artifacts\preview\ModelVault-Preview.exe -Force
Remove-Item -LiteralPath (Join-Path $env:APPDATA 'app.modelvault.preview') -Recurse -Force
$previewServiceData = Join-Path $env:LOCALAPPDATA 'Meshory-Preview\service'
Write-Host "Removing isolated preview service data at $previewServiceData"
if (Test-Path -LiteralPath $previewServiceData) {
    Remove-Item -LiteralPath $previewServiceData -Recurse -Force
}
```

The first command leaves the preview folder in place. To remove that empty
folder, run `Remove-Item -LiteralPath .\artifacts\preview -Force` from the
repository root. These commands do not remove `app.modelvault.desktop`, the
production catalog, or any model-library files. If startup was enabled despite
the instruction above, disable it in the preview before removing its files.
