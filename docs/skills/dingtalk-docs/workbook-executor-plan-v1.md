# DingTalk Docs Workbook Executor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 `dingtalk-docs` 增加第一条真实可执行的钉钉工作表写入链路，支持 `append_rows` 与 `replace_range_values`，并将冲突与执行轨迹回写 gateway timeline。

**Architecture:** 扩展共享的 docs edit operation 模型，使 gateway / core / desktop / skill 能稳定承载 workbook 操作参数；在 `services/dingtalk-docs-cool-app` 中新增 workbook execution runner 与 operation executor，通过 handoff 拉 context、执行写入、回报 timeline 与 finish。

**Tech Stack:** Python 3.12, FastAPI, SQLite, pydantic, TypeScript type-compatible JSON contracts, Node.js test runner, Vite, `dingtalk-docs-cool-app`

---

### Task 1: Land Workbook Slice Docs And Contract Boundaries

**Files:**
- Create: `docs/skills/dingtalk-docs/workbook-executor-design-v1.md`
- Create: `docs/skills/dingtalk-docs/workbook-executor-plan-v1.md`
- Modify: `docs/skills/dingtalk/api-contract-v1.md`
- Modify: `services/dingtalk-docs-cool-app/README.md`

- [ ] **Step 1: 写入 workbook executor 设计文档**
- [ ] **Step 2: 写入 workbook executor 实施计划**
- [ ] **Step 3: 更新 API contract，加入 workbook operation 字段**
- [ ] **Step 4: 更新 cool-app README，说明当前支持 workbook 写入**

### Task 2: Write Failing Contract Tests For Expanded Edit Operations

**Files:**
- Modify: `services/dingtalk-gateway/tests/test_docs_edit_sessions.py`
- Modify: `soulstore-core/tests/test_dingtalk_docs_gateway_service.py`
- Modify: `skills/tests/test_gateway_client.py`

- [ ] **Step 1: 为 workbook operation 字段透传写失败测试**
- [ ] **Step 2: 运行 targeted tests，确认 schema 扩展前为红灯**

### Task 3: Expand Shared Edit Operation Schema

**Files:**
- Modify: `services/dingtalk-gateway/app/schemas.py`
- Modify: `soulstore-core/app/schemas/dingtalk.py`
- Modify: `soul-desktop/src/desktop/types.ts`

- [ ] **Step 1: 为 edit operation 增加 `sheet/range/header/rows/expected_values/values` 字段**
- [ ] **Step 2: 保持旧字段兼容，不打断富文本占位链路**
- [ ] **Step 3: 重新运行 contract tests，确认转绿**

### Task 4: Write Failing Cool-App Executor Tests

**Files:**
- Create: `services/dingtalk-docs-cool-app/tests/workbook-operation-schema.test.mjs`
- Create: `services/dingtalk-docs-cool-app/tests/workbook-operation-executor.test.mjs`
- Create: `services/dingtalk-docs-cool-app/tests/workbook-execution-runner.test.mjs`
- Modify: `services/dingtalk-docs-cool-app/tests/script-service-registry.test.mjs`

- [ ] **Step 1: 为 `append_rows` schema 校验写失败测试**
- [ ] **Step 2: 为 `replace_range_values` 的 stale / shape mismatch 写失败测试**
- [ ] **Step 3: 为 execution runner 的 timeline / finish 行为写失败测试**
- [ ] **Step 4: 运行 node tests，确认是红灯且失败原因正确**

### Task 5: Implement Workbook Executor Modules

**Files:**
- Create: `services/dingtalk-docs-cool-app/src/lib/workbook-operation-schema.mjs`
- Create: `services/dingtalk-docs-cool-app/src/lib/workbook-helpers.mjs`
- Create: `services/dingtalk-docs-cool-app/src/lib/workbook-operation-executor.mjs`
- Create: `services/dingtalk-docs-cool-app/src/lib/workbook-execution-runner.mjs`

- [ ] **Step 1: 实现 workbook operation normalize / validate**
- [ ] **Step 2: 实现 sheet / range helper**
- [ ] **Step 3: 实现 `append_rows` 最小执行路径**
- [ ] **Step 4: 实现 `replace_range_values` 的 expected-values 冲突检测**
- [ ] **Step 5: 重新运行 node tests，确认转绿**

### Task 6: Wire Workbook Execution Into Script Registry

**Files:**
- Modify: `services/dingtalk-docs-cool-app/src/lib/script-service-registry.mjs`
- Modify: `services/dingtalk-docs-cool-app/src/lib/view-runtime.mjs`
- Modify: `services/dingtalk-docs-cool-app/src/script-functions-entry.mjs`
- Test: `services/dingtalk-docs-cool-app/tests/script-service-registry.test.mjs`

- [ ] **Step 1: 新增 `openclaw.runWorkbookExecution` 脚本函数**
- [ ] **Step 2: `prepareExecution` 返回 workbook 能力和 operation 摘要**
- [ ] **Step 3: 调试 view 页接入 run action，不再只支持 not implemented**
- [ ] **Step 4: 运行 script registry tests，确认集成转绿**

### Task 7: Update Skill-Facing Docs And Usage

**Files:**
- Modify: `skills/dingtalk-docs/SKILL.md`
- Modify: `docs/skills/dingtalk/api-contract-v1.md`
- Modify: `services/dingtalk-docs-cool-app/README.md`

- [ ] **Step 1: 为 workbook operation 增加示例 JSON**
- [ ] **Step 2: 说明 `append_rows` 与 `replace_range_values` 冲突规则**
- [ ] **Step 3: 记录当前仍未支持富文本正文改写**

### Task 8: Fresh Verification

**Files:**
- Modify: `docs/skills/dingtalk-docs/workbook-executor-plan-v1.md`

- [ ] **Step 1: 运行 gateway targeted pytest**
- [ ] **Step 2: 运行 core targeted pytest**
- [ ] **Step 3: 运行 desktop type/build 校验**
- [ ] **Step 4: 运行 cool-app node tests**
- [ ] **Step 5: 运行 cool-app build**
- [ ] **Step 6: 将实际验证命令和结果补回文档或最终说明**
