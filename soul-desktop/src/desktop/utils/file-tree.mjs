export function deriveInitialExpandedKeys(entries = [], currentKeys = []) {
  const normalizedCurrentKeys = [...new Set((currentKeys || []).map(String).filter(Boolean))]

  if (normalizedCurrentKeys.length) {
    return normalizedCurrentKeys
  }

  if (!Array.isArray(entries) || entries.length !== 1) {
    return normalizedCurrentKeys
  }

  const [entry] = entries
  if (!entry?.isDir) {
    return normalizedCurrentKeys
  }

  const key = String(entry.key || entry.relativePath || '').trim()
  return key ? [key] : normalizedCurrentKeys
}
