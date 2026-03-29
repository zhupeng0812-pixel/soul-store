# Desktop Global Upload Progress Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 `desktop` 上传进度统一显示为标题栏下方的一条全局顶部进度带，只显示最新一条任务，同时保持现有上传行为完全不变。

**Architecture:** 保留 [useDesktopInlineUploadBar.ts](/mnt/d/code/soul-store/soul-desktop/src/desktop/composables/useDesktopInlineUploadBar.ts) 的组件级上传 ownership，不迁移 `runUpload()` 和 `cancel()`。新增一个 display-only 协调器，聚合多个本地上传条状态，选出“最新可见任务”供 [DesktopLayout.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue) 渲染顶部进度带；聊天面板和文件树仅把自己的本地展示快照注册到协调器。

**Tech Stack:** Vue 3 `<script setup>`, TypeScript composables/injection keys, Naive UI, `node:test` source/logic tests

---

## File Structure

- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/layout/upload-display.mjs`
  负责 display-only 协调器、InjectionKey、`useDesktopUploadDisplay()` hook，以及“当前顶部应显示哪一条”的选择逻辑。
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/composables/useDesktopUploadDisplaySource.ts`
  负责把某个组件本地 `uploadBar.state` 同步到 layout 级展示协调器，并在组件卸载时注销。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue`
  提供展示协调器，并在标题栏下方渲染唯一的顶部上传进度带。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopInlineUploadBar.vue`
  从胶囊型局部浮条改为顶部带状型进度条；取消按钮默认隐藏，仅 hover 时淡入。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`
  移除局部上传条渲染，改为注册本地上传状态到展示协调器。
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue`
  移除局部上传条渲染，改为注册本地上传状态到展示协调器。
- Create: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-upload-display.test.mjs`
  负责测试 display-only 协调器的“最新可见任务优先”和取消路由逻辑。
- Create: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-global-upload-progress-ui.test.mjs`
  负责测试 layout 顶部宿主和进度条视觉结构。
- Create: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-upload-display-sources.test.mjs`
  负责测试聊天面板、文件树已接入展示协调器并移除局部条。

### Task 1: Add a Display-Only Upload Registry

**Files:**
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/layout/upload-display.mjs`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-upload-display.test.mjs`

- [ ] **Step 1: Write the failing registry tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'

import {
  createDesktopUploadDisplayRegistry,
} from '../src/desktop/layout/upload-display.mjs'

test('registry selects the newest visible upload source', () => {
  const registry = createDesktopUploadDisplayRegistry()

  registry.upsert('file-tree', {
    visible: true,
    progress: 0.2,
    finalizing: false,
    startedAt: 10,
    cancel: async () => {},
  })
  registry.upsert('assistant', {
    visible: true,
    progress: 0.5,
    finalizing: false,
    startedAt: 20,
    cancel: async () => {},
  })

  assert.equal(registry.current.value?.sourceId, 'assistant')
  assert.equal(registry.current.value?.progress, 0.5)
})

test('registry falls back to the next newest visible source when the latest disappears', () => {
  const registry = createDesktopUploadDisplayRegistry()

  registry.upsert('file-tree', { visible: true, progress: 0.2, finalizing: false, startedAt: 10, cancel: async () => {} })
  registry.upsert('assistant', { visible: true, progress: 0.5, finalizing: false, startedAt: 20, cancel: async () => {} })
  registry.remove('assistant')

  assert.equal(registry.current.value?.sourceId, 'file-tree')
})

test('registry forwards cancel to the currently displayed source', async () => {
  let canceled = 0
  const registry = createDesktopUploadDisplayRegistry()

  registry.upsert('assistant', {
    visible: true,
    progress: 0.4,
    finalizing: false,
    startedAt: 30,
    cancel: async () => {
      canceled += 1
    },
  })

  await registry.cancelCurrent()
  assert.equal(canceled, 1)
})
```

- [ ] **Step 2: Run the registry test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-upload-display.test.mjs
```

Expected: FAIL with `ERR_MODULE_NOT_FOUND`, missing export, or undefined registry API.

- [ ] **Step 3: Implement the minimal display-only registry**

```js
import { computed, inject, shallowRef } from 'vue'

export function createDesktopUploadDisplayRegistry() {
  const entries = shallowRef(new Map())

  const current = computed(() =>
    [...entries.value.values()]
      .filter((entry) => entry.visible)
      .sort((left, right) => right.startedAt - left.startedAt)[0] ?? null,
  )

  function upsert(sourceId, entry) {
    const next = new Map(entries.value)
    next.set(sourceId, { sourceId, ...entry })
    entries.value = next
  }

  function remove(sourceId) {
    const next = new Map(entries.value)
    next.delete(sourceId)
    entries.value = next
  }

  async function cancelCurrent() {
    await current.value?.cancel?.()
  }

  return { current, upsert, remove, cancelCurrent }
}

export const DesktopUploadDisplayContextKey = Symbol('DesktopUploadDisplayContext')

export function useDesktopUploadDisplay() {
  const context = inject(DesktopUploadDisplayContextKey, null)
  if (!context) throw new Error('DesktopUploadDisplayContext is not available')
  return context
}
```

- [ ] **Step 4: Run the registry test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-upload-display.test.mjs
```

Expected: PASS with `3/3` tests passing.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/layout/upload-display.mjs /mnt/d/code/soul-store/soul-desktop/tests/desktop-upload-display.test.mjs
git commit -m "feat: add desktop upload display registry"
```

### Task 2: Render the Global Top Upload Ribbon in Layout

**Files:**
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopInlineUploadBar.vue`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-global-upload-progress-ui.test.mjs`

- [ ] **Step 1: Write the failing layout/UI structure tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop layout renders a single global upload bar host below the titlebar', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopLayout.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import DesktopInlineUploadBar from '.\\/DesktopInlineUploadBar\\.vue'/)
  assert.match(source, /createDesktopUploadDisplayRegistry\(/)
  assert.match(source, /provide\\(DesktopUploadDisplayContextKey, uploadDisplay\\)/)
  assert.match(source, /desktop-shell-upload-progress/)
  assert.match(source, /@cancel=\"void uploadDisplay\\.cancelCurrent\\(\\)\"/)
})

test('inline upload bar uses the full-width top-ribbon style and hover-only cancel affordance', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopInlineUploadBar.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /width: 100%;/)
  assert.match(source, /height: 10px;/)
  assert.match(source, /opacity: 0;/)
  assert.match(source, /pointer-events: none;/)
  assert.match(source, /desktop-inline-upload-bar:hover \\.desktop-inline-upload-bar__cancel/)
})
```

- [ ] **Step 2: Run the UI structure test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-global-upload-progress-ui.test.mjs
```

Expected: FAIL because the layout host and top-ribbon CSS are not in place yet.

- [ ] **Step 3: Implement the global layout host and the top-ribbon visuals**

```vue
<script setup lang="ts">
import DesktopInlineUploadBar from './DesktopInlineUploadBar.vue'
import {
  DesktopUploadDisplayContextKey,
  createDesktopUploadDisplayRegistry,
} from '../layout/upload-display.mjs'

const uploadDisplay = createDesktopUploadDisplayRegistry()

provide(DesktopUploadDisplayContextKey, uploadDisplay)
</script>

<template>
  <div class="desktop-shell">
    <div class="titlebar">...</div>
    <div
      v-if="uploadDisplay.current.value?.visible"
      class="desktop-shell-upload-progress"
      style="-webkit-app-region: no-drag"
    >
      <DesktopInlineUploadBar
        :visible="uploadDisplay.current.value.visible"
        :progress="uploadDisplay.current.value.progress"
        :finalizing="uploadDisplay.current.value.finalizing"
        @cancel="void uploadDisplay.cancelCurrent()"
      />
    </div>
    <div class="desktop-shell-body">...</div>
  </div>
</template>
```

```css
.desktop-inline-upload-bar {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 8px;
  padding: 0 8px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  box-shadow: none;
}

.desktop-inline-upload-bar__track {
  height: 10px;
}

.desktop-inline-upload-bar__cancel {
  opacity: 0;
  pointer-events: none;
}

.desktop-inline-upload-bar:hover .desktop-inline-upload-bar__cancel,
.desktop-inline-upload-bar:focus-within .desktop-inline-upload-bar__cancel {
  opacity: 0.72;
  pointer-events: auto;
}
```

- [ ] **Step 4: Run the UI structure test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-global-upload-progress-ui.test.mjs
```

Expected: PASS with the layout host and hover-only cancel rules detected.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopLayout.vue /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopInlineUploadBar.vue /mnt/d/code/soul-store/soul-desktop/tests/desktop-global-upload-progress-ui.test.mjs
git commit -m "feat: add top-level desktop upload ribbon"
```

### Task 3: Register Existing Upload Sources and Remove Local Progress Bars

**Files:**
- Create: `/mnt/d/code/soul-store/soul-desktop/src/desktop/composables/useDesktopUploadDisplaySource.ts`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`
- Modify: `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue`
- Test: `/mnt/d/code/soul-store/soul-desktop/tests/desktop-upload-display-sources.test.mjs`

- [ ] **Step 1: Write the failing source-registration tests**

```js
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant panel registers its local upload bar with the global display host', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /useDesktopUploadDisplaySource/)
  assert.doesNotMatch(source, /<DesktopInlineUploadBar/)
})

test('remote file tree registers its local upload bar with the global display host', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /useDesktopUploadDisplaySource/)
  assert.doesNotMatch(source, /<DesktopInlineUploadBar/)
})
```

- [ ] **Step 2: Run the source-registration test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-upload-display-sources.test.mjs
```

Expected: FAIL because both components still import and render their own local upload bars.

- [ ] **Step 3: Implement the display bridge and swap the two upload sources over**

```ts
import { onBeforeUnmount, watch } from 'vue'
import { useDesktopUploadDisplay } from '../layout/upload-display.mjs'

let nextSourceId = 0

export function useDesktopUploadDisplaySource(
  prefix: string,
  uploadBar: {
    state: { value: { visible: boolean; progress: number; finalizing: boolean; uploadId: string | null } }
    cancel: () => Promise<void>
  },
) {
  const display = useDesktopUploadDisplay()
  const sourceId = `${prefix}-${++nextSourceId}`
  let startedAt = 0
  let lastVisibleUploadId = '__none__'

  watch(
    () => uploadBar.state.value,
    (state) => {
      const visibleKey = state.uploadId || (state.visible ? '__pending__' : '__hidden__')
      if (state.visible && visibleKey !== lastVisibleUploadId) {
        startedAt = Date.now()
        lastVisibleUploadId = visibleKey
      }

      if (!state.visible) {
        lastVisibleUploadId = '__hidden__'
        display.remove(sourceId)
        return
      }

      display.upsert(sourceId, {
        visible: state.visible,
        progress: state.progress,
        finalizing: state.finalizing,
        startedAt,
        cancel: uploadBar.cancel,
      })
    },
    { immediate: true, deep: true },
  )

  onBeforeUnmount(() => {
    display.remove(sourceId)
  })
}
```

```ts
const uploadBar = useDesktopInlineUploadBar()
useDesktopUploadDisplaySource('remote-assistant', uploadBar)
```

```ts
const uploadBar = useDesktopInlineUploadBar()
useDesktopUploadDisplaySource('remote-file-tree', uploadBar)
```

Remove the two template blocks that currently render `<DesktopInlineUploadBar ... />` locally in:

- `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue`
- `/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue`

- [ ] **Step 4: Run the focused regression tests to verify the integration passes**

Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-upload-display.test.mjs tests/desktop-global-upload-progress-ui.test.mjs tests/desktop-upload-display-sources.test.mjs
```

Expected: PASS with all new upload-display tests green.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/soul-desktop/src/desktop/composables/useDesktopUploadDisplaySource.ts /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteAssistantPanel.vue /mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemoteFileTree.vue /mnt/d/code/soul-store/soul-desktop/tests/desktop-upload-display-sources.test.mjs
git commit -m "feat: route desktop upload sources to the global display host"
```

## Focused Verification

- Run:

```bash
cd /mnt/d/code/soul-store/soul-desktop
node --test tests/desktop-upload-display.test.mjs tests/desktop-global-upload-progress-ui.test.mjs tests/desktop-upload-display-sources.test.mjs tests/titlebar-layout.test.mjs
```

Expected: PASS. This confirms the new upload-display logic is green and the existing titlebar layout assertions still hold.

- Optional manual smoke:

```bash
cd /mnt/d/code/soul-store/soul-desktop
npm run desktop:dev
```

Manual check:

- 在聊天输入区拖入文件，顶部出现唯一进度带
- 在文件树上传文件，顶部同样出现唯一进度带
- 进度条不再出现在聊天输入区上方或文件树头部
- hover 顶部进度带时才看到弱化的取消图标
- 取消上传后仍沿用当前错误/提示链路，不新增全局文案
