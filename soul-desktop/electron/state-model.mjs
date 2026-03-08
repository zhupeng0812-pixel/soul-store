import { randomUUID } from 'node:crypto'

function nowIso() {
  return new Date().toISOString()
}

function asArray(value) {
  return Array.isArray(value) ? value : []
}

function normalizeWorkspace(input = {}) {
  const timestamp = input.updatedAt || input.createdAt || nowIso()
  return {
    workspaceId: input.workspaceId || randomUUID(),
    name: input.name || '未命名工作区',
    workspaceType: input.workspaceType || 'local_temp',
    shellBindingType:
      input.shellBindingType || (input.workspaceType === 'remote_shell' ? 'remote' : 'none'),
    shellName: input.shellName || null,
    shellDescription: input.shellDescription || '',
    memoryPolicy:
      input.memoryPolicy || (input.workspaceType === 'local_shell' ? 'local_persistent' : 'none'),
    localRootPath: input.localRootPath || null,
    remoteInstanceId: input.remoteInstanceId || null,
    remoteRootPath: input.remoteRootPath || '',
    serverOrigin: input.serverOrigin || '',
    accountId: input.accountId || '',
    materialRoot: input.materialRoot || 'materials',
    outputRoot: input.outputRoot || 'outputs',
    favorite: Boolean(input.favorite),
    lastOpenedAt: input.lastOpenedAt || timestamp,
    createdAt: input.createdAt || timestamp,
    updatedAt: timestamp,
  }
}

function normalizeWorkspaceViewState(input = {}) {
  return {
    workspaceId: input.workspaceId,
    selectedFile: input.selectedFile || null,
    expandedKeys: asArray(input.expandedKeys).map(String),
    openTabs: asArray(input.openTabs).map(String),
    activeTab: input.activeTab || null,
    lastSessionId: input.lastSessionId || null,
    updatedAt: input.updatedAt || nowIso(),
  }
}

export function defaultState() {
  return {
    workspaces: [],
    workspaceStates: [],
    sessions: [],
    messages: [],
    runs: [],
    runEvents: [],
    artifacts: [],
    actionRecords: [],
    settings: {
      onboardingCompleted: false,
      uiScale: 1,
      locale: 'zh-CN',
      theme: 'system',
      defaultWorkspaceType: 'local_temp',
      account: {
        serverUrl: '',
      },
      workspace: {
        reopenLastWorkspaceOnLaunch: true,
        restoreTabsOnLaunch: true,
        confirmBeforeDiscardingChanges: true,
      },
      modelProfiles: [],
    },
    meta: {
      lastOpenedWorkspaceId: null,
      previousExitWasClean: true,
      launchInProgress: false,
      lastLaunchAt: null,
      lastExitAt: null,
      updatedAt: nowIso(),
    },
  }
}

export function mergeState(parsed = {}) {
  const defaults = defaultState()
  return {
    ...defaults,
    ...parsed,
    workspaces: asArray(parsed.workspaces).map((item) => normalizeWorkspace(item)),
    workspaceStates: asArray(parsed.workspaceStates)
      .filter((item) => item && item.workspaceId)
      .map((item) => normalizeWorkspaceViewState(item)),
    sessions: asArray(parsed.sessions),
    messages: asArray(parsed.messages),
    runs: asArray(parsed.runs),
    runEvents: asArray(parsed.runEvents),
    artifacts: asArray(parsed.artifacts),
    actionRecords: asArray(parsed.actionRecords),
    settings: {
      ...defaults.settings,
      ...(parsed.settings || {}),
      account: {
        ...defaults.settings.account,
        ...((parsed.settings && parsed.settings.account) || {}),
      },
      workspace: {
        ...defaults.settings.workspace,
        ...((parsed.settings && parsed.settings.workspace) || {}),
      },
      modelProfiles: asArray(parsed.settings?.modelProfiles),
    },
    meta: {
      ...defaults.meta,
      ...(parsed.meta || {}),
    },
  }
}

export function withWorkspaceDefaults(input = {}) {
  return normalizeWorkspace({
    ...input,
    workspaceId: input.workspaceId || randomUUID(),
    createdAt: input.createdAt || nowIso(),
    updatedAt: nowIso(),
    lastOpenedAt: input.lastOpenedAt || nowIso(),
  })
}

export function ensureWorkspaceViewState(state, workspaceId) {
  const existing = state.workspaceStates.find((item) => item.workspaceId === workspaceId)
  if (existing) {
    return existing
  }
  const created = normalizeWorkspaceViewState({ workspaceId })
  state.workspaceStates.push(created)
  return created
}

export function updateWorkspaceViewStateInMemory(state, workspaceId, patch = {}) {
  const current = ensureWorkspaceViewState(state, workspaceId)
  const next = normalizeWorkspaceViewState({
    ...current,
    ...patch,
    workspaceId,
    updatedAt: nowIso(),
  })
  Object.assign(current, next)
  return current
}

export function removeWorkspaceViewState(state, workspaceId) {
  state.workspaceStates = state.workspaceStates.filter((item) => item.workspaceId !== workspaceId)
}

export function getLaunchStateSnapshot(state) {
  const workspaceState = state.meta.lastOpenedWorkspaceId
    ? state.workspaceStates.find((item) => item.workspaceId === state.meta.lastOpenedWorkspaceId) || null
    : null
  return {
    previousExitWasClean: Boolean(state.meta.previousExitWasClean),
    launchInProgress: Boolean(state.meta.launchInProgress),
    lastLaunchAt: state.meta.lastLaunchAt || null,
    lastExitAt: state.meta.lastExitAt || null,
    lastOpenedWorkspaceId: state.meta.lastOpenedWorkspaceId || null,
    lastOpenedFile: workspaceState?.selectedFile || null,
  }
}

export function markLaunchStarted(state) {
  state.meta.previousExitWasClean = !state.meta.launchInProgress
  state.meta.launchInProgress = true
  state.meta.lastLaunchAt = nowIso()
  return getLaunchStateSnapshot(state)
}

export function markLaunchExitedClean(state) {
  state.meta.launchInProgress = false
  state.meta.previousExitWasClean = true
  state.meta.lastExitAt = nowIso()
  return getLaunchStateSnapshot(state)
}
