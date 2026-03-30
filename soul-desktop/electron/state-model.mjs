import { randomUUID } from 'node:crypto'

import { DEFAULT_CLOUD_SERVER_URL } from '../src/shared/cloud-config.mjs'
import { normalizeRemoteCacheStatus } from '../src/desktop/utils/remote-chat-cache.mjs'
import { normalizeSkillHomeCatalogCacheEntry } from '../src/desktop/skills/skill-home-store.mjs'

function nowIso() {
  return new Date().toISOString()
}

function asArray(value) {
  return Array.isArray(value) ? value : []
}

function asOptionalNumber(value) {
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

function asOptionalBoolean(value) {
  if (value === true || value === false) {
    return value
  }
  return null
}

function normalizeServerOrigin(value) {
  return String(value || '').trim().replace(/\/+$/, '')
}

function normalizeThemeMode(value) {
  return value === 'light' || value === 'dark' || value === 'system' ? value : 'system'
}

function normalizeThemePreset(value) {
  return value === 'ciqtek' ? 'ciqtek' : 'default'
}

function migrateLegacyModelProfiles(profiles) {
  const providers = []
  const models = []
  for (const profile of asArray(profiles)) {
    const providerId = profile.providerId || `legacy-provider-${profile.profileId || randomUUID()}`
    const modelId = profile.modelId || profile.profileId || randomUUID()
    providers.push({
      providerId,
      name: profile.providerName || profile.name || 'legacy-provider',
      displayName: profile.providerDisplayName || profile.name || '历史模型配置',
      apiType: profile.providerType === 'ollama' ? 'ollama' : 'openai_compatible',
      baseUrl: profile.baseUrl || '',
      apiKeyRef: profile.apiKeyRef || '',
      enabled: profile.enabled !== false,
      config: profile.config || {},
    })
    models.push({
      modelId,
      providerId,
      name: profile.modelName || 'unknown-model',
      displayName: profile.name || profile.modelName || '历史模型',
      description: profile.description || '',
      supportsTools: profile.supportsTools !== false,
      temperature: profile.temperature ?? 0.2,
      maxTokens: profile.maxTokens ?? null,
      enabled: profile.enabled !== false,
      sortOrder: profile.sortOrder ?? 100,
      config: profile.config || {},
    })
  }
  return { providers, models }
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
    primary: Boolean(input.primary),
    lastOpenedAt: input.lastOpenedAt || timestamp,
    createdAt: input.createdAt || timestamp,
    updatedAt: timestamp,
  }
}

function normalizePrimaryWorkspaces(workspaces) {
  let primaryClaimed = false
  return workspaces.map((workspace) => {
    if (!workspace.primary) return workspace
    if (!primaryClaimed) {
      primaryClaimed = true
      return workspace
    }
    return {
      ...workspace,
      primary: false,
    }
  })
}

function normalizeWorkbenchMode(value) {
  const normalized = String(value || '').trim()
  return normalized === 'chat' || normalized === 'split' || normalized === 'file'
    ? normalized
    : null
}

function normalizeWorkspaceLayoutPreferences(input = {}, fallback = {}) {
  return {
    lastWorkbenchMode: normalizeWorkbenchMode(input.lastWorkbenchMode ?? fallback.lastWorkbenchMode),
    collaborateSidebarWidth: asOptionalNumber(
      input.collaborateSidebarWidth ?? fallback.collaborateSidebarWidth,
    ),
    fileSidebarWidth: asOptionalNumber(input.fileSidebarWidth ?? fallback.fileSidebarWidth),
    workbenchSplitRatio: asOptionalNumber(input.workbenchSplitRatio ?? fallback.workbenchSplitRatio),
  }
}

function resolveLegacyWorkspaceLayoutPreferences(workspaceStates, lastOpenedWorkspaceId) {
  const preferredState = lastOpenedWorkspaceId
    ? workspaceStates.find((item) => item.workspaceId === lastOpenedWorkspaceId) || null
    : null
  const fallbackState =
    preferredState ||
    [...workspaceStates]
      .filter((item) => item?.updatedAt)
      .sort((left, right) => String(right.updatedAt || '').localeCompare(String(left.updatedAt || '')))[0] ||
    null
  if (!fallbackState) {
    return normalizeWorkspaceLayoutPreferences()
  }
  return normalizeWorkspaceLayoutPreferences(fallbackState)
}

function normalizeWorkspaceViewState(input = {}) {
  return {
    workspaceId: input.workspaceId,
    selectedFile: input.selectedFile || null,
    expandedKeys: asArray(input.expandedKeys).map(String),
    openTabs: asArray(input.openTabs).map(String),
    activeTab: input.activeTab || null,
    lastSessionId: input.lastSessionId || null,
    chatComposerDraft: typeof input.chatComposerDraft === 'string' ? input.chatComposerDraft : null,
    lastWorkbenchMode: normalizeWorkbenchMode(input.lastWorkbenchMode),
    workspaceSidebarCollapsed: asOptionalBoolean(input.workspaceSidebarCollapsed),
    fileSidebarCollapsed: asOptionalBoolean(input.fileSidebarCollapsed),
    collaborateSidebarWidth: asOptionalNumber(input.collaborateSidebarWidth),
    fileSidebarWidth: asOptionalNumber(input.fileSidebarWidth),
    workbenchSplitRatio: asOptionalNumber(input.workbenchSplitRatio),
    preferredRemoteModel: input.preferredRemoteModel || null,
    filePreviewMode: input.filePreviewMode === 'browser' ? 'browser' : 'file',
    lastBrowserUrl: input.lastBrowserUrl || null,
    lastBrowserTitle: input.lastBrowserTitle || null,
    updatedAt: input.updatedAt || nowIso(),
  }
}

function normalizeSession(input = {}) {
  const timestamp = input.updatedAt || input.createdAt || nowIso()
  const modelId = input.modelId || input.modelProfileId || null
  return {
    sessionId: input.sessionId || randomUUID(),
    workspaceId: input.workspaceId,
    backendSessionKey: input.backendSessionKey || null,
    title: input.title || '新会话',
    mode: input.mode || 'ask',
    modelId,
    modelProfileId: modelId,
    contextRefs: asArray(input.contextRefs).map(String),
    remoteWorkspaceScopeKey: input.remoteWorkspaceScopeKey || null,
    remoteSummaryFingerprint: input.remoteSummaryFingerprint || null,
    lastRemoteSummarySyncedAt: input.lastRemoteSummarySyncedAt || null,
    lastRemoteMessagesSyncedAt: input.lastRemoteMessagesSyncedAt || null,
    remoteCacheStatus: normalizeRemoteCacheStatus(input.remoteCacheStatus),
    createdAt: input.createdAt || timestamp,
    updatedAt: timestamp,
  }
}

function normalizeRemoteDirectoryCatalogItem(input = {}) {
  return {
    key: input.key || input.relativePath || input.name || randomUUID(),
    name: input.name || '',
    relativePath: input.relativePath || '',
    isDir: Boolean(input.isDir),
    size: Number.isFinite(Number(input.size)) ? Number(input.size) : 0,
    updatedAt: input.updatedAt || '',
    previewKind: input.previewKind || 'text',
  }
}

function normalizeRemoteDirectoryCatalog(input = {}) {
  return {
    workspaceId: input.workspaceId || '',
    remoteInstanceId: input.remoteInstanceId || '',
    relativePath: input.relativePath || '',
    items: asArray(input.items).map((item) => normalizeRemoteDirectoryCatalogItem(item)),
    fingerprint: input.fingerprint || '',
    dirty: Boolean(input.dirty),
    lastRemoteSyncedAt: input.lastRemoteSyncedAt || null,
    lastAccessedAt: input.lastAccessedAt || null,
  }
}

function normalizeRemoteCache(input = {}) {
  return {
    workspaceCatalogs: asArray(input.workspaceCatalogs),
    sessionCatalogs: asArray(input.sessionCatalogs),
    directoryCatalogs: asArray(input.directoryCatalogs)
      .filter((item) => item && item.workspaceId && item.remoteInstanceId)
      .map((item) => normalizeRemoteDirectoryCatalog(item)),
    skillHomeCatalogs: asArray(input.skillHomeCatalogs)
      .filter((item) => item && item.serverOrigin)
      .map((item) => normalizeSkillHomeCatalogCacheEntry(item)),
  }
}

export function defaultState() {
  return {
    workspaces: [],
    workspaceStates: [],
    sessions: [],
    remoteCache: {
      workspaceCatalogs: [],
      sessionCatalogs: [],
      directoryCatalogs: [],
      skillHomeCatalogs: [],
    },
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
      themePreset: 'default',
      defaultWorkspaceType: 'local_temp',
      account: {
        serverUrl: DEFAULT_CLOUD_SERVER_URL,
      },
      workspace: {
        reopenLastWorkspaceOnLaunch: true,
        restoreTabsOnLaunch: true,
        confirmBeforeDiscardingChanges: true,
        lastWorkbenchMode: null,
        collaborateSidebarWidth: null,
        fileSidebarWidth: null,
        workbenchSplitRatio: null,
      },
      modelProviders: [],
      models: [],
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
  const legacyCatalog = migrateLegacyModelProfiles(parsed.settings?.modelProfiles)
  const rawWorkspaceStates = asArray(parsed.workspaceStates).filter((item) => item && item.workspaceId)
  const workspaceStates = rawWorkspaceStates.map((item) => normalizeWorkspaceViewState(item))
  const legacyWorkspaceLayout = resolveLegacyWorkspaceLayoutPreferences(
    rawWorkspaceStates,
    parsed.meta?.lastOpenedWorkspaceId || null,
  )
  return {
    ...defaults,
    ...parsed,
    workspaces: normalizePrimaryWorkspaces(
      asArray(parsed.workspaces).map((item) => normalizeWorkspace(item)),
    ),
    workspaceStates,
    sessions: asArray(parsed.sessions)
      .filter((item) => item && item.workspaceId)
      .map((item) => normalizeSession(item)),
    remoteCache: normalizeRemoteCache(parsed.remoteCache || defaults.remoteCache),
    messages: asArray(parsed.messages),
    runs: asArray(parsed.runs),
    runEvents: asArray(parsed.runEvents),
    artifacts: asArray(parsed.artifacts),
    actionRecords: asArray(parsed.actionRecords),
    settings: {
      ...defaults.settings,
      ...(parsed.settings || {}),
      theme: normalizeThemeMode(parsed.settings?.theme ?? defaults.settings.theme),
      themePreset: normalizeThemePreset(parsed.settings?.themePreset ?? defaults.settings.themePreset),
      account: {
        ...defaults.settings.account,
        ...((parsed.settings && parsed.settings.account) || {}),
      },
      workspace: {
        ...defaults.settings.workspace,
        ...((parsed.settings && parsed.settings.workspace) || {}),
        ...normalizeWorkspaceLayoutPreferences(parsed.settings?.workspace || {}, legacyWorkspaceLayout),
      },
      modelProviders: asArray(parsed.settings?.modelProviders).length
        ? asArray(parsed.settings?.modelProviders)
        : legacyCatalog.providers,
      models: asArray(parsed.settings?.models).length
        ? asArray(parsed.settings?.models)
        : legacyCatalog.models,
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

export function listRemoteWorkspaceIdsToClearOnServerChange(state, previousServerUrl, nextServerUrl) {
  const previous = normalizeServerOrigin(previousServerUrl)
  const next = normalizeServerOrigin(nextServerUrl)
  if (!previous || previous === next) {
    return []
  }
  return asArray(state?.workspaces)
    .filter(
      (item) =>
        item?.workspaceType === 'remote_shell' &&
        normalizeServerOrigin(item.serverOrigin) === previous,
    )
    .map((item) => item.workspaceId)
    .filter(Boolean)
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
