[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$repoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$previewDir = [System.IO.Path]::GetFullPath((Join-Path $repoRoot 'artifacts\preview'))
$expectedRoot = [System.IO.Path]::GetFullPath((Join-Path $repoRoot 'artifacts'))
if ([System.IO.Path]::GetDirectoryName($previewDir) -ne $expectedRoot) {
    throw 'Refusing to place preview output outside the repository artifacts directory.'
}

Push-Location $repoRoot
try {
    & npm.cmd run tauri -- build --no-bundle --config src-tauri/tauri.preview.conf.json
    if ($LASTEXITCODE -ne 0) {
        throw "Tauri preview build failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}

$builtExecutable = Join-Path $repoRoot 'src-tauri\target\release\modelvault.exe'
if (-not (Test-Path -LiteralPath $builtExecutable -PathType Leaf)) {
    throw "The expected Tauri executable was not produced at $builtExecutable."
}
New-Item -ItemType Directory -Path $previewDir -Force | Out-Null
$previewExecutable = Join-Path $previewDir 'ModelVault-Preview.exe'
Copy-Item -LiteralPath $builtExecutable -Destination $previewExecutable -Force
$hash = Get-FileHash -LiteralPath $previewExecutable -Algorithm SHA256
Write-Output "Preview executable: $previewExecutable"
Write-Output "SHA-256: $($hash.Hash)"
