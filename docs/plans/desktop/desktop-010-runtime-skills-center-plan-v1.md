---
id: desktop-010
title: Soul Desktop Runtime Skills Center Plan V1
type: plan
status: draft
track: desktop
owner: codex
created: 2026-03-12
updated: 2026-03-12
related_docs:
  - docs/requirements/desktop/desktop-010-runtime-skills-center-requirement.md
  - docs/tests/desktop/desktop-010-runtime-skills-center-acceptance-log-20260312.md
  - docs/summary/desktop-010-runtime-skills-center-summary-20260312.md
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
module: runtime-chat-and-skills
mainline_stage: runtime
source_tasks:
  - .codex/specflow/tasks/20260312-desktop-runtime-skills-center
---

# Soul Desktop Runtime Skills Center 计划 V1

## 实施顺序

1. 先补 `soulstore-core` 运行时技能聚合接口和 schema。
2. 再补 `soul-desktop` bridge、types 和 API。
3. 最后重构 `DesktopSkillsView.vue`，替换旧目录发现和自动补录逻辑。

## 核心实现点

### 1. Core 聚合接口

1. 合并 `/app/skills`、`openclaw.json -> skills.entries` 与 `instance_skills`。
2. 输出 `installed / uninstalled / mismatch` 三种状态。
3. 在配置缺失或解析失败时给出显式错误语义。

### 2. Desktop Bridge

1. Electron `cloud-manager` 暴露新的运行时技能方法。
2. Preload 和 Renderer 类型对齐新响应字段。
3. 保证 `DesktopSkillsView.vue` 不再依赖旧平台自动补录结果。

### 3. Desktop UI

1. `Installed` 明确只展示当前 agent 已启用 skill。
2. 未启用目录项显示为 `Uninstalled`。
3. 平台有记录但目录缺失时显示 `Mismatch/失配`。

## 验证口径

1. `cd soulstore-core && pytest tests/test_openclaw_runtime_skills.py -q` 通过。
2. `cd soul-desktop && npm run build` 通过。
3. 交互 smoke 至少验证 `Installed / Uninstalled / Mismatch` 三类展示。
