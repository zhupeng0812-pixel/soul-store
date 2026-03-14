# 任务规格（Spec）

## 1. 任务信息
- 任务 ID：`20260313-desktop-workbench-phase-b`
- 任务标题：推进 `desktop-003` 的 `Phase B` 效率增强
- 负责人：Codex
- 创建日期：2026-03-13

## 2. 背景与目标

### 2.1 背景
- `desktop-003` 的 `Phase A` 已完成首轮落地，桌面端壳层、设置页结构和主页面信息密度已经统一，`npm run build` 已于 2026-03-13 通过。
- 当前桌面端仍然以鼠标点击驱动为主，高频动作分散在页面按钮和局部组件里，缺少统一命令层、快捷键层和快速入口。
- 现有键盘交互只存在于局部组件中，例如消息发送、行内重命名和侧栏宽度调整，尚未形成桌面工作台级别的效率体系。

### 2.2 目标
- 目标 1：建立可扩展的 `command registry + keymap + dispatcher` 基础层，作为后续快捷键和命令面板的唯一入口。
- 目标 2：落地第一批全局命令与快捷键，覆盖设置、命令面板、快速打开、新建工作区、侧边栏显隐、搜索入口和帮助入口。
- 目标 3：落地第一批工作区高频动作快捷键，覆盖文件树、输入区、发送、新建、重命名、删除、刷新和面板切换。
- 目标 4：补齐最近工作区、最近会话、技能页筛选入口等效率增强能力，但不把本阶段扩成新的产品线。

## 3. 范围与非目标

### 3.1 本次范围（In Scope）
- `soul-desktop` renderer 侧的命令模型、命令注册表、键位映射、命令上下文和全局键盘分发。
- 命令面板、快速打开、只读快捷键帮助入口及其最小可用 UI。
- 工作区页、工作区列表页、技能页的高频动作接线。
- Electron 层必要的最小桥接能力，仅用于窗口级动作或无法在 renderer 内完成的命令。

### 3.2 非目标（Out of Scope）
- 不实现用户自定义快捷键编辑器，首版只支持平台预设键位和只读展示。
- 不实现应用失焦时的系统级全局热键。
- 不在首版实现文件内容级全文搜索。
- 不在首版实现文件级 `Quick Open`，仅覆盖页面级和工作区级快速打开。
- 不改后端契约，不为本阶段新增大块 API。

## 4. 冻结决策
- 命令层目录固定为 `soul-desktop/src/desktop/commands/`。
- 命令对象首版字段为：`id`、`title`、`description`、`scope`、`defaultShortcut`、`aliases`、`when`、`run`。
- 命令面板主入口使用 `Cmd/Ctrl+Shift+P`，同时兼容 `Cmd/Ctrl+K`。
- `Cmd/Ctrl+P` 首版仅做页面级与工作区级 `Quick Open`。
- `Cmd/Ctrl+Shift+F` 首版只做搜索入口，不承诺文件内容搜索。
- 快捷键说明首版只读展示，落点放在设置页或命令面板帮助入口。
- 快捷键冲突优先级固定为：文本输入控件优先，其次按 `scope + when` 决定命令是否生效。

## 5. 影响面分析
- 全局入口：
  - `soul-desktop/src/App.vue`
  - `soul-desktop/src/router/index.ts`
  - `soul-desktop/src/desktop/components/DesktopLayout.vue`
  - `soul-desktop/src/desktop/components/DesktopSidebar.vue`
- 页面与组件：
  - `soul-desktop/src/desktop/views/DesktopHomeView.vue`
  - `soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`
  - `soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
  - `soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue`
  - `soul-desktop/src/desktop/views/DesktopWorkspaceRuntimeView.vue`
  - `soul-desktop/src/desktop/views/DesktopSkillsView.vue`
  - `soul-desktop/src/desktop/views/DesktopSettingsView.vue`
  - `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`
  - `soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue`
- Electron 桥接候选：
  - `soul-desktop/electron/main.mjs`
  - `soul-desktop/electron/preload.mjs`
- 新增模块候选：
  - `soul-desktop/src/desktop/commands/**`

## 6. 验收标准（Definition of Done）
- [ ] 存在统一命令层，不再把全局快捷键直接散落到多个 Vue 页面中。
- [ ] 命令面板、快速打开和快捷键帮助入口可用。
- [ ] 至少 6 个全局动作支持命令调用与预设快捷键。
- [ ] 至少 6 个工作区高频动作支持命令调用与预设快捷键。
- [ ] 最近工作区、最近会话或技能筛选至少有一条效率链路得到增强。
- [ ] `soul-desktop` 构建通过，且未引入新的主流程编译错误。

## 7. 风险与缓解
- 风险：若先直接绑快捷键，不先抽命令层，后续命令面板和帮助入口会继续返工。
  - 缓解：先冻结命令模型和目录，再做具体动作接入。
- 风险：局部组件已经存在若干键盘事件，可能与全局分发冲突。
  - 缓解：首版明确文本输入优先，局部组件保留自身事件，全局只接管未消费动作。
- 风险：若 `Quick Open` 首版范围过大，会把阶段节奏拖慢。
  - 缓解：只做页面级和工作区级目标，不接文件级搜索与打开。
