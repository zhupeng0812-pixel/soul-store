import fs from 'node:fs/promises'
import { randomUUID } from 'node:crypto'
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
  updateSettings,
  upsertActionRecord,
  upsertRemoteDirectoryCatalog,
  upsertRemoteWorkspace,
  writeState,
} from './state.mjs'
import { createRetriableFileUploadBodyFactory } from './upload-stream.mjs'
import { normalizeRemoteRootEntry } from '../src/desktop/utils/remote-files.mjs'
import { normalizeRemoteChannelSettingsResponse } from '../src/desktop/utils/remote-channel.mjs'
import { normalizeRemoteOpenClawConfigResponse } from '../src/desktop/utils/remote-openclaw-config.mjs'
import {
  describeRemoteWorkspaceSessionMismatch,
  findRemoteWorkspaceForSession,
  unwrapRemoteCollectionItems,
  unwrapRemoteCollectionTotal,
} from '../src/desktop/utils/remote-workspace.mjs'
import { buildDingtalkAuthorizeUrl } from '../src/desktop/utils/dingtalk-auth.mjs'
import {
  buildRemoteSessionSummaryFingerprint,
  buildRemoteWorkspaceScopeKey,
  resolveRemoteSessionCacheStatus,
} from '../src/desktop/utils/remote-chat-cache.mjs'
import { mapDingtalkDocsHttpError } from '../src/desktop/utils/dingtalk-docs-errors.mjs'
import {
  formatCloudErrorDetail,
  mapCloudHttpError,
} from '../src/shared/cloud-http-errors.mjs'
import { guessPreviewKindFromPath } from '../shared/file-language.mjs'

const ACCESS_KEY = 'desktop_cloud_access_token'
const REFRESH_KEY = 'desktop_cloud_refresh_token'
const USER_KEY = 'desktop_cloud_user'
const streamControllers = new Map()
const remoteUploadEntries = new Map()
let broadcastEvent = () => {}
const remoteChatStreamPerf = new Map()
const remoteChatStreamReconnectTimers = new Map()
const stoppedRemoteChatStreams = new Set()
const MAX_REMOTE_CHAT_STREAM_RETRIES = 5
const DESKTOP_CHAT_BROWSER_OPEN_ENABLED = false
const AUDIO_EXTENSIONS = new Set(['.mp3', '.wav', '.m4a', '.aac', '.ogg', '.amr'])
const VIDEO_EXTENSIONS = new Set(['.mp4', '.webm', '.mov', '.mkv', '.avi', '.flv', '.wmv'])
const MEDIA_PREVIEW_LIMITS = {
  audio: 25 * 1024 * 1024,
  video: 80 * 1024 * 1024,
}

function logDingtalkDesktopMain(phase, payload = {}) {
  console.info('[desktop-dingtalk-main]', {
    phase,
    ts: new Date().toISOString(),
    ...payload,
  })
}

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

function buildRemoteUploadChannelId(uploadId) {
  return `upload:${String(uploadId || '').trim()}`
}

function normalizeUploadProgress(value) {
  const numeric = Number(value)
  if (!Number.isFinite(numeric)) return 0
  return Math.min(1, Math.max(0, numeric))
}

function broadcastRemoteUploadStatus(instanceId, uploadId, payload = {}) {
  if (!uploadId) return
  broadcastEvent({
    channelId: buildRemoteUploadChannelId(uploadId),
    instanceId: String(instanceId || ''),
    sessionKey: '',
    type: 'status',
    payload: {
      topic: 'upload',
      uploadId,
      ...payload,
    },
  })
}

function buildDefaultDesktopChatClientCapabilities(overrides = null) {
  const nextClient = String(overrides?.client || 'soul-desktop').trim() || 'soul-desktop'
  const rawVirtualSkills = Array.isArray(overrides?.virtualSkills) ? overrides.virtualSkills : []
  const normalizedVirtualSkills = rawVirtualSkills.map((item) => String(item || '').trim()).filter(Boolean)
  const virtualSkills = DESKTOP_CHAT_BROWSER_OPEN_ENABLED
    ? Array.from(new Set([...normalizedVirtualSkills, 'desktop_browser_open'].filter(Boolean)))
    : Array.from(new Set(normalizedVirtualSkills))
  const rawBrowserOpen = overrides?.browser?.open || {}
  return {
    client: nextClient,
    virtual_skills: virtualSkills,
    browser: {
      open: {
        enabled: DESKTOP_CHAT_BROWSER_OPEN_ENABLED && rawBrowserOpen.enabled !== false,
        mode: rawBrowserOpen.mode === 'confirm' ? 'confirm' : 'confirm',
        type: 'browser.open',
      },
    },
  }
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
  return mapCloudHttpError(status, detail)
}

function formatErrorDetail(detail) {
  return formatCloudErrorDetail(detail)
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
  const { bodyFactory, ...fetchOptions } = options || {}
  let bodyCleanup = null
  try {
    const builtBody = typeof bodyFactory === 'function'
      ? await bodyFactory()
      : fetchOptions.body
    let requestBody = builtBody
    if (
      builtBody
      && typeof builtBody === 'object'
      && !Array.isArray(builtBody)
      && Object.prototype.hasOwnProperty.call(builtBody, 'body')
    ) {
      requestBody = builtBody.body
      bodyCleanup = typeof builtBody.cleanup === 'function' ? builtBody.cleanup : null
    }

    const response = await fetch(buildUrl(auth.serverUrl, pathname), {
      ...fetchOptions,
      body: requestBody,
      headers: {
        ...(fetchOptions.headers || {}),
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
  } finally {
    bodyCleanup?.()
  }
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

async function fetchDingtalkDocsJson(pathname, options = {}) {
  const response = await authorizedFetch(pathname, options)
  const data = await readJsonResponse(response)
  if (!response.ok) {
    const detail = data?.detail || data?.message || formatErrorDetail(data)
    const mapped =
      response.status === 404 || response.status === 409
        ? mapDingtalkDocsHttpError(response.status, detail) || mapHttpError(response.status, detail)
        : mapHttpError(response.status, detail)
    throw new Error(mapped)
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
    previewKind: entry.isDir ? 'directory' : guessPreviewKindFromPath(entry.name),
  }))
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
  if (kind === 'image' && normalizedContentType.startsWith('image/')) {
    return normalizedContentType
  }
  if (kind === 'audio' && normalizedContentType.startsWith('audio/')) {
    return normalizedContentType
  }
  if (kind === 'video' && normalizedContentType.startsWith('video/')) {
    return normalizedContentType
  }

  const lower = String(name || '').toLowerCase()
  if (lower.endsWith('.mp3')) return 'audio/mpeg'
  if (lower.endsWith('.wav')) return 'audio/wav'
  if (lower.endsWith('.m4a')) return 'audio/mp4'
  if (lower.endsWith('.aac')) return 'audio/aac'
  if (lower.endsWith('.ogg')) return 'audio/ogg'
  if (lower.endsWith('.amr')) return 'audio/amr'
  if (lower.endsWith('.mp4')) return 'video/mp4'
  if (lower.endsWith('.webm')) return 'video/webm'
  if (lower.endsWith('.mov')) return 'video/quicktime'
  if (lower.endsWith('.mkv')) return 'video/x-matroska'
  if (lower.endsWith('.avi')) return 'video/x-msvideo'
  if (lower.endsWith('.flv')) return 'video/x-flv'
  if (lower.endsWith('.wmv')) return 'video/x-ms-wmv'
  if (lower.endsWith('.png')) return 'image/png'
  if (lower.endsWith('.jpg') || lower.endsWith('.jpeg')) return 'image/jpeg'
  if (lower.endsWith('.webp')) return 'image/webp'
  if (lower.endsWith('.gif')) return 'image/gif'
  if (lower.endsWith('.svg')) return 'image/svg+xml'
  return normalizedContentType || 'application/octet-stream'
}

function resolveBinaryPreviewKind(previewKind, contentType = '') {
  const normalizedContentType = String(contentType || '')
    .split(';')[0]
    .trim()
    .toLowerCase()
  if (normalizedContentType.includes('application/pdf')) return 'pdf'
  if (normalizedContentType.startsWith('image/') || previewKind === 'image') return 'image'
  if (normalizedContentType.startsWith('audio/') || previewKind === 'audio') return 'audio'
  if (normalizedContentType.startsWith('video/') || previewKind === 'video') return 'video'
  if (previewKind === 'pdf') return 'pdf'
  return null
}

function formatPreviewLimit(limitInBytes) {
  return `${Math.round(limitInBytes / (1024 * 1024))}MB`
}

function createTooLargePreview(kind, size, relativePath, contentType = '') {
  const limit = MEDIA_PREVIEW_LIMITS[kind]
  return {
    kind,
    size,
    mimeType: inferBinaryPreviewMimeType(relativePath, kind, contentType),
    previewState: 'too_large',
    previewMessage: `文件超过 ${formatPreviewLimit(limit)} 预览上限，请下载后使用系统播放器打开。`,
  }
}

function encodePath(targetPath) {
  return String(targetPath || '')
    .split('/')
    .filter(Boolean)
    .map((segment) => encodeURIComponent(segment))
    .join('/')
}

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

async function recordRemoteAction(instanceId, action) {
  try {
    const workspace = await ensureWorkspaceForCurrentCloudSession(instanceId)
    await upsertActionRecord({
      workspaceId: workspace.workspaceId,
      scope: 'remote',
      ...action,
    })
  } catch (error) {
    console.warn('[desktop-cloud] skip remote action record', {
      instanceId: normalizeInstanceId(instanceId),
      actionType: action?.actionType || 'unknown',
      error: error instanceof Error ? error.message : String(error),
    })
  }
}

async function syncRemoteSessionsToState(workspaceId, payloads) {
  const state = await readState()
  const workspace = state.workspaces.find((item) => item.workspaceId === workspaceId) || null
  const remoteWorkspaceScopeKey = buildRemoteWorkspaceScopeKey(workspace || {})
  for (const payload of payloads) {
    const existing = state.sessions.find(
      (item) =>
        item.workspaceId === workspaceId &&
        item.backendSessionKey === payload.backendSessionKey,
    )
    if (existing) {
      const nextModel = payload.model || existing.modelId || null
      Object.assign(existing, {
        title: payload.title,
        modelId: nextModel,
        modelProfileId: nextModel,
        remoteWorkspaceScopeKey,
        lastRemoteSummarySyncedAt: payload.syncedAt,
        remoteCacheStatus: resolveRemoteSessionCacheStatus({
          syncedFingerprint: existing.remoteSummaryFingerprint,
          latestFingerprint: payload.summaryFingerprint,
          lastRemoteMessagesSyncedAt: existing.lastRemoteMessagesSyncedAt,
          currentStatus: existing.remoteCacheStatus,
        }),
        updatedAt: payload.updatedAt,
      })
    } else {
      state.sessions.unshift({
        sessionId: payload.sessionId,
        workspaceId,
        backendSessionKey: payload.backendSessionKey,
        title: payload.title,
        mode: 'ask',
        modelId: payload.model || null,
        modelProfileId: payload.model || null,
        contextRefs: [],
        remoteWorkspaceScopeKey,
        remoteSummaryFingerprint: null,
        lastRemoteSummarySyncedAt: payload.syncedAt,
        lastRemoteMessagesSyncedAt: null,
        remoteCacheStatus: 'warm',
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

async function updateSessionRemoteCacheMeta(sessionId, patch) {
  const state = await readState()
  const target = state.sessions.find((item) => item.sessionId === sessionId)
  if (!target) return null
  Object.assign(target, patch)
  await writeState(state)
  return target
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

export async function getCloudSession() {
  const auth = await getCloudAuthContext()
  return {
    loggedIn: Boolean(auth.accessToken && auth.serverUrl),
    serverUrl: auth.serverUrl,
    status: auth.accessToken ? 'connected' : 'disconnected',
    user: auth.user,
  }
}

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
  const authUrl =
    typeof data?.auth_url === 'string' && data.auth_url.trim()
      ? data.auth_url.trim()
      : data?.app_key && data?.redirect_uri && data?.state
        ? buildDingtalkAuthorizeUrl({
            appKey: String(data.app_key),
            redirectUri: String(data.redirect_uri),
            state: String(data.state),
          })
        : null
  return {
    mode: 'desktop',
    loginId: data?.login_id ? String(data.login_id) : null,
    orgId: data?.org_id || null,
    appKey: String(data?.app_key || ''),
    redirectUri: String(data?.redirect_uri || ''),
    state: data?.state ? String(data.state) : null,
    pollToken: data?.poll_token ? String(data.poll_token) : null,
    redirect: String(data?.redirect || '/desktop/workspaces'),
    authUrl,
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

function unwrapApiEnvelope(payload) {
  if (payload && typeof payload === 'object' && 'data' in payload && payload.ok !== false) {
    return payload.data || {}
  }
  return payload || {}
}

function normalizeStringArray(value) {
  return Array.isArray(value)
    ? value.map((item) => String(item || '').trim()).filter(Boolean)
    : []
}

function mapDingtalkDocsAuthorizationStatus(data) {
  return {
    capabilitySet: normalizeStringArray(data?.capability_set),
    status: String(data?.status || 'missing'),
    authRequestId: data?.auth_request_id ? String(data.auth_request_id) : null,
    authorizationId: data?.authorization_id ? String(data.authorization_id) : null,
    expiresAt: data?.expires_at ? String(data.expires_at) : null,
    grantedAt: data?.granted_at ? String(data.granted_at) : null,
    updatedAt: data?.updated_at ? String(data.updated_at) : null,
  }
}

function mapDingtalkDocsAuthorizationRequest(data) {
  return {
    authRequestId: String(data?.auth_request_id || ''),
    capabilitySet: normalizeStringArray(data?.capability_set),
    status: String(data?.status || 'pending'),
    authUrl: String(data?.auth_url || ''),
    expiresAt: data?.expires_at ? String(data.expires_at) : null,
    requestedAt: data?.requested_at ? String(data.requested_at) : null,
    completedAt: data?.completed_at ? String(data.completed_at) : null,
    authorizationId: data?.authorization_id ? String(data.authorization_id) : null,
    errorMessage: data?.error_message ? String(data.error_message) : null,
  }
}

function mapDingtalkDocsResource(data) {
  const resource = data?.resource && typeof data.resource === 'object' ? data.resource : null
  return {
    resourceId: String(data?.resource_id || ''),
    authorizationStatus: String(data?.authorization_status || 'missing'),
    mode: String(data?.mode || 'unknown'),
    resource: resource
      ? {
          nodeId: String(resource.node_id || ''),
          workspaceId: String(resource.workspace_id || ''),
          name: String(resource.name || ''),
          type: resource.type ? String(resource.type) : null,
          category: resource.category ? String(resource.category) : null,
          extension: resource.extension ? String(resource.extension) : null,
          url: resource.url ? String(resource.url) : null,
          hasChildren: Boolean(resource.has_children),
          size: typeof resource.size === 'number' ? resource.size : null,
          createTime: resource.create_time ? String(resource.create_time) : null,
          modifiedTime: resource.modified_time ? String(resource.modified_time) : null,
        }
      : null,
  }
}

function mapDingtalkDocsFolder(data) {
  const folder = data?.folder && typeof data.folder === 'object' ? data.folder : null
  return {
    authorizationStatus: String(data?.authorization_status || 'missing'),
    mode: String(data?.mode || 'unknown'),
    folder: folder
      ? {
          resourceId: String(folder.resource_id || ''),
          workspaceId: String(folder.workspace_id || ''),
          name: String(folder.name || ''),
          docKey: folder.doc_key ? String(folder.doc_key) : null,
          url: folder.url ? String(folder.url) : null,
          parentResourceId: folder.parent_resource_id ? String(folder.parent_resource_id) : null,
        }
      : null,
  }
}

function mapDingtalkDocsEditOperation(item) {
  const mapMatrix = (value) =>
    Array.isArray(value)
      ? value.map((row) => (Array.isArray(row) ? row.map((cell) => cell) : []))
      : null

  return {
    op: String(item?.op || ''),
    sheet: item?.sheet ? String(item.sheet) : null,
    range: item?.range ? String(item.range) : null,
    header: Array.isArray(item?.header) ? item.header.map((value) => String(value)) : null,
    rows: mapMatrix(item?.rows),
    expectedValues: mapMatrix(item?.expected_values),
    values: mapMatrix(item?.values),
    selector: item?.selector ? String(item.selector) : null,
    description: item?.description ? String(item.description) : null,
    content: item?.content ? String(item.content) : null,
  }
}

function mapDingtalkDocsEditResultResource(item) {
  if (!item || typeof item !== 'object') {
    return null
  }
  return {
    resourceId: item.resource_id ? String(item.resource_id) : null,
    resourceType: item.resource_type ? String(item.resource_type) : null,
    workspaceId: item.workspace_id ? String(item.workspace_id) : null,
    title: item.title ? String(item.title) : null,
    url: item.url ? String(item.url) : null,
  }
}

function mapDingtalkDocsEditSession(data) {
  return {
    editSessionId: String(data?.edit_session_id || ''),
    resourceId: String(data?.resource_id || ''),
    workspaceId: data?.workspace_id ? String(data.workspace_id) : null,
    resourceName: data?.resource_name ? String(data.resource_name) : null,
    contentFormat: String(data?.content_format || 'markdown'),
    sourceVersion: data?.source_version ? String(data.source_version) : null,
    sourceContentHash: data?.source_content_hash ? String(data.source_content_hash) : null,
    sourceContent: String(data?.source_content || ''),
    changeRequest: data?.change_request ? String(data.change_request) : null,
    proposedOperations: Array.isArray(data?.proposed_operations)
      ? data.proposed_operations.map((item) => mapDingtalkDocsEditOperation(item))
      : [],
    appliedOperations: Array.isArray(data?.applied_operations)
      ? data.applied_operations.map((item) => mapDingtalkDocsEditOperation(item))
      : [],
    status: String(data?.status || 'open'),
    executor: data?.executor ? String(data.executor) : null,
    resultVersion: data?.result_version ? String(data.result_version) : null,
    resultContentHash: data?.result_content_hash ? String(data.result_content_hash) : null,
    resultContent: data?.result_content ? String(data.result_content) : null,
    resultSummary: data?.result_summary ? String(data.result_summary) : null,
    conflictReason: data?.conflict_reason ? String(data.conflict_reason) : null,
    errorMessage: data?.error_message ? String(data.error_message) : null,
    resultResource: mapDingtalkDocsEditResultResource(data?.result_resource),
    traceId: data?.trace_id ? String(data.trace_id) : null,
    createdAt: data?.created_at ? String(data.created_at) : null,
    updatedAt: data?.updated_at ? String(data.updated_at) : null,
    completedAt: data?.completed_at ? String(data.completed_at) : null,
  }
}

function mapDingtalkDocsEditExecutionEvent(data) {
  return {
    executionId: String(data?.execution_id || ''),
    editSessionId: String(data?.edit_session_id || ''),
    sequenceNo: Number(data?.sequence_no || 0),
    eventType: String(data?.event_type || ''),
    level: String(data?.level || 'info'),
    message: String(data?.message || ''),
    details: data?.details && typeof data.details === 'object' ? data.details : {},
    operations: Array.isArray(data?.operations) ? data.operations.map((item) => mapDingtalkDocsEditOperation(item)) : [],
    createdAt: data?.created_at ? String(data.created_at) : null,
  }
}

function mapDingtalkDocsEditExecution(data) {
  return {
    executionId: String(data?.execution_id || ''),
    editSessionId: String(data?.edit_session_id || ''),
    executor: String(data?.executor || ''),
    executionMode: String(data?.execution_mode || 'external'),
    executorRef: data?.executor_ref ? String(data.executor_ref) : null,
    requestedOperations: Array.isArray(data?.requested_operations)
      ? data.requested_operations.map((item) => mapDingtalkDocsEditOperation(item))
      : [],
    appliedOperations: Array.isArray(data?.applied_operations)
      ? data.applied_operations.map((item) => mapDingtalkDocsEditOperation(item))
      : [],
    status: String(data?.status || 'running'),
    resultVersion: data?.result_version ? String(data.result_version) : null,
    resultContentHash: data?.result_content_hash ? String(data.result_content_hash) : null,
    resultContent: data?.result_content ? String(data.result_content) : null,
    resultSummary: data?.result_summary ? String(data.result_summary) : null,
    conflictReason: data?.conflict_reason ? String(data.conflict_reason) : null,
    errorMessage: data?.error_message ? String(data.error_message) : null,
    resultResource: mapDingtalkDocsEditResultResource(data?.result_resource),
    traceId: data?.trace_id ? String(data.trace_id) : null,
    startedAt: data?.started_at ? String(data.started_at) : null,
    updatedAt: data?.updated_at ? String(data.updated_at) : null,
    finishedAt: data?.finished_at ? String(data.finished_at) : null,
    events: Array.isArray(data?.events) ? data.events.map((item) => mapDingtalkDocsEditExecutionEvent(item)) : [],
  }
}

function mapDingtalkDocsEditExecutionHandoff(data) {
  return {
    handoffId: String(data?.handoff_id || ''),
    editSessionId: String(data?.edit_session_id || ''),
    executionId: String(data?.execution_id || ''),
    executor: data?.executor ? String(data.executor) : null,
    handoffMode: String(data?.handoff_mode || 'dingtalk_cool_app'),
    status: data?.status ? String(data.status) : null,
    token: String(data?.token || ''),
    expiresAt: data?.expires_at ? String(data.expires_at) : null,
    createdAt: data?.created_at ? String(data.created_at) : null,
    lastUsedAt: data?.last_used_at ? String(data.last_used_at) : null,
    fetchUrl: data?.fetch_url ? String(data.fetch_url) : null,
    appendEventUrl: data?.append_event_url ? String(data.append_event_url) : null,
    finishUrl: data?.finish_url ? String(data.finish_url) : null,
  }
}

function mapDingtalkDocsEditTimeline(data) {
  return {
    session: mapDingtalkDocsEditSession(data?.session),
    executions: Array.isArray(data?.executions) ? data.executions.map((item) => mapDingtalkDocsEditExecution(item)) : [],
  }
}

export async function startDingtalkDesktopLogin(payload) {
  const serverUrl = normalizeServerUrl(payload?.serverUrl)
  const redirect = String(payload?.redirect || '/desktop/workspaces')
  logDingtalkDesktopMain('start.request', {
    serverUrl,
    orgId: payload?.orgId ?? null,
    redirect,
  })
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
    const mapped = mapDingtalkDesktopLoginStart(data)
    logDingtalkDesktopMain('start.success', {
      loginId: mapped.loginId,
      mode: mapped.mode,
      orgId: mapped.orgId,
      hasState: Boolean(mapped.state),
    })
    return mapped
  }

  if (response.status === 404 || response.status === 405) {
    const config = await getDingtalkConfig(serverUrl, payload?.orgId ?? null)
    logDingtalkDesktopMain('start.legacy-fallback', {
      serverUrl,
      orgId: payload?.orgId ?? null,
      redirect,
    })
    return {
      mode: 'legacy',
      loginId: null,
      orgId: config.orgId || payload?.orgId || null,
      appKey: config.appKey,
      redirectUri: config.redirectUri,
      state: null,
      pollToken: null,
      redirect,
      authUrl: null,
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
  const mapped = mapDingtalkDesktopLoginStatus(data)
  if (mapped.status !== 'pending') {
    logDingtalkDesktopMain('status.result', {
      loginId: mapped.loginId,
      status: mapped.status,
      errorMessage: mapped.errorMessage || null,
    })
  }
  return mapped
}

export async function exchangeDingtalkDesktopLogin(payload) {
  const serverUrl = normalizeServerUrl(payload?.serverUrl)
  logDingtalkDesktopMain('exchange.request', {
    serverUrl,
    loginId: payload?.loginId ?? null,
  })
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
    logDingtalkDesktopMain('exchange.error', {
      loginId: payload?.loginId ?? null,
      status: response.status,
      detail: data?.detail || null,
    })
    throw new Error(mapHttpError(response.status, data?.detail))
  }
  logDingtalkDesktopMain('exchange.success', {
    loginId: payload?.loginId ?? null,
  })
  return finalizeCloudLogin(serverUrl, data)
}

export async function startDingtalkDocsAuthorization(payload) {
  const data = await fetchDingtalkDocsJson('/api/v1/auth/dingtalk/docs/authorizations/start', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      capability_set: Array.isArray(payload?.capabilitySet) ? payload.capabilitySet : [],
    }),
  })
  return mapDingtalkDocsAuthorizationRequest(unwrapApiEnvelope(data))
}

export async function getDingtalkDocsAuthorizationStatus(payload) {
  const capabilitySet = normalizeStringArray(payload?.capabilitySet)
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/authorizations/status?capability_set=${encodeURIComponent(capabilitySet.join(','))}`,
  )
  return mapDingtalkDocsAuthorizationStatus(unwrapApiEnvelope(data))
}

export async function getDingtalkDocsAuthorizationRequest(authRequestId) {
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/authorizations/${encodeURIComponent(String(authRequestId || ''))}`,
  )
  return mapDingtalkDocsAuthorizationRequest(unwrapApiEnvelope(data))
}

export async function getDingtalkDocsResource(resourceId) {
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/resources/${encodeURIComponent(String(resourceId || ''))}`,
  )
  return mapDingtalkDocsResource(unwrapApiEnvelope(data))
}

export async function createDingtalkDocsFolder(payload) {
  const data = await fetchDingtalkDocsJson('/api/v1/auth/dingtalk/docs/folders', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      workspace_id: String(payload?.workspaceId || ''),
      name: String(payload?.name || ''),
      parent_resource_id: payload?.parentResourceId ? String(payload.parentResourceId) : null,
    }),
  })
  return mapDingtalkDocsFolder(unwrapApiEnvelope(data))
}

export async function createDingtalkDocsEditSession(payload) {
  const data = await fetchDingtalkDocsJson('/api/v1/auth/dingtalk/docs/edit-sessions', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      resource_id: String(payload?.resourceId || ''),
      workspace_id: payload?.workspaceId ? String(payload.workspaceId) : null,
      resource_name: payload?.resourceName ? String(payload.resourceName) : null,
      content_format: payload?.contentFormat ? String(payload.contentFormat) : null,
      source_version: payload?.sourceVersion ? String(payload.sourceVersion) : null,
      source_content_hash: payload?.sourceContentHash ? String(payload.sourceContentHash) : null,
      source_content: String(payload?.sourceContent || ''),
      change_request: payload?.changeRequest ? String(payload.changeRequest) : null,
      proposed_operations: Array.isArray(payload?.proposedOperations) ? payload.proposedOperations : [],
      trace_id: payload?.traceId ? String(payload.traceId) : null,
    }),
  })
  return mapDingtalkDocsEditSession(unwrapApiEnvelope(data))
}

export async function getDingtalkDocsEditSession(editSessionId) {
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/edit-sessions/${encodeURIComponent(String(editSessionId || ''))}`,
  )
  return mapDingtalkDocsEditSession(unwrapApiEnvelope(data))
}

export async function submitDingtalkDocsEditSessionResult(editSessionId, payload) {
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/edit-sessions/${encodeURIComponent(String(editSessionId || ''))}/result`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        status: String(payload?.status || ''),
        executor: String(payload?.executor || ''),
        result_version: payload?.resultVersion ? String(payload.resultVersion) : null,
        result_content_hash: payload?.resultContentHash ? String(payload.resultContentHash) : null,
        result_content: payload?.resultContent ? String(payload.resultContent) : null,
        result_summary: payload?.resultSummary ? String(payload.resultSummary) : null,
        conflict_reason: payload?.conflictReason ? String(payload.conflictReason) : null,
        error_message: payload?.errorMessage ? String(payload.errorMessage) : null,
        applied_operations: Array.isArray(payload?.appliedOperations) ? payload.appliedOperations : [],
        result_resource: payload?.resultResource
          ? {
              resource_id: payload.resultResource.resourceId ? String(payload.resultResource.resourceId) : null,
              resource_type: payload.resultResource.resourceType ? String(payload.resultResource.resourceType) : null,
              workspace_id: payload.resultResource.workspaceId ? String(payload.resultResource.workspaceId) : null,
              title: payload.resultResource.title ? String(payload.resultResource.title) : null,
              url: payload.resultResource.url ? String(payload.resultResource.url) : null,
            }
          : null,
      }),
    },
  )
  return mapDingtalkDocsEditSession(unwrapApiEnvelope(data))
}

export async function startDingtalkDocsEditExecution(editSessionId, payload) {
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/edit-sessions/${encodeURIComponent(String(editSessionId || ''))}/executions`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        executor: String(payload?.executor || ''),
        execution_mode: payload?.executionMode ? String(payload.executionMode) : 'external',
        executor_ref: payload?.executorRef ? String(payload.executorRef) : null,
        requested_operations: Array.isArray(payload?.requestedOperations) ? payload.requestedOperations : [],
        trace_id: payload?.traceId ? String(payload.traceId) : null,
      }),
    },
  )
  return mapDingtalkDocsEditExecution(unwrapApiEnvelope(data))
}

export async function issueDingtalkDocsEditExecutionHandoff(editSessionId, executionId, payload) {
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/edit-sessions/${encodeURIComponent(String(editSessionId || ''))}/executions/${encodeURIComponent(String(executionId || ''))}/handoff`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        handoff_mode: payload?.handoffMode ? String(payload.handoffMode) : 'dingtalk_cool_app',
        ttl_seconds:
          typeof payload?.ttlSeconds === 'number' && Number.isFinite(payload.ttlSeconds)
            ? Math.trunc(payload.ttlSeconds)
            : null,
      }),
    },
  )
  return mapDingtalkDocsEditExecutionHandoff(unwrapApiEnvelope(data))
}

export async function appendDingtalkDocsEditExecutionEvent(editSessionId, executionId, payload) {
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/edit-sessions/${encodeURIComponent(String(editSessionId || ''))}/executions/${encodeURIComponent(String(executionId || ''))}/events`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        event_type: String(payload?.eventType || ''),
        level: payload?.level ? String(payload.level) : 'info',
        message: String(payload?.message || ''),
        details: payload?.details && typeof payload.details === 'object' ? payload.details : {},
        operations: Array.isArray(payload?.operations) ? payload.operations : [],
      }),
    },
  )
  return mapDingtalkDocsEditExecutionEvent(unwrapApiEnvelope(data))
}

export async function finishDingtalkDocsEditExecution(editSessionId, executionId, payload) {
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/edit-sessions/${encodeURIComponent(String(editSessionId || ''))}/executions/${encodeURIComponent(String(executionId || ''))}/finish`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        status: String(payload?.status || ''),
        result_version: payload?.resultVersion ? String(payload.resultVersion) : null,
        result_content_hash: payload?.resultContentHash ? String(payload.resultContentHash) : null,
        result_content: payload?.resultContent ? String(payload.resultContent) : null,
        result_summary: payload?.resultSummary ? String(payload.resultSummary) : null,
        conflict_reason: payload?.conflictReason ? String(payload.conflictReason) : null,
        error_message: payload?.errorMessage ? String(payload.errorMessage) : null,
        applied_operations: Array.isArray(payload?.appliedOperations) ? payload.appliedOperations : [],
        result_resource: payload?.resultResource
          ? {
              resource_id: payload.resultResource.resourceId ? String(payload.resultResource.resourceId) : null,
              resource_type: payload.resultResource.resourceType ? String(payload.resultResource.resourceType) : null,
              workspace_id: payload.resultResource.workspaceId ? String(payload.resultResource.workspaceId) : null,
              title: payload.resultResource.title ? String(payload.resultResource.title) : null,
              url: payload.resultResource.url ? String(payload.resultResource.url) : null,
            }
          : null,
      }),
    },
  )
  const envelope = unwrapApiEnvelope(data)
  return {
    session: mapDingtalkDocsEditSession(envelope?.session),
    execution: mapDingtalkDocsEditExecution(envelope?.execution),
  }
}

export async function getDingtalkDocsEditTimeline(editSessionId) {
  const data = await fetchDingtalkDocsJson(
    `/api/v1/auth/dingtalk/docs/edit-sessions/${encodeURIComponent(String(editSessionId || ''))}/timeline`,
  )
  return mapDingtalkDocsEditTimeline(unwrapApiEnvelope(data))
}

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
    config: item?.config && typeof item.config === 'object' ? item.config : {},
    inputModalities: Array.isArray(item.model?.input_modalities)
      ? item.model.input_modalities
      : ['text'],
    isDefault: Boolean(item.is_default),
    sortOrder: Number(item.sort_order || 0),
  }
}

function mapRemoteRuntimeModel(item) {
  return {
    id: item?.id || item?.model_id || item?.full_name || '',
    fullName: item?.full_name || '',
    modelId: item?.model_id || null,
    providerName: item?.provider_name || null,
    providerDisplayName: item?.provider_display_name || null,
    modelName: item?.model_name || '',
    displayName: item?.display_name || item?.model_name || item?.full_name || 'Unknown model',
    inputModalities: Array.isArray(item?.input_modalities) ? item.input_modalities : ['text'],
    reasoning: Boolean(item?.reasoning),
    isDefault: Boolean(item?.is_default),
    sortOrder: Number(item?.sort_order || 0),
    config: item?.config && typeof item.config === 'object' ? item.config : {},
  }
}

function createRuntimeModelCatalogFromBindings(bindings = []) {
  const models = Array.isArray(bindings)
    ? bindings
        .map((item) => ({
          id: item.id || item.modelId || item.fullName || '',
          fullName: item.fullName || '',
          modelId: item.modelId || null,
          providerName: item.providerName || null,
          providerDisplayName: item.providerDisplayName || null,
          modelName: item.modelName || '',
          displayName: item.displayName || item.modelName || item.fullName || 'Unknown model',
          inputModalities: Array.isArray(item.inputModalities) ? item.inputModalities : ['text'],
          reasoning: false,
          isDefault: Boolean(item.isDefault),
          sortOrder: Number(item.sortOrder || 0),
          config: item.config && typeof item.config === 'object' ? item.config : {},
        }))
        .filter((item) => item.fullName)
    : []
  return {
    mode: 'generated',
    primaryModelFullName:
      models.find((item) => item.isDefault)?.fullName ||
      models[0]?.fullName ||
      null,
    models,
  }
}

export async function listRemoteRuntimeModels(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/shells/openclaw/${encodeURIComponent(normalizedInstanceId)}/runtime-models`,
  )
  const data = await readJsonResponse(response)
  if (!response.ok) {
    if (response.status === 404) {
      const bindings = await listRemoteInstanceModels(normalizedInstanceId)
      return createRuntimeModelCatalogFromBindings(bindings)
    }
    throw new Error(
      mapHttpError(
        response.status,
        data?.detail || data?.message || formatErrorDetail(data),
      ),
    )
  }
  return {
    mode: data?.mode === 'manual' ? 'manual' : 'generated',
    primaryModelFullName:
      typeof data?.primary_model_full_name === 'string' && data.primary_model_full_name.trim()
        ? data.primary_model_full_name.trim()
        : null,
    models: Array.isArray(data?.models) ? data.models.map((item) => mapRemoteRuntimeModel(item)) : [],
  }
}

async function resolveRemoteWorkspaceModelName(instanceId, fallbackModelName = null) {
  try {
    const runtime = await listRemoteRuntimeModels(instanceId)
    return (
      runtime.models.find((item) => item.isDefault)?.fullName ||
      runtime.primaryModelFullName ||
      runtime.models[0]?.fullName ||
      fallbackModelName ||
      null
    )
  } catch {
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

async function fetchRemoteWorkspacePage(params = {}, auth = null) {
  const nextAuth = auth || await getCloudAuthContext()
  const limit = Math.min(Math.max(Number(params.limit) || 20, 1), 100)
  const offset = Math.max(Number(params.offset) || 0, 0)
  const search = String(params.search || '').trim()

  if (!nextAuth.serverUrl) {
    return {
      items: [],
      total: 0,
      limit,
      offset,
    }
  }

  const query = new URLSearchParams()
  query.set('limit', String(limit))
  if (offset > 0) {
    query.set('offset', String(offset))
  }
  if (search) {
    query.set('search', search)
  }

  const payload = await fetchJson(`/api/v1/shells/openclaw/list?${query.toString()}`)
  const items = unwrapRemoteCollectionItems(payload)
  const summaries = await Promise.all(items.map((item) => mapRemoteWorkspaceSummary(item, nextAuth)))

  return {
    items: summaries,
    total: Math.max(unwrapRemoteCollectionTotal(payload), summaries.length),
    limit,
    offset,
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
  const summaries = []
  let offset = 0
  const limit = 100
  let total = 0

  do {
    const page = await fetchRemoteWorkspacePage({ limit, offset }, auth)
    total = page.total
    summaries.push(...page.items)
    if (!page.items.length) {
      break
    }
    offset += page.items.length
  } while (summaries.length < total)

  await pruneMissingRemoteWorkspaces(summaries, auth)
  return summaries
}

export async function listRemoteWorkspacesPage(params = {}) {
  return fetchRemoteWorkspacePage(params)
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

export async function getRemoteChannelSettings(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/channels`)
  return normalizeRemoteChannelSettingsResponse(data)
}

export async function updateRemoteChannelSettings(instanceId, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/channels`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload || {}),
  })
  return normalizeRemoteChannelSettingsResponse(data)
}

export async function getRemoteOpenClawConfig(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/openclaw-config`)
  return normalizeRemoteOpenClawConfigResponse(data)
}

export async function updateRemoteOpenClawConfig(instanceId, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/openclaw-config`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      mode: payload?.mode === 'manual' ? 'manual' : 'generated',
      config:
        payload?.config && typeof payload.config === 'object' && !Array.isArray(payload.config)
          ? payload.config
          : null,
    }),
  })
  return normalizeRemoteOpenClawConfigResponse(data)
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
/*
function mapRemoteEnvironmentCapability(item) {
  return {
    key: String(item?.key || '').trim(),
    label: String(item?.label || item?.key || '').trim(),
    installed: Boolean(item?.installed),
    version: typeof item?.version === 'string' ? item.version : null,
    source: typeof item?.source === 'string' ? item.source : null,
    health: typeof item?.health === 'string' ? item.health : 'unknown',
  }
}

function mapRemoteEnvironmentRecipe(item) {
  return {
    recipeKey: String(item?.recipe_key || '').trim(),
    label: String(item?.label || '').trim(),
    description: typeof item?.description === 'string' ? item.description : '',
    capabilityKeys: Array.isArray(item?.capability_keys)
      ? item.capability_keys.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    supported: Boolean(item?.supported),
    unavailableReason: typeof item?.unavailable_reason === 'string' ? item.unavailable_reason : null,
    requiresRestart: Boolean(item?.requires_restart),
    requiresRebuild: Boolean(item?.requires_rebuild ?? true),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
  }
}

function mapRemoteEnvironmentOverview(item) {
  return {
    instanceId: String(item?.instance_id || '').trim(),
    instanceName: String(item?.instance_name || '').trim(),
    runtimeType: typeof item?.runtime_type === 'string' ? item.runtime_type : 'docker_openclaw',
    platformOs: typeof item?.platform_os === 'string' ? item.platform_os : 'linux',
    packageManager: typeof item?.package_manager === 'string' ? item.package_manager : null,
    supportsManagedInstall: Boolean(item?.supports_managed_install),
    liveProbeOk: Boolean(item?.live_probe_ok),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
    availableBins: Array.isArray(item?.available_bins)
      ? item.available_bins.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    availableEnv: Array.isArray(item?.available_env)
      ? item.available_env.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    capabilities: Array.isArray(item?.capabilities)
      ? item.capabilities.map((value) => mapRemoteEnvironmentCapability(value)).filter((value) => value.key)
      : [],
    lastEnvironmentChangeAt: typeof item?.last_environment_change_at === 'string'
      ? item.last_environment_change_at
      : null,
    notes: Array.isArray(item?.notes)
      ? item.notes.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
  }
}

function mapRemoteEnvironmentMissingCapability(item) {
  return {
    key: String(item?.key || '').trim(),
    label: String(item?.label || item?.key || '').trim(),
    requirementType: typeof item?.requirement_type === 'string' ? item.requirement_type : 'capability',
    requiredValues: Array.isArray(item?.required_values)
      ? item.required_values.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    recipeKey: typeof item?.recipe_key === 'string' ? item.recipe_key : null,
    supported: Boolean(item?.supported),
    message: typeof item?.message === 'string' ? item.message : '',
  }
}

function mapRemoteEnvironmentDiagnosis(item) {
  return {
    scope: item?.scope === 'skill' ? 'skill' : 'instance',
    instanceId: String(item?.instance_id || '').trim(),
    instanceName: String(item?.instance_name || '').trim(),
    skillId: typeof item?.skill_id === 'string' ? item.skill_id : null,
    skillSlug: typeof item?.skill_slug === 'string' ? item.skill_slug : null,
    skillDisplayName: typeof item?.skill_display_name === 'string' ? item.skill_display_name : null,
    platformOs: typeof item?.platform_os === 'string' ? item.platform_os : 'linux',
    supportsManagedInstall: Boolean(item?.supports_managed_install),
    missingCapabilities: Array.isArray(item?.missing_capabilities)
      ? item.missing_capabilities
          .map((value) => mapRemoteEnvironmentMissingCapability(value))
          .filter((value) => value.key)
      : [],
    unsupportedRequirements: Array.isArray(item?.unsupported_requirements)
      ? item.unsupported_requirements.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    recommendedRecipes: Array.isArray(item?.recommended_recipes)
      ? item.recommended_recipes.map((value) => mapRemoteEnvironmentRecipe(value)).filter((value) => value.recipeKey)
      : [],
    needsRestart: Boolean(item?.needs_restart),
    requiresRebuild: Boolean(item?.requires_rebuild ?? true),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
    notes: Array.isArray(item?.notes)
      ? item.notes.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
  }
}

function mapRemoteEnvironmentTask(item) {
  return {
    id: String(item?.id || '').trim(),
    instanceId: String(item?.instance_id || '').trim(),
    instanceName: String(item?.instance_name || '').trim(),
    recipeKey: String(item?.recipe_key || '').trim(),
    recipeLabel: String(item?.recipe_label || '').trim(),
    capabilityKeys: Array.isArray(item?.capability_keys)
      ? item.capability_keys.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    triggerSource: typeof item?.trigger_source === 'string' ? item.trigger_source : 'manual',
    skillId: typeof item?.skill_id === 'string' ? item.skill_id : null,
    skillSlug: typeof item?.skill_slug === 'string' ? item.skill_slug : null,
    status: typeof item?.status === 'string' ? item.status : 'pending',
    createdAt: typeof item?.created_at === 'string' ? item.created_at : '',
    startedAt: typeof item?.started_at === 'string' ? item.started_at : null,
    finishedAt: typeof item?.finished_at === 'string' ? item.finished_at : null,
    logs: Array.isArray(item?.logs) ? item.logs.map((value) => String(value || '')) : [],
    error: typeof item?.error === 'string' ? item.error : null,
    requiresRestart: Boolean(item?.requires_restart),
    requiresRebuild: Boolean(item?.requires_rebuild ?? true),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
  }
}

export async function getRemoteEnvironmentOverview(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/overview`)
  return mapRemoteEnvironmentOverview(data)
}

export async function listRemoteEnvironmentRecipes(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/recipes`)
  return Array.isArray(data)
    ? data.map((item) => mapRemoteEnvironmentRecipe(item)).filter((item) => item.recipeKey)
    : []
}

export async function diagnoseRemoteEnvironment(instanceId, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/diagnose`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      skill_id: payload?.skillId ?? null,
      skill_slug: payload?.skillSlug ?? null,
    }),
  })
  return mapRemoteEnvironmentDiagnosis(data)
}

export async function createRemoteEnvironmentTask(instanceId, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/tasks`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      recipe_key: String(payload?.recipeKey || '').trim(),
      trigger_source: String(payload?.triggerSource || 'manual').trim() || 'manual',
      skill_id: payload?.skillId ?? null,
      skill_slug: payload?.skillSlug ?? null,
    }),
  })
  return mapRemoteEnvironmentTask(data)
}

export async function listRemoteEnvironmentTasks(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/tasks`)
  return Array.isArray(data)
    ? data.map((item) => mapRemoteEnvironmentTask(item)).filter((item) => item.id)
    : []
}

export async function getRemoteEnvironmentTask(instanceId, taskId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedTaskId = String(taskId || '').trim()
  if (!normalizedTaskId) {
    throw new Error('环境任务标识无效')
  }
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/tasks/${encodeURIComponent(normalizedTaskId)}`)
  return mapRemoteEnvironmentTask(data)
}


function mapRemoteEnvironmentCapability(item) {
  return {
    key: String(item?.key || '').trim(),
    label: String(item?.label || item?.key || '').trim(),
    installed: Boolean(item?.installed),
    version: typeof item?.version === 'string' ? item.version : null,
    source: typeof item?.source === 'string' ? item.source : null,
    health: typeof item?.health === 'string' ? item.health : 'unknown',
  }
}

function mapRemoteEnvironmentRecipe(item) {
  return {
    recipeKey: String(item?.recipe_key || '').trim(),
    label: String(item?.label || '').trim(),
    description: typeof item?.description === 'string' ? item.description : '',
    capabilityKeys: Array.isArray(item?.capability_keys)
      ? item.capability_keys.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    supported: Boolean(item?.supported),
    unavailableReason: typeof item?.unavailable_reason === 'string' ? item.unavailable_reason : null,
    requiresRestart: Boolean(item?.requires_restart),
    requiresRebuild: Boolean(item?.requires_rebuild ?? true),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
  }
}

function mapRemoteEnvironmentOverview(item) {
  return {
    instanceId: String(item?.instance_id || '').trim(),
    instanceName: String(item?.instance_name || '').trim(),
    runtimeType: typeof item?.runtime_type === 'string' ? item.runtime_type : 'docker_openclaw',
    platformOs: typeof item?.platform_os === 'string' ? item.platform_os : 'linux',
    packageManager: typeof item?.package_manager === 'string' ? item.package_manager : null,
    supportsManagedInstall: Boolean(item?.supports_managed_install),
    liveProbeOk: Boolean(item?.live_probe_ok),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
    availableBins: Array.isArray(item?.available_bins)
      ? item.available_bins.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    availableEnv: Array.isArray(item?.available_env)
      ? item.available_env.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    capabilities: Array.isArray(item?.capabilities)
      ? item.capabilities.map((value) => mapRemoteEnvironmentCapability(value)).filter((value) => value.key)
      : [],
    lastEnvironmentChangeAt: typeof item?.last_environment_change_at === 'string'
      ? item.last_environment_change_at
      : null,
    notes: Array.isArray(item?.notes)
      ? item.notes.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
  }
}

function mapRemoteEnvironmentMissingCapability(item) {
  return {
    key: String(item?.key || '').trim(),
    label: String(item?.label || item?.key || '').trim(),
    requirementType: typeof item?.requirement_type === 'string' ? item.requirement_type : 'capability',
    requiredValues: Array.isArray(item?.required_values)
      ? item.required_values.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    recipeKey: typeof item?.recipe_key === 'string' ? item.recipe_key : null,
    supported: Boolean(item?.supported),
    message: typeof item?.message === 'string' ? item.message : '',
  }
}

function mapRemoteEnvironmentDiagnosis(item) {
  return {
    scope: item?.scope === 'skill' ? 'skill' : 'instance',
    instanceId: String(item?.instance_id || '').trim(),
    instanceName: String(item?.instance_name || '').trim(),
    skillId: typeof item?.skill_id === 'string' ? item.skill_id : null,
    skillSlug: typeof item?.skill_slug === 'string' ? item.skill_slug : null,
    skillDisplayName: typeof item?.skill_display_name === 'string' ? item.skill_display_name : null,
    platformOs: typeof item?.platform_os === 'string' ? item.platform_os : 'linux',
    supportsManagedInstall: Boolean(item?.supports_managed_install),
    missingCapabilities: Array.isArray(item?.missing_capabilities)
      ? item.missing_capabilities
          .map((value) => mapRemoteEnvironmentMissingCapability(value))
          .filter((value) => value.key)
      : [],
    unsupportedRequirements: Array.isArray(item?.unsupported_requirements)
      ? item.unsupported_requirements.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    recommendedRecipes: Array.isArray(item?.recommended_recipes)
      ? item.recommended_recipes.map((value) => mapRemoteEnvironmentRecipe(value)).filter((value) => value.recipeKey)
      : [],
    needsRestart: Boolean(item?.needs_restart),
    requiresRebuild: Boolean(item?.requires_rebuild ?? true),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
    notes: Array.isArray(item?.notes)
      ? item.notes.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
  }
}

function mapRemoteEnvironmentTask(item) {
  return {
    id: String(item?.id || '').trim(),
    instanceId: String(item?.instance_id || '').trim(),
    instanceName: String(item?.instance_name || '').trim(),
    recipeKey: String(item?.recipe_key || '').trim(),
    recipeLabel: String(item?.recipe_label || '').trim(),
    capabilityKeys: Array.isArray(item?.capability_keys)
      ? item.capability_keys.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    triggerSource: typeof item?.trigger_source === 'string' ? item.trigger_source : 'manual',
    skillId: typeof item?.skill_id === 'string' ? item.skill_id : null,
    skillSlug: typeof item?.skill_slug === 'string' ? item.skill_slug : null,
    status: typeof item?.status === 'string' ? item.status : 'pending',
    createdAt: typeof item?.created_at === 'string' ? item.created_at : '',
    startedAt: typeof item?.started_at === 'string' ? item.started_at : null,
    finishedAt: typeof item?.finished_at === 'string' ? item.finished_at : null,
    logs: Array.isArray(item?.logs) ? item.logs.map((value) => String(value || '')) : [],
    error: typeof item?.error === 'string' ? item.error : null,
    requiresRestart: Boolean(item?.requires_restart),
    requiresRebuild: Boolean(item?.requires_rebuild ?? true),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
  }
}

export async function getRemoteEnvironmentOverview(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/overview`)
  return mapRemoteEnvironmentOverview(data)
}

export async function listRemoteEnvironmentRecipes(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/recipes`)
  return Array.isArray(data)
    ? data.map((item) => mapRemoteEnvironmentRecipe(item)).filter((item) => item.recipeKey)
    : []
}

export async function diagnoseRemoteEnvironment(instanceId, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/diagnose`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      skill_id: payload?.skillId ?? null,
      skill_slug: payload?.skillSlug ?? null,
    }),
  })
  return mapRemoteEnvironmentDiagnosis(data)
}

export async function createRemoteEnvironmentTask(instanceId, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/tasks`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      recipe_key: String(payload?.recipeKey || '').trim(),
      trigger_source: String(payload?.triggerSource || 'manual').trim() || 'manual',
      skill_id: payload?.skillId ?? null,
      skill_slug: payload?.skillSlug ?? null,
    }),
  })
  return mapRemoteEnvironmentTask(data)
}

export async function listRemoteEnvironmentTasks(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/tasks`)
  return Array.isArray(data)
    ? data.map((item) => mapRemoteEnvironmentTask(item)).filter((item) => item.id)
    : []
}

export async function getRemoteEnvironmentTask(instanceId, taskId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedTaskId = String(taskId || '').trim()
  if (!normalizedTaskId) {
    throw new Error('环境任务标识无效')
  }
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/tasks/${encodeURIComponent(normalizedTaskId)}`)
  return mapRemoteEnvironmentTask(data)
}

export async function listRemoteAppSkills(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/openclaw/${normalizedInstanceId}/app-skills`)
  return {
    root: typeof data?.root === 'string' ? data.root : '/app/skills',
    rootExists: Boolean(data?.root_exists),
    roots: Array.isArray(data?.roots)
      ? data.roots
          .map((item) => ({
            scope: String(item?.scope || '').trim() || 'bundled',
            path: String(item?.path || '').trim(),
            exists: Boolean(item?.exists),
          }))
          .filter((item) => item.path)
      : [],
    entries: Array.isArray(data?.entries)
      ? data.entries
          .map((item) => ({
            slug: String(item?.slug || '').trim(),
            path: String(item?.path || '').trim(),
            updatedAt: item?.updated_at ?? null,
            description: typeof item?.description === 'string' ? item.description : null,
            scope: String(item?.scope || '').trim() || 'bundled',
            sourceRoot: typeof item?.source_root === 'string' ? item.source_root : null,
          }))
          .filter((item) => item.slug && item.path)
      : [],
  }
}

function mapRemoteSkillRoot(item) {
  return {
    scope: String(item?.scope || '').trim() || 'bundled',
    path: String(item?.path || '').trim(),
    exists: Boolean(item?.exists),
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
    description: typeof item?.description === 'string' ? item.description : null,
    scope: String(item?.scope || '').trim() || 'bundled',
    sourceRoot: typeof item?.source_root === 'string' ? item.source_root : null,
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
    roots: Array.isArray(data?.roots)
      ? data.roots
          .map((item) => mapRemoteSkillRoot(item))
          .filter((item) => item.path)
      : [],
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

function normalizeRemoteFileVersionToken(value) {
  return typeof value === 'string' && value.trim() ? value.trim() : null
}

function normalizeRemoteFileTimestamp(value) {
  return typeof value === 'string' && value.trim() ? value.trim() : null
}

function mapRemoteTextFilePayload(data, relativePath, fallbackContentType = null) {
  const content = typeof data?.content === 'string' ? data.content : ''
  const size = Number.isFinite(Number(data?.size)) ? Number(data.size) : content.length
  return {
    kind: guessPreviewKindFromPath(relativePath),
    size,
    content,
    contentType:
      typeof data?.content_type === 'string' && data.content_type.trim()
        ? data.content_type
        : fallbackContentType,
    updatedAt: normalizeRemoteFileTimestamp(data?.updated_at),
    versionToken: normalizeRemoteFileVersionToken(data?.version_token),
  }
}

function mapRemoteFileConflictResult(detail) {
  const errorCode =
    typeof detail?.error_code === 'string' && detail.error_code.trim()
      ? detail.error_code.trim()
      : null
  if (errorCode !== 'remote_file_conflict') {
    return null
  }
  return {
    ok: false,
    conflict: true,
    detail:
      typeof detail?.detail === 'string' && detail.detail.trim()
        ? detail.detail.trim()
        : '远程文件已发生变更',
    errorCode,
    currentVersionToken: normalizeRemoteFileVersionToken(detail?.current_version_token),
    remoteUpdatedAt: normalizeRemoteFileTimestamp(detail?.remote_updated_at),
    remoteSize: Number.isFinite(Number(detail?.remote_size)) ? Number(detail.remote_size) : null,
    canForce: detail?.can_force !== false,
  }
}

function isJsonContentType(contentType) {
  return /\bapplication\/json\b/i.test(String(contentType || ''))
}

async function readRemoteFileImpl(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}?include_meta=true`,
  )
  if (!response.ok) {
    const detail = await readJsonResponse(response)
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  const contentType = response.headers.get('content-type') || 'text/plain'
  if (isJsonContentType(contentType)) {
    const detail = await readJsonResponse(response)
    if (detail && typeof detail === 'object' && typeof detail.content === 'string') {
      return mapRemoteTextFilePayload(detail, relativePath, contentType)
    }
  }
  const previewKind = guessPreviewKindFromPath(relativePath)
  const resolvedBinaryKind = resolveBinaryPreviewKind(previewKind, contentType)

  if (resolvedBinaryKind) {
    const declaredSize = Number(response.headers.get('content-length') || 0)
    if (
      (resolvedBinaryKind === 'audio' || resolvedBinaryKind === 'video') &&
      declaredSize > MEDIA_PREVIEW_LIMITS[resolvedBinaryKind]
    ) {
      return createTooLargePreview(resolvedBinaryKind, declaredSize, relativePath, contentType)
    }
    const buffer = Buffer.from(await response.arrayBuffer())
    if (
      (resolvedBinaryKind === 'audio' || resolvedBinaryKind === 'video') &&
      buffer.length > MEDIA_PREVIEW_LIMITS[resolvedBinaryKind]
    ) {
      return createTooLargePreview(resolvedBinaryKind, buffer.length, relativePath, contentType)
    }
    const mimeType = inferBinaryPreviewMimeType(relativePath, resolvedBinaryKind, contentType)
    return {
      kind: resolvedBinaryKind,
      size: buffer.length,
      mimeType,
      dataUrl: `data:${mimeType};base64,${buffer.toString('base64')}`,
      previewState: 'ready',
    }
  }
  const text = await response.text()
  return {
    kind: previewKind,
    size: text.length,
    content: text,
    contentType,
    updatedAt: null,
    versionToken: null,
  }
}

async function writeRemoteFileImpl(instanceId, relativePath, content, options = undefined) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const shouldUseStructuredWrite = Boolean(
    options && (
      Object.prototype.hasOwnProperty.call(options, 'baseVersionToken')
      || Object.prototype.hasOwnProperty.call(options, 'force')
      || Object.prototype.hasOwnProperty.call(options, 'captureConflict')
    ),
  )
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
    shouldUseStructuredWrite
      ? {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            content,
            base_version_token: normalizeRemoteFileVersionToken(options?.baseVersionToken),
            force: Boolean(options?.force),
          }),
        }
      : {
          method: 'PUT',
          headers: {
            'Content-Type': 'text/plain',
          },
          body: content,
        },
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    const conflictResult = mapRemoteFileConflictResult(detail)
    if (conflictResult && options?.captureConflict) {
      return conflictResult
    }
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
  })
  return {
    ok: true,
    path: typeof detail?.path === 'string' && detail.path.trim() ? detail.path : relativePath,
    size: Number.isFinite(Number(detail?.size)) ? Number(detail.size) : undefined,
    updatedAt: normalizeRemoteFileTimestamp(detail?.updated_at),
    versionToken: normalizeRemoteFileVersionToken(detail?.version_token),
  }
}

export async function listRemoteFiles(instanceId, relativePath = '') {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const encoded = encodePath(relativePath)
  const endpoint = encoded
    ? `/api/v1/openclaw/${normalizedInstanceId}/files/${encoded}`
    : `/api/v1/openclaw/${normalizedInstanceId}/files/`
  const data = await fetchJson(endpoint)
  const entries = normalizeRemoteFileEntries(data, relativePath)
  const workspace = await ensureWorkspaceForCurrentCloudSession(normalizedInstanceId)
  await upsertRemoteDirectoryCatalog({
    workspaceId: workspace.workspaceId,
    remoteInstanceId: normalizedInstanceId,
    relativePath,
    items: entries,
    lastRemoteSyncedAt: new Date().toISOString(),
    dirty: false,
  })
  return entries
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
  return readRemoteFileImpl(instanceId, relativePath)
}

export async function writeRemoteFile(instanceId, relativePath, content, options) {
  return writeRemoteFileImpl(instanceId, relativePath, content, options)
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
  const options = arguments[3] || {}
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedLocalPaths = Array.isArray(localPaths)
    ? localPaths.map((item) => String(item || '').trim()).filter(Boolean)
    : []
  if (!normalizedLocalPaths.length) {
    return { ok: true, uploaded: [] }
  }

  const stats = await Promise.all(normalizedLocalPaths.map((localPath) => fs.stat(localPath)))
  const totalBytes = stats.reduce((sum, stat) => sum + Math.max(0, Number(stat.size || 0)), 0)
  const fileCount = normalizedLocalPaths.length
  const uploaded = []
  let completedBytes = 0
  let completedCount = 0
  let lastProgressAt = 0

  function emitProgress(payload = {}, force = false) {
    if (typeof options.onProgress !== 'function') return
    const now = Date.now()
    if (!force && now - lastProgressAt < 48) return
    lastProgressAt = now
    const nextUploadedBytes = Number(payload.uploadedBytes ?? completedBytes)
    options.onProgress({
      phase: payload.phase || 'uploading',
      progress: normalizeUploadProgress(
        Number(payload.progress ?? (totalBytes > 0 ? nextUploadedBytes / totalBytes : completedCount / fileCount)),
      ),
      uploadedBytes: nextUploadedBytes,
      totalBytes,
      completedCount: Number(payload.completedCount ?? completedCount),
      fileCount,
      targetPath: payload.targetPath ? String(payload.targetPath) : null,
    })
  }

  emitProgress({ phase: 'uploading', uploadedBytes: 0, completedCount: 0 }, true)

  for (let index = 0; index < normalizedLocalPaths.length; index += 1) {
    const localPath = normalizedLocalPaths[index]
    const fileStat = stats[index]
    const filename = path.basename(localPath)
    const targetPath = [targetDir, filename].filter(Boolean).join('/').replace(/^\/+/, '')
    const fileSize = Math.max(0, Number(fileStat?.size || 0))
    let fileUploadedBytes = 0
    const bodyFactory = createRetriableFileUploadBodyFactory({
      localPath,
      signal: options.signal,
      onChunk: (chunk) => {
        fileUploadedBytes += chunk.length
        emitProgress(
          {
            phase: 'uploading',
            uploadedBytes: completedBytes + fileUploadedBytes,
            targetPath,
            completedCount,
          },
          false,
        )
      },
    })

    try {
      const response = await authorizedFetch(
        `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(targetPath)}`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/octet-stream',
            'Content-Length': String(fileSize),
          },
          bodyFactory: () => {
            fileUploadedBytes = 0
            return bodyFactory()
          },
          duplex: 'half',
          signal: options.signal,
        },
      )
      const detail = await readJsonResponse(response)
      if (!response.ok) {
        throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
      }
    } finally {
      fileUploadedBytes = Math.min(fileUploadedBytes, fileSize)
    }

    completedBytes += fileSize
    completedCount += 1
    uploaded.push(targetPath)
    emitProgress(
      {
        phase: completedCount === fileCount ? 'finalizing' : 'uploading',
        uploadedBytes: completedBytes,
        completedCount,
        targetPath,
      },
      true,
    )
  }

  emitProgress(
    {
      phase: 'finalizing',
      uploadedBytes: totalBytes,
      completedCount,
      progress: 1,
    },
    true,
  )

  return { ok: true, uploaded }
}

export async function startRemoteFileUpload(instanceId, localPaths, targetDir = '') {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const uploadId = randomUUID()
  const controller = new AbortController()
  const promise = (async () => {
    try {
      const result = await uploadRemoteFiles(normalizedInstanceId, localPaths, targetDir, {
        signal: controller.signal,
        onProgress: (payload) => {
          broadcastRemoteUploadStatus(normalizedInstanceId, uploadId, payload)
        },
      })
      broadcastRemoteUploadStatus(normalizedInstanceId, uploadId, {
        phase: 'completed',
        progress: 1,
        uploadedBytes: null,
        totalBytes: null,
        completedCount: result.uploaded.length,
        fileCount: result.uploaded.length,
        uploaded: result.uploaded,
      })
      return result
    } catch (error) {
      if (controller.signal.aborted) {
        broadcastRemoteUploadStatus(normalizedInstanceId, uploadId, {
          phase: 'canceled',
        })
      } else {
        broadcastRemoteUploadStatus(normalizedInstanceId, uploadId, {
          phase: 'error',
          error: error instanceof Error ? error.message : '上传失败',
        })
      }
      throw error
    } finally {
      remoteUploadEntries.delete(uploadId)
    }
  })()

  remoteUploadEntries.set(uploadId, {
    controller,
    promise,
  })

  return { uploadId }
}

export async function waitForRemoteFileUpload(uploadId) {
  const entry = remoteUploadEntries.get(String(uploadId || '').trim())
  if (!entry) {
    throw new Error('上传任务不存在或已结束')
  }
  return entry.promise
}

export async function cancelRemoteFileUpload(uploadId) {
  const entry = remoteUploadEntries.get(String(uploadId || '').trim())
  if (!entry) {
    return { ok: true }
  }
  entry.controller.abort()
  return { ok: true }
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

export async function getRemoteOfficeConfig(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/office/config/${encodePath(relativePath)}`,
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  return {
    mode: detail?.mode === 'online' ? 'online' : 'fallback',
    docsBaseUrl: typeof detail?.docsBaseUrl === 'string' && detail.docsBaseUrl.trim()
      ? detail.docsBaseUrl.trim()
      : null,
    config: detail?.config && typeof detail.config === 'object' ? detail.config : null,
    fallbackReason: typeof detail?.fallbackReason === 'string' && detail.fallbackReason.trim()
      ? detail.fallbackReason.trim()
      : null,
  }
}

export async function forceSaveRemoteOfficeDocument(instanceId, relativePath, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(
    `/api/v1/openclaw/${normalizedInstanceId}/office/forcesave/${encodePath(relativePath)}`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        document_key:
          typeof payload?.documentKey === 'string' && payload.documentKey.trim()
            ? payload.documentKey.trim()
            : null,
      }),
    },
  )
  return {
    ok: true,
    status: data?.status === 'no_changes' ? 'no_changes' : 'saved',
    callbackStatus: Number.isFinite(Number(data?.callbackStatus))
      ? Number(data.callbackStatus)
      : null,
  }
}

export async function listRemoteInstanceModels(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(
    `/api/v1/models/instances/${encodeURIComponent(normalizedInstanceId)}/models`,
  )
  return Array.isArray(data) ? data.map((item) => mapRemoteInstanceModelBinding(item)) : []
}

*/
export async function getRemoteLogSummary(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const logs = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/logs`)
  return {
    instanceId: normalizedInstanceId,
    logs: logs.logs || '',
  }
}

function mapRemoteEnvironmentCapability(item) {
  return {
    key: String(item?.key || '').trim(),
    label: String(item?.label || item?.key || '').trim(),
    installed: Boolean(item?.installed),
    version: typeof item?.version === 'string' ? item.version : null,
    source: typeof item?.source === 'string' ? item.source : null,
    health: typeof item?.health === 'string' ? item.health : 'unknown',
  }
}

function mapRemoteEnvironmentRecipe(item) {
  return {
    recipeKey: String(item?.recipe_key || '').trim(),
    label: String(item?.label || '').trim(),
    description: typeof item?.description === 'string' ? item.description : '',
    capabilityKeys: Array.isArray(item?.capability_keys)
      ? item.capability_keys.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    supported: Boolean(item?.supported),
    unavailableReason: typeof item?.unavailable_reason === 'string' ? item.unavailable_reason : null,
    requiresRestart: Boolean(item?.requires_restart),
    requiresRebuild: Boolean(item?.requires_rebuild ?? true),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
  }
}

function mapRemoteEnvironmentOverview(item) {
  return {
    instanceId: String(item?.instance_id || '').trim(),
    instanceName: String(item?.instance_name || '').trim(),
    runtimeType: typeof item?.runtime_type === 'string' ? item.runtime_type : 'docker_openclaw',
    platformOs: typeof item?.platform_os === 'string' ? item.platform_os : 'linux',
    packageManager: typeof item?.package_manager === 'string' ? item.package_manager : null,
    supportsManagedInstall: Boolean(item?.supports_managed_install),
    liveProbeOk: Boolean(item?.live_probe_ok),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
    availableBins: Array.isArray(item?.available_bins)
      ? item.available_bins.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    availableEnv: Array.isArray(item?.available_env)
      ? item.available_env.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    capabilities: Array.isArray(item?.capabilities)
      ? item.capabilities.map((value) => mapRemoteEnvironmentCapability(value)).filter((value) => value.key)
      : [],
    lastEnvironmentChangeAt: typeof item?.last_environment_change_at === 'string'
      ? item.last_environment_change_at
      : null,
    notes: Array.isArray(item?.notes)
      ? item.notes.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
  }
}

function mapRemoteEnvironmentMissingCapability(item) {
  return {
    key: String(item?.key || '').trim(),
    label: String(item?.label || item?.key || '').trim(),
    requirementType: typeof item?.requirement_type === 'string' ? item.requirement_type : 'capability',
    requiredValues: Array.isArray(item?.required_values)
      ? item.required_values.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    recipeKey: typeof item?.recipe_key === 'string' ? item.recipe_key : null,
    supported: Boolean(item?.supported),
    message: typeof item?.message === 'string' ? item.message : '',
  }
}

function mapRemoteEnvironmentDiagnosis(item) {
  return {
    scope: item?.scope === 'skill' ? 'skill' : 'instance',
    instanceId: String(item?.instance_id || '').trim(),
    instanceName: String(item?.instance_name || '').trim(),
    skillId: typeof item?.skill_id === 'string' ? item.skill_id : null,
    skillSlug: typeof item?.skill_slug === 'string' ? item.skill_slug : null,
    skillDisplayName: typeof item?.skill_display_name === 'string' ? item.skill_display_name : null,
    platformOs: typeof item?.platform_os === 'string' ? item.platform_os : 'linux',
    supportsManagedInstall: Boolean(item?.supports_managed_install),
    missingCapabilities: Array.isArray(item?.missing_capabilities)
      ? item.missing_capabilities
          .map((value) => mapRemoteEnvironmentMissingCapability(value))
          .filter((value) => value.key)
      : [],
    unsupportedRequirements: Array.isArray(item?.unsupported_requirements)
      ? item.unsupported_requirements.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    recommendedRecipes: Array.isArray(item?.recommended_recipes)
      ? item.recommended_recipes.map((value) => mapRemoteEnvironmentRecipe(value)).filter((value) => value.recipeKey)
      : [],
    needsRestart: Boolean(item?.needs_restart),
    requiresRebuild: Boolean(item?.requires_rebuild ?? true),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
    notes: Array.isArray(item?.notes)
      ? item.notes.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
  }
}

function mapRemoteEnvironmentTask(item) {
  return {
    id: String(item?.id || '').trim(),
    instanceId: String(item?.instance_id || '').trim(),
    instanceName: String(item?.instance_name || '').trim(),
    recipeKey: String(item?.recipe_key || '').trim(),
    recipeLabel: String(item?.recipe_label || '').trim(),
    capabilityKeys: Array.isArray(item?.capability_keys)
      ? item.capability_keys.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    triggerSource: typeof item?.trigger_source === 'string' ? item.trigger_source : 'manual',
    skillId: typeof item?.skill_id === 'string' ? item.skill_id : null,
    skillSlug: typeof item?.skill_slug === 'string' ? item.skill_slug : null,
    status: typeof item?.status === 'string' ? item.status : 'pending',
    createdAt: typeof item?.created_at === 'string' ? item.created_at : '',
    startedAt: typeof item?.started_at === 'string' ? item.started_at : null,
    finishedAt: typeof item?.finished_at === 'string' ? item.finished_at : null,
    logs: Array.isArray(item?.logs) ? item.logs.map((value) => String(value || '')) : [],
    error: typeof item?.error === 'string' ? item.error : null,
    requiresRestart: Boolean(item?.requires_restart),
    requiresRebuild: Boolean(item?.requires_rebuild ?? true),
    persistenceMode: typeof item?.persistence_mode === 'string' ? item.persistence_mode : 'runtime_only',
  }
}

export async function getRemoteEnvironmentOverview(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/overview`)
  return mapRemoteEnvironmentOverview(data)
}

export async function listRemoteEnvironmentRecipes(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/recipes`)
  return Array.isArray(data)
    ? data.map((item) => mapRemoteEnvironmentRecipe(item)).filter((item) => item.recipeKey)
    : []
}

export async function diagnoseRemoteEnvironment(instanceId, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/diagnose`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      skill_id: payload?.skillId ?? null,
      skill_slug: payload?.skillSlug ?? null,
    }),
  })
  return mapRemoteEnvironmentDiagnosis(data)
}

export async function createRemoteEnvironmentTask(instanceId, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/tasks`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      recipe_key: String(payload?.recipeKey || '').trim(),
      trigger_source: String(payload?.triggerSource || 'manual').trim() || 'manual',
      skill_id: payload?.skillId ?? null,
      skill_slug: payload?.skillSlug ?? null,
    }),
  })
  return mapRemoteEnvironmentTask(data)
}

export async function listRemoteEnvironmentTasks(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/tasks`)
  return Array.isArray(data)
    ? data.map((item) => mapRemoteEnvironmentTask(item)).filter((item) => item.id)
    : []
}

export async function getRemoteEnvironmentTask(instanceId, taskId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedTaskId = String(taskId || '').trim()
  if (!normalizedTaskId) {
    throw new Error('环境任务标识无效')
  }
  const data = await fetchJson(`/api/v1/shells/openclaw/${normalizedInstanceId}/environment/tasks/${encodeURIComponent(normalizedTaskId)}`)
  return mapRemoteEnvironmentTask(data)
}

export async function listRemoteAppSkills(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(`/api/v1/openclaw/${normalizedInstanceId}/app-skills`)
  return {
    root: typeof data?.root === 'string' ? data.root : '/app/skills',
    rootExists: Boolean(data?.root_exists),
    roots: Array.isArray(data?.roots)
      ? data.roots
          .map((item) => ({
            scope: String(item?.scope || '').trim() || 'bundled',
            path: String(item?.path || '').trim(),
            exists: Boolean(item?.exists),
          }))
          .filter((item) => item.path)
      : [],
    entries: Array.isArray(data?.entries)
      ? data.entries
          .map((item) => ({
            slug: String(item?.slug || '').trim(),
            path: String(item?.path || '').trim(),
            updatedAt: item?.updated_at ?? null,
            description: typeof item?.description === 'string' ? item.description : null,
            scope: String(item?.scope || '').trim() || 'bundled',
            sourceRoot: typeof item?.source_root === 'string' ? item.source_root : null,
          }))
          .filter((item) => item.slug && item.path)
      : [],
  }
}

function mapRemoteSkillRoot(item) {
  return {
    scope: String(item?.scope || '').trim() || 'bundled',
    path: String(item?.path || '').trim(),
    exists: Boolean(item?.exists),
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
    description: typeof item?.description === 'string' ? item.description : null,
    scope: String(item?.scope || '').trim() || 'bundled',
    sourceRoot: typeof item?.source_root === 'string' ? item.source_root : null,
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
        `The connected backend at ${serverUrl || 'unknown server'} does not expose the runtime-skills endpoint yet. Upgrade soulstore-core and retry.`,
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
    roots: Array.isArray(data?.roots)
      ? data.roots
          .map((item) => mapRemoteSkillRoot(item))
          .filter((item) => item.path)
      : [],
    currentAgentId:
      typeof data?.current_agent_id === 'string' && data.current_agent_id.trim()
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

function normalizeRemoteFileVersionToken(value) {
  return typeof value === 'string' && value.trim() ? value.trim() : null
}

function normalizeRemoteFileTimestamp(value) {
  return typeof value === 'string' && value.trim() ? value.trim() : null
}

function mapRemoteTextFilePayload(data, relativePath, fallbackContentType = null) {
  const content = typeof data?.content === 'string' ? data.content : ''
  const size = Number.isFinite(Number(data?.size)) ? Number(data.size) : content.length
  return {
    kind: guessPreviewKindFromPath(relativePath),
    size,
    content,
    contentType:
      typeof data?.content_type === 'string' && data.content_type.trim()
        ? data.content_type
        : fallbackContentType,
    updatedAt: normalizeRemoteFileTimestamp(data?.updated_at),
    versionToken: normalizeRemoteFileVersionToken(data?.version_token),
  }
}

function mapRemoteFileConflictResult(detail) {
  const errorCode =
    typeof detail?.error_code === 'string' && detail.error_code.trim()
      ? detail.error_code.trim()
      : null
  if (errorCode !== 'remote_file_conflict') {
    return null
  }
  return {
    ok: false,
    conflict: true,
    detail:
      typeof detail?.detail === 'string' && detail.detail.trim()
        ? detail.detail.trim()
        : '远程文件已发生变更',
    errorCode,
    currentVersionToken: normalizeRemoteFileVersionToken(detail?.current_version_token),
    remoteUpdatedAt: normalizeRemoteFileTimestamp(detail?.remote_updated_at),
    remoteSize: Number.isFinite(Number(detail?.remote_size)) ? Number(detail.remote_size) : null,
    canForce: detail?.can_force !== false,
  }
}

function isJsonContentType(contentType) {
  return /\bapplication\/json\b/i.test(String(contentType || ''))
}

async function readRemoteFileImpl(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}?include_meta=true`,
  )
  if (!response.ok) {
    const detail = await readJsonResponse(response)
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  const contentType = response.headers.get('content-type') || 'text/plain'
  if (isJsonContentType(contentType)) {
    const detail = await readJsonResponse(response)
    if (detail && typeof detail === 'object' && typeof detail.content === 'string') {
      return mapRemoteTextFilePayload(detail, relativePath, contentType)
    }
  }
  const previewKind = guessPreviewKindFromPath(relativePath)
  const resolvedBinaryKind = resolveBinaryPreviewKind(previewKind, contentType)

  if (resolvedBinaryKind) {
    const declaredSize = Number(response.headers.get('content-length') || 0)
    if (
      (resolvedBinaryKind === 'audio' || resolvedBinaryKind === 'video') &&
      declaredSize > MEDIA_PREVIEW_LIMITS[resolvedBinaryKind]
    ) {
      return createTooLargePreview(resolvedBinaryKind, declaredSize, relativePath, contentType)
    }
    const buffer = Buffer.from(await response.arrayBuffer())
    if (
      (resolvedBinaryKind === 'audio' || resolvedBinaryKind === 'video') &&
      buffer.length > MEDIA_PREVIEW_LIMITS[resolvedBinaryKind]
    ) {
      return createTooLargePreview(resolvedBinaryKind, buffer.length, relativePath, contentType)
    }
    const mimeType = inferBinaryPreviewMimeType(relativePath, resolvedBinaryKind, contentType)
    return {
      kind: resolvedBinaryKind,
      size: buffer.length,
      mimeType,
      dataUrl: `data:${mimeType};base64,${buffer.toString('base64')}`,
      previewState: 'ready',
    }
  }
  const text = await response.text()
  return {
    kind: previewKind,
    size: text.length,
    content: text,
    contentType,
    updatedAt: null,
    versionToken: null,
  }
}

async function writeRemoteFileImpl(instanceId, relativePath, content, options = undefined) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const shouldUseStructuredWrite = Boolean(
    options && (
      Object.prototype.hasOwnProperty.call(options, 'baseVersionToken')
      || Object.prototype.hasOwnProperty.call(options, 'force')
      || Object.prototype.hasOwnProperty.call(options, 'captureConflict')
    ),
  )
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(relativePath)}`,
    shouldUseStructuredWrite
      ? {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            content,
            base_version_token: normalizeRemoteFileVersionToken(options?.baseVersionToken),
            force: Boolean(options?.force),
          }),
        }
      : {
          method: 'PUT',
          headers: {
            'Content-Type': 'text/plain',
          },
          body: content,
        },
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    const conflictResult = mapRemoteFileConflictResult(detail)
    if (conflictResult && options?.captureConflict) {
      return conflictResult
    }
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
  })
  return {
    ok: true,
    path: typeof detail?.path === 'string' && detail.path.trim() ? detail.path : relativePath,
    size: Number.isFinite(Number(detail?.size)) ? Number(detail.size) : undefined,
    updatedAt: normalizeRemoteFileTimestamp(detail?.updated_at),
    versionToken: normalizeRemoteFileVersionToken(detail?.version_token),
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
  return readRemoteFileImpl(instanceId, relativePath)
}

export async function writeRemoteFile(instanceId, relativePath, content, options) {
  return writeRemoteFileImpl(instanceId, relativePath, content, options)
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
  const workspace = await ensureWorkspaceForCurrentCloudSession(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_delete_file',
    summary: 'Remote file deleted',
    target: relativePath,
    status: 'completed',
  })
  return { ok: true }
}

export async function uploadRemoteFiles(instanceId, localPaths, targetDir = '', options = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedLocalPaths = Array.isArray(localPaths)
    ? localPaths.map((item) => String(item || '').trim()).filter(Boolean)
    : []
  if (!normalizedLocalPaths.length) {
    return { ok: true, uploaded: [] }
  }

  const stats = await Promise.all(normalizedLocalPaths.map((localPath) => fs.stat(localPath)))
  const totalBytes = stats.reduce((sum, stat) => sum + Math.max(0, Number(stat.size || 0)), 0)
  const fileCount = normalizedLocalPaths.length
  const uploaded = []
  let completedBytes = 0
  let completedCount = 0
  let lastProgressAt = 0

  function emitProgress(payload = {}, force = false) {
    if (typeof options.onProgress !== 'function') return
    const now = Date.now()
    if (!force && now - lastProgressAt < 48) return
    lastProgressAt = now
    const nextUploadedBytes = Number(payload.uploadedBytes ?? completedBytes)
    options.onProgress({
      phase: payload.phase || 'uploading',
      progress: normalizeUploadProgress(
        Number(payload.progress ?? (totalBytes > 0 ? nextUploadedBytes / totalBytes : completedCount / fileCount)),
      ),
      uploadedBytes: nextUploadedBytes,
      totalBytes,
      completedCount: Number(payload.completedCount ?? completedCount),
      fileCount,
      targetPath: payload.targetPath ? String(payload.targetPath) : null,
    })
  }

  emitProgress({ phase: 'uploading', uploadedBytes: 0, completedCount: 0 }, true)

  for (let index = 0; index < normalizedLocalPaths.length; index += 1) {
    const localPath = normalizedLocalPaths[index]
    const fileStat = stats[index]
    const filename = path.basename(localPath)
    const targetPath = [targetDir, filename].filter(Boolean).join('/').replace(/^\/+/, '')
    const fileSize = Math.max(0, Number(fileStat?.size || 0))
    let fileUploadedBytes = 0
    const bodyFactory = createRetriableFileUploadBodyFactory({
      localPath,
      signal: options.signal,
      onChunk: (chunk) => {
        fileUploadedBytes += chunk.length
        emitProgress(
          {
            phase: 'uploading',
            uploadedBytes: completedBytes + fileUploadedBytes,
            targetPath,
            completedCount,
          },
          false,
        )
      },
    })

    try {
      const response = await authorizedFetch(
        `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(targetPath)}`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/octet-stream',
            'Content-Length': String(fileSize),
          },
          bodyFactory: () => {
            fileUploadedBytes = 0
            return bodyFactory()
          },
          duplex: 'half',
          signal: options.signal,
        },
      )
      const detail = await readJsonResponse(response)
      if (!response.ok) {
        throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
      }
    } finally {
      fileUploadedBytes = Math.min(fileUploadedBytes, fileSize)
    }

    completedBytes += fileSize
    completedCount += 1
    uploaded.push(targetPath)
    emitProgress(
      {
        phase: completedCount === fileCount ? 'finalizing' : 'uploading',
        uploadedBytes: completedBytes,
        completedCount,
        targetPath,
      },
      true,
    )
  }

  emitProgress(
    {
      phase: 'finalizing',
      uploadedBytes: totalBytes,
      completedCount,
      progress: 1,
    },
    true,
  )

  return { ok: true, uploaded }
}

export async function startRemoteFileUpload(instanceId, localPaths, targetDir = '') {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const uploadId = randomUUID()
  const controller = new AbortController()
  const promise = (async () => {
    try {
      const result = await uploadRemoteFiles(normalizedInstanceId, localPaths, targetDir, {
        signal: controller.signal,
        onProgress: (payload) => {
          broadcastRemoteUploadStatus(normalizedInstanceId, uploadId, payload)
        },
      })
      broadcastRemoteUploadStatus(normalizedInstanceId, uploadId, {
        phase: 'completed',
        progress: 1,
        completedCount: result.uploaded.length,
        fileCount: result.uploaded.length,
        uploaded: result.uploaded,
      })
      return result
    } catch (error) {
      if (controller.signal.aborted) {
        broadcastRemoteUploadStatus(normalizedInstanceId, uploadId, {
          phase: 'canceled',
        })
      } else {
        broadcastRemoteUploadStatus(normalizedInstanceId, uploadId, {
          phase: 'error',
          error: error instanceof Error ? error.message : '上传失败',
        })
      }
      throw error
    } finally {
      remoteUploadEntries.delete(uploadId)
    }
  })()

  remoteUploadEntries.set(uploadId, {
    controller,
    promise,
  })

  return { uploadId }
}

export async function waitForRemoteFileUpload(uploadId) {
  const entry = remoteUploadEntries.get(String(uploadId || '').trim())
  if (!entry) {
    throw new Error('上传任务不存在或已结束')
  }
  return entry.promise
}

export async function cancelRemoteFileUpload(uploadId) {
  const entry = remoteUploadEntries.get(String(uploadId || '').trim())
  if (!entry) {
    return { ok: true }
  }
  entry.controller.abort()
  return { ok: true }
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

export async function getRemoteOfficeConfig(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/office/config/${encodePath(relativePath)}`,
  )
  const detail = await readJsonResponse(response)
  if (!response.ok) {
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }
  return {
    mode: detail?.mode === 'online' ? 'online' : 'fallback',
    docsBaseUrl: typeof detail?.docsBaseUrl === 'string' && detail.docsBaseUrl.trim()
      ? detail.docsBaseUrl.trim()
      : null,
    config: detail?.config && typeof detail.config === 'object' ? detail.config : null,
    fallbackReason: typeof detail?.fallbackReason === 'string' && detail.fallbackReason.trim()
      ? detail.fallbackReason.trim()
      : null,
  }
}

export async function forceSaveRemoteOfficeDocument(instanceId, relativePath, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(
    `/api/v1/openclaw/${normalizedInstanceId}/office/forcesave/${encodePath(relativePath)}`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        document_key:
          typeof payload?.documentKey === 'string' && payload.documentKey.trim()
            ? payload.documentKey.trim()
            : null,
      }),
    },
  )
  return {
    ok: true,
    status: data?.status === 'no_changes' ? 'no_changes' : 'saved',
    callbackStatus: Number.isFinite(Number(data?.callbackStatus))
      ? Number(data.callbackStatus)
      : null,
  }
}

export async function listRemoteInstanceModels(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const data = await fetchJson(
    `/api/v1/models/instances/${encodeURIComponent(normalizedInstanceId)}/models`,
  )
  return Array.isArray(data) ? data.map((item) => mapRemoteInstanceModelBinding(item)) : []
}

export async function listRemoteChatSessions(instanceId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const workspace = await ensureWorkspaceForCurrentCloudSession(normalizedInstanceId)
  const data = await fetchJson(
    `/api/v1/chat/sessions?instance_id=${encodeURIComponent(normalizedInstanceId)}`,
  )
  const syncedAt = new Date().toISOString()
  const payloads = data.map((item) => ({
    sessionId: `remote:${normalizedInstanceId}:${item.session_key}`,
    backendSessionKey: item.session_key,
    title: item.title || item.first_message || '远程会话',
    model: item.model || null,
    createdAt: item.last_message_at || new Date().toISOString(),
    updatedAt: item.last_message_at || new Date().toISOString(),
    summaryFingerprint: buildRemoteSessionSummaryFingerprint({
      title: item.title || null,
      model: item.model || null,
      messageCount: item.message_count || 0,
      lastMessageAt: item.last_message_at || null,
      totalTokens: item.total_tokens || 0,
    }),
    syncedAt,
  }))
  await syncRemoteSessionsToState(workspace.workspaceId, payloads)
  return data.map((item) => ({
    sessionKey: item.session_key,
    title: item.title || null,
    model: item.model || null,
    messageCount: item.message_count || 0,
    lastMessageAt: item.last_message_at || null,
    firstMessage: item.first_message || null,
    totalTokens: item.total_tokens || 0,
    summaryFingerprint: buildRemoteSessionSummaryFingerprint({
      title: item.title || null,
      model: item.model || null,
      messageCount: item.message_count || 0,
      lastMessageAt: item.last_message_at || null,
      totalTokens: item.total_tokens || 0,
    }),
  }))
}

export async function listRemoteChatMessages(instanceId, sessionKey, options = {}) {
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

  const searchParams = new URLSearchParams({
    instance_id: normalizedInstanceId,
    session_key: sessionKey,
    limit: String(options.limit || 50),
  })
  if (options.beforeMessageId) {
    searchParams.set('before_id', String(options.beforeMessageId))
  }
  if (options.afterMessageId) {
    searchParams.set('after_id', String(options.afterMessageId))
  }
  const data = await fetchJson(`/api/v1/chat/messages?${searchParams.toString()}`)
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
  await updateSessionRemoteCacheMeta(session.sessionId, {
    remoteWorkspaceScopeKey: buildRemoteWorkspaceScopeKey(workspace),
    remoteSummaryFingerprint:
      typeof options.summaryFingerprint === 'string' && options.summaryFingerprint.trim()
        ? options.summaryFingerprint.trim()
        : sessionRecord?.remoteSummaryFingerprint || null,
    lastRemoteMessagesSyncedAt: new Date().toISOString(),
    remoteCacheStatus: 'fresh',
  })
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
    reasoningLevel: payload.reasoningLevel || null,
    verboseLevel: payload.verboseLevel || null,
  })
  const response = await fetchJson('/api/v1/chat/send', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      instance_id: normalizedInstanceId,
      session_key: payload.sessionKey,
      message: payload.message,
      model: payload.model || undefined,
      thinking: payload.thinking || undefined,
      reasoning_level: payload.reasoningLevel || undefined,
      verbose_level: payload.verboseLevel || undefined,
      client_capabilities: buildDefaultDesktopChatClientCapabilities(payload.clientCapabilities || null),
      attachments: payload.attachments?.map((item) => ({
        type: item.type,
        path: item.path,
        name: item.name,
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

export async function updateRemoteChatSession(instanceId, sessionKey, patch = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const payload = {}
  if (typeof patch?.title === 'string') {
    payload.title = patch.title
  } else if (patch?.title === null) {
    payload.title = null
  }
  if (typeof patch?.model === 'string') {
    payload.model = patch.model
  } else if (patch?.model === null) {
    payload.model = null
  }
  const data = await fetchJson(
    `/api/v1/chat/sessions/${encodeURIComponent(sessionKey)}?instance_id=${encodeURIComponent(normalizedInstanceId)}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
    },
  )
  return {
    sessionKey: data?.session_key || sessionKey,
    title: typeof data?.title === 'string' ? data.title : null,
    model: typeof data?.model === 'string' ? data.model : null,
  }
}

export async function renameRemoteChatSession(instanceId, sessionKey, title) {
  await updateRemoteChatSession(instanceId, sessionKey, { title })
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
            } else if (currentEvent === 'chat.status') {
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'status',
                payload,
              })
            } else if (currentEvent === 'chat.tool') {
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'tool',
                payload,
              })
            } else if (currentEvent === 'chat.reasoning') {
              broadcastEvent({
                channelId,
                instanceId: normalizedInstanceId,
                sessionKey,
                type: 'reasoning',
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

export async function updateRemoteRuntimeSkill(instanceId, slug, payload) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedSlug = String(slug || '').trim()
  if (!normalizedSlug) {
    throw new Error('Runtime skill slug is required')
  }
  const result = await fetchJson(
    `/api/v1/openclaw/${normalizedInstanceId}/runtime-skills/${encodeURIComponent(normalizedSlug)}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload || {}),
    },
  )
  const workspace = await ensureWorkspaceForCurrentCloudSession(instanceId)
  await upsertActionRecord({
    workspaceId: workspace.workspaceId,
    scope: 'remote',
    actionType: 'remote_runtime_skill_update',
    summary: 'Updated remote runtime skill state',
    target: normalizedSlug,
    status: 'completed',
  })
  return mapRemoteRuntimeSkillEntry(result)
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

function mapRemoteCronJob(item) {
  return {
    id: String(item?.id || ''),
    name: String(item?.name || item?.title || item?.id || '未命名任务'),
    description: typeof item?.description === 'string' ? item.description : null,
    enabled: typeof item?.enabled === 'boolean' ? item.enabled : item?.enabled ?? null,
    scheduleType: item?.schedule_type ?? item?.scheduleType ?? null,
    scheduleValue: item?.schedule_value ?? item?.scheduleValue ?? null,
    scheduleLabel: item?.schedule_label ?? item?.scheduleLabel ?? null,
    timezone: item?.timezone ?? null,
    nextRunAt: item?.next_run_at ?? item?.nextRunAt ?? null,
    lastRunAt: item?.last_run_at ?? item?.lastRunAt ?? null,
    lastRunStatus: item?.last_run_status ?? item?.lastRunStatus ?? null,
    lastRunError: item?.last_run_error ?? item?.lastRunError ?? null,
    sessionTarget: item?.session_target ?? item?.sessionTarget ?? null,
    deliveryType: item?.delivery_type ?? item?.deliveryType ?? null,
    sourceSessionKey: item?.source_session_key ?? item?.sourceSessionKey ?? null,
    sourceSessionId: item?.source_session_id ?? item?.sourceSessionId ?? null,
    agentId: item?.agent_id ?? item?.agentId ?? null,
    createdAt: item?.created_at ?? item?.createdAt ?? null,
    updatedAt: item?.updated_at ?? item?.updatedAt ?? null,
    raw: item?.raw && typeof item.raw === 'object' ? item.raw : {},
  }
}

function mapRemoteCronRun(item) {
  return {
    id: String(item?.id || ''),
    jobId: item?.job_id ?? item?.jobId ?? null,
    jobName: item?.job_name ?? item?.jobName ?? null,
    triggeredAt: item?.triggered_at ?? item?.triggeredAt ?? null,
    startedAt: item?.started_at ?? item?.startedAt ?? null,
    finishedAt: item?.finished_at ?? item?.finishedAt ?? null,
    status: item?.status ?? null,
    durationMs: typeof item?.duration_ms === 'number' ? item.duration_ms : item?.durationMs ?? null,
    deliveryStatus: item?.delivery_status ?? item?.deliveryStatus ?? null,
    errorMessage: item?.error_message ?? item?.errorMessage ?? null,
    source: item?.source ?? null,
    raw: item?.raw && typeof item.raw === 'object' ? item.raw : {},
  }
}

export async function listRemoteCronJobs(instanceId, params = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const query = new URLSearchParams()
  if (typeof params?.refreshStatus === 'boolean') {
    query.set('refresh_status', String(params.refreshStatus))
  }
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const data = unwrapRemoteCollectionItems(
    await fetchJson(`/api/v1/openclaw/${normalizedInstanceId}/cron/jobs${suffix}`),
  )
  return data.map((item) => mapRemoteCronJob(item))
}

export async function getRemoteCronJob(instanceId, jobId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedJobId = encodeURIComponent(String(jobId || '').trim())
  const data = await fetchJson(`/api/v1/openclaw/${normalizedInstanceId}/cron/jobs/${normalizedJobId}`)
  return mapRemoteCronJob(data)
}

export async function updateRemoteCronJob(instanceId, jobId, payload = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedJobId = encodeURIComponent(String(jobId || '').trim())
  const body = {
    name: payload.name,
    description: payload.description,
    enabled: payload.enabled,
    schedule_type: payload.scheduleType,
    schedule_value: payload.scheduleValue,
    timezone: payload.timezone,
    session_target: payload.sessionTarget,
    delivery: payload.delivery,
    raw_patch: payload.rawPatch,
  }
  const result = await fetchJson(`/api/v1/openclaw/${normalizedInstanceId}/cron/jobs/${normalizedJobId}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
  })
  await recordRemoteAction(instanceId, {
    actionType: 'remote_cron_update',
    summary: '已更新远程定时任务',
    target: decodeURIComponent(normalizedJobId),
    status: 'completed',
  })
  return mapRemoteCronJob(result)
}

export async function runRemoteCronJob(instanceId, jobId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedJobId = encodeURIComponent(String(jobId || '').trim())
  const result = await fetchJson(`/api/v1/openclaw/${normalizedInstanceId}/cron/jobs/${normalizedJobId}/run`, {
    method: 'POST',
  })
  await recordRemoteAction(instanceId, {
    actionType: 'remote_cron_run',
    summary: '已触发远程定时任务',
    target: decodeURIComponent(normalizedJobId),
    status: 'completed',
  })
  return {
    ok: Boolean(result?.ok ?? true),
    jobId: result?.job_id ?? result?.jobId ?? decodeURIComponent(normalizedJobId),
    runId: result?.run_id ?? result?.runId ?? null,
    detail: result?.detail ?? null,
    raw: result?.raw && typeof result.raw === 'object' ? result.raw : {},
  }
}

export async function deleteRemoteCronJob(instanceId, jobId) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedJobId = encodeURIComponent(String(jobId || '').trim())
  await fetchJson(`/api/v1/openclaw/${normalizedInstanceId}/cron/jobs/${normalizedJobId}`, {
    method: 'DELETE',
  })
  await recordRemoteAction(instanceId, {
    actionType: 'remote_cron_delete',
    summary: '已删除远程定时任务',
    target: decodeURIComponent(normalizedJobId),
    status: 'completed',
  })
  return { ok: true }
}

export async function listRemoteCronRuns(instanceId, params = {}) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const query = new URLSearchParams()
  if (params?.jobId) query.set('job_id', params.jobId)
  if (params?.limit) query.set('limit', String(params.limit))
  const suffix = query.toString() ? `?${query.toString()}` : ''
  const data = unwrapRemoteCollectionItems(
    await fetchJson(`/api/v1/openclaw/${normalizedInstanceId}/cron/runs${suffix}`),
  )
  return data.map((item) => mapRemoteCronRun(item))
}

export async function fetchRemoteFileAsset(instanceId, relativePath) {
  const normalizedInstanceId = requireInstanceId(instanceId)
  const normalizedRelativePath = String(relativePath || '')
    .replace(/\\/g, '/')
    .replace(/^\/+/, '')
  if (!normalizedRelativePath) {
    throw new Error('远程文件路径无效')
  }

  const response = await authorizedFetch(
    `/api/v1/openclaw/${normalizedInstanceId}/files/${encodePath(normalizedRelativePath)}`,
  )
  if (!response.ok) {
    const detail = await readJsonResponse(response)
    throw new Error(mapHttpError(response.status, detail?.detail || formatErrorDetail(detail)))
  }

  return {
    buffer: Buffer.from(await response.arrayBuffer()),
    contentType: response.headers.get('content-type') || 'application/octet-stream',
  }
}
