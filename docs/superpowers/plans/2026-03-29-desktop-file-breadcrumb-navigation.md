# Desktop File Breadcrumb Navigation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为本地与远端文件预览统一实现顶部面包屑导航，支持按目录段展开级联文件树、远端缓存优先静默刷新，以及“先切 UI、旧文件后台保存、失败不回滚”的切换语义。

**Architecture:** 在工作区级新增统一文件导航控制器，接管 breadcrumb 路径、目录弹层、远端目录分支加载、预览快照注册，以及乐观文件切换。顶部展示通过共享 [DesktopFileBreadcrumbNavigator.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopFileBreadcrumbNavigator.vue) 完成；本地与远端预览只负责暴露当前草稿快照和具体保存能力，不再各自维护独立切换流程。

**Tech Stack:** Vue 3 `<script setup>`, TypeScript context definitions, `.mjs` workspace/controller utilities, Naive UI `NCascader`, `node:test` 逻辑测试与 source-structure 测试

---

## File Structure

- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/utils/file-breadcrumbs.mjs`
  负责 breadcrumb 路径分段、目录根隐藏、目录段 metadata 生成等纯函数。
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/file-navigation.mjs`
  负责统一文件导航控制器、目录弹层状态、预览快照注册、乐观切换与后台保存协调。
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopFileBreadcrumbNavigator.vue`
  负责渲染 breadcrumb、目录段交互、级联树展示，以及待处理 warning 展示。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/context.ts`
  扩展 `DesktopWorkspaceContextValue`，把文件导航控制器公开给 files/workbench/collaborate/pane 共用。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
  创建工作区级导航控制器并 `provide` 给整个工作区子树。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopPreviewPane.vue`
  用共享 breadcrumb 替换标题文本，并向导航控制器注册本地预览快照与后台保存入口。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`
  移除顶部私有快速切换 cascader，改用共享 breadcrumb，并向导航控制器注册远端预览快照与冲突感知保存入口。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue`
  左侧文件树选择与预览内跳转统一改走导航控制器。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue`
  split/file 模式的树选择、协作跳转与预览跳转统一改走导航控制器。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceCollaborateView.vue`
  协作区 `open-file` 入口改为通过导航控制器切换，避免绕过保存与 pending 状态。
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/file-breadcrumbs.test.mjs`
  测试 breadcrumb 纯函数。
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/file-navigation-controller.test.mjs`
  测试乐观切换、后台保存失败、preview snapshot 注册。
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/file-navigation-remote-cache.test.mjs`
  测试远端目录“缓存优先 + 静默刷新 + 分支替换”。
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-file-breadcrumb-ui.test.mjs`
  测试 breadcrumb 组件与两类 preview pane 的接线结构。
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-file-navigation-entrypoints.test.mjs`
  测试 files/workbench/collaborate 三个入口都已切到统一导航动作。

### Task 1: Add Pure Breadcrumb Path Helpers

**Files:**
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/utils/file-breadcrumbs.mjs`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/file-breadcrumbs.test.mjs`

- [ ] **Step 1: Write the failing breadcrumb helper tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildFileBreadcrumbSegments,
  getBreadcrumbDirectorySegments,
  getBreadcrumbFileLabel,
} from '../src/desktop/utils/file-breadcrumbs.mjs'

test('buildFileBreadcrumbSegments hides the workspace root and preserves nested folders', () => {
  assert.deepEqual(
    buildFileBreadcrumbSegments('src/desktop/components/DesktopPreviewPane.vue'),
    [
      { kind: 'dir', label: 'src', relativePath: 'src' },
      { kind: 'dir', label: 'desktop', relativePath: 'src/desktop' },
      { kind: 'dir', label: 'components', relativePath: 'src/desktop/components' },
      { kind: 'file', label: 'DesktopPreviewPane.vue', relativePath: 'src/desktop/components/DesktopPreviewPane.vue' },
    ],
  )
})

test('getBreadcrumbDirectorySegments returns no virtual root segment for root-level files', () => {
  assert.deepEqual(getBreadcrumbDirectorySegments('README.md'), [])
  assert.equal(getBreadcrumbFileLabel('README.md'), 'README.md')
})
```

- [ ] **Step 2: Run the helper test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/file-breadcrumbs.test.mjs
```

Expected: FAIL with `ERR_MODULE_NOT_FOUND` or missing exports.

- [ ] **Step 3: Implement the minimal pure breadcrumb helpers**

```js
export function buildFileBreadcrumbSegments(relativePath) {
  const parts = String(relativePath || '').split('/').filter(Boolean)
  return parts.map((part, index) => ({
    kind: index === parts.length - 1 ? 'file' : 'dir',
    label: part,
    relativePath: parts.slice(0, index + 1).join('/'),
  }))
}

export function getBreadcrumbDirectorySegments(relativePath) {
  return buildFileBreadcrumbSegments(relativePath).filter((segment) => segment.kind === 'dir')
}

export function getBreadcrumbFileLabel(relativePath) {
  return buildFileBreadcrumbSegments(relativePath).at(-1)?.label || ''
}
```

- [ ] **Step 4: Run the helper test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/file-breadcrumbs.test.mjs
```

Expected: PASS with the helper suite green.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/utils/file-breadcrumbs.mjs /mnt/d/code/soul-store/soul-desktop/tests/file-breadcrumbs.test.mjs
git commit -m "feat: add desktop file breadcrumb helpers"
```

### Task 2: Build the Workspace File Navigation Controller

**Files:**
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/file-navigation.mjs`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/context.ts`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceView.vue`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/file-navigation-controller.test.mjs`

- [ ] **Step 1: Write the failing controller tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'

import { createDesktopFileNavigationController } from '../src/desktop/workspace/file-navigation.mjs'

test('controller switches selection immediately and saves outgoing dirty snapshot in background', async () => {
  const updates = []
  let saved = 0
  const controller = createDesktopFileNavigationController({
    isRemote: false,
    notifySaveFailure: () => {},
    getWorkspaceState: () => ({ openTabs: ['src/old.ts'], activeTab: 'src/old.ts' }),
    persistWorkspaceState: (patch) => updates.push(patch),
    updateSelectedEntry: (entry) => updates.push({ selectedEntry: entry?.relativePath || null }),
  })

  controller.registerPreviewSource(() => ({
    relativePath: 'src/old.ts',
    dirty: true,
    saveInBackground: async () => {
      saved += 1
    },
  }))

  await controller.openEntry({
    key: 'src/new.ts',
    name: 'new.ts',
    relativePath: 'src/new.ts',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'typescript',
  })

  assert.equal(controller.currentPath.value, 'src/new.ts')
  assert.equal(saved, 1)
  assert.deepEqual(updates[0], {
    selectedFile: 'src/new.ts',
    activeTab: 'src/new.ts',
    openTabs: ['src/old.ts', 'src/new.ts'],
  })
})

test('controller keeps the new file active when background save fails', async () => {
  const failures = []
  const controller = createDesktopFileNavigationController({
    isRemote: true,
    notifySaveFailure: (payload) => failures.push(payload),
    getWorkspaceState: () => ({ openTabs: ['notes/todo.md'], activeTab: 'notes/todo.md' }),
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
  })

  controller.registerPreviewSource(() => ({
    relativePath: 'notes/todo.md',
    dirty: true,
    draft: 'dirty draft',
    saveInBackground: async () => {
      throw new Error('remote conflict')
    },
  }))

  await controller.openEntry({
    key: 'notes/done.md',
    name: 'done.md',
    relativePath: 'notes/done.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  })

  assert.equal(controller.currentPath.value, 'notes/done.md')
  assert.equal(controller.pendingSaveFailures.value['notes/todo.md']?.message, 'remote conflict')
  assert.equal(failures.length, 1)
})
```

- [ ] **Step 2: Run the controller test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/file-navigation-controller.test.mjs
```

Expected: FAIL because the controller module and API do not exist yet.

- [ ] **Step 3: Implement the minimal controller and context wiring**

```js
import { computed, ref, shallowRef } from 'vue'
import { buildFileBreadcrumbSegments } from '../utils/file-breadcrumbs.mjs'

export const DesktopFileNavigationContextKey = Symbol('DesktopFileNavigationContext')

export function createDesktopFileNavigationController(options) {
  const currentEntry = shallowRef(null)
  const currentPath = ref(null)
  const previewSource = shallowRef(null)
  const pendingSaveFailures = ref({})

  function buildNextWorkspaceFileState(relativePath) {
    const currentState = options.getWorkspaceState?.() || {}
    const existingOpenTabs = Array.isArray(currentState.openTabs) ? currentState.openTabs : []
    return {
      selectedFile: relativePath,
      activeTab: relativePath,
      openTabs: relativePath
        ? Array.from(new Set([...existingOpenTabs, relativePath]))
        : existingOpenTabs,
    }
  }

  function clearPendingSaveFailure(relativePath) {
    if (!relativePath || !pendingSaveFailures.value[relativePath]) return
    const next = { ...pendingSaveFailures.value }
    delete next[relativePath]
    pendingSaveFailures.value = next
  }

  async function openEntry(entry) {
    const outgoing = previewSource.value?.()
    currentEntry.value = entry
    currentPath.value = entry?.relativePath || null
    options.updateSelectedEntry(entry)
    options.persistWorkspaceState(buildNextWorkspaceFileState(entry?.relativePath || null))
    if (outgoing?.dirty) {
      void saveOutgoingSnapshot(outgoing)
    }
  }

  async function openRelativePath(relativePath) {
    const normalizedPath = String(relativePath || '').replace(/^\/+/, '')
    if (!normalizedPath) return false
    const name = normalizedPath.split('/').filter(Boolean).pop() || normalizedPath
    await openEntry({
      key: normalizedPath,
      name,
      relativePath: normalizedPath,
      isDir: false,
      size: 0,
      updatedAt: '',
      previewKind: options.inferPreviewKind?.(name) || 'text',
    })
    return true
  }

  async function saveOutgoingSnapshot(snapshot) {
    try {
      await snapshot.saveInBackground()
      clearPendingSaveFailure(snapshot.relativePath)
    } catch (error) {
      const message = error instanceof Error ? error.message : '保存失败'
      pendingSaveFailures.value = {
        ...pendingSaveFailures.value,
        [snapshot.relativePath]: { message, draftSnapshot: snapshot.draft || '' },
      }
      options.notifySaveFailure({ relativePath: snapshot.relativePath, message })
    }
  }

  return {
    currentEntry,
    currentPath,
    pendingSaveFailures,
    breadcrumbSegments: computed(() => buildFileBreadcrumbSegments(currentPath.value || '')),
    registerPreviewSource(factory) {
      previewSource.value = factory
      return () => {
        if (previewSource.value === factory) previewSource.value = null
      }
    },
    openEntry,
    openRelativePath,
  }
}
```

- [ ] **Step 4: Update the workspace context and provide the controller**

```ts
export interface DesktopWorkspaceContextValue {
  // ...
  fileNavigation: DesktopFileNavigationController
}
```

```ts
const fileNavigation = createDesktopFileNavigationController({
  isRemote: isRemoteWorkspace.value,
  getWorkspaceState: () => workspaceState.value,
  inferPreviewKind: guessPreviewKindFromPath,
  notifySaveFailure: ({ message }) => window.dispatchEvent(new CustomEvent('desktop-toast-error', { detail: message })),
  persistWorkspaceState,
  updateSelectedEntry,
})

provide(DesktopWorkspaceContextKey, {
  // ...
  fileNavigation,
})
```

- [ ] **Step 5: Run the controller test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/file-navigation-controller.test.mjs
```

Expected: PASS with optimistic switch and failure retention covered.

- [ ] **Step 6: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/file-navigation.mjs /mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/context.ts /mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceView.vue /mnt/d/code/soul-store/soul-desktop/tests/file-navigation-controller.test.mjs
git commit -m "feat: add workspace file navigation controller"
```

### Task 3: Add Remote Cache-First Branch Loading

**Files:**
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/file-navigation.mjs`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/file-navigation-remote-cache.test.mjs`

- [ ] **Step 1: Write the failing remote cache tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'

import { createDesktopFileNavigationController } from '../src/desktop/workspace/file-navigation.mjs'

test('remote directory popover hydrates from cache before revalidating the branch', async () => {
  const events = []
  const controller = createDesktopFileNavigationController({
    isRemote: true,
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    listDirectory: async () => [
      { key: 'src/new.ts', name: 'new.ts', relativePath: 'src/new.ts', isDir: false, size: 0, updatedAt: '', previewKind: 'typescript' },
    ],
    getCachedDirectory: async () => ({
      items: [
        { key: 'src/old.ts', name: 'old.ts', relativePath: 'src/old.ts', isDir: false, size: 0, updatedAt: '', previewKind: 'typescript' },
      ],
      fingerprint: 'cached',
    }),
    onDirectoryState: (payload) => events.push(payload),
  })

  await controller.openDirectoryPopover('src')

  assert.equal(controller.breadcrumbPopover.value.rootPath, 'src')
  assert.equal(controller.getPopoverOptions('src')[0].relativePath, 'src/old.ts')
  await Promise.resolve()
  assert.equal(controller.getPopoverOptions('src')[0].relativePath, 'src/new.ts')
  assert.equal(events[0].status, 'cached')
  assert.equal(events.at(-1).status, 'fresh')
})
```

- [ ] **Step 2: Run the remote cache test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/file-navigation-remote-cache.test.mjs
```

Expected: FAIL because popover cache state and branch replacement APIs are missing.

- [ ] **Step 3: Implement cache-first popover state and branch replacement**

```js
const breadcrumbPopover = ref({
  visible: false,
  rootPath: null,
  status: 'idle',
})
const popoverOptionsByRoot = ref({})

async function openDirectoryPopover(rootPath) {
  breadcrumbPopover.value = { visible: true, rootPath, status: 'loading' }

  if (options.isRemote) {
    const cached = await options.getCachedDirectory?.(rootPath)
    if (cached?.items?.length) {
      popoverOptionsByRoot.value = {
        ...popoverOptionsByRoot.value,
        [rootPath]: cached.items,
      }
      breadcrumbPopover.value = { visible: true, rootPath, status: 'cached' }
    }
  }

  void revalidateDirectory(rootPath)
}

async function revalidateDirectory(rootPath) {
  try {
    const items = await options.listDirectory(rootPath)
    popoverOptionsByRoot.value = {
      ...popoverOptionsByRoot.value,
      [rootPath]: items,
    }
    breadcrumbPopover.value = { visible: true, rootPath, status: 'fresh' }
  } catch (error) {
    if (popoverOptionsByRoot.value[rootPath]) {
      breadcrumbPopover.value = { visible: true, rootPath, status: 'error' }
      return
    }
    throw error
  }
}
```

- [ ] **Step 4: Run the remote cache test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/file-navigation-remote-cache.test.mjs
```

Expected: PASS with cache-first hydration and fresh replacement covered.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/workspace/file-navigation.mjs /mnt/d/code/soul-store/soul-desktop/tests/file-navigation-remote-cache.test.mjs
git commit -m "feat: add cache-first breadcrumb directory loading"
```

### Task 4: Build the Shared Breadcrumb Navigator Component

**Files:**
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopFileBreadcrumbNavigator.vue`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-file-breadcrumb-ui.test.mjs`

- [ ] **Step 1: Write the failing source-structure tests for the shared component**

```js
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('breadcrumb navigator renders directory segments as buttons and files as terminal labels', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileBreadcrumbNavigator.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /defineProps<\\{/)
  assert.match(source, /segments: .*\\[]/)
  assert.match(source, /segment\\.kind === 'dir'/)
  assert.match(source, /NCascader/)
  assert.match(source, /@update:value=\"\\(value, option\\) => \\{ void handleSelect\\(value, option\\) \\}\"/)
  assert.match(source, /pendingSaveFailures/)
})
```

- [ ] **Step 2: Run the UI structure test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-file-breadcrumb-ui.test.mjs
```

Expected: FAIL because the shared breadcrumb component does not exist yet.

- [ ] **Step 3: Implement the breadcrumb navigator**

```vue
<script setup lang="ts">
import { computed } from 'vue'
import { NCascader, NSpin, NTooltip } from 'naive-ui'

const props = defineProps<{
  segments: Array<{ kind: 'dir' | 'file'; label: string; relativePath: string }>
  popoverRootPath: string | null
  popoverStatus: 'idle' | 'loading' | 'cached' | 'fresh' | 'error'
  popoverOptions: Array<Record<string, unknown>>
  pendingSaveFailures: Record<string, { message: string }>
}>()

const emit = defineEmits<{
  (e: 'open-directory', path: string): void
  (e: 'select-file', path: string): void
}>()
</script>
```

```vue
<template>
  <div class="desktop-file-breadcrumb flex min-w-0 items-center gap-1.5">
    <template v-for="segment in segments" :key="segment.relativePath">
      <button
        v-if="segment.kind === 'dir'"
        type="button"
        class="desktop-file-breadcrumb__segment"
        @click="emit('open-directory', segment.relativePath)"
      >
        {{ segment.label }}
      </button>
      <span v-else class="desktop-file-breadcrumb__current">{{ segment.label }}</span>
    </template>
    <NCascader ... />
  </div>
</template>
```

- [ ] **Step 4: Run the UI structure test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-file-breadcrumb-ui.test.mjs
```

Expected: PASS with the shared component structure covered.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopFileBreadcrumbNavigator.vue /mnt/d/code/soul-store/soul-desktop/tests/desktop-file-breadcrumb-ui.test.mjs
git commit -m "feat: add shared desktop file breadcrumb navigator"
```

### Task 5: Integrate Local and Remote Preview Panes with Snapshot Registration

**Files:**
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopPreviewPane.vue`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-file-breadcrumb-ui.test.mjs`

- [ ] **Step 1: Extend the source-structure test to cover both preview panes**

```js
test('local and remote preview panes both use the shared breadcrumb navigator and register navigation snapshots', async () => {
  const localPreview = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )
  const remotePreview = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(localPreview, /import DesktopFileBreadcrumbNavigator from '.\\/DesktopFileBreadcrumbNavigator\\.vue'/)
  assert.match(localPreview, /context\\.fileNavigation\\.registerPreviewSource/)
  assert.match(localPreview, /desktop-file-preview-toolbar[\\s\\S]*DesktopFileBreadcrumbNavigator/)

  assert.match(remotePreview, /import DesktopFileBreadcrumbNavigator from '.\\/DesktopFileBreadcrumbNavigator\\.vue'/)
  assert.match(remotePreview, /context\\.fileNavigation\\.registerPreviewSource/)
  assert.match(remotePreview, /DesktopFileBreadcrumbNavigator/)
  assert.doesNotMatch(remotePreview, /fileCascaderVisible/)
  assert.doesNotMatch(remotePreview, /handleFileCascaderLoad/)
  assert.doesNotMatch(remotePreview, /openFileCascader/)
})
```

- [ ] **Step 2: Run the UI structure test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-file-breadcrumb-ui.test.mjs
```

Expected: FAIL because both panes still use their old title/header logic.

- [ ] **Step 3: Replace the title area in the local preview pane**

```ts
const context = useDesktopWorkspaceContext()

const unregisterNavigationPreview = context.fileNavigation.registerPreviewSource(() => ({
  relativePath: activeTab.value?.filePath || null,
  dirty: Boolean(activeTab.value?.dirty),
  draft: activeTab.value?.draft || '',
  saveInBackground: () => saveFile({ silent: true }),
}))
```

```vue
<DesktopFileBreadcrumbNavigator
  :segments="context.fileNavigation.breadcrumbSegments.value"
  :popover-root-path="context.fileNavigation.breadcrumbPopover.value.rootPath"
  :popover-status="context.fileNavigation.breadcrumbPopover.value.status"
  :popover-options="context.fileNavigation.getPopoverOptions(context.fileNavigation.breadcrumbPopover.value.rootPath)"
  :pending-save-failures="context.fileNavigation.pendingSaveFailures.value"
  @open-directory="(path) => { void context.fileNavigation.openDirectoryPopover(path) }"
  @select-file="(path) => { void context.fileNavigation.openRelativePath(path) }"
/>
```

- [ ] **Step 4: Replace the remote private cascader with the shared breadcrumb navigator**

```ts
const unregisterNavigationPreview = context.fileNavigation.registerPreviewSource(() => ({
  relativePath: props.entry?.relativePath || null,
  dirty: Boolean(isDirty.value),
  draft: draft.value,
  saveInBackground: () => saveFile({ silent: true }),
  conflict: saveConflict.value?.conflict || false,
}))
```

Expected implementation notes:
- 删除 `fileCascaderVisible/fileCascaderLoading/fileCascaderOptions/handleFileCascaderLoad/openFileCascader/handleFileCascaderUpdate` 这一整组私有状态。
- 保留 rename、浏览器模式、HTML 预览、PDF/媒体工具栏行为不变。
- `saveFile({ silent: true })` 继续沿用当前远端冲突提示文案，但失败要同时进入 `pendingSaveFailures`。

- [ ] **Step 5: Run the UI structure test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-file-breadcrumb-ui.test.mjs
```

Expected: PASS with both preview panes on the shared breadcrumb path.

- [ ] **Step 6: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopPreviewPane.vue /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue /mnt/d/code/soul-store/soul-desktop/tests/desktop-file-breadcrumb-ui.test.mjs
git commit -m "feat: integrate file breadcrumb into preview panes"
```

### Task 6: Migrate All File-Opening Entrypoints to the Controller

**Files:**
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceCollaborateView.vue`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-file-navigation-entrypoints.test.mjs`

- [ ] **Step 1: Write the failing entrypoint wiring tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('workspace file-opening entrypoints route through the shared file navigation controller', async () => {
  const filesView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )
  const collaborateView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceCollaborateView.vue', import.meta.url),
    'utf8',
  )

  assert.match(filesView, /context\\.fileNavigation\\.openEntry/)
  assert.doesNotMatch(filesView, /previewPaneRef\\.value\\?\\.save\\?\\(\\{ silent: true \\}\\)/)

  assert.match(workbenchView, /context\\.fileNavigation\\.openEntry/)
  assert.match(workbenchView, /context\\.fileNavigation\\.openRelativePath/)
  assert.doesNotMatch(workbenchView, /previewPaneRef\\.value\\?\\.save\\?\\(\\{ silent: true \\}\\)/)

  assert.match(collaborateView, /context\\.fileNavigation\\.openRelativePath/)
  assert.doesNotMatch(collaborateView, /context\\.updateSelectedEntry\\(nextEntry\\)/)
})
```

- [ ] **Step 2: Run the entrypoint test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-file-navigation-entrypoints.test.mjs
```

Expected: FAIL because all three views still perform manual save-then-switch logic.

- [ ] **Step 3: Replace files/workbench selection handlers with controller actions**

```ts
async function handleSelected(entry) {
  const previousSelectionPath = context.selectedEntry.value?.relativePath || null
  const opened = await context.fileNavigation.openEntry(entry)
  if (!opened) {
    await fileTreeRef.value?.syncSelection?.(previousSelectionPath)
  }
}

async function openRelativePathFromPreview(relativePath) {
  await context.fileNavigation.openRelativePath(relativePath)
}
```

Expected implementation notes:
- `DesktopWorkspaceFilesView.vue` 和 `DesktopWorkspaceWorkbenchView.vue` 的树选中、preview 内跳转、协作跳转统一用 `context.fileNavigation`。
- 对于树选中回滚，只在“目标文件本身读取失败”这类真正未切换成功的场景回滚树选择；后台保存失败不回滚。

- [ ] **Step 4: Replace collaborate-only file opening with controller navigation**

```ts
function openFileFromCollaborate(relativePath: string) {
  void context.fileNavigation.openRelativePath(relativePath, {
    ensureOpenTab: true,
    navigateTo: `/desktop/workspaces/${workspace.value?.workspaceId}/files`,
  })
}
```

Expected implementation notes:
- 协作区入口不再手动 `persistWorkspaceState({ selectedFile, activeTab, openTabs })`。
- 路由跳转仍保留，但切换语义由控制器统一负责。

- [ ] **Step 5: Run the entrypoint wiring test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-file-navigation-entrypoints.test.mjs
```

Expected: PASS with files/workbench/collaborate all aligned.

- [ ] **Step 6: Run the full focused verification**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/file-breadcrumbs.test.mjs tests/file-navigation-controller.test.mjs tests/file-navigation-remote-cache.test.mjs tests/desktop-file-breadcrumb-ui.test.mjs tests/desktop-file-navigation-entrypoints.test.mjs tests/remote-file-tree-local-cache.test.mjs
```

Expected: PASS with the new breadcrumb/navigation suite green and the existing remote cache regression still green.

- [ ] **Step 7: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue /mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceWorkbenchView.vue /mnt/d/code/soul-store/soul-desktop/src/desktop/views/DesktopWorkspaceCollaborateView.vue /mnt/d/code/soul-store/soul-desktop/tests/desktop-file-navigation-entrypoints.test.mjs
git commit -m "feat: route workspace file opening through navigation controller"
```
