# DingTalk Gateway Vertex Deployment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 DingTalk gateway 增加可重复执行的一键部署脚本，并完成 vertex 服务器真实部署与记录留档。

**Architecture:** 本地 shell 脚本负责单命令入口，Python helper 负责渲染 compose、收集 env、执行远端上传与部署、写入部署记录。远端固定目录为 `/opt/dingtalk-gateway`，运行形态为单容器 Docker Compose。

**Tech Stack:** Bash, Python 3.12, Docker Compose, pytest, server-manager SSHClient

---

### Task 1: Write Deployment Helper Tests

**Files:**
- Create: `services/dingtalk-gateway/tests/test_vertex_deploy.py`
- Test: `services/dingtalk-gateway/tests/test_vertex_deploy.py`

- [ ] **Step 1: Write failing tests for compose rendering**
- [ ] **Step 2: Run `pytest services/dingtalk-gateway/tests/test_vertex_deploy.py -q` and verify failure**
- [ ] **Step 3: Add tests for local env collection and deployment record rendering**
- [ ] **Step 4: Re-run the same test command and keep it red for missing helper**

### Task 2: Implement Deploy Helper And Template

**Files:**
- Create: `services/dingtalk-gateway/deploy/docker-compose.vertex.yml.tmpl`
- Create: `services/dingtalk-gateway/tools/vertex_deploy.py`
- Modify: `services/dingtalk-gateway/README.md`
- Test: `services/dingtalk-gateway/tests/test_vertex_deploy.py`

- [ ] **Step 1: Implement compose template rendering**
- [ ] **Step 2: Implement local env discovery and remote env normalization**
- [ ] **Step 3: Implement dry-run, remote-check and deploy subcommands**
- [ ] **Step 4: Run `cd services/dingtalk-gateway && uv run --extra dev pytest -q -s tests/test_vertex_deploy.py`**

### Task 3: Add One-Click Shell Entry

**Files:**
- Create: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Modify: `scripts/deploy/README.md`
- Test: `services/dingtalk-gateway/tests/test_vertex_deploy.py`

- [ ] **Step 1: Add shell wrapper that dispatches to the Python helper**
- [ ] **Step 2: Document `dry-run` / `remote-check` / `deploy` usage**
- [ ] **Step 3: Run helper in `dry-run` mode locally**

### Task 4: Save Deployment Records

**Files:**
- Create: `docs/skills/dingtalk/deployment-records.md`
- Modify: `docs/skills/dingtalk/runbook-v1.md`
- Test: `services/dingtalk-gateway/tests/test_vertex_deploy.py`

- [ ] **Step 1: Define deployment record header and append format**
- [ ] **Step 2: Make helper append actual deploy results after validation**
- [ ] **Step 3: Update runbook with server alias, remote root and port**

### Task 5: Execute Validation

**Files:**
- Modify: `docs/skills/dingtalk/deployment-records.md`

- [ ] **Step 1: Run local dry-run**
- [ ] **Step 2: Run remote read-only preflight against `vertex阿里云转发`**
- [ ] **Step 3: Run actual deployment**
- [ ] **Step 4: Validate remote `healthz` and update deployment records**
