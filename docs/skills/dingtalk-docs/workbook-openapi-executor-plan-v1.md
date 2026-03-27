# DingTalk Docs Workbook OpenAPI Executor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 workbook 写入主线从 `dingtalk-docs-cool-app` 内执行切换到 `dingtalk-gateway` 直连 DingTalk workbook OpenAPI，同时保留已有 `edit session / execution / timeline` 审计链路。

**Architecture:** gateway 继续作为唯一的执行编排与审计层，使用 docs 委托凭证读取和写入 workbook；`append_rows` 与 `replace_range_values` 在服务端完成冲突检测并把结果写回 execution timeline。cool-app 保留为后续增强路径，不再阻塞 workbook 可写能力。

**Tech Stack:** FastAPI, Pydantic, SQLite store, urllib-based DingTalk client, pytest

---

### Task 1: Define server-side workbook execution behavior in tests

**Files:**
- Modify: `/mnt/d/code/soul-store/services/dingtalk-gateway/tests/test_dingtalk_client.py`
- Modify: `/mnt/d/code/soul-store/services/dingtalk-gateway/tests/test_docs_edit_sessions.py`

- [ ] **Step 1: Write the failing client tests**

Add tests for:
- workbook range read with delegated token
- workbook range update with delegated token
- workbook row insert / append with delegated token

- [ ] **Step 2: Run the client tests to verify they fail**

Run: `cd /mnt/d/code/soul-store/services/dingtalk-gateway && uv run --extra dev pytest -q -s tests/test_dingtalk_client.py`
Expected: FAIL because workbook client methods do not exist yet.

- [ ] **Step 3: Write the failing server-side execution tests**

Add tests for:
- internal execution start + server-side workbook apply success
- `replace_range_values` stale-value conflict
- timeline event sequence for workbook execution

- [ ] **Step 4: Run the edit-session tests to verify they fail**

Run: `cd /mnt/d/code/soul-store/services/dingtalk-gateway && uv run --extra dev pytest -q -s tests/test_docs_edit_sessions.py`
Expected: FAIL because gateway has no workbook OpenAPI execution path yet.

### Task 2: Implement DingTalk workbook OpenAPI client

**Files:**
- Modify: `/mnt/d/code/soul-store/services/dingtalk-gateway/app/dingtalk_client.py`
- Test: `/mnt/d/code/soul-store/services/dingtalk-gateway/tests/test_dingtalk_client.py`

- [ ] **Step 1: Add minimal workbook client methods**

Implement methods for:
- get workbook sheet metadata when needed
- read range values
- update range values
- insert rows / append rows

Use delegated `user_access_token` and keep error handling minimal but strict.

- [ ] **Step 2: Run client tests to verify they pass**

Run: `cd /mnt/d/code/soul-store/services/dingtalk-gateway && uv run --extra dev pytest -q -s tests/test_dingtalk_client.py`
Expected: PASS

- [ ] **Step 3: Refactor only if needed**

Keep URL construction and JSON request helpers small and focused. Do not add speculative workbook features.

### Task 3: Implement gateway-side workbook executor

**Files:**
- Modify: `/mnt/d/code/soul-store/services/dingtalk-gateway/app/docs_service.py`
- Modify: `/mnt/d/code/soul-store/services/dingtalk-gateway/app/api.py`
- Modify: `/mnt/d/code/soul-store/services/dingtalk-gateway/app/schemas.py` (only if an execution-mode constant or payload shape needs tightening)
- Test: `/mnt/d/code/soul-store/services/dingtalk-gateway/tests/test_docs_edit_sessions.py`

- [ ] **Step 1: Add a server-side workbook execution service**

Implement a focused service that:
- loads the edit session
- resolves docs overwrite credential
- applies `append_rows`
- applies `replace_range_values`
- records execution events
- finishes execution with `applied` or `conflicted`

- [ ] **Step 2: Expose the execution route through existing gateway APIs**

Prefer reusing the existing execution-start surface by introducing a server-side execution mode such as `dingtalk_workbook_openapi`.

- [ ] **Step 3: Run edit-session tests to verify they pass**

Run: `cd /mnt/d/code/soul-store/services/dingtalk-gateway && uv run --extra dev pytest -q -s tests/test_docs_edit_sessions.py`
Expected: PASS

### Task 4: Regression, docs, and follow-through

**Files:**
- Modify: `/mnt/d/code/soul-store/skills/dingtalk-docs/SKILL.md`
- Modify: `/mnt/d/code/soul-store/docs/skills/dingtalk/api-contract-v1.md`
- Modify: `/mnt/d/code/soul-store/docs/skills/dingtalk/runbook-v1.md`
- Modify: `/mnt/d/code/soul-store/docs/skills/dingtalk-docs/workbook-executor-design-v1.md`

- [ ] **Step 1: Update usage and contract docs**

Document that workbook now supports a server-side execution mode and that cool-app is optional for workbook.

- [ ] **Step 2: Run focused regression**

Run:
- `cd /mnt/d/code/soul-store/services/dingtalk-gateway && uv run --extra dev pytest -q -s tests/test_dingtalk_client.py tests/test_docs_edit_sessions.py tests/test_docs_authorizations.py`
- `python3 -m compileall /mnt/d/code/soul-store/services/dingtalk-gateway/app`

Expected: PASS

- [ ] **Step 3: Run broader integration checks if gateway behavior changed at the API edge**

Run additional core tests only if payloads or route contracts changed.
