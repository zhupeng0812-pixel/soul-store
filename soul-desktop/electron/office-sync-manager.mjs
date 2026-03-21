import { app } from 'electron'
import { spawn } from 'node:child_process'
import fs from 'node:fs/promises'
import path from 'node:path'
import { downloadRemoteFile, uploadRemoteFiles } from './cloud-manager.mjs'

const OFFICE_DOCUMENT_PATTERN = /\.(doc|docx|wps|wpt|xls|xlsx|xlsm|xlsb|ods|csv|et|ett|ppt|pptx|dps|dpt)$/i
const OFFICE_SYNC_INTERVAL_MS = 2500
const officeSyncSessions = new Map()

let broadcastEvent = null

function normalizeRelativePath(value) {
  return String(value || '').replace(/\\/g, '/').replace(/^\/+/, '')
}

function buildSessionKey(instanceId, relativePath) {
  return `${String(instanceId || '').trim()}::${normalizeRelativePath(relativePath)}`
}

function getTempDocumentPath(instanceId, relativePath) {
  const segments = normalizeRelativePath(relativePath)
    .split('/')
    .filter(Boolean)
    .map((segment) => segment.replace(/\.\./g, '__'))
  return path.join(app.getPath('temp'), 'soul-desktop', 'office-sync', String(instanceId || 'unknown'), ...segments)
}

function isOfficeDocumentPath(targetPath) {
  return OFFICE_DOCUMENT_PATTERN.test(String(targetPath || ''))
}

function getOnlyOfficeCandidates() {
  const envPath = String(process.env.ONLYOFFICE_DESKTOP_EDITOR_PATH || '').trim()
  const candidates = [
    envPath,
    path.join(process.env.ProgramFiles || '', 'ONLYOFFICE', 'DesktopEditors', 'DesktopEditors.exe'),
    path.join(process.env['ProgramFiles(x86)'] || '', 'ONLYOFFICE', 'DesktopEditors', 'DesktopEditors.exe'),
    path.join(process.env.LOCALAPPDATA || '', 'Programs', 'ONLYOFFICE', 'DesktopEditors', 'DesktopEditors.exe'),
  ].filter(Boolean)
  return [...new Set(candidates)]
}

async function resolveOnlyOfficeExecutable() {
  for (const candidate of getOnlyOfficeCandidates()) {
    try {
      const stat = await fs.stat(candidate)
      if (stat.isFile()) {
        return candidate
      }
    } catch {
      // Ignore missing candidates and keep probing.
    }
  }
  throw new Error(
    '未找到 ONLYOFFICE Desktop Editors。请安装桌面版，或设置 ONLYOFFICE_DESKTOP_EDITOR_PATH 指向 DesktopEditors.exe',
  )
}

function emitOfficeSyncEvent(session, phase, extra = {}) {
  if (typeof broadcastEvent !== 'function') return
  broadcastEvent({
    channelId: session.channelId,
    instanceId: session.instanceId,
    sessionKey: '',
    type: 'status',
    payload: {
      topic: 'office-sync',
      phase,
      relativePath: session.relativePath,
      localPath: session.localPath,
      syncedAt: session.lastSyncedAt || null,
      ...extra,
    },
  })
}

async function readSnapshot(localPath) {
  const stat = await fs.stat(localPath)
  return {
    size: stat.size,
    mtimeMs: Number(stat.mtimeMs || 0),
  }
}

function getTargetDirectory(relativePath) {
  const normalized = normalizeRelativePath(relativePath)
  if (!normalized.includes('/')) return ''
  return normalized.slice(0, normalized.lastIndexOf('/'))
}

async function syncRemoteCopy(session, options = {}) {
  const { force = false, reason = 'changed' } = options
  if (session.uploading) return false

  let snapshot
  try {
    snapshot = await readSnapshot(session.localPath)
  } catch (error) {
    emitOfficeSyncEvent(session, 'error', {
      error: error instanceof Error ? error.message : '读取本地副本失败',
    })
    return false
  }

  const changed =
    snapshot.mtimeMs !== session.lastUploadedSnapshot.mtimeMs ||
    snapshot.size !== session.lastUploadedSnapshot.size
  if (!force && !changed) return false

  session.uploading = true
  emitOfficeSyncEvent(session, 'uploading', { reason })
  try {
    await uploadRemoteFiles(session.instanceId, [session.localPath], getTargetDirectory(session.relativePath))
    session.lastUploadedSnapshot = snapshot
    session.lastSyncedAt = new Date().toISOString()
    session.finalSyncPending = false
    emitOfficeSyncEvent(session, 'synced', { reason, syncedAt: session.lastSyncedAt })
    if (session.closed) {
      stopOfficeSyncSession(session.key)
    }
    return true
  } catch (error) {
    session.finalSyncPending = session.finalSyncPending || force
    emitOfficeSyncEvent(session, 'error', {
      error: error instanceof Error ? error.message : '回传远程文档失败',
      reason,
    })
    return false
  } finally {
    session.uploading = false
  }
}

function stopOfficeSyncSession(sessionKey) {
  const session = officeSyncSessions.get(sessionKey)
  if (!session) return
  if (session.intervalId) {
    clearInterval(session.intervalId)
    session.intervalId = null
  }
  officeSyncSessions.delete(sessionKey)
}

function startOfficeSyncWatcher(session) {
  if (session.intervalId) return
  session.intervalId = setInterval(() => {
    void syncRemoteCopy(session, {
      force: session.finalSyncPending,
      reason: session.finalSyncPending ? 'finalize' : 'changed',
    })
  }, OFFICE_SYNC_INTERVAL_MS)
}

async function launchOnlyOffice(session) {
  const child = spawn(session.executablePath, [session.localPath], {
    stdio: 'ignore',
    windowsHide: true,
  })
  session.child = child
  child.once('error', (error) => {
    emitOfficeSyncEvent(session, 'error', {
      error: error instanceof Error ? error.message : '拉起 ONLYOFFICE 失败',
    })
  })
  child.once('exit', () => {
    session.child = null
    session.closed = true
    session.finalSyncPending = true
    void syncRemoteCopy(session, { force: true, reason: 'closed' })
  })
}

export function setOfficeSyncEventBroadcaster(fn) {
  broadcastEvent = fn
}

export async function openRemoteOfficeDocument(instanceId, relativePath) {
  const normalizedInstanceId = String(instanceId || '').trim()
  const normalizedRelativePath = normalizeRelativePath(relativePath)
  if (!normalizedInstanceId) {
    throw new Error('缺少远程实例 ID')
  }
  if (!normalizedRelativePath || !isOfficeDocumentPath(normalizedRelativePath)) {
    throw new Error('当前文件不是受支持的 Office 文档')
  }

  const sessionKey = buildSessionKey(normalizedInstanceId, normalizedRelativePath)
  const existing = officeSyncSessions.get(sessionKey)
  if (existing) {
    existing.closed = false
    existing.finalSyncPending = false
    await launchOnlyOffice(existing)
    emitOfficeSyncEvent(existing, 'opened', { reused: true })
    return {
      ok: true,
      channelId: existing.channelId,
      instanceId: existing.instanceId,
      relativePath: existing.relativePath,
      localPath: existing.localPath,
      executablePath: existing.executablePath,
      reused: true,
    }
  }

  const executablePath = await resolveOnlyOfficeExecutable()
  const localPath = getTempDocumentPath(normalizedInstanceId, normalizedRelativePath)
  await fs.mkdir(path.dirname(localPath), { recursive: true })
  await downloadRemoteFile(normalizedInstanceId, normalizedRelativePath, path.dirname(localPath))
  const initialSnapshot = await readSnapshot(localPath)
  const session = {
    key: sessionKey,
    channelId: `office-sync:${normalizedInstanceId}:${normalizedRelativePath}`,
    instanceId: normalizedInstanceId,
    relativePath: normalizedRelativePath,
    localPath,
    executablePath,
    lastUploadedSnapshot: initialSnapshot,
    lastSyncedAt: null,
    uploading: false,
    finalSyncPending: false,
    closed: false,
    child: null,
    intervalId: null,
  }
  officeSyncSessions.set(sessionKey, session)
  startOfficeSyncWatcher(session)
  await launchOnlyOffice(session)
  emitOfficeSyncEvent(session, 'opened', { reused: false })
  return {
    ok: true,
    channelId: session.channelId,
    instanceId: session.instanceId,
    relativePath: session.relativePath,
    localPath: session.localPath,
    executablePath: session.executablePath,
    reused: false,
  }
}

export async function disposeOfficeSyncSessions() {
  await Promise.all(
    [...officeSyncSessions.values()].map(async (session) => {
      session.closed = true
      session.finalSyncPending = true
      await syncRemoteCopy(session, { force: true, reason: 'shutdown' }).catch(() => {})
      stopOfficeSyncSession(session.key)
    }),
  )
}
