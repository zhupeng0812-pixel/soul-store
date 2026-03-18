---
id: desktop-011
title: Soul Desktop OpenClaw Cron Panel Plan V1
type: plan
status: draft
track: desktop
owner: codex
created: 2026-03-14
updated: 2026-03-14
related_docs:
  - docs/requirements/desktop/desktop-011-openclaw-cron-panel-requirement.md
  - docs/tests/desktop/desktop-011-openclaw-cron-panel-acceptance-log-20260314.md
  - docs/summary/desktop-011-openclaw-cron-panel-summary-20260314.md
module: openclaw-instance-operations
mainline_stage: operations
source_tasks:
  - .codex/specflow/tasks/T20260314-001-openclaw-cron
---

# Soul Desktop OpenClaw Cron 面板计划 V1

## 实施顺序

1. 先补 `soulstore-core` 到 OpenClaw bridge 的 cron relay API、schema 和测试。
2. 再补 `soul-desktop` Electron bridge、桌面端 API、路由和导航入口。
3. 最后完成语法/构建验证并沉淀验收记录。

## 核心实现点

### 1. Core Relay

1. 新增 `openclaw_cron.py` 和 `openclaw_cron.py schema`。
2. 统一转发并归一化 `list/status/update/run/remove/runs`。
3. 覆盖 `paused / enabled` 等字段变体。

### 2. Desktop 面板

1. 新增 Cron 导航入口和 `DesktopCronView` 页面。
2. 页面支持任务列表、详情、运行记录和操作按钮。
3. 详情页支持来源会话跳转和错误兜底提示。

### 3. 验证与收尾

1. 后端执行 `tests/test_openclaw_cron_api.py`。
2. Electron 主进程脚本执行 `node --check`。
3. Windows 侧执行 `npm run build` 验证生产构建。
