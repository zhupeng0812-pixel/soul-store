---
id: desktop-003-phase-c-smoke-checklist
title: Soul Desktop Phase C Smoke Checklist
type: checklist
status: draft
track: desktop
owner: codex
created: 2026-03-13
updated: 2026-03-13
related_docs:
  - docs/plans/desktop/desktop-003-phase-c-polish-and-doc-closure-worklist-v1.md
  - docs/plans/desktop/desktop-003-phase-b-efficiency-enhancement-worklist-v1.md
  - .codex/specflow/tasks/20260313-desktop-workbench-phase-b/acceptance.md
  - soul-desktop/package.json
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks:
  - .codex/specflow/tasks/20260313-desktop-workbench-phase-c
---
# Soul Desktop Phase C 冒烟清单
> 目的：为 `desktop-003 / Phase C / C0` 提供统一人工冒烟口径。
> 适用版本：2026-03-13 当日 `Phase B` 完成后的桌面端实现。
> 默认启动方式：在 [package.json](/D:/code/soul-store/soul-desktop/package.json) 中使用 `npm run desktop:dev`。

## 1. 执行规则
1. 每条检查项都必须记录结果：`PASS / FAIL / BLOCKED / NOT RUN`
2. `FAIL` 必须写现象、复现步骤和影响范围。
3. `BLOCKED` 必须写阻断原因。
4. 只验证已实现能力，不把未来规划写进结论。

## 2. 冒烟覆盖面

### 2.1 启动与基础可达性
- [ ] 桌面端可正常启动到主界面
- [ ] 登录后可进入 `Home`
- [ ] 可正常进入 `Workspaces`
- [ ] 可正常进入 `Skills`
- [ ] 可正常进入 `Settings`

### 2.2 命令面板
- [ ] `Cmd/Ctrl+Shift+P` 可以打开命令面板
- [ ] `Cmd/Ctrl+K` 可以打开命令面板
- [ ] `Esc` 可以关闭命令面板
- [ ] 方向键上下移动选择正常
- [ ] `Enter` 可以执行当前选中命令
- [ ] 命令面板内切换 `Help / Search / Quick Open` 时不会错误关闭

### 2.3 Quick Open
- [ ] `Cmd/Ctrl+P` 可以打开 `Quick Open`
- [ ] 可以从 `Quick Open` 跳转到 `Home`
- [ ] 可以从 `Quick Open` 跳转到 `Workspaces`
- [ ] 可以从 `Quick Open` 跳转到 `Skills`
- [ ] 可以从 `Quick Open` 打开最近工作区
- [ ] 可以从 `Quick Open` 打开最近会话

### 2.4 全局快捷键
- [ ] `Cmd/Ctrl+,` 打开设置页
- [ ] `Cmd/Ctrl+Shift+F` 打开搜索入口
- [ ] `Cmd/Ctrl+B` 切换侧边栏显隐
- [ ] `Cmd/Ctrl+Shift+N` 可触发远程实例申请入口

### 2.5 工作区面板切换
- [ ] `Cmd/Ctrl+1` 切换到对话模式
- [ ] `Cmd/Ctrl+2` 切换到协作模式
- [ ] `Cmd/Ctrl+3` 切换到文件模式
- [ ] `Cmd/Ctrl+4` 在本地工作区切换到运行时页
- [ ] 远程工作区下 `Cmd/Ctrl+4` 不会跳到不支持的页面

### 2.6 文件页快捷键
- [ ] `Cmd/Ctrl+Shift+E` 聚焦文件树
- [ ] `F5` 刷新文件页
- [ ] 远程工作区 `Cmd/Ctrl+Alt+N` 新建文件
- [ ] 远程工作区 `Cmd/Ctrl+Alt+Shift+N` 新建目录
- [ ] 远程工作区 `F2` 重命名选中项
- [ ] 远程工作区 `Delete` 删除选中项

### 2.7 协作页快捷键
- [ ] `Cmd/Ctrl+Shift+L` 聚焦输入区
- [ ] `Cmd/Ctrl+Enter` 发送消息
- [ ] 命令面板可以触发“开始新会话”
- [ ] `F5` 可以刷新协作区

### 2.8 技能页入口
- [ ] `Cmd/Ctrl+Shift+F` 搜索入口能正确落到技能页
- [ ] 技能页搜索框能被聚焦
- [ ] 技能页 `F5` 刷新正常

### 2.9 输入焦点冲突
- [ ] 输入框内输入普通文本时不会误触发全局命令
- [ ] 协作区输入框内 `Enter` 与 `Cmd/Ctrl+Enter` 行为符合预期
- [ ] 文件树重命名输入中不会误触发页面级删除或刷新

## 3. 记录模板

### 3.1 记录头
- 执行日期：
- 执行人：
- 应用版本：
- 启动命令：
- 环境：

### 3.2 结果表
| 模块 | 检查项 | 结果 | 备注 |
| --- | --- | --- | --- |
| 命令面板 | `Cmd/Ctrl+Shift+P` 打开 | NOT RUN |  |
| 命令面板 | `Cmd/Ctrl+K` 打开 | NOT RUN |  |
| Quick Open | 最近工作区打开 | NOT RUN |  |
| 全局快捷键 | `Cmd/Ctrl+,` | NOT RUN |  |
| 工作区 | `Cmd/Ctrl+1 / 2 / 3 / 4` | NOT RUN |  |
| 文件页 | `F2 / Delete / F5` | NOT RUN |  |
| 协作页 | `Cmd/Ctrl+Shift+L / Cmd/Ctrl+Enter` | NOT RUN |  |
| 技能页 | 搜索入口聚焦 | NOT RUN |  |
| 焦点冲突 | 输入框不抢键 | NOT RUN |  |

## 4. 阻断项记录
如有阻断问题，按以下格式补充：

### Blocker N
- 标题：
- 现象：
- 复现步骤：
- 影响范围：
- 暂定级别：

## 5. 执行结论
- 是否允许进入 `C1`：
- 结论说明：
