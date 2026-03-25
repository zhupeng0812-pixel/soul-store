# DingTalk Gateway And Skills Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a phase 1 DingTalk integration foundation with an independent gateway service plus the `dingtalk` and `dingtalk-ops` runtime skills, while reserving stable extension points for docs and calendar.

**Architecture:** Add a standalone FastAPI-based gateway under `services/dingtalk-gateway` with durable event ingestion, idempotency, and internal APIs. Add four runtime skill source directories under `skills/`, but implement phase 1 behavior only for `dingtalk` and `dingtalk-ops`; docs and calendar land as documented stubs with explicit future contracts.

**Tech Stack:** Python 3.12, FastAPI, httpx, pytest, stdlib sqlite3, Markdown skill bundles.

---

### Task 1: Land Design Docs

**Files:**
- Create: `docs/skills/dingtalk/architecture-design-v1.md`
- Create: `docs/skills/dingtalk/api-contract-v1.md`
- Create: `docs/skills/dingtalk/implementation-plan-v1.md`
- Create: `docs/skills/dingtalk-docs/design-v1.md`
- Create: `docs/skills/dingtalk-calendar/design-v1.md`
- Create: `docs/skills/dingtalk-ops/design-v1.md`

- [ ] **Step 1: Write the design docs**
- [ ] **Step 2: Review docs for path, phase, and responsibility consistency**

### Task 2: Create Gateway Project Skeleton

**Files:**
- Create: `services/dingtalk-gateway/pyproject.toml`
- Create: `services/dingtalk-gateway/README.md`
- Create: `services/dingtalk-gateway/app/__init__.py`
- Create: `services/dingtalk-gateway/app/config.py`
- Create: `services/dingtalk-gateway/app/main.py`
- Create: `services/dingtalk-gateway/app/api.py`
- Create: `services/dingtalk-gateway/app/schemas.py`
- Create: `services/dingtalk-gateway/app/store.py`
- Create: `services/dingtalk-gateway/app/normalizer.py`
- Create: `services/dingtalk-gateway/app/auth.py`

- [ ] **Step 1: Write failing tests for health, event ingest, dedupe, ack, replay**
- [ ] **Step 2: Run the new gateway tests and verify they fail for missing app modules**
- [ ] **Step 3: Implement the minimal gateway app and sqlite-backed store**
- [ ] **Step 4: Re-run gateway tests until green**

### Task 3: Add Phase 1 Internal Message API

**Files:**
- Modify: `services/dingtalk-gateway/app/api.py`
- Modify: `services/dingtalk-gateway/app/schemas.py`
- Modify: `services/dingtalk-gateway/app/store.py`
- Create: `services/dingtalk-gateway/tests/test_internal_messages.py`

- [ ] **Step 1: Write failing tests for send, reply, and context lookup**
- [ ] **Step 2: Run targeted tests and confirm failure**
- [ ] **Step 3: Implement minimal message APIs backed by audit records**
- [ ] **Step 4: Re-run targeted tests and confirm pass**

### Task 4: Add Runtime Skill Sources

**Files:**
- Create: `skills/dingtalk/SKILL.md`
- Create: `skills/dingtalk/_meta.json`
- Create: `skills/dingtalk/tools/gateway_client.py`
- Create: `skills/dingtalk-ops/SKILL.md`
- Create: `skills/dingtalk-ops/_meta.json`
- Create: `skills/dingtalk-ops/tools/gateway_client.py`
- Create: `skills/dingtalk-docs/SKILL.md`
- Create: `skills/dingtalk-docs/_meta.json`
- Create: `skills/dingtalk-calendar/SKILL.md`
- Create: `skills/dingtalk-calendar/_meta.json`

- [ ] **Step 1: Write failing tests for the gateway client helper**
- [ ] **Step 2: Run tests and confirm missing helper failure**
- [ ] **Step 3: Implement minimal gateway HTTP client helper**
- [ ] **Step 4: Add skill instructions that use the helper and clearly separate phase 1 from later phases**
- [ ] **Step 5: Re-run skill helper tests**

### Task 5: Validate End-To-End Phase 1 Flow

**Files:**
- Create: `services/dingtalk-gateway/tests/test_phase1_flow.py`
- Modify: `services/dingtalk-gateway/app/api.py`
- Modify: `services/dingtalk-gateway/app/store.py`

- [ ] **Step 1: Write an end-to-end failing test for message callback -> inbox -> ack -> replay**
- [ ] **Step 2: Run the end-to-end test and confirm failure**
- [ ] **Step 3: Implement the missing glue only**
- [ ] **Step 4: Re-run full gateway test suite**

### Task 6: Verification

**Files:**
- Modify only if verification exposes defects

- [ ] **Step 1: Run `cd services/dingtalk-gateway && pytest -q`**
- [ ] **Step 2: Run `cd services/dingtalk-gateway && python -m compileall app`**
- [ ] **Step 3: Manually inspect skill frontmatter and helper paths**
- [ ] **Step 4: Record residual risks for docs/calendar phases**

## Execution Choice

The user has already authorized inline autonomous execution. Execute this plan in the current session and stop only if an external credential, DingTalk-side admin action, or human product decision blocks progress.
