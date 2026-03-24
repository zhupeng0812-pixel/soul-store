<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { NButton, NCascader, NEmpty, NInput, NModal, NPopconfirm, NSpin, NTag, NTooltip, useMessage, type CascaderOption } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopIcon from './DesktopIcon.vue'
import DesktopBlockSuiteMarkdownEditor from './DesktopBlockSuiteMarkdownEditor.vue'
import DesktopCodeEditor from './DesktopCodeEditor.vue'
import DesktopImageViewer from './DesktopImageViewer.vue'
import DesktopMediaPlayer from './DesktopMediaPlayer.vue'
import DesktopOverflowTooltip from './DesktopOverflowTooltip.vue'
import DesktopRemoteOfficeEditor from './DesktopRemoteOfficeEditor.vue'
import type {
  DesktopFileContent,
  DesktopFileEntry,
  DesktopWorkspaceFileQuoteRequest,
} from '../types'
import { filterDefaultWorkspaceEntries, getHiddenWorkspaceRootKey } from '../utils/file-tree.mjs'
import { shouldBypassSilentRemoteOfficeSaveError } from '../utils/remote-workspace.mjs'
import { resolveMarkdownWorkspacePath } from '../utils/markdown-link-target.mjs'
import { createObjectUrlFromDataUrl, revokeObjectUrl } from '../utils/blob-url.mjs'
import { resolveStructuredTextKind } from '../utils/file-preview-kind.mjs'
import {
  formatTextLanguageLabel,
  guessPreviewKindFromPath,
  inferTextLanguageId,
  isTextLikePreviewKind,
} from '../../../shared/file-language.mjs'
import {
  createWorkspaceFileReferenceRequest,
  inferWorkspaceFileQuoteLanguage,
} from '../utils/workspace-file-quote'
const props = defineProps<{
  workspaceId?: string | null
  instanceId: string
  entry: DesktopFileEntry | null
  selectedPath?: string | null
  bridgeConnected?: boolean
  sidebarCollapsed?: boolean
  refreshingFiles?: boolean
  uploadingFiles?: boolean
  officeSyncState?: {
    phase: string
    localPath?: string
    syncedAt?: string | null
    error?: string
  } | null
  onToggleSidebar?: () => void
  onSelectEntry?: (entry: DesktopFileEntry | null) => void | Promise<void>
  onOpenOfficeDocument?: () => void
  onRefreshFiles?: () => void | Promise<void>
  onUploadFiles?: () => void
  onDeleteSelected?: () => void
}>()

const emit = defineEmits<{
  (e: 'saved'): void
  (e: 'files-changed'): void
  (e: 'open-file', relativePath: string): void
  (e: 'quote-selection', request: DesktopWorkspaceFileQuoteRequest): void
  (e: 'renamed', entry: DesktopFileEntry): void
}>()

interface RemoteFileCascaderOption extends CascaderOption {
  label: string
  value: string
  relativePath: string
  isDir: boolean
  isLeaf: boolean
  previewKind: string
  size: number
  children?: RemoteFileCascaderOption[]
}

const message = useMessage()
const loading = ref(false)
const current = ref<DesktopFileContent | null>(null)
const draft = ref('')
const saving = ref(false)
const renamingFileName = ref(false)
const renameFileNameDraft = ref('')
const renamingFileNamePending = ref(false)
const renameInputRef = ref<{
  focus?: () => void
  select?: () => void
} | null>(null)
const pdfViewerVisible = ref(false)
const pdfPreviewUrl = ref<string | null>(null)
const mediaPlayerRef = ref<{
  requestFullscreen: () => Promise<void>
  pause: () => void
} | null>(null)
const officeEditorRef = ref<{
  save?: () => Promise<{
    ok: true
    status: 'saved' | 'no_changes'
    callbackStatus: number | null
  } | null>
  triggerSaveShortcut?: () => Promise<boolean>
} | null>(null)
const htmlPreviewLoading = ref(false)
const htmlPreviewMode = ref<'rendered' | 'source'>('rendered')
const htmlPreviewUrl = ref<string | null>(null)
const htmlPreviewId = ref<string | null>(null)
const htmlPreviewError = ref<string | null>(null)
const htmlPreviewRevision = ref(0)
const fileCascaderVisible = ref(false)
const fileCascaderOptions = ref<RemoteFileCascaderOption[]>([])
const hiddenFileCascaderRootKey = ref<string | null>(null)
let fileLoadRequestId = 0
let fileCascaderRequestId = 0
const FILE_CASCADER_COLUMN_WIDTH = 232
const fileCascaderMenuProps = {
  class: 'desktop-remote-preview-cascader-menu',
  style: {
    maxHeight: '1000px',
  },
} as const
const effectiveKind = computed(() =>
  resolveStructuredTextKind(
    current.value?.kind,
    props.entry?.relativePath || props.entry?.name || '',
    props.entry?.previewKind || undefined,
  ),
)
const effectiveLanguageId = computed(() =>
  inferTextLanguageId(
    props.entry?.relativePath || props.entry?.name || '',
    effectiveKind.value || current.value?.kind || props.entry?.previewKind || 'text',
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
const isDirty = computed(() =>
  Boolean(
    props.entry
    && isTextLike.value
    && draft.value !== String(current.value?.content || ''),
  ),
)
const isHtmlPreviewable = computed(() =>
  !props.entry?.isDir
  && !isOfficeDocumentSelected.value
  && inferTextLanguageId(
    props.entry?.relativePath || props.entry?.name || '',
    props.entry?.previewKind || current.value?.kind || 'text',
  ) === 'html',
)
const htmlPreviewFrameSrc = computed(() => {
  if (!htmlPreviewUrl.value) return null
  const joiner = htmlPreviewUrl.value.includes('?') ? '&' : '?'
  return `${htmlPreviewUrl.value}${joiner}ts=${htmlPreviewRevision.value}`
})
const isOfficeDocumentSelected = computed(() =>
  /\.(doc|docx|wps|wpt|xls|xlsx|xlsm|xlsb|ods|csv|et|ett|ppt|pptx|dps|dpt)$/i.test(
    String(props.entry?.relativePath || props.entry?.name || ''),
  ),
)
const canRenameCurrentEntry = computed(() => Boolean(props.entry && !props.entry.isDir))
const currentSelectedFilePath = computed(() => props.selectedPath || props.entry?.relativePath || null)
const canShowFileCascader = computed(() => Boolean(props.onSelectEntry && props.sidebarCollapsed))

function handleDraftUpdate(value: string) {
  draft.value = value
}

function cancelRenameFileName() {
  renamingFileName.value = false
  renameFileNameDraft.value = ''
}

function focusRenameFileNameInput() {
  void nextTick(() => {
    renameInputRef.value?.focus?.()
    renameInputRef.value?.select?.()
  })
}

function startRenameFileName() {
  if (!canRenameCurrentEntry.value || renamingFileNamePending.value) return
  renamingFileName.value = true
  renameFileNameDraft.value = String(props.entry?.name || '')
  focusRenameFileNameInput()
}

async function commitRenameFileName(options?: { fromBlur?: boolean }) {
  if (!props.entry || props.entry.isDir || renamingFileNamePending.value) return false

  const currentName = String(props.entry.name || '').trim()
  const nextName = renameFileNameDraft.value.trim()

  if (!nextName) {
    if (!options?.fromBlur) {
      message.warning('请输入文件名称')
      focusRenameFileNameInput()
      return false
    }
    cancelRenameFileName()
    return false
  }

  if (/[\\/]/.test(nextName)) {
    message.warning('文件名称不能包含路径分隔符')
    focusRenameFileNameInput()
    return false
  }

  if (nextName === currentName) {
    cancelRenameFileName()
    return true
  }

  if (isTextLike.value || isOfficeDocumentSelected.value) {
    const saved = await saveFile({ silent: true })
    if (saved === false) {
      focusRenameFileNameInput()
      return false
    }
  }

  const currentPath = String(props.entry.relativePath || '')
  const parentPath = currentPath.includes('/') ? currentPath.slice(0, currentPath.lastIndexOf('/')) : ''
  const nextRelativePath = parentPath ? `${parentPath}/${nextName}` : nextName

  renamingFileNamePending.value = true
  try {
    await desktopApi.cloud.renameFile(props.instanceId, currentPath, nextRelativePath)
    cancelRenameFileName()
    emit('renamed', {
      ...props.entry,
      key: nextRelativePath,
      name: nextName,
      relativePath: nextRelativePath,
      previewKind: guessPreviewKindFromPath(nextName),
    })
    message.success('远程文件已重命名')
    return true
  } catch (error) {
    message.error(error instanceof Error ? error.message : '重命名失败')
    focusRenameFileNameInput()
    return false
  } finally {
    renamingFileNamePending.value = false
  }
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

function createFileCascaderOptions(entries: DesktopFileEntry[]): RemoteFileCascaderOption[] {
  return entries.map((entry) => ({
    label: entry.name,
    value: entry.relativePath,
    relativePath: entry.relativePath,
    isDir: entry.isDir,
    isLeaf: !entry.isDir,
    previewKind: entry.previewKind,
    size: entry.size,
  }))
}

function createFileEntryFromCascaderOption(option: RemoteFileCascaderOption): DesktopFileEntry {
  return {
    key: option.relativePath,
    name: option.label,
    relativePath: option.relativePath,
    isDir: option.isDir,
    size: option.size,
    updatedAt: '',
    previewKind: option.previewKind,
  }
}

function findFileCascaderOption(
  options: RemoteFileCascaderOption[],
  targetPath: string,
): RemoteFileCascaderOption | null {
  for (const option of options) {
    if (option.relativePath === targetPath) {
      return option
    }
    if (Array.isArray(option.children) && option.children.length) {
      const child = findFileCascaderOption(option.children, targetPath)
      if (child) {
        return child
      }
    }
  }
  return null
}

async function listVisibleRemoteFileEntries(relativePath = '') {
  if (relativePath) {
    const entries = await desktopApi.cloud.listFiles(props.instanceId, relativePath)
    return filterDefaultWorkspaceEntries(entries, {
      hiddenRootKey: hiddenFileCascaderRootKey.value,
    })
  }

  const rootEntries = await desktopApi.cloud.listFiles(props.instanceId)
  const hiddenRootKey = getHiddenWorkspaceRootKey(rootEntries)
  hiddenFileCascaderRootKey.value = hiddenRootKey
  if (hiddenRootKey && rootEntries[0]?.isDir) {
    const nestedEntries = await desktopApi.cloud.listFiles(props.instanceId, rootEntries[0].relativePath)
    return filterDefaultWorkspaceEntries(nestedEntries, { hiddenRootKey })
  }
  return filterDefaultWorkspaceEntries(rootEntries, { hiddenRootKey })
}

async function loadFileCascaderRoot() {
  const requestId = ++fileCascaderRequestId
  const entries = await listVisibleRemoteFileEntries()
  if (requestId !== fileCascaderRequestId) {
    return
  }
  fileCascaderOptions.value = createFileCascaderOptions(entries)
}

function getFileCascaderColumnStyle() {
  return {
    width: `${FILE_CASCADER_COLUMN_WIDTH}px`,
    minWidth: `${FILE_CASCADER_COLUMN_WIDTH}px`,
    flex: '0 0 auto',
    display: 'block',
    height: 'auto',
    maxHeight: '1000px',
    alignSelf: 'flex-start',
  }
}

async function handleFileCascaderLoad(option: CascaderOption) {
  const target = option as RemoteFileCascaderOption
  if (!target.isDir || Array.isArray(target.children)) {
    return
  }
  const entries = await listVisibleRemoteFileEntries(target.relativePath)
  if (!entries.length) {
    target.children = undefined
    target.isLeaf = true
    target.disabled = true
    fileCascaderOptions.value = [...fileCascaderOptions.value]
    return
  }
  target.children = createFileCascaderOptions(entries)
  target.isLeaf = false
  target.disabled = false
  fileCascaderOptions.value = [...fileCascaderOptions.value]
}

async function ensureFileCascaderPathLoaded(targetPath: string | null) {
  if (!targetPath) {
    return
  }
  const segments = targetPath.split('/').filter(Boolean)
  let currentPath = ''
  for (let index = 0; index < segments.length - 1; index += 1) {
    currentPath = currentPath ? `${currentPath}/${segments[index]}` : String(segments[index] || '')
    if (!currentPath) {
      continue
    }
    const option = findFileCascaderOption(fileCascaderOptions.value, currentPath)
    if (!option || !option.isDir || Array.isArray(option.children)) {
      continue
    }
    await handleFileCascaderLoad(option)
  }
}

async function handleFileCascaderShowUpdate(show: boolean) {
  if (!canShowFileCascader.value) {
    fileCascaderVisible.value = false
    return
  }
  fileCascaderVisible.value = show
  if (!show) {
    return
  }
  try {
    await loadFileCascaderRoot()
    await ensureFileCascaderPathLoaded(currentSelectedFilePath.value)
  } catch (error) {
    fileCascaderVisible.value = false
    message.error(error instanceof Error ? error.message : '加载远程文件失败')
  }
}

async function handleFileCascaderUpdate(_value: string | number | null, option: CascaderOption | null) {
  if (!option) {
    return
  }
  const target = option as RemoteFileCascaderOption
  if (target.isDir) {
    return
  }
  await props.onSelectEntry?.(createFileEntryFromCascaderOption(target))
  fileCascaderVisible.value = false
}

function handleToolbarToggleSidebar() {
  fileCascaderVisible.value = false
  props.onToggleSidebar?.()
}

async function loadFile() {
  const requestId = ++fileLoadRequestId
  const targetPath = String(props.entry?.relativePath || '')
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
    const file = await desktopApi.cloud.readFile(props.instanceId, targetPath)
    if (requestId !== fileLoadRequestId || String(props.entry?.relativePath || '') !== targetPath) {
      return
    }
    current.value = file
    draft.value = file.content || ''
  } catch (error) {
    if (requestId !== fileLoadRequestId || String(props.entry?.relativePath || '') !== targetPath) {
      return
    }
    current.value = null
    draft.value = ''
    message.error(error instanceof Error ? error.message : '读取远程文件失败')
  } finally {
    if (requestId === fileLoadRequestId) {
      loading.value = false
    }
  }
}

async function saveFile(options?: { silent?: boolean }) {
  if (props.entry && isOfficeDocumentSelected.value) {
    try {
      const result = await officeEditorRef.value?.save?.()
      if (!options?.silent && result?.status === 'saved') {
        message.success('远程文档已保存')
      }
      if (result?.status === 'saved') {
        emit('saved')
      }
      return true
    } catch (error) {
      if (shouldBypassSilentRemoteOfficeSaveError(error, options)) {
        return true
      }
      message.error(error instanceof Error ? error.message : '保存失败')
      return false
    }
  }
  if (!props.entry || !isTextLike.value || !isDirty.value) return true
  const targetPath = props.entry.relativePath
  const contentToSave = draft.value
  saving.value = true
  try {
    await desktopApi.cloud.writeFile(props.instanceId, targetPath, contentToSave)
    if (String(props.entry?.relativePath || '') === targetPath) {
      current.value = current.value
        ? {
            ...current.value,
            content: contentToSave,
            size: contentToSave.length,
          }
        : current.value
    }
    if (!options?.silent) {
      message.success('远程文件已保存')
    }
    emit('saved')
    return true
  } catch (error) {
    message.error(error instanceof Error ? error.message : '保存失败')
    return false
  } finally {
    saving.value = false
  }
}

async function handleToolbarSave() {
  if (props.entry && isOfficeDocumentSelected.value) {
    const triggered = await officeEditorRef.value?.triggerSaveShortcut?.()
    if (!triggered) {
      message.warning('当前文档尚未准备好，无法触发保存')
    }
    return
  }
  await saveFile()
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

async function disposeHtmlPreviewSession() {
  const previewId = htmlPreviewId.value
  htmlPreviewId.value = null
  htmlPreviewUrl.value = null
  htmlPreviewError.value = null
  htmlPreviewLoading.value = false
  if (!previewId) return
  try {
    await desktopApi.cloud.disposeRemoteHtmlPreview(previewId)
  } catch {
    // Preview sessions are best-effort cleanup only.
  }
}

async function loadHtmlPreview() {
  await disposeHtmlPreviewSession()
  if (!props.entry || props.entry.isDir || !isHtmlPreviewable.value) {
    return
  }
  htmlPreviewLoading.value = true
  try {
    const preview = await desktopApi.cloud.createRemoteHtmlPreview(props.instanceId, props.entry.relativePath)
    htmlPreviewId.value = preview.previewId
    htmlPreviewUrl.value = preview.url
    htmlPreviewError.value = null
    htmlPreviewRevision.value = Date.now()
    htmlPreviewMode.value = 'rendered'
  } catch (error) {
    htmlPreviewError.value = error instanceof Error ? error.message : '页面预览启动失败'
  } finally {
    htmlPreviewLoading.value = false
  }
}

function refreshHtmlPreview() {
  if (!htmlPreviewUrl.value) return
  htmlPreviewRevision.value = Date.now()
}

async function openHtmlPreviewInBrowser() {
  if (!htmlPreviewFrameSrc.value) return
  await desktopApi.app.openExternal(htmlPreviewFrameSrc.value)
}

async function openMediaFullscreen() {
  if (!isVideoPreview.value) return
  await mediaPlayerRef.value?.requestFullscreen()
}

function retryLoadFile() {
  loadFile().catch(() => {})
}

function resetPdfPreviewUrl() {
  revokeObjectUrl(pdfPreviewUrl.value)
  pdfPreviewUrl.value = null
}

watch(
  canShowFileCascader,
  (visible) => {
    if (!visible) {
      fileCascaderVisible.value = false
    }
  },
  { immediate: true },
)

watch(
  () => [props.instanceId, props.entry?.relativePath].join('::'),
  async () => {
    fileCascaderVisible.value = false
    fileCascaderOptions.value = []
    hiddenFileCascaderRootKey.value = null
    cancelRenameFileName()
    await loadFile()
    await loadHtmlPreview()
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
  resetPdfPreviewUrl()
  void disposeHtmlPreviewSession()
})

defineExpose({
  refresh: loadFile,
  save: saveFile,
})
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col">
    <div class="flex items-center border-b border-[var(--desktop-border)] px-2 py-1.5">
      <div class="flex min-w-0 flex-1 items-center gap-1.5">
        <button
          v-if="onToggleSidebar"
          type="button"
          class="desktop-remote-chat-toolbar-button inline-flex h-8 w-8 items-center justify-center rounded-[10px]"
          :aria-label="sidebarCollapsed ? '展开 Remote Files' : '折叠 Remote Files'"
          :title="sidebarCollapsed ? '展开 Remote Files' : '折叠 Remote Files'"
          @click="handleToolbarToggleSidebar"
        >
          <DesktopIcon :name="sidebarCollapsed ? 'sidebar-open' : 'sidebar-close'" :size="16" />
        </button>
        <NCascader
          v-if="canShowFileCascader"
          class="desktop-remote-preview-cascader shrink-0"
          size="small"
          placement="bottom-start"
          remote
          check-strategy="child"
          :virtual-scroll="false"
          placeholder=""
          aria-label="快速切换文件"
          title="快速切换文件"
          :options="fileCascaderOptions"
          :value="currentSelectedFilePath"
          :disabled="bridgeConnected === false"
          :show="fileCascaderVisible"
          :menu-props="fileCascaderMenuProps"
          :on-load="handleFileCascaderLoad"
          :get-column-style="getFileCascaderColumnStyle"
          @update:show="(value) => { void handleFileCascaderShowUpdate(value) }"
          @update:value="(value, option) => { void handleFileCascaderUpdate(value, option) }"
        >
          <template #arrow>
            <DesktopIcon name="list-unordered" class="desktop-remote-preview-cascader__icon" :size="16" />
          </template>
        </NCascader>
        <NInput
          v-if="renamingFileName && canRenameCurrentEntry"
          ref="renameInputRef"
          v-model:value="renameFileNameDraft"
          size="small"
          class="desktop-remote-preview-rename-input shrink-0"
          :style="{ width: '300px', maxWidth: '100%', flex: '0 0 300px' }"
          :disabled="renamingFileNamePending"
          @blur="void commitRenameFileName({ fromBlur: true })"
          @keydown.enter.prevent.stop="void commitRenameFileName()"
          @keydown.esc.prevent.stop="cancelRenameFileName()"
        />
        <DesktopOverflowTooltip
          v-else
          class="truncate text-[11px] font-medium text-[var(--desktop-text)]"
          :content="entry?.name || ''"
          title="双击重命名"
          @dblclick.stop.prevent="startRenameFileName"
        >
          {{ entry?.name || '' }}
        </DesktopOverflowTooltip>
        <NTag v-if="current" size="small" :bordered="false">{{ kindTagLabel }}</NTag>
      </div>
      <div class="flex shrink-0 items-center gap-1">
        <NTooltip v-if="isPdfPreview" trigger="hover">
          <template #trigger>
            <NButton size="small" quaternary circle aria-label="全屏阅读" @click="pdfViewerVisible = true">
              <template #icon>
                <DesktopIcon name="fit-screen" :size="14" />
              </template>
            </NButton>
          </template>
          全屏阅读
        </NTooltip>
        <NTooltip v-if="isVideoPreview" trigger="hover">
          <template #trigger>
            <NButton size="small" quaternary circle aria-label="全屏播放" @click="openMediaFullscreen">
              <template #icon>
                <DesktopIcon name="fit-screen" :size="14" />
              </template>
            </NButton>
          </template>
          全屏播放
        </NTooltip>
        <div
          v-if="isHtmlPreviewable"
          class="mr-1 flex items-center gap-1 rounded-full border border-[var(--desktop-border)] bg-[var(--desktop-surface)] px-1 py-0.5"
        >
          <NButton
            size="tiny"
            quaternary
            :type="htmlPreviewMode === 'rendered' ? 'primary' : 'default'"
            @click="htmlPreviewMode = 'rendered'"
          >
            页面
          </NButton>
          <NButton
            size="tiny"
            quaternary
            :type="htmlPreviewMode === 'source' ? 'primary' : 'default'"
            @click="htmlPreviewMode = 'source'"
          >
            源码
          </NButton>
        </div>
        <NTooltip v-if="isHtmlPreviewable && htmlPreviewMode === 'rendered'" trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :loading="htmlPreviewLoading"
              :disabled="!htmlPreviewUrl"
              aria-label="刷新页面预览"
              @click="refreshHtmlPreview"
            >
              <template #icon>
                <DesktopIcon name="refresh" :size="14" />
              </template>
            </NButton>
          </template>
          刷新页面预览
        </NTooltip>
        <NTooltip v-if="isHtmlPreviewable && htmlPreviewMode === 'rendered'" trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :disabled="!htmlPreviewFrameSrc"
              aria-label="用浏览器打开页面"
              @click="openHtmlPreviewInBrowser"
            >
              <template #icon>
                <DesktopIcon name="share" :size="14" />
              </template>
            </NButton>
          </template>
          用浏览器打开
        </NTooltip>
        <NTooltip v-if="isTextLike || isOfficeDocumentSelected" trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :loading="saving"
              aria-label="保存文件"
              @click="() => { void handleToolbarSave() }"
            >
              <template #icon>
                <DesktopIcon name="save" :size="14" />
              </template>
            </NButton>
          </template>
          保存
        </NTooltip>
        <NTooltip v-if="entry && !entry.isDir" trigger="hover">
          <template #trigger>
            <NButton size="small" quaternary circle aria-label="引用到对话" @click="quoteCurrentFile">
              <template #icon>
                <DesktopIcon name="quote" :size="14" />
              </template>
            </NButton>
          </template>
          引用到对话
        </NTooltip>
        <!-- <NButton v-if="entry && !entry.isDir" size="small" tertiary @click="openExternalFile">外部打开</NButton> -->
        <NTooltip v-if="entry && !entry.isDir" trigger="hover">
          <template #trigger>
            <NButton size="small" quaternary circle aria-label="下载文件" @click="() => downloadFile()">
              <template #icon>
                <DesktopIcon name="download" :size="14" />
              </template>
            </NButton>
          </template>
          下载
        </NTooltip>
        <div class="mx-1 h-4 w-px bg-[var(--desktop-border)]/80" />
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :disabled="bridgeConnected === false"
              :loading="refreshingFiles"
              aria-label="刷新文件区"
              @click="onRefreshFiles?.()"
            >
              <template #icon>
                <DesktopIcon name="refresh" :size="14" />
              </template>
            </NButton>
          </template>
          刷新文件区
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
                <DesktopIcon name="upload-file" :size="14" />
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
            ref="officeEditorRef"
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
          v-else-if="current?.kind === 'pdf' && pdfPreviewUrl"
          class="h-full min-h-0 overflow-hidden rounded-[12px] border border-[var(--desktop-border)] bg-white"
        >
          <iframe :src="pdfPreviewUrl" class="desktop-pdf-frame" />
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
        <div
          v-else-if="isHtmlPreviewable && htmlPreviewMode === 'rendered'"
          class="h-full min-h-0 overflow-hidden rounded-[12px] border border-[var(--desktop-border)] bg-white"
        >
          <NSpin :show="htmlPreviewLoading" class="h-full min-h-0">
            <div
              v-if="htmlPreviewFrameSrc"
              class="h-full min-h-0 overflow-hidden"
            >
              <iframe
                :key="htmlPreviewFrameSrc"
                :src="htmlPreviewFrameSrc"
                class="desktop-html-preview-frame"
                sandbox="allow-same-origin allow-scripts allow-forms allow-popups allow-modals"
                title="HTML 页面预览"
              />
            </div>
            <div
              v-else
              class="desktop-panel-muted flex h-full flex-col items-center justify-center gap-3 border-dashed px-4 text-center"
            >
              <div class="text-sm text-[var(--desktop-muted)]">{{ htmlPreviewError || '当前 HTML 页面暂时无法预览' }}</div>
              <NButton tertiary @click="htmlPreviewMode = 'source'">查看源码</NButton>
            </div>
          </NSpin>
        </div>
        <div v-else-if="isTextLike" class="h-full min-h-0">
          <DesktopBlockSuiteMarkdownEditor
            v-if="isMarkdownDocument"
            class="h-full min-h-0"
            :model-value="draft"
            :file-path="entry?.relativePath || ''"
            :readonly="false"
            @request-save="saveFile"
            @open-link="handleEditorOpenLink"
            @quote-selection="handleEditorQuoteSelection"
            @update:model-value="handleDraftUpdate"
          />
          <DesktopCodeEditor
            v-else
            fill-height
            :model-value="draft"
            :file-path="entry?.relativePath || ''"
            :kind="effectiveKind"
            @request-save="saveFile"
            @open-link="handleEditorOpenLink"
            @quote-selection="handleEditorQuoteSelection"
            @update:model-value="handleDraftUpdate"
          />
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
          <DesktopOverflowTooltip
            class="truncate text-sm font-semibold text-[var(--desktop-text)]"
            :content="entry?.name || 'PDF 阅读器'"
          >
            {{ entry?.name || 'PDF 阅读器' }}
          </DesktopOverflowTooltip>
          <NTag size="small" :bordered="false" type="info">PDF</NTag>
        </div>
      </template>
      <div class="mb-3 flex items-center justify-between gap-3 text-xs text-[var(--desktop-soft)]">
        <DesktopOverflowTooltip class="truncate" :content="entry?.relativePath || ''">
          {{ entry?.relativePath || '' }}
        </DesktopOverflowTooltip>
        <div class="flex gap-2">
          <NButton size="small" secondary @click="() => downloadFile()">下载</NButton>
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
:deep(.desktop-remote-chat-toolbar-button) {
  border: 0;
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 84%, var(--desktop-border-strong) 16%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-border-strong) 78%, transparent);
  color: color-mix(in srgb, var(--desktop-text) 82%, var(--desktop-soft) 18%);
  transition: background-color 160ms ease, color 160ms ease, box-shadow 160ms ease;
}

:deep(.desktop-remote-chat-toolbar-button:hover) {
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 62%, var(--desktop-highlight) 38%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-highlight) 58%, var(--desktop-border-strong) 42%);
  color: var(--desktop-text);
}

:deep(.desktop-remote-preview-cascader) {
  width: 32px;
}

:deep(.desktop-remote-preview-cascader .n-base-selection) {
  width: 32px;
  min-height: 32px;
  color: color-mix(in srgb, var(--desktop-text) 82%, var(--desktop-soft) 18%);
  transition: color 160ms ease;
}

:deep(.desktop-remote-preview-cascader .n-base-selection-label) {
  min-height: 32px;
  color: inherit;
}

:deep(.desktop-remote-preview-cascader .n-base-selection-input),
:deep(.desktop-remote-preview-cascader .n-base-selection-overlay) {
  opacity: 0;
}

:deep(.desktop-remote-preview-cascader .n-base-suffix) {
  right: 50%;
  transform: translate(50%, -50%);
  color: inherit;
  opacity: 1;
}

:deep(.desktop-remote-preview-cascader .n-base-suffix__arrow),
:deep(.desktop-remote-preview-cascader .desktop-remote-preview-cascader__icon) {
  font-size: 16px;
  color: inherit;
  opacity: 1;
}

:deep(.desktop-remote-preview-cascader .desktop-remote-preview-cascader__icon) {
  color: color-mix(in srgb, var(--desktop-text) 94%, var(--desktop-soft) 6%);
}

:deep(.desktop-remote-preview-cascader .n-base-selection__border),
:deep(.desktop-remote-preview-cascader .n-base-selection__state-border) {
  border-radius: 10px;
}

:deep(.desktop-remote-preview-cascader .n-base-selection__border) {
  border: 0;
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 84%, var(--desktop-border-strong) 16%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-border-strong) 78%, transparent);
}

:deep(.desktop-remote-preview-cascader:hover .n-base-selection__border),
:deep(.desktop-remote-preview-cascader .n-base-selection--active .n-base-selection__border) {
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 62%, var(--desktop-highlight) 38%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-highlight) 58%, var(--desktop-border-strong) 42%);
}

:deep(.desktop-remote-preview-cascader:hover .n-base-selection),
:deep(.desktop-remote-preview-cascader .n-base-selection--active) {
  color: var(--desktop-text);
}

:deep(.desktop-remote-preview-cascader:hover .n-base-suffix__arrow),
:deep(.desktop-remote-preview-cascader:hover .desktop-remote-preview-cascader__icon),
:deep(.desktop-remote-preview-cascader .n-base-selection--active .n-base-suffix__arrow),
:deep(.desktop-remote-preview-cascader .n-base-selection--active .desktop-remote-preview-cascader__icon) {
  color: var(--desktop-text);
}

:global(.desktop-remote-preview-cascader-menu) {
  max-height: 1000px;
  background: transparent !important;
  box-shadow: none !important;
  overflow: visible !important;
  margin: 0 !important;
}

:global(.desktop-remote-preview-cascader-menu .n-cascader-submenu) {
  min-width: 232px;
  flex: 0 0 auto;
  display: block;
  align-self: flex-start;
  height: auto !important;
  height: fit-content !important;
  max-height: 1000px;
  overflow: hidden;
  border-radius: 14px;
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel-strong);
  box-shadow: var(--desktop-shadow-strong);
}

:global(.desktop-remote-preview-cascader-menu .n-cascader-option) {
  min-width: 232px;
  padding-right: 18px;
}

:global(.desktop-remote-preview-cascader-menu .n-cascader-submenu-wrapper) {
  gap: 8px;
  align-items: flex-start;
  max-height: 1000px;
}

:global(.desktop-remote-preview-cascader-menu .n-cascader-submenu:not(:first-child)) {
  border-left: 0;
}

:global(.desktop-remote-preview-cascader-menu .n-cascader-submenu .n-scrollbar),
:global(.desktop-remote-preview-cascader-menu .n-cascader-submenu .n-scrollbar-container),
:global(.desktop-remote-preview-cascader-menu .n-cascader-submenu .n-scrollbar-content) {
  display: block;
  height: auto !important;
  height: fit-content !important;
  min-height: 0;
  max-height: inherit;
}

:global(.desktop-remote-preview-cascader-menu .n-cascader-submenu .n-scrollbar-container) {
  overflow-x: hidden !important;
  overflow-y: auto !important;
}

:global(.desktop-remote-preview-cascader-menu .n-cascader-option__label) {
  padding-right: 8px;
}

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

.desktop-remote-preview-rename-input:deep(.n-input),
.desktop-remote-preview-rename-input:deep(.n-input-wrapper) {
  width: 300px;
  max-width: 100%;
}

.desktop-pdf-frame {
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
}

.desktop-html-preview-frame {
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
  background: white;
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
