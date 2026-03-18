---
id: desktop-003-phase-c-smoke-results-20260313
title: Soul Desktop Phase C Smoke Results 2026-03-13
type: test
status: partial
track: desktop
owner: codex
created: 2026-03-13
updated: 2026-03-13
related_docs:
  - docs/tests/desktop/desktop-003-phase-c-smoke-checklist-v1.md
  - docs/plans/desktop/desktop-003-phase-c-polish-and-doc-closure-worklist-v1.md
  - .codex/specflow/tasks/20260313-desktop-workbench-phase-c/progress.md
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks:
  - .codex/specflow/tasks/20260313-desktop-workbench-phase-c
---
# Soul Desktop Phase C 冒烟结果

## 1. 执行信息
- 执行日期：2026-03-13
- 执行人：Codex
- 环境：Windows 本地开发环境
- 启动方式：`powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-windows-electron.ps1`
- Vite 状态：`http://127.0.0.1:7175/@vite/client` 返回 `200`
- Electron 进程：主窗口标题为 `Soul Desktop`

## 2. 结果汇总

| 模块 | 检查项 | 结果 | 备注 |
| --- | --- | --- | --- |
| 启动 | 应用可正常启动并进入桌面端主界面 | PASS | 已拉起 Vite 与 Electron |
| 命令面板 | `Ctrl+Shift+P` 打开命令面板 | PASS | 已截图 |
| 命令面板 | `Ctrl+K` 打开命令面板 | PASS | 已截图 |
| Quick Open | `Ctrl+P` 打开 `Quick Open` | PASS | 已截图 |
| 搜索入口 | `Ctrl+Shift+F` 打开搜索入口 | PASS | 已截图 |
| 设置入口 | `Ctrl+,` 打开设置工作台 | PASS | 已截图 |
| Quick Open 执行 | `Quick Open -> 设置` | PASS | 成功跳转设置页 |
| 搜索入口执行 | `搜索入口 -> 技能中心` | PASS | 成功跳转技能页 |
| 申请实例 | `Ctrl+Shift+N` 打开远程实例申请弹窗 | PASS | 已截图 |
| 侧边栏 | `Ctrl+Shift+A` 切换侧边栏 | FAIL | 进入异常遮罩态，`Esc` 无法恢复 |
| 工作区面板 | `Ctrl+1 / Ctrl+2 / Ctrl+3` | BLOCKED | 桌面焦点与键盘序列不稳定，且被异常遮罩问题污染 |
| 文件页快捷键 | `Mod+Shift+E / F5 / F2 / Delete` | NOT RUN | 依赖工作区详情页稳定进入后补测 |
| 协作页快捷键 | `Mod+Shift+L / Mod+Enter / F5` | NOT RUN | 依赖工作区详情页稳定进入后补测 |
| 输入焦点冲突 | 输入框不抢键 / 重命名场景不误删 | NOT RUN | 需要工作区与文件树场景稳定后补测 |

## 3. 关键结论
- 全局命令层已具备可用性，`命令面板 / Quick Open / 搜索入口 / 设置入口 / 申请实例` 都能在桌面端被实际触发。
- `Quick Open` 和 `搜索入口` 不只是能打开弹层，已经能执行到目标页面。
- 当前最大的明确问题是 `Ctrl+Shift+A`。它不是简单“无效”，而是会把工作区列表页打进异常遮罩态，并阻断后续继续验证。

## 4. Blocker 记录

### Blocker 1
- 标题：`Ctrl+Shift+A` 触发异常遮罩态
- 现象：在工作区列表页触发侧边栏快捷键后，页面出现持续遮罩，`Esc` 不能恢复。
- 影响范围：工作区列表页后续所有快捷键验证都会被污染。
- 暂定级别：高

### Blocker 2
- 标题：桌面焦点与屏幕取证不稳定
- 现象：Windows 桌面上其他应用会抢占前台，导致屏幕截图可能采到错误窗口；已通过窗口置顶缓解，但工作区级键盘序列仍不稳定。
- 影响范围：工作区详情页、文件页、协作页的人工冒烟效率较低。
- 暂定级别：中

## 5. 证据文件
- `D:\code\soul-store\.codex\artifacts\b2-command.png`
- `D:\code\soul-store\.codex\artifacts\b2-command-k.png`
- `D:\code\soul-store\.codex\artifacts\b2-quick-open.png`
- `D:\code\soul-store\.codex\artifacts\b2-search.png`
- `D:\code\soul-store\.codex\artifacts\b2-settings.png`
- `D:\code\soul-store\.codex\artifacts\flow-quick-open-settings.png`
- `D:\code\soul-store\.codex\artifacts\flow-search-skills.png`
- `D:\code\soul-store\.codex\artifacts\flow-request-workspace.png`

## 6. 下一步建议
1. 先定位并修复 `Ctrl+Shift+A` 的异常遮罩问题。
2. 修复后重跑工作区级 `Ctrl+1 / Ctrl+2 / Ctrl+3`。
3. 再补文件页、协作页与输入焦点冲突验证。
