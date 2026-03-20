function inferStructuredTextKind(filePath = '') {
  const lower = String(filePath || '').toLowerCase()
  if (lower.endsWith('.md') || lower.endsWith('.markdown')) return 'markdown'
  if (lower.endsWith('.json')) return 'json'
  if (lower.endsWith('.csv') || lower.endsWith('.tsv')) return 'csv'
  return null
}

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
