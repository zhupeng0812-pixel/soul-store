<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NAlert } from 'naive-ui'
import { NButton, NCascader, NEmpty, NInput, NModal, NPopconfirm, NSpin, NTag, NTooltip, useMessage, type CascaderOption } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopIcon from './DesktopIcon.vue'
import DesktopBlockSuiteMarkdownEditor from './DesktopBlockSuiteMarkdownEditor.vue'
import DesktopCodeEditor from './DesktopCodeEditor.vue'
import DesktopEmbeddedBrowserPane from './DesktopEmbeddedBrowserPane.vue'
import DesktopImageViewer from './DesktopImageViewer.vue'
import DesktopMediaPlayer from './DesktopMediaPlayer.vue'
import DesktopOverflowTooltip from './DesktopOverflowTooltip.vue'
import DesktopRemoteOfficeEditor from './DesktopRemoteOfficeEditor.vue'
import type {
  DesktopEmbeddedBrowserQuotePayload,
  DesktopFileContent,
  DesktopFileEntry,
  DesktopRemoteFileWriteConflict,
  DesktopWorkspaceBrowserQuoteRequest,
  DesktopWorkspaceFileQuoteRequest,
  DesktopWorkspaceViewState,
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
import {
  buildWorkspaceBrowserSnapshotStem,
  serializeWorkspaceBrowserStructureJson,
} from '../utils/workspace-browser-quote'
const props = defineProps<{
  workspaceId?: string | null
  instanceId: string
  entry: DesktopFileEntry | null
  workspaceState?: DesktopWorkspaceViewState | null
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
  onRefreshCurrentFile?: () => void | Promise<void>
  onUploadFiles?: () => void
  onDeleteSelected?: () => void
}>()

const emit = defineEmits<{
  (e: 'saved'): void
  (e: 'files-changed'): void
  (e: 'open-file', relativePath: string): void
  (e: 'quote-selection', request: DesktopWorkspaceFileQuoteRequest): void
  (e: 'quote-browser', request: DesktopWorkspaceBrowserQuoteRequest): void
  (e: 'continue-browser', request: DesktopWorkspaceBrowserQuoteRequest): void
  (e: 'renamed', entry: DesktopFileEntry): void
  (e: 'state-change', patch: Partial<DesktopWorkspaceViewState>): void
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
const saveConflict = ref<DesktopRemoteFileWriteConflict | null>(null)
const saveCopyModalVisible = ref(false)
const saveCopyDraftPath = ref('')
const saveCopyPending = ref(false)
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
const browserPaneRef = ref<{
  refresh?: () => void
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
const previewMode = ref<'file' | 'browser'>('file')
const browserUrl = ref<string | null>(null)
const browserTitle = ref<string | null>(null)
const browserPaneMounted = ref(false)
const fileCascaderVisible = ref(false)
const fileCascaderLoading = ref(false)
const fileCascaderOptions = ref<RemoteFileCascaderOption[]>([])
const hiddenFileCascaderRootKey = ref<string | null>(null)
const fileCascaderTriggerRef = ref<HTMLElement | null>(null)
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
const saveConflictUpdatedLabel = computed(() => {
  const value = saveConflict.value?.remoteUpdatedAt
  if (!value) return '未知'
  return value.replace('T', ' ').replace('Z', ' UTC')
})
const currentSelectedFilePath = computed(() => props.selectedPath || props.entry?.relativePath || null)
const canShowFileCascader = computed(() => Boolean(props.onSelectEntry && props.sidebarCollapsed))
const isBrowserMode = computed(() => previewMode.value === 'browser')

function normalizePreviewMode(value: unknown): 'file' | 'browser' {
  return value === 'browser' ? 'browser' : 'file'
}

function emitBrowserState() {
  emit('state-change', {
    filePreviewMode: previewMode.value,
    lastBrowserUrl: browserUrl.value,
    lastBrowserTitle: browserTitle.value,
  })
}

function openEmbeddedBrowser() {
  browserPaneMounted.value = true
  previewMode.value = 'browser'
  emitBrowserState()
}

function closeEmbeddedBrowser() {
  previewMode.value = 'file'
  emitBrowserState()
}

function handleBrowserStateChange(patch: {
  lastBrowserUrl: string | null
  lastBrowserTitle: string | null
}) {
  browserUrl.value = patch.lastBrowserUrl
  browserTitle.value = patch.lastBrowserTitle
  emitBrowserState()
}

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

function isRemoteDirectoryAlreadyExistsError(error: unknown) {
  const detail = error instanceof Error ? error.message : String(error || '')
  return /already exists|已存在|exist/i.test(detail)
}

async function ensureRemoteBrowserSnapshotDirectory(instanceId: string, relativePath: string) {
  const segments = String(relativePath || '').split('/').filter(Boolean)
  let currentPath = ''
  for (const segment of segments) {
    currentPath = currentPath ? `${currentPath}/${segment}` : segment
    try {
      await desktopApi.cloud.mkdir(instanceId, currentPath)
    } catch (error) {
      if (!isRemoteDirectoryAlreadyExistsError(error)) {
        throw error
      }
    }
  }
}

async function createRemoteBrowserStructureSnapshot(
  payload: DesktopEmbeddedBrowserQuotePayload,
) {
  const structure = payload.structure
  if (!structure) {
    throw new Error('当前页面结构尚未提取完成')
  }
  await ensureRemoteBrowserSnapshotDirectory(props.instanceId, '.soul/browser')
  const baseStem = buildWorkspaceBrowserSnapshotStem(structure)
  const jsonPath = `.soul/browser/${baseStem}.json`
  const jsonWrite = await desktopApi.cloud.writeFile(
    props.instanceId,
    jsonPath,
    serializeWorkspaceBrowserStructureJson(structure),
  )
  if (!jsonWrite.ok) {
    throw new Error('页面 JSON 快照写入失败，请稍后重试')
  }
  return {
    jsonPath,
  }
}

async function resolveBrowserQuoteRequest(
  payload: DesktopEmbeddedBrowserQuotePayload,
): Promise<DesktopWorkspaceBrowserQuoteRequest> {
  if (!props.workspaceId) {
    throw new Error('当前工作区尚未准备好，无法引用页面')
  }

  const baseRequest: DesktopWorkspaceBrowserQuoteRequest = {
    workspaceId: props.workspaceId,
    kind: payload.kind,
    pageUrl: String(payload.pageUrl || '').trim(),
    pageTitle: String(payload.pageTitle || '').trim(),
    selectionText: payload.selectionText || '',
    linkUrl: payload.linkUrl || null,
    linkText: payload.linkText || null,
    contextText: payload.contextText || null,
    summaryText: payload.summaryText || payload.structure?.summaryText || null,
    structureMarkdownPath: null,
    structureJsonPath: null,
  }

  if (!baseRequest.pageUrl) {
    throw new Error('当前页面地址无效，无法引用')
  }

  if (payload.kind === 'page-structure') {
    const snapshot = await createRemoteBrowserStructureSnapshot(payload)
    return {
      ...baseRequest,
      structureJsonPath: snapshot.jsonPath,
    }
  }

  return baseRequest
}

async function handleBrowserQuote(payload: DesktopEmbeddedBrowserQuotePayload) {
  try {
    emit('quote-browser', await resolveBrowserQuoteRequest(payload))
  } catch (error) {
    message.error(error instanceof Error ? error.message : '生成页面引用失败')
  }
}

async function handleBrowserContinuation(payload: DesktopEmbeddedBrowserQuotePayload) {
  try {
    emit('continue-browser', await resolveBrowserQuoteRequest(payload))
  } catch (error) {
    message.error(error instanceof Error ? error.message : '生成页面上下文失败')
  }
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

function closeFileCascader() {
  fileCascaderVisible.value = false
  fileCascaderLoading.value = false
}

async function openFileCascader() {
  if (!canShowFileCascader.value) {
    closeFileCascader()
    return
  }
  fileCascaderVisible.value = true
  fileCascaderLoading.value = true
  try {
    await loadFileCascaderRoot()
    await ensureFileCascaderPathLoaded(currentSelectedFilePath.value)
  } catch (error) {
    closeFileCascader()
    message.error(error instanceof Error ? error.message : '加载远程文件失败')
  } finally {
    fileCascaderLoading.value = false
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
  closeFileCascader()
}

function handleToolbarToggleSidebar() {
  closeFileCascader()
  props.onToggleSidebar?.()
}

function handleFileCascaderTriggerClick() {
  if (props.bridgeConnected === false || !canShowFileCascader.value) return
  if (fileCascaderVisible.value) {
    closeFileCascader()
    return
  }
  void openFileCascader()
}

function handleWindowPointerDown(event: PointerEvent) {
  if (!fileCascaderVisible.value) return
  const target = event.target as HTMLElement | null
  if (!target) return
  if (fileCascaderTriggerRef.value?.contains(target)) return
  if (target.closest('.desktop-remote-preview-cascader-menu')) return
  closeFileCascader()
}

async function loadFile() {
  const requestId = ++fileLoadRequestId
  const targetPath = String(props.entry?.relativePath || '')
  if (!props.entry || props.entry.isDir) {
    current.value = null
    draft.value = ''
    saveConflict.value = null
    return
  }
  if (isOfficeDocumentSelected.value) {
    current.value = null
    draft.value = ''
    saveConflict.value = null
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
    saveConflict.value = null
  } catch (error) {
    if (requestId !== fileLoadRequestId || String(props.entry?.relativePath || '') !== targetPath) {
      return
    }
    current.value = null
    draft.value = ''
    saveConflict.value = null
    message.error(error instanceof Error ? error.message : '读取远程文件失败')
  } finally {
    if (requestId === fileLoadRequestId) {
      loading.value = false
    }
  }
}

async function saveFile(options?: { silent?: boolean; force?: boolean }) {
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
    const result = await desktopApi.cloud.writeFile(
      props.instanceId,
      targetPath,
      contentToSave,
      {
        baseVersionToken:
          saveConflict.value?.currentVersionToken
          ?? current.value?.versionToken
          ?? null,
        force: Boolean(options?.force),
        captureConflict: true,
      },
    )
    if (!result.ok) {
      saveConflict.value = result
      message.error(
        options?.silent
          ? '当前文件在远端已更新，已阻止自动保存'
          : '远程文件已在其他位置更新，请先处理冲突',
      )
      return false
    }
    saveConflict.value = null
    if (String(props.entry?.relativePath || '') === targetPath) {
      current.value = current.value
        ? {
            ...current.value,
            content: contentToSave,
            size: result.size ?? contentToSave.length,
            updatedAt: result.updatedAt ?? current.value.updatedAt ?? null,
            versionToken: result.versionToken ?? current.value.versionToken ?? null,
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

function buildConflictCopyPath(relativePath: string) {
  const index = relativePath.lastIndexOf('/')
  const dir = index >= 0 ? relativePath.slice(0, index) : ''
  const fileName = index >= 0 ? relativePath.slice(index + 1) : relativePath
  const dotIndex = fileName.lastIndexOf('.')
  const baseName = dotIndex > 0 ? fileName.slice(0, dotIndex) : fileName
  const ext = dotIndex > 0 ? fileName.slice(dotIndex) : ''
  const now = new Date()
  const pad = (value: number) => String(value).padStart(2, '0')
  const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}`
  const nextName = `${baseName}.conflict-${stamp}${ext}`
  return dir ? `${dir}/${nextName}` : nextName
}

async function reloadRemoteVersion() {
  await loadFile()
  message.success('已重新加载远端版本')
}

async function forceSaveConflict() {
  const saved = await saveFile({ force: true })
  if (!saved) return
  message.success('已覆盖保存远端文件')
}

function openSaveCopyModal() {
  if (!props.entry?.relativePath) return
  saveCopyDraftPath.value = buildConflictCopyPath(props.entry.relativePath)
  saveCopyModalVisible.value = true
}

function closeSaveCopyModal() {
  saveCopyModalVisible.value = false
  saveCopyDraftPath.value = ''
}

async function saveConflictCopy() {
  if (!props.entry) return
  const nextPath = saveCopyDraftPath.value.trim()
  if (!nextPath) {
    message.warning('请输入副本文件路径')
    return
  }
  saveCopyPending.value = true
  try {
    const result = await desktopApi.cloud.writeFile(
      props.instanceId,
      nextPath,
      draft.value,
      {
        baseVersionToken: null,
        captureConflict: true,
      },
    )
    if (!result.ok) {
      message.error('副本路径已存在或远端状态已变化，请更换文件名后重试')
      return
    }
    emit('files-changed')
    closeSaveCopyModal()
    message.success(`已另存为副本：${nextPath}`)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '另存副本失败')
  } finally {
    saveCopyPending.value = false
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
      fileCascaderLoading.value = false
    }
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
  () => `${props.workspaceId || ''}:${props.instanceId}`,
  () => {
    browserPaneMounted.value = normalizePreviewMode(props.workspaceState?.filePreviewMode) === 'browser'
  },
)

watch(
  () => [props.instanceId, props.entry?.relativePath].join('::'),
  async () => {
    fileCascaderVisible.value = false
    fileCascaderLoading.value = false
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
  window.removeEventListener('pointerdown', handleWindowPointerDown, true)
  void disposeHtmlPreviewSession()
})

onMounted(() => {
  window.addEventListener('pointerdown', handleWindowPointerDown, true)
})

defineExpose({
  refresh: async () => {
    if (isBrowserMode.value) {
      browserPaneRef.value?.refresh?.()
      return
    }
    await loadFile()
  },
  save: saveFile,
  getConflictState: () => saveConflict.value,
})
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col">
    <DesktopEmbeddedBrowserPane
      v-if="browserPaneMounted"
      v-show="isBrowserMode"
      ref="browserPaneRef"
      :initial-url="browserUrl"
      :initial-title="browserTitle"
      :sidebar-collapsed="sidebarCollapsed"
      :on-toggle-sidebar="onToggleSidebar"
      quote-enabled
      @close="closeEmbeddedBrowser"
      @continue-browser="(payload) => { void handleBrowserContinuation(payload) }"
      @quote-browser="(payload) => { void handleBrowserQuote(payload) }"
      @state-change="handleBrowserStateChange"
    />
    <div v-show="!isBrowserMode" class="flex min-h-0 flex-1 flex-col overflow-hidden">
      <div class="flex items-center border-b border-[var(--desktop-border)] px-2 py-1.5">
        <div class="flex min-w-0 flex-1 items-center gap-1.5">
          <button
            v-if="onToggleSidebar"
            type="button"
            class="desktop-workspace-toolbar-button inline-flex items-center justify-center"
            :aria-label="sidebarCollapsed ? '展开 Remote Files' : '折叠 Remote Files'"
            :title="sidebarCollapsed ? '展开 Remote Files' : '折叠 Remote Files'"
            @click="handleToolbarToggleSidebar"
          >
            <DesktopIcon :name="sidebarCollapsed ? 'sidebar-open' : 'sidebar-close'" :size="16" />
          </button>
          <div
            v-if="canShowFileCascader"
            ref="fileCascaderTriggerRef"
            class="desktop-remote-preview-cascader-trigger relative shrink-0"
          >
            <button
              type="button"
              class="desktop-workspace-toolbar-button desktop-remote-preview-cascader-button inline-flex items-center justify-center"
              aria-label="快速切换文件"
              title="快速切换文件"
              :disabled="bridgeConnected === false"
              @mousedown.stop
              @click.stop.prevent="handleFileCascaderTriggerClick"
            >
              <NSpin
                v-if="fileCascaderLoading"
                size="small"
                class="desktop-remote-preview-cascader-trigger-spinner"
              />
              <DesktopIcon
                v-else
                name="menu"
                class="desktop-remote-preview-cascader__icon"
                :size="16"
              />
            </button>
            <NCascader
              class="desktop-remote-preview-cascader-anchor"
              size="small"
              placement="bottom-start"
              remote
              check-strategy="child"
              :virtual-scroll="false"
              placeholder=""
              :options="fileCascaderOptions"
              :value="currentSelectedFilePath"
              :disabled="bridgeConnected === false"
              :show="fileCascaderVisible"
              :menu-props="fileCascaderMenuProps"
              :on-load="handleFileCascaderLoad"
              :get-column-style="getFileCascaderColumnStyle"
              @update:value="(value, option) => { void handleFileCascaderUpdate(value, option) }"
            >
              <template #empty>
                <div class="desktop-remote-preview-cascader-empty-state">
                  <NSpin
                    v-if="fileCascaderLoading"
                    size="small"
                    class="desktop-remote-preview-cascader-empty-state__spinner"
                  />
                  <span class="desktop-remote-preview-cascader-empty-state__text">
                    {{ fileCascaderLoading ? '加载文件中…' : '暂无文件' }}
                  </span>
                </div>
              </template>
            </NCascader>
          </div>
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
                class="desktop-workspace-toolbar-button"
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
                class="desktop-workspace-toolbar-button"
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
                class="desktop-workspace-toolbar-button"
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
              <NButton size="small" quaternary circle class="desktop-workspace-toolbar-button" aria-label="引用到对话" @click="quoteCurrentFile">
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
              <NButton size="small" quaternary circle class="desktop-workspace-toolbar-button" aria-label="下载文件" @click="() => downloadFile()">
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
                class="desktop-workspace-toolbar-button"
                :disabled="bridgeConnected === false"
                :loading="refreshingFiles"
                aria-label="刷新当前文件"
                @click="onRefreshCurrentFile?.()"
              >
                <template #icon>
                  <DesktopIcon name="refresh" :size="14" />
                </template>
              </NButton>
            </template>
            刷新当前文件
          </NTooltip>
          <NTooltip trigger="hover">
            <template #trigger>
              <NButton
                size="small"
                quaternary
                circle
                class="desktop-workspace-toolbar-button"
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
                    class="desktop-workspace-toolbar-button desktop-workspace-toolbar-button-danger"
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
      <div
        v-if="saveConflict && isTextLike"
        class="border-b border-[var(--desktop-border)] px-3 py-2"
      >
        <NAlert type="warning" :show-icon="false">
          <div class="flex flex-col gap-2">
            <div class="text-[12px] leading-5 text-[var(--desktop-text)]">
              当前文件在远端已更新，已阻止本地草稿直接覆盖。
              <span class="text-[var(--desktop-soft)]">远端最近更新时间：{{ saveConflictUpdatedLabel }}</span>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <NPopconfirm @positive-click="() => { void reloadRemoteVersion() }">
                <template #trigger>
                  <NButton size="tiny" secondary>重新加载远端</NButton>
                </template>
                重新加载会替换当前编辑区内容。建议先另存副本，再继续。
              </NPopconfirm>
              <NButton size="tiny" type="warning" :loading="saving" @click="() => { void forceSaveConflict() }">
                覆盖保存
              </NButton>
              <NButton size="tiny" secondary @click="openSaveCopyModal">另存副本</NButton>
            </div>
          </div>
        </NAlert>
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
    </div>

    <NModal
      :show="saveCopyModalVisible"
      preset="card"
      title="另存冲突副本"
      :style="{ width: '560px', maxWidth: 'calc(100vw - 32px)' }"
      :mask-closable="!saveCopyPending"
      @update:show="(value) => { if (!value && !saveCopyPending) closeSaveCopyModal() }"
    >
      <div class="flex flex-col gap-3">
        <div class="text-sm leading-6 text-[var(--desktop-soft)]">
          将当前本地草稿保存为新的远程文件，避免在处理冲突前丢失修改。
        </div>
        <NInput
          v-model:value="saveCopyDraftPath"
          :disabled="saveCopyPending"
          placeholder="输入副本文件路径"
          @keydown.enter.prevent.stop="void saveConflictCopy()"
        />
        <div class="flex justify-end gap-2">
          <NButton :disabled="saveCopyPending" @click="closeSaveCopyModal">取消</NButton>
          <NButton type="primary" :loading="saveCopyPending" @click="() => { void saveConflictCopy() }">
            保存副本
          </NButton>
        </div>
      </div>
    </NModal>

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
:deep(.desktop-remote-preview-cascader-trigger) {
  width: 32px;
  height: 32px;
  flex: 0 0 32px;
}

:deep(.desktop-remote-preview-cascader-button) {
  width: 32px;
  height: 32px;
  position: relative;
  z-index: 1;
}

:deep(.desktop-remote-preview-cascader-anchor) {
  position: absolute;
  inset: 0;
  width: 32px;
  height: 32px;
  z-index: 0;
  pointer-events: none;
}

:deep(.desktop-remote-preview-cascader-anchor .n-base-selection) {
  width: 32px;
  min-height: 32px;
  visibility: hidden !important;
  pointer-events: none !important;
}

:deep(.desktop-remote-preview-cascader__icon) {
  color: inherit;
}

:deep(.desktop-remote-preview-cascader-trigger-spinner) {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: inherit;
}

:deep(.desktop-remote-preview-cascader-anchor .n-base-selection__border),
:deep(.desktop-remote-preview-cascader-anchor .n-base-selection__state-border),
:deep(.desktop-remote-preview-cascader-anchor .n-base-suffix),
:deep(.desktop-remote-preview-cascader-anchor .n-base-selection-label),
:deep(.desktop-remote-preview-cascader-anchor .n-base-selection-overlay),
:deep(.desktop-remote-preview-cascader-anchor .n-base-selection-input) {
  visibility: hidden !important;
  pointer-events: none !important;
}

:global(.desktop-remote-preview-cascader-menu) {
  max-height: 1000px;
  background: transparent !important;
  box-shadow: none !important;
  overflow: visible !important;
  margin: 0 !important;
}

:global(.desktop-remote-preview-cascader-menu .desktop-remote-preview-cascader-empty-state) {
  display: flex;
  min-width: 232px;
  min-height: 108px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 18px 20px;
  border-radius: 14px;
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel-strong);
  box-shadow: var(--desktop-shadow-strong);
  color: var(--desktop-soft);
  text-align: center;
}

:global(.desktop-remote-preview-cascader-menu .desktop-remote-preview-cascader-empty-state__spinner) {
  color: color-mix(in srgb, var(--desktop-text) 72%, var(--desktop-highlight) 28%);
}

:global(.desktop-remote-preview-cascader-menu .desktop-remote-preview-cascader-empty-state__text) {
  font-size: 12px;
  line-height: 1.5;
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
  font-size: 12px;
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
  font-size: 12px;
  line-height: 1.5;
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
