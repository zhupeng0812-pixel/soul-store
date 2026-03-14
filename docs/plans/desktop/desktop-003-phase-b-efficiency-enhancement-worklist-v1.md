---
id: desktop-003-phase-b
title: Soul Desktop Phase B Efficiency Enhancement Worklist
type: worklist
status: draft
track: desktop
owner: codex
created: 2026-03-13
updated: 2026-03-13
related_docs:
  - docs/plans/desktop/desktop-003-workbench-experience-upgrade-plan-v1.md
  - soul-desktop/src/App.vue
  - soul-desktop/src/router/index.ts
  - soul-desktop/src/desktop/components/DesktopLayout.vue
  - soul-desktop/src/desktop/components/DesktopSidebar.vue
  - soul-desktop/src/desktop/views/DesktopHomeView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspacesView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceRuntimeView.vue
  - soul-desktop/src/desktop/views/DesktopSkillsView.vue
  - soul-desktop/src/desktop/views/DesktopSettingsView.vue
  - soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue
  - soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue
  - soul-desktop/electron/main.mjs
  - soul-desktop/electron/preload.mjs
---

# Soul Desktop Phase B：效率增强工作清单

> 文档角色：把 `desktop-003` 的 `Phase B` 从“方向讨论”收口成一份可直接执行的工作清单。
> 当前前提：`Phase A` 首轮实现已完成，桌面端 UI 骨架、设置页结构和主页面信息密度已收口，`npm run build` 于 2026-03-13 通过。

## 1. 本阶段目标

`Phase B` 不再继续做纯 UI 收口，而是把桌面端从“能用”推进到“适合高频使用”。

本阶段只聚焦三件事：

1. 建命令层，让动作有统一注册和调用入口。
2. 建快捷键层，让核心动作不再依赖层层点按钮。
3. 建效率入口，让最近工作区、最近会话、搜索筛选和常用操作更快可达。

## 2. 已冻结的首版决策

为避免实现过程中反复改口，先冻结以下决策：

1. 命令层目录固定为 `soul-desktop/src/desktop/commands/`。
2. 命令对象首版字段固定为：
   - `id`
   - `title`
   - `description`
   - `scope`
   - `defaultShortcut`
   - `aliases`
   - `when`
   - `run`
3. 命令面板主入口使用 `Cmd/Ctrl+Shift+P`，兼容 `Cmd/Ctrl+K`。
4. `Cmd/Ctrl+P` 首版只做页面级与工作区级 `Quick Open`。
5. `Cmd/Ctrl+Shift+F` 首版只做搜索入口，不承诺文件内容搜索。
6. 快捷键设置首版只读展示，不做用户自定义编辑。
7. 快捷键冲突优先级固定为：文本输入控件优先，其次按 `scope + when` 决定是否生效。

## 3. 执行顺序

`Phase B` 按 `B1 -> B2 -> B3` 连续推进，不建议跳步。

1. `B1` 先建立命令与键位基础层。
2. `B2` 再落地第一批全局入口和全局快捷键。
3. `B3` 最后把工作区高频操作和列表页效率链路接上。

## 4. B1：命令与键位基础层

### 4.1 目标

建立 `command registry + keymap + dispatcher + context` 的最小可用架构，让后续所有快捷键和命令入口都走统一层。

### 4.2 工作清单

1. 新增 `soul-desktop/src/desktop/commands/` 目录，并冻结首版模块边界：
   - `command-types.ts`
   - `command-registry.ts`
   - `keymap.ts`
   - `command-context.ts`
   - `use-desktop-commands.ts`
2. 定义命令对象模型：
   - 命令元信息
   - 适用作用域
   - 默认快捷键
   - `when` 条件
   - `run` 执行器
3. 建立统一命令注册表，避免页面内各自声明快捷键。
4. 建立键位解析与匹配工具，统一 `Meta/Ctrl/Shift/Alt` 解析逻辑。
5. 建立全局键盘分发入口，首版接入：
   - `soul-desktop/src/App.vue`
   - 或 `soul-desktop/src/desktop/components/DesktopLayout.vue`
6. 建立命令上下文注入层，至少能提供：
   - 当前路由
   - 当前工作区 ID
   - 当前页面范围
   - 是否处于文本输入控件
7. 预留最小 Electron bridge 扩展位，但只在窗口级动作需要时接入：
   - `soul-desktop/electron/main.mjs`
   - `soul-desktop/electron/preload.mjs`

### 4.3 文件边界

优先修改：

1. `soul-desktop/src/App.vue`
2. `soul-desktop/src/router/index.ts`
3. `soul-desktop/src/desktop/components/DesktopLayout.vue`
4. `soul-desktop/src/desktop/commands/**`

首版不改：

1. 后端 API
2. 快捷键设置编辑能力
3. 文件内容搜索

### 4.4 交付标准

1. 命令层存在统一注册入口。
2. 全局键盘事件不会直接散落在多个页面组件里。
3. 后续 `B2 / B3` 的动作只需要注册命令并挂接上下文，不需要再搭基础设施。

## 5. B2：第一批全局命令与快捷键

### 5.1 目标

让桌面端具备可见、可记忆、可复用的全局效率入口。

### 5.2 首批动作清单

1. 打开设置：`Cmd/Ctrl+,`
2. 打开命令面板：`Cmd/Ctrl+Shift+P`
3. 打开命令面板兼容入口：`Cmd/Ctrl+K`
4. 快速打开：`Cmd/Ctrl+P`
5. 新建工作区：`Cmd/Ctrl+Shift+N`
6. 侧边栏显隐：`Cmd/Ctrl+B`
7. 搜索入口：`Cmd/Ctrl+Shift+F`
8. 帮助 / 快捷键说明入口：待分配到帮助命令，无需首版单独系统级热键

### 5.3 工作清单

1. 新增命令面板 UI 壳层，建议文件：
   - `soul-desktop/src/desktop/components/DesktopCommandPalette.vue`
2. 新增快速打开 UI 壳层，首版只覆盖：
   - 页面跳转
   - 最近工作区
   - 已打开的工作区
3. 新增只读快捷键帮助入口，首版可放在：
   - 设置页
   - 命令面板帮助分组
4. 将首批全局动作接入命令注册表。
5. 把设置、首页、工作区列表、技能页的高频入口改成可复用命令调用，而不是各自直接 `router.push(...)`。
6. 如涉及窗口层动作，再补 Electron bridge；否则保持 renderer 内闭环。

### 5.4 文件边界

优先修改：

1. `soul-desktop/src/desktop/views/DesktopHomeView.vue`
2. `soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`
3. `soul-desktop/src/desktop/views/DesktopSettingsView.vue`
4. `soul-desktop/src/desktop/components/DesktopSidebar.vue`
5. `soul-desktop/src/desktop/commands/**`
6. `soul-desktop/electron/main.mjs`
7. `soul-desktop/electron/preload.mjs`

### 5.5 交付标准

1. 首批全局动作可以通过命令面板调用。
2. 至少 6 个全局动作可用预设快捷键触发。
3. 快捷键说明存在稳定入口。

## 6. B3：工作区效率增强

### 6.1 目标

把工作区从“可完成操作”推进到“适合高频操作”。

### 6.2 首批工作区动作

1. 聚焦文件树
2. 聚焦输入区
3. 发送消息
4. 新建文件
5. 新建目录
6. 重命名
7. 删除
8. 刷新
9. 切换主面板

### 6.3 工作清单

1. 把工作区高频动作从局部点击逻辑收口到命令层：
   - `DesktopWorkspaceView.vue`
   - `DesktopWorkspaceFilesView.vue`
   - `DesktopWorkspaceRuntimeView.vue`
   - `DesktopRemoteAssistantPanel.vue`
   - `DesktopRemoteFileTree.vue`
2. 建立工作区作用域命令上下文，至少包含：
   - 当前工作区 ID
   - 当前活动面板
   - 当前选中文件或会话
3. 增强首页与工作区列表的最近入口：
   - 最近工作区
   - 最近会话
   - 快速创建工作区入口
4. 增强技能页效率入口：
   - 搜索
   - 筛选
   - 状态提示
   - 批量动作入口预留

### 6.4 文件边界

优先修改：

1. `soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
2. `soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue`
3. `soul-desktop/src/desktop/views/DesktopWorkspaceRuntimeView.vue`
4. `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`
5. `soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue`
6. `soul-desktop/src/desktop/views/DesktopHomeView.vue`
7. `soul-desktop/src/desktop/views/DesktopWorkspacesView.vue`
8. `soul-desktop/src/desktop/views/DesktopSkillsView.vue`

### 6.5 交付标准

1. 至少 6 个工作区高频动作支持命令或快捷键。
2. 最近工作区 / 最近会话 / 技能筛选至少一条链路明显更快。
3. 工作区页不会因为快捷键接入而破坏现有输入、重命名和会话交互。

## 7. 验证与回归

### 7.1 必做验证

1. `npm run build`
2. 快捷键基础冒烟：
   - 命令面板
   - 快速打开
   - 设置
   - 新建工作区
   - 工作区输入区聚焦
   - 发送消息
3. 文本输入场景冲突验证：
   - 输入框内 `Ctrl/Cmd+P`
   - 输入框内 `Ctrl/Cmd+Shift+P`
   - 输入框内发送快捷键

### 7.2 主要风险

1. 局部组件已经存在键盘事件，若优先级没处理好，会和全局分发冲突。
2. 命令面板、快速打开和帮助入口若走三套状态管理，后续维护会失控。
3. 工作区动作若直接绑 DOM，不先抽上下文，会导致路由切换后行为不稳定。

## 8. 下一步建议

下一步直接进入 `B1` 实现，不再继续泛化讨论。首个编码目标建议是：

1. 建 `src/desktop/commands/` 目录与命令对象模型。
2. 在 `App.vue` 或 `DesktopLayout.vue` 接入全局键盘分发。
3. 先注册一条最简单的全局命令，例如“打开设置”，作为命令层打通验证。
