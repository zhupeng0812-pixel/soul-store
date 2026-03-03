# Windows OpenSSH 服务器安装与配置

本文说明如何使用项目中的脚本在 Windows 上安装并配置 OpenSSH 服务器，以便通过 `ssh` 登录本机或从其他机器远程登录。

## 脚本位置

- **路径**：`scripts/install-openssh-server.ps1`
- **适用系统**：Windows 10 1809 及以上 / Windows 11
- **权限要求**：必须以**管理员身份**运行 PowerShell

## 使用方法

### 1. 以管理员身份打开 PowerShell

- 按 `Win` 键，输入 `PowerShell`
- 右键 **「Windows PowerShell」** → **「以管理员身份运行」**
- 若弹出 UAC（用户账户控制），请选择 **「是」**

### 2. 进入项目目录并执行脚本

```powershell
cd D:\works2\soul-store
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\scripts\install-openssh-server.ps1
```

若项目在其他盘符或路径，请将 `D:\works2\soul-store` 改为你的项目根目录。

### 3. 脚本会自动完成

| 步骤 | 说明 |
|------|------|
| 1. 检查 OpenSSH 状态 | 列出已安装的 OpenSSH 组件 |
| 2. 安装 OpenSSH 服务器 | 若未安装则通过 Windows 可选功能安装 |
| 3. 启动并配置服务 | 将 `sshd` 设为开机自启并立即启动 |
| 4. 防火墙规则 | 添加入站规则，允许 TCP 22 端口 |

### 4. 验证

在 Git Bash、WSL 或任意终端执行：

```bash
ssh Administrator@127.0.0.1
```

输入当前 Windows 用户密码即可登录。若需从其他机器登录，将 `127.0.0.1` 改为本机 IP，并确保防火墙允许 22 端口入站。

## 常见问题

| 情况 | 处理 |
|------|------|
| 提示「无法加载，因为在此系统上禁止运行脚本」 | 在**当前 PowerShell 窗口**执行：`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force` 后再运行脚本 |
| 提示需要提升权限 / 操作被拒绝 | 必须使用**以管理员身份运行**的 PowerShell |
| 安装组件时报错或找不到 OpenSSH | 确认系统为 Windows 10 1809+ 或 Windows 11，并保持网络畅通（安装会从微软拉取组件） |
| 仍然 `Connection refused` | 检查服务：`Get-Service sshd` 状态应为 `Running`；确认防火墙已放行 22 端口 |

## 可选：修改默认 Shell

登录后若希望默认使用 PowerShell 而非 CMD，在**管理员 PowerShell** 中执行：

```powershell
New-ItemProperty -Path "HKLM:\SOFTWARE\OpenSSH" -Name DefaultShell -Value "C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe" -PropertyType String -Force
Restart-Service sshd
```

## 相关文件

- 脚本：`scripts/install-openssh-server.ps1`
- 服务名：`sshd`
- 配置文件（可选高级配置）：`C:\ProgramData\ssh\sshd_config`
