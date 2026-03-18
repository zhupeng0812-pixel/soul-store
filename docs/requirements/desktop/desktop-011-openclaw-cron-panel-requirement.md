---
id: desktop-011
title: Soul Desktop OpenClaw Cron Panel Requirement
type: requirement
status: draft
track: desktop
owner: codex
created: 2026-03-14
updated: 2026-03-14
related_docs:
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/plans/desktop/desktop-011-openclaw-cron-panel-plan-v1.md
  - docs/tests/desktop/desktop-011-openclaw-cron-panel-acceptance-log-20260314.md
  - docs/summary/desktop-011-openclaw-cron-panel-summary-20260314.md
module: openclaw-instance-operations
mainline_stage: operations
source_tasks:
  - .codex/specflow/tasks/T20260314-001-openclaw-cron
---

# Soul Desktop OpenClaw Cron 面板需求

> 文档角色：把 Desktop Cron 面板从任务记录收敛为正式需求。

## 背景

OpenClaw 已具备原生 cron 能力，但 Desktop 缺少统一可视化管理入口，用户无法集中查看：

1. 当前实例的 cron 任务列表
2. 最近运行结果
3. 任务来源会话
4. 启停、立即运行、删除等管理动作

## 目标

1. 在 `soulstore-core` 提供 Desktop 可用的 cron relay API。
2. 在 `soul-desktop` 提供独立 `Cron` 面板。
3. 支持查看、编辑、启停、删除、立即运行和来源会话跳转。

## 范围

### P0

1. 新增 `/api/v1/openclaw/{instance_id}/cron/*` 接口。
2. Electron bridge、新路由、侧边栏入口和 `DesktopCronView` 页面打通。
3. 支持任务列表、运行记录、详情编辑、立即运行、启停、删除。

### 非目标

1. 不在聊天侧新增 cron 创建向导。
2. 不做多实例聚合总览和团队级审计中心。
3. 不新增数据库持久化模型。

## 验收标准

- Desktop 可查看指定实例的 cron 任务与最近运行状态。
- 可执行编辑、启停、立即运行、删除和来源会话跳转。
- API 归一化能兼容 bridge 返回字段变体。
- 至少完成后端测试、Electron 语法校验和 Desktop 构建验证。
