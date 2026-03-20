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
4. 不更换编辑器库，但允许将 Markdown 渲染切到更适合源码映射的实现。

## 交互方案

### 1. 单可见滚动条

1. Markdown 双栏中，只有左侧编辑器保留滚动条。
2. 右侧预览区继续维护内部 `scrollTop`，但隐藏滚动条。
3. 用户在右侧预览区滚轮滚动时，不让预览区独立滚动，而是把滚动输入转发到左侧编辑器，再由编辑器驱动预览同步。

### 2. 编辑区作为唯一主滚动源

1. 编辑器滚动时，读取当前顶部可视区域所处的源码行号。
2. 预览区不再靠顶层 block 猜范围，而是直接根据渲染后的 `data-line` DOM 锚点定位。
3. 当源码行落在两个锚点之间时，按两者之间的真实页面距离插值。

### 3. 参考实现

本轮不再自定义“块级估算”协议，而是参考 VS Code 内置 `Markdown Language Features`：

1. 使用 `markdown-it` 生成带 `token.map` 的 token 流。
2. 为非 inline token 注入 `data-line`、`code-line` 和 `dir="auto"`。
3. 预览同步层直接查询这些 DOM 锚点，而不是维护额外的 block 元数据。

## 数据与渲染设计

### 1. Markdown 渲染结果

Markdown 渲染结果仍然只返回 `html`，但 HTML 本身会带行号锚点：

1. 所有可映射源码位置的块级元素带 `data-line`。
2. 同步使用的公共类名为 `code-line`。
3. `html_block` 需要额外插入 marker，避免 renderer 丢掉 attrs。
4. fenced code block 仍走默认 `markdown-it` renderer，只让 `highlight.js` 返回 code 内部 HTML，避免绕过 `data-line`。

### 2. 行号来源

1. 行号直接来自 `markdown-it token.map`。
2. 行号为 0-based，与编辑器顶部可视行保持同一坐标系。
3. 不再基于原文 `raw` 内容自己累计换行数。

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

渲染器切换到 `markdown-it + highlight.js + source-map plugin`。

保留 `renderMarkdownPreviewWithBlocks(content)` 兼容出口，但内部不再生成自定义 block 列表。

### 3. 预览同步逻辑

新增一个共用同步模块，负责：

1. 绑定编辑器实例。
2. 扫描并缓存预览区内的 `code-line[data-line]` DOM 锚点。
3. 根据编辑器滚动位置计算目标源码行，再映射到预览区真实 DOM 位置。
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

1. 读取编辑器顶部可视行 `topLine` 和行内进度。
2. 得到 0-based 浮点源码行号。
3. 在 `code-line[data-line]` 列表中找到前后两个锚点。
4. 读取这两个锚点在预览容器中的真实 DOM 位置。
5. 按源码行在两个锚点之间的比例，插值得到目标滚动位置。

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

1. `markdown-it` 默认不等同于原先 `marked` 的所有扩展行为，需要确认现有常见 Markdown 语法没有明显回退。
2. 复杂 HTML block、极长代码块和图片加载后的重排仍需人工 smoke。
3. 预览区拦截滚轮后，需要确保不会影响链接点击和文本选择。

## 实施顺序

1. 先补文档并接入 Desktop docs hub。
2. 扩展 Markdown 渲染器，输出 `data-line/code-line` 锚点。
3. 扩展 `DesktopCodeEditor`，提供 `ready/scroll` 事件。
4. 实现共用的 Markdown 单滚动条同步模块。
5. 接入本地与远程预览面板。
6. 调整预览区样式，隐藏滚动条并收口交互。

## 验收口径

1. Markdown 双栏场景中，只有编辑区显示纵向滚动条。
2. 预览区不显示滚动条，但会随编辑区滚动更新。
3. 在预览区滚轮滚动时，整体仍然跟随编辑区滚动，不会出现独立滚动失同步。
4. 标题、列表、代码块较多的 Markdown 文件中，编辑区与预览区的对应关系接近 VS Code `Markdown Language Features` 的滚动联动。
5. 本地文件预览和远程文件预览行为一致。
