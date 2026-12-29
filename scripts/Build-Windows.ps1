param([switch]$SkipTests,[string]$UpdatePublicKey)
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
 npm.cmd ci --no-audit --no-fund
 if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
 if ($UpdatePublicKey) { & "$PSScriptRoot/Enable-SignedUpdates.ps1" -PublicKey $UpdatePublicKey }
 & "$PSScriptRoot/New-Icon.ps1"
 if (-not $SkipTests) {
  npm.cmd test
  if ($LASTEXITCODE -ne 0) { throw 'Frontend tests failed' }
  npm.cmd run build
  if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed' }
  cargo test --locked --manifest-path src-tauri/Cargo.toml
  if ($LASTEXITCODE -ne 0) { throw 'Rust tests failed' }
 }
 $seven = Join-Path $env:ProgramFiles '7-Zip'
 $dest = Join-Path (Get-Location) 'src-tauri/archive-tools'
 New-Item -ItemType Directory -Force $dest | Out-Null
 foreach ($file in @('7z.exe','7z.dll','License.txt')) {
   $source = Join-Path $seven $file
   if (!(Test-Path $source)) { throw "Missing 7-Zip redistribution file: $source" }
   Copy-Item $source $dest -Force
 }
 $overlay = '{"bundle":{"resources":{"archive-tools/":"archive-tools/"}}}'
 npm.cmd run tauri -- build --bundles nsis,msi --config $overlay
 if ($LASTEXITCODE -ne 0) { throw 'Installer build failed' }
 Get-ChildItem src-tauri/target/release/bundle -Recurse -File | Where-Object Extension -in '.exe','.msi' | Get-FileHash -Algorithm SHA256
} finally { Pop-Location }
