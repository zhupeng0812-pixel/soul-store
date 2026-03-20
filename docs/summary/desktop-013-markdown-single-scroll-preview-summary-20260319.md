---
id: desktop-013
title: Soul Desktop Markdown Single Scroll Preview Summary
type: summary
status: draft
track: desktop
owner: codex
created: 2026-03-19
updated: 2026-03-19
related_docs:
  - docs/plans/desktop/desktop-013-markdown-single-scroll-preview-plan-v1.md
  - soul-desktop/src/desktop/components/DesktopPreviewPane.vue
  - soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue
  - soul-desktop/src/desktop/utils/markdown-preview.ts
  - soul-desktop/src/desktop/utils/markdown-preview-sync.ts
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks: []
---

# desktop-013 Markdown 单滚动条预览总结

## 本次增量

1. 文件模块中的 Markdown 双栏预览改成“编辑区为唯一主滚动源”的交互。
2. 预览区继续维护内部滚动位置，但不再显示自己的滚动条。
3. 预览区滚轮输入会转发给编辑器，再由编辑器统一驱动预览同步。
4. 同步方式改成参考 VS Code `Markdown Language Features` 的 `data-line/code-line` DOM 锚点插值。
5. 本地文件预览和远程文件预览共用同一套同步逻辑。

## 实现边界

1. 本轮只覆盖 Markdown 双栏场景。
2. 文本、JSON、CSV 等其他纯文本预览不改变滚动行为。
3. 不追求逐字符级别精准映射，而是按 `markdown-it token.map` 对应的块级 DOM 锚点做稳定同步。

## 代码落点

1. `DesktopCodeEditor.vue` 透传 CodeMirror `ready / scroll` 事件。
2. `markdown-preview.ts` 切到 `markdown-it + highlight.js + source-map plugin`，直接输出带 `data-line` 的 HTML。
3. `markdown-preview-sync.ts` 统一处理 `code-line[data-line]` 锚点扫描、编辑器滚动、预览定位、滚轮转发与 resize 后重对齐。
4. `DesktopPreviewPane.vue` 和 `DesktopRemotePreviewPane.vue` 都接入该同步能力。

## 用户体验变化

1. Markdown 编辑时只需要关注左侧编辑器滚动条，不再出现双滚动条竞争。
2. 即使 Markdown 中包含标题、列表、引用、代码块和表格，预览区与编辑区的对应关系也更稳定。
3. 在预览区直接滚轮滚动时，整体仍跟随编辑器滚动，不会再出现预览区独立跑偏。

## 已验证项

1. `cd /mnt/d/code/soul-store/soul-desktop && ./node_modules/.bin/vue-tsc --noEmit -p tsconfig.json --pretty false`
2. `git -C /mnt/d/code/soul-store diff --check -- docs/plans/desktop/desktop-013-markdown-single-scroll-preview-plan-v1.md docs/desktop/README.md docs/desktop/mainline.md docs/desktop/work-items.md docs/desktop/modules/workbench-and-workspace.md soul-desktop/src/assets/desktop-markdown.css soul-desktop/src/desktop/components/DesktopCodeEditor.vue soul-desktop/src/desktop/components/DesktopPreviewPane.vue soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue soul-desktop/src/desktop/utils/markdown-preview.ts soul-desktop/src/desktop/utils/markdown-preview-sync.ts`

## 当前遗留

1. 仍需对复杂 HTML block、图片加载后的重排和超长 Markdown 文档补一轮人工视觉 smoke。
2. 本轮先对齐到 VS Code `Markdown Language Features` 的主方案，不再沿用旧的顶层 block 估算实现。
