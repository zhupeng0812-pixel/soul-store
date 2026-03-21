<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { NButton, NEmpty, NModal, NSpin, NTabPane, NTabs, NTag, useMessage } from 'naive-ui'
import { normalizeSafeExternalUrl } from '../../../shared/external-links.mjs'
import { desktopApi } from '../api/desktop'
import type { DesktopFileAdapter } from '../files/adapters'
import type {
  DesktopEditorTab,
  DesktopFileContent,
  DesktopFileEntry,
  DesktopWorkspaceFileQuoteRequest,
  DesktopWorkspaceViewState,
} from '../types'
import {
  renderMarkdownPreviewWithBlocks,
  type MarkdownPreviewRenderResult,
} from '../utils/markdown-preview'
import { buildMarkdownRelativePath, resolveMarkdownWorkspacePath } from '../utils/markdown-link-target.mjs'
import { resolveStructuredTextKind } from '../utils/file-preview-kind.mjs'
import { useMarkdownPreviewSync } from '../utils/markdown-preview-sync'
import {
  createWorkspaceFileReferenceRequest,
  inferWorkspaceFileQuoteLanguage,
} from '../utils/workspace-file-quote'
import {
  closeEditorTab,
  createEditorTabsState,
  ensureEditorTab,
  loadEditorTabContent,
  markEditorTabSaved,
  serializeEditorTabsState,
  setActiveEditorTab,
  updateEditorTabDraft,
} from '../utils/editor-tabs.mjs'
import DesktopCodeEditor from './DesktopCodeEditor.vue'
import DesktopConfirmModal from './DesktopConfirmModal.vue'
import DesktopImageViewer from './DesktopImageViewer.vue'
import DesktopMediaPlayer from './DesktopMediaPlayer.vue'

const props = defineProps<{
  adapter: DesktopFileAdapter
  entry: DesktopFileEntry | null
  workspaceId?: string | null
  workspaceState?: DesktopWorkspaceViewState | null
  confirmBeforeDiscarding?: boolean
}>()

const emit = defineEmits<{
  (e: 'saved'): void
  (e: 'files-changed'): void
  (e: 'state-change', patch: Partial<DesktopWorkspaceViewState>): void
  (e: 'active-path-change', filePath: string | null): void
  (e: 'quote-selection', request: DesktopWorkspaceFileQuoteRequest): void
}>()

const message = useMessage()
const loading = ref(false)
const current = ref<DesktopFileContent | null>(null)
const saving = ref(false)
const confirmingClose = ref(false)
const closingTabPath = ref<string | null>(null)
const pdfViewerVisible = ref(false)
const mediaPlayerRef = ref<{
  requestFullscreen: () => Promise<void>
  pause: () => void
} | null>(null)
const previewSurfaceRef = ref<HTMLElement | null>(null)
const editorState = reactive(createEditorTabsState())
const fileCache = ref<Record<string, DesktopFileContent>>({})
const EMPTY_MARKDOWN_PREVIEW: MarkdownPreviewRenderResult = {
  html: '',
}

const activeTab = computed<DesktopEditorTab | null>(
  () => editorState.tabs.find((tab) => tab.filePath === editorState.activePath) || null,
)
const effectiveKind = computed(() =>
  resolveStructuredTextKind(
    current.value?.kind || activeTab.value?.kind,
    activeTab.value?.filePath || '',
    props.entry?.previewKind || undefined,
  ),
)

const isTextLike = computed(() => {
  const kind = effectiveKind.value
  return ['text', 'markdown', 'json', 'csv'].includes(kind || '')
})

const isEditorOnlyTextDocument = computed(() =>
  effectiveKind.value === 'markdown'
  || /\.(txt|txet)$/i.test(String(activeTab.value?.filePath || '')),
)

const isPdfPreview = computed(() => effectiveKind.value === 'pdf' && Boolean(current.value?.dataUrl))
const isMediaPreview = computed(() => ['audio', 'video'].includes(effectiveKind.value || ''))
const isVideoPreview = computed(() => effectiveKind.value === 'video' && Boolean(current.value?.dataUrl))
const isMarkdownPreview = computed(() => effectiveKind.value === 'markdown')
const panelLabel = computed(() => (isMediaPreview.value ? 'Media' : 'Editor'))

const markdownPreview = computed(() => {
  if (!isMarkdownPreview.value) return EMPTY_MARKDOWN_PREVIEW
  return renderMarkdownPreviewWithBlocks(activeTab.value?.draft || '')
})

const markdownPreviewSync = useMarkdownPreviewSync({
  enabled: isMarkdownPreview,
  previewHtml: computed(() => markdownPreview.value.html),
  previewContainer: previewSurfaceRef,
})

function emitState() {
  const serialized = serializeEditorTabsState(editorState)
  emit('state-change', {
    openTabs: serialized.openTabs,
    activeTab: serialized.activeTab,
    selectedFile: serialized.activeTab,
  })
  emit('active-path-change', serialized.activeTab)
}

async function loadFile(relativePath: string) {
  if (!relativePath) {
    current.value = null
    return
  }
  loading.value = true
  try {
    const file = await props.adapter.read(relativePath)
    fileCache.value = {
      ...fileCache.value,
      [relativePath]: file,
    }
    current.value = file
    loadEditorTabContent(editorState, relativePath, {
      title: relativePath.split('/').pop() || relativePath,
      kind: file.kind,
      content: file.content || '',
      absolutePath: file.absolutePath || null,
    })
    emitState()
  } catch (error) {
    current.value = null
    message.error(error instanceof Error ? error.message : '读取文件失败')
  } finally {
    loading.value = false
  }
}

async function saveFile() {
  if (!activeTab.value || !isTextLike.value) return
  saving.value = true
  try {
    await props.adapter.write(activeTab.value.filePath, activeTab.value.draft)
    markEditorTabSaved(editorState, activeTab.value.filePath, activeTab.value.draft)
    fileCache.value = {
      ...fileCache.value,
      [activeTab.value.filePath]: {
        ...(fileCache.value[activeTab.value.filePath] || {}),
        kind: current.value?.kind || activeTab.value.kind,
        size: activeTab.value.draft.length,
        content: activeTab.value.draft,
        absolutePath: activeTab.value.absolutePath || undefined,
      },
    }
    message.success('文件已保存')
    emitState()
    emit('saved')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '保存失败')
  } finally {
    saving.value = false
  }
}

async function openExternally() {
  if (!activeTab.value || !current.value) return
  await props.adapter.openExternal(activeTab.value.filePath, current.value)
}

async function revealExternally() {
  if (!activeTab.value || !current.value) return
  await props.adapter.reveal(activeTab.value.filePath, current.value)
}

async function openMediaFullscreen() {
  if (!isVideoPreview.value) return
  await mediaPlayerRef.value?.requestFullscreen()
}

async function handleMarkdownPreviewClick(event: MouseEvent) {
  const target = event.target as HTMLElement | null
  const anchor = target?.closest<HTMLAnchorElement>('a[href]')
  if (!anchor) return

  event.preventDefault()
  event.stopPropagation()

  const targetUrl = normalizeSafeExternalUrl(anchor.getAttribute('href'), window.location.href)
  if (!targetUrl) {
    message.warning('只允许打开 http / https 外部链接')
    return
  }

  try {
    await desktopApi.app.openExternal(targetUrl)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '打开外部链接失败')
  }
}

function retryCurrentFile() {
  if (!activeTab.value) return
  loadFile(activeTab.value.filePath).catch(() => {})
}

async function activateTab(filePath: string | null) {
  if (!filePath) {
    current.value = null
    return
  }
  setActiveEditorTab(editorState, filePath)
  current.value = fileCache.value[filePath] || null
  if (!current.value) {
    await loadFile(filePath)
    return
  }
  emitState()
}

function handleDraftChange(value: string) {
  if (!activeTab.value) return
  updateEditorTabDraft(editorState, activeTab.value.filePath, value)
  emitState()
}

function handleEditorOpenLink(target: string) {
  if (!activeTab.value) return
  const filePath = resolveMarkdownWorkspacePath(activeTab.value.filePath, target)
  if (!filePath) return
  ensureEditorTab(editorState, filePath)
  void activateTab(filePath)
}

function handleEditorQuoteSelection(payload: {
  text: string
  lineStart: number | null
  lineEnd: number | null
  columnStart: number | null
  columnEnd: number | null
}) {
  if (!props.workspaceId || !activeTab.value) return
  emit('quote-selection', {
    workspaceId: props.workspaceId,
    filePath: activeTab.value.filePath,
    fileKind: effectiveKind.value || activeTab.value.kind,
    selectionText: payload.text,
    lineStart: payload.lineStart,
    lineEnd: payload.lineEnd,
    columnStart: payload.columnStart,
    columnEnd: payload.columnEnd,
    language: inferWorkspaceFileQuoteLanguage(
      activeTab.value.filePath,
      effectiveKind.value || activeTab.value.kind,
    ),
  })
}

function quoteCurrentFile() {
  if (!props.workspaceId || !activeTab.value) return
  emit('quote-selection', createWorkspaceFileReferenceRequest(
    props.workspaceId,
    activeTab.value.filePath,
    effectiveKind.value || activeTab.value.kind,
  ))
}

function joinWorkspacePath(dirPath: string, fileName: string) {
  const normalizedDir = String(dirPath || '').replace(/\\/g, '/').replace(/^\/+|\/+$/g, '')
  const normalizedName = String(fileName || '').replace(/\\/g, '/').replace(/^\/+/, '')
  return normalizedDir ? `${normalizedDir}/${normalizedName}` : normalizedName
}

function dirnameForFilePath(filePath: string) {
  const parts = String(filePath || '').replace(/\\/g, '/').split('/').filter(Boolean)
  if (parts.length > 0) parts.pop()
  return parts.join('/')
}

function inferPastedImageAltText(fileName: string) {
  return String(fileName || '').replace(/\.[^.]+$/, '') || 'image'
}

async function handleMarkdownPasteImage(payload: {
  sourcePath: string
  sourceName: string
  filePath: string
}) {
  if (!props.workspaceId || !activeTab.value?.filePath) {
    throw new Error('当前工作区未准备好，无法插入图片')
  }

  const targetRelativePath = joinWorkspacePath(
    dirnameForFilePath(activeTab.value.filePath),
    payload.sourceName,
  )
  const imported = await desktopApi.files.importLocal(
    props.workspaceId,
    payload.sourcePath,
    targetRelativePath,
  )
  emit('files-changed')
  return {
    markdownTarget: buildMarkdownRelativePath(activeTab.value.filePath, imported.relativePath),
    altText: inferPastedImageAltText(payload.sourceName),
  }
}

function requestCloseTab(filePath: string) {
  const target = editorState.tabs.find((tab) => tab.filePath === filePath)
  if (!target) return
  if (props.confirmBeforeDiscarding && target.dirty) {
    closingTabPath.value = filePath
    confirmingClose.value = true
    return
  }
  closeEditorTab(editorState, filePath)
  activateTab(editorState.activePath).catch(() => {})
}

function confirmCloseTab() {
  if (!closingTabPath.value) return
  closeEditorTab(editorState, closingTabPath.value)
  closingTabPath.value = null
  confirmingClose.value = false
  activateTab(editorState.activePath).catch(() => {})
}

async function restoreTabs() {
  editorState.tabs = []
  editorState.activePath = null
  fileCache.value = {}
  current.value = null

  const restorableTabs = props.workspaceState?.openTabs || []
  for (const filePath of restorableTabs) {
    ensureEditorTab(editorState, filePath)
  }
  const activePath = props.workspaceState?.activeTab || restorableTabs[0] || null
  if (activePath) {
    await loadFile(activePath)
    for (const filePath of restorableTabs) {
      if (filePath !== activePath) {
        ensureEditorTab(editorState, filePath)
      }
    }
    setActiveEditorTab(editorState, activePath)
    current.value = fileCache.value[activePath] || current.value
    emitState()
  }
}

watch(
  () => props.adapter.id,
  () => {
    restoreTabs().catch(() => {})
  },
  { immediate: true },
)

watch(
  () => [props.entry?.relativePath, props.entry?.updatedAt],
  ([relativePath]) => {
    if (!relativePath || props.entry?.isDir) {
      return
    }
    loadFile(relativePath).catch(() => {})
  },
)

defineExpose({
  refresh: async () => {
    if (!activeTab.value) return
    await loadFile(activeTab.value.filePath)
  },
  save: saveFile,
})
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col overflow-hidden">
    <!-- 紧凑顶部工具栏 -->
    <div class="desktop-file-preview-toolbar flex items-center border-b border-[var(--desktop-border)] px-2.5 py-2">
      <div class="flex min-w-0 flex-1 items-center gap-2">
        <span class="text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--desktop-soft)]">{{ panelLabel }}</span>
        <span class="truncate text-[11px] font-medium text-[var(--desktop-text)]">{{ activeTab?.title || '' }}</span>
        <NTag v-if="current" size="small" :bordered="false">{{ effectiveKind }}</NTag>
      </div>
      <div class="flex shrink-0 gap-1">
        <NButton v-if="isPdfPreview" size="small" tertiary @click="pdfViewerVisible = true">全屏阅读</NButton>
        <NButton v-if="isVideoPreview" size="small" tertiary @click="openMediaFullscreen">全屏播放</NButton>
        <NButton v-if="isTextLike" size="small" :loading="saving" @click="saveFile">保存</NButton>
        <NButton v-if="activeTab" size="small" tertiary @click="quoteCurrentFile">引用到对话</NButton>
        <!-- <NButton v-if="current" size="small" tertiary @click="openExternally">外部打开</NButton> -->
        <NButton v-if="current" size="small" tertiary @click="revealExternally">显示位置</NButton>
      </div>
    </div>
    <div class="desktop-file-preview-tabs border-b border-[var(--desktop-border)] px-2.5 py-1">
      <NTabs
        type="card"
        size="small"
        :value="editorState.activePath"
        closable
        @update:value="(value: string) => activateTab(value)"
        @close="requestCloseTab"
      >
        <NTabPane
          v-for="tab in editorState.tabs"
          :key="tab.filePath"
          :name="tab.filePath"
          :tab="tab.dirty ? `${tab.title} *` : tab.title"
          closable
        />
      </NTabs>
    </div>
    <div class="desktop-file-preview-content flex-1 min-h-0 overflow-hidden p-2">
      <NSpin :show="loading" class="h-full min-h-0">
        <NEmpty v-if="!activeTab" description="选择一个文件开始预览或编辑" />
        <div v-else-if="effectiveKind === 'image' && current?.dataUrl" class="h-full min-h-0">
          <DesktopImageViewer :src="current.dataUrl" :alt="activeTab?.title || '图片预览'" />
        </div>
        <div v-else-if="current?.kind === 'pdf' && current.dataUrl" class="desktop-file-preview-pdf h-full min-h-0 overflow-hidden rounded-[12px] border border-[var(--desktop-border)]">
          <iframe :src="current.dataUrl" class="desktop-pdf-frame" />
        </div>
        <div v-else-if="isMediaPreview" class="h-full min-h-0">
          <DesktopMediaPlayer
            ref="mediaPlayerRef"
            :key="`${activeTab?.filePath || 'media'}:${current?.size || 0}:${current?.previewState || 'ready'}`"
            :file="current!"
            :file-name="activeTab?.title || ''"
            :file-path="activeTab?.filePath || ''"
            source-label="本地文件"
            :show-fullscreen-button="effectiveKind === 'video' && Boolean(current?.dataUrl)"
            @retry="retryCurrentFile"
          />
        </div>
        <div v-else-if="isTextLike" class="h-full min-h-0">
          <div v-if="isEditorOnlyTextDocument" class="h-full min-h-0">
            <DesktopCodeEditor
              fill-height
              :model-value="activeTab?.draft || ''"
              :file-path="activeTab?.filePath || ''"
              :kind="effectiveKind"
              :paste-image-handler="handleMarkdownPasteImage"
              @ready="markdownPreviewSync.handleEditorReady"
              @request-save="saveFile"
              @scroll="markdownPreviewSync.handleEditorScroll"
              @open-link="handleEditorOpenLink"
              @quote-selection="handleEditorQuoteSelection"
              @update:model-value="handleDraftChange"
            />
          </div>
          <div class="desktop-file-preview-grid grid h-full min-h-0 grid-cols-1 gap-1.5 xl:grid-cols-2">
            <div class="desktop-file-preview-editor min-h-0">
              <DesktopCodeEditor
                fill-height
                :model-value="activeTab?.draft || ''"
                :file-path="activeTab?.filePath || ''"
                :kind="effectiveKind"
                :paste-image-handler="handleMarkdownPasteImage"
                @ready="markdownPreviewSync.handleEditorReady"
                @request-save="saveFile"
                @scroll="markdownPreviewSync.handleEditorScroll"
                @open-link="handleEditorOpenLink"
                @quote-selection="handleEditorQuoteSelection"
                @update:model-value="handleDraftChange"
              />
            </div>
            <div
              ref="previewSurfaceRef"
              class="desktop-file-preview-surface desktop-panel-muted desktop-scrollbar h-full min-h-0 p-2.5"
              :class="{ 'desktop-file-preview-surface--markdown': isMarkdownPreview }"
              @click="handleMarkdownPreviewClick"
              @wheel="markdownPreviewSync.handlePreviewWheel"
            >
              <div
                v-if="isMarkdownPreview"
                class="desktop-markdown-preview"
                v-html="markdownPreview.html"
              />
              <pre v-else class="whitespace-pre-wrap break-all text-sm text-[var(--desktop-muted)]">{{ activeTab?.draft }}</pre>
            </div>
          </div>
        </div>
        <div v-else class="desktop-file-preview-empty desktop-panel-muted flex h-full flex-col items-center justify-center gap-2.5 border-dashed">
          <div class="text-sm text-[var(--desktop-muted)]">该文件类型暂不支持应用内编辑</div>
          <NButton @click="openExternally">使用系统默认程序打开</NButton>
        </div>
      </NSpin>
    </div>
    <DesktopConfirmModal
      v-model:show="confirmingClose"
      title="关闭未保存的文件页签"
      message="当前文件还有未保存的修改。确认关闭后，本地未保存内容将被丢弃。"
      confirm-text="仍然关闭"
      danger
      @confirm="confirmCloseTab"
    />
    <NModal
      :show="pdfViewerVisible"
      preset="card"
      :style="{ width: 'calc(100vw - 32px)', maxWidth: '1440px' }"
      :bordered="false"
      :mask-closable="true"
      @update:show="(value) => { if (!value) pdfViewerVisible = false }"
    >
      <template #header>
        <div class="flex min-w-0 items-center gap-2">
          <span class="truncate text-sm font-semibold text-[var(--desktop-text)]">
            {{ activeTab?.title || 'PDF 阅读器' }}
          </span>
          <NTag size="small" :bordered="false" type="info">PDF</NTag>
        </div>
      </template>
      <div class="mb-3 flex items-center justify-between gap-3 text-xs text-[var(--desktop-soft)]">
        <span class="truncate">{{ activeTab?.filePath || '' }}</span>
        <div class="flex gap-2">
          <!-- <NButton size="small" secondary @click="openExternally">外部打开</NButton> -->
          <NButton size="small" @click="pdfViewerVisible = false">关闭</NButton>
        </div>
      </div>
      <div class="desktop-pdf-modal-shell">
        <iframe v-if="current?.dataUrl" :src="current.dataUrl" class="desktop-pdf-modal-frame" title="PDF 阅读器" />
        <NEmpty v-else description="当前 PDF 暂时不可预览" />
      </div>
    </NModal>
  </div>
</template>

<style scoped>
:deep(.n-spin-container) {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow: hidden;
  flex-direction: column;
}

:deep(.n-spin-content) {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow: hidden;
  flex-direction: column;
}

:deep(.n-tabs-tab) {
  border-radius: 10px 10px 0 0;
}

.desktop-file-preview-toolbar {
  background: var(--desktop-panel);
}

.desktop-file-preview-tabs {
  background: color-mix(in srgb, var(--desktop-panel) 90%, transparent);
}

.desktop-file-preview-content {
  background: color-mix(in srgb, var(--desktop-panel) 92%, transparent);
}

.desktop-file-preview-grid {
  align-items: stretch;
}

.desktop-file-preview-editor {
  min-width: 0;
  overflow: hidden;
}

.desktop-file-preview-surface {
  min-width: 0;
  overflow-y: auto;
  overflow-x: hidden;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
}

.desktop-file-preview-surface--markdown {
  scrollbar-width: none;
}

.desktop-file-preview-surface--markdown::-webkit-scrollbar {
  width: 0;
  height: 0;
}

.desktop-file-preview-pdf,
.desktop-pdf-modal-shell {
  background: var(--desktop-panel-strong);
}

.desktop-file-preview-empty {
  padding-inline: 16px;
}

.desktop-pdf-frame {
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
}

.desktop-pdf-modal-shell {
  min-height: min(82vh, 960px);
  overflow: hidden;
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
}

.desktop-pdf-modal-frame {
  display: block;
  width: 100%;
  height: min(82vh, 960px);
  border: 0;
}
</style>
