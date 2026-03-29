export function buildFileBreadcrumbSegments(relativePath) {
  const parts = String(relativePath || '').split('/').filter(Boolean)
  return parts.map((part, index) => ({
    kind: index === parts.length - 1 ? 'file' : 'dir',
    label: part,
    relativePath: parts.slice(0, index + 1).join('/'),
  }))
}

export function getBreadcrumbDirectorySegments(relativePath) {
  return buildFileBreadcrumbSegments(relativePath).filter((segment) => segment.kind === 'dir')
}

export function getBreadcrumbFileLabel(relativePath) {
  return buildFileBreadcrumbSegments(relativePath).at(-1)?.label || ''
}
