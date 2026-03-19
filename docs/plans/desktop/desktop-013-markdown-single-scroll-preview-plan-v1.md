---
id: desktop-013
title: Soul Desktop Markdown Single Scroll Preview Plan V1
type: plan
status: in-progress
track: desktop
owner: codex
created: 2026-03-19
updated: 2026-03-19
related_docs:
  - docs/desktop/README.md
  - docs/desktop/mainline.md
  - docs/desktop/work-items.md
  - docs/desktop/modules/workbench-and-workspace.md
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# Soul Desktop Markdown 单滚动条预览方案 V1

## 背景

当前文件模块中的 Markdown 采用左右双栏：

1. 左侧为编辑器。
2. 右侧为 Markdown 预览。
3. 两边各自维护滚动条。

这会带来两个问题：

1. 视觉上同时出现两根纵向滚动条，界面噪音偏高。
2. 即使用户手动把两边滚到相近位置，Markdown 标题、列表、引用、代码块和表格会改变排版高度，导致编辑区与预览区很快失去对应关系。

## 目标

在不取消 Markdown 双栏预览的前提下，收敛成“单主滚动源”：

1. 编辑区保留可见滚动条。
2. 预览区不再显示滚动条。
3. 预览内容仍能跟随编辑区滚动，且对齐方式明显优于简单百分比同步。
4. 本地文件预览和远程文件预览共用同一套同步策略。

## 非目标

1. 不重做文本、JSON、CSV 的预览交互。
2. 不把 Markdown 改成单栏模式。
3. 不实现逐字符级别的精准映射。
4. 不引入新的编辑器库或 Markdown 渲染库。

## 交互方案

### 1. 单可见滚动条

1. Markdown 双栏中，只有左侧编辑器保留滚动条。
2. 右侧预览区继续维护内部 `scrollTop`，但隐藏滚动条。
3. 用户在右侧预览区滚轮滚动时，不让预览区独立滚动，而是把滚动输入转发到左侧编辑器，再由编辑器驱动预览同步。

### 2. 编辑区作为唯一主滚动源

1. 编辑器滚动时，读取当前顶部可视区域所处的源码行号。
2. 根据源码行号找到预览区对应的 Markdown 块。
3. 将预览区滚动到对应块附近，并在块内部做细粒度插值。

### 3. 同步粒度

不采用简单的“整体滚动百分比同步”，而采用“块级锚点 + 块内插值”：

1. 将 Markdown 顶层块作为同步锚点。
2. 每个块记录 `startLine` 和 `endLine`。
3. 预览渲染时，为每个块输出 `data-source-line-start`、`data-source-line-end` 和稳定的 `data-block-id`。
4. 当编辑器滚到某一行时，优先定位包含该行的块，再按该行在块内的相对位置估算预览区偏移。

## 数据与渲染设计

### 1. Markdown 渲染结果

Markdown 渲染不再只返回 HTML 字符串，而是返回：

1. `html`
2. `blocks`

其中 `blocks` 至少包含：

1. `id`
2. `startLine`
3. `endLine`

渲染器仍然使用现有 `marked + highlight.js`，只是在渲染顶层 token 时额外包一层 block 容器。

### 2. 行号来源

1. 通过 `marked` 的顶层 token 顺序遍历 Markdown 原文。
2. 基于 token 的 `raw` 内容累计换行数，得到每个块覆盖的源码行范围。
3. 空白 token 只推进行号，不输出 block 容器。

### 3. 编辑器同步输入

从 CodeMirror 读取：

1. 当前滚动 `top`
2. 当前可视区高度
3. 顶部可视行号
4. 当前行顶部像素位置

这些信息用于把“编辑区像素滚动”转换成“源码块位置 + 块内进度”。

## 组件改造

### 1. `DesktopCodeEditor.vue`

补充两个能力：

1. 透传 CodeMirror `ready` 事件，暴露编辑器实例。
2. 透传 CodeMirror `scroll` 事件，供外层接同步逻辑。

不改现有编辑、保存、语法高亮逻辑。

### 2. `markdown-preview.ts`

新增渲染出口：

1. `renderMarkdownPreviewWithBlocks(content)`

保留原有 `renderMarkdownPreview(content)` 作为兼容入口，供不需要同步元数据的场景继续使用。

### 3. 预览同步逻辑

新增一个共用同步模块，负责：

1. 绑定编辑器实例。
2. 读取 Markdown block 元数据。
3. 根据编辑器滚动位置计算预览滚动位置。
4. 接管预览区滚轮，将滚动输入回灌给编辑器。
5. 在内容变化、窗口 resize、tab 切换后重新对齐。

### 4. 本地与远程预览面板

以下两个组件统一接入该同步逻辑：

1. `DesktopPreviewPane.vue`
2. `DesktopRemotePreviewPane.vue`

Markdown 场景下：

1. 编辑器成为主滚动源。
2. 预览区隐藏滚动条。
3. 预览区不再允许独立滚动失同步。

非 Markdown 场景保持原样。

## 同步算法

### 1. 编辑器滚动到预览区

步骤如下：

1. 读取编辑器顶部可视行 `topLine`。
2. 在 block 列表中找到包含 `topLine` 的块。
3. 计算 `topLine` 在该块内的相对进度。
4. 获取预览区中该块对应 DOM 节点。
5. 将预览区滚到 `块顶部 + 相对进度 * 块高度`。

### 2. 预览区滚轮输入处理

步骤如下：

1. 拦截预览区 `wheel`。
2. 阻止预览区自身滚动。
3. 将 `deltaY` 加到编辑器滚动位置。
4. 由编辑器滚动事件触发同步。

### 3. 重渲染后对齐

在以下场景触发一次强制对齐：

1. Markdown 内容变化。
2. 当前 tab 切换。
3. 预览 DOM 重建。
4. 面板尺寸变化。

## UI 约束

1. 不增加新的可见分隔线。
2. 不增加新的状态条。
3. 不增加新的工具按钮。
4. 预览区仍保留点击链接、复制文本等行为。
5. 只在 Markdown 双栏场景下改变滚动交互。

## 风险

1. 顶层 block 映射无法做到逐行完全一致，但会明显优于简单百分比同步。
2. 复杂嵌套列表和超长代码块仍可能存在轻微偏差。
3. 预览区拦截滚轮后，需要确保不会影响链接点击和文本选择。

## 实施顺序

1. 先补文档并接入 Desktop docs hub。
2. 扩展 Markdown 渲染器，输出 block 元数据。
3. 扩展 `DesktopCodeEditor`，提供 `ready/scroll` 事件。
4. 实现共用的 Markdown 单滚动条同步模块。
5. 接入本地与远程预览面板。
6. 调整预览区样式，隐藏滚动条并收口交互。

## 验收口径

1. Markdown 双栏场景中，只有编辑区显示纵向滚动条。
2. 预览区不显示滚动条，但会随编辑区滚动更新。
3. 在预览区滚轮滚动时，整体仍然跟随编辑区滚动，不会出现独立滚动失同步。
4. 标题、列表、代码块较多的 Markdown 文件中，编辑区与预览区的对应关系明显优于简单百分比同步。
5. 本地文件预览和远程文件预览行为一致。
