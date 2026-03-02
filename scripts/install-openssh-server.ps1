# Windows OpenSSH 服务器安装与配置脚本
# 请以管理员身份运行 PowerShell，然后执行: .\scripts\install-openssh-server.ps1

$ErrorActionPreference = "Stop"

Write-Host "=== 1. 检查 OpenSSH 状态 ===" -ForegroundColor Cyan
$caps = Get-WindowsCapability -Online | Where-Object Name -like 'OpenSSH*'
$caps | Format-Table Name, State -AutoSize

$serverCap = $caps | Where-Object Name -eq 'OpenSSH.Server~~~~0.0.1.0'
if (-not $serverCap) {
    Write-Host "未找到 OpenSSH.Server 组件，尝试安装 OpenSSH.Server~~~~0.0.1.0" -ForegroundColor Yellow
}

if ($serverCap.State -ne 'Installed') {
    Write-Host "`n=== 2. 安装 OpenSSH 服务器 ===" -ForegroundColor Cyan
    Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
    Write-Host "OpenSSH 服务器安装完成。" -ForegroundColor Green
} else {
    Write-Host "OpenSSH 服务器已安装，跳过安装步骤。" -ForegroundColor Green
}

Write-Host "`n=== 3. 启动并配置 SSH 服务 ===" -ForegroundColor Cyan
Set-Service -Name sshd -StartupType 'Automatic'
Start-Service sshd
Get-Service sshd | Format-Table Name, Status, StartType -AutoSize

Write-Host "`n=== 4. 防火墙规则（允许端口 22）===" -ForegroundColor Cyan
$existing = Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -ErrorAction SilentlyContinue
if (-not $existing) {
    New-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -DisplayName 'OpenSSH Server (sshd)' -Enabled True -Direction Inbound -Protocol TCP -Action Allow -LocalPort 22
    Write-Host "已创建防火墙规则。" -ForegroundColor Green
} else {
    Write-Host "防火墙规则已存在。" -ForegroundColor Green
}

Write-Host "`n=== 完成 ===" -ForegroundColor Green
Write-Host "本机测试: ssh Administrator@127.0.0.1" -ForegroundColor White
