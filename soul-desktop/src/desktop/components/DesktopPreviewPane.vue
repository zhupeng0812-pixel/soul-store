<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { NButton, NEmpty, NModal, NSpin, NTabPane, NTabs, NTag, NTooltip, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopFileAdapter } from '../files/adapters'
import type {
  DesktopEditorTab,
  DesktopFileContent,
  DesktopFileEntry,
  DesktopWorkspaceFileQuoteRequest,
  DesktopWorkspaceViewState,
} from '../types'
import { resolveMarkdownWorkspacePath } from '../utils/markdown-link-target.mjs'
import { createObjectUrlFromDataUrl, revokeObjectUrl } from '../utils/blob-url.mjs'
import { resolveStructuredTextKind } from '../utils/file-preview-kind.mjs'
import {
  formatTextLanguageLabel,
  inferTextLanguageId,
  isTextLikePreviewKind,
} from '../../../shared/file-language.mjs'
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
import { useDesktopWorkspaceContext } from '../workspace/context'
import DesktopBlockSuiteMarkdownEditor from './DesktopBlockSuiteMarkdownEditor.vue'
import DesktopEmbeddedBrowserPane from './DesktopEmbeddedBrowserPane.vue'
import DesktopFileBreadcrumbNavigator from './DesktopFileBreadcrumbNavigator.vue'
import DesktopCodeEditor from './DesktopCodeEditor.vue'
import DesktopConfirmModal from './DesktopConfirmModal.vue'
import DesktopIcon from './DesktopIcon.vue'
import DesktopImageViewer from './DesktopImageViewer.vue'
import DesktopMediaPlayer from './DesktopMediaPlayer.vue'
import DesktopOverflowTooltip from './DesktopOverflowTooltip.vue'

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

const context = useDesktopWorkspaceContext()
const fileNavigation = context.fileNavigation
const message = useMessage()
const loading = ref(false)
const current = ref<DesktopFileContent | null>(null)
const saving = ref(false)
const confirmingClose = ref(false)
const closingTabPath = ref<string | null>(null)
const pdfViewerVisible = ref(false)
const pdfPreviewUrl = ref<string | null>(null)
const mediaPlayerRef = ref<{
  requestFullscreen: () => Promise<void>
  pause: () => void
} | null>(null)
const browserPaneRef = ref<{
  refresh?: () => void
} | null>(null)
const editorState = reactive(createEditorTabsState())
const fileCache = ref<Record<string, DesktopFileContent>>({})
const previewMode = ref<'file' | 'browser'>('file')
const browserUrl = ref<string | null>(null)
const browserTitle = ref<string | null>(null)
const browserPaneMounted = ref(false)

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
const effectiveLanguageId = computed(() =>
  inferTextLanguageId(
    activeTab.value?.filePath || '',
    effectiveKind.value || activeTab.value?.kind || 'text',
  ),
)

const isTextLike = computed(() => {
  return isTextLikePreviewKind(effectiveKind.value)
})
const kindTagLabel = computed(() =>
  isTextLike.value
    ? formatTextLanguageLabel(effectiveLanguageId.value, effectiveKind.value)
    : effectiveKind.value,
)

const isMarkdownDocument = computed(() => effectiveKind.value === 'markdown')
const isPdfPreview = computed(() => effectiveKind.value === 'pdf' && Boolean(pdfPreviewUrl.value))
const isMediaPreview = computed(() => ['audio', 'video'].includes(effectiveKind.value || ''))
const isVideoPreview = computed(() => effectiveKind.value === 'video' && Boolean(current.value?.dataUrl))
const panelLabel = computed(() => (isMediaPreview.value ? 'Media' : isTextLike.value ? 'Editor' : 'Preview'))
const isBrowserMode = computed(() => previewMode.value === 'browser')
let fileLoadRequestId = 0

async function savePreviewInBackground() {
  await saveFile({ silent: true, throwOnFailure: true })
}

async function handleOpenBreadcrumbDirectory(path: string) {
  try {
    await fileNavigation.openDirectoryPopover(path)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '加载目录失败')
  }
}

function handleCloseBreadcrumbDirectory() {
  fileNavigation.closeDirectoryPopover()
}

async function handleLoadBreadcrumbDirectory(path: string) {
  try {
    await fileNavigation.loadDirectoryBranch(path)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '加载目录失败')
  }
}

const unregisterPreviewSource = fileNavigation.registerPreviewSource(() => {
  if (!activeTab.value) {
    return null
  }
  return {
    relativePath: activeTab.value.filePath,
    dirty: activeTab.value.dirty,
    draft: activeTab.value.draft,
    saveInBackground: savePreviewInBackground,
  }
})

function normalizePreviewMode(value: unknown): 'file' | 'browser' {
  return value === 'browser' ? 'browser' : 'file'
}

function emitState() {
  const serialized = serializeEditorTabsState(editorState)
  emit('state-change', {
    openTabs: serialized.openTabs,
    activeTab: serialized.activeTab,
    selectedFile: serialized.activeTab,
    filePreviewMode: previewMode.value,
    lastBrowserUrl: browserUrl.value,
    lastBrowserTitle: browserTitle.value,
  })
  emit('active-path-change', serialized.activeTab)
}

function openEmbeddedBrowser() {
  browserPaneMounted.value = true
  previewMode.value = 'browser'
  emitState()
}

function closeEmbeddedBrowser() {
  previewMode.value = 'file'
  emitState()
}

function handleBrowserStateChange(patch: {
  lastBrowserUrl: string | null
  lastBrowserTitle: string | null
}) {
  browserUrl.value = patch.lastBrowserUrl
  browserTitle.value = patch.lastBrowserTitle
  emitState()
}

async function loadFile(relativePath: string) {
  const requestId = ++fileLoadRequestId
  if (!relativePath) {
    current.value = null
    return
  }
  loading.value = true
  try {
    const file = await props.adapter.read(relativePath)
    if (requestId !== fileLoadRequestId) {
      return
    }
    fileCache.value = {
      ...fileCache.value,
      [relativePath]: file,
    }
    loadEditorTabContent(editorState, relativePath, {
      title: relativePath.split('/').pop() || relativePath,
      kind: file.kind,
      content: file.content || '',
      absolutePath: file.absolutePath || null,
    })
    if ((props.entry?.relativePath || editorState.activePath || '') === relativePath) {
      current.value = file
    }
    emitState()
  } catch (error) {
    if (requestId !== fileLoadRequestId) {
      return
    }
    current.value = null
    message.error(error instanceof Error ? error.message : '读取文件失败')
  } finally {
    if (requestId === fileLoadRequestId) {
      loading.value = false
    }
  }
}

async function saveFile(options?: { silent?: boolean; throwOnFailure?: boolean }) {
  if (!activeTab.value || !isTextLike.value || !activeTab.value.dirty) return true
  const targetPath = activeTab.value.filePath
  const contentToSave = activeTab.value.draft
  const targetKind = current.value?.kind || activeTab.value.kind
  const targetAbsolutePath = activeTab.value.absolutePath || undefined
  saving.value = true
  try {
    await props.adapter.write(targetPath, contentToSave)
    markEditorTabSaved(editorState, targetPath, contentToSave)
    fileCache.value = {
      ...fileCache.value,
      [targetPath]: {
        ...(fileCache.value[targetPath] || {}),
        kind: targetKind,
        size: contentToSave.length,
        content: contentToSave,
        absolutePath: targetAbsolutePath,
      },
    }
    if ((props.entry?.relativePath || editorState.activePath || '') === targetPath) {
      current.value = {
        ...(current.value || {}),
        kind: targetKind,
        size: contentToSave.length,
        content: contentToSave,
        absolutePath: targetAbsolutePath,
      }
    }
    if (!options?.silent) {
      message.success('文件已保存')
    }
    context.fileNavigation.clearPendingSaveFailure(targetPath)
    emitState()
    emit('saved')
    return true
  } catch (error) {
    const failure = error instanceof Error ? error : new Error('保存失败')
    message.error(failure.message)
    if (options?.throwOnFailure) {
      throw failure
    }
    return false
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

function retryCurrentFile() {
  if (!activeTab.value) return
  loadFile(activeTab.value.filePath).catch(() => {})
}

function resetPdfPreviewUrl() {
  revokeObjectUrl(pdfPreviewUrl.value)
  pdfPreviewUrl.value = null
}

async function activateTab(filePath: string | null) {
  if (!filePath) {
    current.value = null
    return
  }
  if (activeTab.value?.filePath && activeTab.value.filePath !== filePath && activeTab.value.dirty) {
    const saved = await saveFile({ silent: true })
    if (saved === false) return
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
    browserPaneMounted.value = normalizePreviewMode(props.workspaceState?.filePreviewMode) === 'browser'
    restoreTabs().catch(() => {})
  },
  { immediate: true },
)

watch(
  () => [
    props.workspaceState?.filePreviewMode,
    props.workspaceState?.lastBrowserUrl,
    props.workspaceState?.lastBrowserTitle,
  ] as const,
  ([mode, nextUrl, nextTitle]) => {
    previewMode.value = normalizePreviewMode(mode)
    browserUrl.value = nextUrl || null
    browserTitle.value = nextTitle || null
    if (previewMode.value === 'browser') {
      browserPaneMounted.value = true
    }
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

watch(
  () => activeTab.value?.filePath || null,
  (filePath) => {
    context.fileNavigation.currentPath.value = filePath
  },
  { immediate: true },
)

watch(
  () => (current.value?.kind === 'pdf' ? current.value?.dataUrl || '' : ''),
  (dataUrl) => {
    resetPdfPreviewUrl()
    if (!dataUrl) return
    pdfPreviewUrl.value = createObjectUrlFromDataUrl(dataUrl)
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  unregisterPreviewSource()
  resetPdfPreviewUrl()
})

defineExpose({
  refresh: async () => {
    if (isBrowserMode.value) {
      browserPaneRef.value?.refresh?.()
      return
    }
    if (!activeTab.value) return
    await loadFile(activeTab.value.filePath)
  },
  save: saveFile,
})
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col overflow-hidden">
    <DesktopEmbeddedBrowserPane
      v-if="browserPaneMounted"
      v-show="isBrowserMode"
      ref="browserPaneRef"
      :initial-url="browserUrl"
      :initial-title="browserTitle"
      @close="closeEmbeddedBrowser"
      @state-change="handleBrowserStateChange"
    />
    <div v-show="!isBrowserMode" class="flex min-h-0 flex-1 flex-col overflow-hidden">
      <!-- 紧凑顶部工具栏 -->
      <div class="desktop-file-preview-toolbar desktop-pane-toolbar flex items-center border-b border-[var(--desktop-border)] px-2.5 py-2">
        <div class="flex min-w-0 flex-1 items-center gap-2">
          <span class="text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--desktop-soft)]">{{ panelLabel }}</span>
          <DesktopFileBreadcrumbNavigator
            class="min-w-0 flex-1"
            :segments="fileNavigation.breadcrumbSegments.value"
            :popover-anchor-path="fileNavigation.breadcrumbPopover.value.visible ? fileNavigation.breadcrumbPopover.value.anchorPath : null"
            :popover-root-path="fileNavigation.breadcrumbPopover.value.visible ? fileNavigation.breadcrumbPopover.value.rootPath : null"
            :popover-path="fileNavigation.breadcrumbPopover.value.visible ? fileNavigation.breadcrumbPopover.value.activePath : null"
            :get-directory-options="fileNavigation.getPopoverOptions"
            :get-directory-status="fileNavigation.getDirectoryStatus"
            :pending-save-failures="fileNavigation.pendingSaveFailures.value"
            @open-directory="(path) => { void handleOpenBreadcrumbDirectory(path) }"
            @close-directory="handleCloseBreadcrumbDirectory"
            @load-directory="(path) => { void handleLoadBreadcrumbDirectory(path) }"
            @select-file="(path) => { void fileNavigation.openRelativePath(path) }"
          />
          <NTag v-if="current" size="small" :bordered="false">{{ kindTagLabel }}</NTag>
        </div>
        <div class="flex shrink-0 gap-1">
          <NTooltip trigger="hover">
            <template #trigger>
              <NButton size="small" quaternary circle class="desktop-workspace-toolbar-button" aria-label="打开浏览器" @click="openEmbeddedBrowser">
                <template #icon>
                  <DesktopIcon name="chrome" :size="14" />
                </template>
              </NButton>
            </template>
            打开浏览器
          </NTooltip>
          <NTooltip v-if="isPdfPreview" trigger="hover">
            <template #trigger>
              <NButton size="small" quaternary circle class="desktop-workspace-toolbar-button" aria-label="全屏阅读" @click="pdfViewerVisible = true">
                <template #icon>
                  <DesktopIcon name="fit-screen" :size="14" />
                </template>
              </NButton>
            </template>
            全屏阅读
          </NTooltip>
          <NTooltip v-if="isVideoPreview" trigger="hover">
            <template #trigger>
              <NButton size="small" quaternary circle class="desktop-workspace-toolbar-button" aria-label="全屏播放" @click="openMediaFullscreen">
                <template #icon>
                  <DesktopIcon name="fit-screen" :size="14" />
                </template>
              </NButton>
            </template>
            全屏播放
          </NTooltip>
          <NTooltip v-if="isTextLike" trigger="hover">
            <template #trigger>
              <NButton
                size="small"
                quaternary
                circle
                class="desktop-workspace-toolbar-button"
                :loading="saving"
                aria-label="保存文件"
                @click="() => { void saveFile() }"
              >
                <template #icon>
                  <DesktopIcon name="save" :size="14" />
                </template>
              </NButton>
            </template>
            保存
          </NTooltip>
          <NTooltip v-if="activeTab" trigger="hover">
            <template #trigger>
              <NButton size="small" quaternary circle class="desktop-workspace-toolbar-button" aria-label="引用到对话" @click="quoteCurrentFile">
                <template #icon>
                  <DesktopIcon name="quote" :size="14" />
                </template>
              </NButton>
            </template>
            引用到对话
          </NTooltip>
          <!-- <NButton v-if="current" size="small" tertiary @click="openExternally">外部打开</NButton> -->
          <NTooltip v-if="current" trigger="hover">
            <template #trigger>
              <NButton size="small" quaternary circle class="desktop-workspace-toolbar-button" aria-label="显示位置" @click="revealExternally">
                <template #icon>
                  <DesktopIcon name="handoff" :size="14" />
                </template>
              </NButton>
            </template>
            显示位置
          </NTooltip>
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
          <div v-else-if="current?.kind === 'pdf' && pdfPreviewUrl" class="desktop-file-preview-pdf h-full min-h-0 overflow-hidden rounded-[12px] border border-[var(--desktop-border)]">
            <iframe :src="pdfPreviewUrl" class="desktop-pdf-frame" />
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
            <DesktopBlockSuiteMarkdownEditor
              v-if="isMarkdownDocument"
              class="h-full min-h-0"
              :model-value="activeTab?.draft || ''"
              :file-path="activeTab?.filePath || ''"
              :readonly="false"
              @request-save="saveFile"
              @open-link="handleEditorOpenLink"
              @quote-selection="handleEditorQuoteSelection"
              @update:model-value="handleDraftChange"
            />
            <DesktopCodeEditor
              v-else
              fill-height
              :model-value="activeTab?.draft || ''"
              :file-path="activeTab?.filePath || ''"
              :kind="effectiveKind"
              @request-save="saveFile"
              @open-link="handleEditorOpenLink"
              @quote-selection="handleEditorQuoteSelection"
              @update:model-value="handleDraftChange"
            />
          </div>
          <div v-else class="desktop-file-preview-empty desktop-panel-muted flex h-full flex-col items-center justify-center gap-2.5 border-dashed">
            <div class="text-sm text-[var(--desktop-muted)]">该文件类型暂不支持应用内编辑</div>
            <NButton @click="openExternally">使用系统默认程序打开</NButton>
          </div>
        </NSpin>
      </div>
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
          <DesktopOverflowTooltip
            class="truncate text-sm font-semibold text-[var(--desktop-text)]"
            :content="activeTab?.title || 'PDF 阅读器'"
          >
            {{ activeTab?.title || 'PDF 阅读器' }}
          </DesktopOverflowTooltip>
          <NTag size="small" :bordered="false" type="info">PDF</NTag>
        </div>
      </template>
      <div class="mb-3 flex items-center justify-between gap-3 text-xs text-[var(--desktop-soft)]">
        <DesktopOverflowTooltip class="truncate" :content="activeTab?.filePath || ''">
          {{ activeTab?.filePath || '' }}
        </DesktopOverflowTooltip>
        <div class="flex gap-2">
          <!-- <NButton size="small" secondary @click="openExternally">外部打开</NButton> -->
          <NButton size="small" @click="pdfViewerVisible = false">关闭</NButton>
        </div>
      </div>
      <div class="desktop-pdf-modal-shell">
        <iframe v-if="pdfPreviewUrl" :src="pdfPreviewUrl" class="desktop-pdf-modal-frame" title="PDF 阅读器" />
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
