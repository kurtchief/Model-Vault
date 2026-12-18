[CmdletBinding()]
param(
    [ValidateSet('test', 'check', 'build', 'clippy', 'fmt')]
    [string]$Task = 'test',
    [switch]$FullDebug,
    [ValidateRange(1, 100)]
    [double]$TargetGiB = 10,
    [ValidateRange(1, 100)]
    [double]$CleanupReviewGiB = 15
)

$ErrorActionPreference = 'Stop'
if ($CleanupReviewGiB -le $TargetGiB) {
    throw 'CleanupReviewGiB must be greater than TargetGiB.'
}

$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$rustRoot = Join-Path $repositoryRoot 'src-tauri'
$manifestPath = Join-Path $rustRoot 'Cargo.toml'
$metadataOutput = @(& cargo metadata --no-deps --format-version 1 --manifest-path $manifestPath)
if ($LASTEXITCODE -ne 0) { throw "Cargo metadata failed with exit $LASTEXITCODE" }
$metadata = ($metadataOutput -join [Environment]::NewLine) | ConvertFrom-Json
$targetPath = [System.IO.Path]::GetFullPath($metadata.target_directory)
$repositoryPrefix = [System.IO.Path]::GetFullPath($repositoryRoot).TrimEnd('\') + '\'
$resolvedTargetPath = [System.IO.Path]::GetFullPath($targetPath)
if (-not $resolvedTargetPath.StartsWith($repositoryPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Cargo target path escaped the repository: $resolvedTargetPath"
}

function Get-Sha256([string]$Path) {
    $algorithm = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::OpenRead($Path)
    try {
        $digest = $algorithm.ComputeHash($stream)
        return ([System.BitConverter]::ToString($digest)).Replace('-', '')
    } finally {
        $stream.Dispose()
        $algorithm.Dispose()
    }
}

function Test-IsActiveBuildOrTestProcess($Process) {
    if ($Process.ProcessId -eq $PID) { return $false }
    $name = ([string]$Process.Name).ToLowerInvariant()
    $commandLine = [string]$Process.CommandLine
    switch ($name) {
        { $_ -in @('cargo.exe', 'rustc.exe', 'rustdoc.exe', 'tauri.exe', 'tauri-cli.exe', 'cl.exe', 'link.exe', 'lib.exe', 'rc.exe', 'msbuild.exe', 'cmake.exe', 'ninja.exe') } { return $true }
        { $_ -in @('node.exe', 'npm.exe', 'npm.cmd', 'vite.exe', 'vitest.exe', 'pytest.exe') } {
            return $commandLine -match '(?i)(vitest|jest|vite|tauri|tsc|webpack|rollup|pytest|npm(?:-cli)?\.js.*\b(?:run\s+)?(?:test|build|install|ci)\b)'
        }
        { $_ -in @('python.exe', 'python3.exe') } {
            return $commandLine -match '(?i)(pytest|unittest|compileall|mypy|ruff)'
        }
        { $_ -in @('powershell.exe', 'pwsh.exe') } {
            return $commandLine -match '(?i)Invoke-CargoValidation\.ps1.*-Task\s+(test|check|build|clippy)\b'
        }
        { $_ -eq 'dotnet.exe' } {
            return $commandLine -match '(?i)(\btest\b|\bbuild\b|\bmsbuild\b)'
        }
        default { return $false }
    }
}

function Get-ActiveBuildOrTestProcesses {
    $processes = Get-CimInstance -ClassName Win32_Process -ErrorAction Stop
    foreach ($process in $processes) {
        if (Test-IsActiveBuildOrTestProcess $process) {
            [pscustomobject]@{ ProcessName = $process.Name; Id = $process.ProcessId }
        }
    }
}

function Write-CargoUsage([string]$Label) {
    $relativePaths = @(
        'debug', 'release',
        'debug\incremental', 'debug\deps', 'debug\build', 'debug\bundle', 'debug\examples',
        'release\incremental', 'release\deps', 'release\build', 'release\bundle', 'release\examples',
        'tmp'
    )
    Get-ChildItem -LiteralPath $targetPath -Directory -Force -ErrorAction SilentlyContinue | ForEach-Object {
        if ($relativePaths -notcontains $_.Name) { $relativePaths += $_.Name }
    }
    $prefixes = @{}
    $sizes = @{}
    foreach ($relative in $relativePaths) {
        $fullPath = [System.IO.Path]::GetFullPath((Join-Path $targetPath $relative)).TrimEnd('\') + '\'
        $prefixes[$relative] = $fullPath
        $sizes[$relative] = [long]0
    }
    $targetBytes = [long]0
    Get-ChildItem -LiteralPath $targetPath -File -Recurse -Force -ErrorAction SilentlyContinue | ForEach-Object {
        $file = $_
        $targetBytes += $file.Length
        foreach ($relative in $relativePaths) {
            if ($file.FullName.StartsWith($prefixes[$relative], [System.StringComparison]::OrdinalIgnoreCase)) {
                $sizes[$relative] += $file.Length
            }
        }
    }
    $script:CargoTargetBytes = $targetBytes
    $script:CargoDebugBytes = $sizes['debug']
    Write-Output "Cargo artifact sizes ($Label), GiB"
    foreach ($relative in $relativePaths) {
        Write-Output ("  {0,-20} {1,8:N2}" -f $relative, ($sizes[$relative] / 1GB))
    }
}

function Get-ProtectedArtifactHashes {
    $protected = @{}
    $fixedPaths = @(
        (Join-Path $targetPath 'release\modelvault.exe')
    )
    foreach ($path in $fixedPaths) {
        if (Test-Path -LiteralPath $path -PathType Leaf) {
            $protected[$path] = Get-Sha256 $path
        }
    }
    $protectedDirectories = @(
        (Join-Path $targetPath 'release\bundle'),
        (Join-Path $repositoryRoot 'artifacts\preview'),
        (Join-Path $repositoryRoot 'artifacts\baselines')
    )
    foreach ($directory in $protectedDirectories) {
        if (Test-Path -LiteralPath $directory -PathType Container) {
            Get-ChildItem -LiteralPath $directory -File -Recurse -Force -ErrorAction SilentlyContinue |
                ForEach-Object { $protected[$_.FullName] = Get-Sha256 $_.FullName }
        }
    }
    $artifactRoot = Join-Path $repositoryRoot 'artifacts'
    if (Test-Path -LiteralPath $artifactRoot -PathType Container) {
        Get-ChildItem -LiteralPath $artifactRoot -File -Recurse -Force -ErrorAction SilentlyContinue |
            Where-Object { $_.Extension -in @('.msi', '.exe') -and
                ($_.Name -like 'ModelVault*' -or $_.DirectoryName -match '[\\/]validation([\\/]|$)') } |
            ForEach-Object { $protected[$_.FullName] = Get-Sha256 $_.FullName }
    }
    return $protected
}

function Assert-ProtectedArtifactHashes($Before) {
    foreach ($path in $Before.Keys) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "A protected build artifact disappeared: $path"
        }
        $afterHash = Get-Sha256 $path
        if ($afterHash -ne $Before[$path]) {
            throw "A protected build artifact changed: $path"
        }
        Write-Output "Preserved SHA-256 $path $afterHash"
    }
}

Write-CargoUsage 'before validation'
$targetBytesBefore = $script:CargoTargetBytes
$targetGiBBefore = $targetBytesBefore / 1GB
Write-Output ("Target directory total {0:N2} GiB, configured target {1:N2} GiB, cleanup review {2:N2} GiB" -f $targetGiBBefore, $TargetGiB, $CleanupReviewGiB)
if ($targetGiBBefore -gt $TargetGiB) {
    Write-Output 'Target usage is above its configured target.'
}

if ($targetGiBBefore -gt $CleanupReviewGiB) {
    $nonDevGiB = ($targetBytesBefore - $script:CargoDebugBytes) / 1GB
    if ($nonDevGiB -gt $CleanupReviewGiB) {
        Write-Output ("Cleanup review triggered, but protected/release output alone is {0:N2} GiB. Keeping it and skipping a dev-profile clean that cannot bring usage below the review threshold." -f $nonDevGiB)
    } else {
        $active = @(Get-ActiveBuildOrTestProcesses)
        if ($active.Count -gt 0) {
            $active | Format-Table -AutoSize | Out-String | Write-Output
            throw 'Cleanup review triggered, but a build or test process is active. No artifacts were removed.'
        }

        $protectedBefore = Get-ProtectedArtifactHashes
        $targetDriveName = [System.IO.Path]::GetPathRoot($targetPath).TrimEnd('\').TrimEnd(':')
        $freeBefore = (Get-PSDrive -Name $targetDriveName).Free
        Write-Output 'Cargo cleanup dry run, profile dev'
        & cargo clean --profile dev --dry-run --manifest-path $manifestPath
        if ($LASTEXITCODE -ne 0) { throw "cargo clean dry run failed with exit $LASTEXITCODE" }
        Write-Output 'Cleaning only Cargo profile dev. Release builds, installers, baselines and preview files are protected.'
        & cargo clean --profile dev --manifest-path $manifestPath
        if ($LASTEXITCODE -ne 0) { throw "cargo clean failed with exit $LASTEXITCODE" }
        Assert-ProtectedArtifactHashes $protectedBefore
        $freeAfter = (Get-PSDrive -Name $targetDriveName).Free
        Write-CargoUsage 'after cleanup'
        $targetBytesAfterCleanup = $script:CargoTargetBytes
        Write-Output ("Target GiB before cleanup {0:N2}" -f $targetGiBBefore)
        Write-Output ("Target GiB after cleanup  {0:N2}" -f ($targetBytesAfterCleanup / 1GB))
        Write-Output (("{0}: GiB recovered          {1:N2}" -f $targetDriveName, (($freeAfter - $freeBefore) / 1GB)))
    }
}

$environmentNames = @(
    'CARGO_PROFILE_DEV_DEBUG', 'CARGO_PROFILE_TEST_DEBUG',
    'CARGO_PROFILE_DEV_INCREMENTAL', 'CARGO_PROFILE_TEST_INCREMENTAL'
)
$oldEnvironment = @{}
foreach ($name in $environmentNames) {
    $oldEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}

if ($FullDebug) {
    $env:CARGO_PROFILE_DEV_DEBUG = '2'
    $env:CARGO_PROFILE_TEST_DEBUG = '2'
    $env:CARGO_PROFILE_DEV_INCREMENTAL = 'true'
    $env:CARGO_PROFILE_TEST_INCREMENTAL = 'true'
    Write-Output 'Using full debug symbols and incremental compilation for this Cargo command.'
} else {
    $env:CARGO_PROFILE_DEV_DEBUG = '0'
    $env:CARGO_PROFILE_TEST_DEBUG = '0'
    $env:CARGO_PROFILE_DEV_INCREMENTAL = 'false'
    $env:CARGO_PROFILE_TEST_INCREMENTAL = 'false'
    Write-Output 'Using reduced debug symbols and disabled incremental compilation for this routine Cargo command.'
}

$cargoArguments = switch ($Task) {
    'test'   { @('test', '--locked', '--offline', '--all-targets', '--manifest-path', $manifestPath) }
    'check'  { @('check', '--locked', '--offline', '--all-targets', '--manifest-path', $manifestPath) }
    'build'  { @('build', '--locked', '--offline', '--release', '--manifest-path', $manifestPath) }
    'clippy' { @('clippy', '--locked', '--offline', '--all-targets', '--manifest-path', $manifestPath) }
    'fmt'    { @('fmt', '--all', '--manifest-path', $manifestPath, '--', '--check') }
}

$cargoExitCode = 1
try {
    Push-Location $rustRoot
    & cargo @cargoArguments
    $cargoExitCode = $LASTEXITCODE
} finally {
    if ((Get-Location).Path -eq $rustRoot) { Pop-Location }
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name, $oldEnvironment[$name], 'Process')
    }
    Write-CargoUsage 'after validation'
}

if ($cargoExitCode -ne 0) { exit $cargoExitCode }
exit 0
