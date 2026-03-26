# OpenClaw Instance Kimi Web Search Toggle Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add an instance-level toggle for Kimi Web Search on OpenClaw create and runtime settings so Kimi config is only injected when the instance explicitly enables it.

**Architecture:** Reuse the existing instance `provision.openclaw_settings` pattern used by `browser_enabled`. Store a new boolean flag on the instance, surface it in create/detail UI via `patchOpenClawInstance`, and gate OpenClaw config generation plus runtime env injection on that flag while keeping org/platform Kimi keys as optional credential sources.

**Tech Stack:** FastAPI, SQLAlchemy, Pydantic, Vue 3, Naive UI, pytest, vite

---

### Task 1: Add failing backend tests for the new toggle

**Files:**
- Modify: `soulstore-core/tests/test_openclaw_deploy_baseline.py`

**Step 1: Write the failing tests**

Add tests that verify:
- `PATCH /api/v1/shells/openclaw/{id}` with `kimi_web_search_enabled=true` persists the flag under `provision.openclaw_settings.runtime.kimi_web_search_enabled`
- `generate_openclaw_config(...)` only emits `tools.web.search` and `plugins.entries.kimi.config.webSearch` when the flag is enabled
- `_build_runtime_config_artifacts(...)` only injects `KIMI_API_KEY` when the generated config contains the Kimi placeholder

**Step 2: Run tests to verify they fail**

Run: `pytest soulstore-core/tests/test_openclaw_deploy_baseline.py -k 'kimi_web_search' -q`

Expected: FAIL because the patch schema/service and config generation do not yet support the new flag semantics.

**Step 3: Write minimal implementation**

No implementation in this task.

**Step 4: Re-run the targeted tests**

Run: `pytest soulstore-core/tests/test_openclaw_deploy_baseline.py -k 'kimi_web_search' -q`

Expected: still FAIL until Tasks 2-3 land.

**Step 5: Commit**

Do not commit yet.

### Task 2: Implement backend flag storage and deployment gating

**Files:**
- Modify: `soulstore-core/app/schemas/shell.py`
- Modify: `soulstore-core/app/services/openclaw_service.py`
- Modify: `soulstore-core/app/services/deploy_service.py`

**Step 1: Extend the patch schema**

Add:

```python
kimi_web_search_enabled: bool | None = None
```

to `OpenClawInstanceUpdate`.

**Step 2: Persist the flag on patch**

In `patch_openclaw_instance(...)`, mirror the existing browser logic and write:

```python
provision = deepcopy(instance.provision or {})
settings = provision.setdefault("openclaw_settings", {})
runtime = settings.setdefault("runtime", {})
runtime["kimi_web_search_enabled"] = data.kimi_web_search_enabled
instance.provision = provision
```

Also mark `instance.deploy_status = "needs_redeploy"` when the field is changed.

**Step 3: Add a helper in deploy generation**

In `deploy_service.py`, add a helper that reads:

```python
((instance.provision or {}).get("openclaw_settings", {}).get("runtime", {}).get("kimi_web_search_enabled", False))
```

**Step 4: Gate config generation**

Update `generate_openclaw_config(...)` so:
- `tools.web.search` is only added when the helper returns `True`
- `plugins.entries.kimi.config.webSearch` is only added when both the helper is `True` and a resolved Kimi key exists

**Step 5: Keep runtime env conditional**

Keep using resolved org/platform Kimi credentials, but only merge them into `runtime.env` when the generated config contains the Kimi placeholder.

**Step 6: Run the targeted tests**

Run: `pytest soulstore-core/tests/test_openclaw_deploy_baseline.py -k 'kimi_web_search' -q`

Expected: PASS

**Step 7: Commit**

Do not commit yet.

### Task 3: Surface the toggle in create and detail UI

**Files:**
- Modify: `soul-ui/src/api/openclaw.ts`
- Modify: `soul-ui/src/types/index.ts`
- Modify: `soul-ui/src/views/openclaw/OpenClawCreateView.vue`
- Modify: `soul-ui/src/views/openclaw/OpenClawDetailView.vue`

**Step 1: Extend frontend patch type**

Add:

```ts
kimi_web_search_enabled?: boolean
```

to the frontend `OpenClawInstanceUpdate` and `patchOpenClawInstance(...)` body type.

**Step 2: Add the create-page runtime switch**

In `OpenClawCreateView.vue`:
- add `form.kimi_web_search_enabled`
- show a second switch in the runtime card
- include the status in the confirm summary
- after create, patch the instance with both `browser_enabled` and `kimi_web_search_enabled`

**Step 3: Add the detail-page runtime switch**

In `OpenClawDetailView.vue`:
- derive `kimiWebSearchEnabled` from `instance.provision.openclaw_settings.runtime`
- add a `toggleKimiWebSearch(val: boolean)` function using `patchOpenClawInstance`
- add the switch into the runtime settings card with the same redeploy notice behavior as browser settings

**Step 4: Rephrase org-level helper text if needed**

Keep the org-level Kimi key UI, but adjust any copy that incorrectly implies Kimi is globally enabled by default. The copy should say those credentials are used when an instance enables Kimi Web Search.

**Step 5: Run the frontend build**

Run: `cd soul-ui && npm run build`

Expected: PASS

**Step 6: Commit**

Do not commit yet.

### Task 4: Full verification

**Files:**
- Modify: `soulstore-core/tests/test_openclaw_deploy_baseline.py`
- Modify: `soul-ui/src/views/settings/OrgSettingsView.vue`

**Step 1: Run focused backend regression**

Run:

```bash
pytest \
  soulstore-core/tests/test_openclaw_deploy_baseline.py \
  soulstore-core/tests/test_deploy_service_recreate.py \
  soulstore-core/tests/test_org_openclaw_web_search_integration.py \
  soulstore-core/tests/test_alembic_revision_graph.py -q
```

Expected: PASS

**Step 2: Run frontend build again if any UI copy changed**

Run: `cd soul-ui && npm run build`

Expected: PASS

**Step 3: Review git status**

Run: `git status --short`

Expected: only the intended OpenClaw Kimi toggle files are modified.

**Step 4: Commit**

```bash
git add \
  soulstore-core/app/schemas/shell.py \
  soulstore-core/app/services/openclaw_service.py \
  soulstore-core/app/services/deploy_service.py \
  soulstore-core/tests/test_openclaw_deploy_baseline.py \
  soul-ui/src/api/openclaw.ts \
  soul-ui/src/types/index.ts \
  soul-ui/src/views/openclaw/OpenClawCreateView.vue \
  soul-ui/src/views/openclaw/OpenClawDetailView.vue \
  soul-ui/src/views/settings/OrgSettingsView.vue \
  docs/plans/2026-03-26-openclaw-instance-kimi-web-search-toggle.md
git commit -m "feat: add instance-level kimi web search toggle"
```
