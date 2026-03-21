<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { EditorHost } from '@blocksuite/block-std'
import { MarkdownAdapter, MarkdownTransformer, PageEditorBlockSpecs } from '@blocksuite/blocks'
import { effects as registerBlockEffects } from '@blocksuite/blocks/effects'
import { AffineSchemas } from '@blocksuite/blocks/schemas'
import { AffineEditorContainer } from '@blocksuite/presets'
import { effects as registerPresetEffects } from '@blocksuite/presets/effects'
import { DocCollection, Job, Schema, type Doc } from '@blocksuite/store'
import { combinedDarkCssVariables, combinedLightCssVariables } from '@toeverything/theme'

const props = defineProps<{
  content: string
  filename: string
  readonly?: boolean
}>()
const emit = defineEmits<{
  change: [content: string]
}>()

const containerRef = ref<HTMLDivElement | null>(null)
const initError = ref('')

let collection: DocCollection | null = null
let docId: string | null = null
let editor: AffineEditorContainer | null = null
let blockUpdatedDisposable: { dispose: () => void } | null = null
let changeEmitTimer: number | null = null
let suspendChangeEvents = false
let rootThemeObserver: MutationObserver | null = null
let themeMediaQuery: MediaQueryList | null = null
let removeThemeMediaListener: (() => void) | null = null

function resolveAffineThemeMode(): 'light' | 'dark' {
  if (typeof window === 'undefined') return 'light'

  const rootTheme = document.documentElement.dataset.theme?.toLowerCase()
  if (rootTheme === 'light' || rootTheme === 'dark') {
    return rootTheme
  }

  const colorScheme = document.documentElement.style.colorScheme.toLowerCase()
  if (colorScheme === 'dark') {
    return 'dark'
  }

  return 'light'
}

function applyAffineThemeVariables() {
  if (typeof window === 'undefined') return

  const rootStyle = document.documentElement.style
  const nextVariables =
    resolveAffineThemeMode() === 'dark'
      ? combinedDarkCssVariables
      : combinedLightCssVariables

  for (const [name, value] of Object.entries(nextVariables)) {
    rootStyle.setProperty(name, String(value))
  }
}

function startThemeVariableSync() {
  if (typeof window === 'undefined') return

  applyAffineThemeVariables()

  const syncThemeVariables = () => {
    applyAffineThemeVariables()
  }

  themeMediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
  if (typeof themeMediaQuery.addEventListener === 'function') {
    themeMediaQuery.addEventListener('change', syncThemeVariables)
    removeThemeMediaListener = () => {
      themeMediaQuery?.removeEventListener('change', syncThemeVariables)
    }
  } else {
    themeMediaQuery.addListener(syncThemeVariables)
    removeThemeMediaListener = () => {
      themeMediaQuery?.removeListener(syncThemeVariables)
    }
  }

  rootThemeObserver = new MutationObserver(syncThemeVariables)
  rootThemeObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme'],
  })
}

function stopThemeVariableSync() {
  rootThemeObserver?.disconnect()
  rootThemeObserver = null
  removeThemeMediaListener?.()
  removeThemeMediaListener = null
  themeMediaQuery = null
}

function runRegistrationSafely(register: () => void) {
  const registry = window.customElements
  const originalDefine = registry.define.bind(registry)

  registry.define = ((name, constructor, options) => {
    if (!registry.get(name)) {
      originalDefine(name, constructor, options)
    }
  }) as CustomElementRegistry['define']

  try {
    register()
  } finally {
    registry.define = originalDefine
  }
}

function ensureBlockSuiteElementsRegistered() {
  if (typeof window === 'undefined') return
  if (!window.customElements.get('editor-host')) {
    window.customElements.define('editor-host', EditorHost)
  }
  if (
    !window.customElements.get('affine-page-root')
    || !window.customElements.get('affine-note')
    || !window.customElements.get('affine-surface')
  ) {
    runRegistrationSafely(registerBlockEffects)
  }
  if (!window.customElements.get('affine-editor-container')) {
    runRegistrationSafely(registerPresetEffects)
  }
}

function clearDocChangeSubscription() {
  blockUpdatedDisposable?.dispose()
  blockUpdatedDisposable = null
  if (changeEmitTimer !== null) {
    window.clearTimeout(changeEmitTimer)
    changeEmitTimer = null
  }
}

function scheduleChangeEmit() {
  if (suspendChangeEvents) return
  if (changeEmitTimer !== null) {
    window.clearTimeout(changeEmitTimer)
  }
  changeEmitTimer = window.setTimeout(async () => {
    changeEmitTimer = null
    emit('change', await getContent())
  }, 120)
}

function bindDocChange(nextDoc: Doc) {
  clearDocChangeSubscription()
  blockUpdatedDisposable = nextDoc.slots.blockUpdated.on(() => {
    scheduleChangeEmit()
  })
}

function getDocTitle(filename: string): string {
  return filename.replace(/\.[^/.]+$/, '') || 'Untitled'
}

function createCollection() {
  const schema = new Schema().register(AffineSchemas)
  const nextCollection = new DocCollection({ schema })
  nextCollection.meta.initialize()
  return nextCollection
}

function createEmptyDoc(nextCollection: DocCollection, readonly: boolean): Doc {
  const doc = nextCollection.createDoc()
  doc.load(() => {
    const rootId = doc.addBlock('affine:page', {})
    doc.addBlock('affine:surface', {}, rootId)
    const noteId = doc.addBlock('affine:note', {}, rootId)
    doc.addBlock('affine:paragraph', {}, noteId)
  })
  return nextCollection.getDoc(doc.id, { readonly }) ?? doc
}

async function buildDoc(markdown: string, filename: string, readonly: boolean) {
  const nextCollection = createCollection()

  let nextDoc: Doc | null = null
  const importedDocId = await MarkdownTransformer.importMarkdownToDoc({
    collection: nextCollection,
    markdown,
    fileName: getDocTitle(filename),
  })

  if (importedDocId) {
    nextDoc = nextCollection.getDoc(importedDocId, { readonly })
  }

  if (!nextDoc) {
    nextDoc = createEmptyDoc(nextCollection, readonly)
  }

  return {
    collection: nextCollection,
    doc: nextDoc,
  }
}

async function replaceDoc(markdown: string) {
  suspendChangeEvents = true
  const nextReadonly = props.readonly ?? true
  try {
    const nextState = await buildDoc(markdown, props.filename, nextReadonly)
    const previousCollection = collection

    collection = nextState.collection
    docId = nextState.doc.id

    bindDocChange(nextState.doc)

    if (editor) {
      editor.doc = nextState.doc
      editor.mode = 'page'
      editor.pageSpecs = PageEditorBlockSpecs
    }

    previousCollection?.dispose()
  } finally {
    suspendChangeEvents = false
  }
}

function syncReadonly(readonly: boolean) {
  if (!collection || !docId || !editor) return
  const nextDoc = collection.getDoc(docId, { readonly })
  if (nextDoc) {
    bindDocChange(nextDoc)
    editor.doc = nextDoc
  }
}

async function getContent(): Promise<string> {
  if (!collection || !docId) return props.content

  const currentDoc =
    collection.getDoc(docId, { readonly: false })
    ?? collection.getDoc(docId, { readonly: true })

  if (!currentDoc) return props.content

  const job = new Job({ collection })
  const snapshot = job.docToSnapshot(currentDoc)
  if (!snapshot) return ''

  const adapter = new MarkdownAdapter(job)
  const result = await adapter.fromDocSnapshot({
    snapshot,
    assets: job.assetsManager,
  })
  return result.file
}

async function setContent(content: string) {
  initError.value = ''
  await replaceDoc(content)
}

defineExpose({ getContent, setContent })

onMounted(async () => {
  if (!containerRef.value) {
    return
  }
  startThemeVariableSync()
  ensureBlockSuiteElementsRegistered()

  try {
    editor = new AffineEditorContainer()
    editor.mode = 'page'
    editor.pageSpecs = PageEditorBlockSpecs
    editor.autofocus = false
    editor.style.height = '100%'
    editor.style.display = 'block'

    await replaceDoc(props.content)
    containerRef.value.appendChild(editor)
  } catch (error) {
    const err = error as { message?: string }
    initError.value = err.message ?? 'BlockSuite 初始化失败'
    editor?.remove()
    editor = null
  }
})

onBeforeUnmount(() => {
  stopThemeVariableSync()
  clearDocChangeSubscription()
  editor?.remove()
  editor = null
  collection?.dispose()
  collection = null
  docId = null
})

watch(
  () => props.readonly,
  (value) => {
    syncReadonly(value ?? true)
  },
)
</script>

<template>
  <div class="blocksuite-host h-full w-full overflow-hidden">
    <div v-if="initError" class="flex h-full items-center justify-center px-6 text-center text-sm text-red-500">
      {{ initError }}
    </div>
    <div
      v-else
      ref="containerRef"
      class="h-full w-full overflow-hidden"
    />
  </div>
</template>

<style scoped>
.blocksuite-host :deep(affine-editor-container) {
  height: 100%;
  width: 100%;
}

.blocksuite-host :deep(.affine-default-page-block-container) {
  min-height: 100%;
}
</style>
