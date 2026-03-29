import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import ts from 'typescript'
import {
  createRenderer,
  defineComponent,
  h,
  nextTick,
  provide,
  ref,
} from 'vue'
import {
  createDesktopUploadDisplayRegistry,
  DesktopUploadDisplayContextKey,
} from '../src/desktop/layout/upload-display.mjs'

const renderer = createRenderer({
  patchProp() {},
  insert(child, parent) {
    parent.children.push(child)
  },
  remove() {},
  createElement(type) {
    return { type, children: [] }
  },
  createText(text) {
    return { text }
  },
  createComment(text) {
    return { comment: text }
  },
  setText(node, text) {
    node.text = text
  },
  setElementText(node, text) {
    node.text = text
  },
  parentNode() {
    return null
  },
  nextSibling() {
    return null
  },
  querySelector() {
    return null
  },
  setScopeId() {},
  cloneNode(node) {
    return {
      ...node,
      children: [...(node.children || [])],
    }
  },
  insertStaticContent(content, parent) {
    const node = { static: content }
    parent.children.push(node)
    return [node, node]
  },
})

async function loadUseDesktopUploadDisplaySource() {
  const sourcePath = new URL(
    '../src/desktop/composables/useDesktopUploadDisplaySource.ts',
    import.meta.url,
  )
  const source = await fs.readFile(sourcePath, 'utf8')
  const transpiled = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.ES2022,
      target: ts.ScriptTarget.ES2022,
    },
  }).outputText.replace(
    '../layout/upload-display.mjs',
    new URL('../src/desktop/layout/upload-display.mjs', import.meta.url).href,
  )

  const tempRuntimeDir = fileURLToPath(new URL('./.tmp-runtime/', import.meta.url))
  await fs.mkdir(tempRuntimeDir, { recursive: true })
  const tempDir = await fs.mkdtemp(
    path.join(tempRuntimeDir, 'upload-display-source-'),
  )
  const tempPath = path.join(tempDir, 'useDesktopUploadDisplaySource.mjs')
  await fs.writeFile(tempPath, transpiled, 'utf8')

  try {
    return await import(`${pathToFileURL(tempPath).href}?t=${Date.now()}`)
  } finally {
    await fs.rm(tempDir, { recursive: true, force: true })
  }
}

async function mountUploadDisplaySourceHarness() {
  const registry = createDesktopUploadDisplayRegistry()
  const uploadState = ref({
    visible: false,
    progress: 0,
    finalizing: false,
    uploadId: null,
  })
  let cancelCalls = 0

  const { useDesktopUploadDisplaySource } = await loadUseDesktopUploadDisplaySource()

  const UploadSource = defineComponent({
    setup() {
      useDesktopUploadDisplaySource({
        state: uploadState,
        async cancel() {
          cancelCalls += 1
        },
      })
      return () => h('div')
    },
  })

  const Root = defineComponent({
    setup() {
      provide(DesktopUploadDisplayContextKey, registry)
      return () => h(UploadSource)
    },
  })

  const app = renderer.createApp(Root)
  app.mount({ children: [] })
  await nextTick()

  return {
    app,
    registry,
    uploadState,
    getCancelCalls() {
      return cancelCalls
    },
  }
}

test('upload display source bridges local upload state into the global registry', async () => {
  const harness = await mountUploadDisplaySourceHarness()
  const originalNow = Date.now

  try {
    Date.now = () => 100
    harness.uploadState.value = {
      visible: true,
      progress: 0.2,
      finalizing: false,
      uploadId: 'upload-a',
    }
    await nextTick()

    assert.equal(harness.registry.current.value?.visible, true)
    assert.equal(harness.registry.current.value?.progress, 0.2)
    assert.equal(harness.registry.current.value?.finalizing, false)
    assert.equal(harness.registry.current.value?.startedAt, 100)

    const sourceId = harness.registry.current.value?.sourceId

    Date.now = () => 150
    harness.uploadState.value = {
      visible: true,
      progress: 0.45,
      finalizing: false,
      uploadId: 'upload-a',
    }
    await nextTick()

    assert.equal(harness.registry.current.value?.sourceId, sourceId)
    assert.equal(harness.registry.current.value?.startedAt, 100)
    assert.equal(harness.registry.current.value?.progress, 0.45)
    assert.equal(harness.registry.current.value?.finalizing, false)

    Date.now = () => 200
    harness.uploadState.value = {
      visible: true,
      progress: 0.6,
      finalizing: false,
      uploadId: 'upload-b',
    }
    await nextTick()

    assert.equal(harness.registry.current.value?.sourceId, sourceId)
    assert.equal(harness.registry.current.value?.startedAt, 200)
    assert.equal(harness.registry.current.value?.progress, 0.6)
    assert.equal(harness.registry.current.value?.finalizing, false)

    Date.now = () => 250
    harness.uploadState.value = {
      visible: true,
      progress: 0.95,
      finalizing: true,
      uploadId: 'upload-b',
    }
    await nextTick()

    assert.equal(harness.registry.current.value?.sourceId, sourceId)
    assert.equal(harness.registry.current.value?.startedAt, 200)
    assert.equal(harness.registry.current.value?.progress, 0.95)
    assert.equal(harness.registry.current.value?.finalizing, true)

    Date.now = () => 275
    harness.uploadState.value = {
      visible: true,
      progress: 1,
      finalizing: false,
      uploadId: null,
    }
    await nextTick()

    assert.equal(harness.registry.current.value?.sourceId, sourceId)
    assert.equal(harness.registry.current.value?.startedAt, 200)
    assert.equal(harness.registry.current.value?.progress, 1)
    assert.equal(harness.registry.current.value?.finalizing, false)

    await harness.registry.cancelCurrent()
    assert.equal(harness.getCancelCalls(), 1)

    Date.now = () => 300
    harness.uploadState.value = {
      visible: false,
      progress: 0,
      finalizing: false,
      uploadId: null,
    }
    await nextTick()

    assert.equal(harness.registry.current.value, null)

    Date.now = () => 400
    harness.uploadState.value = {
      visible: true,
      progress: 0.1,
      finalizing: false,
      uploadId: 'upload-c',
    }
    await nextTick()

    assert.equal(harness.registry.current.value?.sourceId, sourceId)
    assert.equal(harness.registry.current.value?.startedAt, 400)
  } finally {
    Date.now = originalNow
    harness.app.unmount()
    await nextTick()
  }
})

test('upload display source unregisters when its owner unmounts', async () => {
  const harness = await mountUploadDisplaySourceHarness()
  const originalNow = Date.now

  try {
    Date.now = () => 500
    harness.uploadState.value = {
      visible: true,
      progress: 0.4,
      finalizing: false,
      uploadId: 'upload-z',
    }
    await nextTick()

    assert.equal(Boolean(harness.registry.current.value), true)

    harness.app.unmount()
    await nextTick()

    assert.equal(harness.registry.current.value, null)
  } finally {
    Date.now = originalNow
  }
})

test('assistant panel registers its existing upload bar with the global display host', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(
    source,
    /import \{\s*useDesktopUploadDisplaySource\s*\} from '\.\.\/composables\/useDesktopUploadDisplaySource'/,
  )
  assert.match(source, /const uploadBar = useDesktopInlineUploadBar\(\)/)
  assert.match(source, /useDesktopUploadDisplaySource\(uploadBar\)/)
  assert.doesNotMatch(source, /import DesktopInlineUploadBar from '\.\/DesktopInlineUploadBar\.vue'/)
  assert.doesNotMatch(source, /<DesktopInlineUploadBar[\s\S]*?@cancel="void uploadBar\.cancel\(\)"/)
})

test('remote file tree registers its existing upload bar with the global display host', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(
    source,
    /import \{\s*useDesktopUploadDisplaySource\s*\} from '\.\.\/composables\/useDesktopUploadDisplaySource'/,
  )
  assert.match(source, /const uploadBar = useDesktopInlineUploadBar\(\)/)
  assert.match(source, /useDesktopUploadDisplaySource\(uploadBar\)/)
  assert.doesNotMatch(source, /import DesktopInlineUploadBar from '\.\/DesktopInlineUploadBar\.vue'/)
  assert.doesNotMatch(source, /<DesktopInlineUploadBar[\s\S]*?@cancel="void uploadBar\.cancel\(\)"/)
})
