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

function normalizeRelativePath(value) {
  return normalizeString(value).replace(/^\/+|\/+$/g, '')
}

export function buildRemoteDirectoryCatalogFingerprint(items = []) {
  return JSON.stringify(
    [...items]
      .map((item) => ({
        relativePath: normalizeRelativePath(item?.relativePath),
        isDir: Boolean(item?.isDir),
        size: normalizeNumber(item?.size),
        previewKind: normalizeString(item?.previewKind),
      }))
      .sort((left, right) => left.relativePath.localeCompare(right.relativePath, 'zh-CN')),
  )
}

export function buildRemoteDirectoryScopeKey(input = {}) {
  const serverOrigin = normalizeServerOrigin(input.serverOrigin)
  const accountId = normalizeString(input.accountId)
  const workspaceId = normalizeString(input.workspaceId)
  const remoteInstanceId = normalizeString(input.remoteInstanceId)
  const relativePath = normalizeRelativePath(input.relativePath)
  if (!serverOrigin || !accountId || !workspaceId || !remoteInstanceId) {
    return null
  }
  return `${serverOrigin}::${accountId}::${workspaceId}::${remoteInstanceId}::${relativePath}`
}

export function normalizeRemoteDirectoryCatalogPath(value) {
  return normalizeRelativePath(value)
}
