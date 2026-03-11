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

export function normalizeDesktopErrorMessage(errorLike) {
  let message = errorLike instanceof Error ? errorLike.message : String(errorLike || '')
  const invokePrefix = message.match(/^Error invoking remote method '.*?':\s*(.*)$/s)

  if (invokePrefix?.[1]) {
    message = invokePrefix[1]
  }

  while (message.startsWith('Error: ')) {
    message = message.slice('Error: '.length)
  }

  return message.trim()
}

export function isRecoverableRemoteRequestListError(errorLike) {
  const message = normalizeDesktopErrorMessage(errorLike)
  const lowerMessage = message.toLowerCase()

  return (
    message.includes('\u5f53\u524d\u8d26\u53f7\u4e0d\u53ef\u89c1') ||
    message.includes('\u8d44\u6e90\u4e0d\u5b58\u5728') ||
    lowerMessage.includes('not found')
  )
}

export function isFatalRemoteWorkspaceError(errorLike) {
  const message = normalizeDesktopErrorMessage(errorLike)
  return (
    message.includes('\u6ca1\u6709\u6743\u9650') ||
    message.includes('\u4e0d\u53ef\u89c1') ||
    message.includes('\u4e0d\u5b58\u5728')
  )
}
