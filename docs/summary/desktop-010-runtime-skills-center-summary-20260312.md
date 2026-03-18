---
id: desktop-010
title: Soul Desktop Runtime Skills Center Summary
type: summary
status: draft
track: desktop
owner: codex
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/desktop/desktop-010-runtime-skills-center-requirement.md
  - docs/plans/desktop/desktop-010-runtime-skills-center-plan-v1.md
  - docs/tests/desktop/desktop-010-runtime-skills-center-acceptance-log-20260312.md
module: runtime-chat-and-skills
mainline_stage: runtime
source_tasks:
  - .codex/specflow/tasks/20260312-desktop-runtime-skills-center
---

# desktop-010 Runtime Skills Center 总结

## 交付结果

1. `soulstore-core` 提供运行时技能聚合接口。
2. Desktop bridge 和 Renderer 类型对齐新接口。
3. `DesktopSkillsView.vue` 改成基于 `/app/skills + skills.entries` 的真实启用视图。

## 收益

1. Desktop 技能中心终于能准确回答“当前 agent 正在用哪些 skill”。
2. 平台记录与运行时目录不一致时可直接暴露 `mismatch`，便于诊断。
3. 旧的自动补录逻辑被移除，语义更清晰。

## 遗留

1. 仍建议补做一轮真实 Desktop UI smoke。
2. 多 agent 切换不在本轮范围内，后续如引入多 agent，需要扩展状态来源。
