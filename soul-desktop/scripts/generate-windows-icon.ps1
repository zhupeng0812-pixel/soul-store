[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Drawing

$projectRoot = Split-Path -Parent $PSScriptRoot
$iconPath = Join-Path $projectRoot 'public\favicon.ico'
$iconSizes = @(16, 24, 32, 48, 64, 128, 256)

function New-IconPngBytes {
  param(
    [Parameter(Mandatory = $true)]
    [int]$Size
  )

  $bitmap = New-Object System.Drawing.Bitmap -ArgumentList $Size, $Size
  $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
  $leftPath = $null
  $rightPath = $null
  $leftBrush = $null
  $rightBrush = $null
  $ringPen = $null
  $stream = $null

  try {
    $graphics.Clear([System.Drawing.Color]::Transparent)
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $graphics.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $graphics.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality

    $scale = [float]($Size / 256.0)
    $center = [float]($Size / 2.0)
    $strokeWidth = [float][Math]::Max(1.25, 6.0 * $scale)
    $strokeInset = [float](28.0 * $scale)

    $ringRect = New-Object System.Drawing.RectangleF -ArgumentList $strokeInset, $strokeInset, ($Size - ($strokeInset * 2)), ($Size - ($strokeInset * 2))
    $ringPen = New-Object System.Drawing.Pen -ArgumentList ([System.Drawing.ColorTranslator]::FromHtml('#9CA3AF')), $strokeWidth
    $graphics.DrawEllipse($ringPen, $ringRect)

    $leftBrush = New-Object System.Drawing.SolidBrush -ArgumentList ([System.Drawing.ColorTranslator]::FromHtml('#15803D'))
    $rightBrush = New-Object System.Drawing.SolidBrush -ArgumentList ([System.Drawing.ColorTranslator]::FromHtml('#86EFAC'))

    $topPoint = New-Object System.Drawing.PointF -ArgumentList $center, (36.0 * $scale)
    $bottomPoint = New-Object System.Drawing.PointF -ArgumentList $center, (212.0 * $scale)

    $leftPath = New-Object System.Drawing.Drawing2D.GraphicsPath
    $leftPath.AddBezier($topPoint, (New-Object System.Drawing.PointF -ArgumentList (72.0 * $scale), (84.0 * $scale)), (New-Object System.Drawing.PointF -ArgumentList (36.0 * $scale), (150.0 * $scale)), (New-Object System.Drawing.PointF -ArgumentList (70.0 * $scale), (212.0 * $scale)))
    $leftPath.AddLine((New-Object System.Drawing.PointF -ArgumentList (70.0 * $scale), (212.0 * $scale)), $bottomPoint)
    $leftPath.AddLine($bottomPoint, $topPoint)
    $leftPath.CloseFigure()
    $graphics.FillPath($leftBrush, $leftPath)

    $rightPath = New-Object System.Drawing.Drawing2D.GraphicsPath
    $rightPath.AddBezier($topPoint, (New-Object System.Drawing.PointF -ArgumentList (184.0 * $scale), (84.0 * $scale)), (New-Object System.Drawing.PointF -ArgumentList (220.0 * $scale), (150.0 * $scale)), (New-Object System.Drawing.PointF -ArgumentList (186.0 * $scale), (212.0 * $scale)))
    $rightPath.AddLine((New-Object System.Drawing.PointF -ArgumentList (186.0 * $scale), (212.0 * $scale)), $bottomPoint)
    $rightPath.AddLine($bottomPoint, $topPoint)
    $rightPath.CloseFigure()
    $graphics.FillPath($rightBrush, $rightPath)

    $stream = New-Object System.IO.MemoryStream
    $bitmap.Save($stream, [System.Drawing.Imaging.ImageFormat]::Png)
    [byte[]]$pngBytes = $stream.ToArray()
    return $pngBytes
  } finally {
    if ($stream) { $stream.Dispose() }
    if ($leftPath) { $leftPath.Dispose() }
    if ($rightPath) { $rightPath.Dispose() }
    if ($leftBrush) { $leftBrush.Dispose() }
    if ($rightBrush) { $rightBrush.Dispose() }
    if ($ringPen) { $ringPen.Dispose() }
    $graphics.Dispose()
    $bitmap.Dispose()
  }
}

$iconEntries = foreach ($size in $iconSizes) {
  @{
    Size = $size
    Bytes = New-IconPngBytes -Size $size
  }
}

$stream = New-Object System.IO.MemoryStream
$writer = New-Object System.IO.BinaryWriter -ArgumentList $stream

try {
  $writer.Write([UInt16]0)
  $writer.Write([UInt16]1)
  $writer.Write([UInt16]$iconEntries.Count)

  $imageOffset = 6 + ($iconEntries.Count * 16)
  foreach ($entry in $iconEntries) {
    $entrySize = [int]$entry.Size
    [byte[]]$entryBytes = [byte[]]$entry.Bytes
    $dimensionByte = if ($entrySize -ge 256) { [byte]0 } else { [byte]$entrySize }

    $writer.Write($dimensionByte)
    $writer.Write($dimensionByte)
    $writer.Write([byte]0)
    $writer.Write([byte]0)
    $writer.Write([UInt16]1)
    $writer.Write([UInt16]32)
    $writer.Write([UInt32]$entryBytes.Length)
    $writer.Write([UInt32]$imageOffset)
    $imageOffset += $entryBytes.Length
  }

  foreach ($entry in $iconEntries) {
    $writer.Write([byte[]]$entry.Bytes)
  }

  $writer.Flush()
  [System.IO.File]::WriteAllBytes($iconPath, $stream.ToArray())
} finally {
  $writer.Dispose()
  $stream.Dispose()
}

Write-Host "Generated Windows icon at $iconPath"
