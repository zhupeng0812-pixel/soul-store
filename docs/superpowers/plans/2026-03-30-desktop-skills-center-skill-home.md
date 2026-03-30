# Desktop Skills Center Skill Home Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 Desktop 技能中心重构为“已安装 + Skill 商店”双来源高密度视图，商店接入 `skill-home`，并补上实例级安全环境变量配置链路。

**Architecture:** Desktop 继续把 OpenClaw runtime 作为“已安装”真相来源，把 `skill-home` 作为“商店”真相来源。商店列表采用“缓存优先直出 + 后台静默校验”的 Electron 本地缓存模型；安装与卸载不再依赖旧的 platform `skill_id/release_id` 纳管接口，而是新增面向运行时 workspace skill 的实例同步接口，让 runtime 可见即等于已安装。环境变量配置通过 Core 侧加密 secret env 存储落到 `runtime.env`，前端仅显示状态，不回显明文。

**Tech Stack:** Vue 3 `<script setup>`, TypeScript, Electron IPC, Naive UI, Python FastAPI, `node:test`, `pytest`

---

## Scope Notes

- 本 plan 按“一个产品切面、两条实现轨道”组织：
  - Track A: Desktop 技能中心 UI + `skill-home` 商店读取 + runtime 安装态聚合
  - Track B: Core 实例级 secret env 存储 + 详情抽屉 env 配置
- 为了让“安装”闭环可落地，本 plan 明确采用一个实现假设：
  - `Skill 商店` 的 `安装` 与 `已安装` 的 `卸载` 走 **workspace skill 同步接口**
  - 不复用旧的 `/api/v1/instances/{id}/skills` platform 安装接口
  - 安装成功后的唯一判定标准仍然是 runtime 扫描能读到该 skill

## File Structure

- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/skills/skills-center-model.mjs`
  负责 runtime 聚合、商店项与已安装态合并、搜索/筛选/排序、详情状态组装等纯逻辑。
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillsCenterRow.vue`
  负责高密度单行技能展示，统一已安装/商店两种行布局的公共结构。
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillDetailDrawer.vue`
  负责右侧详情抽屉、依赖展示、安装/卸载动作、环境变量配置入口。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopSkillsView.vue`
  从旧的 `catalog + enabled + mismatch` 页面重构为双来源聚合页。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/api/desktop.ts`
  暴露 `skill-home` 列表/详情/安装/卸载/secret env 相关 Desktop API。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/types.ts`
  新增 `skill-home` 摘要、详情、缓存状态、secret env 状态等类型。
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/preload.mjs`
  新增 `desktop:cloud:*` IPC 桥接方法。
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/main.mjs`
  注册 `skill-home` 读取、安装/卸载和 secret env 相关 IPC handler。
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/cloud-manager.mjs`
  新增 `skill-home` HTTP client、目录缓存、商店详情请求、runtime workspace 安装/卸载调用。
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/state-model.mjs`
  给 `remoteCache` 增加 `skillHomeCatalogs` 持久化结构。
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/state.mjs`
  新增 `get/upsert` `skill-home` 商店缓存访问器。
- Create: `/mnt/d/code/soul-store/soul-desktop/tests/skill-home-store-cache.test.mjs`
  验证 `serverUrl` 级缓存、`catalog_version` 校验和静默替换行为。
- Create: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-skills-center-model.test.mjs`
  验证 runtime 按 `slug` 聚合、已安装标记、筛选排序和详情数据组装。
- Create: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-skills-view-structure.test.mjs`
  验证页面只剩 `已安装 / Skill 商店`、移除 enable/mismatch UI、采用高密度列表和抽屉结构。
- Create: `/mnt/d/code/soul-store/soulstore-core/app/services/openclaw_secret_env_service.py`
  负责实例级 secret env 的加密存储、掩码回显和 clear/save 逻辑。
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/schemas/openclaw_runtime.py`
  新增 skill-home runtime 安装/卸载请求与响应 schema。
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/schemas/shell.py`
  新增 secret env 状态、更新 payload 和 response schema。
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/api/openclaw_files.py`
  新增基于 `download_url` 的 runtime workspace 安装/卸载接口。
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/api/shells.py`
  新增实例级 secret env 状态读取、设置、清空接口。
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/services/deploy_service.py`
  改为消费加密 secret env，写入 `runtime.env`，并继续保持 redacted config 视图不回显明文。
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/services/openclaw_config_service.py`
  清理或隔离现有 `manual_secret_env` 的明文读写路径，避免新链路复用明文字典。
- Create: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_skill_home_install.py`
  验证 skill-home bundle 下载、解析、同步到 `workspace/skills/<slug>/` 的接口行为。
- Create: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_secret_env_service.py`
  验证 secret env 加密存储、掩码回显、清空与 `runtime.env` 注入。

### Task 1: Add Skill Home Catalog Cache and Read APIs

**Files:**
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/state-model.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/state.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/cloud-manager.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/main.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/preload.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/api/desktop.ts`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/types.ts`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/skill-home-store-cache.test.mjs`

- [ ] **Step 1: Write the failing cache and endpoint tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'

import {
  normalizeSkillHomeCatalogCacheEntry,
  shouldRefreshSkillHomeCatalog,
} from '../electron/cloud-manager.mjs'

test('skill-home cache is scoped by normalized server origin', () => {
  const entry = normalizeSkillHomeCatalogCacheEntry({
    serverOrigin: 'https://soulstore.ciqtek.com/',
    catalogVersion: 12,
    skills: [{ slug: '@demo/test' }],
  })

  assert.equal(entry.serverOrigin, 'https://soulstore.ciqtek.com')
})

test('existing cache renders first and version drift only triggers background refresh', () => {
  assert.equal(shouldRefreshSkillHomeCatalog({ catalogVersion: 12 }, { catalog_version: 13 }), true)
  assert.equal(shouldRefreshSkillHomeCatalog({ catalogVersion: 12 }, { catalog_version: 12 }), false)
})
```

- [ ] **Step 2: Run the cache test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/skill-home-store-cache.test.mjs
```

Expected: FAIL because the skill-home cache helpers and IPC methods do not exist yet.

- [ ] **Step 3: Implement the minimal cache-first read path**

```js
export async function listSkillHomeCatalog(serverOrigin) {
  const cache = await getSkillHomeCatalogCache(serverOrigin)
  void refreshSkillHomeCatalogInBackground(serverOrigin)
  return {
    cacheHit: Boolean(cache),
    catalogVersion: cache?.catalogVersion ?? null,
    skills: cache?.skills ?? [],
    loading: !cache,
  }
}
```

```js
export async function getSkillHomeCatalogVersion(serverOrigin) {
  return fetchSkillHomeJson(serverOrigin, '/api/v1/catalog/version')
}

export async function getSkillHomeSkillDetail(serverOrigin, namespace, name) {
  return fetchSkillHomeJson(serverOrigin, `/api/v1/skills/${encodeURIComponent(namespace)}/${encodeURIComponent(name)}`)
}
```

- [ ] **Step 4: Run the cache test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/skill-home-store-cache.test.mjs
```

Expected: PASS with cache normalization and refresh decisions covered.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/electron/state-model.mjs /mnt/d/code/soul-store/soul-desktop/electron/state.mjs /mnt/d/code/soul-store/soul-desktop/electron/cloud-manager.mjs /mnt/d/code/soul-store/soul-desktop/electron/main.mjs /mnt/d/code/soul-store/soul-desktop/electron/preload.mjs /mnt/d/code/soul-store/soul-desktop/src/desktop/api/desktop.ts /mnt/d/code/soul-store/soul-desktop/src/desktop/types.ts /mnt/d/code/soul-store/soul-desktop/tests/skill-home-store-cache.test.mjs
git commit -m "feat: add desktop skill-home catalog cache"
```

### Task 2: Add Pure Skills Center Aggregation Helpers

**Files:**
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/skills/skills-center-model.mjs`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-skills-center-model.test.mjs`

- [ ] **Step 1: Write the failing model tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'

import {
  aggregateRuntimeSkillsBySlug,
  mergeStoreSkillsWithInstalledState,
} from '../src/desktop/skills/skills-center-model.mjs'

test('runtime entries aggregate multiple paths under one slug', () => {
  const aggregated = aggregateRuntimeSkillsBySlug([
    { slug: '@demo/test', path: '/workspace/skills/test' },
    { slug: '@demo/test', path: '/managed/skills/test' },
  ])

  assert.equal(aggregated[0].paths.length, 2)
})

test('store rows are marked installed when runtime contains the same slug', () => {
  const rows = mergeStoreSkillsWithInstalledState(
    [{ slug: '@demo/test', namespace: 'demo', name: 'test' }],
    new Set(['@demo/test']),
  )

  assert.equal(rows[0].installed, true)
})
```

- [ ] **Step 2: Run the model test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-skills-center-model.test.mjs
```

Expected: FAIL because the helper module does not exist yet.

- [ ] **Step 3: Implement the minimal aggregation helpers**

```js
export function aggregateRuntimeSkillsBySlug(entries = []) {
  const map = new Map()
  for (const entry of entries) {
    const current = map.get(entry.slug) || { slug: entry.slug, paths: [], sourceScopes: new Set() }
    current.paths.push(entry.path)
    current.sourceScopes.add(entry.scope || 'workspace')
    map.set(entry.slug, current)
  }
  return [...map.values()].map((item) => ({ ...item, sourceScopes: [...item.sourceScopes] }))
}

export function mergeStoreSkillsWithInstalledState(skills = [], installedSlugs = new Set()) {
  return skills.map((skill) => ({
    ...skill,
    installed: installedSlugs.has(skill.slug),
  }))
}
```

- [ ] **Step 4: Run the model test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-skills-center-model.test.mjs
```

Expected: PASS with slug aggregation and installed badge rules covered.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/skills/skills-center-model.mjs /mnt/d/code/soul-store/soul-desktop/tests/desktop-skills-center-model.test.mjs
git commit -m "feat: add desktop skills center model helpers"
```

### Task 3: Rebuild DesktopSkillsView as a Dense Two-List Workbench

**Files:**
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillsCenterRow.vue`
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillDetailDrawer.vue`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopSkillsView.vue`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-skills-view-structure.test.mjs`

- [ ] **Step 1: Write the failing structure tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('skills center only exposes installed and store tabs', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /已安装/)
  assert.match(source, /Skill 商店/)
  assert.doesNotMatch(source, /已启用|Mismatch|检查并启用/)
})

test('skills center uses compact row components and a right detail drawer', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /DesktopSkillsCenterRow/)
  assert.match(source, /DesktopSkillDetailDrawer/)
  assert.match(source, /skills-toolbar/)
  assert.match(source, /skills-list-row/)
})
```

- [ ] **Step 2: Run the structure test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-skills-view-structure.test.mjs
```

Expected: FAIL because the view still renders catalog/enabled/mismatch cards.

- [ ] **Step 3: Implement the dense workbench UI**

```vue
<template>
  <section class="skills-shell">
    <header class="skills-toolbar">
      <div class="skills-toolbar-tabs">...</div>
      <NInput v-model:value="searchQuery" size="small" />
      <NSelect v-model:value="selectedCategory" size="small" />
    </header>

    <div class="skills-list">
      <DesktopSkillsCenterRow
        v-for="item in visibleRows"
        :key="item.key"
        :item="item"
        :view="activeView"
        @details="openDetail(item)"
        @install="void installStoreSkill(item)"
      />
    </div>

    <DesktopSkillDetailDrawer
      :visible="detailVisible"
      :item="selectedDetail"
      :loading="detailLoading"
      @close="closeDetail()"
    />
  </section>
</template>
```

- [ ] **Step 4: Run the structure test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-skills-view-structure.test.mjs
```

Expected: PASS with only two tabs, dense rows, and drawer structure in place.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillsCenterRow.vue /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillDetailDrawer.vue /mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopSkillsView.vue /mnt/d/code/soul-store/soul-desktop/tests/desktop-skills-view-structure.test.mjs
git commit -m "feat: rebuild desktop skills center ui"
```

### Task 4: Add Skill Home Install and Uninstall via Runtime Workspace Sync

**Files:**
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/schemas/openclaw_runtime.py`
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/api/openclaw_files.py`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/cloud-manager.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/main.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/preload.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/api/desktop.ts`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/types.ts`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillDetailDrawer.vue`
- Test: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_skill_home_install.py`

- [ ] **Step 1: Write the failing install/uninstall API tests**

```python
def test_install_skill_home_bundle_writes_workspace_skill(monkeypatch, db_session, instance):
    response = client.post(
        f"/api/v1/openclaw/{instance.id}/runtime-skills/install-from-url",
        json={
            "download_url": "https://example.test/skill-home/api/v1/download/demo/test/1.0.0",
            "namespace": "demo",
            "name": "test",
            "version": "1.0.0",
        },
    )

    assert response.status_code == 200
    assert response.json()["slug"] == "@demo/test"

def test_uninstall_workspace_skill_removes_runtime_directory(monkeypatch, db_session, instance):
    response = client.delete(f"/api/v1/openclaw/{instance.id}/runtime-skills/@demo%2Ftest")
    assert response.status_code == 200
```

- [ ] **Step 2: Run the install API test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
pytest -q tests/test_openclaw_skill_home_install.py
```

Expected: FAIL because the install-from-url and workspace uninstall endpoints do not exist yet.

- [ ] **Step 3: Implement runtime workspace install/uninstall**

```python
@router.post("/{instance_id}/runtime-skills/install-from-url", response_model=OpenClawRuntimeSkillEntry)
async def install_runtime_skill_from_url(...):
    bundle_bytes = await _download_skill_home_bundle(body.download_url)
    parsed = skill_bundle_service.parse_bundle_archive(bundle_bytes)
    slug = _resolve_bundle_slug(parsed)
    await _sync_bundle_to_workspace(instance, slug, parsed)
    return await _find_runtime_skill_entry(instance, slug)
```

```js
export async function installSkillHomeSkill(instanceId, payload) {
  return fetchJson(`/api/v1/openclaw/${requireInstanceId(instanceId)}/runtime-skills/install-from-url`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}
```

- [ ] **Step 4: Run the install API test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
pytest -q tests/test_openclaw_skill_home_install.py
```

Expected: PASS with bundle download, workspace sync, and uninstall removal covered.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soulstore-core/app/schemas/openclaw_runtime.py /mnt/d/code/soul-store/soulstore-core/app/api/openclaw_files.py /mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_skill_home_install.py /mnt/d/code/soul-store/soul-desktop/electron/cloud-manager.mjs /mnt/d/code/soul-store/soul-desktop/electron/main.mjs /mnt/d/code/soul-store/soul-desktop/electron/preload.mjs /mnt/d/code/soul-store/soul-desktop/src/desktop/api/desktop.ts /mnt/d/code/soul-store/soul-desktop/src/desktop/types.ts /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillDetailDrawer.vue
git commit -m "feat: install skill-home skills into runtime workspace"
```

### Task 5: Add Encrypted Instance Secret Env Storage and Drawer Configuration

**Files:**
- Create: `/mnt/d/code/soul-store/soulstore-core/app/services/openclaw_secret_env_service.py`
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/schemas/shell.py`
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/api/shells.py`
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/services/deploy_service.py`
- Modify: `/mnt/d/code/soul-store/soulstore-core/app/services/openclaw_config_service.py`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/types.ts`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/api/desktop.ts`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/cloud-manager.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/main.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/electron/preload.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillDetailDrawer.vue`
- Test: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_secret_env_service.py`

- [ ] **Step 1: Write the failing secret env tests**

```python
def test_secret_env_values_are_encrypted_at_rest(instance):
    saved = secret_env_svc.save_instance_secret_env(instance, {"OPENAI_API_KEY": "sk-test"})
    assert saved["OPENAI_API_KEY"]["has_value"] is True
    assert "sk-test" not in json.dumps(instance.settings or {})

def test_runtime_env_includes_decrypted_instance_secret_values(instance):
    runtime_config, runtime_env = deploy_service._build_runtime_config_artifacts(instance, generated_config={})
    assert runtime_env["OPENAI_API_KEY"] == "sk-test"
```

- [ ] **Step 2: Run the secret env test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
pytest -q tests/test_openclaw_secret_env_service.py
```

Expected: FAIL because there is no encrypted instance secret env service yet.

- [ ] **Step 3: Implement encrypted secret env storage and Desktop drawer integration**

```python
def save_instance_secret_env(instance, values: dict[str, str]) -> dict[str, SecretEnvState]:
    encrypted = {
        key: encrypt_credential(value)
        for key, value in values.items()
        if key and value
    }
    _save_secret_env_payload(instance, encrypted)
    return build_secret_env_state(instance, required_keys=values.keys())
```

```vue
<div v-for="item in missingEnvRows" :key="item.key" class="skills-env-row">
  <span>{{ item.key }}</span>
  <span>{{ item.hasValue ? '已配置' : '未配置' }}</span>
  <NButton size="tiny" tertiary @click="openEnvEditor(item.key)">
    {{ item.hasValue ? '重新设置' : '设置' }}
  </NButton>
</div>
```

- [ ] **Step 4: Run the secret env test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
pytest -q tests/test_openclaw_secret_env_service.py
```

Expected: PASS with encrypted storage, redacted response, and `runtime.env` injection covered.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soulstore-core/app/services/openclaw_secret_env_service.py /mnt/d/code/soul-store/soulstore-core/app/schemas/shell.py /mnt/d/code/soul-store/soulstore-core/app/api/shells.py /mnt/d/code/soul-store/soulstore-core/app/services/deploy_service.py /mnt/d/code/soul-store/soulstore-core/app/services/openclaw_config_service.py /mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_secret_env_service.py /mnt/d/code/soul-store/soul-desktop/src/desktop/types.ts /mnt/d/code/soul-store/soul-desktop/src/desktop/api/desktop.ts /mnt/d/code/soul-store/soul-desktop/electron/cloud-manager.mjs /mnt/d/code/soul-store/soul-desktop/electron/main.mjs /mnt/d/code/soul-store/soul-desktop/electron/preload.mjs /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopSkillDetailDrawer.vue
git commit -m "feat: add encrypted openclaw secret env settings"
```

### Task 6: Verify the End-to-End Skills Center Flow

**Files:**
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/skill-home-store-cache.test.mjs`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-skills-center-model.test.mjs`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-skills-view-structure.test.mjs`
- Test: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_skill_home_install.py`
- Test: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_secret_env_service.py`

- [ ] **Step 1: Run the Desktop test slice**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/skill-home-store-cache.test.mjs tests/desktop-skills-center-model.test.mjs tests/desktop-skills-view-structure.test.mjs
```

Expected: PASS with new store cache, model helpers, and UI structure covered.

- [ ] **Step 2: Run the Core test slice**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
pytest -q tests/test_openclaw_skill_home_install.py tests/test_openclaw_secret_env_service.py
```

Expected: PASS with runtime workspace install and encrypted env handling covered.

- [ ] **Step 3: Run a manual Desktop smoke in Windows dev mode**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
npm run desktop:dev:windows
```

Expected:

- 技能中心只剩 `已安装` 和 `Skill 商店`
- 有缓存时商店首屏直接显示旧列表
- 后台刷新不阻塞 UI
- 商店项能标 `已安装`
- 详情抽屉能展示依赖与环境变量状态
- `安装` 能让 runtime 列表刷新后出现该 skill

- [ ] **Step 4: Commit the verification-safe final state**

```bash
git add /mnt/d/code/soul-store
git commit -m "feat: redesign desktop skills center around skill-home"
```

## Execution Notes

- 优先按 Task 1 → 2 → 3 → 4 → 5 → 6 顺序执行。
- 如果要并行：
  - 一组执行 Task 1-3（Desktop 读路径与 UI）
  - 另一组执行 Task 4-5（Core 安装/secret env）
- 只有在 Task 4 的 install contract 确认采用“workspace skill 同步接口”前提下，Task 3 的 `安装` 按钮才应真正接线；否则保持禁用而不是假成功。
