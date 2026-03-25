<script setup lang="ts">
import { computed, inject, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NInput,
  NModal,
  NSpin,
  useMessage,
} from 'naive-ui'

import { desktopApi } from '../api/desktop'
import {
  DESKTOP_WORKSPACE_SESSION_REQUEST,
  dispatchDesktopCommandEvent,
  type DesktopWorkspaceSessionRequestDetail,
} from '../commands/command-events'
import DesktopIcon from './DesktopIcon.vue'
import type { DesktopSession, DesktopWorkspace } from '../types'
import {
  DesktopWorkspaceContextKey,
  type DesktopWorkspaceContextValue,
} from '../workspace/context'
import {
  buildWorkspaceChatRouteTarget,
  buildWorkspaceSwitchRouteTarget,
} from '../workspace/use-workspace-switcher'
import { resolveViewportContextMenuPosition } from '../utils/context-menu-position.mjs'

let cachedRemoteWorkspaces: DesktopWorkspace[] | null = null
let cachedRemoteWorkspaceTotal = 0
let cachedRemoteWorkspaceCount = 0
const cachedRemoteWorkspaceSessions = new Map<string, TreeSessionEntry[]>()
const REMOTE_WORKSPACE_PAGE_SIZE = 20

interface TreeSessionEntry {
  sessionKey: string
  localSessionId: string | null
  title: string | null
  firstMessage: string | null
  lastMessageAt: string | null
  messageCount: number
}

const props = withDefaults(defineProps<{
  currentWorkspaceId: string
  currentSessionId?: string | null
  collapsed?: boolean
  expandedWidth?: number | null
}>(), {
  currentSessionId: null,
  collapsed: false,
  expandedWidth: 320,
})

const route = useRoute()
const router = useRouter()
const message = useMessage()
const workspaceContext = inject<DesktopWorkspaceContextValue | null>(DesktopWorkspaceContextKey, null)

const loading = ref(true)
const refreshing = ref(false)
const loadingMoreWorkspaces = ref(false)
const treeSearch = ref('')
const workspaces = ref<DesktopWorkspace[]>([])
const remoteWorkspaceTotal = ref(0)
const loadedRemoteWorkspaceCount = ref(0)
const currentWorkspaceSessions = ref<TreeSessionEntry[]>([])
const loadingSessions = ref(false)
const collapsedExpandedWorkspaceIds = ref<string[]>([])
const collapsedWorkspaceSessionsById = ref<Record<string, TreeSessionEntry[]>>({})
const loadingCollapsedWorkspaceIds = ref<string[]>([])
const renameSessionVisible = ref(false)
const deleteSessionVisible = ref(false)
const renameSessionTitle = ref('')
const actingSession = ref<TreeSessionEntry | null>(null)
const actingWorkspace = ref<DesktopWorkspace | null>(null)
const renaming = ref(false)
const deleting = ref(false)
const renameWorkspaceVisible = ref(false)
const deleteWorkspaceVisible = ref(false)
const renameWorkspaceTitle = ref('')
const actingWorkspaceItem = ref<DesktopWorkspace | null>(null)
const renamingWorkspace = ref(false)
const deletingWorkspace = ref(false)
const contextMenuVisible = ref(false)
const contextMenuX = ref(0)
const contextMenuY = ref(0)
const contextMenuAnchorX = ref(0)
const contextMenuAnchorY = ref(0)
const contextMenuRef = ref<HTMLElement | null>(null)
const contextMenuLabel = ref('')
const contextMenuTarget = ref<{
  kind: 'blank'
} | {
  kind: 'workspace'
  workspace: DesktopWorkspace
} | {
  kind: 'session'
  workspace: DesktopWorkspace
  session: TreeSessionEntry
} | null>(null)
const optimisticWorkspaceId = ref<string | null>(null)
const optimisticSessionId = ref<string | null | undefined>(undefined)

const effectiveCurrentWorkspaceId = computed(() => optimisticWorkspaceId.value || props.currentWorkspaceId)
const effectiveCurrentSessionId = computed(() =>
  optimisticSessionId.value !== undefined ? optimisticSessionId.value : props.currentSessionId || null,
)
const currentWorkspace = computed(
  () => workspaces.value.find((item) => item.workspaceId === props.currentWorkspaceId) || null,
)
const contextMenuWorkspaceTarget = computed(() =>
  contextMenuTarget.value?.kind === 'workspace' ? contextMenuTarget.value.workspace : null,
)
const contextMenuSessionTarget = computed(() =>
  contextMenuTarget.value?.kind === 'session'
    ? { workspace: contextMenuTarget.value.workspace, session: contextMenuTarget.value.session }
    : null,
)

function applyOptimisticSelection(workspaceId: string, sessionId: string | null = null) {
  optimisticWorkspaceId.value = workspaceId
  optimisticSessionId.value = sessionId
}

function clearOptimisticSelection() {
  optimisticWorkspaceId.value = null
  optimisticSessionId.value = undefined
}

function isWorkspaceActive(workspaceId: string) {
  return workspaceId === effectiveCurrentWorkspaceId.value
}

function isSessionActive(sessionId: string | null | undefined) {
  return Boolean(sessionId && sessionId === effectiveCurrentSessionId.value)
}

function isContextMenuActionDisabled(action: string) {
  const target = contextMenuTarget.value
  switch (action) {
    case 'refresh-tree':
      return loading.value || refreshing.value
    case 'load-more':
      return !canLoadMoreWorkspaces.value || loadingMoreWorkspaces.value
    case 'new-session':
      if (target?.kind === 'workspace') return !target.workspace.remoteInstanceId
      if (target?.kind === 'blank') return !currentWorkspace.value
      return true
    case 'open-workspace':
    case 'rename-workspace':
    case 'pin-workspace':
    case 'delete-workspace':
      return target?.kind !== 'workspace'
    case 'refresh-workspace':
      return target?.kind !== 'workspace' || !target.workspace.remoteInstanceId
    case 'open-session':
    case 'rename-session':
    case 'delete-session':
      return target?.kind !== 'session'
    default:
      return false
  }
}
const normalizedTreeSearch = computed(() => treeSearch.value.trim().toLocaleLowerCase())
const filteredCurrentWorkspaceSessions = computed(() => {
  const query = normalizedTreeSearch.value
  if (!query) return currentWorkspaceSessions.value
  return currentWorkspaceSessions.value.filter((session) => {
    const title = getSessionDisplayTitle(session).toLocaleLowerCase()
    const preview = (session.firstMessage || '').toLocaleLowerCase()
    return title.includes(query) || preview.includes(query)
  })
})
const filteredWorkspaces = computed(() => {
  const query = normalizedTreeSearch.value
  if (!query) return workspaces.value
  return workspaces.value.filter((workspace) => {
    const matchesWorkspace = workspace.name.toLocaleLowerCase().includes(query)
    if (matchesWorkspace) return true
    return getFilteredSessionsForWorkspace(workspace).length > 0
  })
})
const canLoadMoreWorkspaces = computed(
  () => loadedRemoteWorkspaceCount.value < remoteWorkspaceTotal.value,
)
const treeWidthStyle = computed(() => ({
  width: `${props.collapsed ? 130 : Math.max(220, Math.round(Number(props.expandedWidth) || 320))}px`,
}))

function sortRemoteWorkspaces(items: DesktopWorkspace[]) {
  return items.slice().sort((left, right) => {
    if (left.favorite !== right.favorite) {
      return left.favorite ? -1 : 1
    }
    if (left.primary !== right.primary) {
      return left.primary ? -1 : 1
    }
    const leftTime = Date.parse(left.updatedAt || '') || 0
    const rightTime = Date.parse(right.updatedAt || '') || 0
    if (leftTime !== rightTime) {
      return rightTime - leftTime
    }
    return left.name.localeCompare(right.name, 'zh-CN')
  })
}

function getSessionDisplayTitle(session: TreeSessionEntry) {
  return session.title || session.firstMessage || session.sessionKey
}

function formatSessionTime(value: string | null) {
  if (!value) return '刚刚'
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return value
  const diffMs = parsed.getTime() - Date.now()
  const diffMinutes = Math.round(diffMs / (1000 * 60))
  const absMinutes = Math.abs(diffMinutes)
  const rtf = new Intl.RelativeTimeFormat('zh-CN', { numeric: 'auto' })
  if (absMinutes < 1) return '刚刚'
  if (absMinutes < 60) return rtf.format(diffMinutes, 'minute')
  const diffHours = Math.round(diffMinutes / 60)
  const absHours = Math.abs(diffHours)
  if (absHours < 24) return rtf.format(diffHours, 'hour')
  const diffDays = Math.round(diffHours / 24)
  const absDays = Math.abs(diffDays)
  if (absDays < 7) return rtf.format(diffDays, 'day')
  const diffWeeks = Math.round(diffDays / 7)
  const absWeeks = Math.abs(diffWeeks)
  if (absWeeks < 5) return rtf.format(diffWeeks, 'week')
  return parsed.toLocaleDateString('zh-CN', {
    month: 'numeric',
    day: 'numeric',
  })
}

function cloneWorkspaces(items: DesktopWorkspace[]) {
  return items.map((item) => ({ ...item }))
}

function cloneTreeSessions(items: TreeSessionEntry[]) {
  return items.map((item) => ({ ...item }))
}

function sortTreeSessions(items: TreeSessionEntry[]) {
  return items.slice().sort((left, right) => {
    const leftTime = Date.parse(left.lastMessageAt || '') || 0
    const rightTime = Date.parse(right.lastMessageAt || '') || 0
    if (leftTime !== rightTime) {
      return rightTime - leftTime
    }
    return getSessionDisplayTitle(left).localeCompare(getSessionDisplayTitle(right), 'zh-CN')
  })
}

function buildTreeSessionCatalogFingerprint(items: TreeSessionEntry[]) {
  return JSON.stringify(
    sortTreeSessions(items).map((item) => ({
      sessionKey: item.sessionKey,
      title: item.title || '',
      lastMessageAt: item.lastMessageAt || '',
      messageCount: Number(item.messageCount || 0),
    })),
  )
}

function buildTreeSessionsFromLocalSessions(items: DesktopSession[]) {
  return sortTreeSessions(
    items
      .filter((item) => item.backendSessionKey)
      .map((item) => toTreeSessionEntryFromLocalSession(item)),
  )
}

function mergeRemoteWorkspaces(items: DesktopWorkspace[]) {
  const workspaceById = new Map<string, DesktopWorkspace>()
  for (const item of items) {
    workspaceById.set(item.workspaceId, { ...item })
  }
  return sortRemoteWorkspaces(Array.from(workspaceById.values()))
}

async function ensureCurrentWorkspaceVisible(items: DesktopWorkspace[]) {
  if (items.some((item) => item.workspaceId === props.currentWorkspaceId)) {
    return items
  }
  const current = await desktopApi.workspaces.get(props.currentWorkspaceId).catch(() => null)
  if (!current || current.workspaceType !== 'remote_shell' || !current.remoteInstanceId) {
    return items
  }
  return mergeRemoteWorkspaces([current, ...items])
}

function syncWorkspaceCaches(
  nextWorkspaces: DesktopWorkspace[],
  options: { total?: number; loadedCount?: number } = {},
) {
  cachedRemoteWorkspaces = cloneWorkspaces(nextWorkspaces)
  if (typeof options.total === 'number') {
    cachedRemoteWorkspaceTotal = options.total
  }
  if (typeof options.loadedCount === 'number') {
    cachedRemoteWorkspaceCount = options.loadedCount
  }
  workspaces.value = cloneWorkspaces(nextWorkspaces)
  remoteWorkspaceTotal.value = cachedRemoteWorkspaceTotal
  loadedRemoteWorkspaceCount.value = cachedRemoteWorkspaceCount
}

function updateWorkspaceCaches(updatedWorkspace: DesktopWorkspace) {
  const nextWorkspaces = sortRemoteWorkspaces(workspaces.value.map((item) =>
    item.workspaceId === updatedWorkspace.workspaceId
      ? { ...item, ...updatedWorkspace }
      : item,
  ))
  syncWorkspaceCaches(nextWorkspaces)
  if (workspaceContext?.workspace.value?.workspaceId === updatedWorkspace.workspaceId) {
    workspaceContext.workspace.value = updatedWorkspace
  }
  if (workspaceContext?.remoteWorkspaceSummary.value?.workspace.workspaceId === updatedWorkspace.workspaceId) {
    workspaceContext.remoteWorkspaceSummary.value = {
      ...workspaceContext.remoteWorkspaceSummary.value,
      workspace: updatedWorkspace,
    }
  }
}

function closeContextMenu() {
  contextMenuVisible.value = false
  contextMenuLabel.value = ''
  contextMenuTarget.value = null
}

async function positionContextMenu(anchorX: number, anchorY: number) {
  await nextTick()
  if (!contextMenuVisible.value) return
  const menuRect = contextMenuRef.value?.getBoundingClientRect()
  if (!menuRect) return
  const position = resolveViewportContextMenuPosition({
    anchorX,
    anchorY,
    menuWidth: menuRect.width,
    menuHeight: menuRect.height,
    viewportWidth: window.innerWidth,
    viewportHeight: window.innerHeight,
  })
  contextMenuX.value = position.left
  contextMenuY.value = position.top
}

async function showContextMenu(
  event: MouseEvent,
  target:
    | { kind: 'blank' }
    | { kind: 'workspace'; workspace: DesktopWorkspace }
    | { kind: 'session'; workspace: DesktopWorkspace; session: TreeSessionEntry },
) {
  event.preventDefault()
  event.stopPropagation()
  contextMenuTarget.value = target
  contextMenuLabel.value =
    target.kind === 'workspace'
      ? target.workspace.name
      : target.kind === 'session'
        ? getSessionDisplayTitle(target.session)
        : ''
  contextMenuAnchorX.value = event.clientX
  contextMenuAnchorY.value = event.clientY
  contextMenuX.value = event.clientX
  contextMenuY.value = event.clientY
  contextMenuVisible.value = true
  await positionContextMenu(event.clientX, event.clientY)
}

function openBlankContextMenu(event: MouseEvent) {
  const targetElement = event.target as HTMLElement | null
  if (targetElement?.closest('input, textarea, button')) return
  if (targetElement?.closest('.desktop-tree-workspace, .desktop-tree-session')) return
  void showContextMenu(event, { kind: 'blank' })
}

function openWorkspaceContextMenu(event: MouseEvent, workspace: DesktopWorkspace) {
  void showContextMenu(event, { kind: 'workspace', workspace })
}

function openSessionContextMenu(
  event: MouseEvent,
  workspace: DesktopWorkspace,
  session: TreeSessionEntry,
) {
  void showContextMenu(event, { kind: 'session', workspace, session })
}

async function toggleWorkspaceFavorite(workspace: DesktopWorkspace) {
  try {
    const updatedWorkspace = await desktopApi.workspaces.update(workspace.workspaceId, {
      favorite: !workspace.favorite,
    })
    updateWorkspaceCaches(updatedWorkspace)
    message.success(updatedWorkspace.favorite ? '工作区已置顶' : '已取消置顶')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '更新工作区置顶状态失败')
  }
}

async function refreshWorkspaceSessions(workspace: DesktopWorkspace) {
  if (!workspace.remoteInstanceId) return
  cachedRemoteWorkspaceSessions.delete(workspace.workspaceId)
  if (workspace.workspaceId === props.currentWorkspaceId) {
    await loadCurrentWorkspaceSessions({ force: true })
    if (isCollapsedWorkspaceExpanded(workspace.workspaceId)) {
      setCollapsedWorkspaceSessions(workspace.workspaceId, currentWorkspaceSessions.value)
    }
    return
  }
  if (isCollapsedWorkspaceExpanded(workspace.workspaceId)) {
    await loadCollapsedWorkspaceSessions(workspace, { force: true })
  }
}

function removeWorkspaceCaches(workspaceId: string) {
  const nextWorkspaces = workspaces.value.filter((item) => item.workspaceId !== workspaceId)
  syncWorkspaceCaches(nextWorkspaces)
  cachedRemoteWorkspaceSessions.delete(workspaceId)
  if (props.currentWorkspaceId === workspaceId) {
    currentWorkspaceSessions.value = []
  }
  collapsedExpandedWorkspaceIds.value = collapsedExpandedWorkspaceIds.value.filter((id) => id !== workspaceId)
  delete collapsedWorkspaceSessionsById.value[workspaceId]
  collapsedWorkspaceSessionsById.value = { ...collapsedWorkspaceSessionsById.value }
  loadingCollapsedWorkspaceIds.value = loadingCollapsedWorkspaceIds.value.filter((id) => id !== workspaceId)
}

function isCollapsedWorkspaceExpanded(workspaceId: string) {
  return collapsedExpandedWorkspaceIds.value.includes(workspaceId)
}

function isCollapsedWorkspaceLoading(workspaceId: string) {
  return loadingCollapsedWorkspaceIds.value.includes(workspaceId)
}

function setCollapsedWorkspaceSessions(workspaceId: string, sessions: TreeSessionEntry[]) {
  collapsedWorkspaceSessionsById.value = {
    ...collapsedWorkspaceSessionsById.value,
    [workspaceId]: cloneTreeSessions(sessions),
  }
}

function syncCurrentWorkspaceSessionMirror(workspaceId: string, sessions: TreeSessionEntry[]) {
  cachedRemoteWorkspaceSessions.set(workspaceId, cloneTreeSessions(sessions))
  if (isCollapsedWorkspaceExpanded(workspaceId)) {
    setCollapsedWorkspaceSessions(workspaceId, sessions)
  }
}

function clearCollapsedWorkspaceSessions(workspaceId: string) {
  const next = { ...collapsedWorkspaceSessionsById.value }
  delete next[workspaceId]
  collapsedWorkspaceSessionsById.value = next
}

function setCollapsedWorkspaceLoading(workspaceId: string, loadingState: boolean) {
  if (loadingState) {
    if (!loadingCollapsedWorkspaceIds.value.includes(workspaceId)) {
      loadingCollapsedWorkspaceIds.value = [...loadingCollapsedWorkspaceIds.value, workspaceId]
    }
    return
  }
  loadingCollapsedWorkspaceIds.value = loadingCollapsedWorkspaceIds.value.filter((id) => id !== workspaceId)
}

function filterSessionsByQuery(sessions: TreeSessionEntry[]) {
  const query = normalizedTreeSearch.value
  if (!query) return sessions
  return sessions.filter((session) => {
    const title = getSessionDisplayTitle(session).toLocaleLowerCase()
    const preview = (session.firstMessage || '').toLocaleLowerCase()
    return title.includes(query) || preview.includes(query)
  })
}

function getSearchableSessionsForWorkspace(workspace: DesktopWorkspace) {
  if (workspace.workspaceId === props.currentWorkspaceId) {
    return currentWorkspaceSessions.value
  }
  return (
    collapsedWorkspaceSessionsById.value[workspace.workspaceId]
    || cachedRemoteWorkspaceSessions.get(workspace.workspaceId)
    || []
  )
}

function getFilteredSessionsForWorkspace(workspace: DesktopWorkspace) {
  return filterSessionsByQuery(getSearchableSessionsForWorkspace(workspace))
}

function toTreeSessionEntryFromLocalSession(session: DesktopSession): TreeSessionEntry {
  return {
    sessionKey: session.backendSessionKey || session.sessionId,
    localSessionId: session.sessionId,
    title: session.title || null,
    firstMessage: null,
    lastMessageAt: session.updatedAt || session.createdAt || null,
    messageCount: 0,
  }
}

async function loadWorkspaces(options: { force?: boolean; targetCount?: number } = {}) {
  const targetCount = Math.max(options.targetCount || REMOTE_WORKSPACE_PAGE_SIZE, REMOTE_WORKSPACE_PAGE_SIZE)
  const shouldUseCache =
    !options.force
    && cachedRemoteWorkspaces
    && cachedRemoteWorkspaceCount >= targetCount
  if (shouldUseCache) {
    const ensuredCached = await ensureCurrentWorkspaceVisible(cachedRemoteWorkspaces || [])
    syncWorkspaceCaches(ensuredCached, {
      total: cachedRemoteWorkspaceTotal,
      loadedCount: cachedRemoteWorkspaceCount,
    })
    loading.value = false
    return
  }
  let hydratedFromLocal = false
  if (!options.force) {
    const localItems = await desktopApi.workspaces.list().catch(() => [])
    const localRemoteWorkspaces = sortRemoteWorkspaces(
      localItems.filter(
        (item) => item.workspaceType === 'remote_shell' && Boolean(item.remoteInstanceId),
      ),
    )
    if (localRemoteWorkspaces.length) {
      const ensuredLocal = await ensureCurrentWorkspaceVisible(localRemoteWorkspaces.slice(0, targetCount))
      syncWorkspaceCaches(ensuredLocal, {
        total: localRemoteWorkspaces.length,
        loadedCount: Math.min(localRemoteWorkspaces.length, targetCount),
      })
      hydratedFromLocal = true
    }
  }
  loading.value = !hydratedFromLocal
  try {
    let offset = 0
    let total = 0
    const nextWorkspaces: DesktopWorkspace[] = []

    do {
      const page = await desktopApi.cloud.listRemoteWorkspacesPage({
        limit: Math.min(REMOTE_WORKSPACE_PAGE_SIZE, targetCount - offset),
        offset,
      })
      total = page.total
      nextWorkspaces.push(
        ...page.items
          .map((item) => item.workspace)
          .filter((item) => item.workspaceType === 'remote_shell' && Boolean(item.remoteInstanceId)),
      )
      if (!page.items.length) {
        break
      }
      offset += page.items.length
    } while (offset < targetCount && offset < total)

    const ensured = await ensureCurrentWorkspaceVisible(mergeRemoteWorkspaces(nextWorkspaces))
    syncWorkspaceCaches(ensured, {
      total,
      loadedCount: offset || total,
    })
  } catch {
    const items = await desktopApi.workspaces.list()
    const sorted = sortRemoteWorkspaces(
      items.filter(
        (item) => item.workspaceType === 'remote_shell' && Boolean(item.remoteInstanceId),
      ),
    )
    const ensured = await ensureCurrentWorkspaceVisible(sorted.slice(0, targetCount))
    syncWorkspaceCaches(ensured, {
      total: sorted.length,
      loadedCount: Math.min(sorted.length, targetCount),
    })
  } finally {
    loading.value = false
  }
}

async function loadMoreWorkspaces() {
  if (loading.value || loadingMoreWorkspaces.value || !canLoadMoreWorkspaces.value) return
  loadingMoreWorkspaces.value = true
  try {
    const page = await desktopApi.cloud.listRemoteWorkspacesPage({
      limit: REMOTE_WORKSPACE_PAGE_SIZE,
      offset: loadedRemoteWorkspaceCount.value,
    })
    const nextPageWorkspaces = page.items
      .map((item) => item.workspace)
      .filter((item) => item.workspaceType === 'remote_shell' && Boolean(item.remoteInstanceId))
    const merged = mergeRemoteWorkspaces([...workspaces.value, ...nextPageWorkspaces])
    const ensured = await ensureCurrentWorkspaceVisible(merged)
    syncWorkspaceCaches(ensured, {
      total: page.total,
      loadedCount: page.items.length
        ? loadedRemoteWorkspaceCount.value + page.items.length
        : page.total,
    })
  } catch (error) {
    message.error(error instanceof Error ? error.message : '加载更多工作区失败')
  } finally {
    loadingMoreWorkspaces.value = false
  }
}

async function loadCurrentWorkspaceSessions(options: { force?: boolean } = {}) {
  const workspace = currentWorkspace.value
  if (!workspace?.remoteInstanceId) {
    currentWorkspaceSessions.value = []
    return
  }
  let hydratedFromLocal = false
  if (!options.force) {
    const cached = cachedRemoteWorkspaceSessions.get(workspace.workspaceId)
    if (cached) {
      currentWorkspaceSessions.value = cloneTreeSessions(cached)
      hydratedFromLocal = true
    } else {
      const localSessions = await desktopApi.sessions.list(workspace.workspaceId).catch(() => [])
      const localEntries = buildTreeSessionsFromLocalSessions(localSessions)
      if (localEntries.length) {
        currentWorkspaceSessions.value = cloneTreeSessions(localEntries)
        syncCurrentWorkspaceSessionMirror(workspace.workspaceId, localEntries)
        hydratedFromLocal = true
      }
    }
  }
  loadingSessions.value = !hydratedFromLocal
  try {
    const [remoteSessions, localSessions] = await Promise.all([
      desktopApi.cloud.listChatSessions(workspace.remoteInstanceId),
      desktopApi.sessions.list(workspace.workspaceId),
    ])
    const localSessionMap = new Map<string, DesktopSession>()
    for (const item of localSessions) {
      if (!item.backendSessionKey) continue
      localSessionMap.set(item.backendSessionKey, item)
    }
    const nextSessions = sortTreeSessions(remoteSessions.map((item) => ({
      sessionKey: item.sessionKey,
      localSessionId: localSessionMap.get(item.sessionKey)?.sessionId || null,
      title: item.title,
      firstMessage: item.firstMessage,
      lastMessageAt: item.lastMessageAt,
      messageCount: item.messageCount,
    })))
    const nextFingerprint = buildTreeSessionCatalogFingerprint(nextSessions)
    const currentFingerprint = buildTreeSessionCatalogFingerprint(currentWorkspaceSessions.value)
    syncCurrentWorkspaceSessionMirror(workspace.workspaceId, nextSessions)
    if (nextFingerprint !== currentFingerprint) {
      currentWorkspaceSessions.value = cloneTreeSessions(nextSessions)
    }
  } catch (error) {
    if (!hydratedFromLocal) {
      currentWorkspaceSessions.value = []
      message.error(error instanceof Error ? error.message : '加载远程会话失败')
    }
  } finally {
    loadingSessions.value = false
  }
}

async function loadCollapsedWorkspaceSessions(workspace: DesktopWorkspace, options: { force?: boolean } = {}) {
  if (!workspace?.remoteInstanceId) {
    clearCollapsedWorkspaceSessions(workspace.workspaceId)
    return
  }
  let hydratedFromLocal = false
  if (!options.force) {
    const cached = cachedRemoteWorkspaceSessions.get(workspace.workspaceId)
    if (cached) {
      setCollapsedWorkspaceSessions(workspace.workspaceId, cached)
      hydratedFromLocal = true
    } else {
      const localSessions = await desktopApi.sessions.list(workspace.workspaceId).catch(() => [])
      const localEntries = buildTreeSessionsFromLocalSessions(localSessions)
      if (localEntries.length) {
        setCollapsedWorkspaceSessions(workspace.workspaceId, localEntries)
        cachedRemoteWorkspaceSessions.set(workspace.workspaceId, cloneTreeSessions(localEntries))
        hydratedFromLocal = true
      }
    }
  }
  setCollapsedWorkspaceLoading(workspace.workspaceId, true)
  try {
    const [remoteSessions, localSessions] = await Promise.all([
      desktopApi.cloud.listChatSessions(workspace.remoteInstanceId),
      desktopApi.sessions.list(workspace.workspaceId),
    ])
    const localSessionMap = new Map<string, DesktopSession>()
    for (const item of localSessions) {
      if (!item.backendSessionKey) continue
      localSessionMap.set(item.backendSessionKey, item)
    }
    const nextSessions = sortTreeSessions(remoteSessions.map((item) => ({
      sessionKey: item.sessionKey,
      localSessionId: localSessionMap.get(item.sessionKey)?.sessionId || null,
      title: item.title,
      firstMessage: item.firstMessage,
      lastMessageAt: item.lastMessageAt,
      messageCount: item.messageCount,
    })))
    cachedRemoteWorkspaceSessions.set(workspace.workspaceId, cloneTreeSessions(nextSessions))
    if (isCollapsedWorkspaceExpanded(workspace.workspaceId)) {
      const currentSessions = collapsedWorkspaceSessionsById.value[workspace.workspaceId] || []
      const nextFingerprint = buildTreeSessionCatalogFingerprint(nextSessions)
      const currentFingerprint = buildTreeSessionCatalogFingerprint(currentSessions)
      if (nextFingerprint !== currentFingerprint) {
        setCollapsedWorkspaceSessions(workspace.workspaceId, nextSessions)
      }
    }
  } catch (error) {
    if (isCollapsedWorkspaceExpanded(workspace.workspaceId) && !hydratedFromLocal) {
      clearCollapsedWorkspaceSessions(workspace.workspaceId)
      message.error(error instanceof Error ? error.message : '加载远程会话失败')
    }
  } finally {
    setCollapsedWorkspaceLoading(workspace.workspaceId, false)
  }
}

async function refreshTree() {
  refreshing.value = true
  try {
    await loadWorkspaces({
      force: true,
      targetCount: Math.max(loadedRemoteWorkspaceCount.value, REMOTE_WORKSPACE_PAGE_SIZE),
    })
    await loadCurrentWorkspaceSessions({ force: true })
    if (collapsedExpandedWorkspaceIds.value.length) {
      const expandedWorkspaces = workspaces.value.filter((workspace) =>
        collapsedExpandedWorkspaceIds.value.includes(workspace.workspaceId),
      )
      for (const workspace of expandedWorkspaces) {
        if (workspace.workspaceId === props.currentWorkspaceId) {
          setCollapsedWorkspaceSessions(workspace.workspaceId, currentWorkspaceSessions.value)
        } else {
          await loadCollapsedWorkspaceSessions(workspace, { force: true })
        }
      }
    }
  } finally {
    refreshing.value = false
  }
}

function openWorkspace(workspace: DesktopWorkspace) {
  applyOptimisticSelection(workspace.workspaceId, null)
  void router.push(buildWorkspaceSwitchRouteTarget(route, workspace)).catch(() => {
    clearOptimisticSelection()
  })
}

async function toggleWorkspaceExpansion(workspace: DesktopWorkspace) {
  if (isCollapsedWorkspaceExpanded(workspace.workspaceId)) {
    collapsedExpandedWorkspaceIds.value = collapsedExpandedWorkspaceIds.value.filter(
      (id) => id !== workspace.workspaceId,
    )
    return
  }
  collapsedExpandedWorkspaceIds.value = [...collapsedExpandedWorkspaceIds.value, workspace.workspaceId]
  if (workspace.workspaceId !== props.currentWorkspaceId) {
    openWorkspace(workspace)
    void loadCollapsedWorkspaceSessions(workspace)
  } else {
    await loadCurrentWorkspaceSessions()
    setCollapsedWorkspaceSessions(workspace.workspaceId, currentWorkspaceSessions.value)
    return
  }
}

function getVisibleSessions(workspace: DesktopWorkspace) {
  if (!isCollapsedWorkspaceExpanded(workspace.workspaceId)) return []
  if (workspace.workspaceId === props.currentWorkspaceId) {
    return filteredCurrentWorkspaceSessions.value
  }
  return getFilteredSessionsForWorkspace(workspace)
}

function isWorkspaceSessionListVisible(workspace: DesktopWorkspace) {
  return isCollapsedWorkspaceExpanded(workspace.workspaceId)
}

async function requestSessionOpen(workspace: DesktopWorkspace, session: TreeSessionEntry | null) {
  const workspaceId = workspace.workspaceId
  const nextSessionId = session?.localSessionId || null
  applyOptimisticSelection(workspaceId, nextSessionId)
  void desktopApi.workspaceView.updateState(workspaceId, {
    lastSessionId: nextSessionId,
    updatedAt: new Date().toISOString(),
  }).catch(() => {})
  const dispatchSessionRequest = () => {
    dispatchDesktopCommandEvent<DesktopWorkspaceSessionRequestDetail>(
      DESKTOP_WORKSPACE_SESSION_REQUEST,
      {
        workspaceId,
        sessionId: nextSessionId,
        sessionKey: session?.sessionKey || null,
      },
    )
  }
  if (workspaceId === props.currentWorkspaceId) {
    window.setTimeout(dispatchSessionRequest, 0)
    return
  }
  void router.push(buildWorkspaceSwitchRouteTarget(route, workspace))
    .then(() => {
      window.setTimeout(dispatchSessionRequest, 60)
    })
    .catch(() => {
      clearOptimisticSelection()
    })
}

async function startNewSession(workspace: DesktopWorkspace) {
  await requestSessionOpen(workspace, null)
}

function openRenameWorkspaceModal(workspace: DesktopWorkspace) {
  actingWorkspaceItem.value = workspace
  renameWorkspaceTitle.value = workspace.name
  renameWorkspaceVisible.value = true
}

function openDeleteWorkspaceModal(workspace: DesktopWorkspace) {
  actingWorkspaceItem.value = workspace
  deleteWorkspaceVisible.value = true
}

function resetWorkspaceDialogState() {
  renameWorkspaceVisible.value = false
  deleteWorkspaceVisible.value = false
  renameWorkspaceTitle.value = ''
  actingWorkspaceItem.value = null
}

async function submitRenameWorkspace() {
  if (!actingWorkspaceItem.value) return
  const nextTitle = renameWorkspaceTitle.value.trim()
  if (!nextTitle) {
    renameWorkspaceVisible.value = false
    return
  }
  renamingWorkspace.value = true
  try {
    const updatedWorkspace = await desktopApi.workspaces.update(actingWorkspaceItem.value.workspaceId, {
      name: nextTitle,
    })
    updateWorkspaceCaches(updatedWorkspace)
    message.success('工作区名称已更新')
    resetWorkspaceDialogState()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '更新工作区名称失败')
  } finally {
    renamingWorkspace.value = false
  }
}

async function confirmDeleteWorkspace() {
  if (!actingWorkspaceItem.value) return
  deletingWorkspace.value = true
  try {
    const deletingWorkspaceId = actingWorkspaceItem.value.workspaceId
    await desktopApi.workspaces.delete(deletingWorkspaceId)
    removeWorkspaceCaches(deletingWorkspaceId)
    message.success('工作区已移除')
    resetWorkspaceDialogState()
    if (props.currentWorkspaceId === deletingWorkspaceId) {
      await router.push('/desktop/workspaces')
    }
  } catch (error) {
    message.error(error instanceof Error ? error.message : '移除工作区失败')
  } finally {
    deletingWorkspace.value = false
  }
}

function openRenameSessionModal(workspace: DesktopWorkspace, session: TreeSessionEntry) {
  actingWorkspace.value = workspace
  actingSession.value = session
  renameSessionTitle.value = getSessionDisplayTitle(session)
  renameSessionVisible.value = true
}

function openDeleteSessionModal(workspace: DesktopWorkspace, session: TreeSessionEntry) {
  actingWorkspace.value = workspace
  actingSession.value = session
  deleteSessionVisible.value = true
}

function resetSessionDialogState() {
  renameSessionVisible.value = false
  deleteSessionVisible.value = false
  renameSessionTitle.value = ''
  actingSession.value = null
  actingWorkspace.value = null
}

async function submitRenameSession() {
  if (!actingWorkspace.value?.remoteInstanceId || !actingSession.value) return
  const nextTitle = renameSessionTitle.value.trim()
  if (!nextTitle) {
    renameSessionVisible.value = false
    return
  }
  renaming.value = true
  try {
    await desktopApi.cloud.renameChatSession(
      actingWorkspace.value.remoteInstanceId,
      actingSession.value.sessionKey,
      nextTitle,
    )
    message.success('任务标题已更新')
    renameSessionVisible.value = false
    cachedRemoteWorkspaceSessions.delete(actingWorkspace.value.workspaceId)
    await loadCurrentWorkspaceSessions({ force: true })
    if (isCollapsedWorkspaceExpanded(actingWorkspace.value.workspaceId)) {
      await loadCollapsedWorkspaceSessions(actingWorkspace.value, { force: true })
    }
    resetSessionDialogState()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '更新任务标题失败')
  } finally {
    renaming.value = false
  }
}

async function confirmDeleteSession() {
  if (!actingWorkspace.value?.remoteInstanceId || !actingSession.value) return
  deleting.value = true
  try {
    const instanceId = actingWorkspace.value.remoteInstanceId
    const deletedSession = actingSession.value
    const targetWorkspace = actingWorkspace.value
    await desktopApi.cloud.deleteChatSession(
      instanceId,
      deletedSession.sessionKey,
    )
    message.success('任务已删除')
    deleteSessionVisible.value = false
    cachedRemoteWorkspaceSessions.delete(targetWorkspace.workspaceId)
    await loadCurrentWorkspaceSessions({ force: true })
    if (isCollapsedWorkspaceExpanded(targetWorkspace.workspaceId)) {
      await loadCollapsedWorkspaceSessions(targetWorkspace, { force: true })
    }
    if (
      targetWorkspace.workspaceId === props.currentWorkspaceId
      && deletedSession.localSessionId
      && deletedSession.localSessionId === props.currentSessionId
    ) {
      await startNewSession(targetWorkspace)
    }
    resetSessionDialogState()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '删除任务失败')
  } finally {
    deleting.value = false
  }
}

async function handleContextMenuAction(action: string) {
  if (isContextMenuActionDisabled(action)) return
  const target = contextMenuTarget.value
  if (!target) return
  closeContextMenu()
  switch (action) {
    case 'refresh-tree':
      await refreshTree()
      return
    case 'load-more':
      await loadMoreWorkspaces()
      return
    case 'new-session':
      if (target.kind === 'workspace') {
        await startNewSession(target.workspace)
        return
      }
      if (target.kind === 'blank' && currentWorkspace.value) {
        await startNewSession(currentWorkspace.value)
      }
      return
    case 'open-workspace':
      if (target.kind === 'workspace') {
        await openWorkspace(target.workspace)
      }
      return
    case 'refresh-workspace':
      if (target.kind === 'workspace') {
        await refreshWorkspaceSessions(target.workspace)
      }
      return
    case 'rename-workspace':
      if (target.kind === 'workspace') {
        openRenameWorkspaceModal(target.workspace)
      }
      return
    case 'pin-workspace':
      if (target.kind === 'workspace') {
        await toggleWorkspaceFavorite(target.workspace)
      }
      return
    case 'delete-workspace':
      if (target.kind === 'workspace') {
        openDeleteWorkspaceModal(target.workspace)
      }
      return
    case 'open-session':
      if (target.kind === 'session') {
        await requestSessionOpen(target.workspace, target.session)
      }
      return
    case 'rename-session':
      if (target.kind === 'session') {
        openRenameSessionModal(target.workspace, target.session)
      }
      return
    case 'delete-session':
      if (target.kind === 'session') {
        openDeleteSessionModal(target.workspace, target.session)
      }
      return
    default:
  }
}

function handleWindowPointerDown(event: PointerEvent) {
  if (!contextMenuVisible.value) return
  const target = event.target as Node | null
  if (target && contextMenuRef.value?.contains(target)) return
  closeContextMenu()
}

function handleWindowKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    closeContextMenu()
  }
}

function handleWindowResize() {
  if (!contextMenuVisible.value) return
  void positionContextMenu(contextMenuAnchorX.value, contextMenuAnchorY.value)
}

async function syncMissingCurrentWorkspaceSession(sessionId: string) {
  const workspace = currentWorkspace.value
  if (!workspace) return
  const known = currentWorkspaceSessions.value.some((item) => item.localSessionId === sessionId)
  if (known) return
  const localSessions = (await desktopApi.sessions.list(workspace.workspaceId)).filter(
    (item) => item.backendSessionKey,
  )
  const matched = localSessions.find((item) => item.sessionId === sessionId)
  if (!matched?.backendSessionKey) return
  const nextSessions = [
    toTreeSessionEntryFromLocalSession(matched),
    ...currentWorkspaceSessions.value.filter((item) => item.sessionKey !== matched.backendSessionKey),
  ]
  syncCurrentWorkspaceSessionMirror(workspace.workspaceId, nextSessions)
  currentWorkspaceSessions.value = cloneTreeSessions(nextSessions)
}

watch(
  () => props.currentWorkspaceId,
  () => {
    if (optimisticWorkspaceId.value && optimisticWorkspaceId.value === props.currentWorkspaceId) {
      optimisticWorkspaceId.value = null
    }
    if (
      optimisticSessionId.value !== undefined
      && optimisticWorkspaceId.value == null
      && effectiveCurrentWorkspaceId.value === props.currentWorkspaceId
    ) {
      optimisticSessionId.value = undefined
    }
    if (props.currentWorkspaceId && !isCollapsedWorkspaceExpanded(props.currentWorkspaceId)) {
      collapsedExpandedWorkspaceIds.value = [...collapsedExpandedWorkspaceIds.value, props.currentWorkspaceId]
    }
    void loadCurrentWorkspaceSessions().then(() => {
      if (isCollapsedWorkspaceExpanded(props.currentWorkspaceId) && currentWorkspace.value) {
        setCollapsedWorkspaceSessions(currentWorkspace.value.workspaceId, currentWorkspaceSessions.value)
      }
    })
  },
  { immediate: true },
)

watch(
  () => props.currentSessionId,
  (sessionId) => {
    if (optimisticSessionId.value !== undefined && optimisticSessionId.value === (sessionId || null)) {
      optimisticSessionId.value = undefined
    }
    if (!sessionId) return
    void syncMissingCurrentWorkspaceSession(sessionId)
  },
)

onMounted(() => {
  window.addEventListener('pointerdown', handleWindowPointerDown, true)
  window.addEventListener('keydown', handleWindowKeydown)
  window.addEventListener('resize', handleWindowResize)
  void loadWorkspaces().then(() => {
    void loadCurrentWorkspaceSessions().then(() => {
      if (currentWorkspace.value) {
        syncCurrentWorkspaceSessionMirror(currentWorkspace.value.workspaceId, currentWorkspaceSessions.value)
      }
    })
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('pointerdown', handleWindowPointerDown, true)
  window.removeEventListener('keydown', handleWindowKeydown)
  window.removeEventListener('resize', handleWindowResize)
})
</script>

<template>
  <aside
    class="desktop-panel-strong desktop-remote-workspace-tree flex h-full min-h-0 shrink-0 flex-col overflow-hidden"
    :style="treeWidthStyle"
    @contextmenu="openBlankContextMenu($event)"
  >
    <div class="desktop-remote-workspace-tree-header px-2.5 py-2">
      <div class="flex items-center gap-2">
        <div
          class="desktop-tree-search-shell min-w-0"
          :class="props.collapsed ? 'desktop-tree-search-shell--compact w-[64px]' : 'flex-1'"
        >
          <span class="desktop-tree-search__icon">
            <DesktopIcon name="search" :size="14" />
          </span>
          <input
            v-model="treeSearch"
            type="text"
            class="desktop-tree-search min-w-0"
            :class="props.collapsed ? 'desktop-tree-search--compact' : ''"
            placeholder=""
            aria-label="搜索工作区和会话"
          >
        </div>
        <button
          v-if="!props.collapsed && currentWorkspace"
          type="button"
          class="desktop-tree-toolbar-button inline-flex h-9 w-9 items-center justify-center rounded-[10px]"
          :disabled="refreshing"
          aria-label="刷新工作区树"
          @click="refreshTree"
        >
          <DesktopIcon name="refresh" :size="16" />
        </button>
      </div>
    </div>

    <div class="desktop-remote-workspace-tree-body desktop-scrollbar desktop-tree-scroll flex-1 overflow-y-auto px-1.5 py-1.5">
      <div v-if="loading" class="flex h-full items-center justify-center">
        <NSpin size="small" />
      </div>

      <template v-else>
        <div
          v-for="workspace in filteredWorkspaces"
          :key="workspace.workspaceId"
          class="desktop-tree-group"
        >
          <button
            type="button"
            class="desktop-tree-workspace group flex w-full items-center rounded-[10px] px-2 py-[5px] text-left transition"
            :class="[
              props.collapsed ? 'gap-0 justify-start' : 'gap-2',
              isWorkspaceActive(workspace.workspaceId)
                ? 'desktop-tree-workspace--active'
                : 'desktop-tree-workspace--idle',
            ]"
            @click="toggleWorkspaceExpansion(workspace)"
            @contextmenu.prevent="openWorkspaceContextMenu($event, workspace)"
          >
            <span
              v-if="!props.collapsed"
              class="desktop-tree-workspace__icon inline-flex h-5 w-5 shrink-0 items-center justify-center"
            >
              <DesktopIcon name="workspaces" :size="16" />
            </span>
            <span class="min-w-0 flex-1">
              <span
                class="desktop-tree-workspace__title block truncate text-[12px] font-medium leading-6"
                :title="workspace.name"
                @dblclick.stop.prevent="openRenameWorkspaceModal(workspace)"
              >
                {{ workspace.name }}
              </span>
            </span>
            <span v-if="!props.collapsed" class="desktop-tree-workspace__meta shrink-0">
              <span class="desktop-tree-workspace__actions">
                <button
                  type="button"
                  class="desktop-tree-session-action inline-flex h-6 w-6 items-center justify-center rounded-[8px]"
                  aria-label="新建任务"
                  @click.stop="startNewSession(workspace)"
                >
                  <DesktopIcon name="plus" :size="12" />
                </button>
                <button
                  type="button"
                  class="desktop-tree-session-action inline-flex h-6 w-6 items-center justify-center rounded-[8px]"
                  :aria-label="workspace.favorite ? '取消置顶工作区' : '置顶工作区'"
                  @click.stop="toggleWorkspaceFavorite(workspace)"
                >
                  <DesktopIcon name="pin" :size="12" />
                </button>
                <button
                  type="button"
                  class="desktop-tree-session-action inline-flex h-6 w-6 items-center justify-center rounded-[8px]"
                  aria-label="移除工作区"
                  @click.stop="openDeleteWorkspaceModal(workspace)"
                >
                  <DesktopIcon name="trash" :size="12" />
                </button>
              </span>
            </span>
          </button>

          <div
            v-if="isWorkspaceSessionListVisible(workspace)"
            class="desktop-tree-session-list mt-1"
            :class="props.collapsed ? 'pl-[10px]' : 'ml-5 pl-4'"
          >
            <div
              v-if="props.collapsed ? isCollapsedWorkspaceLoading(workspace.workspaceId) : loadingSessions"
              class="flex items-center gap-2 px-3 py-3 text-[12px] text-[var(--desktop-soft)]"
            >
              <NSpin size="small" />
              正在加载会话
            </div>
            <div
              v-else-if="!getVisibleSessions(workspace).length"
              class="px-3 py-3 text-[12px] text-[var(--desktop-soft)]"
            >
              {{ normalizedTreeSearch ? '没有匹配的会话' : '暂无远程会话' }}
            </div>
            <button
              v-for="session in getVisibleSessions(workspace)"
              :key="session.sessionKey"
              type="button"
              class="desktop-tree-session group flex w-full items-center gap-2 rounded-[10px] px-2 py-[7px] text-left transition"
              :class="[
                isSessionActive(session.localSessionId)
                  ? 'desktop-tree-session--active'
                  : 'desktop-tree-session--idle',
              ]"
              @click="requestSessionOpen(workspace, session)"
              @contextmenu.prevent="openSessionContextMenu($event, workspace, session)"
            >
              <span class="min-w-0 flex-1">
                <span
                  class="desktop-tree-session__title block truncate font-medium"
                  :class="props.collapsed ? 'text-[12px] leading-5' : 'text-[12px] leading-6'"
                  :title="getSessionDisplayTitle(session)"
                  @dblclick.stop.prevent="openRenameSessionModal(workspace, session)"
                >
                  {{ getSessionDisplayTitle(session) }}
                </span>
              </span>
              <span v-if="!props.collapsed" class="desktop-tree-session__meta shrink-0">
                <span class="desktop-tree-session__time text-[12px] text-[var(--desktop-soft)]">
                  {{ formatSessionTime(session.lastMessageAt) }}
                </span>
                <span class="desktop-tree-session__actions">
                  <button
                    type="button"
                    class="desktop-tree-session-action inline-flex h-6 w-6 items-center justify-center rounded-[8px]"
                    aria-label="删除任务"
                    @click.stop="openDeleteSessionModal(workspace, session)"
                  >
                    <DesktopIcon name="trash" :size="12" />
                  </button>
                </span>
              </span>
            </button>
          </div>
        </div>
        <div
          v-if="canLoadMoreWorkspaces"
          class="px-1 pb-1 pt-0.5"
        >
          <button
            type="button"
            class="desktop-tree-load-more w-full rounded-[10px] px-3 py-2 text-left text-[12px] font-medium transition"
            :disabled="loadingMoreWorkspaces"
            @click="loadMoreWorkspaces"
          >
            {{ loadingMoreWorkspaces ? '加载中…' : (props.collapsed ? '更多' : '显示更多') }}
          </button>
        </div>
      </template>
    </div>

    <Teleport to="body">
      <div
        v-if="contextMenuVisible"
        ref="contextMenuRef"
        class="workspace-tree-context-menu"
        :style="{ left: `${contextMenuX}px`, top: `${contextMenuY}px` }"
        @contextmenu.prevent
      >
        <div v-if="contextMenuLabel" class="workspace-tree-context-label">{{ contextMenuLabel }}</div>

        <template v-if="contextMenuTarget?.kind === 'blank'">
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('refresh-tree')"
            @click="handleContextMenuAction('refresh-tree')"
          >
            <span class="workspace-tree-context-item__label">刷新工作区树</span>
          </button>
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('new-session')"
            @click="handleContextMenuAction('new-session')"
          >
            <span class="workspace-tree-context-item__label">新建任务</span>
          </button>
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('load-more')"
            @click="handleContextMenuAction('load-more')"
          >
            <span class="workspace-tree-context-item__label">显示更多工作区</span>
          </button>
        </template>

        <template v-else-if="contextMenuWorkspaceTarget">
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('open-workspace')"
            @click="handleContextMenuAction('open-workspace')"
          >
            <span class="workspace-tree-context-item__label">打开工作区</span>
          </button>
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('new-session')"
            @click="handleContextMenuAction('new-session')"
          >
            <span class="workspace-tree-context-item__label">新建任务</span>
          </button>
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('refresh-workspace')"
            @click="handleContextMenuAction('refresh-workspace')"
          >
            <span class="workspace-tree-context-item__label">刷新会话</span>
          </button>
          <div class="workspace-tree-context-divider" />
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('rename-workspace')"
            @click="handleContextMenuAction('rename-workspace')"
          >
            <span class="workspace-tree-context-item__label">重命名</span>
          </button>
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('pin-workspace')"
            @click="handleContextMenuAction('pin-workspace')"
          >
            <span class="workspace-tree-context-item__label">
              {{ contextMenuWorkspaceTarget.favorite ? '取消置顶' : '置顶工作区' }}
            </span>
          </button>
          <button
            type="button"
            class="workspace-tree-context-item workspace-tree-context-item-danger"
            :disabled="isContextMenuActionDisabled('delete-workspace')"
            @click="handleContextMenuAction('delete-workspace')"
          >
            <span class="workspace-tree-context-item__label">移除工作区</span>
          </button>
        </template>

        <template v-else-if="contextMenuSessionTarget">
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('open-session')"
            @click="handleContextMenuAction('open-session')"
          >
            <span class="workspace-tree-context-item__label">打开任务</span>
          </button>
          <button
            type="button"
            class="workspace-tree-context-item"
            :disabled="isContextMenuActionDisabled('rename-session')"
            @click="handleContextMenuAction('rename-session')"
          >
            <span class="workspace-tree-context-item__label">重命名</span>
          </button>
          <button
            type="button"
            class="workspace-tree-context-item workspace-tree-context-item-danger"
            :disabled="isContextMenuActionDisabled('delete-session')"
            @click="handleContextMenuAction('delete-session')"
          >
            <span class="workspace-tree-context-item__label">删除任务</span>
          </button>
        </template>
      </div>
    </Teleport>

    <NModal
      v-model:show="renameWorkspaceVisible"
      preset="card"
      title="重命名工作区"
      class="max-w-md"
      :mask-closable="false"
    >
      <NInput
        v-model:value="renameWorkspaceTitle"
        maxlength="120"
        show-count
        placeholder="输入工作区名称"
        @keydown.enter.prevent="submitRenameWorkspace"
      />
      <template #footer>
        <div class="flex justify-end gap-2">
          <button type="button" class="desktop-tree-dialog-button" @click="resetWorkspaceDialogState">取消</button>
          <button
            type="button"
            class="desktop-tree-dialog-button desktop-tree-dialog-button--primary"
            :disabled="renamingWorkspace"
            @click="submitRenameWorkspace"
          >
            {{ renamingWorkspace ? '保存中' : '保存' }}
          </button>
        </div>
      </template>
    </NModal>

    <NModal
      v-model:show="deleteWorkspaceVisible"
      preset="card"
      title="移除工作区"
      class="max-w-md"
      :mask-closable="false"
    >
      <div class="text-sm leading-7 text-[var(--desktop-muted)]">
        移除后会从桌面端列表中删除这个工作区入口，但不会删除原始文件目录。
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <button type="button" class="desktop-tree-dialog-button" @click="resetWorkspaceDialogState">取消</button>
          <button
            type="button"
            class="desktop-tree-dialog-button desktop-tree-dialog-button--danger"
            :disabled="deletingWorkspace"
            @click="confirmDeleteWorkspace"
          >
            {{ deletingWorkspace ? '移除中' : '移除' }}
          </button>
        </div>
      </template>
    </NModal>

    <NModal
      v-model:show="renameSessionVisible"
      preset="card"
      title="重命名任务"
      class="max-w-md"
      :mask-closable="false"
    >
      <NInput
        v-model:value="renameSessionTitle"
        maxlength="120"
        show-count
        placeholder="输入任务标题"
        @keydown.enter.prevent="submitRenameSession"
      />
      <template #footer>
        <div class="flex justify-end gap-2">
          <button type="button" class="desktop-tree-dialog-button" @click="resetSessionDialogState">取消</button>
          <button
            type="button"
            class="desktop-tree-dialog-button desktop-tree-dialog-button--primary"
            :disabled="renaming"
            @click="submitRenameSession"
          >
            {{ renaming ? '保存中' : '保存' }}
          </button>
        </div>
      </template>
    </NModal>

    <NModal
      v-model:show="deleteSessionVisible"
      preset="card"
      title="删除任务"
      class="max-w-md"
      :mask-closable="false"
    >
      <div class="text-sm leading-7 text-[var(--desktop-muted)]">
        删除后无法恢复，会同时移除该远程任务在当前工作区中的会话入口。
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <button type="button" class="desktop-tree-dialog-button" @click="resetSessionDialogState">取消</button>
          <button
            type="button"
            class="desktop-tree-dialog-button desktop-tree-dialog-button--danger"
            :disabled="deleting"
            @click="confirmDeleteSession"
          >
            {{ deleting ? '删除中' : '删除' }}
          </button>
        </div>
      </template>
    </NModal>
  </aside>
</template>

<style scoped>
.desktop-remote-workspace-tree {
  background: var(--desktop-panel);
}

.desktop-remote-workspace-tree-header {
  border-bottom: 1px solid var(--desktop-border);
  background: var(--desktop-panel);
}

.desktop-remote-workspace-tree-body {
  background: color-mix(in srgb, var(--desktop-panel) 92%, transparent);
}

.desktop-tree-toolbar-button {
  background: transparent;
  color: var(--desktop-muted);
  transition:
    background 0.18s ease,
    color 0.18s ease;
}

.desktop-tree-toolbar-button:hover {
  background: color-mix(in srgb, var(--desktop-sidebar-hover-bg) 76%, white 24%);
  color: var(--desktop-text);
}

.desktop-tree-search-shell {
  position: relative;
  display: flex;
  align-items: center;
}

.desktop-tree-search__icon {
  position: absolute;
  left: 10px;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--desktop-soft);
  pointer-events: none;
}

.desktop-tree-search-shell--compact .desktop-tree-search__icon {
  left: 8px;
}

.desktop-tree-search {
  height: 32px;
  width: 100%;
  border: none;
  border-radius: 10px;
  padding: 0 10px 0 32px;
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 84%, var(--desktop-border-strong) 16%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-border-strong) 78%, transparent);
  color: var(--desktop-text);
  font-size: 13px;
  outline: none;
  transition: background-color 0.16s ease, box-shadow 0.16s ease, color 0.16s ease;
}

.desktop-tree-search::placeholder {
  color: color-mix(in srgb, var(--desktop-text) 24%, var(--desktop-soft) 76%);
}

.desktop-tree-search--compact {
  padding: 0 8px 0 28px;
  font-size: 12px;
}

.desktop-tree-search:focus {
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 62%, var(--desktop-highlight) 38%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-highlight) 58%, var(--desktop-border-strong) 42%);
}

.desktop-tree-load-more {
  border: 0;
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 84%, var(--desktop-border-strong) 16%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-border-strong) 78%, transparent);
  color: color-mix(in srgb, var(--desktop-text) 78%, var(--desktop-soft) 22%);
}

.desktop-tree-load-more:hover {
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 62%, var(--desktop-highlight) 38%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-highlight) 58%, var(--desktop-border-strong) 42%);
  color: var(--desktop-text);
}

.desktop-tree-load-more:disabled {
  opacity: 0.62;
  cursor: not-allowed;
}

.desktop-tree-scroll {
  scrollbar-color: rgba(148, 163, 184, 0.38) transparent;
}

.desktop-tree-scroll::-webkit-scrollbar-thumb {
  background: rgba(148, 163, 184, 0.38);
}

.desktop-tree-scroll::-webkit-scrollbar-thumb:hover {
  background: rgba(148, 163, 184, 0.52);
}

.desktop-tree-group {
  margin-bottom: 7px;
}

.desktop-tree-workspace {
  border: 0;
}

.desktop-tree-workspace--active {
  background: color-mix(in srgb, var(--desktop-highlight) 52%, var(--desktop-panel-strong));
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-border-strong) 68%, var(--desktop-highlight) 32%);
  color: var(--desktop-text);
}

.desktop-tree-workspace--idle {
  color: var(--desktop-sidebar-text);
}

.desktop-tree-workspace--idle:hover,
.desktop-tree-workspace--active:hover {
  background: color-mix(in srgb, var(--desktop-highlight) 64%, var(--desktop-panel-strong));
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-border-strong) 62%, var(--desktop-highlight) 38%);
  color: var(--desktop-text);
}

.desktop-tree-workspace__icon {
  color: var(--desktop-soft);
}

.desktop-tree-workspace--active .desktop-tree-workspace__icon,
.desktop-tree-workspace--idle:hover .desktop-tree-workspace__icon,
.desktop-tree-workspace--active:hover .desktop-tree-workspace__icon {
  color: color-mix(in srgb, var(--desktop-text) 82%, var(--desktop-soft) 18%);
}

.desktop-tree-workspace__title {
  cursor: default;
}

.desktop-tree-workspace__meta {
  position: relative;
  display: inline-flex;
  width: 78px;
  min-width: 78px;
  justify-content: flex-end;
  align-items: center;
}

.desktop-tree-workspace__actions {
  position: absolute;
  right: 0;
  top: 50%;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  justify-content: flex-end;
  transform: translateY(-50%);
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.16s ease;
}

.desktop-tree-workspace:hover .desktop-tree-workspace__actions {
  opacity: 1;
  pointer-events: auto;
}

.desktop-tree-session-list {
  position: relative;
}

.desktop-tree-session {
  position: relative;
  margin-bottom: 2px;
  border: 0;
}

.desktop-tree-session__meta {
  position: relative;
  display: inline-flex;
  width: 48px;
  min-width: 48px;
  justify-content: flex-end;
  align-items: center;
}

.desktop-tree-session__time {
  display: inline-flex;
  width: 100%;
  justify-content: flex-end;
  white-space: nowrap;
  opacity: 1;
  transition: opacity 0.16s ease;
}

.desktop-tree-session__title {
  cursor: default;
}

.desktop-tree-session__actions {
  position: absolute;
  right: 0;
  top: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  transform: translateY(-50%);
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.16s ease;
}

.desktop-tree-session--active {
  background: color-mix(in srgb, var(--desktop-highlight) 52%, var(--desktop-panel-strong));
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-border-strong) 68%, var(--desktop-highlight) 32%);
  color: var(--desktop-text);
}

.desktop-tree-session--idle {
  color: var(--desktop-sidebar-text);
}

.desktop-tree-session--idle:hover {
  background: color-mix(in srgb, var(--desktop-highlight) 64%, var(--desktop-panel-strong));
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-border-strong) 62%, var(--desktop-highlight) 38%);
  color: var(--desktop-text);
}

.desktop-tree-session--active .desktop-tree-session__time,
.desktop-tree-session--idle:hover .desktop-tree-session__time,
.desktop-tree-session--active:hover .desktop-tree-session__time {
  color: color-mix(in srgb, var(--desktop-text) 78%, var(--desktop-soft) 22%);
}

.desktop-tree-session:hover .desktop-tree-session__time {
  opacity: 0;
}

.desktop-tree-session:hover .desktop-tree-session__actions {
  opacity: 1;
  pointer-events: auto;
}

.desktop-tree-session-action {
  color: var(--desktop-soft);
}

.desktop-tree-session-action:hover {
  background: var(--desktop-highlight);
  color: var(--desktop-text);
}

.workspace-tree-context-menu {
  position: fixed;
  z-index: 80;
  min-width: 220px;
  max-width: min(360px, calc(100vw - 24px));
  max-height: calc(100vh - 24px);
  overflow-y: auto;
  box-sizing: border-box;
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
  background: var(--desktop-panel-strong);
  padding: 8px;
  box-shadow: var(--desktop-shadow-strong);
  scrollbar-gutter: stable;
}

.workspace-tree-context-kicker {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.workspace-tree-context-label {
  margin-top: 6px;
  margin-bottom: 6px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--desktop-text);
  white-space: normal;
  overflow-wrap: anywhere;
}

.workspace-tree-context-divider {
  height: 1px;
  margin: 6px 0;
  background: var(--desktop-border);
}

.workspace-tree-context-item {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  padding: 8px 10px;
  text-align: left;
  font-size: 13px;
  color: var(--desktop-text);
  cursor: pointer;
}

.workspace-tree-context-item:hover {
  background: color-mix(in srgb, var(--desktop-sidebar-hover-bg) 74%, white 26%);
}

.workspace-tree-context-item:disabled {
  opacity: 0.46;
  cursor: not-allowed;
}

.workspace-tree-context-item__label {
  min-width: 0;
  flex: 1 1 auto;
}

.workspace-tree-context-item-danger {
  color: #b42318;
}

.desktop-tree-dialog-button {
  display: inline-flex;
  min-width: 72px;
  justify-content: center;
  border: 1px solid var(--desktop-border);
  border-radius: 10px;
  padding: 8px 12px;
  background: var(--desktop-panel);
  color: var(--desktop-text);
  transition:
    background 0.16s ease,
    color 0.16s ease,
    border-color 0.16s ease,
    opacity 0.16s ease;
}

.desktop-tree-dialog-button:hover {
  border-color: var(--desktop-border-strong);
  background: var(--desktop-highlight);
}

.desktop-tree-dialog-button:disabled {
  opacity: 0.56;
  cursor: not-allowed;
}

.desktop-tree-dialog-button--primary {
  border-color: color-mix(in srgb, var(--desktop-brand) 28%, var(--desktop-border));
  background: color-mix(in srgb, var(--desktop-brand-soft) 68%, white 32%);
  color: var(--desktop-brand-strong);
}

.desktop-tree-dialog-button--danger {
  color: #b42318;
}
</style>
