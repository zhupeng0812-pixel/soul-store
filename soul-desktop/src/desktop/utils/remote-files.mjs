/**
 * @param {string | null | undefined} value
 */
function lastPathSegment(value) {
  const normalized = String(value || '').replace(/\\/g, '/')
  const parts = normalized.split('/').filter(Boolean)
  return parts.at(-1) || normalized
}

/**
 * @param {string | null | undefined} path
 */
function normalizeRemoteWorkspacePath(path) {
  return String(path || '').replace(/^\/+/, '').replace(/\/+$/g, '')
}

/**
 * @param {string | { path?: string | null, name?: string | null } | null | undefined} entry
 */
export function normalizeRemoteRootEntry(entry) {
  const rawPath = typeof entry === 'string' ? entry : entry?.path || entry?.name || ''
  const name = typeof entry === 'string' ? lastPathSegment(entry) : String(entry?.name || lastPathSegment(rawPath))
  return {
    name,
    path: name,
    isDir: true,
    size: 0,
  }
}

/**
 * @param {string | null | undefined} path
 * @param {string | null | undefined} [hiddenRootKey]
 */
export function toDisplayRemoteWorkspacePath(path, hiddenRootKey = null) {
  const normalizedPath = normalizeRemoteWorkspacePath(path)
  if (!normalizedPath || !hiddenRootKey) return normalizedPath
  if (normalizedPath === hiddenRootKey) return ''
  if (normalizedPath.startsWith(`${hiddenRootKey}/`)) {
    return normalizedPath.slice(hiddenRootKey.length + 1)
  }
  return normalizedPath
}

/**
 * @param {string | null | undefined} path
 * @param {string | null | undefined} [hiddenRootKey]
 * @param {{ allowRoot?: boolean }} [options]
 */
export function toActualRemoteWorkspacePath(path, hiddenRootKey = null, options = {}) {
  const normalizedPath = normalizeRemoteWorkspacePath(path)
  if (!hiddenRootKey) {
    return normalizedPath
  }
  if (!normalizedPath) {
    return options.allowRoot ? hiddenRootKey : ''
  }
  if (normalizedPath === hiddenRootKey || normalizedPath.startsWith(`${hiddenRootKey}/`)) {
    return normalizedPath
  }
  return `${hiddenRootKey}/${normalizedPath}`
}
