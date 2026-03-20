---
id: desktop-015
title: Soul Desktop Markdown Live Preview Design V1
type: design
status: in-progress
track: desktop
owner: codex
created: 2026-03-20
updated: 2026-03-20
related_docs:
  - docs/desktop/README.md
  - docs/desktop/mainline.md
  - docs/desktop/work-items.md
  - docs/desktop/modules/workbench-and-workspace.md
  - docs/plans/desktop/desktop-013-markdown-single-scroll-preview-plan-v1.md
  - soul-desktop/src/desktop/components/DesktopCodeEditor.vue
  - soul-desktop/src/desktop/editor/code-editor-controller.ts
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# Soul Desktop Markdown Live Preview 设计 V1

## 1. 背景

当前 Desktop 已经把 Markdown 编辑器迁到 CodeMirror 6，但编辑区仍然是纯源码模式：

1. 左侧只显示原始 Markdown 语法。
2. 右侧负责完整预览。
3. 用户无法获得 Obsidian 式的“当前行可编辑、离开后接近预览”的编辑体验。

与此同时，右侧预览已经承担了完整渲染职责，因此左侧并不需要真正变成 WYSIWYG，而应当演进为 **Obsidian-like Live Preview**：

1. 源码永远仍是 Markdown。
2. 只在视图层隐藏部分语法标记。
3. 光标进入当前行时恢复原始语法，保证可编辑性。

## 2. 参考结论

### 2.1 可以参考什么

可以参考：

1. Obsidian 的交互目标。
2. CodeMirror 6 的 `ViewPlugin / Decoration / Widget` 模式。
3. 开源的 CM6 混合预览实现思路。

### 2.2 不可直接挪用什么

不直接复制 Obsidian app 本体代码，原因：

1. Obsidian 应用本体不是开源实现资产。
2. 当前任务的目标是复刻交互范式，不是复用其专有代码。

## 3. 目标

### 3.1 阶段目标

在 Desktop Markdown 编辑区落一版 **Hybrid Live Preview**：

1. 当前行保持源码可编辑。
2. 非当前行按装饰层做轻量渲染。
3. Markdown 文件默认进入单栏编辑，不再依赖右侧预览栏。

### 3.2 体验目标

1. 标题在非当前行显示为更接近预览的层级样式。
2. `**粗体**`、`*斜体*`、`` `行内代码` `` 的外围标记在非当前行自动淡出或隐藏。
3. `[文本](url)` 在非当前行只强调文本，不再把整串 URL 暴露成主要视觉噪音。
4. 光标进入该行后，相关 Markdown 语法立即恢复。

## 4. 非目标

1. 本轮不实现真正的富文本编辑模型。
2. 不在第一阶段支持图片、callout、数学公式的完整 live widget。
4. 不重写 Markdown 存储格式。

## 5. 当前基础

当前已具备：

1. `DesktopCodeEditor.vue` 已迁到 CodeMirror 6。
2. `@codemirror/lang-markdown` 已接入。
3. 编辑器滚动控制已被抽到 `code-editor-controller.ts`。
4. Markdown 文件区已经切到单栏编辑模式。

缺口在于：

1. 没有单独的 Markdown live preview extension。
2. 没有按语法树做选择性装饰。
3. 没有“当前行 raw / 其他行 hybrid”的切换机制。

## 6. 总体方案

采用 **CM6 装饰层扩展**，而不是继续改右侧预览。

```mermaid
flowchart LR
  A["Markdown Doc"] --> B["CM6 Markdown Parser"]
  B --> C["Syntax Tree"]
  C --> D["Live Preview ViewPlugin"]
  D --> E["Decorations / Widgets"]
  E --> F["Editor Surface"]
```

核心原则：

1. 文本真相永远是 Markdown 源码。
2. 只有视图层发生变化。
3. 当前行永远优先保证编辑体验。

## 7. 组件设计

### 7.1 `markdown-live-preview.ts`

新增一个独立扩展模块，负责：

1. 扫描可视区内 Markdown 语法树节点。
2. 跳过当前选区所在行。
3. 为非当前行生成 `Decoration`。

第一阶段只处理这些节点：

1. `ATXHeading1..6`
2. `StrongEmphasis`
3. `Emphasis`
4. `InlineCode`
5. `Link`
6. `HeaderMark`
7. `EmphasisMark`
8. `CodeMark`
9. `LinkMark`
10. `URL`
11. `ListMark`
12. `QuoteMark`

### 7.2 `DesktopCodeEditor.vue`

新增一个独立 `Compartment` 挂 live preview extension：

1. 只有 `kind === markdown` 时启用。
2. 其他文件类型不受影响。
3. 仍保留原有语言模式、滚动事件和 controller 接口。

### 7.3 样式层

样式只作用于编辑区内的装饰类：

1. 标题字体、行高、权重增强。
2. 粗体、斜体、行内代码的内容保留。
3. 语法标记使用 `display:none` 或低视觉权重隐藏。
4. 列表符号和引用符号第一阶段先淡化，不完全消失。

## 8. 当前行策略

当前行策略固定为：

1. 光标所在行不做 live preview 隐藏。
2. 选区覆盖到的所有行都不做隐藏。
3. 只有完全不在当前选区中的节点才允许被装饰。

这样可以保证：

1. 光标进入即见源码。
2. 多行编辑时不会出现“选中了却看不见语法”的冲突。

## 9. 分阶段实施

### 9.1 Phase 1

先做轻量 Hybrid Preview：

1. 标题层级样式。
2. 粗体、斜体、行内代码内容样式。
3. 语法标记隐藏。
4. 链接的 URL 与括号隐藏，只保留链接文本视觉。

### 9.2 Phase 2

扩展结构型元素：

1. 任务列表 checkbox 视觉。
2. 列表层级缩进优化。
3. 引用块左侧视觉强化。

### 9.3 Phase 3

扩展块级结构：

1. fenced code block 的卡片化。
2. 表格 live widget。
3. callout。
4. 图片与 embed。

## 10. 风险

1. 过度隐藏语法会让行内光标定位显得突兀，因此第一阶段只对非当前行生效。
2. Markdown 语法树节点可能随扩展语法变化，第一阶段要先锁住基础 CommonMark 范围。
3. 复杂块如果过早 widget 化，会明显增加维护成本，因此推迟到 Phase 3。

## 11. 验收口径

1. Markdown 文件进入编辑区后，当前行仍显示完整源码。
2. 非当前行的标题、粗体、斜体、行内代码、链接明显更接近预览效果。
3. 切换光标时，当前行与非当前行的显示状态实时切换。
4. 非 Markdown 文件不受影响。
5. Markdown 文件不再依赖右侧预览栏也能获得预览式编辑体验。
