---
id: desktop-release-0.1.6
title: Soul Desktop 0.1.6 Release Notes
type: summary
status: draft
track: desktop
owner: codex
created: 2026-03-27
updated: 2026-03-27
related_docs:
  - soul-desktop/package.json
  - docs/summary/desktop-0.1.5-release-notes-20260322.md
  - docs/plans/desktop/desktop-019-remote-file-concurrency-protection-design-v1.md
  - docs/plans/desktop/desktop-020-file-tree-drag-move-refactor-design-v1.md
  - docs/plans/desktop/desktop-021-remote-workspace-cache-unified-design-v1.md
  - docs/plans/desktop/desktop-022-openclaw-browser-control-mvp-design-v1.md
  - docs/desktop/embedded-browser-quote-design-20260324.md
module: release-and-packaging
mainline_stage: delivery
source_tasks: []
---

# Soul Desktop 0.1.6 版本更新记录

## 版本范围

1. 本记录覆盖 `0.1.5` 到当前 `0.1.6` 的 Desktop 当前态补强。
2. 重点不是大范围 UI 重做，而是把浏览器、远程文件安全、拖拽移动、缓存和流式链路补成更可靠的工作台底座。

## 浏览器控制与页面引用

1. Desktop 现有内嵌浏览器从“手动打开页面”升级到“对话可提议打开页面”的 MVP，建立了 `Chat -> Browser` 的正式动作链路。
2. 远程对话默认会上报 Desktop 侧浏览器能力，允许 OpenClaw 以结构化动作请求当前工作区打开指定 URL。
3. 文件区和协作区的浏览器面板支持页面引用、链接引用、页面摘要引用和页面结构引用。
4. 页面结构引用会把结构化快照落到远程工作区 `.soul/browser/*.json`，再把该文件路径带入当前对话。
5. 浏览器“带入当前页面继续分析”和“引用到对话”已统一接到当前工作区聊天输入框，而不是走独立旁路。

## 远程文件并发写保护

1. 远程文本文件读写链路补入版本令牌与冲突检测，不再默认静默覆盖远端最新内容。
2. 预览区保存文本文件时会提交基线版本，并在发生冲突时阻止自动保存。
3. 冲突态提供“重新加载远端”“覆盖保存”“另存副本”三类显式动作。
4. 这条能力同时覆盖显式保存和切文件前的静默保存，为后续多人或多 AI 协作打底。

## 文件树拖拽移动与状态同步

1. 远程文件树拖拽移动改成统一 move pipeline，不再由树组件内部直接执行最终 rename/move。
2. 文件页与协作页会统一处理目标冲突检查、当前选择同步、打开标签同步和预览区路径同步。
3. 目录拖入、根目录拖入、拖拽高亮和自动滚动都已接上，避免“看起来拖成功但状态没同步”的旧问题。

## 远程工作区 Local-First 缓存

1. 远程工作区树、会话树和文件树进一步收口到“本地优先渲染 + 远端静默校验 + 有变化再刷新”的模式。
2. 打开远程工作区时，会优先恢复本地缓存的工作区/会话/目录结构，再异步校验远端。
3. 文件树目录缓存和工作区会话镜像都已接上，减少切换时的空白闪断和重复重拉。

## 对话流与过程消息

1. 远程对话流式链路继续补强，支持 stream 预热、复用和显式停止。
2. `status / tool / reasoning` 这类过程事件已能进入当前对话的运行轨迹展示，而不再只依赖最终消息落盘。
3. 当前尚未补的是“过程消息是否持久化进会话历史、如何重放/筛选/导出”的产品化定义，这部分仍属于后续文档主题。

## 与 0.1.5 的关系

1. `0.1.5` 已经把工作区导航树、ONLYOFFICE、Markdown live preview、文件引用和 HTML 预览推进到可用形态。
2. `0.1.6` 主要承接这些能力的后半程，把浏览器动作、引用链、文件并发保护、拖拽移动和缓存策略补成更完整的当前态。

## 当前文档口径调整

1. `docs/desktop/mainline.md`、`docs/desktop/work-items.md`、模块页里的部分 `design-only / in-progress` 状态，已经不足以反映当前代码状态。
2. 从本记录开始，Desktop 文档入口层建议区分：
   - `delivered`：正式 requirement / plan / test / summary 链路基本闭环
   - `implemented`：代码与自动化验证已落地，但独立文档链路仍在补齐

## 对应实现参考

1. 浏览器能力与浏览器引用：`DesktopEmbeddedBrowserPane.vue`、`DesktopRemotePreviewPane.vue`、`DesktopWorkspaceWorkbenchView.vue`
2. 远程文件并发保护：`DesktopRemotePreviewPane.vue`、`cloud-manager.mjs`
3. 远程文件拖拽移动：`DesktopRemoteFileTree.vue`、`remote-file-move.mjs`
4. 远程工作区缓存：`DesktopRemoteWorkspaceTree.vue`、`DesktopRemoteFileTree.vue`
5. 流式解析与事件接线：`runtime-streams.mjs`、`DesktopRemoteAssistantPanel.vue`
