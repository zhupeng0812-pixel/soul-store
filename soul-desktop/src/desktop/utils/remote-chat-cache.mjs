function normalizeString(value) {
  return String(value || '').trim()
}

function normalizeNumber(value) {
  const parsed = Number(value || 0)
  return Number.isFinite(parsed) ? parsed : 0
}

function normalizeServerOrigin(value) {
  return normalizeString(value).replace(/\/+$/, '')
}

export function buildRemoteWorkspaceScopeKey(workspace = {}) {
  const serverOrigin = normalizeServerOrigin(workspace.serverOrigin)
  const accountId = normalizeString(workspace.accountId)
  const workspaceId = normalizeString(workspace.workspaceId)
  const remoteInstanceId = normalizeString(workspace.remoteInstanceId)
  if (!serverOrigin || !accountId || !workspaceId || !remoteInstanceId) {
    return null
  }
  return `${serverOrigin}::${accountId}::${workspaceId}::${remoteInstanceId}`
}

export function buildRemoteSessionSummaryFingerprint(summary = {}) {
  return JSON.stringify({
    title: normalizeString(summary.title),
    model: normalizeString(summary.model),
    messageCount: normalizeNumber(summary.messageCount),
    lastMessageAt: normalizeString(summary.lastMessageAt),
    totalTokens: normalizeNumber(summary.totalTokens),
  })
}

export function normalizeRemoteCacheStatus(value) {
  return value === 'fresh' || value === 'warm' || value === 'dirty' || value === 'error'
    ? value
    : 'warm'
}

export function resolveRemoteSessionCacheStatus({
  syncedFingerprint,
  latestFingerprint,
  lastRemoteMessagesSyncedAt,
  currentStatus,
} = {}) {
  const normalizedSyncedFingerprint = normalizeString(syncedFingerprint)
  const normalizedLatestFingerprint = normalizeString(latestFingerprint)
  if (normalizedSyncedFingerprint && normalizedLatestFingerprint) {
    return normalizedSyncedFingerprint === normalizedLatestFingerprint ? 'fresh' : 'dirty'
  }
  if (normalizedSyncedFingerprint && !normalizedLatestFingerprint) {
    return lastRemoteMessagesSyncedAt ? 'fresh' : normalizeRemoteCacheStatus(currentStatus)
  }
  return normalizeRemoteCacheStatus(currentStatus)
}
