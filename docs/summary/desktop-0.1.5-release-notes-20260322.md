---
id: desktop-release-0.1.5
title: Soul Desktop 0.1.5 Release Notes
type: summary
status: draft
track: desktop
owner: codex
created: 2026-03-22
updated: 2026-03-22
related_docs:
  - soul-desktop/package.json
  - docs/desktop/README.md
  - docs/plans/desktop/desktop-012-remote-workspace-top-nav-and-session-tree-plan-v1.md
  - docs/plans/desktop/desktop-013-markdown-single-scroll-preview-plan-v1.md
  - docs/plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md
  - docs/plans/desktop/desktop-015-markdown-live-preview-design-v1.md
  - docs/plans/desktop/desktop-016-file-selection-quote-to-chat-design-v1.md
module: release-and-packaging
mainline_stage: delivery
source_tasks: []
---

# Soul Desktop 0.1.5 版本更新记录

## 版本范围

1. 本记录覆盖 `0.1.4` 到当前 `0.1.5` 的 Soul Desktop 功能开发、体验优化与缺陷修复。
2. 版本边界以 `soul-desktop/package.json` 中 `0.1.4 -> 0.1.5` 为准，整理的是本轮 Desktop 实际交付结果，而不是中间试错过程。

## 工作区与导航重构

1. 全局左侧导航改为并入标题栏的顶部横向导航，释放主工作区横向空间。
2. 远程工作区改成 Codex 风格的“工作区 + 会话”树形左栏，支持工作区切换、会话切换、折叠与隐藏。
3. “工作区”入口默认直达最近一次远程工作区，不再先落到集合面板。
4. 工作区标题栏增加面向当前实例的快捷入口，统一收口到当前工作区上下文。
5. 对话、协作、文件三种模式的切换逻辑重新收口，不再互相污染侧边栏状态。
6. 协作模式和文件模式下的侧边栏显隐行为做了自动化整理，避免进入错误的布局状态。

## 远程对话与聊天体验

1. 远程对话输入框改为更稳定的多行输入交互，支持自动增高与停止生成。
2. `/` 命令补全支持回车或点击直接发送，减少重复确认。
3. 模型下拉切换与 `/model` 指令链路统一，避免 UI 状态和远程会话模型不一致。
4. 当前会话模型、消息与会话列表缓存做了收口，减少不必要重拉。
5. 引用消息、附件、运行摘要等聊天区域信息做了更清晰的插入与展示。
6. 聊天输入框双滚动条问题已修复，只保留单一可滚动层。

## 文件区与编辑体验

1. 文件模式的编辑器预览栏整体移除，改成更聚焦的单栏文件编辑/查看。
2. Markdown 文件编辑方案切换为 BlockSuite，其他文本类文件继续使用 CodeMirror 6。
3. Markdown 文件保留原始 `.md` 存储与保存链路，同时获得更成熟的富文本编辑体验。
4. 文件区支持“引用选中内容到对话”和“引用当前文件到对话”，并统一进入当前工作区聊天输入框。
5. 文件引用在聊天框中改成压缩展示，区分选区引用与文件级引用，不再把全文直接塞进输入框。
6. 文件切换时会自动保存当前编辑文件，避免切文件丢内容。
7. 文件区刷新语义改为“刷新当前 workspace 文件区”，不再误触发工作区级刷新。
8. 文件页右上角操作区做了图标化与分组整理，按钮顺序按当前文件动作与文件区动作重新收口。

## Markdown 编辑器与渲染优化

1. Markdown 编辑器底座迁移到 CodeMirror 6，并围绕 live preview 做了大量结构整理。
2. 当前行进入编辑模式时，保留对应标题/列表/引用等结构高度，不再塌回普通正文高度。
3. Markdown 关键样式从脆弱的 Vue `scoped + :deep` 命中链路逐步下沉到 CodeMirror theme，解决了“样式改了但界面没变化”的根因。
4. 标题、段落、列表、任务列表、引用、callout、代码块、表格、分隔线、行内代码、链接、高亮、删除线、引用式链接、自动链接、图片语法、frontmatter 等都做了 live preview 支持或视觉收口。
5. Markdown 编辑区滚动链路重新梳理，修复了滚动条消失、方向键失效和高度链条错误的问题。
6. Markdown 文件宽度、标题层级、表格对齐、代码块质感、列表节奏、引用层级等做了多轮修正。
7. 最终为追平现有 Web 方案，Markdown 文件编辑切换到了 BlockSuite 路线。

## ONLYOFFICE 与 Office 文件支持

1. Desktop 接入了 ONLYOFFICE 在线编辑链路，支持 Word、Excel、CSV 等文档类型。
2. 修复了 `desktop:cloud:get-office-config` 缺失导致的 Word 打开报错。
3. 修复了 ONLYOFFICE “看起来 online 但空白”的初始化时序问题。
4. 后端为在线文档生成更稳定的 `document.key`，减少重复冷启动，提升再次打开速度。
5. CSV 打开时改为在 `onAppReady` 阶段认定可用，避免卡在 CSV 选项弹窗后超时报错。
6. 远程 Office 文档补了强制保存和 stale save 处理，降低远程切文件和重复保存导致的异常。

## Runtime、Cron 与实例运维

1. Runtime 页面做了密度重构，移除冗余实例状态字段，合并环境与受控安装信息。
2. 环境能力与安装动作收成统一卡片，不再维持“能力概览 + 安装任务”双模块分裂结构。
3. 设置页中的环境配置入口移除，统一迁入当前工作区 Runtime。
4. Runtime 数据改成首次进入拉取、后续使用缓存，只有主动刷新才重新拉取。
5. Cron 页改为围绕当前工作区实例工作，减少重复实例选择与无关筛选。
6. 技能与 Runtime / 环境配置链路重新接回当前工作区上下文。

## 工作区树、文件树与首页优化

1. 工作区左树样式整体向更扁平的结构收口，减少无意义的边框和层叠。
2. 工作区树支持缓存、显式刷新、共享展开状态与折叠/展开一致性。
3. 会话项交互改成更轻的 hover/删除/双击重命名模式。
4. 文件树和工作区树的 tooltip 改为“仅文本截断时显示”。
5. 文件树 tooltip 不再显示多余的 `workspace/` 根路径，只显示当前节点名。
6. 首页移除了多余的“打开远程工作区”“最近一次”卡片和“进入工作区”按钮，入口更聚焦。
7. 最近远程工作区里的“重启”按钮改成只在异常状态显示。

## HTML 预览、链接与文件交互

1. 远程 HTML 预览链路补齐，支持页面模式与源码模式切换。
2. Markdown 编辑区里的链接支持点击/修饰键跳转，并可在当前文件区打开相对链接。
3. 引用到对话、文件跳转、路径解析等能力在本地和远程文件场景统一收口。

## UI 细节与界面一致性

1. 统一了 Desktop 正文字体栈，中英文正文回退逻辑更稳定。
2. `soul-desktop` 图标系统切换到 Lucide，并保留原有 `DesktopIcon` 名称接口。
3. 顶部导航、标题栏按钮、工作区树、文件页图标与 tooltip 行为做了多轮细化。
4. 图标按钮的 tooltip 保留，纯文本 tooltip 则统一成“只在截断时显示”。

## 开发链路、打包与文档

1. Windows 本地 `desktop dev` 启动链路做了多轮修正，支持更稳定的重启与调试。
2. 完成 `0.1.5` 无签名 Windows 包打包验证。
3. `docs/desktop/` 文档总线建立完成，Desktop 正式文档可从统一入口检索。
4. Desktop 规划、总结、测试记录补齐到 `desktop-012` 之后的多个专题。

## 重点缺陷修复摘要

1. 修复模型下拉与 `/model` 列表不一致、错误生成 `step-3.5-flash/step-3.5-flash` 的问题。
2. 修复 Markdown 预览/编辑链路中的多次滚动同步、样式失效、宽高异常、保存失效问题。
3. 修复文件切换不保存、引用当前文件到对话无效、引用内容展示过重等问题。
4. 修复聊天输入框双滚动条、slash 命令需要多次确认、链接无法跳转等问题。
5. 修复 ONLYOFFICE 配置获取、Word 空白、CSV 转圈超时、远程保存异常等问题。
6. 修复工作区模式切换导致侧边栏状态错乱、文件模式误弹对话/文件树等问题。
7. 修复 tooltip 过度显示、文件树路径显示不正确、首页重启按钮展示条件过宽等问题。

## 验证与构建

1. `soul-desktop` 多轮通过 `vue-tsc --noEmit`。
2. Markdown 编辑器、文件引用、工作区树、预览、ONLYOFFICE、布局与更新管理等静态测试已补齐并多次通过。
3. `soul-desktop` 当前 `npm run build` 已通过，产物可用于 `0.1.5` 打包。

