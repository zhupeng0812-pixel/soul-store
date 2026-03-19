<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { NButton, NEmpty, NModal, NPopconfirm, NSpin, NTag, NTooltip, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { normalizeSafeExternalUrl } from '../../../shared/external-links.mjs'
import DesktopIcon from './DesktopIcon.vue'
import DesktopCodeEditor from './DesktopCodeEditor.vue'
import DesktopImageViewer from './DesktopImageViewer.vue'
import DesktopMediaPlayer from './DesktopMediaPlayer.vue'
import type { DesktopFileContent, DesktopFileEntry } from '../types'
import {
  renderMarkdownPreviewWithBlocks,
  type MarkdownPreviewRenderResult,
} from '../utils/markdown-preview'
import { useMarkdownPreviewSync } from '../utils/markdown-preview-sync'

const props = defineProps<{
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
  onRefreshFiles?: () => void
  onCreateDirectory?: () => void
  onUploadFiles?: () => void
  onDeleteSelected?: () => void
}>()

const emit = defineEmits<{
  (e: 'saved'): void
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
  blocks: [],
}
const isTextLike = computed(() => {
  const kind = current.value?.kind
  return ['text', 'markdown', 'json', 'csv'].includes(kind || '')
})

const isEditorOnlyTextDocument = computed(() =>
  /\.(txt|txet)$/i.test(String(props.entry?.relativePath || props.entry?.name || '')),
)

const isPdfPreview = computed(() => current.value?.kind === 'pdf' && Boolean(current.value?.dataUrl))
const isMediaPreview = computed(() => ['audio', 'video'].includes(current.value?.kind || ''))
const isVideoPreview = computed(() => current.value?.kind === 'video' && Boolean(current.value?.dataUrl))
const isMarkdownPreview = computed(() => current.value?.kind === 'markdown')
const isOfficeDocumentSelected = computed(() =>
  /\.(doc|docx)$/i.test(String(props.entry?.relativePath || props.entry?.name || '')),
)

const markdownPreview = computed(() => {
  if (!isMarkdownPreview.value) return EMPTY_MARKDOWN_PREVIEW
  return renderMarkdownPreviewWithBlocks(draft.value)
})

const markdownPreviewSync = useMarkdownPreviewSync({
  enabled: isMarkdownPreview,
  previewBlocks: computed(() => markdownPreview.value.blocks),
  previewContainer: previewSurfaceRef,
})

function handleDraftUpdate(value: string) {
  draft.value = value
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
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col">
    <div class="flex items-center border-b border-[var(--desktop-border)] px-2 py-1.5">
      <div class="flex min-w-0 flex-1 items-center gap-2">
        <span class="text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--desktop-soft)]">Remote Preview</span>
        <span class="truncate text-[11px] font-medium text-[var(--desktop-text)]">{{ entry?.name || '' }}</span>
        <NTag v-if="current" size="small" :bordered="false">{{ current.kind }}</NTag>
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
        <NButton
          v-if="isOfficeDocumentSelected"
          size="small"
          tertiary
          @click="onOpenOfficeDocument?.()"
        >
          ONLYOFFICE
        </NButton>
        <NButton v-if="isPdfPreview" size="small" tertiary @click="pdfViewerVisible = true">全屏阅读</NButton>
        <NButton v-if="isVideoPreview" size="small" tertiary @click="openMediaFullscreen">全屏播放</NButton>
        <NButton v-if="isTextLike" size="small" :loading="saving" @click="saveFile">保存</NButton>
        <!-- <NButton v-if="entry && !entry.isDir" size="small" tertiary @click="openExternalFile">外部打开</NButton> -->
        <NButton v-if="entry && !entry.isDir" size="small" tertiary @click="() => downloadFile()">下载</NButton>
      </div>
    </div>
    <div class="flex-1 min-h-0 overflow-hidden px-2 pb-2 pt-2">
      <NSpin :show="loading" class="h-full min-h-0">
        <NEmpty v-if="!entry || entry.isDir" description="选择一个文件开始预览或编辑" />
        <div
          v-else-if="isOfficeDocumentSelected"
          class="desktop-panel-muted flex h-full flex-col justify-center gap-2.5 border-dashed px-4"
        >
          <div>
            <div class="text-base font-semibold text-[var(--desktop-text)]">
              已在 ONLYOFFICE 中打开
            </div>
            <div class="mt-2 text-sm leading-7 text-[var(--desktop-muted)]">
              当前文档使用本地副本编辑，保存后会自动回传到远程工作区。
            </div>
          </div>
          <div class="rounded-[12px] border border-[var(--desktop-border)] bg-[var(--desktop-panel)] px-3 py-2 text-xs leading-5 text-[var(--desktop-muted)]">
            <div>状态：{{ props.officeSyncState?.phase || 'opening' }}</div>
            <div v-if="props.officeSyncState?.syncedAt">
              最近同步：{{ props.officeSyncState?.syncedAt }}
            </div>
            <div v-if="props.officeSyncState?.localPath" class="break-all">
              本地副本：{{ props.officeSyncState?.localPath }}
            </div>
            <div v-if="props.officeSyncState?.error" class="text-rose-600">
              同步失败：{{ props.officeSyncState?.error }}
            </div>
          </div>
          <div class="flex gap-2">
            <NButton type="primary" @click="onOpenOfficeDocument?.()">重新打开</NButton>
            <NButton secondary @click="() => downloadFile()">下载副本</NButton>
          </div>
        </div>
        <div v-else-if="current?.kind === 'image' && current.dataUrl" class="h-full min-h-0">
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
            :show-fullscreen-button="current?.kind === 'video' && Boolean(current?.dataUrl)"
            @retry="retryLoadFile"
          />
        </div>
        <div v-else-if="isTextLike" class="h-full min-h-0">
          <div v-if="isEditorOnlyTextDocument" class="h-full min-h-0">
            <DesktopCodeEditor
              fill-height
              :model-value="draft"
              :file-path="entry?.relativePath || ''"
              :kind="current?.kind || 'text'"
              @ready="markdownPreviewSync.handleEditorReady"
              @scroll="markdownPreviewSync.handleEditorScroll"
              @update:model-value="handleDraftUpdate"
            />
          </div>
          <div v-else class="desktop-remote-preview-grid grid h-full min-h-0 grid-cols-1 gap-1.5 xl:grid-cols-2">
            <div class="desktop-remote-preview-editor min-h-0">
              <DesktopCodeEditor
                fill-height
                :model-value="draft"
                :file-path="entry?.relativePath || ''"
                :kind="current?.kind || 'text'"
                @ready="markdownPreviewSync.handleEditorReady"
                @scroll="markdownPreviewSync.handleEditorScroll"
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
                v-if="current?.kind === 'markdown'"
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
  flex-direction: column;
  height: 100%;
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
