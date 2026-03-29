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

async function mountUploadDisplaySourceHarness(sourceCount = 1) {
  const registry = createDesktopUploadDisplayRegistry()
  const uploadStates = Array.from({ length: sourceCount }, () => ref({
    visible: false,
    progress: 0,
    finalizing: false,
    uploadId: null,
  }))
  const cancelCalls = Array.from({ length: sourceCount }, () => 0)

  const { useDesktopUploadDisplaySource } = await loadUseDesktopUploadDisplaySource()

  const UploadSource = defineComponent({
    props: {
      sourceIndex: {
        type: Number,
        required: true,
      },
    },
    setup(props) {
      useDesktopUploadDisplaySource({
        state: uploadStates[props.sourceIndex],
        async cancel() {
          cancelCalls[props.sourceIndex] += 1
        },
      })
      return () => h('div')
    },
  })

  const Root = defineComponent({
    setup() {
      provide(DesktopUploadDisplayContextKey, registry)
      return () => h(
        'div',
        uploadStates.map((_, sourceIndex) => h(UploadSource, {
          key: sourceIndex,
          sourceIndex,
        })),
      )
    },
  })

  const app = renderer.createApp(Root)
  app.mount({ children: [] })
  await nextTick()

  return {
    app,
    registry,
    uploadState: uploadStates[0],
    uploadStates,
    getCancelCalls(sourceIndex = 0) {
      return cancelCalls[sourceIndex]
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
    assert.equal(harness.registry.current.value?.disabled, false)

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
    assert.equal(harness.registry.current.value?.disabled, false)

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
    assert.equal(harness.registry.current.value?.disabled, true)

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

test('upload display registry selects one current source, falls back, and routes cancel across multiple mounted sources', async () => {
  const harness = await mountUploadDisplaySourceHarness(2)
  const originalNow = Date.now

  try {
    Date.now = () => 700
    harness.uploadStates[0].value = {
      visible: true,
      progress: 0.15,
      finalizing: false,
      uploadId: 'upload-a',
    }
    await nextTick()

    const firstSourceId = harness.registry.current.value?.sourceId
    assert.equal(Boolean(firstSourceId), true)
    assert.equal(harness.registry.current.value?.disabled, false)

    Date.now = () => 700
    harness.uploadStates[1].value = {
      visible: true,
      progress: 0.4,
      finalizing: false,
      uploadId: 'upload-b',
    }
    await nextTick()

    const secondSourceId = harness.registry.current.value?.sourceId
    assert.equal(Boolean(secondSourceId), true)
    assert.notEqual(secondSourceId, firstSourceId)
    assert.equal(harness.registry.current.value?.progress, 0.4)

    await harness.registry.cancelCurrent()
    assert.equal(harness.getCancelCalls(0), 0)
    assert.equal(harness.getCancelCalls(1), 1)

    harness.uploadStates[1].value = {
      visible: false,
      progress: 0,
      finalizing: false,
      uploadId: null,
    }
    await nextTick()

    assert.equal(harness.registry.current.value?.sourceId, firstSourceId)
    assert.equal(harness.registry.current.value?.progress, 0.15)

    await harness.registry.cancelCurrent()
    assert.equal(harness.getCancelCalls(0), 1)
    assert.equal(harness.getCancelCalls(1), 1)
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
