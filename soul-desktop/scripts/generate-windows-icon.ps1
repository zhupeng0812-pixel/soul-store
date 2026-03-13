[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Drawing

$projectRoot = Split-Path -Parent $PSScriptRoot
$iconPath = Join-Path $projectRoot 'public\favicon.ico'
$pngPath = Join-Path $env:TEMP 'soul-desktop-icon-256.png'
$size = 256

$bitmap = New-Object System.Drawing.Bitmap -ArgumentList $size, $size
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$leftPath = $null
$rightPath = $null
$leftBrush = $null
$rightBrush = $null
$ringPen = $null

try {
  $graphics.Clear([System.Drawing.Color]::Transparent)
  $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
  $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality

  $center = [float]($size / 2)
  $strokeWidth = 6.0
  $strokeInset = 28.0

  $ringRect = New-Object System.Drawing.RectangleF -ArgumentList $strokeInset, $strokeInset, ($size - ($strokeInset * 2)), ($size - ($strokeInset * 2))
  $ringPen = New-Object System.Drawing.Pen -ArgumentList ([System.Drawing.ColorTranslator]::FromHtml('#9CA3AF')), $strokeWidth
  $graphics.DrawEllipse($ringPen, $ringRect)

  $leftBrush = New-Object System.Drawing.SolidBrush -ArgumentList ([System.Drawing.ColorTranslator]::FromHtml('#15803D'))
  $rightBrush = New-Object System.Drawing.SolidBrush -ArgumentList ([System.Drawing.ColorTranslator]::FromHtml('#86EFAC'))

  $topPoint = New-Object System.Drawing.PointF -ArgumentList $center, 36.0
  $bottomPoint = New-Object System.Drawing.PointF -ArgumentList $center, 212.0

  $leftPath = New-Object System.Drawing.Drawing2D.GraphicsPath
  $leftPath.AddBezier($topPoint, (New-Object System.Drawing.PointF -ArgumentList 72.0, 84.0), (New-Object System.Drawing.PointF -ArgumentList 36.0, 150.0), (New-Object System.Drawing.PointF -ArgumentList 70.0, 212.0))
  $leftPath.AddLine((New-Object System.Drawing.PointF -ArgumentList 70.0, 212.0), $bottomPoint)
  $leftPath.AddLine($bottomPoint, $topPoint)
  $leftPath.CloseFigure()
  $graphics.FillPath($leftBrush, $leftPath)

  $rightPath = New-Object System.Drawing.Drawing2D.GraphicsPath
  $rightPath.AddBezier($topPoint, (New-Object System.Drawing.PointF -ArgumentList 184.0, 84.0), (New-Object System.Drawing.PointF -ArgumentList 220.0, 150.0), (New-Object System.Drawing.PointF -ArgumentList 186.0, 212.0))
  $rightPath.AddLine((New-Object System.Drawing.PointF -ArgumentList 186.0, 212.0), $bottomPoint)
  $rightPath.AddLine($bottomPoint, $topPoint)
  $rightPath.CloseFigure()
  $graphics.FillPath($rightBrush, $rightPath)

  $bitmap.Save($pngPath, [System.Drawing.Imaging.ImageFormat]::Png)
} finally {
  if ($leftPath) { $leftPath.Dispose() }
  if ($rightPath) { $rightPath.Dispose() }
  if ($leftBrush) { $leftBrush.Dispose() }
  if ($rightBrush) { $rightBrush.Dispose() }
  if ($ringPen) { $ringPen.Dispose() }
  $graphics.Dispose()
  $bitmap.Dispose()
}

[byte[]]$pngBytes = [System.IO.File]::ReadAllBytes($pngPath)
$stream = New-Object System.IO.MemoryStream
$writer = New-Object System.IO.BinaryWriter -ArgumentList $stream

try {
  $writer.Write([UInt16]0)
  $writer.Write([UInt16]1)
  $writer.Write([UInt16]1)
  $writer.Write([byte]0)
  $writer.Write([byte]0)
  $writer.Write([byte]0)
  $writer.Write([byte]0)
  $writer.Write([UInt16]1)
  $writer.Write([UInt16]32)
  $writer.Write([UInt32]$pngBytes.Length)
  $writer.Write([UInt32]22)
  $writer.Write($pngBytes)
  $writer.Flush()
  [System.IO.File]::WriteAllBytes($iconPath, $stream.ToArray())
} finally {
  $writer.Dispose()
  $stream.Dispose()
  Remove-Item $pngPath -Force -ErrorAction SilentlyContinue
}

Write-Host "Generated Windows icon at $iconPath"
