# Desktop Docs Hub

`docs/desktop/` 是 `Soul Desktop` 的统一检索入口。

这里不重复存放正文，正式生命周期文档仍保留在：

- `docs/requirements/desktop/`
- `docs/plans/desktop/`
- `docs/tests/desktop/`
- `docs/summary/`

## 从哪里开始

1. 如果你要看 Desktop 当前态，先看 [0.1.6 版本更新记录](../summary/desktop-0.1.6-release-notes-20260327.md) 和 [0.1.5 版本更新记录](../summary/desktop-0.1.5-release-notes-20260322.md)。
2. 如果你要理解 Desktop 整体演进，再看 [主线阅读](mainline.md)。
3. 如果你要快速定位某个主题，先看 [Work ID 注册表](work-items.md)。
4. 如果你已经知道功能域，直接从 [模块页](modules/foundation-and-baseline.md) 进入。
5. 如果你在找尚未 formalize 的后续主题，看 [Backlog](backlog.md)。

## 当前态优先阅读

- [Desktop 0.1.6 版本更新记录](../summary/desktop-0.1.6-release-notes-20260327.md)
- [Desktop 0.1.5 版本更新记录](../summary/desktop-0.1.5-release-notes-20260322.md)
- [Desktop 内嵌浏览器引用设计](embedded-browser-quote-design-20260324.md)

## 主线阅读

1. [基线与产品壳层](mainline.md#1-基线与产品壳层)
2. [工作台与工作区效率](mainline.md#2-工作台与工作区效率)
3. [OpenClaw 实例运维](mainline.md#3-openclaw-实例运维)
4. [Runtime / 对话 / Skills](mainline.md#4-runtime--对话--skills)
5. [主题与全局界面](mainline.md#5-主题与全局界面)
6. [登录与交付补齐](mainline.md#6-登录与交付补齐)

## 按模块查找

- [Foundation And Baseline](modules/foundation-and-baseline.md)
- [Auth And Login](modules/auth-and-login.md)
- [Runtime Chat And Skills](modules/runtime-chat-and-skills.md)
- [Workbench And Workspace](modules/workbench-and-workspace.md)
- [OpenClaw Instance Operations](modules/openclaw-instance-operations.md)
- [Theme And Shell](modules/theme-and-shell.md)
- [Release And Packaging](modules/release-and-packaging.md)

## 按 Work ID 查找

- [Desktop Work ID 注册表](work-items.md)
- 已闭环的正式链路：
  - [desktop-009](../requirements/desktop/desktop-009-dingtalk-desktop-login-requirement.md)
  - [desktop-010](../requirements/desktop/desktop-010-runtime-skills-center-requirement.md)
  - [desktop-011](../requirements/desktop/desktop-011-openclaw-cron-panel-requirement.md)
  - [desktop-013](../plans/desktop/desktop-013-markdown-single-scroll-preview-plan-v1.md)
- 已实现、但当前仍主要通过设计稿 + 版本说明索引的主题：
  - [desktop-008](../plans/desktop/desktop-008-workspace-switcher-keyboard-navigation-design-v1.md) / [0.1.5 release](../summary/desktop-0.1.5-release-notes-20260322.md)
  - [desktop-012](../plans/desktop/desktop-012-remote-workspace-top-nav-and-session-tree-plan-v1.md) / [summary](../summary/desktop-012-remote-workspace-chat-stop-mvp-summary-20260319.md) / [0.1.5 release](../summary/desktop-0.1.5-release-notes-20260322.md)
  - [desktop-014](../plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md) / [0.1.5 release](../summary/desktop-0.1.5-release-notes-20260322.md)
  - [desktop-015](../plans/desktop/desktop-015-markdown-live-preview-design-v1.md) / [0.1.5 release](../summary/desktop-0.1.5-release-notes-20260322.md)
  - [desktop-016](../plans/desktop/desktop-016-file-selection-quote-to-chat-design-v1.md) / [0.1.5 release](../summary/desktop-0.1.5-release-notes-20260322.md)
  - [desktop-017](../plans/desktop/desktop-017-remote-html-preview-server-design-v1.md) / [0.1.5 release](../summary/desktop-0.1.5-release-notes-20260322.md)
  - [desktop-018](../summary/desktop-018-blocksuite-collaboration-research-summary-20260322.md)
  - [desktop-019](../requirements/desktop/desktop-019-remote-file-concurrency-protection-requirement.md) / [design](../plans/desktop/desktop-019-remote-file-concurrency-protection-design-v1.md) / [0.1.6 release](../summary/desktop-0.1.6-release-notes-20260327.md)
  - [desktop-020](../plans/desktop/desktop-020-file-tree-drag-move-refactor-design-v1.md) / [0.1.6 release](../summary/desktop-0.1.6-release-notes-20260327.md)
  - [desktop-021](../plans/desktop/desktop-021-remote-workspace-cache-unified-design-v1.md) / [0.1.6 release](../summary/desktop-0.1.6-release-notes-20260327.md)
  - [desktop-022](../plans/desktop/desktop-022-openclaw-browser-control-mvp-design-v1.md) / [browser quote](embedded-browser-quote-design-20260324.md) / [0.1.6 release](../summary/desktop-0.1.6-release-notes-20260327.md)

## Backlog / 待 Formalize

- [T20260316-001 Backlog 收口](backlog.md)
- 当前 backlog 只保留范围尚未冻结，或虽已实现但尚未产品化收口到独立 `desktop-xxx` 的主题。
