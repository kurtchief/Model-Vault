param([switch]$SkipTests,[string]$UpdatePublicKey)
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
 npm install --no-audit --no-fund
 if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
 if ($UpdatePublicKey) { & "$PSScriptRoot/Enable-SignedUpdates.ps1" -PublicKey $UpdatePublicKey }
 & "$PSScriptRoot/New-Icon.ps1"
 if (-not $SkipTests) {
  npm test
  if ($LASTEXITCODE -ne 0) { throw 'Frontend tests failed' }
  npm run build
  if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed' }
  cargo test --manifest-path src-tauri/Cargo.toml
  if ($LASTEXITCODE -ne 0) { throw 'Rust tests failed' }
 }
 npm run tauri -- build --bundles nsis,msi
 if ($LASTEXITCODE -ne 0) { throw 'Installer build failed' }
 Get-ChildItem src-tauri/target/release/bundle -Recurse -File | Where-Object Extension -in '.exe','.msi' | Get-FileHash -Algorithm SHA256
} finally { Pop-Location }
