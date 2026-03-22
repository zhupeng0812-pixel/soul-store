[CmdletBinding()]
param(
  [switch]$OpenDevTools,
  [ValidateSet('stable', 'beta', 'internal')]
  [string]$UpdateChannel = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $projectRoot '.logs'
$timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$viteLog = Join-Path $logDir "vite-$timestamp.log"
$viteErrorLog = Join-Path $logDir "vite-$timestamp.stderr.log"
$electronLog = Join-Path $logDir "electron-$timestamp.log"
$electronErrorLog = Join-Path $logDir "electron-$timestamp.stderr.log"
$devServerUrl = 'http://127.0.0.1:7175'
$devServerChecks = @(
  $devServerUrl,
  "$devServerUrl/@vite/client"
)
$diagnosticsHint = Join-Path $env:APPDATA 'soul-desktop\soul-desktop\diagnostics'

function Write-Step {
  param([string]$Message)

  Write-Host "[soul-desktop] $Message"
}

function Resolve-NodeExecutable {
  $command = Get-Command node.exe -ErrorAction SilentlyContinue
  if ($command) {
    return $command.Source
  }

  $candidates = @(
    (Join-Path $env:ProgramFiles 'nodejs\node.exe'),
    (Join-Path ${env:ProgramFiles(x86)} 'nodejs\node.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\nodejs\node.exe')
  ) | Where-Object { $_ }

  foreach ($candidate in $candidates) {
    if (Test-Path $candidate) {
      return $candidate
    }
  }

  throw 'node.exe was not found. Install Node.js on Windows first.'
}

function Resolve-NpmExecutable {
  $command = Get-Command npm.cmd -ErrorAction SilentlyContinue
  if ($command) {
    return $command.Source
  }

  $candidates = @(
    (Join-Path $env:ProgramFiles 'nodejs\npm.cmd'),
    (Join-Path ${env:ProgramFiles(x86)} 'nodejs\npm.cmd'),
    (Join-Path $env:LOCALAPPDATA 'Programs\nodejs\npm.cmd')
  ) | Where-Object { $_ }

  foreach ($candidate in $candidates) {
    if (Test-Path $candidate) {
      return $candidate
    }
  }

  throw 'npm.cmd was not found. Install Node.js on Windows first.'
}

function Test-UrlReady {
  param([string]$Url)

  try {
    $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
    return $response.StatusCode -ge 200 -and $response.StatusCode -lt 400
  } catch {
    return $false
  }
}

function Wait-ForUrls {
  param(
    [string[]]$Urls,
    [int]$TimeoutSeconds = 60
  )

  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $deadline) {
    $allReady = $true
    foreach ($url in $Urls) {
      if (-not (Test-UrlReady -Url $url)) {
        $allReady = $false
        break
      }
    }
    if ($allReady) {
      return $true
    }
    Start-Sleep -Milliseconds 800
  }
  return $false
}

function Get-PortOwners {
  param([int]$Port)

  $connections = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
  if ($connections.Count -gt 0) {
    return @($connections | Select-Object -ExpandProperty OwningProcess -Unique)
  }

  $owners = @()
  $netstatExe = Join-Path $env:SystemRoot 'System32\netstat.exe'
  if (Test-Path $netstatExe) {
    $netstatOutput = & $netstatExe -ano -p tcp
    foreach ($line in @($netstatOutput | Select-String ":$Port\s+.*LISTENING")) {
      $parts = ($line.ToString() -split '\s+') | Where-Object { $_ }
      if ($parts.Length -gt 0) {
        $owners += $parts[-1]
      }
    }
  }

  return @($owners | Where-Object { $_ } | ForEach-Object { [int]$_ } | Select-Object -Unique)
}

function Stop-ProcessesById {
  param([int[]]$Ids)

  foreach ($id in @($Ids | Where-Object { $_ -gt 0 } | Select-Object -Unique)) {
    try {
      Stop-Process -Id $id -Force -ErrorAction Stop
      Write-Step "Stopped stale process $id"
    } catch {
      Write-Step ("Could not stop process {0}: {1}" -f $id, $_.Exception.Message)
    }
  }
}

function Stop-StaleElectron {
  $processes = @(
    Get-CimInstance Win32_Process -Filter "Name = 'electron.exe'" -ErrorAction SilentlyContinue |
      Where-Object { $_.CommandLine -like '*soul-desktop*' }
  )
  foreach ($process in $processes) {
    try {
      Stop-Process -Id $process.ProcessId -Force -ErrorAction Stop
      Write-Step "Stopped stale Electron $($process.ProcessId)"
    } catch {
      Write-Step ("Could not stop Electron {0}: {1}" -f $process.ProcessId, $_.Exception.Message)
    }
  }
}

function Ensure-WindowsOptionalDependency {
  param(
    [Parameter(Mandatory = $true)]
    [string]$PackageName,
    [Parameter(Mandatory = $true)]
    [string[]]$RequiredPaths,
    [string]$Label = $PackageName
  )

  $missingPath = $null
  foreach ($relativePath in $RequiredPaths) {
    $fullPath = Join-Path $projectRoot $relativePath
    if (-not (Test-Path $fullPath)) {
      $missingPath = $fullPath
      break
    }
  }

  if (-not $missingPath) {
    return
  }

  Write-Step "Installing missing Windows $Label optional dependency"
  $npmCmd = Resolve-NpmExecutable
  Push-Location $projectRoot
  try {
    & $npmCmd install $PackageName --no-save --no-fund --no-audit
  } finally {
    Pop-Location
  }
}

function Ensure-WindowsRollupBinary {
  Ensure-WindowsOptionalDependency `
    -PackageName '@rollup/rollup-win32-x64-msvc' `
    -RequiredPaths @(
      'node_modules\@rollup\rollup-win32-x64-msvc\package.json'
    ) `
    -Label 'Rollup'
}

function Ensure-WindowsLightningCssBinary {
  Ensure-WindowsOptionalDependency `
    -PackageName 'lightningcss-win32-x64-msvc@1.31.1' `
    -RequiredPaths @(
      'node_modules\lightningcss-win32-x64-msvc\package.json',
      'node_modules\lightningcss-win32-x64-msvc\lightningcss.win32-x64-msvc.node'
    ) `
    -Label 'Lightning CSS'
}

function Start-ViteServer {
  $nodeExe = Resolve-NodeExecutable
  $viteJs = Join-Path $projectRoot 'node_modules\vite\bin\vite.js'
  if (-not (Test-Path $viteJs)) {
    throw "Vite entry file not found at $viteJs"
  }

  $process = Start-Process -FilePath $nodeExe -ArgumentList @(
    $viteJs,
    '--host',
    '127.0.0.1',
    '--port',
    '7175',
    '--strictPort'
  ) -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput $viteLog -RedirectStandardError $viteErrorLog
  Write-Step "Started Vite dev server ($($process.Id))"
  return $process
}

function Start-ElectronApp {
  $electronExe = Join-Path $projectRoot 'node_modules\electron\dist\electron.exe'
  if (-not (Test-Path $electronExe)) {
    throw "Electron executable not found at $electronExe"
  }

  $previousDevServerUrl = $env:VITE_DEV_SERVER_URL
  $previousOpenDevTools = $env:SOUL_DESKTOP_OPEN_DEVTOOLS
  $previousUpdateChannel = $env:SOUL_DESKTOP_UPDATE_CHANNEL

  try {
    $env:VITE_DEV_SERVER_URL = $devServerUrl
    if ($OpenDevTools) {
      $env:SOUL_DESKTOP_OPEN_DEVTOOLS = '1'
    } else {
      Remove-Item Env:SOUL_DESKTOP_OPEN_DEVTOOLS -ErrorAction SilentlyContinue
    }
    if ($UpdateChannel) {
      $env:SOUL_DESKTOP_UPDATE_CHANNEL = $UpdateChannel
    } else {
      Remove-Item Env:SOUL_DESKTOP_UPDATE_CHANNEL -ErrorAction SilentlyContinue
    }

    $process = Start-Process -FilePath $electronExe -ArgumentList @('.') -WorkingDirectory $projectRoot -WindowStyle Normal -PassThru -RedirectStandardOutput $electronLog -RedirectStandardError $electronErrorLog
  } finally {
    if ($null -eq $previousDevServerUrl) {
      Remove-Item Env:VITE_DEV_SERVER_URL -ErrorAction SilentlyContinue
    } else {
      $env:VITE_DEV_SERVER_URL = $previousDevServerUrl
    }

    if ($null -eq $previousOpenDevTools) {
      Remove-Item Env:SOUL_DESKTOP_OPEN_DEVTOOLS -ErrorAction SilentlyContinue
    } else {
      $env:SOUL_DESKTOP_OPEN_DEVTOOLS = $previousOpenDevTools
    }

    if ($null -eq $previousUpdateChannel) {
      Remove-Item Env:SOUL_DESKTOP_UPDATE_CHANNEL -ErrorAction SilentlyContinue
    } else {
      $env:SOUL_DESKTOP_UPDATE_CHANNEL = $previousUpdateChannel
    }
  }
  Write-Step "Started Electron ($($process.Id))"
  return $process
}

New-Item -ItemType Directory -Force -Path $logDir | Out-Null
Write-Step "Project root: $projectRoot"
Write-Step "Logs: $logDir"

Ensure-WindowsRollupBinary
Ensure-WindowsLightningCssBinary
Stop-StaleElectron

if (Wait-ForUrls -Urls $devServerChecks -TimeoutSeconds 3) {
  Write-Step 'Reusing existing Vite dev server'
} else {
  $portOwners = @(Get-PortOwners -Port 7175)
  if ($portOwners.Count -gt 0) {
    Write-Step 'Port 7175 is occupied but the Vite page is not ready yet, restarting that process'
    Stop-ProcessesById -Ids $portOwners
    Start-Sleep -Seconds 1
  }

  Start-ViteServer | Out-Null
  if (-not (Wait-ForUrls -Urls $devServerChecks -TimeoutSeconds 60)) {
    throw "Vite dev server did not become ready. See $viteLog and $viteErrorLog"
  }
}

$electronProcess = Start-ElectronApp
Start-Sleep -Seconds 3
if ($electronProcess.HasExited) {
  throw "Electron exited immediately. See $electronLog and $electronErrorLog"
}

Write-Host ''
Write-Host 'Soul Desktop startup complete.'
Write-Host "Dev server: $devServerUrl"
Write-Host "Vite log: $viteLog"
Write-Host "Vite err: $viteErrorLog"
Write-Host "Electron log: $electronLog"
Write-Host "Electron err: $electronErrorLog"
Write-Host "Startup diagnostics: $diagnosticsHint"

exit 0
