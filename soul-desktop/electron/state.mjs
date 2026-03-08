import { app, safeStorage } from 'electron'
import { randomUUID } from 'node:crypto'
import fs from 'node:fs/promises'
import path from 'node:path'

const TEXT_EXTENSIONS = new Set([
  '.txt', '.md', '.markdown', '.json', '.yaml', '.yml', '.csv', '.tsv',
  '.js', '.ts', '.tsx', '.jsx', '.py', '.java', '.go', '.rs', '.css',
  '.html', '.xml', '.ini', '.toml', '.sql', '.sh', '.bat',
])

function nowIso() {
  return new Date().toISOString()
}

function desktopPaths() {
  const root = path.join(app.getPath('userData'), 'soul-desktop')
  return {
    root,
    stateFile: path.join(root, 'desktop-state.json'),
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

function defaultState() {
  return {
    workspaces: [],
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
      modelProfiles: [],
    },
    meta: {
      lastOpenedWorkspaceId: null,
      updatedAt: nowIso(),
    },
  }
}

function asArray(value) {
  return Array.isArray(value) ? value : []
}

function mergeState(parsed) {
  const defaults = defaultState()
  return {
    ...defaults,
    ...parsed,
    workspaces: asArray(parsed.workspaces),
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
      modelProfiles: asArray(parsed.settings?.modelProfiles),
    },
    meta: {
      ...defaults.meta,
      ...(parsed.meta || {}),
    },
  }
}

export async function readState() {
  const paths = await ensureDesktopHome()
  try {
    const raw = await fs.readFile(paths.stateFile, 'utf-8')
    return mergeState(JSON.parse(raw))
  } catch {
    const initial = defaultState()
    await fs.writeFile(paths.stateFile, JSON.stringify(initial, null, 2), 'utf-8')
    return initial
  }
}

export async function writeState(nextState) {
  const paths = await ensureDesktopHome()
  const payload = mergeState({
    ...nextState,
    meta: {
      ...(nextState.meta || {}),
      updatedAt: nowIso(),
    },
  })
  await fs.writeFile(paths.stateFile, JSON.stringify(payload, null, 2), 'utf-8')
  return payload
}

async function mutateState(mutator) {
  const state = await readState()
  const result = await mutator(state)
  await writeState(state)
  return result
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
  await fs.writeFile(paths.secretsFile, payload)
  return nextSecrets
}

function withWorkspaceDefaults(input) {
  const timestamp = nowIso()
  return {
    workspaceId: input.workspaceId || randomUUID(),
    name: input.name,
    workspaceType: input.workspaceType,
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

async function ensureLocalWorkspaceSkeleton(workspace) {
  if (!workspace.localRootPath) return
  await fs.mkdir(workspace.localRootPath, { recursive: true })
  await fs.mkdir(path.join(workspace.localRootPath, workspace.materialRoot || 'materials'), {
    recursive: true,
  })
  await fs.mkdir(path.join(workspace.localRootPath, workspace.outputRoot || 'outputs'), {
    recursive: true,
  })
  if (workspace.workspaceType === 'local_shell') {
    await ensureLocalShellFiles(workspace)
  }
}

async function ensureLocalShellFiles(workspace) {
  if (!workspace.localRootPath) return
  const shellRoot = path.join(workspace.localRootPath, '.soul-shell')
  await fs.mkdir(shellRoot, { recursive: true })
  const profilePath = path.join(shellRoot, 'profile.json')
  const soulPath = path.join(shellRoot, 'SOUL.md')
  const memoryPath = path.join(shellRoot, 'MEMORY.md')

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
  return updateWorkspace(workspaceId, { lastOpenedAt: nowIso() })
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
    filter: (itemPath) => !itemPath.includes(`${path.sep}.trash`),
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
      Object.assign(existing, input, { updatedAt: nowIso(), lastOpenedAt: nowIso() })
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

export async function getSettings() {
  const state = await readState()
  return state.settings
}

export async function updateSettings(patch) {
  return mutateState((state) => {
    state.settings = {
      ...state.settings,
      ...patch,
      account: {
        ...(state.settings.account || {}),
        ...((patch && patch.account) || {}),
      },
      modelProfiles: Array.isArray(patch?.modelProfiles)
        ? patch.modelProfiles
        : state.settings.modelProfiles,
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

export async function getModelProfile(profileId) {
  const settings = await getSettings()
  return settings.modelProfiles.find((item) => item.profileId === profileId) || null
}

function withSessionDefaults(input) {
  const timestamp = nowIso()
  return {
    sessionId: input.sessionId || randomUUID(),
    workspaceId: input.workspaceId,
    backendSessionKey: input.backendSessionKey || null,
    title: input.title || '新会话',
    mode: input.mode || 'ask',
    modelProfileId: input.modelProfileId || null,
    contextRefs: Array.isArray(input.contextRefs) ? input.contextRefs : [],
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

function resolveWorkspacePath(workspace, relativePath = '') {
  ensureLocalWorkspace(workspace)
  const root = path.resolve(workspace.localRootPath)
  const target = path.resolve(root, relativePath || '.')
  if (!(target === root || target.startsWith(`${root}${path.sep}`))) {
    throw new Error('Path escapes workspace root')
  }
  return target
}

function fileKindForPath(filePath) {
  const ext = path.extname(filePath).toLowerCase()
  if (ext === '.md' || ext === '.markdown') return 'markdown'
  if (ext === '.json') return 'json'
  if (ext === '.csv' || ext === '.tsv') return 'csv'
  if (ext === '.pdf') return 'pdf'
  if (['.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg'].includes(ext)) return 'image'
  if (TEXT_EXTENSIONS.has(ext)) return 'text'
  return 'binary'
}

export async function listWorkspaceFiles(workspaceId, relativePath = '') {
  const workspace = await getWorkspace(workspaceId)
  const target = resolveWorkspacePath(workspace, relativePath)
  const entries = await fs.readdir(target, { withFileTypes: true })
  const sorted = [...entries].sort((a, b) => {
    if (a.isDirectory() && !b.isDirectory()) return -1
    if (!a.isDirectory() && b.isDirectory()) return 1
    return a.name.localeCompare(b.name)
  })
  return Promise.all(sorted.map(async (entry) => {
    const entryPath = path.join(target, entry.name)
    const stat = await fs.stat(entryPath)
    return {
      key: path.posix.join(relativePath.replace(/\\/g, '/'), entry.name).replace(/^\//, ''),
      name: entry.name,
      relativePath: path.posix.join(relativePath.replace(/\\/g, '/'), entry.name).replace(/^\//, ''),
      isDir: entry.isDirectory(),
      size: stat.size,
      updatedAt: stat.mtime.toISOString(),
      previewKind: entry.isDirectory() ? 'directory' : fileKindForPath(entry.name),
    }
  }))
}

export async function readWorkspaceFile(workspaceId, relativePath) {
  const workspace = await getWorkspace(workspaceId)
  const target = resolveWorkspacePath(workspace, relativePath)
  const stat = await fs.stat(target)
  const kind = fileKindForPath(target)
  if (kind === 'image' || kind === 'pdf') {
    const buffer = await fs.readFile(target)
    const mimeType = kind === 'pdf'
      ? 'application/pdf'
      : target.endsWith('.svg')
        ? 'image/svg+xml'
        : target.endsWith('.png')
          ? 'image/png'
          : 'image/jpeg'
    return {
      kind,
      size: stat.size,
      mimeType,
      dataUrl: `data:${mimeType};base64,${buffer.toString('base64')}`,
      absolutePath: target,
    }
  }
  if (kind === 'binary') {
    return {
      kind,
      size: stat.size,
      absolutePath: target,
    }
  }
  const content = await fs.readFile(target, 'utf-8')
  return {
    kind,
    size: stat.size,
    content,
    absolutePath: target,
  }
}

export async function writeWorkspaceFile(workspaceId, relativePath, content) {
  const workspace = await getWorkspace(workspaceId)
  const target = resolveWorkspacePath(workspace, relativePath)
  await fs.mkdir(path.dirname(target), { recursive: true })
  await fs.writeFile(target, content ?? '', 'utf-8')
  await touchWorkspace(workspaceId)
  return { ok: true }
}

export async function mkdirWorkspacePath(workspaceId, relativePath) {
  const workspace = await getWorkspace(workspaceId)
  const target = resolveWorkspacePath(workspace, relativePath)
  await fs.mkdir(target, { recursive: true })
  await touchWorkspace(workspaceId)
  return { ok: true }
}

export async function renameWorkspacePath(workspaceId, fromRelativePath, toRelativePath) {
  const workspace = await getWorkspace(workspaceId)
  const fromTarget = resolveWorkspacePath(workspace, fromRelativePath)
  const toTarget = resolveWorkspacePath(workspace, toRelativePath)
  await fs.mkdir(path.dirname(toTarget), { recursive: true })
  await fs.rename(fromTarget, toTarget)
  await touchWorkspace(workspaceId)
  return { ok: true }
}

export async function deleteWorkspacePath(workspaceId, relativePath) {
  const workspace = await getWorkspace(workspaceId)
  const target = resolveWorkspacePath(workspace, relativePath)
  const trashRoot = resolveWorkspacePath(workspace, '.trash')
  await fs.mkdir(trashRoot, { recursive: true })
  const trashName = `${path.basename(relativePath)}-${Date.now()}`
  const trashTarget = path.join(trashRoot, trashName)
  await fs.rename(target, trashTarget)
  await touchWorkspace(workspaceId)
  return { ok: true, trashedTo: trashTarget }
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
        modelProfileCount: Array.isArray(state.settings.modelProfiles)
          ? state.settings.modelProfiles.length
          : 0,
      },
    },
  }
  await fs.writeFile(filename, JSON.stringify(payload, null, 2), 'utf-8')
  return filename
}
