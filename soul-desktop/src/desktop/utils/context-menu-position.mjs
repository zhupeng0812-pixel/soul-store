function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max)
}

export function resolveViewportContextMenuPosition({
  anchorX,
  anchorY,
  menuWidth,
  menuHeight,
  margin = 12,
  viewportWidth,
  viewportHeight,
}) {
  const resolvedViewportWidth = viewportWidth ?? (typeof window !== 'undefined' ? window.innerWidth : 0)
  const resolvedViewportHeight = viewportHeight ?? (typeof window !== 'undefined' ? window.innerHeight : 0)
  const maxLeft = Math.max(margin, resolvedViewportWidth - menuWidth - margin)
  const maxTop = Math.max(margin, resolvedViewportHeight - menuHeight - margin)

  let left = anchorX
  let top = anchorY

  if (anchorX + menuWidth + margin > resolvedViewportWidth) {
    left = anchorX - menuWidth
  }
  if (anchorY + menuHeight + margin > resolvedViewportHeight) {
    top = anchorY - menuHeight
  }

  return {
    left: clamp(left, margin, maxLeft),
    top: clamp(top, margin, maxTop),
  }
}
