# DingTalk Gateway Stream Worker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 DingTalk gateway 增加 Stream 模式入站 worker，并把 vertex 部署形态扩展为 API + Stream 双进程。

**Architecture:** 新增一个独立的 `stream worker` 进程，使用钉钉 Stream 协议建立 WebSocket 连接，处理 `CALLBACK/EVENT/SYSTEM` 三类帧并写入现有 `GatewayStore`。vertex 服务器继续复用 `core-soulstore-core:latest` 作为 runtime image，通过双服务 compose 启动 API 和 Stream worker。

**Tech Stack:** Python 3.12, websockets, httpx, FastAPI store/normalizer, Docker Compose, pytest

---

### Task 1: Write Stream Worker Failing Tests

**Files:**
- Create: `services/dingtalk-gateway/tests/test_stream_worker.py`
- Modify: `services/dingtalk-gateway/tests/test_vertex_deploy.py`

- [ ] **Step 1: Write failing tests for ping ACK, bot message ACK, and event ACK**
- [ ] **Step 2: Write failing tests for ingesting Stream bot messages into the existing store**
- [ ] **Step 3: Update deploy compose test to expect dual services**
- [ ] **Step 4: Run targeted pytest commands and verify correct red failures**

### Task 2: Implement Shared Ingest Helpers

**Files:**
- Create: `services/dingtalk-gateway/app/ingest.py`
- Modify: `services/dingtalk-gateway/app/api.py`
- Modify: `services/dingtalk-gateway/app/normalizer.py`
- Test: `services/dingtalk-gateway/tests/test_callbacks.py`
- Test: `services/dingtalk-gateway/tests/test_stream_worker.py`

- [ ] **Step 1: Extract reusable message/event ingest helpers from HTTP callbacks**
- [ ] **Step 2: Extend message normalizer to accept Stream bot payload shape**
- [ ] **Step 3: Re-run targeted tests and keep them green**

### Task 3: Implement Stream Protocol Worker

**Files:**
- Create: `services/dingtalk-gateway/app/stream_worker.py`
- Modify: `services/dingtalk-gateway/app/config.py`
- Test: `services/dingtalk-gateway/tests/test_stream_worker.py`

- [ ] **Step 1: Implement connection registration request builder**
- [ ] **Step 2: Implement Stream frame handler and ACK builders**
- [ ] **Step 3: Implement reconnecting worker loop with WebSocket client**
- [ ] **Step 4: Run `cd services/dingtalk-gateway && uv run --extra dev pytest -q -s tests/test_stream_worker.py`**

### Task 4: Update Vertex Deployment

**Files:**
- Modify: `services/dingtalk-gateway/deploy/docker-compose.vertex.yml.tmpl`
- Modify: `services/dingtalk-gateway/tools/vertex_deploy.py`
- Modify: `docs/skills/dingtalk/deployment-records.md`
- Test: `services/dingtalk-gateway/tests/test_vertex_deploy.py`

- [ ] **Step 1: Expand compose template to API + Stream worker dual services**
- [ ] **Step 2: Keep health validation pinned to API `/healthz`**
- [ ] **Step 3: Re-run deploy template tests**

### Task 5: Update Docs And Validate

**Files:**
- Modify: `services/dingtalk-gateway/README.md`
- Modify: `docs/skills/dingtalk/runbook-v1.md`
- Modify: `docs/skills/dingtalk/api-contract-v1.md`
- Modify: `docs/skills/dingtalk/architecture-design-v1.md`

- [ ] **Step 1: Document Stream-mode topology and startup commands**
- [ ] **Step 2: Run full gateway + skill test suite**
- [ ] **Step 3: Redeploy to vertex and verify API + Stream services are both running**
