# DingTalk Docs Phase 2A Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 `dingtalk-docs` 建立最小可用的 docs 授权升级闭环，并在 gateway 内落下最小 docs 能力入口。

**Architecture:** 在 `services/dingtalk-gateway` 内新增 docs 授权状态存储、授权请求接口和回调处理，使用 gateway 持有 `user_app_token`。`dingtalk-docs` 只调 gateway，桌面端后续补授权触发与轮询，不重复造第二套钉钉登录。

**Tech Stack:** Python 3.12, FastAPI, SQLite, pydantic, pytest, soul-desktop Vue/Electron bridge（后续桌面接入时）

---

### Task 1: Land Phase 2A Docs And Contract Updates

**Files:**
- Create: `docs/skills/dingtalk-docs/phase2a-design-v1.md`
- Create: `docs/skills/dingtalk-docs/phase2a-implementation-plan-v1.md`
- Modify: `docs/skills/dingtalk/api-contract-v1.md`
- Modify: `services/dingtalk-gateway/README.md`

- [ ] **Step 1: 写入 phase 2A 设计文档**
- [ ] **Step 2: 写入 phase 2A 实施计划**
- [ ] **Step 3: 更新 gateway 对内契约，加入 docs authorization API**
- [ ] **Step 4: 更新 README，说明 docs 授权升级边界**

### Task 2: Write Failing Tests For Docs Authorization State

**Files:**
- Create: `services/dingtalk-gateway/tests/test_docs_authorizations.py`
- Modify: `services/dingtalk-gateway/tests/test_callbacks.py`

- [ ] **Step 1: 为授权申请创建、状态查询、回调完成写失败测试**
- [ ] **Step 2: 为 docs API 在缺授权时返回 `authorization_required` 写失败测试**
- [ ] **Step 3: 运行 targeted pytest，确认是红灯且失败原因正确**

### Task 3: Implement Docs Authorization Store And Schemas

**Files:**
- Modify: `services/dingtalk-gateway/app/store.py`
- Modify: `services/dingtalk-gateway/app/schemas.py`
- Modify: `services/dingtalk-gateway/app/config.py`
- Test: `services/dingtalk-gateway/tests/test_docs_authorizations.py`

- [ ] **Step 1: 新增 docs authorization request / credential 数据模型**
- [ ] **Step 2: 在 SQLite 中增加 docs 授权表**
- [ ] **Step 3: 实现 request create/get/complete/status 查询**
- [ ] **Step 4: 运行 docs authorization tests，确认转绿**

### Task 4: Implement Gateway Docs Authorization API

**Files:**
- Modify: `services/dingtalk-gateway/app/api.py`
- Modify: `services/dingtalk-gateway/app/dingtalk_client.py`
- Test: `services/dingtalk-gateway/tests/test_docs_authorizations.py`

- [ ] **Step 1: 增加 `start/status/callback` 路由**
- [ ] **Step 2: 实现 docs 授权 URL 构造与 `state` 校验**
- [ ] **Step 3: 用授权码兑换 `user_app_token` 并完成授权状态**
- [ ] **Step 4: 重新运行 docs authorization tests**

### Task 5: Add Minimal Docs Capability Gate

**Files:**
- Create: `services/dingtalk-gateway/app/docs_service.py`
- Modify: `services/dingtalk-gateway/app/api.py`
- Test: `services/dingtalk-gateway/tests/test_docs_authorizations.py`

- [ ] **Step 1: 新增 docs 资源读取 / 文件夹创建 / 文档覆写的 service 壳层**
- [ ] **Step 2: 先接入授权门控和统一错误返回**
- [ ] **Step 3: 在尚未接真实 adapter 前返回稳定占位结果或 `authorization_required`**
- [ ] **Step 4: 运行 gateway docs 测试，保持绿色**

### Task 6: Activate `dingtalk-docs` Skill Helper

**Files:**
- Modify: `skills/dingtalk-docs/SKILL.md`
- Create: `skills/dingtalk-docs/tools/gateway_client.py`
- Modify: `skills/tests/test_gateway_client.py`

- [ ] **Step 1: 为 `dingtalk-docs` 增加最小 gateway client**
- [ ] **Step 2: 暴露 docs authorization status/start 和 metadata 读取命令**
- [ ] **Step 3: 增加 skill helper 测试**
- [ ] **Step 4: 运行相关 skill tests**

### Task 7: Verify Gateway Slice And Prepare Desktop Handoff

**Files:**
- Modify: `docs/skills/dingtalk/runbook-v1.md`
- Modify: `docs/skills/dingtalk-docs/design-v1.md`

- [ ] **Step 1: 运行全量 gateway + skill 测试**
- [ ] **Step 2: 更新运行手册，记录 docs 授权升级入口**
- [ ] **Step 3: 记录 desktop 下一执行切片：授权触发、轮询、重试**
