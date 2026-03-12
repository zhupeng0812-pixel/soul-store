import fs from 'node:fs/promises'
import path from 'node:path'
import {
  appendMessage,
  createSession,
  deleteWorkspace,
  getSecret,
  getSettings,
  readState,
  setSecret,
  updateSession,
<<<<<<< HEAD
  updateSettings,
  upsertActionRecord,
  upsertRemoteWorkspace,
  writeState,
} from './state.mjs'
import { normalizeRemoteRootEntry } from '../src/desktop/utils/remote-files.mjs'
import {
  describeRemoteWorkspaceSessionMismatch,
  findRemoteWorkspaceForSession,
  unwrapRemoteCollectionItems,
} from '../src/desktop/utils/remote-workspace.mjs'

const ACCESS_KEY = 'desktop_cloud_access_token'
const REFRESH_KEY = 'desktop_cloud_refresh_token'
const USER_KEY = 'desktop_cloud_user'
const streamControllers = new Map()
=======
  updateSettings,
  upsertActionRecord,
  upsertRemoteWorkspace,
  writeState,
} from './state.mjs'

const ACCESS_KEY = 'desktop_cloud_access_token'
const REFRESH_KEY = 'desktop_cloud_refresh_token'
const USER_KEY = 'desktop_cloud_user'
const streamControllers = new Map()
>>>>>>> main
let broadcastEvent = () => {}
const remoteChatStreamPerf = new Map()
const remoteChatStreamReconnectTimers = new Map()
const stoppedRemoteChatStreams = new Set()
const MAX_REMOTE_CHAT_STREAM_RETRIES = 5

function createRemoteChatPerfId() {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`
}

function logRemoteChatMainPerf(phase, payload = {}) {
  console.info('[remote-chat-main-perf]', {
    phase,
    ts: new Date().toISOString(),
    ...payload,
  })
}

function clearRemoteChatStreamReconnect(channelId) {
  const timer = remoteChatStreamReconnectTimers.get(channelId)
  if (timer) {
    clearTimeout(timer)
    remoteChatStreamReconnectTimers.delete(channelId)
  }
}

function scheduleRemoteChatStreamReconnect({
  channelId,
  instanceId,
  sessionKey,
  attempt,
  reason,
  detail = null,
}) {
  if (stoppedRemoteChatStreams.has(channelId) || attempt >= MAX_REMOTE_CHAT_STREAM_RETRIES) {
    return false
  }
  const nextAttempt = attempt + 1
  const delayMs = Math.min(1000 * Math.pow(2, attempt), 16000)
  clearRemoteChatStreamReconnect(channelId)
  logRemoteChatMainPerf('stream.reconnect.scheduled', {
    channelId,
    instanceId,
    sessionKey,
    attempt: nextAttempt,
    delayMs,
    reason,
    detail,
  })
  const timer = setTimeout(() => {
    remoteChatStreamReconnectTimers.delete(channelId)
    if (stoppedRemoteChatStreams.has(channelId)) {
      return
    }
    logRemoteChatMainPerf('stream.reconnect.start', {
      channelId,
      instanceId,
      sessionKey,
      attempt: nextAttempt,
      reason,
    })
    startRemoteChatStream(instanceId, sessionKey, channelId, nextAttempt).catch((error) => {
      logRemoteChatMainPerf('stream.reconnect.failed', {
        channelId,
        instanceId,
        sessionKey,
        attempt: nextAttempt,
        error: error instanceof Error ? error.message : String(error),
      })
    })
  }, delayMs)
  remoteChatStreamReconnectTimers.set(channelId, timer)
  return true
}

function hasProtocol(value) {
  return /^[a-z][a-z\d+\-.]*:\/\//i.test(String(value || '').trim())
}

function inferProtocol(serverUrl) {
  const host = String(serverUrl || '')
    .trim()
    .split('/')[0]
    .replace(/:\d+$/, '')
    .replace(/^\[|\]$/g, '')
    .toLowerCase()

  if (
    host === 'localhost' ||
    host === '127.0.0.1' ||
    host === '::1' ||
    host.endsWith('.local') ||
    /^10\./.test(host) ||
    /^192\.168\./.test(host) ||
    /^172\.(1[6-9]|2\d|3[0-1])\./.test(host)
  ) {
    return 'http'
  }

  return 'https'
}

<<<<<<< HEAD
function normalizeServerUrl(serverUrl) {
  const trimmed = String(serverUrl || '').trim()
  if (!trimmed) return ''

  const candidate = hasProtocol(trimmed) ? trimmed : `${inferProtocol(trimmed)}://${trimmed}`

  try {
    const url = new URL(candidate)
    url.hash = ''
    url.search = ''
    url.pathname = url.pathname.replace(/\/+$/, '')
    return `${url.origin}${url.pathname}`.replace(/\/$/, '')
  } catch {
    return candidate.replace(/\/$/, '')
  }
=======
function hasProtocol(value) {
  return /^[a-z][a-z\d+\-.]*:\/\//i.test(String(value || '').trim())
>>>>>>> main
}

function inferProtocol(serverUrl) {
  const host = String(serverUrl || '')
    .trim()
    .split('/')[0]
    .replace(/:\d+$/, '')
    .replace(/^\[|\]$/g, '')
    .toLowerCase()

  if (
    host === 'localhost' ||
    host === '127.0.0.1' ||
    host === '::1' ||
    host.endsWith('.local') ||
    /^10\./.test(host) ||
    /^192\.168\./.test(host) ||
    /^172\.(1[6-9]|2\d|3[0-1])\./.test(host)
  ) {
    return 'http'
  }

  return 'https'
}

function normalizeServerUrl(serverUrl) {
  const trimmed = String(serverUrl || '').trim()
  if (!trimmed) return ''

  const candidate = hasProtocol(trimmed) ? trimmed : `${inferProtocol(trimmed)}://${trimmed}`

  try {
    const url = new URL(candidate)
    url.hash = ''
    url.search = ''
    url.pathname = url.pathname.replace(/\/+$/, '')
    return `${url.origin}${url.pathname}`.replace(/\/$/, '')
  } catch {
    return candidate.replace(/\/$/, '')
  }
}

function buildUrl(serverUrl, pathname) {
  return `${normalizeServerUrl(serverUrl)}${pathname.startsWith('/') ? pathname : `/${pathname}`}`
}

function normalizeInstanceId(instanceId) {
  return String(instanceId || '')
    .trim()
    .replace(/^urn:uuid:/i, '')
    .replace(/^\$+/, '')
}

function requireInstanceId(instanceId) {
  const normalized = normalizeInstanceId(instanceId)
  if (!normalized) {
    throw new Error('远程实例标识无效')
  }
  return normalized
}

function mapHttpError(status, detail) {
  const formattedDetail = formatErrorDetail(detail)
  if (status === 401) return '登录已过期，请重新登录'
  if (status === 403) return '你没有权限访问该远程资源'
  if (status === 404) return '远程资源不存在或当前账号不可见'
  if (status === 503 && /soul-agent/i.test(formattedDetail)) {
    return '远程文件服务未就绪，请刷新远程或重新部署实例'
  }
  if (status === 503) return '远程实例离线或桥接未连接'
  return formattedDetail || `请求失败: HTTP ${status}`
}
<<<<<<< HEAD

function formatErrorDetail(detail) {
  if (detail == null) return ''
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => formatErrorDetail(item)).filter(Boolean).join('; ')
  }
  if (typeof detail === 'object') {
    if (typeof detail.detail === 'string') return detail.detail
    if (detail.detail != null) return formatErrorDetail(detail.detail)
    if (typeof detail.message === 'string') return detail.message
    try {
      return JSON.stringify(detail, null, 2)
    } catch {
      return String(detail)
    }
  }
  return String(detail)
}

async function getCloudAuthContext() {
  const settings = await getSettings()
  const serverUrl = normalizeServerUrl(settings.account?.serverUrl || '')
  const accessToken = await getSecret(ACCESS_KEY)
  const refreshToken = await getSecret(REFRESH_KEY)
  const userRaw = await getSecret(USER_KEY)
  return {
    serverUrl,
    accessToken,
    refreshToken,
    user: userRaw ? JSON.parse(userRaw) : null,
  }
}

async function persistCloudSession({ serverUrl, accessToken, refreshToken, user }) {
  await updateSettings({
    account: {
      serverUrl,
    },
  })
  await setSecret(ACCESS_KEY, accessToken || null)
  await setSecret(REFRESH_KEY, refreshToken || null)
  await setSecret(USER_KEY, user ? JSON.stringify(user) : null)
}

async function clearCloudSession() {
  await setSecret(ACCESS_KEY, null)
  await setSecret(REFRESH_KEY, null)
  await setSecret(USER_KEY, null)
}

async function refreshAccessToken(serverUrl, refreshToken) {
  const response = await fetch(buildUrl(serverUrl, '/api/v1/auth/refresh'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      refresh_token: refreshToken,
    }),
  })
  const data = await response.json()
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, data?.detail))
  }
  return data
}

async function authorizedFetch(pathname, options = {}, retry = true) {
  const auth = await getCloudAuthContext()
  if (!auth.serverUrl || !auth.accessToken) {
    throw new Error('请先在设置页登录云端账号')
  }
  const response = await fetch(buildUrl(auth.serverUrl, pathname), {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${auth.accessToken}`,
    },
  })

  if (response.status === 401 && retry && auth.refreshToken) {
    const nextTokens = await refreshAccessToken(auth.serverUrl, auth.refreshToken)
    await persistCloudSession({
      serverUrl: auth.serverUrl,
      accessToken: nextTokens.access_token,
      refreshToken: nextTokens.refresh_token,
      user: auth.user,
    })
    return authorizedFetch(pathname, options, false)
  }

  return response
}

async function readJsonResponse(response) {
  const text = await response.text()
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

async function fetchJson(pathname, options = {}) {
  const response = await authorizedFetch(pathname, options)
  const data = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(
      mapHttpError(
        response.status,
        data?.detail || data?.message || formatErrorDetail(data),
      ),
    )
  }
  return data
}

async function fetchPublicJson(serverUrl, pathname, options = {}) {
  const normalizedServerUrl = normalizeServerUrl(serverUrl)
  if (!normalizedServerUrl) {
    throw new Error('璇峰厛杈撳叆 SoulStore 鏈嶅姟鍦板潃')
  }
  const response = await fetch(buildUrl(normalizedServerUrl, pathname), options)
  const data = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(
      mapHttpError(
        response.status,
        data?.detail || data?.message || formatErrorDetail(data),
      ),
    )
  }
  return data
}

async function finalizeCloudLogin(serverUrl, tokenData) {
  await persistCloudSession({
    serverUrl,
    accessToken: tokenData.access_token,
    refreshToken: tokenData.refresh_token,
    user: null,
  })

  const me = await fetchJson('/api/v1/auth/me')
  await persistCloudSession({
    serverUrl,
    accessToken: tokenData.access_token,
    refreshToken: tokenData.refresh_token,
    user: me,
  })

  return {
    loggedIn: true,
    serverUrl,
    status: 'connected',
    user: me,
  }
}

function parseEntries(data, parentPath = '') {
  if (!data || typeof data !== 'object') return []
  if (Array.isArray(data.entries)) {
    return data.entries.map((entry) => ({
      name: entry.name ?? '',
      path: entry.path ?? `${parentPath}/${entry.name ?? ''}`.replace(/^\/+/, ''),
      isDir: entry.type === 'dir' || entry.is_dir === true,
      size: entry.size ?? 0,
    }))
  }
  if (Array.isArray(data.paths)) {
    return data.paths.map((entry) => normalizeRemoteRootEntry(entry))
  }
  if (Array.isArray(data)) {
    return data.map((entry) => ({
      name: entry.name ?? entry.path ?? '',
      path: entry.path ?? entry.name ?? '',
      isDir: Boolean(entry.is_dir || entry.isDir),
      size: entry.size ?? 0,
    }))
  }
  return []
}

function normalizeRemoteFileEntries(data, parentPath = '') {
  return parseEntries(data, parentPath).map((entry) => ({
    key: String(entry.path || entry.name || ''),
    name: String(entry.name || ''),
    relativePath: String(entry.path || entry.name || ''),
    isDir: Boolean(entry.isDir),
    size: Number(entry.size || 0),
    updatedAt: '',
    previewKind: entry.isDir ? 'directory' : guessPreviewKind(entry.name),
  }))
}

function guessPreviewKind(name) {
  const lower = String(name || '').toLowerCase()
  if (lower.endsWith('.md') || lower.endsWith('.markdown')) return 'markdown'
  if (lower.endsWith('.json')) return 'json'
  if (lower.endsWith('.csv') || lower.endsWith('.tsv')) return 'csv'
  if (lower.endsWith('.pdf')) return 'pdf'
  if (/\.(png|jpg|jpeg|webp|gif|svg)$/i.test(lower)) return 'image'
  if (/\.(txt|txet|js|ts|tsx|jsx|py|java|go|rs|css|html|xml|ini|toml|sql|sh|bat|yaml|yml)$/i.test(lower)) {
    return 'text'
  }
  return 'binary'
}

function inferBinaryPreviewMimeType(name, kind, contentType = '') {
  const normalizedContentType = String(contentType || '')
    .split(';')[0]
    .trim()
    .toLowerCase()
  if (kind === 'pdf') {
    if (normalizedContentType.includes('application/pdf')) return normalizedContentType
    return 'application/pdf'
  }
  if (normalizedContentType.startsWith('image/')) {
    return normalizedContentType
  }

  const lower = String(name || '').toLowerCase()
  if (lower.endsWith('.png')) return 'image/png'
  if (lower.endsWith('.jpg') || lower.endsWith('.jpeg')) return 'image/jpeg'
  if (lower.endsWith('.webp')) return 'image/webp'
  if (lower.endsWith('.gif')) return 'image/gif'
  if (lower.endsWith('.svg')) return 'image/svg+xml'
  return normalizedContentType || 'application/octet-stream'
}

function encodePath(targetPath) {
  return String(targetPath || '')
    .split('/')
    .filter(Boolean)
    .map((segment) => encodeURIComponent(segment))
    .join('/')
}

=======

function formatErrorDetail(detail) {
  if (detail == null) return ''
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => formatErrorDetail(item)).filter(Boolean).join('; ')
  }
  if (typeof detail === 'object') {
    if (typeof detail.detail === 'string') return detail.detail
    if (detail.detail != null) return formatErrorDetail(detail.detail)
    if (typeof detail.message === 'string') return detail.message
    try {
      return JSON.stringify(detail, null, 2)
    } catch {
      return String(detail)
    }
  }
  return String(detail)
}

async function getCloudAuthContext() {
  const settings = await getSettings()
  const serverUrl = normalizeServerUrl(settings.account?.serverUrl || '')
  const accessToken = await getSecret(ACCESS_KEY)
  const refreshToken = await getSecret(REFRESH_KEY)
  const userRaw = await getSecret(USER_KEY)
  return {
    serverUrl,
    accessToken,
    refreshToken,
    user: userRaw ? JSON.parse(userRaw) : null,
  }
}

async function persistCloudSession({ serverUrl, accessToken, refreshToken, user }) {
  await updateSettings({
    account: {
      serverUrl,
    },
  })
  await setSecret(ACCESS_KEY, accessToken || null)
  await setSecret(REFRESH_KEY, refreshToken || null)
  await setSecret(USER_KEY, user ? JSON.stringify(user) : null)
}

async function clearCloudSession() {
  await setSecret(ACCESS_KEY, null)
  await setSecret(REFRESH_KEY, null)
  await setSecret(USER_KEY, null)
}

async function refreshAccessToken(serverUrl, refreshToken) {
  const response = await fetch(buildUrl(serverUrl, '/api/v1/auth/refresh'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      refresh_token: refreshToken,
    }),
  })
  const data = await response.json()
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, data?.detail))
  }
  return data
}

async function authorizedFetch(pathname, options = {}, retry = true) {
  const auth = await getCloudAuthContext()
  if (!auth.serverUrl || !auth.accessToken) {
    throw new Error('请先在设置页登录云端账号')
  }
  const response = await fetch(buildUrl(auth.serverUrl, pathname), {
    ...options,
    headers: {
      ...(options.headers || {}),
      Authorization: `Bearer ${auth.accessToken}`,
    },
  })

  if (response.status === 401 && retry && auth.refreshToken) {
    const nextTokens = await refreshAccessToken(auth.serverUrl, auth.refreshToken)
    await persistCloudSession({
      serverUrl: auth.serverUrl,
      accessToken: nextTokens.access_token,
      refreshToken: nextTokens.refresh_token,
      user: auth.user,
    })
    return authorizedFetch(pathname, options, false)
  }

  return response
}

async function readJsonResponse(response) {
  const text = await response.text()
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

async function fetchJson(pathname, options = {}) {
  const response = await authorizedFetch(pathname, options)
  const data = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(
      mapHttpError(
        response.status,
        data?.detail || data?.message || formatErrorDetail(data),
      ),
    )
  }
  return data
}

function parseEntries(data, parentPath = '') {
  if (!data || typeof data !== 'object') return []
  if (Array.isArray(data.entries)) {
    return data.entries.map((entry) => ({
      name: entry.name ?? '',
      path: entry.path ?? `${parentPath}/${entry.name ?? ''}`.replace(/^\/+/, ''),
      isDir: entry.type === 'dir' || entry.is_dir === true,
      size: entry.size ?? 0,
    }))
  }
  if (Array.isArray(data.paths)) {
    return data.paths.map((entry) => {
      const value = typeof entry === 'string' ? entry : entry?.path || entry?.name || ''
      return {
        name: value.split('/').filter(Boolean).pop() || value,
        path: value,
        isDir: true,
        size: 0,
      }
    })
  }
  if (Array.isArray(data)) {
    return data.map((entry) => ({
      name: entry.name ?? entry.path ?? '',
      path: entry.path ?? entry.name ?? '',
      isDir: Boolean(entry.is_dir || entry.isDir),
      size: entry.size ?? 0,
    }))
  }
  return []
}

function normalizeRemoteFileEntries(data, parentPath = '') {
  return parseEntries(data, parentPath).map((entry) => ({
    key: String(entry.path || entry.name || ''),
    name: String(entry.name || ''),
    relativePath: String(entry.path || entry.name || ''),
    isDir: Boolean(entry.isDir),
    size: Number(entry.size || 0),
    updatedAt: '',
    previewKind: entry.isDir ? 'directory' : guessPreviewKind(entry.name),
  }))
}

function guessPreviewKind(name) {
  const lower = String(name || '').toLowerCase()
  if (lower.endsWith('.md') || lower.endsWith('.markdown')) return 'markdown'
  if (lower.endsWith('.json')) return 'json'
  if (lower.endsWith('.csv') || lower.endsWith('.tsv')) return 'csv'
  if (lower.endsWith('.pdf')) return 'pdf'
  if (/\.(png|jpg|jpeg|webp|gif|svg)$/i.test(lower)) return 'image'
  if (/\.(txt|js|ts|tsx|jsx|py|java|go|rs|css|html|xml|ini|toml|sql|sh|bat|yaml|yml)$/i.test(lower)) {
    return 'text'
  }
  return 'binary'
}

function encodePath(targetPath) {
  return String(targetPath || '')
    .split('/')
    .filter(Boolean)
    .map((segment) => encodeURIComponent(segment))
    .join('/')
}

>>>>>>> main
async function ensureWorkspaceForInstance(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const state = await readState()
  const cachedWorkspace = state.workspaces.find(
    (item) =>
      item.workspaceType === 'remote_shell' &&
      normalizeInstanceId(item.remoteInstanceId) === normalizedInstanceId,
  )
  if (cachedWorkspace) {
    return cachedWorkspace
  }
  const list = await listRemoteWorkspaces()
  const found = list.find(
    (item) => normalizeInstanceId(item.workspace.remoteInstanceId) === normalizedInstanceId,
  )
<<<<<<< HEAD
  if (!found) throw new Error('远程实例不存在或不可见')
  return found.workspace
}

async function ensureWorkspaceForCurrentCloudSession(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const auth = await getCloudAuthContext()
  const sessionScope = {
    serverOrigin: normalizeServerUrl(auth.serverUrl || ''),
    accountId: String(auth.user?.id || '').trim(),
  }
  const state = await readState()
  const cachedWorkspace = findRemoteWorkspaceForSession(
    state.workspaces,
    normalizedInstanceId,
    sessionScope,
  )
  if (cachedWorkspace) {
    return cachedWorkspace
  }

  const cachedCandidates = state.workspaces.filter(
    (item) =>
      item.workspaceType === 'remote_shell' &&
      normalizeInstanceId(item.remoteInstanceId) === normalizedInstanceId,
  )
  const list = await listRemoteWorkspaces()
  const found = list.find(
    (item) => normalizeInstanceId(item.workspace.remoteInstanceId) === normalizedInstanceId,
  )
  if (found) {
    return found.workspace
  }

  const mismatchedWorkspace =
    cachedCandidates.find((item) =>
      Boolean(describeRemoteWorkspaceSessionMismatch(item, sessionScope)),
    ) || null
  if (mismatchedWorkspace) {
    throw new Error(describeRemoteWorkspaceSessionMismatch(mismatchedWorkspace, sessionScope))
  }

  throw new Error('远程实例不存在或当前账号不可见')
}

async function syncRemoteSessionsToState(workspaceId, payloads) {
  const state = await readState()
  for (const payload of payloads) {
    const existing = state.sessions.find(
      (item) =>
        item.workspaceId === workspaceId &&
        item.backendSessionKey === payload.backendSessionKey,
    )
    if (existing) {
      Object.assign(existing, {
        title: payload.title,
        updatedAt: payload.updatedAt,
      })
    } else {
      state.sessions.unshift({
        sessionId: payload.sessionId,
        workspaceId,
        backendSessionKey: payload.backendSessionKey,
        title: payload.title,
        mode: 'ask',
        modelId: null,
        modelProfileId: null,
        contextRefs: [],
        createdAt: payload.createdAt,
        updatedAt: payload.updatedAt,
      })
    }
  }
  await writeState(state)
}

async function upsertRemoteMessages(sessionId, messages) {
  const state = await readState()
  for (const payload of messages) {
    const existing = state.messages.find((item) => item.messageId === payload.messageId)
    if (existing) {
      Object.assign(existing, payload)
    } else {
      state.messages.push(payload)
    }
  }
  await writeState(state)
}

export function setCloudEventBroadcaster(fn) {
  broadcastEvent = fn
}

export async function cloudLogin(payload) {
  const serverUrl = normalizeServerUrl(payload.serverUrl)
  const response = await fetch(buildUrl(serverUrl, '/api/v1/auth/login'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      username: payload.username,
      password: payload.password,
    }),
  })
  const data = await response.json()
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, data?.detail))
  }

  return finalizeCloudLogin(serverUrl, data)
}

export async function cloudLoginWithDingtalk(payload) {
  const serverUrl = normalizeServerUrl(payload.serverUrl)
  const response = await fetch(buildUrl(serverUrl, '/api/v1/auth/dingtalk'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      auth_code: payload.authCode,
      org_id: payload.orgId ?? null,
    }),
  })
  const data = await response.json()
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, data?.detail))
  }

  return finalizeCloudLogin(serverUrl, data)
}

export async function cloudLogout() {
  for (const controller of streamControllers.values()) {
    controller.abort()
  }
  streamControllers.clear()
  await clearCloudSession()
  return { ok: true }
}

=======
  if (!found) throw new Error('远程实例不存在或不可见')
  return found.workspace
}

async function syncRemoteSessionsToState(workspaceId, payloads) {
  const state = await readState()
  for (const payload of payloads) {
    const existing = state.sessions.find(
      (item) =>
        item.workspaceId === workspaceId &&
        item.backendSessionKey === payload.backendSessionKey,
    )
    if (existing) {
      Object.assign(existing, {
        title: payload.title,
        updatedAt: payload.updatedAt,
      })
    } else {
      state.sessions.unshift({
        sessionId: payload.sessionId,
        workspaceId,
        backendSessionKey: payload.backendSessionKey,
        title: payload.title,
        mode: 'ask',
        modelId: null,
        modelProfileId: null,
        contextRefs: [],
        createdAt: payload.createdAt,
        updatedAt: payload.updatedAt,
      })
    }
  }
  await writeState(state)
}

async function upsertRemoteMessages(sessionId, messages) {
  const state = await readState()
  for (const payload of messages) {
    const existing = state.messages.find((item) => item.messageId === payload.messageId)
    if (existing) {
      Object.assign(existing, payload)
    } else {
      state.messages.push(payload)
    }
  }
  await writeState(state)
}

export function setCloudEventBroadcaster(fn) {
  broadcastEvent = fn
}

export async function cloudLogin(payload) {
  const serverUrl = normalizeServerUrl(payload.serverUrl)
  const response = await fetch(buildUrl(serverUrl, '/api/v1/auth/login'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      username: payload.username,
      password: payload.password,
    }),
  })
  const data = await response.json()
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, data?.detail))
  }

  await persistCloudSession({
    serverUrl,
    accessToken: data.access_token,
    refreshToken: data.refresh_token,
    user: null,
  })

  const me = await fetchJson('/api/v1/auth/me')
  await persistCloudSession({
    serverUrl,
    accessToken: data.access_token,
    refreshToken: data.refresh_token,
    user: me,
  })

  return {
    loggedIn: true,
    serverUrl,
    status: 'connected',
    user: me,
  }
}

export async function cloudLogout() {
  for (const controller of streamControllers.values()) {
    controller.abort()
  }
  streamControllers.clear()
  await clearCloudSession()
  return { ok: true }
}

>>>>>>> main
export async function getCloudSession() {
  const auth = await getCloudAuthContext()
  return {
    loggedIn: Boolean(auth.accessToken && auth.serverUrl),
    serverUrl: auth.serverUrl,
    status: auth.accessToken ? 'connected' : 'disconnected',
    user: auth.user,
  }
}

<<<<<<< HEAD
export async function getDingtalkLoginOptions(serverUrl) {
  const data = await fetchPublicJson(serverUrl, '/api/v1/auth/dingtalk/login-options')
  return {
    organizations: Array.isArray(data?.organizations)
      ? data.organizations.map((item) => ({
          orgId: String(item.org_id || ''),
          orgName: String(item.org_name || item.org_id || ''),
        }))
      : [],
  }
}

export async function getDingtalkConfig(serverUrl, orgId = null) {
  const pathname = orgId
    ? `/api/v1/auth/dingtalk/config?org_id=${encodeURIComponent(String(orgId))}`
    : '/api/v1/auth/dingtalk/config'
  const data = await fetchPublicJson(serverUrl, pathname)
  return {
    enabled: Boolean(data?.enabled),
    orgId: data?.org_id || null,
    appKey: String(data?.app_key || ''),
    redirectUri: String(data?.redirect_uri || ''),
  }
}

function mapDingtalkDesktopLoginStart(data) {
  return {
    mode: 'desktop',
    loginId: data?.login_id ? String(data.login_id) : null,
    orgId: data?.org_id || null,
    appKey: String(data?.app_key || ''),
    redirectUri: String(data?.redirect_uri || ''),
    state: data?.state ? String(data.state) : null,
    pollToken: data?.poll_token ? String(data.poll_token) : null,
    redirect: String(data?.redirect || '/desktop/workspaces'),
    expiresAt: data?.expires_at ? String(data.expires_at) : null,
  }
}

function mapDingtalkDesktopLoginStatus(data) {
  return {
    loginId: String(data?.login_id || ''),
    orgId: data?.org_id || null,
    status: String(data?.status || 'pending'),
    redirect: String(data?.redirect || '/desktop/workspaces'),
    expiresAt: String(data?.expires_at || ''),
    authorizedAt: data?.authorized_at || null,
    exchangedAt: data?.exchanged_at || null,
    errorMessage: data?.error_message || null,
  }
}

export async function startDingtalkDesktopLogin(payload) {
  const serverUrl = normalizeServerUrl(payload?.serverUrl)
  const redirect = String(payload?.redirect || '/desktop/workspaces')
  const response = await fetch(buildUrl(serverUrl, '/api/v1/auth/dingtalk/desktop/start'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      org_id: payload?.orgId ?? null,
      redirect,
    }),
  })
  const data = await readJsonResponse(response)
  if (response.ok) {
    return mapDingtalkDesktopLoginStart(data)
  }

  if (response.status === 404 || response.status === 405) {
    const config = await getDingtalkConfig(serverUrl, payload?.orgId ?? null)
    return {
      mode: 'legacy',
      loginId: null,
      orgId: config.orgId || payload?.orgId || null,
      appKey: config.appKey,
      redirectUri: config.redirectUri,
      state: null,
      pollToken: null,
      redirect,
      expiresAt: null,
    }
  }

  throw new Error(
    mapHttpError(
      response.status,
      data?.detail || data?.message || formatErrorDetail(data),
    ),
  )
}

export async function getDingtalkDesktopLoginStatus(payload) {
  const serverUrl = normalizeServerUrl(payload?.serverUrl)
  const loginId = encodeURIComponent(String(payload?.loginId || ''))
  const pollToken = encodeURIComponent(String(payload?.pollToken || ''))
  const data = await fetchPublicJson(
    serverUrl,
    `/api/v1/auth/dingtalk/desktop/status?login_id=${loginId}&poll_token=${pollToken}`,
  )
  return mapDingtalkDesktopLoginStatus(data)
}

export async function exchangeDingtalkDesktopLogin(payload) {
  const serverUrl = normalizeServerUrl(payload?.serverUrl)
  const response = await fetch(buildUrl(serverUrl, '/api/v1/auth/dingtalk/desktop/exchange'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      login_id: payload?.loginId,
      poll_token: payload?.pollToken,
    }),
  })
  const data = await response.json()
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, data?.detail))
  }
  return finalizeCloudLogin(serverUrl, data)
}

=======
>>>>>>> main
function mapRemoteInstanceRequest(item) {
  return {
    id: item.id,
    orgId: item.org_id || null,
    requesterId: item.requester_id,
    reviewedBy: item.reviewed_by || null,
    instanceId: item.instance_id || null,
    targetEcsId: item.target_ecs_id || null,
    imageId: item.image_id || null,
    requestedModelIds: Array.isArray(item.requested_model_ids)
      ? item.requested_model_ids.map((value) => String(value))
      : [],
    defaultModelId: item.default_model_id || null,
    soulId: item.soul_id || null,
    name: item.name,
    reason: item.reason || null,
    modelProvider: item.model_provider || null,
    modelName: item.model_name || null,
    modelBaseUrl: item.model_base_url || null,
    status: item.status,
    approvalMode: item.approval_mode || 'auto_default',
    reviewNote: item.review_note || null,
    failureReason: item.failure_reason || null,
    reviewedAt: item.reviewed_at || null,
    fulfilledAt: item.fulfilled_at || null,
    createdAt: item.created_at,
    updatedAt: item.updated_at,
  }
}

function mapRemoteCatalogModel(item) {
  return {
    id: item.id,
    providerId: item.provider_id,
    providerName: item.provider?.name || null,
    providerDisplayName: item.provider?.display_name || null,
    modelId: item.model_id,
    displayName: item.display_name || item.model_id,
    description: item.description || null,
    fullName: item.full_name || item.model_id,
    enabled: Boolean(item.enabled),
  }
}

function mapRemoteSoulSummary(item) {
  return {
    id: item.id,
    name: item.name,
    version: Number(item.version || 1),
    createdAt: item.created_at,
    updatedAt: item.updated_at,
  }
}

function mapRemoteInstanceModelBinding(item) {
  return {
    id: item.id,
    modelId: item.model?.id || '',
    providerId: item.model?.provider_id || null,
    providerName: item.model?.provider?.name || null,
    providerDisplayName: item.model?.provider?.display_name || null,
    modelName: item.model?.model_id || '',
    displayName: item.model?.display_name || item.model?.model_id || 'Unknown model',
    fullName: item.model?.full_name || item.model?.model_id || '',
<<<<<<< HEAD
    inputModalities: Array.isArray(item.model?.input_modalities)
      ? item.model.input_modalities
      : ['text'],
=======
>>>>>>> main
    isDefault: Boolean(item.is_default),
    sortOrder: Number(item.sort_order || 0),
  }
}

async function resolveRemoteWorkspaceModelName(instanceId, fallbackModelName = null) {
  try {
    const bindings = await listRemoteInstanceModels(instanceId)
    return (
      bindings.find((item) => item.isDefault)?.fullName ||
      bindings[0]?.fullName ||
      fallbackModelName ||
      null
    )
  } catch {
    return fallbackModelName || null
  }
}

async function mapRemoteWorkspaceSummary(item, auth = null) {
  const nextAuth = auth || await getCloudAuthContext()
  const remoteInstanceId = requireInstanceId(item.id)
  const modelName = await resolveRemoteWorkspaceModelName(remoteInstanceId, item.model_name || null)
  const workspace = await upsertRemoteWorkspace({
    name: item.name,
    shellName: item.name,
    shellDescription: item.deploy_status || '',
    memoryPolicy: 'remote_managed',
    remoteInstanceId,
    remoteRootPath: '',
    serverOrigin: nextAuth.serverUrl,
    accountId: nextAuth.user?.id || '',
  })
  return {
    workspace,
    bridgeConnected: Boolean(item.bridge_connected),
    deployStatus: item.deploy_status || '',
    modelName,
    soulId: item.soul_id || null,
    ownerId: item.owner_id || null,
    orgId: item.org_id || null,
    updatedAt: item.updated_at || item.created_at,
  }
}

async function pruneMissingRemoteWorkspaces(summaries, auth) {
  const normalizedServerUrl = normalizeServerUrl(auth?.serverUrl || '')
  if (!normalizedServerUrl) return

  const keepIds = new Set(
    summaries
      .map((item) => normalizeInstanceId(item.workspace.remoteInstanceId))
      .filter(Boolean),
  )
  const state = await readState()
  const staleWorkspaceIds = state.workspaces
    .filter(
      (item) =>
        item.workspaceType === 'remote_shell' &&
        normalizeServerUrl(item.serverOrigin || '') === normalizedServerUrl &&
        (!auth?.user?.id || !item.accountId || item.accountId === auth.user.id) &&
        !keepIds.has(normalizeInstanceId(item.remoteInstanceId)),
    )
    .map((item) => item.workspaceId)

  for (const workspaceId of staleWorkspaceIds) {
    await deleteWorkspace(workspaceId)
  }
}

export async function requestRemoteInstance(payload) {
  const data = await fetchJson('/api/v1/openclaw-instance-requests', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      name: String(payload.name || '').trim(),
      reason: payload.reason ? String(payload.reason).trim() : undefined,
      soul_id: payload.soulId || undefined,
      models: Array.isArray(payload.models)
        ? payload.models
            .map((modelId) => String(modelId || '').trim())
            .filter(Boolean)
            .map((modelId) => ({ model_id: modelId }))
        : undefined,
      default_model_id: payload.defaultModelId || undefined,
    }),
  })
  return mapRemoteInstanceRequest(data)
}

export async function listRemoteModels() {
  const data = await fetchJson('/api/v1/models?enabled=true')
  return Array.isArray(data) ? data.map((item) => mapRemoteCatalogModel(item)) : []
}

export async function listRemoteSouls(limit = 200) {
  const data = await fetchJson(`/api/v1/souls?limit=${encodeURIComponent(String(limit || 200))}`)
  return Array.isArray(data) ? data.map((item) => mapRemoteSoulSummary(item)) : []
}

export async function listRemoteInstanceRequests(limit = 10) {
  const data = await fetchJson(
    `/api/v1/openclaw-instance-requests?limit=${encodeURIComponent(String(limit || 10))}`,
  )
  return data.map((item) => mapRemoteInstanceRequest(item))
}

export async function getRemoteInstanceRequest(requestId) {
  const normalizedRequestId = String(requestId || '').trim()
  if (!normalizedRequestId) {
    throw new Error('远程申请单标识无效')
  }
  const data = await fetchJson(`/api/v1/openclaw-instance-requests/${encodeURIComponent(normalizedRequestId)}`)
  return mapRemoteInstanceRequest(data)
}

export async function retryRemoteInstanceRequest(requestId) {
  const normalizedRequestId = String(requestId || '').trim()
  if (!normalizedRequestId) {
    throw new Error('远程申请单标识无效')
  }
  const data = await fetchJson(
    `/api/v1/openclaw-instance-requests/${encodeURIComponent(normalizedRequestId)}/retry`,
    {
      method: 'POST',
    },
  )
  return mapRemoteInstanceRequest(data)
}

export async function deleteRemoteInstanceRequest(requestId) {
  const normalizedRequestId = String(requestId || '').trim()
  if (!normalizedRequestId) {
    throw new Error('远程申请单标识无效')
  }
  await fetchJson(`/api/v1/openclaw-instance-requests/${encodeURIComponent(normalizedRequestId)}`, {
    method: 'DELETE',
  })
  return { ok: true }
}

export async function listRemoteWorkspaces() {
  const auth = await getCloudAuthContext()
  if (!auth.serverUrl) return []
<<<<<<< HEAD
  const items = unwrapRemoteCollectionItems(await fetchJson('/api/v1/shells/openclaw/list'))
=======
  const items = await fetchJson('/api/v1/shells/openclaw/list')
>>>>>>> main
  const summaries = await Promise.all(items.map((item) => mapRemoteWorkspaceSummary(item, auth)))
  await pruneMissingRemoteWorkspaces(summaries, auth)
  return summaries
}

export async function openRemoteWorkspace(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const summary = (await listRemoteWorkspaces()).find(
    (item) => normalizeInstanceId(item.workspace.remoteInstanceId) === normalizedInstanceId,
  )
  if (!summary) throw new Error('远程实例不存在或不可见')
  return summary.workspace
}

export async function updateRemoteWorkspace(instanceId, payload = {}) {
<<<<<<< HEAD
  const normalizedInstanceId = requireInstanceId(instanceId)
  const name = String(payload.name || '').trim()
  const modelIds = Array.isArray(payload.modelIds)
    ? payload.modelIds.map((item) => String(item || '').trim()).filter(Boolean)
    : []
  const defaultModelId = String(payload.defaultModelId || '').trim()

  if (!name) {
    throw new Error('请输入工作区名称')
  }
  if (!modelIds.length) {
    throw new Error('请至少选择一个模型')
  }
  if (!defaultModelId || !modelIds.includes(defaultModelId)) {
    throw new Error('请为远程实例选择一个默认模型')
  }

  await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      name,
      soul_id: payload.soulId ?? null,
    }),
  })

  await fetchJson(`/api/v1/models/instances/${normalizedInstanceId}/models`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      models: modelIds.map((modelId) => ({
        model_id: modelId,
        is_default: modelId === defaultModelId,
      })),
    }),
  })

  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/deploy`, {
    method: 'POST',
  })
  return mapRemoteWorkspaceSummary(data)
}

export async function restartRemoteWorkspace(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/restart`, {
    method: 'POST',
  })
  return mapRemoteWorkspaceSummary(data)
}

export async function deleteRemoteWorkspace(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const state = await readState()
  const workspaceIds = state.workspaces
    .filter(
      (item) =>
        item.workspaceType === 'remote_shell' &&
        normalizeInstanceId(item.remoteInstanceId) === normalizedInstanceId,
    )
    .map((item) => item.workspaceId)

  await fetchJson(`/api/v1/shells/${normalizedInstanceId}`, {
    method: 'DELETE',
  })

  for (const workspaceId of workspaceIds) {
    await deleteWorkspace(workspaceId)
  }

  return { ok: true }
}

export async function getRemoteLogSummary(instanceId) {
=======
>>>>>>> main
  const normalizedInstanceId = requireInstanceId(instanceId)
  const name = String(payload.name || '').trim()
  const modelIds = Array.isArray(payload.modelIds)
    ? payload.modelIds.map((item) => String(item || '').trim()).filter(Boolean)
    : []
  const defaultModelId = String(payload.defaultModelId || '').trim()

<<<<<<< HEAD
export async function listRemoteAppSkills(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/openclaw/${normalizedInstanceId}/app-skills`)
  return {
    root: typeof data?.root === 'string' ? data.root : '/app/skills',
    rootExists: Boolean(data?.root_exists),
    entries: Array.isArray(data?.entries)
      ? data.entries
          .map((item) => ({
            slug: String(item?.slug || '').trim(),
            path: String(item?.path || '').trim(),
            updatedAt: item?.updated_at ?? null,
          }))
          .filter((item) => item.slug && item.path)
      : [],
  }
}

function mapRemoteRuntimeSkillPlatformSkill(item) {
  if (!item) return null
  return {
    id: item.id,
    slug: item.slug,
    displayName: item.display_name,
    description: item.description || null,
    category: item.category,
    isBuiltin: Boolean(item.is_builtin),
    sourceType: item.source_type ?? null,
    visibility: item.visibility ?? null,
  }
}

function mapRemoteRuntimeSkillPlatformRelease(item) {
  if (!item) return null
  return {
    id: item.id,
    version: item.version,
    releaseStatus: item.release_status,
  }
}

function mapRemoteRuntimeSkillPlatformInstall(item) {
  if (!item) return null
  return {
    id: item.id,
    skillId: item.skill_id,
    releaseId: item.release_id ?? null,
    enabled: Boolean(item.enabled),
    config: item.config || {},
    installState: item.install_state,
    runtimeStatus: item.runtime_status ?? null,
    lastSyncedAt: item.last_synced_at ?? null,
    lastError: item.last_error ?? null,
    installedAt: item.installed_at,
    updatedAt: item.updated_at,
    skill: mapRemoteRuntimeSkillPlatformSkill(item.skill),
    release: mapRemoteRuntimeSkillPlatformRelease(item.release),
  }
}

function mapRemoteRuntimeSkillEntry(item) {
  return {
    slug: String(item?.slug || '').trim(),
    path: String(item?.path || '').trim(),
    updatedAt: item?.updated_at ?? null,
    enabled: Boolean(item?.enabled),
    config: item?.config || {},
    platformInstall: mapRemoteRuntimeSkillPlatformInstall(item?.platform_install),
  }
}

function mapRemoteRuntimeSkillMismatch(item) {
  return {
    slug: String(item?.slug || '').trim(),
    reason: String(item?.reason || '').trim(),
    enabled: Boolean(item?.enabled),
    config: item?.config || {},
    platformInstall: mapRemoteRuntimeSkillPlatformInstall(item?.platform_install),
  }
}

export async function listRemoteRuntimeSkills(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(`/api/v1/openclaw/${normalizedInstanceId}/runtime-skills`)
  const data = await readJsonResponse(response)
  if (!response.ok) {
    if (response.status === 404) {
      const auth = await getCloudAuthContext()
      const serverUrl = normalizeServerUrl(auth.serverUrl || '')
      throw new Error(
        `当前服务端未部署 runtime-skills 接口：${serverUrl || '未知服务地址'}。请先升级 soulstore-core 后端，再使用新的技能中心视图。`,
      )
    }
    throw new Error(
      mapHttpError(
        response.status,
        data?.detail || data?.message || formatErrorDetail(data),
      ),
    )
  }
  return {
    root: typeof data?.root === 'string' ? data.root : '/app/skills',
    rootExists: Boolean(data?.root_exists),
    currentAgentId: typeof data?.current_agent_id === 'string' && data.current_agent_id.trim()
      ? data.current_agent_id.trim()
      : 'main',
    configPath: typeof data?.config_path === 'string' ? data.config_path : null,
    configExists: Boolean(data?.config_exists),
    configLoaded: Boolean(data?.config_loaded),
    configError: typeof data?.config_error === 'string' ? data.config_error : null,
    entries: Array.isArray(data?.entries)
      ? data.entries
          .map((item) => mapRemoteRuntimeSkillEntry(item))
          .filter((item) => item.slug && item.path)
      : [],
    mismatches: Array.isArray(data?.mismatches)
      ? data.mismatches
          .map((item) => mapRemoteRuntimeSkillMismatch(item))
          .filter((item) => item.slug && item.platformInstall)
      : [],
  }
}

export async function listRemoteFiles(instanceId, relativePath = '') {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const encoded = encodePath(relativePath)
  const endpoint = encoded
    ? `/api/v1/openclaw/${normalizedInstanceId}/files/${encoded}`
    : `/api/v1/openclaw/${normalizedInstanceId}/files/`
  const data = await fetchJson(endpoint)
  return normalizeRemoteFileEntries(data, relativePath)
}

export async function readRemoteFile(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
  )
  if (!response.ok) {
    const detail = await readJsonResponse(response)
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  const contentType = response.headers.get('content-type') || 'text/plain'
  const previewKind = guessPreviewKind(relativePath)
  const resolvedBinaryKind = contentType.includes('application/pdf')
    ? 'pdf'
    : contentType.startsWith('image/') || previewKind === 'image'
      ? 'image'
      : previewKind === 'pdf'
        ? 'pdf'
        : null

  if (resolvedBinaryKind) {
    const buffer = Buffer.from(await response.arrayBuffer())
    return {
      kind: resolvedBinaryKind,
      size: buffer.length,
      mimeType: inferBinaryPreviewMimeType(relativePath, resolvedBinaryKind, contentType),
      dataUrl: `data:${inferBinaryPreviewMimeType(relativePath, resolvedBinaryKind, contentType)};base64,${buffer.toString('base64')}`,
    }
  }
  const text = await response.text()
  return {
    kind: previewKind,
    size: text.length,
    content: text,
  }
}

export async function writeRemoteFile(instanceId, relativePath, content) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'text/plain',
      },
      body: content,
    },
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  const workspace = await ensureWorkspaceForCurrentCloudSession(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_write_file',
    summary: '远程文件已写入',
    target: relativePath,
    status: 'completed',
=======
  if (!name) {
    throw new Error('请输入工作区名称')
  }
  if (!modelIds.length) {
    throw new Error('请至少选择一个模型')
  }
  if (!defaultModelId || !modelIds.includes(defaultModelId)) {
    throw new Error('请为远程实例选择一个默认模型')
  }

  await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      name,
      soul_id: payload.soulId ?? null,
    }),
>>>>>>> main
  })

  await fetchJson(`/api/v1/models/instances/${normalizedInstanceId}/models`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
<<<<<<< HEAD
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  return { ok: true }
}

export async function renameRemoteFile(instanceId, fromRelativePath, toRelativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(fromRelativePath)}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        new_path: toRelativePath,
      }),
    },
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  return { ok: true }
}

export async function deleteRemoteFile(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
    {
      method: 'DELETE',
    },
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  const workspace = await ensureWorkspaceForCurrentCloudSession(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_delete_file',
    summary: '远程文件已删除',
    target: relativePath,
    status: 'completed',
=======
    body: JSON.stringify({
      models: modelIds.map((modelId) => ({
        model_id: modelId,
        is_default: modelId === defaultModelId,
      })),
    }),
>>>>>>> main
  })

  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/deploy`, {
    method: 'POST',
  })
  return mapRemoteWorkspaceSummary(data)
}

export async function restartRemoteWorkspace(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/restart`, {
    method: 'POST',
  })
  return mapRemoteWorkspaceSummary(data)
}

export async function deleteRemoteWorkspace(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const state = await readState()
  const workspaceIds = state.workspaces
    .filter(
      (item) =>
        item.workspaceType === 'remote_shell' &&
        normalizeInstanceId(item.remoteInstanceId) === normalizedInstanceId,
    )
    .map((item) => item.workspaceId)

  await fetchJson(`/api/v1/shells/${normalizedInstanceId}`, {
    method: 'DELETE',
  })

  for (const workspaceId of workspaceIds) {
    await deleteWorkspace(workspaceId)
  }

  return { ok: true }
}

export async function getRemoteLogSummary(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const logs = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/logs`)
  return {
    instanceId: normalizedInstanceId,
    logs: logs.logs || '',
  }
}

export async function listRemoteFiles(instanceId, relativePath = '') {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const encoded = encodePath(relativePath)
  const endpoint = encoded
    ? `/api/v1/openclaw/${normalizedInstanceId}/files/${encoded}`
    : `/api/v1/openclaw/${normalizedInstanceId}/files/`
  const data = await fetchJson(endpoint)
  return normalizeRemoteFileEntries(data, relativePath)
}

export async function readRemoteFile(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
  )
  if (!response.ok) {
    const detail = await readJsonResponse(response)
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  const contentType = response.headers.get('content-type') || 'text/plain'
  if (contentType.includes('application/pdf')) {
    const buffer = Buffer.from(await response.arrayBuffer())
    return {
      kind: 'pdf',
      size: buffer.length,
      mimeType: contentType,
      dataUrl: `data:${contentType};base64,${buffer.toString('base64')}`,
    }
  }
  if (contentType.startsWith('image/')) {
    const buffer = Buffer.from(await response.arrayBuffer())
    return {
      kind: 'image',
      size: buffer.length,
      mimeType: contentType,
      dataUrl: `data:${contentType};base64,${buffer.toString('base64')}`,
    }
  }
  const text = await response.text()
  return {
    kind: guessPreviewKind(relativePath),
    size: text.length,
    content: text,
  }
}

export async function writeRemoteFile(instanceId, relativePath, content) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
    {
      method: 'PUT',
      headers: {
        'Content-Type': 'text/plain',
      },
      body: content,
    },
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  const workspace = await ensureWorkspaceForInstance(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_write_file',
    summary: '远程文件已写入',
    target: relativePath,
    status: 'completed',
  })
  return { ok: true }
}

export async function mkdirRemoteFile(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
    {
      method: 'POST',
    },
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  return { ok: true }
}

export async function renameRemoteFile(instanceId, fromRelativePath, toRelativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(fromRelativePath)}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        new_path: toRelativePath,
      }),
    },
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  return { ok: true }
}

export async function deleteRemoteFile(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
    {
      method: 'DELETE',
    },
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  const workspace = await ensureWorkspaceForInstance(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_delete_file',
    summary: '远程文件已删除',
    target: relativePath,
    status: 'completed',
  })
  return { ok: true }
}

export async function uploadRemoteFiles(instanceId, localPaths, targetDir = '') {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const uploaded = []
  for (const localPath of localPaths) {
    const filename = path.basename(localPath)
    const targetPath = [targetDir, filename].filter(Boolean).join('/').replace(/^\/+/, '')
    const buffer = await fs.readFile(localPath)
    const response = await authorizedFetch(
      `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(targetPath)}`,
      {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/octet-stream',
        },
        body: buffer,
      },
    )
    const detail = await readJsonResponse(response)
    if (!response.ok) {
      throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
    }
    uploaded.push(targetPath)
  }
  return { ok: true, uploaded }
}

export async function downloadRemoteFile(instanceId, relativePath, targetDir) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
  )
  if (!response.ok) {
    const detail = await readJsonResponse(response)
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  const buffer = Buffer.from(await response.arrayBuffer())
  const outputPath = path.join(targetDir, path.basename(relativePath))
  await fs.mkdir(targetDir, { recursive: true })
  await fs.writeFile(outputPath, buffer)
  return {
    ok: true,
    savedTo: outputPath,
  }
}

export async function listRemoteInstanceModels(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(
    `/api/v1/models/instances/${encodeURIComponent(normalizedInstanceId)}/models`,
  )
  return Array.isArray(data)
    ? data.map((item) => mapRemoteInstanceModelBinding(item))
    : []
}

export async function listRemoteInstanceModels(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(
    `/api/v1/models/instances/${encodeURIComponent(normalizedInstanceId)}/models`,
  )
  return Array.isArray(data)
    ? data.map((item) => mapRemoteInstanceModelBinding(item))
    : []
}

export async function listRemoteChatSessions(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const workspace = await ensureWorkspaceForCurrentCloudSession(normalizedInstanceId)
  const data = await fetchJson(
<<<<<<< HEAD
    `/api/v1/chat/sessions?instance_id=${encodeURIComponent(normalizedInstanceId)}`,
  )
  const payloads = data.map((item) => ({
    sessionId: `remote:${normalizedInstanceId}:${item.session_key}`,
    backendSessionKey: item.session_key,
    title: item.title || item.first_message || '远程会话',
    createdAt: item.last_message_at || new Date().toISOString(),
    updatedAt: item.last_message_at || new Date().toISOString(),
  }))
  await syncRemoteSessionsToState(workspace.workspaceId, payloads)
  return data.map((item) => ({
    sessionKey: item.session_key,
    title: item.title || null,
    messageCount: item.message_count || 0,
    lastMessageAt: item.last_message_at || null,
    firstMessage: item.first_message || null,
  }))
}

export async function listRemoteChatMessages(instanceId, sessionKey) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const perfId = createRemoteChatPerfId()
  const perfStartedAt = Date.now()
  logRemoteChatMainPerf('messages.sync.requested', {
    perfId,
    instanceId: normalizedInstanceId,
    sessionKey,
  })
  const workspace = await ensureWorkspaceForCurrentCloudSession(normalizedInstanceId)
  const state = await readState()
  const sessionRecord = state.sessions.find(
    (item) =>
      item.workspaceId === workspace.workspaceId &&
      item.backendSessionKey === sessionKey,
  )
  const session =
    sessionRecord ||
    (await createSession({
      workspaceId: workspace.workspaceId,
      backendSessionKey: sessionKey,
      title: '远程会话',
      mode: 'ask',
    }))

  const data = await fetchJson(
    `/api/v1/chat/messages?instance_id=${encodeURIComponent(normalizedInstanceId)}&session_key=${encodeURIComponent(sessionKey)}`,
  )
  const mapped = data.map((item) => ({
    messageId: item.id,
    sessionId: session.sessionId,
    runId: item.run_id || null,
    role: item.role === 'assistant' ? 'assistant' : item.role === 'system' ? 'system' : 'user',
    origin: 'remote',
    content: item.content || '',
    status: 'completed',
    attachments: Array.isArray(item.attachments)
      ? item.attachments.map((attachment) => ({
          type: attachment.type,
          name: attachment.name,
          path: attachment.path,
          size: attachment.size,
          mimeType: attachment.mime_type || null,
        }))
      : [],
    createdAt: item.created_at,
    updatedAt: item.created_at,
  }))
  await upsertRemoteMessages(session.sessionId, mapped)
  logRemoteChatMainPerf('messages.sync.completed', {
    perfId,
    instanceId: normalizedInstanceId,
    sessionKey,
    sessionId: session.sessionId,
    messageCount: mapped.length,
    durationMs: Date.now() - perfStartedAt,
  })
  return mapped
}

export async function sendRemoteChatMessage(payload) {
  const normalizedInstanceId = requireInstanceId(payload.instanceId)
  await ensureWorkspaceForCurrentCloudSession(normalizedInstanceId)
  const perfId = createRemoteChatPerfId()
  const perfStartedAt = Date.now()
  logRemoteChatMainPerf('send.invoke', {
    perfId,
    instanceId: normalizedInstanceId,
    sessionKey: payload.sessionKey || null,
    promptChars: typeof payload.message === 'string' ? payload.message.length : 0,
    attachmentCount: Array.isArray(payload.attachments) ? payload.attachments.length : 0,
    model: payload.model || null,
  })
  const response = await fetchJson('/api/v1/chat/send', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
=======
    `/api/v1/chat/sessions?instance_id=${encodeURIComponent(normalizedInstanceId)}`,
  )
  const payloads = data.map((item) => ({
    sessionId: `remote:${normalizedInstanceId}:${item.session_key}`,
    backendSessionKey: item.session_key,
    title: item.title || item.first_message || '远程会话',
    createdAt: item.last_message_at || new Date().toISOString(),
    updatedAt: item.last_message_at || new Date().toISOString(),
  }))
  await syncRemoteSessionsToState(workspace.workspaceId, payloads)
  return data.map((item) => ({
    sessionKey: item.session_key,
    title: item.title || null,
    messageCount: item.message_count || 0,
    lastMessageAt: item.last_message_at || null,
    firstMessage: item.first_message || null,
  }))
}

export async function listRemoteChatMessages(instanceId, sessionKey) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const workspace = await ensureWorkspaceForInstance(normalizedInstanceId)
  const state = await readState()
  const sessionRecord = state.sessions.find(
    (item) =>
      item.workspaceId === workspace.workspaceId &&
      item.backendSessionKey === sessionKey,
  )
  const session =
    sessionRecord ||
    (await createSession({
      workspaceId: workspace.workspaceId,
      backendSessionKey: sessionKey,
      title: '远程会话',
      mode: 'ask',
    }))

  const data = await fetchJson(
    `/api/v1/chat/messages?instance_id=${encodeURIComponent(normalizedInstanceId)}&session_key=${encodeURIComponent(sessionKey)}`,
  )
  const mapped = data.map((item) => ({
    messageId: item.id,
    sessionId: session.sessionId,
    runId: item.run_id || null,
    role: item.role === 'assistant' ? 'assistant' : item.role === 'system' ? 'system' : 'user',
    origin: 'remote',
    content: item.content || '',
    status: 'completed',
    attachments: Array.isArray(item.attachments)
      ? item.attachments.map((attachment) => ({
          type: attachment.type,
          name: attachment.name,
          path: attachment.path,
          size: attachment.size,
          mimeType: attachment.mime_type || null,
        }))
      : [],
    createdAt: item.created_at,
    updatedAt: item.created_at,
  }))
  await upsertRemoteMessages(session.sessionId, mapped)
  return mapped
}

export async function sendRemoteChatMessage(payload) {
  const normalizedInstanceId = requireInstanceId(payload.instanceId)
  const response = await fetchJson('/api/v1/chat/send', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
>>>>>>> main
    body: JSON.stringify({
      instance_id: normalizedInstanceId,
      session_key: payload.sessionKey,
      message: payload.message,
      model: payload.model || undefined,
      attachments: payload.attachments?.map((item) => ({
        type: item.type,
        path: item.path,
        name: item.name,
<<<<<<< HEAD
        size: item.size,
        mime_type: item.mimeType || null,
      })),
    }),
  })
  logRemoteChatMainPerf('send.completed', {
    perfId,
    instanceId: normalizedInstanceId,
    sessionKey: response.session_key,
    messageId: response.message_id,
    durationMs: Date.now() - perfStartedAt,
  })
  return {
    sessionKey: response.session_key,
    messageId: response.message_id,
  }
}

export async function renameRemoteChatSession(instanceId, sessionKey, title) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  await fetchJson(
    `/api/v1/chat/sessions/${encodeURIComponent(sessionKey)}?instance_id=${encodeURIComponent(normalizedInstanceId)}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ title }),
    },
  )
  return { ok: true }
}

export async function deleteRemoteChatSession(instanceId, sessionKey) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  await fetchJson(
    `/api/v1/chat/sessions/${encodeURIComponent(sessionKey)}?instance_id=${encodeURIComponent(normalizedInstanceId)}`,
    {
      method: 'DELETE',
    },
  )
  return { ok: true }
}

export async function startRemoteChatStream(instanceId, sessionKey, channelId, attempt = 0) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  await ensureWorkspaceForCurrentCloudSession(normalizedInstanceId)
  stoppedRemoteChatStreams.delete(channelId)
  clearRemoteChatStreamReconnect(channelId)
  const auth = await getCloudAuthContext()
  if (!auth.serverUrl || !auth.accessToken) {
    throw new Error('请先登录云端账号')
  }
  const url = buildUrl(
    auth.serverUrl,
    `/api/v1/chat/stream?instance_id=${encodeURIComponent(normalizedInstanceId)}&session_key=${encodeURIComponent(sessionKey)}`,
  )
  const controller = new AbortController()
  streamControllers.set(channelId, controller)
  const perf = {
    perfId: createRemoteChatPerfId(),
    instanceId: normalizedInstanceId,
    sessionKey,
    channelId,
    startedAt: Date.now(),
    connectedAt: null,
    firstTokenAt: null,
  }
  remoteChatStreamPerf.set(channelId, perf)
  logRemoteChatMainPerf('stream.start', {
    perfId: perf.perfId,
    instanceId: normalizedInstanceId,
    sessionKey,
    channelId,
    attempt,
  })

  ;(async () => {
    try {
      const response = await fetch(url, {
        signal: controller.signal,
        headers: {
          Authorization: `Bearer ${auth.accessToken}`,
        },
      })
      logRemoteChatMainPerf('stream.response', {
        perfId: perf.perfId,
        instanceId: normalizedInstanceId,
        sessionKey,
        channelId,
        attempt,
        httpStatus: response.status,
        durationMs: Date.now() - perf.startedAt,
      })
      if (!response.ok || !response.body) {
        const scheduled = scheduleRemoteChatStreamReconnect({
          channelId,
          instanceId: normalizedInstanceId,
          sessionKey,
          attempt,
          reason: 'http',
          detail: response.status,
        })
        if (scheduled) {
          return
        }
        logRemoteChatMainPerf('stream.error', {
          perfId: perf.perfId,
          instanceId: normalizedInstanceId,
          sessionKey,
          channelId,
          stage: 'http',
          httpStatus: response.status,
          durationMs: Date.now() - perf.startedAt,
        })
        broadcastEvent({
          channelId,
          instanceId: normalizedInstanceId,
          sessionKey,
          type: 'error',
          payload: {
            message: mapHttpError(response.status, ''),
          },
        })
        return
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let currentEvent = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() ?? ''
        for (const line of lines) {
          if (line.startsWith('event:')) {
            currentEvent = line.slice(6).trim()
            continue
          }
          if (line.startsWith('data:')) {
            const raw = line.slice(5).trim()
            let payload = {}
            try {
              payload = raw ? JSON.parse(raw) : {}
            } catch {
              payload = { text: raw }
            }
            if (currentEvent === 'connected') {
              if (perf.connectedAt == null) {
                perf.connectedAt = Date.now()
                logRemoteChatMainPerf('stream.connected', {
                  perfId: perf.perfId,
                  instanceId: normalizedInstanceId,
                  sessionKey,
                  channelId,
                  durationMs: perf.connectedAt - perf.startedAt,
                })
              }
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'connected',
                payload,
              })
            } else if (currentEvent === 'chat.token') {
              if (perf.firstTokenAt == null) {
                perf.firstTokenAt = Date.now()
                if (perf.connectedAt == null) {
                  perf.connectedAt = perf.firstTokenAt
                }
                logRemoteChatMainPerf('stream.first_token', {
                  perfId: perf.perfId,
                  instanceId: normalizedInstanceId,
                  sessionKey,
                  channelId,
                  durationMs: perf.firstTokenAt - perf.startedAt,
                  deltaChars: String(payload.delta || payload.content || payload.text || '').length,
                })
              }
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'token',
                payload,
              })
            } else if (currentEvent === 'chat.message') {
              logRemoteChatMainPerf('stream.message', {
                perfId: perf.perfId,
                instanceId: normalizedInstanceId,
                sessionKey,
                channelId,
                messageId: payload.id || null,
                durationMs: Date.now() - perf.startedAt,
                contentChars: String(payload.content || payload.text || '').length,
              })
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'message',
                payload,
              })
            } else if (currentEvent === 'chat.error') {
              logRemoteChatMainPerf('stream.error', {
                perfId: perf.perfId,
                instanceId: normalizedInstanceId,
                sessionKey,
                channelId,
                stage: 'sse',
                durationMs: Date.now() - perf.startedAt,
                error: payload.message || payload.detail || payload.text || null,
              })
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'error',
                payload,
              })
            }
            currentEvent = ''
          }
        }
      }
      if (!controller.signal.aborted) {
        const scheduled = scheduleRemoteChatStreamReconnect({
          channelId,
          instanceId: normalizedInstanceId,
          sessionKey,
          attempt: 0,
          reason: 'eof',
        })
        if (scheduled) {
          return
        }
        logRemoteChatMainPerf('stream.error', {
          perfId: perf.perfId,
          instanceId: normalizedInstanceId,
          sessionKey,
          channelId,
          stage: 'eof',
          durationMs: Date.now() - perf.startedAt,
        })
        broadcastEvent({
          channelId,
          instanceId: normalizedInstanceId,
          sessionKey,
          type: 'error',
          payload: {
            message: 'Remote chat stream closed',
          },
        })
      }
    } catch (error) {
      if (controller.signal.aborted) {
        logRemoteChatMainPerf('stream.aborted', {
          perfId: perf.perfId,
          instanceId: normalizedInstanceId,
          sessionKey,
          channelId,
          durationMs: Date.now() - perf.startedAt,
        })
        return
      }
      const scheduled = scheduleRemoteChatStreamReconnect({
        channelId,
        instanceId: normalizedInstanceId,
        sessionKey,
        attempt,
        reason: 'fetch',
        detail: error instanceof Error ? error.message : String(error),
      })
      if (scheduled) {
        return
      }
      logRemoteChatMainPerf('stream.error', {
        perfId: perf.perfId,
        instanceId: normalizedInstanceId,
        sessionKey,
        channelId,
        stage: 'fetch',
        durationMs: Date.now() - perf.startedAt,
        error: error instanceof Error ? error.message : String(error),
      })
      broadcastEvent({
        channelId,
        instanceId: normalizedInstanceId,
        sessionKey,
        type: 'error',
        payload: {
          message: error instanceof Error ? error.message : '远程流连接失败',
        },
      })
    } finally {
      logRemoteChatMainPerf('stream.closed', {
        perfId: perf.perfId,
        instanceId: normalizedInstanceId,
        sessionKey,
        channelId,
        durationMs: Date.now() - perf.startedAt,
        connected: perf.connectedAt != null,
        firstToken: perf.firstTokenAt != null,
      })
      streamControllers.delete(channelId)
      remoteChatStreamPerf.delete(channelId)
    }
  })()

  return { ok: true }
}

export async function stopRemoteChatStream(channelId) {
  const perf = remoteChatStreamPerf.get(channelId)
  stoppedRemoteChatStreams.add(channelId)
  clearRemoteChatStreamReconnect(channelId)
  const controller = streamControllers.get(channelId)
  if (controller) {
    logRemoteChatMainPerf('stream.stop.requested', {
      perfId: perf?.perfId || null,
      channelId,
      durationMs: perf ? Date.now() - perf.startedAt : null,
    })
    controller.abort()
    streamControllers.delete(channelId)
  }
  remoteChatStreamPerf.delete(channelId)
  return { ok: true }
}

function mapRemoteSkillCatalogItem(item) {
  return {
    id: item.id,
    slug: item.slug,
    displayName: item.display_name,
    description: item.description || null,
    version: item.version,
    category: item.category,
    tags: Array.isArray(item.tags) ? item.tags : [],
    status: item.status,
    isBuiltin: Boolean(item.is_builtin),
    installCount: Number(item.install_count || 0),
    createdAt: item.created_at || '',
    requiresBins: Array.isArray(item.requires_bins) ? item.requires_bins : [],
    requiresEnv: Array.isArray(item.requires_env) ? item.requires_env : [],
    sourceType: item.source_type || 'upload_bundle',
    visibility: item.visibility || 'private',
    latestReleaseId: item.latest_release_id ?? null,
    latestApprovedReleaseId: item.latest_approved_release_id ?? null,
    latestReleaseStatus: item.latest_release_status ?? null,
    latestApprovedVersion: item.latest_approved_version ?? null,
  }
}

function mapRemoteSkillReleaseSummary(item) {
  if (!item) return null
  return {
    id: item.id,
    version: item.version,
    releaseStatus: item.release_status,
  }
}

function mapRemoteInstanceSkill(item) {
  return {
    id: item.id,
    instanceId: item.instance_id,
    skillId: item.skill_id,
    releaseId: item.release_id ?? null,
    enabled: item.enabled,
    config: item.config || {},
    installState: item.install_state ?? undefined,
    runtimeStatus: item.runtime_status ?? null,
    lastSyncedAt: item.last_synced_at ?? null,
    lastError: item.last_error ?? null,
    installedAt: item.installed_at,
    updatedAt: item.updated_at ?? undefined,
    skill: item.skill ? mapRemoteSkillCatalogItem(item.skill) : undefined,
    release: mapRemoteSkillReleaseSummary(item.release),
  }
}

export async function listRemoteSkills(params = {}) {
  const query = new URLSearchParams()
  if (params.q) query.set('q', params.q)
  if (params.category) query.set('category', params.category)
  if (params.status) query.set('status', params.status)
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const data = unwrapRemoteCollectionItems(await fetchJson(`/api/v1/skills${suffix}`))
  return data.map((item) => mapRemoteSkillCatalogItem(item))
}

export async function listRemoteInstanceSkillCatalog(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = unwrapRemoteCollectionItems(
    await fetchJson(`/api/v1/instances/${normalizedInstanceId}/skills/catalog`),
  )
  return data.map((item) => ({
    skill: mapRemoteSkillCatalogItem(item.skill),
    latestApprovedRelease: mapRemoteSkillReleaseSummary(item.latest_approved_release),
    compatible: Boolean(item.compatible),
    missingBins: Array.isArray(item.missing_bins) ? item.missing_bins : [],
    missingEnv: Array.isArray(item.missing_env) ? item.missing_env : [],
    osMismatch: Boolean(item.os_mismatch),
  }))
}

export async function listRemoteInstanceSkills(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = unwrapRemoteCollectionItems(
    await fetchJson(`/api/v1/instances/${normalizedInstanceId}/skills`),
  )
  return data.map((item) => mapRemoteInstanceSkill(item))
}

export async function installRemoteSkill(instanceId, payload) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const installPayload =
    typeof payload === 'string'
      ? { skillId: payload }
      : payload && typeof payload === 'object'
        ? payload
        : {}
  const result = await fetchJson(`/api/v1/instances/${normalizedInstanceId}/skills`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      skill_id: installPayload.skillId,
      release_id: installPayload.releaseId,
      config: installPayload.config,
    }),
  })
  const workspace = await ensureWorkspaceForCurrentCloudSession(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_skill_install',
    summary: '已安装远程技能',
    target: installPayload.releaseId || installPayload.skillId || result.skill_id,
    status: 'completed',
  })
  return mapRemoteInstanceSkill(result)
}

export async function updateRemoteInstanceSkill(instanceId, skillId, payload) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const result = await fetchJson(`/api/v1/instances/${normalizedInstanceId}/skills/${skillId}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  })
  const workspace = await ensureWorkspaceForCurrentCloudSession(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_skill_update',
    summary: '已更新远程技能状态',
    target: skillId,
    status: 'completed',
  })
  return mapRemoteInstanceSkill(result)
}

export async function uninstallRemoteSkill(instanceId, skillId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  await fetchJson(`/api/v1/instances/${normalizedInstanceId}/skills/${skillId}`, {
    method: 'DELETE',
  })
  const workspace = await ensureWorkspaceForCurrentCloudSession(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_skill_uninstall',
    summary: '已卸载远程技能',
    target: skillId,
    status: 'completed',
  })
  return { ok: true }
}
=======
        size: item.size,
        mime_type: item.mimeType || null,
      })),
    }),
  })
  return {
    sessionKey: response.session_key,
    messageId: response.message_id,
  }
}

export async function renameRemoteChatSession(instanceId, sessionKey, title) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  await fetchJson(
    `/api/v1/chat/sessions/${encodeURIComponent(sessionKey)}?instance_id=${encodeURIComponent(normalizedInstanceId)}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ title }),
    },
  )
  return { ok: true }
}

export async function deleteRemoteChatSession(instanceId, sessionKey) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  await fetchJson(
    `/api/v1/chat/sessions/${encodeURIComponent(sessionKey)}?instance_id=${encodeURIComponent(normalizedInstanceId)}`,
    {
      method: 'DELETE',
    },
  )
  return { ok: true }
}

export async function startRemoteChatStream(instanceId, sessionKey, channelId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const auth = await getCloudAuthContext()
  if (!auth.serverUrl || !auth.accessToken) {
    throw new Error('请先登录云端账号')
  }
  const url = buildUrl(
    auth.serverUrl,
    `/api/v1/chat/stream?instance_id=${encodeURIComponent(normalizedInstanceId)}&session_key=${encodeURIComponent(sessionKey)}`,
  )
  const controller = new AbortController()
  streamControllers.set(channelId, controller)

  ;(async () => {
    try {
      const response = await fetch(url, {
        signal: controller.signal,
        headers: {
          Authorization: `Bearer ${auth.accessToken}`,
        },
      })
      if (!response.ok || !response.body) {
        broadcastEvent({
          channelId,
          instanceId: normalizedInstanceId,
          sessionKey,
          type: 'error',
          payload: {
            message: mapHttpError(response.status, ''),
          },
        })
        return
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let currentEvent = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() ?? ''
        for (const line of lines) {
          if (line.startsWith('event:')) {
            currentEvent = line.slice(6).trim()
            continue
          }
          if (line.startsWith('data:')) {
            const raw = line.slice(5).trim()
            let payload = {}
            try {
              payload = raw ? JSON.parse(raw) : {}
            } catch {
              payload = { text: raw }
            }
            if (currentEvent === 'connected') {
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'connected',
                payload,
              })
            } else if (currentEvent === 'chat.token') {
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'token',
                payload,
              })
            } else if (currentEvent === 'chat.message') {
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'message',
                payload,
              })
            } else if (currentEvent === 'chat.error') {
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'error',
                payload,
              })
            }
            currentEvent = ''
          }
        }
      }
    } catch (error) {
      if (controller.signal.aborted) return
      broadcastEvent({
        channelId,
        instanceId: normalizedInstanceId,
        sessionKey,
        type: 'error',
        payload: {
          message: error instanceof Error ? error.message : '远程流连接失败',
        },
      })
    } finally {
      streamControllers.delete(channelId)
    }
  })()

  return { ok: true }
}

export async function stopRemoteChatStream(channelId) {
  const controller = streamControllers.get(channelId)
  if (controller) {
    controller.abort()
    streamControllers.delete(channelId)
  }
  return { ok: true }
}

export async function listRemoteSkills(params = {}) {
  const query = new URLSearchParams()
  if (params.q) query.set('q', params.q)
  if (params.category) query.set('category', params.category)
  if (params.status) query.set('status', params.status)
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const data = await fetchJson(`/api/v1/skills${suffix}`)
  return data.map((item) => ({
    id: item.id,
    slug: item.slug,
    displayName: item.display_name,
    description: item.description || null,
    version: item.version,
    category: item.category,
    status: item.status,
    requiresBins: item.requires_bins || [],
    requiresEnv: item.requires_env || [],
  }))
}

export async function listRemoteInstanceSkills(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/instances/${normalizedInstanceId}/skills`)
  return data.map((item) => ({
    id: item.id,
    instanceId: item.instance_id,
    skillId: item.skill_id,
    enabled: item.enabled,
    config: item.config || {},
    installedAt: item.installed_at,
    skill: item.skill
      ? {
          id: item.skill.id,
          slug: item.skill.slug,
          displayName: item.skill.display_name,
          description: item.skill.description || null,
          version: item.skill.version,
          category: item.skill.category,
          status: item.skill.status,
          requiresBins: item.skill.requires_bins || [],
          requiresEnv: item.skill.requires_env || [],
        }
      : undefined,
  }))
}

export async function installRemoteSkill(instanceId, skillId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const result = await fetchJson(`/api/v1/instances/${normalizedInstanceId}/skills`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      skill_id: skillId,
    }),
  })
  const workspace = await ensureWorkspaceForInstance(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_skill_install',
    summary: '已安装远程技能',
    target: skillId,
    status: 'completed',
  })
  return {
    id: result.id,
    instanceId: result.instance_id,
    skillId: result.skill_id,
    enabled: result.enabled,
    config: result.config || {},
    installedAt: result.installed_at,
  }
}

export async function updateRemoteInstanceSkill(instanceId, skillId, payload) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const result = await fetchJson(`/api/v1/instances/${normalizedInstanceId}/skills/${skillId}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
  })
  const workspace = await ensureWorkspaceForInstance(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_skill_update',
    summary: '已更新远程技能状态',
    target: skillId,
    status: 'completed',
  })
  return {
    id: result.id,
    instanceId: result.instance_id,
    skillId: result.skill_id,
    enabled: result.enabled,
    config: result.config || {},
    installedAt: result.installed_at,
  }
}

export async function uninstallRemoteSkill(instanceId, skillId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  await fetchJson(`/api/v1/instances/${normalizedInstanceId}/skills/${skillId}`, {
    method: 'DELETE',
  })
  const workspace = await ensureWorkspaceForInstance(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_skill_uninstall',
    summary: '已卸载远程技能',
    target: skillId,
    status: 'completed',
  })
  return { ok: true }
}
>>>>>>> main
