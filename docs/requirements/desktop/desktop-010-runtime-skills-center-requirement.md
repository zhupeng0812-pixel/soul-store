---
id: desktop-010
title: Soul Desktop Runtime Skills Center Requirement
type: requirement
status: draft
track: desktop
owner: codex
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/desktop/desktop-001-soul-desktop-1-0-requirement.md
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/plans/desktop/desktop-010-runtime-skills-center-plan-v1.md
  - docs/tests/desktop/desktop-010-runtime-skills-center-acceptance-log-20260312.md
  - docs/summary/desktop-010-runtime-skills-center-summary-20260312.md
module: runtime-chat-and-skills
mainline_stage: runtime
source_tasks:
  - .codex/specflow/tasks/20260312-desktop-runtime-skills-center
---

# Soul Desktop Runtime Skills Center 需求

> 文档角色：把 Desktop 技能中心的运行时视角正式化。

## 背景

此前 Desktop 技能中心的 `Installed` 语义混合了平台记录、实例目录发现和自动补录逻辑，无法回答“当前 agent 实际启用了哪些 skill”。

当前已知问题：

1. `/app/skills` 才是运行时可见 skill 的主数据源。
2. `openclaw.json -> skills.entries` 才是真实启用状态。
3. 平台 `instance_skills` 只能作为补充信息，不能直接决定 `installed`。

## 目标

1. 技能中心以 `/app/skills` 为主数据源。
2. `Installed` 明确定义为“当前 agent 已标记启用的 skill”。
3. 平台有记录但目录不存在时以 `mismatch` 展示。
4. 移除旧的目录自动补录语义。

## 范围

### P0

1. `soulstore-core` 提供运行时技能聚合接口。
2. `soul-desktop` bridge / preload / types 接入该接口。
3. `DesktopSkillsView.vue` 切到 `Installed / Uninstalled / Mismatch` 新口径。

### 非目标

1. 不改 `soul-ui` 技能库审核和发布流程。
2. 不新增 skill 编辑或导入协议。
3. 不实现多 agent 切换。

## 统一定义

- 主数据源：`/app/skills`
- `installed`：目录存在且当前 agent 标记启用
- `uninstalled`：目录存在但当前 agent 未启用
- `mismatch`：平台有记录但目录不存在

## 验收标准

- 技能中心能拉取当前实例 `/app/skills` 下全部 skill。
- `Installed` 只展示当前 agent 已启用项。
- 平台记录缺目录时显示为“失配”。
- Desktop 旧自动补录逻辑已移除。
