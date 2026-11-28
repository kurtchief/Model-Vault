$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
 $version=(Get-Content package.json -Raw | ConvertFrom-Json).version
 $out=New-Item -ItemType Directory -Force release
 $files=@(Get-ChildItem src-tauri/target/release/bundle -Recurse -File | Where-Object { $_.Name -match '\.(exe|msi|sig)$' })
 $exe=@($files | Where-Object { $_.Name -like '*.exe' -and $_.Directory.Name -eq 'nsis' })
 if ($exe.Count -ne 1) { throw 'Expected exactly one NSIS updater installer' }
 $sig=$exe[0].FullName+'.sig'
 if (!(Test-Path -LiteralPath $sig)) { throw 'Missing updater signature' }
 foreach ($file in $files) { Copy-Item -LiteralPath $file.FullName -Destination $out.FullName }
 $signature=(Get-Content -LiteralPath $sig -Raw).Trim()
 if (!$signature) { throw 'Empty updater signature' }
 $manifest=@{version=$version;notes="ModelVault $version";pub_date=[DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ');platforms=@{'windows-x86_64'=@{signature=$signature;url="https://github.com/kurtchief/Model-Vault/releases/download/v$version/$([Uri]::EscapeDataString($exe[0].Name))"}}}
 $manifest | ConvertTo-Json -Depth 10 | Set-Content release/latest.json -Encoding utf8
 Get-ChildItem release -File | Where-Object Name -ne 'SHA256SUMS.txt' | ForEach-Object { "$((Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower())  $($_.Name)" } | Set-Content release/SHA256SUMS.txt -Encoding ascii
} finally { Pop-Location }
