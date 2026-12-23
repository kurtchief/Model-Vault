[CmdletBinding()]
param(
    [string]$ArtifactDirectory,
    [switch]$ExtractMsi
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$expected = @(
    @{
        Name = 'preview executable'
        Path = 'ModelVault-Preview-StageA-2c0c80a.exe'
        Sha256 = '0C37E6AB255AD750F45B5DCDD877E61B6FE18B5DE7AA7FAD918A7793B9F9F017'
    },
    @{
        Name = 'NSIS preview installer'
        Path = 'ModelVault-Preview-StageA-2c0c80a-setup.exe'
        Sha256 = '8EA488788953FA5BE0155115445776BF3777F93BF1F150E613FFDBC92CE684A0'
    },
    @{
        Name = 'MSI preview installer'
        Path = 'ModelVault-Preview-StageA-2c0c80a.msi'
        Sha256 = '2AE3BFC96CA3E7C7CFD8C40BC61D15304F8EFB8E8C89C05A6C3449CD96C79643'
    }
)

$repositoryRoot = Split-Path -Parent $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($ArtifactDirectory)) {
    $ArtifactDirectory = Join-Path $repositoryRoot 'artifacts/preview'
}
$artifactRoot = [System.IO.Path]::GetFullPath($ArtifactDirectory)
$previewConfig = Join-Path $repositoryRoot 'src-tauri/tauri.preview.conf.json'
$config = Get-Content -LiteralPath $previewConfig -Raw | ConvertFrom-Json
if ($config.identifier -ne 'app.modelvault.preview') {
    throw "Preview identifier mismatch: expected app.modelvault.preview, found $($config.identifier)."
}

$results = foreach ($item in $expected) {
    $path = Join-Path $artifactRoot $item.Path
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Missing protected $($item.Name): $path"
    }
    $actualHash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    if ($actualHash -ne $item.Sha256) {
        throw "Checksum mismatch for $($item.Name): expected $($item.Sha256), found $actualHash."
    }
    $signature = Get-AuthenticodeSignature -LiteralPath $path
    if ($signature.Status -ne 'NotSigned') {
        throw "Expected an unsigned development artifact for $($item.Name), found signature status $($signature.Status)."
    }
    [pscustomobject]@{
        Artifact = $item.Name
        Bytes = (Get-Item -LiteralPath $path).Length
        SHA256 = $actualHash
        Signature = $signature.Status
    }
}

$installer = New-Object -ComObject WindowsInstaller.Installer
$msiPath = Join-Path $artifactRoot $expected[2].Path
$database = $installer.OpenDatabase($msiPath, 0)
$view = $database.OpenView("SELECT Value FROM Property WHERE Property = 'ProductVersion'")
$view.Execute()
$record = $view.Fetch()
if ($null -eq $record -or $record.StringData(1) -ne '1.2.0') {
    throw 'The MSI ProductVersion is not 1.2.0.'
}
$view.Close()

$nsisBytes = [System.IO.File]::ReadAllBytes((Join-Path $artifactRoot $expected[1].Path))
$nsisText = [System.Text.Encoding]::ASCII.GetString($nsisBytes)
if ($nsisText -notmatch 'Nullsoft Install System v3\.13') {
    throw 'The NSIS installer manifest does not identify NSIS 3.13.'
}

Write-Output 'Verified isolated preview identity: app.modelvault.preview'
$results | Format-Table -AutoSize
Write-Output 'Verified package versions: application 1.2.0; NSIS 3.13; WiX MSI metadata 1.2.0.'

if ($ExtractMsi) {
    $scratchRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('ModelVault-Msi-AdminImage-' + [guid]::NewGuid().ToString('N'))
    $resolvedScratch = [System.IO.Path]::GetFullPath($scratchRoot)
    $tempRoot = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath())
    if (-not $resolvedScratch.StartsWith($tempRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw 'Refusing to extract outside the temporary directory.'
    }
    New-Item -ItemType Directory -Path $resolvedScratch | Out-Null
    try {
        $arguments = @('/a', $msiPath, '/qn', '/norestart', "TARGETDIR=$resolvedScratch")
        $process = Start-Process -FilePath 'msiexec.exe' -ArgumentList $arguments -Wait -PassThru
        if ($process.ExitCode -ne 0) {
            throw "MSI administrative extraction failed with exit code $($process.ExitCode)."
        }
        $executable = Get-ChildItem -LiteralPath $resolvedScratch -Filter 'modelvault.exe' -File -Recurse | Select-Object -First 1
        if ($null -eq $executable) {
            throw 'MSI extraction completed but did not contain modelvault.exe.'
        }
        $versionInfo = (Get-Item -LiteralPath $executable.FullName).VersionInfo
        if ($versionInfo.ProductVersion -notlike '1.2.0*' -or $versionInfo.ProductName -notlike '*ModelVault*') {
            throw "Unexpected MSI executable metadata: product '$($versionInfo.ProductName)', version '$($versionInfo.ProductVersion)'."
        }
        Write-Output "MSI administrative image verified: $($executable.FullName)"
        Write-Output "Extracted executable metadata verified: $($versionInfo.ProductName) $($versionInfo.ProductVersion)"
        Write-Output 'This extraction does not test Windows Installer registration, startup, upgrades, rollback, or uninstall.'
    }
    finally {
        if (Test-Path -LiteralPath $resolvedScratch) {
            Remove-Item -LiteralPath $resolvedScratch -Recurse -Force
        }
    }
}
