---
id: desktop-001-sprint-a-acceptance-log-20260308
title: Soul Desktop 1.0 Sprint A Acceptance Log 2026-03-08
type: test
status: partial
track: desktop
owner: damon
created: 2026-03-08
updated: 2026-03-08
related_docs:
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/plans/desktop/desktop-001-soul-desktop-1-0-plan-sprint-a.md
  - docs/summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md
module: foundation-and-baseline
mainline_stage: foundation
source_tasks: []
---
# Soul Desktop 1.0 Sprint A 验收记录

## 文档定位

- 文档类型：`test`
- 适用范围：`desktop-001 / Sprint A`
- 目标：持续记录 Sprint A 功能验收过程中发现的问题、需求调整、修改结果、自动测试结果、手动验证结论
- 维护方式：在同一文档内按时间顺序追加，不拆分多份

## 记录规则

- 每次形成一个完整闭环后记录一次：`问题/调整 -> 修改 -> 自动测试 -> 手动验收结论 -> 下一步`
- 如果只是讨论，没有代码或文档落地，不单独记一条实现记录
- 需求调整必须写清楚影响范围：需求、交互、实现、测试
- 每条记录都尽量附上对应提交号；未提交时标记为 `uncommitted`

## 当前验收基线

- 基线提交：`35ad220`
- 当前阶段定义：`Sprint A 已完成首轮开发，进入功能验收与补强阶段`
- 当前目标：验证并补强本地工作区、文件系统、编辑器、恢复、设置基础
- 当前不在 Sprint A 验收范围内：
  - 本地 Runtime / ask / plan / agent
  - 远程 Shell 工作区真实联通
  - Skills 正式能力

## Sprint A 验收清单

- 本地工作区可创建、打开、固定、重命名、删除
- `local_temp` 与 `local_shell` 可稳定打开
- 文件树可浏览目录并记住展开状态
- 文本类文件可打开、编辑、保存、关闭
- 编辑器存在脏状态提示与关闭确认
- 图片、Markdown、JSON、CSV、PDF 可按既定方式预览
- Office 文件走外部打开链路
- 最近工作区、最近文件、打开页签可恢复
- 设置页可查看本地数据目录、恢复策略、版本信息
- `npm test`、`npm run build`、`npm run desktop:build` 通过

## 记录模板

### YYYY-MM-DD HH:mm

- 问题/调整：
- 处理结果：
- 自动测试：
- 手动验收：
- 结论：
- 下一步：

## 记录

### 2026-03-08 23:59

- 问题/调整：建立 Sprint A 单一验收记录文档，后续所有补强与测试结果统一沉淀到同一处。
- 处理结果：新增本文件，定义记录规则、验收范围和验收清单。
- 自动测试：未执行。本次仅新增记录文档。
- 手动验收：未执行。
- 结论：后续 Sprint A 每次修改和测试完成后，都在本文件追加记录。
- 下一步：开始第一轮功能验收，按清单逐项确认问题并修复。

### 2026-03-08 10:29

- 问题/调整：
  - 左侧菜单栏固定宽度且默认展开，占用工作区空间，且缺少图标。
  - 首页与工作区列表卡片过宽，首屏布局松散。
  - 打开工作区自动出现 `materials / outputs` 目录，不符合“按原目录结构呈现”的验收口径。
  - 顶部标题栏过高，挤占工作区有效空间。
  - 右上角缺少窗口控制按钮。
- 处理结果：
  - 新增 `DesktopIcon`，侧栏改为默认收起，补齐首页/工作区/技能/设置图标，并增加展开/收起控制。
  - 收紧 `DesktopLayout` 顶部壳高度，主内容区内边距同步下调。
  - 首页和工作区列表页改为更紧凑的响应式卡片栅格，单卡最大宽度限制为 `360px`。
  - Electron 主进程新增 `最小化 / 最大化 / 关闭` IPC，标题栏右侧增加窗口控制按钮。
  - 停止新建工作区时自动创建 `materials / outputs`；同时补了旧工作区空目录清理，只清掉空的遗留目录，不删除用户已有内容。
  - 新建文件对话框占位文案从 `outputs/...` 改为中性路径示例。
- 自动测试：
  - `cd soul-desktop && npm test`：`10 passed`
  - `cd soul-desktop && npm run build`：通过
  - `cd soul-desktop && npm run desktop:build`：通过
  - 非阻塞告警仍存在：`vendor-ui` 包体较大、默认 Electron icon、macOS notarization 未配置
- 手动验收：
  - 待你进行界面确认，重点看侧栏默认态、首页卡片宽度、工作区空目录是否消失、顶部高度和右上角窗口按钮。
  - 对于旧工作区，只有空的 `materials / outputs` 会被自动清理；若目录中已有内容，会保留，避免误删用户数据。
- 结论：这轮 5 个验收问题已经完成代码修正并通过自动校验，等待你做 UI 和交互层面的手动确认。
- 下一步：请你打开桌面端复验这 5 项；如果通过，我再继续处理下一批 Sprint A 验收问题，并在本文件持续追加记录。
