---
id: desktop-016
title: Soul Desktop File Selection Quote To Chat Design V1
type: design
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
  - docs/plans/desktop/desktop-012-remote-workspace-top-nav-and-session-tree-plan-v1.md
  - soul-desktop/src/desktop/components/DesktopCodeEditor.vue
  - soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue
  - soul-desktop/src/desktop/components/DesktopPreviewPane.vue
  - soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# Soul Desktop 文件选区引用到对话设计 V1

## 1. 背景

当前 Desktop 已经有两条接近但未打通的能力：

1. 文件页已经支持在编辑器中选中文本、保存、跳转和 Markdown 链接处理。
2. 工作区对话面板已经支持把聊天消息“引用插入”到输入框。

但这两条链路还没有合并成“从文件页把选区快速注入对话”的闭环，导致用户只能：

1. 手动复制。
2. 切到聊天框。
3. 自己补文件来源和上下文说明。

这在远程工作区的研究、代码解释、文档问答场景里成本偏高。

## 2. 目标

### 2.1 阶段目标

在工作区文件页提供一个统一动作：

1. 文本类文件选中内容后，可通过右键菜单直接“引用到对话”。
2. 对话输入框自动插入带来源信息的引用块。
3. 焦点自动切到当前工作区聊天输入框，用户可以直接发送。

### 2.2 体验目标

目标体验固定为：

1. 在文件编辑区选中文本。
2. 右键。
3. 选择“引用选中内容到对话”。
4. 对话输入框自动出现结构化引用文本。

## 3. 范围

### 3.1 第一阶段支持

第一阶段只做 **文本类文件编辑器**：

1. `markdown`
2. `text`
3. `json`
4. `csv`
5. 各类代码文件：`js/ts/tsx/jsx/python/go/rust/java/css/html/xml/yaml/sql/sh/toml/ini`

这些文件都走 `DesktopCodeEditor.vue`，选区、行号、文件路径都可稳定获取。

### 3.2 第一阶段不做

以下类型不做“精确选区引用”：

1. ONLYOFFICE 内嵌 `doc/docx/xls/xlsx/csv`
2. 图片、音视频、PDF
3. 二进制文件

这些文件后续只考虑“引用当前文件”降级方案，不在本轮打通。

### 3.3 第二阶段补充

在第一阶段文本选区闭环完成后，补充两个兜底入口：

1. 文件树右键 `引用到对话`
2. 文件预览头部 `引用到对话`

这两个入口统一走“文件级引用”：

1. 不要求有选区
2. 对 `doc/docx/xls/xlsx/csv/pdf/image/binary` 等非纯文本预览同样可用
3. 插入格式退化为 `请参考文件 \`path\``

## 4. 非目标

1. 不在本轮实现 doc/excel 的原生选区提取。
2. 不新增富文本聊天输入模型。
3. 不把文件引用存成新的数据库消息类型。
4. 不改远程消息协议。

## 5. 现有基础

### 5.1 文件侧

1. `DesktopCodeEditor.vue` 已持有 CM6 `EditorView`。
2. 可稳定读取当前选区与文件路径。
3. `DesktopPreviewPane.vue` / `DesktopRemotePreviewPane.vue` 已作为文件壳层组件存在。

### 5.2 聊天侧

1. `DesktopRemoteAssistantPanel.vue` 已有 composer 状态和插入引用逻辑。
2. `handleQuoteMessage()` 已验证“插入文本 + 聚焦输入框”链路可用。

### 5.3 工作区壳层

1. `DesktopWorkspaceWorkbenchView.vue` 已同时拥有文件区和对话区引用。
2. 可以作为文件页与聊天框之间的协调层。

## 6. 设计原则

1. 文件页负责“提供引用上下文”，不直接耦合聊天输入框实现细节。
2. 对话面板负责“格式化并插入 composer”。
3. 工作区壳层负责“转发引用请求”。
4. 第一阶段先做文本类文件的稳定闭环，不提前兼容所有文件类型。

## 7. 数据模型

建议新增一个工作区级引用请求对象：

```ts
type WorkspaceFileQuoteRequest = {
  workspaceId: string
  filePath: string
  fileKind: string
  selectionText: string
  lineStart: number | null
  lineEnd: number | null
  language: string | null
}
```

说明：

1. `workspaceId` 用于防止跨工作区误注入。
2. `filePath` 作为引用来源。
3. `selectionText` 为实际插入内容。
4. `lineStart/lineEnd` 用于给模型一个更准确的来源范围。
5. `language` 用于决定 Markdown 代码块的 fence info string。

## 8. 交互设计

### 8.1 右键入口

在文本编辑器内新增右键菜单项：

1. `引用选中内容到对话`

显示规则：

1. 仅当当前文件是文本类文件。
2. 且当前选区非空。

### 8.2 插入结果

插入到 composer 的格式统一为：

```md
引用文件 `docs/desktop/mainline.md` 第 12-18 行：

```md
选中的内容
```
```

如果没有稳定行号，则退化为：

```md
引用文件 `docs/desktop/mainline.md`：

```md
选中的内容
```
```

如果是文件级引用兜底，则进一步退化为：

```md
请参考文件 `docs/desktop/mainline.md`
```

### 8.3 交互反馈

执行成功后：

1. 自动聚焦聊天输入框。
2. 保持文件面板当前选中内容不丢失。
3. 弹一条轻量成功提示，例如“已插入文件引用”。

## 9. 组件职责

### 9.1 `DesktopCodeEditor.vue`

新增职责：

1. 读取当前选区文本。
2. 读取当前选区的起止行号。
3. 在 `contextmenu` 中暴露“引用选中内容到对话”。
4. 向父层发出 `quote-selection` 事件。

### 9.2 `DesktopPreviewPane.vue` / `DesktopRemotePreviewPane.vue`

新增职责：

1. 接收编辑器的 `quote-selection` 事件。
2. 结合当前文件路径、文件类型组装成 `WorkspaceFileQuoteRequest`。
3. 向工作区壳层继续透传。
4. 在无选区或非文本文件场景下，支持“引用当前文件”。

### 9.3 `DesktopWorkspaceWorkbenchView.vue`

新增职责：

1. 接收文件区发来的引用请求。
2. 将请求转给当前聊天面板。
3. 如聊天面板当前隐藏，则在已有工作区模式内切回协作视图并聚焦输入框。
4. 监听来自文件页路由的跨页引用请求。

### 9.4 `DesktopRemoteAssistantPanel.vue`

新增职责：

1. 暴露 `insertWorkspaceQuote(request)`。
2. 负责把请求格式化成最终 composer 文本。
3. 负责 `focusComposer()`。

## 10. 技术方案

### 10.1 事件流

```mermaid
flowchart LR
  A["DesktopCodeEditor 选区右键"] --> B["PreviewPane 组装文件引用请求"]
  B --> C["Workbench 转发"]
  C --> D["RemoteAssistantPanel.insertWorkspaceQuote"]
  D --> E["Composer 插入引用并聚焦"]
```

### 10.2 不采用的方案

不采用以下方案：

1. 直接在编辑器组件内操作聊天框 DOM
2. 通过全局剪贴板中转
3. 通过后端接口临时保存选区

原因：

1. 耦合重。
2. 易破坏工作区边界。
3. 不必要。

## 11. 格式化策略

### 11.1 语言映射

文本引用的 fenced block info string 优先使用：

1. `markdown` -> `md`
2. `text` -> 空
3. 代码文件 -> 对应语言扩展名
4. 未知类型 -> 空

### 11.2 内容截断

第一阶段不自动裁剪选区内容。

但实现中预留后续限制点：

1. 当选区过长时可在未来增加提示。
2. 当前仍以用户真实选区为准。

## 12. 风险

1. CM6 右键菜单与浏览器默认选择行为可能冲突，需要优先保证选区不丢失。
2. 预览壳层与工作区壳层之间的事件传递不能破坏现有保存、打开链接、文件切换逻辑。
3. 如果协作面板当前不可用，需要优雅降级并提示用户。

## 13. 验收口径

1. 在 Markdown/代码/Text 文件中选中一段文本，右键能看到“引用选中内容到对话”。
2. 点击后，当前工作区聊天输入框会插入带文件路径和行号的引用文本。
3. 外部链接点击、保存、编辑等现有行为不回归。
4. 无选区时不出现该菜单项。
5. ONLYOFFICE、图片、PDF 不误显示该菜单项。
