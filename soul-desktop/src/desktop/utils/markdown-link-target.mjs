function isSafeSegment(value) {
  return typeof value === 'string' && value.length > 0
}

export function stripMarkdownLinkFragment(target) {
  const value = String(target || '').trim()
  if (!value) return ''
  const hashIndex = value.indexOf('#')
  return hashIndex >= 0 ? value.slice(0, hashIndex) : value
}

export function resolveMarkdownWorkspacePath(basePath, target) {
  const rawTarget = stripMarkdownLinkFragment(target)
  if (!rawTarget) return null
  if (/^[a-z][a-z0-9+.-]*:/i.test(rawTarget)) return null
  if (rawTarget.startsWith('//')) return null

  const normalizedBase = String(basePath || '').replace(/\\/g, '/')
  const baseParts = normalizedBase.split('/').filter(isSafeSegment)
  if (baseParts.length > 0) {
    baseParts.pop()
  }

  const targetParts = rawTarget.replace(/\\/g, '/').split('/').filter((part) => part.length > 0)
  const parts = rawTarget.startsWith('/') ? [] : [...baseParts]
  for (const part of targetParts) {
    if (part === '.') continue
    if (part === '..') {
      if (parts.length > 0) parts.pop()
      continue
    }
    parts.push(part)
  }

  return parts.join('/')
}
