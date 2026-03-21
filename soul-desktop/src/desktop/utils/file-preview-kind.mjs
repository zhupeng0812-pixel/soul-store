import { guessPreviewKindFromPath } from '../../../shared/file-language.mjs'

/**
 * @param {string | null | undefined} filePath
 * @returns {'markdown' | 'json' | 'csv' | null}
 */
function inferStructuredTextKind(filePath = '') {
  const previewKind = guessPreviewKindFromPath(filePath)
  return ['markdown', 'json', 'csv'].includes(previewKind) ? previewKind : null
}

/**
 * @param {string | null | undefined} kind
 * @param {string | null | undefined} filePath
 * @param {string | null | undefined} previewKind
 * @returns {string}
 */
function resolveStructuredTextKind(kind = '', filePath = '', previewKind = null) {
  const normalizedKind = String(kind || '').trim().toLowerCase()
  const normalizedPreviewKind = String(previewKind || '').trim().toLowerCase()
  const inferredKind = inferStructuredTextKind(filePath)

  if (['markdown', 'json', 'csv'].includes(normalizedKind)) {
    return normalizedKind
  }
  if (['markdown', 'json', 'csv'].includes(normalizedPreviewKind)) {
    return normalizedPreviewKind
  }
  if ((normalizedKind === '' || normalizedKind === 'text') && inferredKind) {
    return inferredKind
  }
  return normalizedKind || inferredKind || 'text'
}

export {
  inferStructuredTextKind,
  resolveStructuredTextKind,
}
