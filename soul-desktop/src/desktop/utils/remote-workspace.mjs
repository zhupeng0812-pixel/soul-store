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

export function unwrapRemoteCollectionItems(payload) {
  if (Array.isArray(payload)) {
    return payload
  }
  if (!payload || typeof payload !== 'object') {
    return []
  }

  if (Array.isArray(payload.items)) {
    return payload.items
  }
  if (Array.isArray(payload.results)) {
    return payload.results
  }
  if (Array.isArray(payload.data)) {
    return payload.data
  }

  return []
}

export function unwrapRemoteCollectionTotal(payload) {
  if (Array.isArray(payload)) {
    return payload.length
  }
  if (!payload || typeof payload !== 'object') {
    return 0
  }
  if (typeof payload.total === 'number' && Number.isFinite(payload.total)) {
    return Math.max(0, payload.total)
  }
  return unwrapRemoteCollectionItems(payload).length
}

export function normalizeRemoteServerOrigin(serverOrigin) {
  return String(serverOrigin || '').trim().replace(/\/+$/, '')
}

export function matchesRemoteWorkspaceSession(workspace, session = {}) {
  if (!workspace || workspace.workspaceType !== 'remote_shell') {
    return false
  }

  const targetServerOrigin = normalizeRemoteServerOrigin(session.serverOrigin)
  const workspaceServerOrigin = normalizeRemoteServerOrigin(workspace.serverOrigin)
  if (
    targetServerOrigin &&
    workspaceServerOrigin &&
    workspaceServerOrigin !== targetServerOrigin
  ) {
    return false
  }

  const targetAccountId = String(session.accountId || '').trim()
  const workspaceAccountId = String(workspace.accountId || '').trim()
  if (targetAccountId && workspaceAccountId && workspaceAccountId !== targetAccountId) {
    return false
  }

  return true
}

export function findRemoteWorkspaceForSession(workspaces, instanceId, session = {}) {
  const normalizedInstanceId = normalizeRemoteInstanceId(instanceId)
  if (!normalizedInstanceId || !Array.isArray(workspaces)) {
    return null
  }

  return (
    workspaces.find(
      (item) =>
        item.workspaceType === 'remote_shell' &&
        normalizeRemoteInstanceId(item.remoteInstanceId) === normalizedInstanceId &&
        matchesRemoteWorkspaceSession(item, session),
    ) || null
  )
}

export function filterRemoteWorkspacesForSession(workspaces, session = {}) {
  if (!Array.isArray(workspaces)) {
    return []
  }
  return workspaces.filter((item) => matchesRemoteWorkspaceSession(item, session))
}

export function describeRemoteWorkspaceSessionMismatch(workspace, session = {}) {
  if (!workspace) return ''

  const targetServerOrigin = normalizeRemoteServerOrigin(session.serverOrigin)
  const workspaceServerOrigin = normalizeRemoteServerOrigin(workspace.serverOrigin)
  if (
    targetServerOrigin &&
    workspaceServerOrigin &&
    workspaceServerOrigin !== targetServerOrigin
  ) {
    return `当前云端已连接 ${targetServerOrigin}，但该远程工作区属于 ${workspaceServerOrigin}。请切换到对应服务地址后再试。`
  }

  const targetAccountId = String(session.accountId || '').trim()
  const workspaceAccountId = String(workspace.accountId || '').trim()
  if (targetAccountId && workspaceAccountId && workspaceAccountId !== targetAccountId) {
    return '当前云端账号与该远程工作区绑定账号不一致，请切换到对应账号后再试。'
  }

  return ''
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
    message.includes('\u4e0d\u5b58\u5728') ||
    message.includes('\u8be5\u8fdc\u7a0b\u5de5\u4f5c\u533a\u5c5e\u4e8e') ||
    message.includes('\u7ed1\u5b9a\u8d26\u53f7\u4e0d\u4e00\u81f4')
  )
}

export function shouldBypassSilentRemoteOfficeSaveError(errorLike, options = {}) {
  if (!options?.silent) return false
  return isFatalRemoteWorkspaceError(errorLike)
}
