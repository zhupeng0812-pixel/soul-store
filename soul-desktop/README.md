# Soul Desktop

Soul Desktop 是独立的 Electron 桌面端客户端，当前主线已经收口为一套可用的 workbench：

- `Home`：最近工作区、快捷入口、状态概览
- `Workspaces`：远程实例申请、远程工作区列表、实例管理
- `Workspace`：协作、文件、运行时三块主面板
- `Skills`：查看远程实例 `/app/skills` 并执行启用、安装、配置
- `Settings`：账号与云端、本地工作区、Runtime / 模型、诊断与更新、关于

## 开发启动

```bash
cd soul-desktop
npm install
```

默认启动方式：

```bash
npm run desktop:dev
```

`desktop:dev` 现在是平台感知入口，默认使用 `dev` 模式，并按当前系统平台选择启动链路：

- Windows / WSL：自动走 Windows 启动脚本
- macOS / Linux：自动走本地 `dev` 链路
- 如果平台上下文不明确，项目规则默认按 Windows 处理

Windows 下的实际启动脚本仍然是：

```bash
npm run desktop:dev:windows
```

如果需要自动打开 DevTools：

```bash
npm run desktop:dev:inspect
# 或
npm run desktop:dev:windows:inspect
```

如需绕过平台自动选择，也可以显式指定：

```bash
npm run desktop:dev:windows
npm run desktop:dev:generic
```

## 页面与主链路

### 登录

- 云端登录仍然是远程工作区、远程会话和实例技能的前置条件。
- 未登录时，`Workspaces`、`Skills`、`Settings` 会给出明确引导入口。

### 工作区

- `Workspaces` 页支持发起远程实例申请、查看远程工作区、重试失败申请、删除失败记录。
- 进入具体工作区后，当前主面板分为：
  - `Collaborate`
  - `Files`
  - `Runtime`
- 文件页已接入远程文件树、创建/重命名/删除/刷新等高频动作。
- 协作页已接入会话区、输入区和发送动作。

### 技能中心

- `Skills` 页基于远程实例 `/app/skills` 数据展示目录和已安装技能。
- 已支持搜索、分类筛选、启用/停用、安装、配置保存、卸载平台记录。

### 设置

- `Settings` 已重构为桌面工作台结构，而不是长表单。
- 当前分区：
  - `账号与云端`
  - `本地工作区`
  - `Runtime / 模型`
  - `诊断与更新`
  - `关于`
- `About` 区块内已经收口了帮助入口，可直接打开快捷键帮助、命令面板、快速打开和搜索入口。

## 命令与快捷键

当前已经稳定接入的全局快捷键：

| 动作 | 快捷键 |
| --- | --- |
| 打开命令面板 | `Cmd/Ctrl+Shift+P` 或 `Cmd/Ctrl+K` |
| 快速打开 | `Cmd/Ctrl+P` |
| 打开搜索入口 | `Cmd/Ctrl+Shift+F` |
| 打开设置 | `Cmd/Ctrl+,` |
| 切换侧边栏 | `Cmd/Ctrl+B` |
| 新建远程工作区入口 | `Cmd/Ctrl+Shift+N` |
| 下一个已打开工作区 | `Ctrl+Tab` |
| 上一个已打开工作区 | `Ctrl+Shift+Tab` |
| 切回上一个工作区 | `Ctrl+\`` |

说明：

- 页面级和工作区级命令会按当前路由动态注册。
- 已注册命令和对应快捷键可以通过命令面板的 `快捷键帮助` 视图查看。
- `Settings -> 关于 -> 帮助入口` 也可以进入同一套帮助入口。

## 构建与打包

仅构建 renderer：

```bash
npm run build
```

构建 unpacked Electron 目录：

```bash
npm run desktop:build
```

输出目录默认在：

- `soul-desktop/release/win-unpacked/`

Windows 打包：

```bash
npm run desktop:pack
```

本地未签名验证包：

```bash
npm run desktop:pack:unsigned
```

macOS 打包：

```bash
npm run desktop:pack:mac
```

如需显式打 `x64` 或 `universal`：

```bash
npm run desktop:pack:mac:x64
npm run desktop:pack:mac:universal
```

说明：

- `desktop:pack` 走 Windows 打包脚本，产物输出到 `soul-desktop/release/`
- `desktop:pack:unsigned` 只用于本机验证，不适合作为正式发布包
- `desktop:pack:mac` 默认按当前机器架构打包；在 Apple Silicon 上默认产出 `arm64`
- 自动更新当前走 SoulStore 公共发布接口 `/api/v1/public/client-updates/check`，不依赖独立的 `latest.yml` / `latest-mac.yml` 静态目录
- 自动更新默认检查 `stable` 通道；本地 Windows 联调时可通过 `npm run desktop:dev:windows -- -UpdateChannel beta` 临时切到 `beta`
- 如果没有 Apple Developer ID / 公证环境，mac 打包脚本会保留仅用于本机验证的 ad-hoc 签名产物，不作为正式分发包
- mac 图标会在打包前由 `public/favicon.svg` 生成到临时构建目录，不需要手工维护 `.icns`
- Windows 图标生成脚本：

```bash
npm run desktop:icon:win
```

## 文档与回归

当前可直接参考的文档：

- 首轮人工冒烟清单：`docs/tests/desktop/desktop-003-phase-c-smoke-checklist-v1.md`
- 首轮人工冒烟结果：`docs/tests/desktop/desktop-003-phase-c-smoke-results-20260313.md`
- 桌面端体验回归清单：`docs/tests/desktop/desktop-003-desktop-experience-checklist-v1.md`

## 当前已知限制

以下问题在 2026-03-13 仍未完全收口，README 不把它们当成稳定能力：

- 侧边栏切换快捷键已改为 `Cmd/Ctrl+B`，避免与常见截图工具对 `Cmd/Ctrl+Shift+A` 的占用冲突。
- 工作区级快捷键仍在继续补充人工回归，不在 README 中列为稳定默认键位。
- 打包产物虽然已经支持写入自定义图标，但正式发布仍需要可信 Windows 代码签名。
