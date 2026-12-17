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
The optional generation paths require separately installed model dependencies
and weights. No live inference on the Tesla T4 hardware has been verified.
Cloud providers are not silently selected.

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

The repository config targets both MSI and NSIS installers. Current Tauri
Windows packaging uses WiX Toolset v3 for MSI and NSIS for the setup
executable. Tauri documents VBSCRIPT as a Windows optional feature required
for MSI creation. WiX v3.14.1 is the current recommended v3 maintenance
release. NSIS 3.13 is the current official release. The current checkout has
neither `candle.exe`/`light.exe` nor `makensis.exe` on its PATH or in the
standard checked installation folders. The previously generated
`ModelVault_1.2.0_x64_en-US.msi` and `ModelVault_1.2.0_x64-setup.exe` are older,
unsigned artifacts and have not been rebuilt from this preview revision.

If the build computer needs these tools, install them in PowerShell from the
configured WinGet source:

```powershell
winget install --id WiXToolset.WiXToolset --exact --version 3.14.1.8722 --source winget
winget install --id NSIS.NSIS --exact --version 3.13 --source winget
```

The build computer needs network access to the configured WinGet source and
vendor package downloads. The repository's existing Visual Studio 2022 C++
toolset and Windows SDK satisfy compiler prerequisites after initializing
`VC\Auxiliary\Build\vcvars64.bat`. At this checkpoint on 2026-12-17, the
execution environment exposes 7.9 GiB free on its visible C: volume after the
preview build. This shell does not reveal whether that capacity reflects the
underlying computer or an execution-environment quota. This repository and
the documented Tauri installer prerequisites do not define an exact build
disk minimum, so check available capacity before installing the toolsets or
building both packages. Do not rerun the blocked automatic download path until
the package source is reachable.

## Remove the preview

Exit the preview and stop the Studio service with Ctrl+C. In PowerShell, remove
only the preview executable and its isolated data directory:

```powershell
Remove-Item -LiteralPath .\artifacts\preview\ModelVault-Preview.exe -Force
Remove-Item -LiteralPath (Join-Path $env:APPDATA 'app.modelvault.preview') -Recurse -Force
```

The first command leaves the preview folder in place. To remove that empty
folder, run `Remove-Item -LiteralPath .\artifacts\preview -Force` from the
repository root. These commands do not remove `app.modelvault.desktop`, the
production catalog, or any model-library files. If startup was enabled despite
the instruction above, disable it in the preview before removing its files.
