param([Parameter(Mandatory=$true)][string]$PublicKey)
$ErrorActionPreference='Stop'
if ([string]::IsNullOrWhiteSpace($PublicKey)) { throw 'Public key required' }
$configPath=Join-Path $PSScriptRoot '../src-tauri/tauri.conf.json'
$config=Get-Content $configPath -Raw | ConvertFrom-Json -AsHashtable
$config.bundle.createUpdaterArtifacts=$true
$config.plugins=@{updater=@{pubkey=$PublicKey;endpoints=@('https://github.com/kurtchief/Model-Vault/releases/latest/download/latest.json');windows=@{installMode='passive'}}}
$config | ConvertTo-Json -Depth 30 | Set-Content $configPath -Encoding utf8
$env:MODELVAULT_UPDATES_ENABLED='1'
