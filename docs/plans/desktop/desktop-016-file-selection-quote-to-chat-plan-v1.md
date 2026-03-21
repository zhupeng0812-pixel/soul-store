---
id: desktop-016
title: Soul Desktop File Selection Quote To Chat Plan V1
type: plan
status: in-progress
track: desktop
owner: codex
created: 2026-03-20
updated: 2026-03-21
related_docs:
  - docs/desktop/README.md
  - docs/desktop/mainline.md
  - docs/desktop/work-items.md
  - docs/desktop/modules/workbench-and-workspace.md
  - docs/plans/desktop/desktop-016-file-selection-quote-to-chat-design-v1.md
  - soul-desktop/src/desktop/components/DesktopCodeEditor.vue
  - soul-desktop/src/desktop/components/DesktopPreviewPane.vue
  - soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue
  - soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# Soul Desktop 文件选区引用到对话开发计划 V1

## 1. 目标

交付第一期闭环：

1. 文本类文件选区右键可引用到当前工作区对话。
2. 聊天输入框自动插入结构化引用文本。
3. Windows 本地 `desktop dev` 可完成交互验证。

## 2. 范围

本轮只做：

1. `DesktopCodeEditor.vue`
2. `DesktopPreviewPane.vue`
3. `DesktopRemotePreviewPane.vue`
4. `DesktopRemoteAssistantPanel.vue`
5. `DesktopWorkspaceWorkbenchView.vue`
6. 必要的共享类型/测试文件

本轮不做：

1. ONLYOFFICE 选区引用
2. 文件树右键引用
3. 本地聊天面板的同步适配

第二阶段追加：

1. 文件树右键 `引用到对话`
2. 文件预览头部 `引用当前文件到对话`
3. 文件页路由自动切回 `split` 并投递引用请求

## 3. 实施步骤

### Step 1. 定义引用请求模型

修改文件：

1. `soul-desktop/src/desktop/types.ts` 或工作区相关类型文件

产出：

1. 新增 `WorkspaceFileQuoteRequest`

验证：

1. `vue-tsc --noEmit`

### Step 2. 给 CM6 编辑器增加选区引用能力

修改文件：

1. `soul-desktop/src/desktop/components/DesktopCodeEditor.vue`

产出：

1. 新增获取当前选区文本/行号的方法
2. 新增右键菜单项 `引用选中内容到对话`
3. 新增 `quote-selection` 事件

验证：

1. 无选区时不显示菜单项
2. 有选区时显示菜单项

### Step 3. 预览壳层透传引用请求

修改文件：

1. `soul-desktop/src/desktop/components/DesktopPreviewPane.vue`
2. `soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`

产出：

1. 将编辑器事件封装为文件引用请求
2. 透传到工作区壳层

验证：

1. 文件路径、文件类型、选区文本可透传

### Step 4. 工作区壳层转发到聊天面板

修改文件：

1. `soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue`

产出：

1. 新增引用请求处理函数
2. 调用聊天面板公开方法

验证：

1. 文件页触发后，当前工作区聊天框接收到引用

### Step 5. 聊天面板插入结构化引用

修改文件：

1. `soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`

产出：

1. 新增 `insertWorkspaceQuote(request)`
2. 统一格式化为带路径和行号的 Markdown 引用块
3. 自动聚焦 composer

验证：

1. 插入文本格式稳定
2. 光标落在 composer 尾部

### Step 6. 测试与回归

修改文件：

1. `soul-desktop/tests/code-editor-cm6.test.mjs`
2. 必要时新增 `quote-to-chat` 逻辑测试

验证命令：

1. `./node_modules/.bin/vue-tsc --noEmit -p tsconfig.json --pretty false`
2. `node --test tests/code-editor-cm6.test.mjs tests/markdown-live-preview-logic.test.mjs`

人工回归：

1. Windows 本地 `desktop dev`
2. Markdown 文件选区右键引用
3. 代码文件选区右键引用
4. 无选区状态
5. 链接点击、保存、编辑不回归

### Step 7. 文件级引用兜底

修改文件：

1. `soul-desktop/src/desktop/components/DesktopFileTree.vue`
2. `soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue`
3. `soul-desktop/src/desktop/components/DesktopPreviewPane.vue`
4. `soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`
5. `soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue`
6. `soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue`
7. `soul-desktop/src/desktop/commands/command-events.ts`

产出：

1. 文件树右键引用当前文件
2. 文件预览头部引用当前文件
3. 文件页切到 `split` 后自动插入引用

验证：

1. `doc/xlsx/pdf/image` 至少可以做文件级引用
2. 文件页触发后能自动落到当前工作区聊天框

## 4. 风险控制

1. 右键菜单只在文本类文件和非空选区时启用，避免误触。
2. 引用插入只操作当前工作区聊天框，不跨工作区广播。
3. 如果聊天框实例不存在，直接提示失败，不静默吞掉。

## 5. 完成定义

满足以下条件视为完成：

1. 文本类文件选区右键引用闭环可用。
2. 结构化引用文本插入成功。
3. 自动聚焦聊天输入框。
4. 类型检查和静态测试通过。
5. Windows 本地 `desktop dev` 人工回归通过。
