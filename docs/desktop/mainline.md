# Desktop Mainline

本文按主线阶段串联 `Soul Desktop` 的正式文档。

## 1. 基线与产品壳层

| Work ID | 主题 | 当前状态 | 核心文档 |
| --- | --- | --- | --- |
| `desktop-001` | Desktop 1.0 基线、Sprint A-C、Alpha Summary | `baseline` | [Requirement](../requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md) / [Plan](../plans/desktop/desktop-001-soul-desktop-1-0-plan-v1.md) / [Summary](../summary/desktop-001-soul-desktop-alpha-baseline-summary-20260308.md) |
| `desktop-002` | 工作区文件音视频播放方案 | `plan-only` | [Plan](../plans/desktop/desktop-002-workspace-media-playback-plan-v1.md) |

这一阶段用于建立 Desktop 的对象模型、工作区壳层、Sprint 验收口径和 Alpha 基线。

## 2. 工作台与工作区效率

| Work ID | 主题 | 当前状态 | 核心文档 |
| --- | --- | --- | --- |
| `desktop-003` | Workbench 体验升级、Phase B/C 效率增强 | `delivered` | [Plan](../plans/desktop/desktop-003-workbench-experience-upgrade-plan-v1.md) / [Phase B](../plans/desktop/desktop-003-phase-b-efficiency-enhancement-worklist-v1.md) / [Phase C](../plans/desktop/desktop-003-phase-c-polish-and-doc-closure-worklist-v1.md) / [Checklist](../tests/desktop/desktop-003-desktop-experience-checklist-v1.md) |
| `desktop-008` | 多工作区快捷切换 MVP | `design-only` | [Design](../plans/desktop/desktop-008-workspace-switcher-keyboard-navigation-design-v1.md) |
| `desktop-012` | 远程工作区顶部导航与会话树重构 | `in-progress` | [Plan](../plans/desktop/desktop-012-remote-workspace-top-nav-and-session-tree-plan-v1.md) / [Summary](../summary/desktop-012-remote-workspace-chat-stop-mvp-summary-20260319.md) |
| `desktop-013` | Markdown 单滚动条预览与块级同步 | `delivered` | [Plan](../plans/desktop/desktop-013-markdown-single-scroll-preview-plan-v1.md) / [Summary](../summary/desktop-013-markdown-single-scroll-preview-summary-20260319.md) |
| `desktop-014` | ONLYOFFICE 在线 Word 与表格编辑 | `in-progress` | [Design](../plans/desktop/desktop-014-onlyoffice-word-and-spreadsheet-editing-design-v1.md) |
| `desktop-015` | Markdown 编辑区 Obsidian-like Live Preview | `in-progress` | [Design](../plans/desktop/desktop-015-markdown-live-preview-design-v1.md) |
| `desktop-016` | 文件选区右键引用到对话 | `in-progress` | [Design](../plans/desktop/desktop-016-file-selection-quote-to-chat-design-v1.md) / [Plan](../plans/desktop/desktop-016-file-selection-quote-to-chat-plan-v1.md) |
| `desktop-017` | 远程工作区 HTML 页面预览服务 | `design-only` | [Design](../plans/desktop/desktop-017-remote-html-preview-server-design-v1.md) |
| `desktop-018` | BlockSuite / Yjs 文件协同调研 | `research-only` | [Summary](../summary/desktop-018-blocksuite-collaboration-research-summary-20260322.md) |
| `desktop-019` | 远程文本文件并发写保护 | `design-only` | [Requirement](../requirements/desktop/desktop-019-remote-file-concurrency-protection-requirement.md) / [Design](../plans/desktop/desktop-019-remote-file-concurrency-protection-design-v1.md) |
| `desktop-020` | 文件树拖拽移动重构 | `design-only` | [Design](../plans/desktop/desktop-020-file-tree-drag-move-refactor-design-v1.md) |
| `desktop-021` | 远程工作区统一缓存与静默校验 | `design-only` | [Design](../plans/desktop/desktop-021-remote-workspace-cache-unified-design-v1.md) |

这一阶段聚焦高频操作、快捷键、工作区切换、远程会话导航和工作台密度提升。

## 3. OpenClaw 实例运维

| Work ID | 主题 | 当前状态 | 核心文档 |
| --- | --- | --- | --- |
| `desktop-005` | 渠道配置与 Manual 模式边界 | `delivered` | [Requirement](../requirements/desktop/desktop-005-openclaw-channel-config-and-manual-mode-guard-requirement.md) / [Plan](../plans/desktop/desktop-005-openclaw-channel-config-and-manual-mode-guard-plan-v1.md) / [Design](../plans/desktop/desktop-005-openclaw-channel-config-and-manual-mode-guard-design-v1.md) |
| `desktop-006` | 环境配置中心 | `delivered` | [Requirement](../requirements/desktop/desktop-006-openclaw-environment-configuration-center-requirement.md) / [Design](../plans/desktop/desktop-006-openclaw-environment-configuration-center-design-v1.md) / [Acceptance](../tests/desktop/desktop-006-openclaw-environment-configuration-center-acceptance-log-20260314.md) |
| `desktop-011` | Cron 面板 | `delivered` | [Requirement](../requirements/desktop/desktop-011-openclaw-cron-panel-requirement.md) / [Plan](../plans/desktop/desktop-011-openclaw-cron-panel-plan-v1.md) / [Acceptance](../tests/desktop/desktop-011-openclaw-cron-panel-acceptance-log-20260314.md) / [Summary](../summary/desktop-011-openclaw-cron-panel-summary-20260314.md) |

这一阶段把 Desktop 从“能接远程实例”推进到“能管理远程实例的关键配置与运维入口”。

## 4. Runtime / 对话 / Skills

| Work ID | 主题 | 当前状态 | 核心文档 |
| --- | --- | --- | --- |
| `desktop-010` | Runtime Skills Center / `/app/skills + agent 启用状态` | `delivered` | [Requirement](../requirements/desktop/desktop-010-runtime-skills-center-requirement.md) / [Plan](../plans/desktop/desktop-010-runtime-skills-center-plan-v1.md) / [Acceptance](../tests/desktop/desktop-010-runtime-skills-center-acceptance-log-20260312.md) / [Summary](../summary/desktop-010-runtime-skills-center-summary-20260312.md) |
| `backlog` | 对话框能力补齐、OpenClaw 过程消息与流式输出 | `pending-formalize` | [Backlog](backlog.md) |
| `desktop-022` | OpenClaw 控制内置浏览器打开页面 MVP | `design-only` | [Design](../plans/desktop/desktop-022-openclaw-browser-control-mvp-design-v1.md) |

这一阶段聚焦 runtime 协议、技能状态真相来源以及远程消息体验的后续收口。

## 5. 主题与全局界面

| Work ID | 主题 | 当前状态 | 核心文档 |
| --- | --- | --- | --- |
| `desktop-004` | CIQTEK 主题预设 | `delivered` | [Plan](../plans/desktop/desktop-004-ciqtek-theme-plan-v1.md) / [Acceptance](../tests/desktop/desktop-004-ciqtek-theme-acceptance-log-20260314.md) |
| `desktop-007` | 全局高密度扁平化重构 | `design-only` | [Design](../plans/desktop/desktop-007-soul-desktop-global-redesign-design-v1.md) |

这一阶段承接品牌主题、视觉语言和全局工作台形态收敛。

## 6. 登录与交付补齐

| Work ID | 主题 | 当前状态 | 核心文档 |
| --- | --- | --- | --- |
| `desktop-009` | DingTalk Desktop SSO 登录流 | `delivered` | [Requirement](../requirements/desktop/desktop-009-dingtalk-desktop-login-requirement.md) / [Plan](../plans/desktop/desktop-009-dingtalk-desktop-login-plan-v1.md) / [Acceptance](../tests/desktop/desktop-009-dingtalk-desktop-login-acceptance-log-20260311.md) / [Summary](../summary/desktop-009-dingtalk-desktop-login-summary-20260311.md) |
| `backlog` | macOS 打包与发布问题 | `pending-formalize` | [Backlog](backlog.md) |

这一阶段解决 Desktop 登录闭环与正式交付链路中的剩余阻断项。
