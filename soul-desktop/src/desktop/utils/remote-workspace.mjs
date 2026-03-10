export function deriveRemoteUploadDir(entry, fallbackRoot = '') {
  if (!entry) return String(fallbackRoot || '')
  if (entry.isDir) return entry.relativePath || String(fallbackRoot || '')
  const parts = String(entry.relativePath || '')
    .split('/')
    .filter(Boolean)
  parts.pop()
  return parts.join('/')
}

export function normalizeRemoteInstanceId(instanceId) {
  return String(instanceId || '')
    .trim()
    .replace(/^urn:uuid:/i, '')
    .replace(/^\$+/, '')
}

export function shouldDisplayRemoteRequest(status) {
  return (
    status === 'pending_review' ||
    status === 'approved' ||
    status === 'provisioning' ||
    status === 'failed' ||
    status === 'rejected' ||
    status === 'cancelled'
  )
}

export function resolveRemoteSessionKey(initialSessionId, sessions = []) {
  if (!initialSessionId) return ''
  const matched = sessions.find((item) => item.sessionId === initialSessionId)
  return matched?.backendSessionKey || ''
}

export function resolveRemoteSessionId(sessionKey, sessions = []) {
  if (!sessionKey) return null
  return sessions.find((item) => item.backendSessionKey === sessionKey)?.sessionId || null
}

export function isFatalRemoteWorkspaceError(errorLike) {
  const message = String(errorLike || '')
  return (
    message.includes('没有权限') ||
    message.includes('不可见') ||
    message.includes('不存在')
  )
}
