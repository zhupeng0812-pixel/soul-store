<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { getInlineEditorByModel } from '@blocksuite/affine-components/rich-text'
import { matchFlavours } from '@blocksuite/affine-shared/utils'
import { EditorHost } from '@blocksuite/block-std'
import { MarkdownAdapter, MarkdownTransformer, PageEditorBlockSpecs } from '@blocksuite/blocks'
import { effects as registerBlockEffects } from '@blocksuite/blocks/effects'
import { AffineSchemas } from '@blocksuite/blocks/schemas'
import { AffineEditorContainer } from '@blocksuite/presets'
import { effects as registerPresetEffects } from '@blocksuite/presets/effects'
import { DocCollection, Job, Schema, type Doc } from '@blocksuite/store'
import { combinedDarkCssVariables, combinedLightCssVariables } from '@toeverything/theme'
import { desktopApi } from '../api/desktop'
import { normalizeSafeExternalUrl } from '../../../shared/external-links.mjs'

type DesktopBlockSuiteQuoteSelection = {
  text: string
  lineStart: number | null
  lineEnd: number | null
  columnStart: number | null
  columnEnd: number | null
}

const props = defineProps<{
  modelValue: string
  filePath: string
  readonly?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'open-link', target: string): void
  (e: 'request-save'): void
  (e: 'quote-selection', payload: DesktopBlockSuiteQuoteSelection): void
}>()

const containerRef = ref<HTMLDivElement | null>(null)
const quoteMenuRef = ref<HTMLDivElement | null>(null)
const initError = ref('')
const quoteMenuVisible = ref(false)
const quoteMenuX = ref(0)
const quoteMenuY = ref(0)
const quoteSelection = ref<DesktopBlockSuiteQuoteSelection | null>(null)

let collection: DocCollection | null = null
let docId: string | null = null
let editor: AffineEditorContainer | null = null
let blockUpdatedDisposable: { dispose: () => void } | null = null
let suspendChangeEvents = false
let dirtyEmitTimer: number | null = null
let rootThemeObserver: MutationObserver | null = null
let themeMediaQuery: MediaQueryList | null = null
let removeThemeMediaListener: (() => void) | null = null
let slashMenuFallbackTimer: number | null = null
let slashMenuAbortController: AbortController | null = null
let lastSyncedContent = props.modelValue
let removeDocumentClickListener: (() => void) | null = null

type SlashMenuContext = {
  model: unknown
  rootComponent: unknown
}

type SlashMenuStaticItem = {
  showWhen?: (ctx: SlashMenuContext) => boolean
  subMenu?: SlashMenuItem[]
}

type SlashMenuItem = SlashMenuStaticItem | ((ctx: SlashMenuContext) => SlashMenuStaticItem[])

type SlashWidgetConfig = {
  ignoreBlockTypes?: string[]
  items?: SlashMenuItem[]
  maxHeight?: number
  tooltipTimeout?: number
  triggerKeys?: string[]
}

type InlineEditorLike = {
  getInlineRange?: () => { index: number; length: number } | null
  getNativeRange?: () => Range | null
  getTextPoint?: (index: number) => [{ textContent?: string | null }, number] | null
  syncInlineRange?: (inlineRange: { index: number; length: number } | null) => void
  toDomRange?: (inlineRange: { index: number; length: number }) => Range | null
}

type SlashWidgetLike = {
  config?: SlashWidgetConfig
  _handleInput?: (inlineEditor: InlineEditorLike, isCompositionEnd: boolean) => void
}

type SlashMenuElement = HTMLElement & {
  context?: SlashMenuContext
  config?: SlashWidgetConfig
  triggerKey?: string
  updatePosition?: (position: { x: string; y: string; height: number }) => void
}

type SlashMenuConstructor = new (
  inlineEditor: InlineEditorLike,
  abortController?: AbortController,
) => SlashMenuElement

type SlashFallbackState = {
  inlineEditor: InlineEditorLike
  model: unknown
  rootId: string
  slashWidget: SlashWidgetLike
  triggerKey: string
}

type SnapshotWithRootTitle = {
  blocks?: {
    props?: Record<string, unknown>
  }
}

const EMPTY_BLOCKSUITE_TEXT = {
  '$blocksuite:internal:text$': true,
  delta: [],
} as const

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

  const popoverZIndex = Number.parseInt(String(nextVariables['--affine-z-index-popover'] ?? ''), 10)
  if (!Number.isNaN(popoverZIndex) && popoverZIndex < 4000) {
    rootStyle.setProperty('--affine-z-index-popover', '4000')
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

function clearSlashMenuFallbackTimer() {
  if (slashMenuFallbackTimer !== null) {
    window.clearTimeout(slashMenuFallbackTimer)
    slashMenuFallbackTimer = null
  }
}

function closeSlashMenuFallbackMenu() {
  slashMenuAbortController?.abort()
  slashMenuAbortController = null
}

function getVisibleSlashMenuContent(menu: Element) {
  if (!(menu instanceof HTMLElement)) return null

  const directMenu = menu.shadowRoot?.querySelector<HTMLElement>('.slash-menu')
  if (directMenu) return directMenu

  const innerMenuHost = menu.shadowRoot?.querySelector<HTMLElement>('inner-slash-menu')
  return innerMenuHost?.shadowRoot?.querySelector<HTMLElement>('.slash-menu') ?? null
}

function hasVisibleSlashMenu() {
  return Array.from(document.querySelectorAll('affine-slash-menu')).some((menu) => {
    const visibleMenu = getVisibleSlashMenuContent(menu)
    if (!visibleMenu) return false

    const style = window.getComputedStyle(visibleMenu)
    const rect = visibleMenu.getBoundingClientRect()
    return style.display !== 'none'
      && style.visibility !== 'hidden'
      && (rect.width > 0 || rect.height > 0)
  })
}

function resolveSlashMenuItems(items: SlashMenuItem[] | undefined, context: SlashMenuContext): SlashMenuStaticItem[] {
  if (!items) return []

  return items
    .flatMap((item) => {
      if (typeof item === 'function') {
        return item(context)
      }
      return [item]
    })
    .filter((item) => (item.showWhen ? item.showWhen(context) : true))
    .map((item) => {
      if (Array.isArray(item.subMenu)) {
        return {
          ...item,
          subMenu: resolveSlashMenuItems(item.subMenu, context),
        }
      }
      return { ...item }
    })
}

function getEventPath(event: Event) {
  if (typeof event.composedPath === 'function') {
    const path = event.composedPath()
    if (path.length > 0) {
      return path
    }
  }

  return event.target ? [event.target] : []
}

function isEventFromEditor(event: Event) {
  const container = containerRef.value
  const path = getEventPath(event)
  if (!container || path.length === 0) return false

  return path.some((target) => {
    if (target === container || target === editor) {
      return true
    }
    return target instanceof Node && container.contains(target)
  })
}

function isSlashTriggerEvent(event: Event) {
  if (event instanceof KeyboardEvent) {
    return event.key === '/' || (event.key === 'Process' && event.code === 'Slash')
  }

  if (event instanceof CompositionEvent) {
    return (event.data ?? '').includes('/')
  }

  return ((event as InputEvent).data ?? '').includes('/')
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
  runRegistrationSafely(registerBlockEffects)
  runRegistrationSafely(registerPresetEffects)
}

function clearDocChangeSubscription() {
  blockUpdatedDisposable?.dispose()
  blockUpdatedDisposable = null
  if (dirtyEmitTimer !== null) {
    window.clearTimeout(dirtyEmitTimer)
    dirtyEmitTimer = null
  }
}

function scheduleModelEmit() {
  if (suspendChangeEvents) return
  if (dirtyEmitTimer !== null) {
    window.clearTimeout(dirtyEmitTimer)
  }
  dirtyEmitTimer = window.setTimeout(async () => {
    dirtyEmitTimer = null
    const content = await getContent()
    lastSyncedContent = content
    emit('update:modelValue', content)
  }, 300)
}

function bindDocChange(nextDoc: Doc) {
  clearDocChangeSubscription()
  blockUpdatedDisposable = nextDoc.slots.blockUpdated.on(() => {
    scheduleModelEmit()
    scheduleSlashMenuFallbackFromDocChange()
  })
}

function computeSlashMenuPosition(range: Range) {
  const rect = range.getBoundingClientRect()
  const viewportHeight =
    document.documentElement.clientHeight
    || window.innerHeight
    || document.body.clientHeight
    || 0

  return {
    x: `${Math.max(rect.left, 20)}px`,
    y: `${rect.bottom + 5}px`,
    height: Math.max(viewportHeight - rect.bottom - 20, 180),
  }
}

async function ensureInlineEditorNativeRange(inlineEditor: InlineEditorLike) {
  const currentRange = inlineEditor.getNativeRange?.()
  if (currentRange) return currentRange

  const inlineRange = inlineEditor.getInlineRange?.()
  if (!inlineRange) return null

  try {
    inlineEditor.syncInlineRange?.(inlineRange)
  } catch (error) {
    console.error('BlockSuite slash fallback failed to sync inline range', error)
  }

  await new Promise((resolve) => {
    window.setTimeout(resolve, 40)
  })

  return inlineEditor.getNativeRange?.() ?? inlineEditor.toDomRange?.(inlineRange) ?? null
}

function resolveSlashFallbackState(): SlashFallbackState | null {
  if (!editor || (props.readonly ?? true) || hasVisibleSlashMenu()) return null

  const host = editor.host
  const rootId = editor.doc.root?.id
  if (!host || !rootId) return null

  const textSelection = host.selection.find('text')
  if (!textSelection) return null

  const model = editor.doc.getBlock(textSelection.blockId)?.model
  if (!model) return null

  const inlineEditor = getInlineEditorByModel(host, model) as InlineEditorLike | null
  if (!inlineEditor) return null

  const slashWidget = host.view.getWidget('affine-slash-menu-widget', rootId) as SlashWidgetLike | null
  if (!slashWidget) return null

  const slashConfig = slashWidget.config
  if (
    slashConfig?.ignoreBlockTypes?.length
    && matchFlavours(
      model as Parameters<typeof matchFlavours>[0],
      slashConfig.ignoreBlockTypes as Parameters<typeof matchFlavours>[1],
    )
  ) {
    return null
  }

  const inlineRange = inlineEditor.getInlineRange?.()
  if (!inlineRange) return null

  const textPoint = inlineEditor.getTextPoint?.(inlineRange.index)
  if (!textPoint) return null

  const [leafStart, offsetStart] = textPoint
  const text = leafStart.textContent ? leafStart.textContent.slice(0, offsetStart) : ''
  const triggerKey = slashConfig?.triggerKeys?.find((key) => text.endsWith(key)) ?? '/'
  if (!text.endsWith(triggerKey)) return null

  return {
    inlineEditor,
    model,
    rootId,
    slashWidget,
    triggerKey,
  }
}

function openSlashMenuManually(
  state: SlashFallbackState,
  range: Range,
) {
  if (!editor) return false

  const rootComponent = editor.host?.view.getBlock(state.rootId)
  if (!rootComponent) return false

  const slashConfig = state.slashWidget.config
  const slashMenuCtor = window.customElements.get('affine-slash-menu') as SlashMenuConstructor | undefined
  if (!slashMenuCtor) return false

  closeSlashMenuFallbackMenu()

  const abortController = new AbortController()
  const slashMenu = new slashMenuCtor(state.inlineEditor, abortController)
  const context = {
    model: state.model,
    rootComponent,
  }

  slashMenu.context = context
  slashMenu.config = {
    ...slashConfig,
    items: resolveSlashMenuItems(slashConfig?.items, context),
  }
  slashMenu.triggerKey = state.triggerKey

  abortController.signal.addEventListener(
    'abort',
    () => {
      slashMenu.remove()
    },
    { once: true },
  )

  document.body.append(slashMenu)
  slashMenuAbortController = abortController

  window.requestAnimationFrame(() => {
    if (abortController.signal.aborted) return
    slashMenu.updatePosition?.(computeSlashMenuPosition(range))
  })

  return true
}

async function triggerSlashMenuFallback(isCompositionEnd: boolean) {
  const state = resolveSlashFallbackState()
  if (!state) return

  const nativeRange = await ensureInlineEditorNativeRange(state.inlineEditor)

  try {
    state.slashWidget._handleInput?.(state.inlineEditor, isCompositionEnd)
  } catch (error) {
    console.error('BlockSuite slash fallback failed', error)
    if (nativeRange) {
      openSlashMenuManually(state, nativeRange)
    }
    return
  }

  await new Promise((resolve) => {
    window.setTimeout(resolve, 60)
  })

  if (!hasVisibleSlashMenu() && nativeRange) {
    openSlashMenuManually(state, nativeRange)
  }
}

function scheduleSlashMenuFallbackAttempt(isCompositionEnd: boolean, initialDelay: number) {
  clearSlashMenuFallbackTimer()
  let attempts = 0

  const runFallback = async () => {
    slashMenuFallbackTimer = null
    if (hasVisibleSlashMenu()) return

    await triggerSlashMenuFallback(isCompositionEnd)
    attempts += 1

    if (!hasVisibleSlashMenu() && attempts < 4) {
      slashMenuFallbackTimer = window.setTimeout(runFallback, 120)
    }
  }

  slashMenuFallbackTimer = window.setTimeout(runFallback, initialDelay)
}

function scheduleSlashMenuFallback(event: Event) {
  if ((props.readonly ?? true) || !editor) return
  if (!isEventFromEditor(event) || !isSlashTriggerEvent(event)) return

  scheduleSlashMenuFallbackAttempt(!(event instanceof KeyboardEvent), event instanceof KeyboardEvent ? 120 : 180)
}

function scheduleSlashMenuFallbackFromDocChange() {
  if ((props.readonly ?? true) || !editor) return
  scheduleSlashMenuFallbackAttempt(true, 140)
}

function getDocTitle(filename: string) {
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
    const nextState = await buildDoc(markdown, props.filePath, nextReadonly)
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
    lastSyncedContent = markdown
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

function stripRootTitleFromSnapshot<T>(snapshot: T): T {
  if (!snapshot || typeof snapshot !== 'object') {
    return snapshot
  }

  const typedSnapshot = snapshot as SnapshotWithRootTitle
  const blockProps = typedSnapshot.blocks?.props
  if (!blockProps || !Object.prototype.hasOwnProperty.call(blockProps, 'title')) {
    return snapshot
  }

  return {
    ...typedSnapshot,
    blocks: {
      ...typedSnapshot.blocks,
      props: {
        ...blockProps,
        title: EMPTY_BLOCKSUITE_TEXT,
      },
    },
  } as T
}

async function getContent(): Promise<string> {
  if (!collection || !docId) return props.modelValue

  const currentDoc =
    collection.getDoc(docId, { readonly: false })
    ?? collection.getDoc(docId, { readonly: true })

  if (!currentDoc) return props.modelValue

  const job = new Job({ collection })
  const snapshot = job.docToSnapshot(currentDoc)
  if (!snapshot) return ''

  const adapter = new MarkdownAdapter(job)
  const result = await adapter.fromDocSnapshot({
    snapshot: stripRootTitleFromSnapshot(snapshot),
    assets: job.assetsManager,
  })
  return result.file
}

async function setContent(content: string) {
  initError.value = ''
  await replaceDoc(content)
}

function hideQuoteMenu() {
  quoteMenuVisible.value = false
  quoteSelection.value = null
}

function maybeResolveLinkTarget(event: MouseEvent) {
  const path = getEventPath(event)
  for (const node of path) {
    if (!(node instanceof HTMLElement)) continue
    const href = node.getAttribute('href') || node.getAttribute('data-href') || ''
    if (href) return href.trim()
  }
  return ''
}

async function handleEditorClick(event: MouseEvent) {
  if (!isEventFromEditor(event)) return
  if (!event.metaKey && !event.ctrlKey) return

  const target = maybeResolveLinkTarget(event)
  if (!target) return

  event.preventDefault()
  event.stopPropagation()

  const targetUrl = normalizeSafeExternalUrl(target, window.location.href)
  if (targetUrl) {
    await desktopApi.app.openExternal(targetUrl)
    return
  }

  emit('open-link', target)
}

function handleEditorKeydown(event: KeyboardEvent) {
  if (!isEventFromEditor(event)) return
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    event.stopPropagation()
    emit('request-save')
    return
  }
  if (event.key === 'Escape' && quoteMenuVisible.value) {
    hideQuoteMenu()
  }
}

function handleEditorContextMenu(event: MouseEvent) {
  if (!isEventFromEditor(event)) return
  const selectionText = window.getSelection?.()?.toString() || ''
  const normalizedText = selectionText.trim()
  if (!normalizedText) {
    hideQuoteMenu()
    return
  }
  event.preventDefault()
  event.stopPropagation()
  quoteSelection.value = {
    text: normalizedText,
    lineStart: null,
    lineEnd: null,
    columnStart: null,
    columnEnd: null,
  }
  quoteMenuX.value = event.clientX
  quoteMenuY.value = event.clientY
  quoteMenuVisible.value = true
}

function insertQuoteSelection() {
  if (!quoteSelection.value) return
  emit('quote-selection', quoteSelection.value)
  hideQuoteMenu()
}

function addGlobalListeners() {
  document.addEventListener('keydown', scheduleSlashMenuFallback, true)
  document.addEventListener('compositionend', scheduleSlashMenuFallback, true)
  document.addEventListener('input', scheduleSlashMenuFallback, true)
  document.addEventListener('keydown', handleEditorKeydown, true)
  document.addEventListener('click', handleEditorClick, true)
  document.addEventListener('contextmenu', handleEditorContextMenu, true)
  const dismiss = (event: MouseEvent) => {
    if (event.button !== 0) return
    if (!quoteMenuVisible.value) return
    const target = event.target
    if (target instanceof Node && quoteMenuRef.value?.contains(target)) return
    hideQuoteMenu()
  }
  document.addEventListener('mousedown', dismiss, true)
  removeDocumentClickListener = () => {
    document.removeEventListener('mousedown', dismiss, true)
  }
}

function removeGlobalListeners() {
  document.removeEventListener('keydown', scheduleSlashMenuFallback, true)
  document.removeEventListener('compositionend', scheduleSlashMenuFallback, true)
  document.removeEventListener('input', scheduleSlashMenuFallback, true)
  document.removeEventListener('keydown', handleEditorKeydown, true)
  document.removeEventListener('click', handleEditorClick, true)
  document.removeEventListener('contextmenu', handleEditorContextMenu, true)
  removeDocumentClickListener?.()
  removeDocumentClickListener = null
}

defineExpose({ getContent, setContent })

onMounted(async () => {
  if (!containerRef.value) {
    return
  }
  startThemeVariableSync()
  addGlobalListeners()
  ensureBlockSuiteElementsRegistered()

  try {
    editor = new AffineEditorContainer()
    editor.mode = 'page'
    editor.pageSpecs = PageEditorBlockSpecs
    editor.autofocus = false
    editor.style.height = '100%'
    editor.style.display = 'block'

    await replaceDoc(props.modelValue)
    containerRef.value.appendChild(editor)
  } catch (error) {
    const err = error as { message?: string }
    initError.value = err.message ?? 'BlockSuite 初始化失败'
    editor?.remove()
    editor = null
  }
})

onBeforeUnmount(() => {
  removeGlobalListeners()
  stopThemeVariableSync()
  clearSlashMenuFallbackTimer()
  closeSlashMenuFallbackMenu()
  clearDocChangeSubscription()
  hideQuoteMenu()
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

watch(
  () => props.modelValue,
  async (value) => {
    if (suspendChangeEvents) return
    if (value === lastSyncedContent) return
    await replaceDoc(value)
  },
)
</script>

<template>
  <div class="desktop-blocksuite-host data-view-popup-container h-full w-full overflow-hidden">
    <div
      v-if="initError"
      class="flex h-full items-center justify-center px-6 text-center text-sm text-red-500"
    >
      {{ initError }}
    </div>
    <div
      v-else
      ref="containerRef"
      class="h-full w-full overflow-hidden"
    />
    <Teleport to="body">
      <div
        v-if="quoteMenuVisible"
        ref="quoteMenuRef"
        class="desktop-blocksuite-quote-menu"
        :style="{ left: `${quoteMenuX}px`, top: `${quoteMenuY}px` }"
      >
        <button type="button" class="desktop-blocksuite-quote-action" @click="insertQuoteSelection">
          引用选中内容到对话
        </button>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.desktop-blocksuite-host {
  position: relative;
}

.desktop-blocksuite-host :deep(editor-host) {
  position: relative;
  display: block;
  height: 100%;
  width: 100%;
}

.desktop-blocksuite-host :deep(affine-editor-container) {
  height: 100%;
  width: 100%;
}

.desktop-blocksuite-host :deep(doc-title) {
  display: none;
}

.desktop-blocksuite-host :deep([data-block-is-title='true']) {
  display: none;
}

.desktop-blocksuite-host :deep(.affine-default-page-block-container) {
  min-height: 100%;
}

.desktop-blocksuite-quote-menu {
  position: fixed;
  z-index: 4200;
  min-width: 180px;
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
  background: var(--desktop-panel-strong);
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.16);
  padding: 6px;
}

.desktop-blocksuite-quote-action {
  display: block;
  width: 100%;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--desktop-text);
  font-size: 13px;
  line-height: 1.4;
  text-align: left;
  padding: 8px 10px;
  cursor: pointer;
}

.desktop-blocksuite-quote-action:hover {
  background: color-mix(in srgb, var(--desktop-brand-soft) 42%, transparent);
}
</style>
