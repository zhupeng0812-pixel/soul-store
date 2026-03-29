export function buildFileBreadcrumbSegments(relativePath) {
  const parts = String(relativePath || '').split('/').filter(Boolean)
  if (!parts.length) return []

  if (parts[0] === 'workspace' && parts.length === 1) return []

  const hiddenRootOffset = parts[0] === 'workspace' && parts.length > 1 ? 1 : 0

  return parts.slice(hiddenRootOffset).map((part, index) => {
    const actualIndex = hiddenRootOffset + index
    return {
      kind: actualIndex === parts.length - 1 ? 'file' : 'dir',
      label: part,
      relativePath: parts.slice(0, actualIndex + 1).join('/'),
    }
  })
}

export function getBreadcrumbDirectorySegments(relativePath) {
  return buildFileBreadcrumbSegments(relativePath).filter((segment) => segment.kind === 'dir')
}

export function getBreadcrumbFileLabel(relativePath) {
  return buildFileBreadcrumbSegments(relativePath).at(-1)?.label || ''
}
