import { app, safeStorage } from 'electron'
import { randomUUID } from 'node:crypto'
import fs from 'node:fs/promises'
import path from 'node:path'
import {
  defaultState,
  getLaunchStateSnapshot,
  listRemoteWorkspaceIdsToClearOnServerChange,
  markLaunchExitedClean,
  markLaunchStarted,
  mergeState,
  removeWorkspaceViewState,
  updateWorkspaceViewStateInMemory,
  withWorkspaceDefaults,
} from './state-model.mjs'
import {
  deleteWorkspacePathOnDisk,
  listWorkspaceFilesOnDisk,
  mkdirWorkspacePathOnDisk,
  readWorkspaceFileFromDisk,
  renameWorkspacePathOnDisk,
  importLocalFileToWorkspace,
  writeWorkspaceFileToDisk,
} from './workspace-files.mjs'
import {
  buildRemoteDirectoryCatalogFingerprint,
  buildRemoteDirectoryScopeKey,
  normalizeRemoteDirectoryCatalogPath,
} from '../src/desktop/utils/remote-directory-cache.mjs'

function nowIso() {
  return new Date().toISOString()
}

function desktopPaths() {
  const root = path.join(app.getPath('userData'), 'soul-desktop')
  return {
    root,
    stateFile: path.join(root, 'desktop-state.json'),
    stateBackupFile: path.join(root, 'desktop-state.last-good.json'),
    secretsFile: path.join(root, 'desktop-secrets.bin'),
    diagnosticsDir: path.join(root, 'diagnostics'),
    handoffsDir: path.join(root, 'handoffs'),
  }
}

async function ensureDesktopHome() {
  const paths = desktopPaths()
  await fs.mkdir(paths.root, { recursive: true })
  await fs.mkdir(paths.diagnosticsDir, { recursive: true })
  await fs.mkdir(paths.handoffsDir, { recursive: true })
  return paths
}

let stateOperationQueue = Promise.resolve()
let workspaceFileEventBroadcaster = () => {}

function enqueueStateOperation(operation) {
  const task = stateOperationQueue.then(operation, operation)
  stateOperationQueue = task.catch(() => {})
  return task
}

function emitWorkspaceFileEvent(event) {
  workspaceFileEventBroadcaster(event)
}

export function setWorkspaceFileEventBroadcaster(fn) {
  workspaceFileEventBroadcaster = fn
}

async function writeTextAtomically(targetPath, content) {
  const tempPath = `${targetPath}.${process.pid}.${Date.now()}.tmp`
  await fs.writeFile(tempPath, content, 'utf-8')
  await fs.rename(tempPath, targetPath)
}

async function readStateFile(filePath) {
  const raw = await fs.readFile(filePath, 'utf-8')
  return {
    raw,
    state: mergeState(JSON.parse(raw)),
  }
}

async function captureCorruptedState(paths, raw) {
  if (!raw) return null
  const diagnosticPath = path.join(paths.diagnosticsDir, `desktop-state-corrupt-${Date.now()}.json`)
  await fs.writeFile(diagnosticPath, raw, 'utf-8')
  return diagnosticPath
}

async function writeStateUnlocked(nextState, ensuredPaths = null) {
  const paths = ensuredPaths || await ensureDesktopHome()
  const payload = mergeState({
    ...nextState,
    meta: {
      ...(nextState.meta || {}),
      updatedAt: nowIso(),
    },
  })
  const raw = JSON.stringify(payload, null, 2)
  await writeTextAtomically(paths.stateFile, raw)
  await writeTextAtomically(paths.stateBackupFile, raw)
  return payload
}

async function readStateUnlocked() {
  const paths = await ensureDesktopHome()
  try {
    return (await readStateFile(paths.stateFile)).state
  } catch (error) {
    if (error && error.code === 'ENOENT') {
      const initial = defaultState()
      await writeStateUnlocked(initial, paths)
      return initial
    }
    try {
      const recovered = (await readStateFile(paths.stateBackupFile)).state
      await writeStateUnlocked(recovered, paths)
      return recovered
    } catch {
      let corruptedRaw = null
      try {
        corruptedRaw = await fs.readFile(paths.stateFile, 'utf-8')
      } catch {
        corruptedRaw = null
      }
      const diagnosticPath = await captureCorruptedState(paths, corruptedRaw)
      console.error(
        '[desktop-state] failed to read state and no valid backup was found',
        diagnosticPath ? `corrupted snapshot saved to ${diagnosticPath}` : '',
        error,
      )
    }
    const initial = defaultState()
    await writeStateUnlocked(initial, paths)
    return initial
  }
}

export async function readState() {
  return enqueueStateOperation(() => readStateUnlocked())
}

export async function writeState(nextState) {
  return enqueueStateOperation(() => writeStateUnlocked(nextState))
}

async function mutateState(mutator) {
  return enqueueStateOperation(async () => {
    const state = await readStateUnlocked()
    const result = await mutator(state)
    await writeStateUnlocked(state)
    return result
  })
}

async function readSecrets() {
  const paths = await ensureDesktopHome()
  try {
    const payload = await fs.readFile(paths.secretsFile)
    const decrypted = safeStorage.isEncryptionAvailable()
      ? safeStorage.decryptString(payload)
      : payload.toString('utf-8')
    return JSON.parse(decrypted)
  } catch {
    return {}
  }
}

async function writeSecrets(nextSecrets) {
  const paths = await ensureDesktopHome()
  const raw = JSON.stringify(nextSecrets, null, 2)
  const payload = safeStorage.isEncryptionAvailable()
    ? safeStorage.encryptString(raw)
    : Buffer.from(raw, 'utf-8')
  const tempPath = `${paths.secretsFile}.${process.pid}.${Date.now()}.tmp`
  await fs.writeFile(tempPath, payload)
  await fs.rename(tempPath, paths.secretsFile)
  return nextSecrets
}

async function ensureLocalWorkspaceSkeleton(workspace) {
  if (!workspace.localRootPath) return
  await fs.mkdir(workspace.localRootPath, { recursive: true })
  await cleanupLegacyWorkspaceSkeleton(workspace)
  if (workspace.workspaceType === 'local_shell') {
    await ensureLocalShellFiles(workspace)
  }
}

async function cleanupLegacyWorkspaceSkeleton(workspace) {
  if (!workspace.localRootPath) return
  const legacyPaths = [workspace.materialRoot || 'materials', workspace.outputRoot || 'outputs']
  await Promise.all(legacyPaths.map(async (relativePath) => {
    const targetPath = path.join(workspace.localRootPath, relativePath)
    try {
      const stat = await fs.stat(targetPath)
      if (!stat.isDirectory()) return
      const entries = await fs.readdir(targetPath)
      if (entries.length === 0) {
        await fs.rm(targetPath, { recursive: true, force: true })
      }
    } catch {
      // Ignore missing legacy directories; Sprint A no longer auto-creates them.
    }
  }))
}

async function ensureLocalShellFiles(workspace) {
  if (!workspace.localRootPath) return
  const shellRoot = path.join(workspace.localRootPath, '.soul-shell')
  await fs.mkdir(shellRoot, { recursive: true })
  const profilePath = path.join(shellRoot, 'profile.json')
  const soulPath = path.join(shellRoot, 'SOUL.md')
  const memoryPath = path.join(shellRoot, 'MEMORY.md')
  const toolsPath = path.join(shellRoot, 'TOOLS.md')

  await fs.writeFile(
    profilePath,
    JSON.stringify(
      {
        shellName: workspace.shellName,
        description: workspace.shellDescription || '',
        memoryPolicy: workspace.memoryPolicy || 'local_persistent',
        updatedAt: nowIso(),
      },
      null,
      2,
    ),
    'utf-8',
  )

  try {
    await fs.access(soulPath)
  } catch {
    await fs.writeFile(
      soulPath,
      `# ${workspace.shellName || workspace.name}\n\n## 工作方式\n- 面向非技术同事，优先输出清晰步骤和可落地文件。\n- 对写文件、删除文件类动作必须先解释影响范围。\n`,
      'utf-8',
    )
  }

  try {
    await fs.access(memoryPath)
  } catch {
    await fs.writeFile(
      memoryPath,
      '# 长期记忆\n\n- 这里记录该工作区的长期偏好、固定背景和常用规范。\n',
      'utf-8',
    )
  }

  try {
    await fs.access(toolsPath)
  } catch {
    await fs.writeFile(
      toolsPath,
      '# 工具边界\n\n- 当前默认可用：工作区文件读取、文件写入提议、目录浏览。\n- 当前默认关闭：本地 MCP、任意系统命令、工作区外目录访问。\n',
      'utf-8',
    )
  }
}

export async function listWorkspaces() {
  const state = await readState()
  return [...state.workspaces].sort((a, b) => (b.lastOpenedAt || '').localeCompare(a.lastOpenedAt || ''))
}

export async function getWorkspace(workspaceId) {
  const state = await readState()
  return state.workspaces.find((item) => item.workspaceId === workspaceId) || null
}

export async function createWorkspace(input) {
  return mutateState(async (state) => {
    const workspace = withWorkspaceDefaults(input)
    await ensureLocalWorkspaceSkeleton(workspace)
    state.workspaces.unshift(workspace)
    state.meta.lastOpenedWorkspaceId = workspace.workspaceId
    return workspace
  })
}

export async function updateWorkspace(workspaceId, patch) {
  return mutateState(async (state) => {
    const target = state.workspaces.find((item) => item.workspaceId === workspaceId)
    if (!target) throw new Error('Workspace not found')
    if (patch?.primary === true) {
      for (const workspace of state.workspaces) {
        if (workspace.workspaceId !== workspaceId) {
          workspace.primary = false
        }
      }
    }
    Object.assign(target, patch, { updatedAt: nowIso() })
    await ensureLocalWorkspaceSkeleton(target)
    return target
  })
}

function deleteWorkspaceCascade(state, workspaceId) {
  const sessionIds = state.sessions
    .filter((item) => item.workspaceId === workspaceId)
    .map((item) => item.sessionId)
  const runIds = state.runs
    .filter((item) => item.workspaceId === workspaceId)
    .map((item) => item.runId)

  state.workspaces = state.workspaces.filter((item) => item.workspaceId !== workspaceId)
  state.sessions = state.sessions.filter((item) => item.workspaceId !== workspaceId)
  state.messages = state.messages.filter((item) => !sessionIds.includes(item.sessionId))
  state.runs = state.runs.filter((item) => item.workspaceId !== workspaceId)
  state.runEvents = state.runEvents.filter((item) => !runIds.includes(item.runId))
  state.artifacts = state.artifacts.filter((item) => item.workspaceId !== workspaceId)
  state.actionRecords = state.actionRecords.filter((item) => item.workspaceId !== workspaceId)
  state.remoteCache.directoryCatalogs = state.remoteCache.directoryCatalogs.filter(
    (item) => item.workspaceId !== workspaceId,
  )
  removeWorkspaceViewState(state, workspaceId)
}

export async function deleteWorkspace(workspaceId) {
  return mutateState(async (state) => {
    deleteWorkspaceCascade(state, workspaceId)
    if (state.meta.lastOpenedWorkspaceId === workspaceId) {
      state.meta.lastOpenedWorkspaceId = state.workspaces[0]?.workspaceId || null
    }
    return { ok: true }
  })
}

export async function touchWorkspace(workspaceId) {
  return mutateState((state) => {
    const target = state.workspaces.find((item) => item.workspaceId === workspaceId)
    if (!target) throw new Error('Workspace not found')
    target.lastOpenedAt = nowIso()
    target.updatedAt = nowIso()
    state.meta.lastOpenedWorkspaceId = workspaceId
    return target
  })
}

export async function listRecentWorkspaces(limit = 8) {
  const items = await listWorkspaces()
  return items.slice(0, limit)
}

export async function upgradeWorkspaceToLocalShell(workspaceId, payload) {
  return mutateState(async (state) => {
    const target = state.workspaces.find((item) => item.workspaceId === workspaceId)
    if (!target) throw new Error('Workspace not found')
    target.workspaceType = 'local_shell'
    target.shellBindingType = 'local'
    target.shellName = payload.shellName
    target.shellDescription = payload.shellDescription || ''
    target.memoryPolicy = payload.memoryPolicy || 'local_persistent'
    target.updatedAt = nowIso()
    await ensureLocalWorkspaceSkeleton(target)
    return target
  })
}

export async function cloneWorkspaceToLocalTemp(workspaceId, payload) {
  const source = await getWorkspace(workspaceId)
  if (!source?.localRootPath) {
    throw new Error('Only local workspaces can be cloned')
  }
  const targetRootPath = path.resolve(payload.targetRootPath)
  await fs.mkdir(targetRootPath, { recursive: true })
  await fs.cp(source.localRootPath, targetRootPath, {
    recursive: true,
    force: true,
    errorOnExist: false,
    filter: (itemPath) =>
      !itemPath.includes(`${path.sep}.trash`) &&
      !itemPath.includes(`${path.sep}.soul-shell`),
  })
  return createWorkspace({
    name: payload.name,
    workspaceType: 'local_temp',
    shellBindingType: 'none',
    localRootPath: targetRootPath,
    shellName: payload.shellName || null,
  })
}

export async function upsertRemoteWorkspace(input) {
  return mutateState(async (state) => {
    const existing = state.workspaces.find(
      (item) =>
        item.workspaceType === 'remote_shell' &&
        item.remoteInstanceId === input.remoteInstanceId &&
        item.serverOrigin === input.serverOrigin,
    )
    if (existing) {
      const { lastOpenedAt: _ignoredLastOpenedAt, ...safeInput } = input || {}
      Object.assign(existing, safeInput, { updatedAt: nowIso() })
      return existing
    }
    const workspace = withWorkspaceDefaults({
      ...input,
      workspaceType: 'remote_shell',
      shellBindingType: 'remote',
    })
    state.workspaces.unshift(workspace)
    return workspace
  })
}

export async function getWorkspaceViewState(workspaceId) {
  const state = await readState()
  return updateWorkspaceViewStateInMemory(state, workspaceId, {})
}

export async function updateWorkspaceViewState(workspaceId, patch) {
  return mutateState((state) => updateWorkspaceViewStateInMemory(state, workspaceId, patch))
}

export async function getLaunchState() {
  const state = await readState()
  return getLaunchStateSnapshot(state)
}

export async function markAppLaunch() {
  return mutateState((state) => markLaunchStarted(state))
}

export async function markAppExitClean() {
  return mutateState((state) => markLaunchExitedClean(state))
}

export async function getDesktopPathInfo() {
  const paths = await ensureDesktopHome()
  return {
    userData: app.getPath('userData'),
    desktopHome: paths.root,
    diagnosticsDir: paths.diagnosticsDir,
    handoffsDir: paths.handoffsDir,
    stateFile: paths.stateFile,
    stateBackupFile: paths.stateBackupFile,
    secretsFile: paths.secretsFile,
  }
}

export async function getSettings() {
  const state = await readState()
  return state.settings
}

export async function updateSettings(patch) {
  return mutateState((state) => {
    const previousServerUrl = state.settings.account?.serverUrl || ''
    const mergedWorkspaceSettings = {
      ...(state.settings.workspace || {}),
      ...((patch && patch.workspace) || {}),
    }
    state.settings = {
      ...state.settings,
      ...patch,
      account: {
        ...(state.settings.account || {}),
        ...((patch && patch.account) || {}),
      },
      workspace: {
        ...mergedWorkspaceSettings,
        lastWorkbenchMode:
          mergedWorkspaceSettings.lastWorkbenchMode === 'chat'
          || mergedWorkspaceSettings.lastWorkbenchMode === 'split'
          || mergedWorkspaceSettings.lastWorkbenchMode === 'file'
            ? mergedWorkspaceSettings.lastWorkbenchMode
            : null,
        collaborateSidebarWidth: Number.isFinite(Number(mergedWorkspaceSettings.collaborateSidebarWidth))
          ? Number(mergedWorkspaceSettings.collaborateSidebarWidth)
          : null,
        fileSidebarWidth: Number.isFinite(Number(mergedWorkspaceSettings.fileSidebarWidth))
          ? Number(mergedWorkspaceSettings.fileSidebarWidth)
          : null,
        workbenchSplitRatio: Number.isFinite(Number(mergedWorkspaceSettings.workbenchSplitRatio))
          ? Number(mergedWorkspaceSettings.workbenchSplitRatio)
          : null,
      },
      modelProviders: Array.isArray(patch?.modelProviders)
        ? patch.modelProviders
        : state.settings.modelProviders,
      models: Array.isArray(patch?.models)
        ? patch.models
        : state.settings.models,
    }
    const nextServerUrl = state.settings.account?.serverUrl || ''
    const staleRemoteWorkspaceIds = listRemoteWorkspaceIdsToClearOnServerChange(
      state,
      previousServerUrl,
      nextServerUrl,
    )
    for (const workspaceId of staleRemoteWorkspaceIds) {
      deleteWorkspaceCascade(state, workspaceId)
    }
    if (
      staleRemoteWorkspaceIds.length > 0 &&
      !state.workspaces.some((item) => item.workspaceId === state.meta.lastOpenedWorkspaceId)
    ) {
      state.meta.lastOpenedWorkspaceId = state.workspaces[0]?.workspaceId || null
    }
    return state.settings
  })
}

export async function getSecret(key) {
  const secrets = await readSecrets()
  return secrets[key] ?? null
}

export async function setSecret(key, value) {
  const secrets = await readSecrets()
  if (value == null || value === '') {
    delete secrets[key]
  } else {
    secrets[key] = value
  }
  await writeSecrets(secrets)
  return { ok: true }
}

export async function getModelProvider(providerId) {
  const settings = await getSettings()
  return settings.modelProviders.find((item) => item.providerId === providerId) || null
}

export async function getModelConfig(modelId) {
  const settings = await getSettings()
  return settings.models.find((item) => item.modelId === modelId) || null
}

export async function getResolvedModelConfig(modelId) {
  const settings = await getSettings()
  const model = settings.models.find((item) => item.modelId === modelId) || null
  if (!model) return null
  const provider = settings.modelProviders.find((item) => item.providerId === model.providerId) || null
  if (!provider) return null
  return {
    provider,
    model,
  }
}

function withSessionDefaults(input) {
  const timestamp = nowIso()
  const modelId = input.modelId || input.modelProfileId || null
  return {
    sessionId: input.sessionId || randomUUID(),
    workspaceId: input.workspaceId,
    backendSessionKey: input.backendSessionKey || null,
    title: input.title || '新会话',
    mode: input.mode || 'ask',
    modelId,
    modelProfileId: modelId,
    contextRefs: Array.isArray(input.contextRefs) ? input.contextRefs : [],
    remoteWorkspaceScopeKey: input.remoteWorkspaceScopeKey || null,
    remoteSummaryFingerprint: input.remoteSummaryFingerprint || null,
    lastRemoteSummarySyncedAt: input.lastRemoteSummarySyncedAt || null,
    lastRemoteMessagesSyncedAt: input.lastRemoteMessagesSyncedAt || null,
    remoteCacheStatus:
      input.remoteCacheStatus === 'fresh'
      || input.remoteCacheStatus === 'warm'
      || input.remoteCacheStatus === 'dirty'
      || input.remoteCacheStatus === 'error'
        ? input.remoteCacheStatus
        : 'warm',
    createdAt: input.createdAt || timestamp,
    updatedAt: timestamp,
  }
}

export async function listWorkspaceSessions(workspaceId) {
  const state = await readState()
  return state.sessions
    .filter((item) => item.workspaceId === workspaceId)
    .sort((a, b) => (b.updatedAt || '').localeCompare(a.updatedAt || ''))
}

export async function getSession(sessionId) {
  const state = await readState()
  return state.sessions.find((item) => item.sessionId === sessionId) || null
}

export async function createSession(input) {
  return mutateState((state) => {
    const session = withSessionDefaults(input)
    state.sessions.unshift(session)
    return session
  })
}

export async function updateSession(sessionId, patch) {
  return mutateState((state) => {
    const target = state.sessions.find((item) => item.sessionId === sessionId)
    if (!target) throw new Error('Session not found')
    Object.assign(target, patch, { updatedAt: nowIso() })
    return target
  })
}

export async function deleteSession(sessionId) {
  return mutateState((state) => {
    const runIds = state.runs.filter((item) => item.sessionId === sessionId).map((item) => item.runId)
    state.sessions = state.sessions.filter((item) => item.sessionId !== sessionId)
    state.messages = state.messages.filter((item) => item.sessionId !== sessionId)
    state.runs = state.runs.filter((item) => item.sessionId !== sessionId)
    state.runEvents = state.runEvents.filter((item) => !runIds.includes(item.runId))
    state.artifacts = state.artifacts.filter((item) => item.sessionId !== sessionId)
    state.actionRecords = state.actionRecords.filter((item) => item.sessionId !== sessionId)
    return { ok: true }
  })
}

function withMessageDefaults(input) {
  const timestamp = nowIso()
  return {
    messageId: input.messageId || randomUUID(),
    sessionId: input.sessionId,
    runId: input.runId || null,
    role: input.role || 'user',
    origin: input.origin || 'local',
    content: input.content || '',
    status: input.status || 'completed',
    attachments: Array.isArray(input.attachments) ? input.attachments : [],
    createdAt: input.createdAt || timestamp,
    updatedAt: timestamp,
  }
}

export async function listSessionMessages(sessionId) {
  const state = await readState()
  return state.messages
    .filter((item) => item.sessionId === sessionId)
    .sort((a, b) => (a.createdAt || '').localeCompare(b.createdAt || ''))
}

export async function appendMessage(input) {
  return mutateState((state) => {
    const message = withMessageDefaults(input)
    state.messages.push(message)
    return message
  })
}

export async function updateMessage(messageId, patch) {
  return mutateState((state) => {
    const target = state.messages.find((item) => item.messageId === messageId)
    if (!target) throw new Error('Message not found')
    Object.assign(target, patch, { updatedAt: nowIso() })
    return target
  })
}

function withRunDefaults(input) {
  const timestamp = nowIso()
  return {
    runId: input.runId || randomUUID(),
    sessionId: input.sessionId,
    workspaceId: input.workspaceId,
    origin: input.origin || 'local',
    mode: input.mode,
    state: input.state || 'created',
    lastEventId: input.lastEventId || null,
    resumeRef: input.resumeRef || null,
    latestSummary: input.latestSummary || '',
    createdAt: input.createdAt || timestamp,
    updatedAt: timestamp,
  }
}

export async function listSessionRuns(sessionId) {
  const state = await readState()
  return state.runs
    .filter((item) => item.sessionId === sessionId)
    .sort((a, b) => (b.createdAt || '').localeCompare(a.createdAt || ''))
}

export async function getRun(runId) {
  const state = await readState()
  return state.runs.find((item) => item.runId === runId) || null
}

export async function createRun(input) {
  return mutateState((state) => {
    const run = withRunDefaults(input)
    state.runs.unshift(run)
    return run
  })
}

export async function updateRun(runId, patch) {
  return mutateState((state) => {
    const target = state.runs.find((item) => item.runId === runId)
    if (!target) throw new Error('Run not found')
    Object.assign(target, patch, { updatedAt: nowIso() })
    return target
  })
}

function withRunEventDefaults(input) {
  return {
    eventId: input.eventId || randomUUID(),
    runId: input.runId,
    sessionId: input.sessionId,
    workspaceId: input.workspaceId,
    origin: input.origin || 'local',
    type: input.type,
    payload: input.payload || {},
    createdAt: input.createdAt || nowIso(),
  }
}

export async function listRunEvents(runId) {
  const state = await readState()
  return state.runEvents
    .filter((item) => item.runId === runId)
    .sort((a, b) => (a.createdAt || '').localeCompare(b.createdAt || ''))
}

export async function appendRunEvent(input) {
  return mutateState((state) => {
    const event = withRunEventDefaults(input)
    state.runEvents.push(event)
    const run = state.runs.find((item) => item.runId === event.runId)
    if (run) {
      run.lastEventId = event.eventId
      run.updatedAt = event.createdAt
    }
    return event
  })
}

function withArtifactDefaults(input) {
  return {
    artifactId: input.artifactId || randomUUID(),
    workspaceId: input.workspaceId,
    sessionId: input.sessionId || null,
    runId: input.runId || null,
    artifactType: input.artifactType || 'file',
    storageKind: input.storageKind || 'local',
    pathOrRef: input.pathOrRef,
    title: input.title || path.basename(input.pathOrRef || 'artifact'),
    createdAt: input.createdAt || nowIso(),
  }
}

export async function createArtifact(input) {
  return mutateState((state) => {
    const artifact = withArtifactDefaults(input)
    state.artifacts.unshift(artifact)
    return artifact
  })
}

export async function listSessionArtifacts(sessionId) {
  const state = await readState()
  return state.artifacts
    .filter((item) => item.sessionId === sessionId)
    .sort((a, b) => (b.createdAt || '').localeCompare(a.createdAt || ''))
}

export async function getArtifact(artifactId) {
  const state = await readState()
  return state.artifacts.find((item) => item.artifactId === artifactId) || null
}

function withActionDefaults(input) {
  const timestamp = nowIso()
  return {
    actionId: input.actionId || randomUUID(),
    workspaceId: input.workspaceId,
    sessionId: input.sessionId || null,
    runId: input.runId || null,
    scope: input.scope || 'local',
    actionType: input.actionType || 'unknown',
    summary: input.summary || '',
    target: input.target || '',
    status: input.status || 'pending',
    createdAt: input.createdAt || timestamp,
    updatedAt: timestamp,
  }
}

export async function upsertActionRecord(input) {
  return mutateState((state) => {
    const existing = state.actionRecords.find((item) => item.actionId === input.actionId)
    if (existing) {
      Object.assign(existing, input, { updatedAt: nowIso() })
      return existing
    }
    const record = withActionDefaults(input)
    state.actionRecords.unshift(record)
    return record
  })
}

export async function listWorkspaceActionRecords(workspaceId, limit = 20) {
  const state = await readState()
  return state.actionRecords
    .filter((item) => item.workspaceId === workspaceId)
    .sort((a, b) => (b.updatedAt || '').localeCompare(a.updatedAt || ''))
    .slice(0, limit)
}

function ensureLocalWorkspace(workspace) {
  if (!workspace || !workspace.localRootPath) {
    throw new Error('This workspace does not have a local root path')
  }
}

export async function listWorkspaceFiles(workspaceId, relativePath = '') {
  const [workspace, settings] = await Promise.all([
    getWorkspace(workspaceId),
    getSettings(),
  ])
  ensureLocalWorkspace(workspace)
  return listWorkspaceFilesOnDisk(workspace.localRootPath, relativePath, {
    showHiddenFiles: Boolean(settings.workspace?.showHiddenFiles),
  })
}

export async function readWorkspaceFile(workspaceId, relativePath) {
  const workspace = await getWorkspace(workspaceId)
  ensureLocalWorkspace(workspace)
  return readWorkspaceFileFromDisk(workspace.localRootPath, relativePath)
}

export async function writeWorkspaceFile(workspaceId, relativePath, content, options = {}) {
  const workspace = await getWorkspace(workspaceId)
  ensureLocalWorkspace(workspace)
  await writeWorkspaceFileToDisk(workspace.localRootPath, relativePath, content)
  await touchWorkspace(workspaceId)
  emitWorkspaceFileEvent({
    workspaceId,
    type: 'changed',
    payload: {
      action: 'write',
      relativePath,
      origin: options.origin || 'system',
    },
  })
  return { ok: true }
}

export async function getRemoteDirectoryCatalog(workspaceId, remoteInstanceId, relativePath = '') {
  const state = await readState()
  const normalizedPath = normalizeRemoteDirectoryCatalogPath(relativePath)
  return state.remoteCache.directoryCatalogs.find(
    (item) =>
      item.workspaceId === workspaceId &&
      item.remoteInstanceId === remoteInstanceId &&
      item.relativePath === normalizedPath,
  ) || null
}

export async function getSkillHomeCatalogCache(serverOrigin) {
  const state = await readState()
  const normalizedServerOrigin = String(serverOrigin || '').trim().replace(/\/+$/, '')
  return state.remoteCache.skillHomeCatalogs.find(
    (item) => item.serverOrigin === normalizedServerOrigin,
  ) || null
}

export async function upsertRemoteDirectoryCatalog(input) {
  return mutateState((state) => {
    const workspace = state.workspaces.find((item) => item.workspaceId === input.workspaceId) || null
    const normalizedPath = normalizeRemoteDirectoryCatalogPath(input.relativePath)
    const fingerprint = buildRemoteDirectoryCatalogFingerprint(input.items || [])
    const target = state.remoteCache.directoryCatalogs.find(
      (item) =>
        item.workspaceId === input.workspaceId &&
        item.remoteInstanceId === input.remoteInstanceId &&
        item.relativePath === normalizedPath,
    )
    const next = {
      workspaceId: input.workspaceId,
      remoteInstanceId: input.remoteInstanceId,
      relativePath: normalizedPath,
      items: Array.isArray(input.items) ? input.items : [],
      fingerprint,
      dirty: Boolean(input.dirty),
      lastRemoteSyncedAt: input.lastRemoteSyncedAt || nowIso(),
      lastAccessedAt: input.lastAccessedAt || nowIso(),
      directoryScopeKey: buildRemoteDirectoryScopeKey({
        ...(workspace || {}),
        workspaceId: input.workspaceId,
        remoteInstanceId: input.remoteInstanceId,
        relativePath: normalizedPath,
      }),
    }
    if (target) {
      Object.assign(target, next)
      return target
    }
    state.remoteCache.directoryCatalogs.push(next)
    return next
  })
}

export async function upsertSkillHomeCatalogCache(input) {
  return mutateState((state) => {
    const normalizedServerOrigin = String(input.serverOrigin || '').trim().replace(/\/+$/, '')
    const target = state.remoteCache.skillHomeCatalogs.find(
      (item) => item.serverOrigin === normalizedServerOrigin,
    )
    const next = {
      serverOrigin: normalizedServerOrigin,
      catalogVersion: Number(input.catalogVersion || 0),
      checkedAt: input.checkedAt || nowIso(),
      skills: Array.isArray(input.skills) ? input.skills : [],
    }
    if (target) {
      Object.assign(target, next)
      return target
    }
    state.remoteCache.skillHomeCatalogs.push(next)
    return next
  })
}

export async function importWorkspaceLocalFile(workspaceId, localPath, targetRelativePath) {
  const workspace = await getWorkspace(workspaceId)
  ensureLocalWorkspace(workspace)
  const result = await importLocalFileToWorkspace(workspace.localRootPath, localPath, targetRelativePath)
  await touchWorkspace(workspaceId)
  return {
    ok: true,
    relativePath: result.relativePath,
  }
}

export async function mkdirWorkspacePath(workspaceId, relativePath) {
  const workspace = await getWorkspace(workspaceId)
  ensureLocalWorkspace(workspace)
  await mkdirWorkspacePathOnDisk(workspace.localRootPath, relativePath)
  await touchWorkspace(workspaceId)
  return { ok: true }
}

export async function renameWorkspacePath(workspaceId, fromRelativePath, toRelativePath) {
  const workspace = await getWorkspace(workspaceId)
  ensureLocalWorkspace(workspace)
  await renameWorkspacePathOnDisk(workspace.localRootPath, fromRelativePath, toRelativePath)
  await touchWorkspace(workspaceId)
  return { ok: true }
}

export async function deleteWorkspacePath(workspaceId, relativePath) {
  const workspace = await getWorkspace(workspaceId)
  ensureLocalWorkspace(workspace)
  const result = await deleteWorkspacePathOnDisk(workspace.localRootPath, relativePath)
  await touchWorkspace(workspaceId)
  return result
}

export async function exportDiagnostics() {
  const state = await readState()
  const paths = await ensureDesktopHome()
  const filename = path.join(paths.diagnosticsDir, `diagnostics-${Date.now()}.json`)
  const payload = {
    createdAt: nowIso(),
    platform: process.platform,
    versions: {
      electron: process.versions.electron || '',
      chrome: process.versions.chrome || '',
      node: process.versions.node,
    },
    stateSummary: {
      workspaceCount: state.workspaces.length,
      sessionCount: state.sessions.length,
      runCount: state.runs.length,
      artifactCount: state.artifacts.length,
      actionRecordCount: state.actionRecords.length,
      workspaces: state.workspaces.map((item) => ({
        workspaceId: item.workspaceId,
        name: item.name,
        workspaceType: item.workspaceType,
        shellBindingType: item.shellBindingType,
        lastOpenedAt: item.lastOpenedAt,
      })),
      settings: {
        onboardingCompleted: state.settings.onboardingCompleted,
        uiScale: state.settings.uiScale,
        locale: state.settings.locale,
        theme: state.settings.theme,
        themePreset: state.settings.themePreset,
        modelProviderCount: Array.isArray(state.settings.modelProviders)
          ? state.settings.modelProviders.length
          : 0,
        modelCount: Array.isArray(state.settings.models)
          ? state.settings.models.length
          : 0,
      },
    },
  }
  await fs.writeFile(filename, JSON.stringify(payload, null, 2), 'utf-8')
  return filename
}
