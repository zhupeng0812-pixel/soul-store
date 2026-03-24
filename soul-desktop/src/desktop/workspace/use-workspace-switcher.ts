import type { RouteLocationNormalizedLoaded, RouteLocationRaw } from 'vue-router'

import type { DesktopWorkspace } from '../types'

const workspaceSwitcherStorageKey = 'soul-desktop.workspace-switcher.v1'

interface DesktopWorkspaceSwitcherEntry {
  workspaceId: string
  name: string
  workspaceType: DesktopWorkspace['workspaceType']
}

interface DesktopWorkspaceSwitcherState {
  entries: DesktopWorkspaceSwitcherEntry[]
  activeWorkspaceId: string | null
  previousWorkspaceId: string | null
}

const workspaceSwitcherState: DesktopWorkspaceSwitcherState = {
  entries: [],
  activeWorkspaceId: null,
  previousWorkspaceId: null,
}

let workspaceSwitcherLoaded = false

function normalizeWorkspaceSwitcherEntry(
  input: Partial<DesktopWorkspaceSwitcherEntry> & Pick<DesktopWorkspaceSwitcherEntry, 'workspaceId'>,
): DesktopWorkspaceSwitcherEntry {
  return {
    workspaceId: String(input.workspaceId || '').trim(),
    name: String(input.name || '').trim() || '未命名工作区',
    workspaceType:
      input.workspaceType === 'local_shell' || input.workspaceType === 'remote_shell'
        ? input.workspaceType
        : 'local_temp',
  }
}

function readWorkspaceSwitcherStorage() {
  if (typeof window === 'undefined') {
    return null
  }
  try {
    const raw = window.sessionStorage.getItem(workspaceSwitcherStorageKey)
    if (!raw) return null
    const parsed = JSON.parse(raw)
    return {
      entries: Array.isArray(parsed?.entries)
        ? parsed.entries
            .filter((item: DesktopWorkspaceSwitcherEntry | null) => item?.workspaceId)
            .map((item: DesktopWorkspaceSwitcherEntry) => normalizeWorkspaceSwitcherEntry(item))
        : [],
      activeWorkspaceId: parsed?.activeWorkspaceId ? String(parsed.activeWorkspaceId) : null,
      previousWorkspaceId: parsed?.previousWorkspaceId ? String(parsed.previousWorkspaceId) : null,
    } satisfies DesktopWorkspaceSwitcherState
  } catch {
    return null
  }
}

function writeWorkspaceSwitcherStorage() {
  if (typeof window === 'undefined') {
    return
  }
  try {
    window.sessionStorage.setItem(
      workspaceSwitcherStorageKey,
      JSON.stringify(workspaceSwitcherState),
    )
  } catch {
    // Ignore session storage failures.
  }
}

function getLastWorkspaceEntry() {
  return workspaceSwitcherState.entries[workspaceSwitcherState.entries.length - 1] || null
}

function ensureWorkspaceSwitcherLoaded() {
  if (workspaceSwitcherLoaded) {
    return
  }
  workspaceSwitcherLoaded = true
  const stored = readWorkspaceSwitcherStorage()
  if (!stored) {
    return
  }
  workspaceSwitcherState.entries = stored.entries
  workspaceSwitcherState.activeWorkspaceId = stored.activeWorkspaceId
  workspaceSwitcherState.previousWorkspaceId = stored.previousWorkspaceId
}

function resolveAnchorWorkspaceId(currentWorkspaceId: string | null = null) {
  ensureWorkspaceSwitcherLoaded()
  const normalizedCurrentWorkspaceId = currentWorkspaceId ? String(currentWorkspaceId) : null
  if (
    normalizedCurrentWorkspaceId &&
    workspaceSwitcherState.entries.some((item) => item.workspaceId === normalizedCurrentWorkspaceId)
  ) {
    return normalizedCurrentWorkspaceId
  }
  return workspaceSwitcherState.activeWorkspaceId
}

export function rememberOpenedWorkspace(workspace: DesktopWorkspace) {
  ensureWorkspaceSwitcherLoaded()
  const nextEntry = normalizeWorkspaceSwitcherEntry({
    workspaceId: workspace.workspaceId,
    name: workspace.name,
    workspaceType: workspace.workspaceType,
  })
  const existingIndex = workspaceSwitcherState.entries.findIndex(
    (item) => item.workspaceId === nextEntry.workspaceId,
  )

  if (existingIndex >= 0) {
    workspaceSwitcherState.entries.splice(existingIndex, 1, nextEntry)
  } else {
    workspaceSwitcherState.entries.push(nextEntry)
  }

  if (workspaceSwitcherState.activeWorkspaceId !== nextEntry.workspaceId) {
    workspaceSwitcherState.previousWorkspaceId = workspaceSwitcherState.activeWorkspaceId
    workspaceSwitcherState.activeWorkspaceId = nextEntry.workspaceId
  }

  writeWorkspaceSwitcherStorage()
  return { ...workspaceSwitcherState, entries: [...workspaceSwitcherState.entries] }
}

export function removeOpenedWorkspace(workspaceId: string) {
  ensureWorkspaceSwitcherLoaded()
  const normalizedWorkspaceId = String(workspaceId || '').trim()
  if (!normalizedWorkspaceId) return

  workspaceSwitcherState.entries = workspaceSwitcherState.entries.filter(
    (item) => item.workspaceId !== normalizedWorkspaceId,
  )

  if (workspaceSwitcherState.activeWorkspaceId === normalizedWorkspaceId) {
    workspaceSwitcherState.activeWorkspaceId =
      workspaceSwitcherState.previousWorkspaceId &&
      workspaceSwitcherState.entries.some(
        (item) => item.workspaceId === workspaceSwitcherState.previousWorkspaceId,
      )
        ? workspaceSwitcherState.previousWorkspaceId
        : getLastWorkspaceEntry()?.workspaceId || null
  }

  if (workspaceSwitcherState.previousWorkspaceId === normalizedWorkspaceId) {
    workspaceSwitcherState.previousWorkspaceId = null
  }

  writeWorkspaceSwitcherStorage()
}

export function listOpenedWorkspaces() {
  ensureWorkspaceSwitcherLoaded()
  return [...workspaceSwitcherState.entries]
}

export function hasOpenedWorkspaces(minimum = 1) {
  ensureWorkspaceSwitcherLoaded()
  return workspaceSwitcherState.entries.length >= minimum
}

export function getActiveOpenedWorkspaceId() {
  ensureWorkspaceSwitcherLoaded()
  return workspaceSwitcherState.activeWorkspaceId
}

export function hasPreviousOpenedWorkspace(currentWorkspaceId: string | null = null) {
  ensureWorkspaceSwitcherLoaded()
  const currentId = resolveAnchorWorkspaceId(currentWorkspaceId)
  return Boolean(
    workspaceSwitcherState.previousWorkspaceId &&
      workspaceSwitcherState.previousWorkspaceId !== currentId &&
      workspaceSwitcherState.entries.some(
        (item) => item.workspaceId === workspaceSwitcherState.previousWorkspaceId,
      ),
  )
}

export function getOpenedWorkspaceAt(index: number) {
  ensureWorkspaceSwitcherLoaded()
  return workspaceSwitcherState.entries[index] || null
}

export function getAdjacentOpenedWorkspace(currentWorkspaceId: string | null, offset: 1 | -1) {
  ensureWorkspaceSwitcherLoaded()
  if (workspaceSwitcherState.entries.length < 2) {
    return null
  }
  const anchorWorkspaceId = resolveAnchorWorkspaceId(currentWorkspaceId)
  const anchorIndex = anchorWorkspaceId
    ? workspaceSwitcherState.entries.findIndex((item) => item.workspaceId === anchorWorkspaceId)
    : -1

  if (anchorIndex < 0) {
    return offset > 0
      ? workspaceSwitcherState.entries[0] || null
      : getLastWorkspaceEntry()
  }

  const nextIndex =
    (anchorIndex + offset + workspaceSwitcherState.entries.length) %
    workspaceSwitcherState.entries.length
  return workspaceSwitcherState.entries[nextIndex] || null
}

export function getPreviousOpenedWorkspace(currentWorkspaceId: string | null = null) {
  ensureWorkspaceSwitcherLoaded()
  const currentId = resolveAnchorWorkspaceId(currentWorkspaceId)
  if (
    !workspaceSwitcherState.previousWorkspaceId ||
    workspaceSwitcherState.previousWorkspaceId === currentId
  ) {
    return null
  }
  return (
    workspaceSwitcherState.entries.find(
      (item) => item.workspaceId === workspaceSwitcherState.previousWorkspaceId,
    ) || null
  )
}

export function buildWorkspaceDefaultRouteTarget(
  workspace: Pick<DesktopWorkspace, 'workspaceId'> | string,
): RouteLocationRaw {
  const workspaceId =
    typeof workspace === 'string' ? workspace : String(workspace.workspaceId || '').trim()
  return `/desktop/workspaces/${workspaceId}`
}

export function buildWorkspaceChatRouteTarget(
  workspace: Pick<DesktopWorkspace, 'workspaceId'> | string,
): RouteLocationRaw {
  const workspaceId =
    typeof workspace === 'string' ? workspace : String(workspace.workspaceId || '').trim()
  return {
    path: `/desktop/workspaces/${workspaceId}`,
    query: { mode: 'chat' },
  }
}

export function buildWorkspaceCollaborateRouteTarget(
  workspace: Pick<DesktopWorkspace, 'workspaceId'> | string,
): RouteLocationRaw {
  const workspaceId =
    typeof workspace === 'string' ? workspace : String(workspace.workspaceId || '').trim()
  return {
    path: `/desktop/workspaces/${workspaceId}`,
    query: { mode: 'split' },
  }
}

export function buildWorkspaceSwitchRouteTarget(
  currentRoute: RouteLocationNormalizedLoaded | null,
  workspace: Pick<DesktopWorkspace, 'workspaceId' | 'workspaceType'>,
): RouteLocationRaw {
  const basePath = `/desktop/workspaces/${workspace.workspaceId}`
  const routeName = currentRoute?.name ? String(currentRoute.name) : ''

  if (routeName === 'DesktopWorkspaceCron') {
    return `${basePath}/cron`
  }

  if (routeName === 'DesktopWorkspaceSkills') {
    return `${basePath}/skills`
  }

  if (routeName === 'DesktopWorkspaceRuntime') {
    return `${basePath}/runtime`
  }

  if (routeName === 'DesktopWorkspaceFiles') {
    return `${basePath}/files`
  }

  if (routeName === 'DesktopWorkspace') {
    const routeMode = String(currentRoute?.query?.mode || '').trim()
    if (routeMode === 'split') {
      return buildWorkspaceCollaborateRouteTarget(workspace)
    }
    return buildWorkspaceChatRouteTarget(workspace)
  }

  return buildWorkspaceDefaultRouteTarget(workspace)
}

export function resetWorkspaceSwitcherForTests() {
  workspaceSwitcherState.entries = []
  workspaceSwitcherState.activeWorkspaceId = null
  workspaceSwitcherState.previousWorkspaceId = null
  workspaceSwitcherLoaded = true
}
