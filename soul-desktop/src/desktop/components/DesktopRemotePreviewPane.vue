<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { NButton, NEmpty, NModal, NPopconfirm, NSpin, NTag, NTooltip, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { normalizeSafeExternalUrl } from '../../../shared/external-links.mjs'
import DesktopIcon from './DesktopIcon.vue'
import DesktopCodeEditor from './DesktopCodeEditor.vue'
import DesktopImageViewer from './DesktopImageViewer.vue'
import DesktopMediaPlayer from './DesktopMediaPlayer.vue'
import DesktopRemoteOfficeEditor from './DesktopRemoteOfficeEditor.vue'
import type {
  DesktopFileContent,
  DesktopFileEntry,
  DesktopWorkspaceFileQuoteRequest,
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
const props = defineProps<{
  workspaceId?: string | null
  instanceId: string
  entry: DesktopFileEntry | null
  bridgeConnected?: boolean
  refreshingFiles?: boolean
  uploadingFiles?: boolean
  officeSyncState?: {
    phase: string
    localPath?: string
    syncedAt?: string | null
    error?: string
  } | null
  onOpenOfficeDocument?: () => void
  onRefreshFiles?: () => void | Promise<void>
  onCreateDirectory?: () => void
  onUploadFiles?: () => void
  onDeleteSelected?: () => void
}>()

const emit = defineEmits<{
  (e: 'saved'): void
  (e: 'files-changed'): void
  (e: 'open-file', relativePath: string): void
  (e: 'quote-selection', request: DesktopWorkspaceFileQuoteRequest): void
}>()

const message = useMessage()
const loading = ref(false)
const current = ref<DesktopFileContent | null>(null)
const draft = ref('')
const saving = ref(false)
const pdfViewerVisible = ref(false)
const mediaPlayerRef = ref<{
  requestFullscreen: () => Promise<void>
  pause: () => void
} | null>(null)
const previewSurfaceRef = ref<HTMLElement | null>(null)
const EMPTY_MARKDOWN_PREVIEW: MarkdownPreviewRenderResult = {
  html: '',
}
const effectiveKind = computed(() =>
  resolveStructuredTextKind(
    current.value?.kind,
    props.entry?.relativePath || props.entry?.name || '',
    props.entry?.previewKind || undefined,
  ),
)
const isTextLike = computed(() => {
  const kind = effectiveKind.value
  return ['text', 'markdown', 'json', 'csv'].includes(kind || '')
})

const isEditorOnlyTextDocument = computed(() =>
  effectiveKind.value === 'markdown'
  || /\.(txt|txet)$/i.test(String(props.entry?.relativePath || props.entry?.name || '')),
)

const panelLabel = computed(() => (isTextLike.value ? 'Remote Editor' : 'Remote Preview'))

const isPdfPreview = computed(() => effectiveKind.value === 'pdf' && Boolean(current.value?.dataUrl))
const isMediaPreview = computed(() => ['audio', 'video'].includes(effectiveKind.value || ''))
const isVideoPreview = computed(() => effectiveKind.value === 'video' && Boolean(current.value?.dataUrl))
const isMarkdownPreview = computed(() => effectiveKind.value === 'markdown')
const isOfficeDocumentSelected = computed(() =>
  /\.(doc|docx|xls|xlsx|csv)$/i.test(String(props.entry?.relativePath || props.entry?.name || '')),
)

const markdownPreview = computed(() => {
  if (!isMarkdownPreview.value) return EMPTY_MARKDOWN_PREVIEW
  return renderMarkdownPreviewWithBlocks(draft.value)
})

const markdownPreviewSync = useMarkdownPreviewSync({
  enabled: isMarkdownPreview,
  previewHtml: computed(() => markdownPreview.value.html),
  previewContainer: previewSurfaceRef,
})

function handleDraftUpdate(value: string) {
  draft.value = value
}

function handleEditorOpenLink(target: string) {
  const relativePath = resolveMarkdownWorkspacePath(props.entry?.relativePath || props.entry?.name || '', target)
  if (!relativePath) return
  emit('open-file', relativePath)
}

function handleEditorQuoteSelection(payload: {
  text: string
  lineStart: number | null
  lineEnd: number | null
  columnStart: number | null
  columnEnd: number | null
}) {
  if (!props.workspaceId || !props.entry?.relativePath) return
  emit('quote-selection', {
    workspaceId: props.workspaceId,
    filePath: props.entry.relativePath,
    fileKind: effectiveKind.value || current.value?.kind || props.entry.previewKind || 'text',
    selectionText: payload.text,
    lineStart: payload.lineStart,
    lineEnd: payload.lineEnd,
    columnStart: payload.columnStart,
    columnEnd: payload.columnEnd,
    language: inferWorkspaceFileQuoteLanguage(
      props.entry.relativePath,
      effectiveKind.value || current.value?.kind || props.entry.previewKind || 'text',
    ),
  })
}

function quoteCurrentFile() {
  if (!props.workspaceId || !props.entry?.relativePath) return
  emit('quote-selection', createWorkspaceFileReferenceRequest(
    props.workspaceId,
    props.entry.relativePath,
    effectiveKind.value || current.value?.kind || props.entry.previewKind || 'text',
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
  if (!props.instanceId || !props.entry?.relativePath) {
    throw new Error('当前远程工作区未准备好，无法插入图片')
  }

  const targetDir = dirnameForFilePath(props.entry.relativePath)
  const uploaded = await desktopApi.cloud.uploadFiles(
    props.instanceId,
    [payload.sourcePath],
    targetDir || undefined,
  )
  const uploadedPath = uploaded.uploaded[0] || joinWorkspacePath(targetDir, payload.sourceName)
  emit('files-changed')
  return {
    markdownTarget: buildMarkdownRelativePath(props.entry.relativePath, uploadedPath),
    altText: inferPastedImageAltText(payload.sourceName),
  }
}

async function loadFile() {
  if (!props.entry || props.entry.isDir) {
    current.value = null
    draft.value = ''
    return
  }
  if (isOfficeDocumentSelected.value) {
    current.value = null
    draft.value = ''
    loading.value = false
    return
  }
  loading.value = true
  try {
    current.value = await desktopApi.cloud.readFile(props.instanceId, props.entry.relativePath)
    draft.value = current.value.content || ''
  } catch (error) {
    current.value = null
    draft.value = ''
    message.error(error instanceof Error ? error.message : '读取远程文件失败')
  } finally {
    loading.value = false
  }
}

async function saveFile() {
  if (!props.entry || !isTextLike.value) return
  saving.value = true
  try {
    await desktopApi.cloud.writeFile(props.instanceId, props.entry.relativePath, draft.value)
    message.success('远程文件已保存')
    emit('saved')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '保存失败')
  } finally {
    saving.value = false
  }
}

async function downloadFile(openAfterDownload = false) {
  if (!props.entry || props.entry.isDir) return
  const targetDir = await desktopApi.app.selectDirectory()
  if (!targetDir) return
  const result = await desktopApi.cloud.downloadFile(props.instanceId, props.entry.relativePath, targetDir)
  if (openAfterDownload) {
    await desktopApi.app.openPath(result.savedTo)
  }
  message.success(`文件已下载到 ${result.savedTo}`)
}

async function openExternalFile() {
  await downloadFile(true)
}

async function openMediaFullscreen() {
  if (!isVideoPreview.value) return
  await mediaPlayerRef.value?.requestFullscreen()
}

function retryLoadFile() {
  loadFile().catch(() => {})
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

watch(() => [props.instanceId, props.entry?.relativePath].join('::'), loadFile, { immediate: true })

defineExpose({
  refresh: loadFile,
  save: saveFile,
})
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col">
    <div class="flex items-center border-b border-[var(--desktop-border)] px-2 py-1.5">
      <div class="flex min-w-0 flex-1 items-center gap-2">
        <span class="text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--desktop-soft)]">{{ panelLabel }}</span>
        <span class="truncate text-[11px] font-medium text-[var(--desktop-text)]">{{ entry?.name || '' }}</span>
        <NTag v-if="current" size="small" :bordered="false">{{ effectiveKind }}</NTag>
      </div>
      <div class="flex shrink-0 gap-1">
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :disabled="bridgeConnected === false"
              :loading="refreshingFiles"
              aria-label="刷新文件"
              @click="onRefreshFiles?.()"
            >
              <template #icon>
                <DesktopIcon name="refresh" :size="14" />
              </template>
            </NButton>
          </template>
          刷新文件
        </NTooltip>
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :disabled="!bridgeConnected"
              aria-label="新建目录"
              @click="onCreateDirectory?.()"
            >
              <template #icon>
                <DesktopIcon name="plus" :size="14" />
              </template>
            </NButton>
          </template>
          新建目录
        </NTooltip>
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :loading="uploadingFiles"
              :disabled="!bridgeConnected"
              aria-label="上传文件"
              @click="onUploadFiles?.()"
            >
              <template #icon>
                <DesktopIcon name="upload" :size="14" />
              </template>
            </NButton>
          </template>
          上传文件
        </NTooltip>
        <NPopconfirm
          :disabled="!bridgeConnected || !entry"
          @positive-click="onDeleteSelected?.()"
        >
          <template #trigger>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton
                  size="small"
                  quaternary
                  circle
                  type="error"
                  :disabled="!bridgeConnected || !entry"
                  aria-label="删除选中项"
                >
                  <template #icon>
                    <DesktopIcon name="trash" :size="14" />
                  </template>
                </NButton>
              </template>
              删除选中项
            </NTooltip>
          </template>
          确认删除“{{ entry?.name || '当前项' }}”？
        </NPopconfirm>
        <NButton v-if="isPdfPreview" size="small" tertiary @click="pdfViewerVisible = true">全屏阅读</NButton>
        <NButton v-if="isVideoPreview" size="small" tertiary @click="openMediaFullscreen">全屏播放</NButton>
        <NButton v-if="isTextLike" size="small" :loading="saving" @click="saveFile">保存</NButton>
        <NButton v-if="entry && !entry.isDir" size="small" tertiary @click="quoteCurrentFile">引用到对话</NButton>
        <!-- <NButton v-if="entry && !entry.isDir" size="small" tertiary @click="openExternalFile">外部打开</NButton> -->
        <NButton v-if="entry && !entry.isDir" size="small" tertiary @click="() => downloadFile()">下载</NButton>
      </div>
    </div>
    <div class="flex-1 min-h-0 overflow-hidden px-2 pb-2 pt-2">
      <NSpin :show="loading" class="h-full min-h-0">
        <NEmpty v-if="!entry || entry.isDir" description="选择一个文件开始预览或编辑" />
        <div
          v-else-if="isOfficeDocumentSelected"
          class="h-full min-h-0"
        >
          <DesktopRemoteOfficeEditor
            :instance-id="instanceId"
            :entry="entry"
            :office-sync-state="officeSyncState"
            :on-open-desktop-document="onOpenOfficeDocument"
          />
        </div>
        <div v-else-if="effectiveKind === 'image' && current?.dataUrl" class="h-full min-h-0">
          <DesktopImageViewer :src="current.dataUrl" :alt="entry?.name || '图片预览'" />
        </div>
        <div
          v-else-if="current?.kind === 'pdf' && current.dataUrl"
          class="h-full min-h-0 overflow-hidden rounded-[12px] border border-[var(--desktop-border)] bg-white"
        >
          <iframe :src="current.dataUrl" class="desktop-pdf-frame" />
        </div>
        <div v-else-if="isMediaPreview" class="h-full min-h-0">
          <DesktopMediaPlayer
            ref="mediaPlayerRef"
            :key="`${entry?.relativePath || 'media'}:${current?.size || 0}:${current?.previewState || 'ready'}`"
            :file="current!"
            :file-name="entry?.name || ''"
            :file-path="entry?.relativePath || ''"
            source-label="远程文件"
            :show-fullscreen-button="effectiveKind === 'video' && Boolean(current?.dataUrl)"
            @retry="retryLoadFile"
          />
        </div>
        <div v-else-if="isTextLike" class="h-full min-h-0">
          <div v-if="isEditorOnlyTextDocument" class="h-full min-h-0">
            <DesktopCodeEditor
              fill-height
              :model-value="draft"
              :file-path="entry?.relativePath || ''"
              :kind="effectiveKind"
              :paste-image-handler="handleMarkdownPasteImage"
              @ready="markdownPreviewSync.handleEditorReady"
              @request-save="saveFile"
              @scroll="markdownPreviewSync.handleEditorScroll"
              @open-link="handleEditorOpenLink"
              @quote-selection="handleEditorQuoteSelection"
              @update:model-value="handleDraftUpdate"
            />
          </div>
          <div v-else class="desktop-remote-preview-grid grid h-full min-h-0 grid-cols-1 gap-1.5 xl:grid-cols-2">
            <div class="desktop-remote-preview-editor min-h-0">
              <DesktopCodeEditor
                fill-height
                :model-value="draft"
                :file-path="entry?.relativePath || ''"
                :kind="effectiveKind"
                :paste-image-handler="handleMarkdownPasteImage"
                @ready="markdownPreviewSync.handleEditorReady"
                @request-save="saveFile"
                @scroll="markdownPreviewSync.handleEditorScroll"
                @open-link="handleEditorOpenLink"
                @quote-selection="handleEditorQuoteSelection"
                @update:model-value="handleDraftUpdate"
              />
            </div>
            <div
              ref="previewSurfaceRef"
              class="desktop-panel-muted desktop-scrollbar desktop-remote-preview-surface h-full min-h-0 p-2.5"
              :class="{ 'desktop-remote-preview-surface--markdown': isMarkdownPreview }"
              @click="handleMarkdownPreviewClick"
              @wheel="markdownPreviewSync.handlePreviewWheel"
            >
              <div
                v-if="isMarkdownPreview"
                class="desktop-markdown-preview"
                v-html="markdownPreview.html"
              />
              <pre v-else class="whitespace-pre-wrap break-all text-sm text-stone-700">{{ draft }}</pre>
            </div>
          </div>
        </div>
        <div
          v-else
          class="desktop-panel-muted flex h-full flex-col items-center justify-center gap-2.5 border-dashed"
        >
          <div class="text-sm text-[var(--desktop-muted)]">该文件类型暂不支持应用内编辑</div>
          <NButton @click="() => downloadFile()">下载后用系统程序打开</NButton>
        </div>
      </NSpin>
    </div>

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
            {{ entry?.name || 'PDF 阅读器' }}
          </span>
          <NTag size="small" :bordered="false" type="info">PDF</NTag>
        </div>
      </template>
      <div class="mb-3 flex items-center justify-between gap-3 text-xs text-[var(--desktop-soft)]">
        <span class="truncate">{{ entry?.relativePath || '' }}</span>
        <div class="flex gap-2">
          <NButton size="small" secondary @click="() => downloadFile()">下载</NButton>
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
  flex-direction: column;
  min-height: 0;
  min-width: 0;
  overflow: hidden;
}

:deep(.n-spin-content) {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow: hidden;
  flex-direction: column;
}

.desktop-remote-preview-grid {
  align-items: stretch;
}

.desktop-remote-preview-editor {
  min-height: 0;
  min-width: 0;
  overflow: hidden;
}

.desktop-remote-preview-surface {
  min-width: 0;
  overflow-y: auto;
  overflow-x: hidden;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
}

.desktop-remote-preview-surface--markdown {
  scrollbar-width: none;
}

.desktop-remote-preview-surface--markdown::-webkit-scrollbar {
  width: 0;
  height: 0;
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
  background: white;
}

.desktop-pdf-modal-frame {
  display: block;
  width: 100%;
  height: min(82vh, 960px);
  border: 0;
}
</style>
