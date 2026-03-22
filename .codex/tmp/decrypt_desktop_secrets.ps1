$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
$path = Join-Path $env:APPDATA 'soul-desktop\soul-desktop\desktop-secrets.bin'
$bytes = [System.IO.File]::ReadAllBytes($path)
try {
  $plain = [System.Security.Cryptography.ProtectedData]::Unprotect($bytes, $null, [System.Security.Cryptography.DataProtectionScope]::CurrentUser)
  [System.Text.Encoding]::UTF8.GetString($plain)
} catch {
  Write-Error $_
  exit 1
}
