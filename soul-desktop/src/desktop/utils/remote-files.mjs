function lastPathSegment(value) {
  const normalized = String(value || '').replace(/\\/g, '/')
  const parts = normalized.split('/').filter(Boolean)
  return parts.at(-1) || normalized
}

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
