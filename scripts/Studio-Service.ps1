[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'High')]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('Install', 'Update', 'Test', 'Start', 'Uninstall')]
    [string]$Action
)
$ErrorActionPreference = 'Stop'
$LASTEXITCODE = 0
$service = Join-Path (Split-Path $PSScriptRoot -Parent) 'studio-service'
switch ($Action) {
    { $_ -in 'Install', 'Update' } {
        if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv first.' }
        & uv --directory $service sync --locked --no-dev --python 3.12
    }
    'Test' {
        if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv first.' }
        & uv --directory $service run --locked pytest -q
    }
    'Start' {
        if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv first.' }
        if (-not $env:MESHORY_API_TOKEN -or $env:MESHORY_API_TOKEN.Length -lt 32) {
            throw 'Set a private MESHORY_API_TOKEN of at least 32 characters.'
        }
        if (-not $env:MESHORY_DATA_DIR) { $env:MESHORY_DATA_DIR = Join-Path $service '.data' }
        Push-Location $service
        try { & uv run --locked --no-dev uvicorn meshory.api:create_app --factory --host 127.0.0.1 --port 8765 }
        finally { Pop-Location }
    }
    'Uninstall' {
        $servicePath = [System.IO.Path]::GetFullPath($service)
        $environment = [System.IO.Path]::GetFullPath((Join-Path $servicePath '.venv'))
        if ([System.IO.Path]::GetDirectoryName($environment) -ne $servicePath) {
            throw 'Refusing to remove a virtual environment outside the Studio service directory.'
        }
        if (Test-Path -LiteralPath $environment) {
            $item = Get-Item -LiteralPath $environment -Force
            if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw 'Refusing to remove a reparse-point virtual environment.'
            }
            if ($PSCmdlet.ShouldProcess($environment, 'Remove the project virtual environment')) {
                Remove-Item -LiteralPath $environment -Recurse -Force
                if (Test-Path -LiteralPath $environment) {
                    throw 'The Studio virtual environment could not be fully removed.'
                }
                Write-Output 'Removed the project virtual environment. The service data directory was preserved.'
            }
        }
        else {
            Write-Output 'No project virtual environment was found. The service data directory was preserved.'
        }
    }
}
exit $LASTEXITCODE
