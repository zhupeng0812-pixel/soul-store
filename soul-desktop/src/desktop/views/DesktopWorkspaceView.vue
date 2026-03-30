<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NAlert, NButton, NEmpty, NSpin } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import DesktopRemoteWorkspaceTree from '../components/DesktopRemoteWorkspaceTree.vue'
import { desktopFeedbackCopy } from '../copy/feedback'
import { useDesktopLayoutChrome } from '../layout/context'
import type {
  DesktopFileEntry,
  DesktopWorkbenchMode,
  DesktopRemoteWorkspaceSummary,
  DesktopSettings,
  DesktopWorkspace,
  DesktopWorkspaceViewState,
} from '../types'
import {
  isFatalRemoteWorkspaceError,
  normalizeDesktopErrorMessage,
} from '../utils/remote-workspace.mjs'
import {
  filterDefaultWorkspaceEntries,
  getHiddenWorkspaceRootKey,
} from '../utils/file-tree.mjs'
import {
  DesktopWorkspaceContextKey,
  type DesktopWorkspaceContextValue,
} from '../workspace/context'
import { createDesktopFileNavigationController } from '../workspace/file-navigation.mjs'
import {
  resolveInitialWorkspaceFilePath,
  shouldHydrateRemoteWorkspaceBeforeInitialSelection,
} from '../workspace/initial-file-selection.mjs'
import {
  buildWorkspaceChatRouteTarget,
  buildWorkspaceDefaultRouteTarget,
  rememberOpenedWorkspace,
} from '../workspace/use-workspace-switcher'
import { guessPreviewKindFromPath } from '../../../shared/file-language.mjs'

const route = useRoute()
const router = useRouter()
const desktopCommands = useDesktopCommands()
const layoutChrome = useDesktopLayoutChrome()

const workspace = ref<DesktopWorkspace | null>(null)
const workspaceState = ref<DesktopWorkspaceViewState | null>(null)
const settings = ref<DesktopSettings | null>(null)
const selectedEntry = ref<DesktopFileEntry | null>(null)
const selectedPath = ref<string | null>(null)
const loading = ref(true)
const refreshingRemote = ref(false)
const remoteWorkspaceSummary = ref<DesktopRemoteWorkspaceSummary | null>(null)
const remoteFatalError = ref<string | null>(null)
const remoteWarning = ref<string | null>(null)
const restartingRemoteWorkspace = ref(false)
const deletingRemoteWorkspace = ref(false)

let persistTimer: ReturnType<typeof setTimeout> | null = null
let pendingPersistWorkspaceId: string | null = null
let pendingPersistState: DesktopWorkspaceViewState | null = null
let layoutPersistTimer: ReturnType<typeof setTimeout> | null = null
let pendingPersistWorkspaceLayout: DesktopSettings['workspace'] | null = null
let loadWorkspaceToken = 0
let unregisterCommands: (() => void) | null = null

const workspaceId = computed(() => String(route.params.workspaceId || ''))
const isRemoteWorkspace = computed(() => workspace.value?.workspaceType === 'remote_shell')
const remoteBridgeOffline = computed(() => remoteWorkspaceSummary.value?.bridgeConnected === false)
const activeExpandedPaths = computed(() => workspaceState.value?.expandedKeys || [])
const REMOTE_WORKSPACE_SIDEBAR_DEFAULT_WIDTH = 320
const REMOTE_WORKSPACE_SIDEBAR_MIN_WIDTH = 240
const REMOTE_WORKSPACE_SIDEBAR_MAX_WIDTH = 480
const REMOTE_WORKSPACE_SIDEBAR_MIN_CONTENT_WIDTH = 420
const REMOTE_WORKSPACE_SIDEBAR_DIVIDER_WIDTH = 8
const remoteWorkspaceShellRef = ref<HTMLElement | null>(null)
const remoteWorkspaceSidebarWidth = ref(REMOTE_WORKSPACE_SIDEBAR_DEFAULT_WIDTH)
const resizingRemoteWorkspaceSidebar = ref(false)
const showRemoteWorkspaceTree = computed(() => !layoutChrome.sidebarCollapsed.value)
const remoteWorkspaceLayoutStyle = computed(() => (
  showRemoteWorkspaceTree.value
    ? {
        gridTemplateColumns: `${remoteWorkspaceSidebarWidth.value}px ${REMOTE_WORKSPACE_SIDEBAR_DIVIDER_WIDTH}px minmax(0,1fr)`,
      }
    : { gridTemplateColumns: 'minmax(0,1fr)' }
))

function getRemoteWorkspaceSidebarMaxWidth() {
  const bounds = remoteWorkspaceShellRef.value?.getBoundingClientRect()
  if (!bounds) return REMOTE_WORKSPACE_SIDEBAR_MAX_WIDTH
  return Math.max(
    REMOTE_WORKSPACE_SIDEBAR_MIN_WIDTH,
    Math.min(
      REMOTE_WORKSPACE_SIDEBAR_MAX_WIDTH,
      bounds.width - REMOTE_WORKSPACE_SIDEBAR_MIN_CONTENT_WIDTH - REMOTE_WORKSPACE_SIDEBAR_DIVIDER_WIDTH,
    ),
  )
}

function clampRemoteWorkspaceSidebarWidth(nextWidth: number) {
  if (!Number.isFinite(nextWidth)) return REMOTE_WORKSPACE_SIDEBAR_DEFAULT_WIDTH
  return Math.min(
    getRemoteWorkspaceSidebarMaxWidth(),
    Math.max(REMOTE_WORKSPACE_SIDEBAR_MIN_WIDTH, Math.round(nextWidth)),
  )
}

function syncCollaborateSidebarWidth(value: number | null | undefined) {
  remoteWorkspaceSidebarWidth.value = clampRemoteWorkspaceSidebarWidth(
    typeof value === 'number' && Number.isFinite(value)
      ? value
      : REMOTE_WORKSPACE_SIDEBAR_DEFAULT_WIDTH,
  )
}

function updateCollaborateSidebarWidthFromClientX(clientX: number) {
  const bounds = remoteWorkspaceShellRef.value?.getBoundingClientRect()
  if (!bounds) return
  const nextWidth = clientX - bounds.left - REMOTE_WORKSPACE_SIDEBAR_DIVIDER_WIDTH / 2
  remoteWorkspaceSidebarWidth.value = clampRemoteWorkspaceSidebarWidth(nextWidth)
}

function stopCollaborateSidebarResize() {
  if (!resizingRemoteWorkspaceSidebar.value) return
  resizingRemoteWorkspaceSidebar.value = false
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
  window.removeEventListener('mousemove', handleCollaborateSidebarResizeMove)
  window.removeEventListener('mouseup', stopCollaborateSidebarResize)
}

function handleCollaborateSidebarResizeMove(event: MouseEvent) {
  if (!resizingRemoteWorkspaceSidebar.value) return
  event.preventDefault()
  updateCollaborateSidebarWidthFromClientX(event.clientX)
}

function startCollaborateSidebarResize(event: MouseEvent) {
  if (!showRemoteWorkspaceTree.value) return
  event.preventDefault()
  resizingRemoteWorkspaceSidebar.value = true
  updateCollaborateSidebarWidthFromClientX(event.clientX)
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
  window.addEventListener('mousemove', handleCollaborateSidebarResizeMove)
  window.addEventListener('mouseup', stopCollaborateSidebarResize)
}

function normalizeWorkbenchMode(value: unknown): DesktopWorkbenchMode | null {
  return value === 'chat' || value === 'split' || value === 'file' ? value : null
}

function resolveStoredWorkbenchMode() {
  return (
    normalizeWorkbenchMode(workspaceState.value?.lastWorkbenchMode)
    || normalizeWorkbenchMode(settings.value?.workspace.lastWorkbenchMode)
  )
}

function resolveStoredCollaborateSidebarWidth() {
  const workspaceWidth = workspaceState.value?.collaborateSidebarWidth
  if (typeof workspaceWidth === 'number' && Number.isFinite(workspaceWidth)) {
    return workspaceWidth
  }
  return settings.value?.workspace.collaborateSidebarWidth
}

function createLayoutSnapshotFromCurrentWorkspace() {
  if (!workspace.value) return null
  return {
    lastWorkbenchMode: resolveExplicitWorkbenchModeFromRoute() || resolveStoredWorkbenchMode() || 'chat',
    workspaceSidebarCollapsed: layoutChrome.sidebarCollapsed.value,
    fileSidebarCollapsed: workspaceState.value?.fileSidebarCollapsed ?? null,
    collaborateSidebarWidth: remoteWorkspaceSidebarWidth.value,
    fileSidebarWidth: workspaceState.value?.fileSidebarWidth ?? null,
    workbenchSplitRatio: workspaceState.value?.workbenchSplitRatio ?? null,
  } satisfies Partial<DesktopWorkspaceViewState>
}

function resolveExplicitWorkbenchModeFromRoute(): DesktopWorkbenchMode | null {
  if (route.name === 'DesktopWorkspaceFiles') {
    return 'file'
  }
  if (route.name !== 'DesktopWorkspace') {
    return null
  }
  return normalizeWorkbenchMode(route.query.mode)
}

function ensureCompatibleWorkspaceRoute() {
  if (
    (route.name === 'DesktopWorkspaceCron' || route.name === 'DesktopWorkspaceSkills')
    && workspace.value?.workspaceType !== 'remote_shell'
  ) {
    void router.replace(buildWorkspaceDefaultRouteTarget(workspaceId.value))
    return
  }

  if (route.name === 'DesktopWorkspace' && !route.query.mode) {
    const preferredMode = resolveStoredWorkbenchMode() || 'chat'
    if (preferredMode === 'file') {
      void router.replace(`/desktop/workspaces/${workspaceId.value}/files`)
      return
    }
    if (preferredMode === 'split') {
      void router.replace({
        path: `/desktop/workspaces/${workspaceId.value}`,
        query: { mode: 'split' },
      })
    }
  }
}

function syncWorkbenchModePreferenceFromRoute() {
  const nextMode = resolveExplicitWorkbenchModeFromRoute()
  if (!nextMode || workspaceState.value?.lastWorkbenchMode === nextMode) {
    return
  }
  persistWorkspaceState({ lastWorkbenchMode: nextMode })
}

function applyWorkbenchModeSidebarPolicy(mode: DesktopWorkbenchMode | null, options: { persist?: boolean } = {}) {
  if (mode !== 'chat' && mode !== 'split' && mode !== 'file') return
  const shouldPersist = options.persist !== false
  const shouldCollapseWorkspaceSidebar = mode !== 'chat'
  if (layoutChrome.sidebarCollapsed.value !== shouldCollapseWorkspaceSidebar) {
    layoutChrome.sidebarCollapsed.value = shouldCollapseWorkspaceSidebar
  }
  if (!shouldPersist || !workspace.value) return

  const patch: Partial<DesktopWorkspaceViewState> = {}
  if (workspaceState.value?.workspaceSidebarCollapsed !== shouldCollapseWorkspaceSidebar) {
    patch.workspaceSidebarCollapsed = shouldCollapseWorkspaceSidebar
  }
  if (mode === 'split' && workspaceState.value?.fileSidebarCollapsed !== true) {
    patch.fileSidebarCollapsed = true
  }
  if (mode === 'file' && workspaceState.value?.fileSidebarCollapsed !== false) {
    patch.fileSidebarCollapsed = false
  }
  if (Object.keys(patch).length > 0) {
    persistWorkspaceState(patch)
  }
}

async function flushPendingWorkspaceState() {
  if (!pendingPersistWorkspaceId || !pendingPersistState) return
  const workspaceIdToPersist = pendingPersistWorkspaceId
  const stateToPersist = pendingPersistState
  pendingPersistWorkspaceId = null
  pendingPersistState = null
  if (persistTimer) {
    clearTimeout(persistTimer)
    persistTimer = null
  }
  await desktopApi.workspaceView.updateState(workspaceIdToPersist, stateToPersist).catch(() => {})
}

async function flushPendingWorkspaceLayout() {
  if (!pendingPersistWorkspaceLayout) return
  const workspaceLayoutToPersist = pendingPersistWorkspaceLayout
  pendingPersistWorkspaceLayout = null
  if (layoutPersistTimer) {
    clearTimeout(layoutPersistTimer)
    layoutPersistTimer = null
  }
  const nextSettings = await desktopApi.settings
    .set({ workspace: workspaceLayoutToPersist })
    .catch(() => null)
  if (nextSettings) {
    settings.value = nextSettings
  }
}

function persistWorkspaceState(patch: Partial<DesktopWorkspaceViewState>) {
  if (!workspace.value) return
  const currentState = workspaceState.value
  const nextState: DesktopWorkspaceViewState = {
    workspaceId: workspace.value.workspaceId,
    selectedFile: currentState?.selectedFile || null,
    expandedKeys: currentState?.expandedKeys || [],
    openTabs: currentState?.openTabs || [],
    activeTab: currentState?.activeTab || null,
    lastSessionId: currentState?.lastSessionId || null,
    chatComposerDraft: currentState?.chatComposerDraft || null,
    lastWorkbenchMode: currentState?.lastWorkbenchMode || null,
    workspaceSidebarCollapsed: currentState?.workspaceSidebarCollapsed ?? null,
    fileSidebarCollapsed: currentState?.fileSidebarCollapsed ?? null,
    collaborateSidebarWidth: currentState?.collaborateSidebarWidth ?? null,
    fileSidebarWidth: currentState?.fileSidebarWidth ?? null,
    workbenchSplitRatio: currentState?.workbenchSplitRatio ?? null,
    preferredRemoteModel: currentState?.preferredRemoteModel || null,
    filePreviewMode: currentState?.filePreviewMode || 'file',
    lastBrowserUrl: currentState?.lastBrowserUrl || null,
    lastBrowserTitle: currentState?.lastBrowserTitle || null,
    updatedAt: new Date().toISOString(),
    ...(currentState || {}),
    ...patch,
  }
  workspaceState.value = nextState
  pendingPersistWorkspaceId = nextState.workspaceId
  pendingPersistState = nextState
  if (persistTimer) {
    clearTimeout(persistTimer)
  }
  persistTimer = setTimeout(() => {
    void flushPendingWorkspaceState()
  }, 120)
}

function persistWorkspaceLayout(patch: Partial<DesktopSettings['workspace']>) {
  if (!settings.value) return
  const nextWorkspaceSettings: DesktopSettings['workspace'] = {
    ...settings.value.workspace,
    ...patch,
  }
  settings.value = {
    ...settings.value,
    workspace: nextWorkspaceSettings,
  }
  pendingPersistWorkspaceLayout = nextWorkspaceSettings
  if (layoutPersistTimer) {
    clearTimeout(layoutPersistTimer)
  }
  layoutPersistTimer = setTimeout(() => {
    void flushPendingWorkspaceLayout()
  }, 120)
}

function applyRemoteSummary(summary: DesktopRemoteWorkspaceSummary | null) {
  remoteWorkspaceSummary.value = summary
  if (summary) {
    workspace.value = summary.workspace
    remoteFatalError.value = null
  }
}

function updateSelectedFile(filePath: string | null) {
  selectedPath.value = filePath
  persistWorkspaceState({ selectedFile: filePath })
}

function updateSelectedEntry(entry: DesktopFileEntry | null) {
  selectedEntry.value = entry
  if (entry && !entry.isDir) {
    updateSelectedFile(entry.relativePath)
    return
  }
  updateSelectedFile(null)
}

function buildRestorableEntry(filePath: string | null): DesktopFileEntry | null {
  const normalizedPath = String(filePath || '').replace(/^\/+/, '')
  if (!normalizedPath) return null
  const name = normalizedPath.split('/').filter(Boolean).pop() || normalizedPath
  return {
    key: normalizedPath,
    name,
    relativePath: normalizedPath,
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: guessPreviewKindFromPath(name),
  }
}

function mapEntriesToBreadcrumbOptions(entries: DesktopFileEntry[]) {
  return entries.map((entry) => ({
    label: entry.name,
    value: entry.relativePath,
    relativePath: entry.relativePath,
    kind: entry.isDir ? 'dir' : 'file',
    isLeaf: !entry.isDir,
  }))
}

async function listLocalBreadcrumbDirectory(rootPath: string) {
  if (!workspace.value) {
    return []
  }
  const normalizedRootPath = String(rootPath || '')
  let entries = await desktopApi.files.list(workspace.value.workspaceId, normalizedRootPath)
  const hiddenRootKey = normalizedRootPath ? null : getHiddenWorkspaceRootKey(entries)
  if (!normalizedRootPath && hiddenRootKey && entries[0]?.isDir) {
    entries = await desktopApi.files.list(workspace.value.workspaceId, entries[0].relativePath)
  }
  return mapEntriesToBreadcrumbOptions(
    filterDefaultWorkspaceEntries(entries, { hiddenRootKey }),
  )
}

async function getCachedRemoteBreadcrumbDirectory(
  workspaceIdValue: string,
  remoteInstanceId: string,
  rootPath: string,
) {
  const normalizedRootPath = String(rootPath || '')
  const cached = await desktopApi.cache
    .getRemoteDirectoryCatalog(workspaceIdValue, remoteInstanceId, normalizedRootPath)
    .catch(() => null)
  if (!cached) {
    return null
  }

  const hiddenRootKey = getHiddenWorkspaceRootKey(cached.items || [])
  if (!normalizedRootPath && hiddenRootKey && cached.items?.[0]?.isDir) {
    const nestedCached = await desktopApi.cache
      .getRemoteDirectoryCatalog(workspaceIdValue, remoteInstanceId, cached.items[0].relativePath)
      .catch(() => null)
    if (!nestedCached) {
      return null
    }
    return {
      items: mapEntriesToBreadcrumbOptions(
        filterDefaultWorkspaceEntries(nestedCached.items || [], { hiddenRootKey }),
      ),
      fingerprint: nestedCached.fingerprint || cached.fingerprint || null,
    }
  }

  return {
    items: mapEntriesToBreadcrumbOptions(
      filterDefaultWorkspaceEntries(cached.items || [], { hiddenRootKey }),
    ),
    fingerprint: cached.fingerprint || null,
  }
}

async function listRemoteBreadcrumbDirectory(rootPath: string) {
  const workspaceIdValue = workspace.value?.workspaceId || workspaceId.value
  const remoteInstanceId = workspace.value?.remoteInstanceId || null
  if (!workspaceIdValue || !remoteInstanceId) {
    return []
  }

  const normalizedRootPath = String(rootPath || '')
  if (!normalizedRootPath) {
    const rootEntries = await desktopApi.cloud.listFiles(remoteInstanceId)
    const hiddenRootKey = getHiddenWorkspaceRootKey(rootEntries)
    if (hiddenRootKey && rootEntries[0]?.isDir) {
      const nestedEntries = await desktopApi.cloud.listFiles(remoteInstanceId, rootEntries[0].relativePath)
      return mapEntriesToBreadcrumbOptions(
        filterDefaultWorkspaceEntries(nestedEntries, { hiddenRootKey }),
      )
    }
    return mapEntriesToBreadcrumbOptions(
      filterDefaultWorkspaceEntries(rootEntries, { hiddenRootKey }),
    )
  }

  const cachedRoot = await desktopApi.cache
    .getRemoteDirectoryCatalog(workspaceIdValue, remoteInstanceId, '')
    .catch(() => null)
  const hiddenRootKey = getHiddenWorkspaceRootKey(cachedRoot?.items || [])
  const entries = await desktopApi.cloud.listFiles(remoteInstanceId, normalizedRootPath)
  return mapEntriesToBreadcrumbOptions(
    filterDefaultWorkspaceEntries(entries, { hiddenRootKey }),
  )
}

const fileNavigation = createDesktopFileNavigationController({
  getWorkspaceState: () => workspaceState.value,
  inferPreviewKind: guessPreviewKindFromPath,
  listDirectory: async (rootPath: string) => {
    if (workspace.value?.workspaceType === 'remote_shell') {
      return listRemoteBreadcrumbDirectory(rootPath)
    }
    return listLocalBreadcrumbDirectory(rootPath)
  },
  getCachedDirectory: async (rootPath: string) => {
    const workspaceIdValue = workspace.value?.workspaceId || workspaceId.value
    const remoteInstanceId = workspace.value?.remoteInstanceId || null
    if (!workspaceIdValue || !remoteInstanceId || workspace.value?.workspaceType !== 'remote_shell') {
      return null
    }
    return getCachedRemoteBreadcrumbDirectory(workspaceIdValue, remoteInstanceId, rootPath)
  },
  notifySaveFailure: ({ message }: { message: string }) => {
    window.dispatchEvent(new CustomEvent('desktop-toast-error', { detail: message }))
  },
  persistWorkspaceState,
  updateSelectedEntry,
})

async function hydrateRemoteWorkspaceSummary(
  targetWorkspace: DesktopWorkspace,
  requestToken = loadWorkspaceToken,
) {
  if (targetWorkspace.workspaceType !== 'remote_shell' || !targetWorkspace.remoteInstanceId) {
    return
  }
  try {
    const cloudSession = await desktopApi.cloud.getSession()
    if (!cloudSession.loggedIn) return
    const summaries = await desktopApi.cloud.listRemoteWorkspaces()
    if (requestToken !== loadWorkspaceToken) return
    if (workspace.value?.workspaceId !== targetWorkspace.workspaceId) return
    const matched =
      summaries.find(
        (item) => item.workspace.remoteInstanceId === targetWorkspace.remoteInstanceId,
      ) || null
    if (!matched) {
      remoteFatalError.value = '远程资源不存在或当前账号不可见'
    } else {
      applyRemoteSummary(matched)
      remoteWarning.value = null
    }
  } catch (error) {
    if (requestToken !== loadWorkspaceToken) return
    if (workspace.value?.workspaceId !== targetWorkspace.workspaceId) return
    const detail =
      normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspace.remoteValidateFailed
    if (isFatalRemoteWorkspaceError(detail)) {
      remoteFatalError.value = detail
    } else {
      remoteWarning.value = detail
    }
  }
}

async function loadWorkspace() {
  const requestToken = ++loadWorkspaceToken
  const previousWorkspaceId = workspace.value?.workspaceId || null
  const switchingWorkspace = Boolean(previousWorkspaceId && previousWorkspaceId !== workspaceId.value)
  const layoutSnapshot = switchingWorkspace ? createLayoutSnapshotFromCurrentWorkspace() : null
  const explicitWorkbenchMode = resolveExplicitWorkbenchModeFromRoute()
  loading.value = true
  remoteWorkspaceSummary.value = null
  remoteFatalError.value = null
  remoteWarning.value = null
  try {
    await Promise.allSettled([flushPendingWorkspaceState(), flushPendingWorkspaceLayout()])
    const [nextWorkspace, nextSettings, nextWorkspaceState] = await Promise.all([
      desktopApi.workspaces.get(workspaceId.value),
      desktopApi.settings.get(),
      desktopApi.workspaceView.getState(workspaceId.value),
    ])
    if (requestToken !== loadWorkspaceToken) return
    workspace.value = nextWorkspace
    settings.value = nextSettings
    workspaceState.value = nextWorkspace && nextWorkspaceState
      ? {
          ...nextWorkspaceState,
          ...(layoutSnapshot || {}),
        }
      : nextWorkspaceState
    syncCollaborateSidebarWidth(resolveStoredCollaborateSidebarWidth())
    if (typeof workspaceState.value?.workspaceSidebarCollapsed === 'boolean') {
      layoutChrome.sidebarCollapsed.value = workspaceState.value.workspaceSidebarCollapsed
    }
    if (nextWorkspace && layoutSnapshot) {
      persistWorkspaceState(layoutSnapshot)
    }
    if (!previousWorkspaceId && explicitWorkbenchMode) {
      applyWorkbenchModeSidebarPolicy(explicitWorkbenchMode)
    }
    const shouldHydrateBeforeInitialSelection = shouldHydrateRemoteWorkspaceBeforeInitialSelection(
      nextWorkspace,
      nextWorkspaceState,
    )
    if (shouldHydrateRemoteWorkspaceBeforeInitialSelection(nextWorkspace, nextWorkspaceState)) {
      await hydrateRemoteWorkspaceSummary(nextWorkspace, requestToken)
      if (requestToken !== loadWorkspaceToken) return
    }
    const restorableFilePath = shouldHydrateBeforeInitialSelection && remoteFatalError.value
      ? null
      : await resolveInitialWorkspaceFilePath({
        workspaceState: nextWorkspaceState,
        listDirectory: async (rootPath: string) => {
          if (nextWorkspace?.workspaceType === 'remote_shell') {
            return listRemoteBreadcrumbDirectory(rootPath)
          }
          return listLocalBreadcrumbDirectory(rootPath)
        },
      })
    const restorableEntry = buildRestorableEntry(restorableFilePath)
    selectedPath.value = restorableFilePath
    selectedEntry.value = restorableEntry
    fileNavigation.reset(restorableEntry)
    ensureCompatibleWorkspaceRoute()
    syncWorkbenchModePreferenceFromRoute()
    if (!workspace.value) {
      return
    }
    loading.value = false
    void desktopApi.workspaces.touch(workspace.value.workspaceId).catch(() => {})
    if (!shouldHydrateBeforeInitialSelection) {
      void hydrateRemoteWorkspaceSummary(workspace.value, requestToken)
    }
  } finally {
    if (requestToken === loadWorkspaceToken) {
      loading.value = false
    }
  }
}

async function refreshRemoteWorkspace() {
  if (!workspace.value?.remoteInstanceId) return
  refreshingRemote.value = true
  try {
    const summaries = await desktopApi.cloud.listRemoteWorkspaces()
    const matched =
      summaries.find((item) => item.workspace.remoteInstanceId === workspace.value?.remoteInstanceId) ||
      null
    applyRemoteSummary(matched)
    remoteFatalError.value = matched ? null : '远程资源不存在或当前账号不可见'
    remoteWarning.value = null
  } catch (error) {
    const detail =
      normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspace.remoteRefreshFailed
    if (isFatalRemoteWorkspaceError(detail)) {
      remoteFatalError.value = detail
    } else {
      remoteWarning.value = detail
    }
  } finally {
    refreshingRemote.value = false
  }
}

const context: DesktopWorkspaceContextValue = {
  workspace,
  workspaceState,
  settings,
  selectedEntry,
  selectedPath,
  activeExpandedPaths,
  isRemoteWorkspace,
  remoteWorkspaceSummary,
  remoteBridgeOffline,
  remoteFatalError,
  remoteWarning,
  loading,
  refreshingRemote,
  restartingRemoteWorkspace,
  deletingRemoteWorkspace,
  reloadWorkspace: loadWorkspace,
  refreshRemoteWorkspace,
  applyRemoteSummary,
  persistWorkspaceState,
  persistWorkspaceLayout,
  updateSelectedEntry,
  updateSelectedFile,
  updateExpandedKeys: (keys) => persistWorkspaceState({ expandedKeys: keys }),
  updatePreviewState: (patch) => persistWorkspaceState(patch),
  fileNavigation,
  setLastSessionId: (sessionId) => persistWorkspaceState({ lastSessionId: sessionId }),
}

provide(DesktopWorkspaceContextKey, context)

watch(
  () => workspaceId.value,
  () => {
    loadWorkspace().catch(() => {})
  },
)

watch(
  () => [
    route.name,
    String(route.query.mode || ''),
    workspace.value?.workspaceType,
    workspaceId.value,
    workspaceState.value?.lastWorkbenchMode,
  ],
  () => {
    ensureCompatibleWorkspaceRoute()
    syncWorkbenchModePreferenceFromRoute()
  },
)

watch(
  () => resolveExplicitWorkbenchModeFromRoute(),
  (mode, previousMode) => {
    if (mode === previousMode) return
    applyWorkbenchModeSidebarPolicy(mode)
  },
)

watch(
  () => [workspace.value?.workspaceId, workspace.value?.name, workspace.value?.workspaceType] as const,
  () => {
    if (!workspace.value) return
    rememberOpenedWorkspace(workspace.value)
  },
  { immediate: true },
)

watch(
  () => workspaceState.value?.collaborateSidebarWidth,
  (value) => {
    if (resizingRemoteWorkspaceSidebar.value) return
    syncCollaborateSidebarWidth(
      typeof value === 'number' && Number.isFinite(value)
        ? value
        : settings.value?.workspace.collaborateSidebarWidth,
    )
  },
  { immediate: true },
)

watch(remoteWorkspaceSidebarWidth, (value) => {
  const storedWidth = workspaceState.value?.collaborateSidebarWidth
  if (typeof storedWidth === 'number' && Math.abs(storedWidth - value) < 1) {
    return
  }
  persistWorkspaceState({ collaborateSidebarWidth: value })
})

watch(
  () => [workspace.value?.workspaceId, workspaceState.value?.workspaceSidebarCollapsed] as const,
  ([currentWorkspaceId, collapsed]) => {
    if (!currentWorkspaceId || typeof collapsed !== 'boolean') return
    if (layoutChrome.sidebarCollapsed.value !== collapsed) {
      layoutChrome.sidebarCollapsed.value = collapsed
    }
  },
  { immediate: true },
)

watch(
  () => layoutChrome.sidebarCollapsed.value,
  (collapsed) => {
    if (!workspace.value || workspaceState.value?.workspaceSidebarCollapsed === collapsed) {
      return
    }
    persistWorkspaceState({ workspaceSidebarCollapsed: collapsed })
  },
)

onMounted(() => {
  loadWorkspace().catch(() => {})
  unregisterCommands = desktopCommands.registerCommands([
    {
      id: 'workspace.open-chat',
      title: '切换到对话模式',
      description: '打开当前工作区对话视图',
      scope: 'workspace',
      defaultShortcut: 'Mod+1',
      when: ({ workspaceId: activeWorkspaceId }) => Boolean(activeWorkspaceId),
      run: async () => {
        if (!workspaceId.value) return
        await router.push(buildWorkspaceChatRouteTarget(workspaceId.value))
      },
    },
    {
      id: 'workspace.open-split',
      title: '切换到协作模式',
      description: '打开当前工作区协作分栏视图',
      scope: 'workspace',
      defaultShortcut: 'Mod+2',
      when: ({ workspaceId: activeWorkspaceId }) => Boolean(activeWorkspaceId),
      run: async () => {
        if (!workspaceId.value) return
        await router.push({
          path: `/desktop/workspaces/${workspaceId.value}`,
          query: { mode: 'split' },
        })
      },
    },
    {
      id: 'workspace.open-files',
      title: '切换到文件模式',
      description: '打开当前工作区文件视图',
      scope: 'workspace',
      defaultShortcut: 'Mod+3',
      when: ({ workspaceId: activeWorkspaceId }) => Boolean(activeWorkspaceId),
      run: async () => {
        if (!workspaceId.value) return
        await router.push(`/desktop/workspaces/${workspaceId.value}/files`)
      },
    },
    {
      id: 'workspace.open-runtime',
      title: '切换到运行时面板',
      description: '打开当前工作区运行时视图',
      scope: 'workspace',
      defaultShortcut: 'Mod+4',
      when: ({ workspaceId: activeWorkspaceId }) => Boolean(activeWorkspaceId),
      run: async () => {
        if (!workspaceId.value) return
        await router.push(`/desktop/workspaces/${workspaceId.value}/runtime`)
      },
    },
  ])
})

onBeforeUnmount(() => {
  stopCollaborateSidebarResize()
  void flushPendingWorkspaceState()
  void flushPendingWorkspaceLayout()
  unregisterCommands?.()
  unregisterCommands = null
})
</script>

<template>
  <div
    v-if="loading && !workspace"
    class="flex h-full min-h-0 items-center justify-center"
  >
    <NSpin size="large" :description="desktopFeedbackCopy.workspace.loading" />
  </div>

  <div v-else-if="workspace" class="flex h-full min-h-0 flex-col overflow-hidden">
    <NAlert v-if="remoteWarning" type="warning" :show-icon="false" class="mx-4 mb-2 shrink-0">
      {{ remoteWarning }}
    </NAlert>

    <div
      v-if="remoteFatalError"
      class="desktop-panel-strong mx-4 mb-4 flex min-h-0 flex-1 flex-col items-start justify-center gap-4 p-6"
    >
      <div class="desktop-kicker">Runtime Access</div>
      <div class="text-lg font-semibold tracking-[-0.03em]">
        {{ desktopFeedbackCopy.workspace.remoteAccessUnavailable }}
      </div>
      <div class="max-w-xl text-sm leading-7 text-[var(--desktop-muted)]">
        {{ remoteFatalError }}
      </div>
      <div class="flex gap-2">
        <NButton tertiary @click="router.push('/desktop/workspaces')">
          {{ desktopFeedbackCopy.workspace.backToList }}
        </NButton>
        <NButton
          type="primary"
          strong
          @click="router.push({ path: '/desktop/login', query: { redirect: route.fullPath } })"
        >
          {{ desktopFeedbackCopy.workspace.goToLogin }}
        </NButton>
      </div>
    </div>

    <div v-else class="min-h-0 flex-1 overflow-hidden">
      <div
        v-if="isRemoteWorkspace"
        ref="remoteWorkspaceShellRef"
        class="grid h-full min-h-0 min-w-0 overflow-hidden"
        :style="remoteWorkspaceLayoutStyle"
      >
        <DesktopRemoteWorkspaceTree
          v-if="showRemoteWorkspaceTree"
          :current-workspace-id="workspace.workspaceId"
          :current-session-id="workspaceState?.lastSessionId || null"
          :collapsed="layoutChrome.sidebarCollapsed.value"
          :expanded-width="remoteWorkspaceSidebarWidth"
        />
        <button
          v-if="showRemoteWorkspaceTree"
          type="button"
          class="desktop-workspace-sidebar-divider"
          :class="{ 'is-dragging': resizingRemoteWorkspaceSidebar }"
          aria-label="调整工作区侧栏宽度"
          @mousedown="startCollaborateSidebarResize"
        />
        <div class="min-h-0 min-w-0 flex-1 overflow-hidden">
          <router-view />
        </div>
      </div>

      <router-view v-else />
    </div>
  </div>

  <div v-else class="flex h-full min-h-0 items-center justify-center">
    <NEmpty :description="desktopFeedbackCopy.workspace.missing" />
  </div>
</template>

<style scoped>
.desktop-workspace-sidebar-divider {
  position: relative;
  min-width: 8px;
  cursor: col-resize;
  background: transparent;
}

.desktop-workspace-sidebar-divider::before {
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

.desktop-workspace-sidebar-divider::after {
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

.desktop-workspace-sidebar-divider:hover::after,
.desktop-workspace-sidebar-divider.is-dragging::after {
  background: var(--desktop-highlight);
}
</style>
