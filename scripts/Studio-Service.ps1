param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Install', 'Update', 'Test', 'Start')]
    [string]$Action
)
$ErrorActionPreference = 'Stop'
$service = Join-Path (Split-Path $PSScriptRoot -Parent) 'studio-service'
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv and Python 3.12 first.' }
switch ($Action) {
    { $_ -in 'Install', 'Update' } { & uv --directory $service sync --locked --no-dev }
    'Test' { & uv --directory $service run --locked pytest -q }
    'Start' {
        if (-not $env:MESHORY_API_TOKEN -or $env:MESHORY_API_TOKEN.Length -lt 32) {
            throw 'Set a private MESHORY_API_TOKEN of at least 32 characters.'
        }
        if (-not $env:MESHORY_DATA_DIR) { $env:MESHORY_DATA_DIR = Join-Path $service '.data' }
        Push-Location $service
        try { & uv run --locked --no-dev uvicorn meshory.api:create_app --factory --host 127.0.0.1 --port 8765 }
        finally { Pop-Location }
    }
}
exit $LASTEXITCODE
