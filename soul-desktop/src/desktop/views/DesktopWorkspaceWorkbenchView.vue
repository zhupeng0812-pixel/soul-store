<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NTooltip, useMessage } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import {
  DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST,
  DESKTOP_WORKSPACE_BROWSER_CONTINUATION_REQUEST,
  DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST,
  DESKTOP_WORKSPACE_SESSION_REQUEST,
  type DesktopWorkspaceBrowserOpenRequestDetail,
  type DesktopWorkspaceChatQuoteRequestDetail,
  type DesktopWorkspaceSessionRequestDetail,
} from '../commands/command-events'
import DesktopAssistantPanel from '../components/DesktopAssistantPanel.vue'
import DesktopFileTree from '../components/DesktopFileTree.vue'
import DesktopPreviewPane from '../components/DesktopPreviewPane.vue'
import DesktopRemoteAssistantPanel from '../components/DesktopRemoteAssistantPanel.vue'
import DesktopRemoteFileTree from '../components/DesktopRemoteFileTree.vue'
import DesktopRemotePreviewPane from '../components/DesktopRemotePreviewPane.vue'
import type {
  DesktopFileEntry,
  DesktopWorkbenchMode,
  DesktopWorkspaceBrowserQuoteRequest,
  DesktopWorkspaceFileQuoteRequest,
} from '../types'
import { createWorkspaceFileAdapter } from '../files/adapters'
import { useDesktopWorkspaceContext } from '../workspace/context'
import { resolveTreeMoveDestination } from '../utils/file-tree.mjs'
import {
  detectMovedDestinationConflict,
  rewriteMovedFileEntry,
  rewriteMovedRelativePath,
  rewriteMovedWorkspaceFileState,
} from '../utils/remote-file-move.mjs'
import { createWorkspaceFileReferenceRequest } from '../utils/workspace-file-quote'
import { guessPreviewKindFromPath } from '../../../shared/file-language.mjs'
import { normalizeSafeEmbeddedBrowserUrl } from '../../../shared/external-links.mjs'

type WorkbenchMode = DesktopWorkbenchMode
const SPLIT_DIVIDER_WIDTH = 8
const MIN_SPLIT_ASSISTANT_WIDTH = 500
const MIN_SPLIT_FILE_WIDTH = 560
const MIN_SPLIT_TOTAL_WIDTH =
  MIN_SPLIT_ASSISTANT_WIDTH + MIN_SPLIT_FILE_WIDTH + SPLIT_DIVIDER_WIDTH
const COMPACT_SPLIT_BUFFER = 80
const LEGACY_DEFAULT_SPLIT_RATIO = 0.42
const DEFAULT_SPLIT_RATIO = 1 / 3
const FILE_SIDEBAR_DEFAULT_WIDTH = 184
const FILE_SIDEBAR_MIN_WIDTH = 168
const FILE_SIDEBAR_MAX_WIDTH = 600
const FILE_SIDEBAR_MIN_CONTENT_WIDTH = 320
const FILE_SIDEBAR_DIVIDER_WIDTH = 8

const context = useDesktopWorkspaceContext()
const route = useRoute()
const router = useRouter()
const message = useMessage()
const desktopCommands = useDesktopCommands()

const workspace = computed(() => context.workspace.value)
const adapter = computed(() =>
  workspace.value ? createWorkspaceFileAdapter(workspace.value) : null,
)
const assistantPanelRef = ref<{
  focusComposer: () => void
  submitCurrentMessage: () => Promise<void> | void
  startNewSession: () => Promise<void> | void
  refreshSessionList: () => Promise<void>
  refreshCurrentChat: (options?: { forceScrollToBottom?: boolean }) => Promise<void>
  openSession: (sessionId: string | null) => Promise<void> | void
  insertWorkspaceQuote: (request: DesktopWorkspaceFileQuoteRequest) => Promise<void> | void
  insertBrowserQuote?: (request: DesktopWorkspaceBrowserQuoteRequest) => Promise<void> | void
  continueFromBrowserRequest?: (request: DesktopWorkspaceBrowserQuoteRequest) => Promise<void> | void
} | null>(null)
const fileTreeRef = ref<{
  refresh: (selectionPath?: string | null) => Promise<void>
  focusTree?: () => void
  syncSelection?: (targetPath: string | null) => Promise<void>
  startCreateFile?: () => void
  startCreateDir?: () => void
  startRenameSelected?: () => void
  deleteSelected?: () => void
  triggerUpload?: () => Promise<void>
} | null>(null)
const previewPaneRef = ref<{
  refresh: () => Promise<void>
  save: (options?: { silent?: boolean }) => Promise<boolean>
} | null>(null)
const workbenchRootRef = ref<HTMLElement | null>(null)
const filePaneRootRef = ref<HTMLElement | null>(null)
const filePaneGridRef = ref<HTMLElement | null>(null)
const officeSyncStateByPath = ref<Record<string, {
  phase: string
  localPath?: string
  syncedAt?: string | null
  error?: string
}>>({})
const splitRatio = ref(DEFAULT_SPLIT_RATIO)
const workbenchWidth = ref(0)
const isDraggingSplit = ref(false)
const isDraggingFileSidebar = ref(false)
const remoteFileTreeCollapsed = ref(false)
const fileSidebarWidth = ref(FILE_SIDEBAR_DEFAULT_WIDTH)

let unregisterCommands: (() => void) | null = null
let unsubscribeCloud: (() => void) | null = null
let resizeObserver: ResizeObserver | null = null

function normalizeWorkbenchMode(value: unknown): WorkbenchMode | null {
  return value === 'chat' || value === 'split' || value === 'file' ? value : null
}

function resolveWorkbenchMode(): WorkbenchMode {
  if (route.name === 'DesktopWorkspaceFiles') return 'file'
  const routeMode = String(route.query.mode || '').trim()
  if (routeMode === 'split') return 'split'
  if (routeMode === 'chat') return 'chat'
  const storedMode =
    normalizeWorkbenchMode(context.workspaceState.value?.lastWorkbenchMode)
    || normalizeWorkbenchMode(context.settings.value?.workspace.lastWorkbenchMode)
  if (storedMode === 'chat' || storedMode === 'split') {
    return storedMode
  }
  return 'chat'
}

const activeMode = computed<WorkbenchMode>(() => resolveWorkbenchMode())
const showAssistantPane = computed(() => activeMode.value !== 'file')
const showFilePane = computed(() => activeMode.value !== 'chat')
const showFileTreePane = computed(() => activeMode.value !== 'chat')
const showRemoteFileTree = computed(() => showFileTreePane.value && !remoteFileTreeCollapsed.value)
const showFileSidebarDivider = computed(
  () => showFileTreePane.value && !isCompactSplit.value && (!context.isRemoteWorkspace.value || showRemoteFileTree.value),
)
const isCompactSplit = computed(
  () =>
    activeMode.value === 'split'
    && workbenchWidth.value > 0
    && workbenchWidth.value < MIN_SPLIT_TOTAL_WIDTH + COMPACT_SPLIT_BUFFER,
)
const showSplitDivider = computed(() => activeMode.value === 'split' && !isCompactSplit.value)
const remoteFilePaneGridStyle = computed(() => ({
  gridTemplateColumns:
    showRemoteFileTree.value
      ? showFileSidebarDivider.value
        ? `${fileSidebarWidth.value}px ${FILE_SIDEBAR_DIVIDER_WIDTH}px minmax(0,1fr)`
        : `${fileSidebarWidth.value}px minmax(0,1fr)`
      : 'minmax(0,1fr)',
  gap: '0px',
}))
const localFilePaneGridStyle = computed(() => ({
  gridTemplateColumns: showFileTreePane.value
    ? showFileSidebarDivider.value
      ? `${fileSidebarWidth.value}px ${FILE_SIDEBAR_DIVIDER_WIDTH}px minmax(0,1fr)`
      : `${fileSidebarWidth.value}px minmax(0,1fr)`
    : 'minmax(0,1fr)',
  gap: '0px',
}))
const canToggleRemoteFileTree = computed(
  () => context.isRemoteWorkspace.value && activeMode.value !== 'chat',
)
const selectedOfficeSyncState = computed(() => {
  const relativePath = context.selectedEntry.value?.relativePath || ''
  return officeSyncStateByPath.value[relativePath] || null
})
const regularSplitAssistantWidth = computed(() => {
  if (!showSplitDivider.value) return 0
  const availableWidth = Math.max(workbenchWidth.value - SPLIT_DIVIDER_WIDTH, 0)
  return Math.round(availableWidth * clampSplitRatio(splitRatio.value))
})
const compactSplitDrawerWidth = computed(() => {
  const availableWidth = Math.max(workbenchWidth.value - 8, 0)
  const preferredWidth = Math.round(
    Math.max(380, Math.min(680, availableWidth * (1 - clampSplitRatio(splitRatio.value)))),
  )
  return Math.min(availableWidth, preferredWidth)
})
const assistantPaneStyle = computed(() => {
  if (showSplitDivider.value) {
    return {
      width: `${regularSplitAssistantWidth.value}px`,
      flex: '0 0 auto',
    }
  }
  return {
    flex: '1 1 auto',
  }
})
const filePaneRootClass = computed(() =>
  isCompactSplit.value
    ? 'absolute inset-y-0 right-0 z-[3] flex max-w-full min-w-0 pl-2'
    : 'min-w-0',
)
const filePaneStyle = computed(() => {
  if (isCompactSplit.value) {
    return {
      width: `${compactSplitDrawerWidth.value}px`,
      maxWidth: '100%',
    }
  }
  return {
    flex: '1 1 auto',
  }
})
const filePaneSurfaceClass = computed(() =>
  isCompactSplit.value
    ? 'desktop-panel flex h-full min-h-0 min-w-0 flex-1 overflow-hidden border p-1.5 shadow-[0_18px_40px_rgba(15,23,42,0.12)]'
    : 'flex h-full min-h-0 min-w-0 flex-1 overflow-hidden',
)

function clampSplitRatio(nextRatio: number) {
  if (!Number.isFinite(nextRatio)) return DEFAULT_SPLIT_RATIO
  const availableWidth = workbenchWidth.value - SPLIT_DIVIDER_WIDTH
  if (availableWidth <= MIN_SPLIT_TOTAL_WIDTH) {
    return DEFAULT_SPLIT_RATIO
  }
  const minRatio = MIN_SPLIT_ASSISTANT_WIDTH / availableWidth
  const maxRatio = 1 - MIN_SPLIT_FILE_WIDTH / availableWidth
  if (minRatio >= maxRatio) {
    return DEFAULT_SPLIT_RATIO
  }
  return Math.min(maxRatio, Math.max(minRatio, nextRatio))
}

function syncSplitRatio(rawRatio: number | null | undefined) {
  const normalizedRatio =
    typeof rawRatio === 'number' && Math.abs(rawRatio - LEGACY_DEFAULT_SPLIT_RATIO) < 0.001
      ? DEFAULT_SPLIT_RATIO
      : rawRatio
  splitRatio.value = clampSplitRatio(
    typeof normalizedRatio === 'number' && Number.isFinite(normalizedRatio)
      ? normalizedRatio
      : DEFAULT_SPLIT_RATIO,
  )
}

function getFileSidebarMaxWidth() {
  const bounds = filePaneGridRef.value?.getBoundingClientRect()
  if (!bounds) return FILE_SIDEBAR_MAX_WIDTH
  return Math.max(
    FILE_SIDEBAR_MIN_WIDTH,
    Math.min(
      FILE_SIDEBAR_MAX_WIDTH,
      bounds.width - FILE_SIDEBAR_MIN_CONTENT_WIDTH - FILE_SIDEBAR_DIVIDER_WIDTH,
    ),
  )
}

function clampFileSidebarWidth(nextWidth: number) {
  if (!Number.isFinite(nextWidth)) return FILE_SIDEBAR_DEFAULT_WIDTH
  return Math.min(
    getFileSidebarMaxWidth(),
    Math.max(FILE_SIDEBAR_MIN_WIDTH, Math.round(nextWidth)),
  )
}

function syncFileSidebarWidth(value: number | null | undefined) {
  fileSidebarWidth.value = clampFileSidebarWidth(
    typeof value === 'number' && Number.isFinite(value)
      ? value
      : FILE_SIDEBAR_DEFAULT_WIDTH,
  )
}

function syncWorkbenchWidth() {
  workbenchWidth.value = workbenchRootRef.value?.getBoundingClientRect().width || 0
}

function eventTargetsPane(target: EventTarget | null | undefined, pane: HTMLElement | null) {
  return target instanceof Node && Boolean(pane?.contains(target))
}

function isFilePaneContext(target: EventTarget | null | undefined) {
  if (activeMode.value === 'file') return true
  if (activeMode.value !== 'split') return false
  return eventTargetsPane(target ?? document.activeElement, filePaneRootRef.value)
}

function isAssistantContext(target: EventTarget | null | undefined) {
  if (activeMode.value === 'file') return false
  if (activeMode.value !== 'split') return true
  return !isFilePaneContext(target)
}

async function navigateToMode(mode: WorkbenchMode) {
  if (!workspace.value || mode === activeMode.value) return

  const basePath = `/desktop/workspaces/${workspace.value.workspaceId}`
  if (mode === 'file') {
    await router.push(`${basePath}/files`)
    return
  }

  await router.push({
    path: basePath,
    query: { mode },
  })
}

function inferPreviewKind(name: string) {
  return guessPreviewKindFromPath(name)
}

async function openFileFromCollaborate(relativePath: string) {
  if (!workspace.value) return
  const saved = await previewPaneRef.value?.save?.({ silent: true })
  if (saved === false) return
  const normalizedPath = String(relativePath || '').replace(/^\/+/, '')
  if (!normalizedPath) return
  const name = normalizedPath.split('/').filter(Boolean).pop() || normalizedPath
  const existingTabs = context.workspaceState.value?.openTabs || []
  const nextOpenTabs = existingTabs.includes(normalizedPath)
    ? existingTabs
    : [...existingTabs, normalizedPath]
  const nextEntry: DesktopFileEntry = {
    key: normalizedPath,
    name,
    relativePath: normalizedPath,
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: inferPreviewKind(name),
  }
  context.persistWorkspaceState({
    selectedFile: normalizedPath,
    activeTab: normalizedPath,
    openTabs: nextOpenTabs,
  })
  context.updateSelectedEntry(nextEntry)
  await navigateToMode('split')
}

async function handleSelected(entry: Parameters<typeof context.updateSelectedEntry>[0]) {
  const previousSelectionPath = context.selectedEntry.value?.relativePath || null
  const saved = await previewPaneRef.value?.save?.({ silent: true })
  if (saved === false) {
    await fileTreeRef.value?.syncSelection?.(previousSelectionPath)
    return
  }
  context.updateSelectedEntry(entry)
}

function handlePreviewSaved() {
  fileTreeRef.value?.refresh().catch(() => {})
  if (context.selectedEntry.value) {
    context.selectedEntry.value = {
      ...context.selectedEntry.value,
      updatedAt: new Date().toISOString(),
    }
  }
}

function handlePreviewFilesChanged() {
  fileTreeRef.value?.refresh().catch(() => {})
}

function handleRemotePreviewRenamed(entry: DesktopFileEntry) {
  const previousPath = context.selectedEntry.value?.relativePath || null
  const existingOpenTabs = context.workspaceState.value?.openTabs || []
  const nextOpenTabs = previousPath
    ? Array.from(new Set(existingOpenTabs.map((item) => (item === previousPath ? entry.relativePath : item))))
    : existingOpenTabs
  const nextActiveTab = context.workspaceState.value?.activeTab === previousPath
    ? entry.relativePath
    : (context.workspaceState.value?.activeTab || null)

  context.updateSelectedEntry(entry)
  context.persistWorkspaceState({
    activeTab: nextActiveTab,
    openTabs: nextOpenTabs,
  })
  void nextTick(() => {
    fileTreeRef.value?.refresh().catch(() => {})
  })
}

async function handleRemoteTreeMove(
  request: {
    sourcePath: string
    sourceIsDir: boolean
    targetDirectory: string
    trigger: 'drag' | 'menu'
  },
  respond: (result: { ok: boolean; nextPath?: string; message?: string }) => void,
) {
  const instanceId = workspace.value?.remoteInstanceId || ''
  if (!instanceId) {
    respond({ ok: false, message: '当前远程工作区实例不存在' })
    return
  }
  const previousSelectionPath = context.selectedEntry.value?.relativePath || null
  const saved = await previewPaneRef.value?.save?.({ silent: true })
  if (saved === false) {
    await fileTreeRef.value?.syncSelection?.(previousSelectionPath)
    respond({ ok: false, message: '当前文件未保存，已取消移动' })
    return
  }

  const move = resolveTreeMoveDestination(
    request.sourcePath,
    request.sourceIsDir,
    request.targetDirectory,
  )
  if (!move.ok) {
    await fileTreeRef.value?.syncSelection?.(previousSelectionPath)
    respond({ ok: false, message: move.message || '移动失败' })
    return
  }
  if (!move.changed) {
    respond({ ok: false, nextPath: move.nextPath })
    return
  }

  try {
    const targetEntries = await desktopApi.cloud.listFiles(instanceId, move.targetDirectory)
    const conflictPath = detectMovedDestinationConflict(targetEntries, request.sourcePath, move.nextPath)
    if (conflictPath) {
      await fileTreeRef.value?.syncSelection?.(previousSelectionPath)
      respond({
        ok: false,
        message: `目标目录已存在同名项：${conflictPath}`,
      })
      return
    }
    await desktopApi.cloud.renameFile(instanceId, request.sourcePath, move.nextPath)

    const rewrittenSelectionPath =
      rewriteMovedRelativePath(previousSelectionPath, request.sourcePath, move.nextPath, request.sourceIsDir)
      || previousSelectionPath
    const rewrittenEntry = rewriteMovedFileEntry(
      context.selectedEntry.value,
      request.sourcePath,
      move.nextPath,
      request.sourceIsDir,
    )
    const rewrittenState = rewriteMovedWorkspaceFileState(
      context.workspaceState.value,
      request.sourcePath,
      move.nextPath,
      request.sourceIsDir,
    )

    if (rewrittenEntry !== context.selectedEntry.value) {
      context.updateSelectedEntry(rewrittenEntry)
    } else if (rewrittenState.selectedFile !== context.workspaceState.value?.selectedFile) {
      context.updateSelectedFile(rewrittenState.selectedFile)
    }

    context.persistWorkspaceState({
      activeTab: rewrittenState.activeTab,
      openTabs: rewrittenState.openTabs,
    })

    await Promise.allSettled([
      fileTreeRef.value?.refresh(rewrittenSelectionPath) ?? Promise.resolve(),
      previewPaneRef.value?.refresh() ?? Promise.resolve(),
    ])
    message.success(request.sourceIsDir ? '远程目录已移动' : '远程文件已移动')
    respond({ ok: true, nextPath: move.nextPath })
  } catch (error) {
    await fileTreeRef.value?.syncSelection?.(previousSelectionPath)
    respond({
      ok: false,
      message: error instanceof Error ? error.message : '移动失败',
    })
  }
}

async function refreshWorkspaceFilesArea() {
  await Promise.allSettled([
    refreshRemoteFileTreeOnly(),
    refreshCurrentRemoteFileOnly(),
  ])
}

async function refreshRemoteFileTreeOnly() {
  await fileTreeRef.value?.refresh()
}

async function refreshCurrentRemoteFileOnly() {
  await previewPaneRef.value?.refresh()
}

async function saveWorkspaceFileArea() {
  await previewPaneRef.value?.save?.()
}

async function handleWorkspaceFileQuote(request: DesktopWorkspaceFileQuoteRequest) {
  if (!String(request.filePath || '').trim()) return
  if (activeMode.value === 'file') {
    await navigateToMode('split')
    await nextTick()
  }
  if (!assistantPanelRef.value?.insertWorkspaceQuote) {
    message.error('当前工作区对话尚未准备好，无法插入文件引用')
    return
  }
  await assistantPanelRef.value.insertWorkspaceQuote(request)
}

async function handleWorkspaceBrowserQuote(request: DesktopWorkspaceBrowserQuoteRequest) {
  if (!String(request.pageUrl || '').trim()) return
  if (activeMode.value === 'file') {
    await navigateToMode('split')
    await nextTick()
  }
  if (!assistantPanelRef.value?.insertBrowserQuote) {
    message.error('当前工作区对话尚未准备好，无法插入页面引用')
    return
  }
  await assistantPanelRef.value.insertBrowserQuote(request)
}

async function handleWorkspaceBrowserContinuation(request: DesktopWorkspaceBrowserQuoteRequest) {
  if (!String(request.pageUrl || '').trim()) return
  if (activeMode.value === 'file') {
    await navigateToMode('split')
    await nextTick()
  }
  if (!assistantPanelRef.value?.continueFromBrowserRequest) {
    message.error('当前工作区对话尚未准备好，无法带入当前页面')
    return
  }
  await assistantPanelRef.value.continueFromBrowserRequest(request)
}

async function handleWorkspaceBrowserOpen(request: DesktopWorkspaceBrowserOpenRequestDetail) {
  const safeUrl = normalizeSafeEmbeddedBrowserUrl(request.url)
  if (!safeUrl || safeUrl === 'about:blank') {
    message.warning('只允许打开 http / https 页面')
    return
  }

  context.updatePreviewState({
    filePreviewMode: 'browser',
    lastBrowserUrl: safeUrl,
    lastBrowserTitle: String(request.title || '').trim() || null,
  })

  if (activeMode.value === 'chat') {
    await navigateToMode('split')
  }
}

function handleWorkspaceBrowserOpenRequest(event: Event) {
  const detail = (event as CustomEvent<DesktopWorkspaceBrowserOpenRequestDetail>).detail
  if (!workspace.value || detail?.workspaceId !== workspace.value.workspaceId) return
  void handleWorkspaceBrowserOpen(detail)
}

function refreshRemoteFiles() {
  refreshWorkspaceFilesArea().catch(() => {})
}

function toggleRemoteFileTree() {
  if (!canToggleRemoteFileTree.value) return
  remoteFileTreeCollapsed.value = !remoteFileTreeCollapsed.value
}

async function runWithVisibleRemoteFileTree(task: () => void | Promise<void>) {
  if (canToggleRemoteFileTree.value && remoteFileTreeCollapsed.value) {
    remoteFileTreeCollapsed.value = false
    await nextTick()
  }
  await task()
}

function focusFileTree() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.focusTree?.()
  })
}

function createRemoteFile() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.startCreateFile?.()
  })
}

function createRemoteDirectory() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.startCreateDir?.()
  })
}

function renameSelectedEntry() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.startRenameSelected?.()
  })
}

function deleteSelectedEntry() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.deleteSelected?.()
  })
}

function uploadRemoteFiles() {
  runWithVisibleRemoteFileTree(async () => {
    await fileTreeRef.value?.triggerUpload?.()
  }).catch(() => {})
}

async function reopenSelectedOfficeDocument() {
  const entry = context.selectedEntry.value
  if (entry) {
    await handleSelected(entry)
  }
}

function handleCloudEvent(event: Parameters<Parameters<typeof desktopApi.cloud.onEvent>[0]>[0]) {
  if (event.type !== 'status' || event.payload.topic !== 'office-sync') return
  if (workspace.value?.remoteInstanceId && event.instanceId !== workspace.value.remoteInstanceId) return

  const relativePath = String(event.payload.relativePath || '')
  if (!relativePath) return

  officeSyncStateByPath.value = {
    ...officeSyncStateByPath.value,
    [relativePath]: {
      phase: String(event.payload.phase || 'status'),
      localPath: event.payload.localPath ? String(event.payload.localPath) : undefined,
      syncedAt: event.payload.syncedAt ? String(event.payload.syncedAt) : null,
      error: event.payload.error ? String(event.payload.error) : undefined,
    },
  }

  if (event.payload.phase === 'error' && context.selectedEntry.value?.relativePath === relativePath) {
    message.error(String(event.payload.error || 'ONLYOFFICE 自动回传失败'))
  }
}

function handleWorkspaceSessionRequest(event: Event) {
  const detail = (event as CustomEvent<DesktopWorkspaceSessionRequestDetail>).detail
  if (!workspace.value || detail?.workspaceId !== workspace.value.workspaceId) return
  void assistantPanelRef.value?.openSession(detail.sessionId || detail.sessionKey || null)
}

function handleWorkspaceChatQuoteRequest(event: Event) {
  const detail = (event as CustomEvent<DesktopWorkspaceChatQuoteRequestDetail>).detail
  if (!workspace.value || detail?.workspaceId !== workspace.value.workspaceId) return
  if ('filePath' in detail) {
    void handleWorkspaceFileQuote(detail)
    return
  }
  void handleWorkspaceBrowserQuote(detail)
}

function handleWorkspaceBrowserContinuationRequest(event: Event) {
  const detail = (event as CustomEvent<DesktopWorkspaceBrowserQuoteRequest>).detail
  if (!workspace.value || detail?.workspaceId !== workspace.value.workspaceId) return
  void handleWorkspaceBrowserContinuation(detail)
}

function handleFileReferenceQuote(entry: DesktopFileEntry) {
  if (!workspace.value) return
  void handleWorkspaceFileQuote(
    createWorkspaceFileReferenceRequest(
      workspace.value.workspaceId,
      entry.relativePath,
      entry.isDir ? 'directory' : entry.previewKind || inferPreviewKind(entry.name),
    ),
  )
}

function updateSplitRatioFromClientX(clientX: number) {
  const bounds = workbenchRootRef.value?.getBoundingClientRect()
  if (!bounds) return
  const availableWidth = bounds.width - SPLIT_DIVIDER_WIDTH
  if (availableWidth <= 0) return
  const nextRatio = (clientX - bounds.left) / availableWidth
  splitRatio.value = clampSplitRatio(nextRatio)
}

function stopSplitResize() {
  if (!isDraggingSplit.value) return
  isDraggingSplit.value = false
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
  window.removeEventListener('mousemove', handleSplitResizeMove)
  window.removeEventListener('mouseup', stopSplitResize)
}

function handleSplitResizeMove(event: MouseEvent) {
  if (!isDraggingSplit.value) return
  event.preventDefault()
  updateSplitRatioFromClientX(event.clientX)
}

function startSplitResize(event: MouseEvent) {
  if (!showSplitDivider.value) return
  event.preventDefault()
  isDraggingSplit.value = true
  updateSplitRatioFromClientX(event.clientX)
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
  window.addEventListener('mousemove', handleSplitResizeMove)
  window.addEventListener('mouseup', stopSplitResize)
}

function updateFileSidebarWidthFromClientX(clientX: number) {
  const bounds = filePaneGridRef.value?.getBoundingClientRect()
  if (!bounds) return
  const nextWidth = clientX - bounds.left - FILE_SIDEBAR_DIVIDER_WIDTH / 2
  fileSidebarWidth.value = clampFileSidebarWidth(nextWidth)
}

function stopFileSidebarResize() {
  if (!isDraggingFileSidebar.value) return
  isDraggingFileSidebar.value = false
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
  window.removeEventListener('mousemove', handleFileSidebarResizeMove)
  window.removeEventListener('mouseup', stopFileSidebarResize)
}

function handleFileSidebarResizeMove(event: MouseEvent) {
  if (!isDraggingFileSidebar.value) return
  event.preventDefault()
  updateFileSidebarWidthFromClientX(event.clientX)
}

function startFileSidebarResize(event: MouseEvent) {
  if (!showFileSidebarDivider.value) return
  event.preventDefault()
  isDraggingFileSidebar.value = true
  updateFileSidebarWidthFromClientX(event.clientX)
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
  window.addEventListener('mousemove', handleFileSidebarResizeMove)
  window.addEventListener('mouseup', stopFileSidebarResize)
}

watch(
  () => context.workspaceState.value?.workbenchSplitRatio,
  (value) => {
    if (isDraggingSplit.value) return
    syncSplitRatio(
      typeof value === 'number' && Number.isFinite(value)
        ? value
        : context.settings.value?.workspace.workbenchSplitRatio,
    )
  },
  { immediate: true },
)

watch(workbenchWidth, () => {
  if (!isDraggingSplit.value) {
    splitRatio.value = clampSplitRatio(splitRatio.value)
  }
  if (!isDraggingFileSidebar.value) {
    fileSidebarWidth.value = clampFileSidebarWidth(fileSidebarWidth.value)
  }
})

watch(splitRatio, (value) => {
  const storedRatio = context.workspaceState.value?.workbenchSplitRatio
  if (typeof storedRatio === 'number' && Math.abs(storedRatio - value) < 0.001) {
    return
  }
  context.persistWorkspaceState({ workbenchSplitRatio: value })
})

watch(
  () => context.workspaceState.value?.fileSidebarWidth,
  (value) => {
    if (isDraggingFileSidebar.value) return
    syncFileSidebarWidth(
      typeof value === 'number' && Number.isFinite(value)
        ? value
        : context.settings.value?.workspace.fileSidebarWidth,
    )
  },
  { immediate: true },
)

watch(fileSidebarWidth, (value) => {
  const storedWidth = context.workspaceState.value?.fileSidebarWidth
  if (typeof storedWidth === 'number' && Math.abs(storedWidth - value) < 1) {
    return
  }
  context.persistWorkspaceState({ fileSidebarWidth: value })
})

watch(
  () => context.workspaceState.value?.fileSidebarCollapsed,
  (collapsed) => {
    if (!context.isRemoteWorkspace.value || typeof collapsed !== 'boolean') return
    remoteFileTreeCollapsed.value = collapsed
  },
  { immediate: true },
)

watch(remoteFileTreeCollapsed, (collapsed) => {
  if (!context.isRemoteWorkspace.value) return
  if (context.workspaceState.value?.fileSidebarCollapsed === collapsed) return
  context.persistWorkspaceState({ fileSidebarCollapsed: collapsed })
})

onMounted(() => {
  syncWorkbenchWidth()
  if (workbenchRootRef.value && 'ResizeObserver' in window) {
    resizeObserver = new window.ResizeObserver(() => {
      syncWorkbenchWidth()
    })
    resizeObserver.observe(workbenchRootRef.value)
  }

  unsubscribeCloud = desktopApi.cloud.onEvent(handleCloudEvent)
  unregisterCommands = desktopCommands.registerCommands([
    {
      id: 'workspace.focus-composer',
      title: '聚焦协作输入框',
      description: '将焦点切到当前工作区协作输入区',
      scope: 'workspace',
      defaultShortcut: 'Mod+Shift+L',
      when: () => showAssistantPane.value && Boolean(assistantPanelRef.value),
      run: () => {
        assistantPanelRef.value?.focusComposer()
      },
    },
    {
      id: 'workspace.send-message',
      title: '发送当前消息',
      description: '发送当前协作区输入内容',
      scope: 'workspace',
      defaultShortcut: 'Mod+Enter',
      when: (executionContext) =>
        showAssistantPane.value
        && Boolean(assistantPanelRef.value)
        && isAssistantContext(executionContext.event?.target),
      run: async () => {
        await assistantPanelRef.value?.submitCurrentMessage()
      },
    },
    {
      id: 'workspace.start-session',
      title: '开始新任务',
      description: '创建或切换到新的任务',
      scope: 'workspace',
      when: (executionContext) =>
        showAssistantPane.value
        && Boolean(assistantPanelRef.value)
        && isAssistantContext(executionContext.event?.target),
      run: async () => {
        await assistantPanelRef.value?.startNewSession()
      },
    },
    {
      id: 'workspace.refresh-collaborate-view',
      title: '刷新协作区',
      description: '刷新当前协作区任务和消息状态',
      scope: 'workspace',
      defaultShortcut: 'F5',
      when: (executionContext) =>
        !executionContext.isTextInput
        && showAssistantPane.value
        && Boolean(assistantPanelRef.value)
        && isAssistantContext(executionContext.event?.target),
      run: async () => {
        await assistantPanelRef.value?.refreshSessionList()
        await assistantPanelRef.value?.refreshCurrentChat({ forceScrollToBottom: true })
      },
    },
    {
      id: 'workspace.focus-file-tree',
      title: '聚焦文件树',
      description: '将焦点切到当前工作区文件树',
      scope: 'workspace',
      defaultShortcut: 'Mod+Shift+E',
      when: () => showFilePane.value && Boolean(fileTreeRef.value?.focusTree),
      run: () => {
        focusFileTree()
      },
    },
    {
      id: 'workspace.refresh-files-view',
      title: '刷新文件视图',
      description: '刷新当前工作区文件树和预览状态',
      scope: 'workspace',
      defaultShortcut: 'F5',
      when: (executionContext) =>
        !executionContext.isTextInput
        && showFilePane.value
        && (activeMode.value === 'file' || isFilePaneContext(executionContext.event?.target)),
      run: async () => {
        await refreshWorkspaceFilesArea()
      },
    },
    {
      id: 'workspace.save-file',
      title: '保存文件',
      description: '保存当前文件区的编辑内容',
      scope: 'workspace',
      defaultShortcut: 'Mod+S',
      when: (executionContext) =>
        showFilePane.value
        && Boolean(previewPaneRef.value?.save)
        && (activeMode.value === 'file' || isFilePaneContext(executionContext.event?.target)),
      run: async () => {
        await saveWorkspaceFileArea()
      },
    },
    {
      id: 'workspace.new-file',
      title: '新建文件',
      description: '在当前远程目录下创建文件',
      scope: 'workspace',
      defaultShortcut: 'Mod+Alt+N',
      when: (executionContext) =>
        !executionContext.isTextInput
        && showFilePane.value
        && context.isRemoteWorkspace.value
        && typeof fileTreeRef.value?.startCreateFile === 'function'
        && (activeMode.value === 'file' || isFilePaneContext(executionContext.event?.target)),
      run: () => {
        createRemoteFile()
      },
    },
    {
      id: 'workspace.new-folder',
      title: '新建目录',
      description: '在当前远程目录下创建目录',
      scope: 'workspace',
      defaultShortcut: 'Mod+Alt+Shift+N',
      when: (executionContext) =>
        !executionContext.isTextInput
        && showFilePane.value
        && context.isRemoteWorkspace.value
        && typeof fileTreeRef.value?.startCreateDir === 'function'
        && (activeMode.value === 'file' || isFilePaneContext(executionContext.event?.target)),
      run: () => {
        createRemoteDirectory()
      },
    },
    {
      id: 'workspace.rename-selection',
      title: '重命名选中项',
      description: '重命名当前远程文件树选中项',
      scope: 'workspace',
      defaultShortcut: 'F2',
      when: (executionContext) =>
        !executionContext.isTextInput
        && showFilePane.value
        && context.isRemoteWorkspace.value
        && Boolean(context.selectedEntry.value)
        && typeof fileTreeRef.value?.startRenameSelected === 'function'
        && (activeMode.value === 'file' || isFilePaneContext(executionContext.event?.target)),
      run: () => {
        renameSelectedEntry()
      },
    },
    {
      id: 'workspace.delete-selection',
      title: '删除选中项',
      description: '删除当前远程文件树选中项',
      scope: 'workspace',
      defaultShortcut: 'Delete',
      when: (executionContext) =>
        !executionContext.isTextInput
        && showFilePane.value
        && context.isRemoteWorkspace.value
        && Boolean(context.selectedEntry.value)
        && typeof fileTreeRef.value?.deleteSelected === 'function'
        && (activeMode.value === 'file' || isFilePaneContext(executionContext.event?.target)),
      run: () => {
        deleteSelectedEntry()
      },
    },
  ])

  window.addEventListener(DESKTOP_WORKSPACE_SESSION_REQUEST, handleWorkspaceSessionRequest)
  window.addEventListener(DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST, handleWorkspaceChatQuoteRequest)
  window.addEventListener(DESKTOP_WORKSPACE_BROWSER_CONTINUATION_REQUEST, handleWorkspaceBrowserContinuationRequest)
  window.addEventListener(DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST, handleWorkspaceBrowserOpenRequest)
})

onBeforeUnmount(() => {
  stopSplitResize()
  stopFileSidebarResize()
  resizeObserver?.disconnect()
  resizeObserver = null
  unsubscribeCloud?.()
  unsubscribeCloud = null
  unregisterCommands?.()
  unregisterCommands = null
  window.removeEventListener(DESKTOP_WORKSPACE_SESSION_REQUEST, handleWorkspaceSessionRequest)
  window.removeEventListener(DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST, handleWorkspaceChatQuoteRequest)
  window.removeEventListener(DESKTOP_WORKSPACE_BROWSER_CONTINUATION_REQUEST, handleWorkspaceBrowserContinuationRequest)
  window.removeEventListener(DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST, handleWorkspaceBrowserOpenRequest)
})
</script>

<template>
  <div
    v-if="workspace"
    ref="workbenchRootRef"
    class="desktop-workbench relative flex h-full min-h-0 min-w-0 overflow-hidden"
  >
    <Transition name="desktop-pane-assistant" appear>
      <section
        v-if="showAssistantPane"
        key="assistant-pane"
        class="desktop-workbench-pane desktop-workbench-pane--assistant min-h-0 min-w-0 overflow-hidden"
        :style="assistantPaneStyle"
      >
        <DesktopRemoteAssistantPanel
          v-if="context.isRemoteWorkspace.value"
          ref="assistantPanelRef"
          class="h-full min-h-0"
          :workspace="workspace"
          :current-entry="context.selectedEntry.value"
          :initial-session-id="context.workspaceState.value?.lastSessionId || null"
          :show-session-picker="false"
          @open-file="openFileFromCollaborate"
          @session-changed="context.setLastSessionId"
        />

        <DesktopAssistantPanel
          v-else
          ref="assistantPanelRef"
          class="h-full min-h-0"
          :workspace="workspace"
          :initial-session-id="context.workspaceState.value?.lastSessionId || null"
          @open-file="openFileFromCollaborate"
          @session-changed="context.setLastSessionId"
        />
      </section>
    </Transition>

    <Transition name="desktop-divider" appear>
      <NTooltip v-if="showSplitDivider" trigger="hover">
        <template #trigger>
          <button
            type="button"
            class="desktop-workbench-divider shrink-0"
            :class="{ 'is-dragging': isDraggingSplit }"
            aria-label="调整协作与文件面板宽度"
            @mousedown="startSplitResize"
          />
        </template>
        拖动调整协作与文件面板宽度
      </NTooltip>
    </Transition>

    <Transition :name="isCompactSplit ? 'desktop-pane-file-drawer' : 'desktop-pane-file'" appear>
      <section
        v-if="showFilePane"
        key="file-pane"
        ref="filePaneRootRef"
        class="desktop-workbench-pane desktop-workbench-pane--file min-h-0 overflow-hidden"
        :class="filePaneRootClass"
        :style="filePaneStyle"
      >
        <div :class="filePaneSurfaceClass">
          <div
            v-if="context.isRemoteWorkspace.value"
            ref="filePaneGridRef"
            class="grid h-full min-h-0 min-w-0 flex-1"
            :style="remoteFilePaneGridStyle"
          >
            <DesktopRemoteFileTree
              v-if="showRemoteFileTree"
              ref="fileTreeRef"
              :workspace-id="workspace.workspaceId"
              :instance-id="workspace.remoteInstanceId || ''"
              :selected-path="context.selectedPath.value"
              :bridge-connected="context.remoteWorkspaceSummary.value?.bridgeConnected"
              @request-move="handleRemoteTreeMove"
              @selected="handleSelected"
              @quote-file="handleFileReferenceQuote"
            />
            <button
              v-if="showRemoteFileTree && !isCompactSplit"
              type="button"
              class="desktop-workbench-file-sidebar-divider"
              :class="{ 'is-dragging': isDraggingFileSidebar }"
              aria-label="调整文件树宽度"
              @mousedown="startFileSidebarResize"
            />
            <DesktopRemotePreviewPane
              ref="previewPaneRef"
              :workspace-id="workspace.workspaceId"
              :instance-id="workspace.remoteInstanceId || ''"
              :entry="context.selectedEntry.value"
              :workspace-state="context.workspaceState.value"
              :selected-path="context.selectedPath.value"
              :bridge-connected="context.remoteWorkspaceSummary.value?.bridgeConnected"
              :sidebar-collapsed="canToggleRemoteFileTree ? remoteFileTreeCollapsed : false"
              :office-sync-state="selectedOfficeSyncState"
              :on-select-entry="handleSelected"
              :on-toggle-sidebar="canToggleRemoteFileTree ? toggleRemoteFileTree : undefined"
              :on-open-office-document="reopenSelectedOfficeDocument"
              :on-refresh-current-file="refreshCurrentRemoteFileOnly"
              :on-upload-files="uploadRemoteFiles"
              :on-delete-selected="deleteSelectedEntry"
              @continue-browser="handleWorkspaceBrowserContinuation"
              @open-file="openFileFromCollaborate"
              @quote-browser="handleWorkspaceBrowserQuote"
              @quote-selection="handleWorkspaceFileQuote"
              @files-changed="handlePreviewFilesChanged"
              @renamed="handleRemotePreviewRenamed"
              @saved="handlePreviewSaved"
              @state-change="context.updatePreviewState"
            />
          </div>

          <div
            v-else-if="adapter"
            ref="filePaneGridRef"
            class="grid h-full min-h-0 min-w-0 flex-1"
            :style="localFilePaneGridStyle"
          >
            <DesktopFileTree
              v-if="showFileTreePane"
              ref="fileTreeRef"
              :adapter="adapter"
              :selected-path="context.selectedPath.value"
              :expanded-paths="context.activeExpandedPaths.value"
              @selected="handleSelected"
              @quote-file="handleFileReferenceQuote"
              @expanded-change="context.updateExpandedKeys"
            />
            <button
              v-if="showFileTreePane && !isCompactSplit"
              type="button"
              class="desktop-workbench-file-sidebar-divider"
              :class="{ 'is-dragging': isDraggingFileSidebar }"
              aria-label="调整文件树宽度"
              @mousedown="startFileSidebarResize"
            />
            <DesktopPreviewPane
              ref="previewPaneRef"
              :adapter="adapter"
              :workspace-id="workspace.workspaceId"
              :entry="context.selectedEntry.value"
              :workspace-state="context.workspaceState.value"
              :confirm-before-discarding="context.settings.value?.workspace.confirmBeforeDiscardingChanges"
              @files-changed="handlePreviewFilesChanged"
              @quote-selection="handleWorkspaceFileQuote"
              @saved="handlePreviewSaved"
              @state-change="context.updatePreviewState"
              @active-path-change="context.updateSelectedFile"
            />
          </div>
        </div>
      </section>
    </Transition>
  </div>
</template>

<style scoped>
.desktop-workbench-pane {
  will-change: transform, opacity;
}

.desktop-workbench-pane--assistant {
  transform-origin: left center;
}

.desktop-workbench-pane--file {
  transform-origin: right center;
}

.desktop-workbench-divider {
  position: relative;
  width: 8px;
  min-width: 8px;
  cursor: col-resize;
  background: transparent;
  transform-origin: center;
  will-change: transform, opacity;
}

.desktop-workbench-divider::before {
  content: '';
  position: absolute;
  top: 10px;
  bottom: 10px;
  left: 50%;
  width: 1px;
  transform: translateX(-50%);
  border-radius: 999px;
  background: transparent;
}

.desktop-workbench-divider::after {
  content: '';
  position: absolute;
  top: 10px;
  bottom: 10px;
  left: 50%;
  width: 4px;
  transform: translateX(-50%);
  border-radius: 999px;
  background: transparent;
  transition: background 160ms ease;
}

.desktop-workbench-divider:hover::after,
.desktop-workbench-divider.is-dragging::after {
  background: var(--desktop-highlight);
}

.desktop-workbench-file-sidebar-divider {
  position: relative;
  min-width: 8px;
  cursor: col-resize;
  background: transparent;
}

.desktop-workbench-file-sidebar-divider::before {
  content: '';
  position: absolute;
  top: 10px;
  bottom: 10px;
  left: 50%;
  width: 1px;
  transform: translateX(-50%);
  border-radius: 999px;
  background: transparent;
}

.desktop-workbench-file-sidebar-divider::after {
  content: '';
  position: absolute;
  top: 10px;
  bottom: 10px;
  left: 50%;
  width: 4px;
  transform: translateX(-50%);
  border-radius: 999px;
  background: transparent;
  transition: background 160ms ease;
}

.desktop-workbench-file-sidebar-divider:hover::after,
.desktop-workbench-file-sidebar-divider.is-dragging::after {
  background: var(--desktop-highlight);
}

.desktop-pane-assistant-enter-active,
.desktop-pane-assistant-leave-active,
.desktop-pane-file-enter-active,
.desktop-pane-file-leave-active,
.desktop-pane-file-drawer-enter-active,
.desktop-pane-file-drawer-leave-active,
.desktop-divider-enter-active,
.desktop-divider-leave-active {
  transition:
    opacity 220ms ease,
    transform 240ms cubic-bezier(0.22, 1, 0.36, 1);
}

.desktop-pane-assistant-enter-from,
.desktop-pane-assistant-leave-to {
  opacity: 0;
  transform: translateX(-28px) scale(0.992);
}

.desktop-pane-file-enter-from,
.desktop-pane-file-leave-to {
  opacity: 0;
  transform: translateX(48px) scale(0.992);
}

.desktop-pane-file-drawer-enter-from,
.desktop-pane-file-drawer-leave-to {
  opacity: 0;
  transform: translateX(88px) scale(0.988);
}
.desktop-divider-enter-from,
.desktop-divider-leave-to {
  opacity: 0;
  transform: scaleY(0.62);
}

@media (prefers-reduced-motion: reduce) {
  .desktop-pane-assistant-enter-active,
  .desktop-pane-assistant-leave-active,
  .desktop-pane-file-enter-active,
  .desktop-pane-file-leave-active,
  .desktop-pane-file-drawer-enter-active,
  .desktop-pane-file-drawer-leave-active,
  .desktop-divider-enter-active,
  .desktop-divider-leave-active {
    transition: none;
  }
}
</style>
