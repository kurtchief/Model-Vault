$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$dir = Join-Path $PSScriptRoot '../src-tauri/icons'
New-Item -ItemType Directory -Force $dir | Out-Null
$bmp = New-Object System.Drawing.Bitmap 256,256
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.Clear([System.Drawing.Color]::FromArgb(22,30,45))
$g.SmoothingMode = 'AntiAlias'
$pen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(99,210,190)), 12
$points = [System.Drawing.Point[]]@([System.Drawing.Point]::new(128,30),[System.Drawing.Point]::new(220,82),[System.Drawing.Point]::new(220,174),[System.Drawing.Point]::new(128,226),[System.Drawing.Point]::new(36,174),[System.Drawing.Point]::new(36,82))
$g.DrawPolygon($pen,$points)
$g.DrawLine($pen,36,82,128,134)
$g.DrawLine($pen,220,82,128,134)
$g.DrawLine($pen,128,134,128,226)
$bmp.Save((Join-Path $dir 'source.png'),[System.Drawing.Imaging.ImageFormat]::Png)
$pen.Dispose();$g.Dispose();$bmp.Dispose()
Push-Location (Join-Path $PSScriptRoot '..')
try { npm.cmd run tauri -- icon src-tauri/icons/source.png --output src-tauri/icons; if ($LASTEXITCODE -ne 0) { throw 'Icon generation failed' } } finally { Pop-Location }
