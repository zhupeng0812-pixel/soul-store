function normalizeTraceIdSet(ids) {
  if (ids instanceof Set) {
    return new Set([...ids].map((item) => String(item || '')).filter(Boolean))
  }
  if (!Array.isArray(ids)) {
    return new Set()
  }
  return new Set(ids.map((item) => String(item || '')).filter(Boolean))
}

function hasTraceId(ids, messageId) {
  return normalizeTraceIdSet(ids).has(String(messageId || ''))
}

export function isRemoteTraceCollapsedState({
  messageId,
  settledIds,
  expandedIds,
  collapsedIds,
}) {
  const normalizedMessageId = String(messageId || '')
  if (!normalizedMessageId) return false
  if (hasTraceId(collapsedIds, normalizedMessageId)) {
    return true
  }
  return hasTraceId(settledIds, normalizedMessageId) && !hasTraceId(expandedIds, normalizedMessageId)
}

export function toggleRemoteTraceCollapseState({
  messageId,
  settledIds,
  expandedIds,
  collapsedIds,
}) {
  const normalizedMessageId = String(messageId || '')
  const nextExpandedIds = normalizeTraceIdSet(expandedIds)
  const nextCollapsedIds = normalizeTraceIdSet(collapsedIds)
  const currentlyCollapsed = isRemoteTraceCollapsedState({
    messageId: normalizedMessageId,
    settledIds,
    expandedIds: nextExpandedIds,
    collapsedIds: nextCollapsedIds,
  })
  const isSettled = hasTraceId(settledIds, normalizedMessageId)

  if (currentlyCollapsed) {
    nextCollapsedIds.delete(normalizedMessageId)
    if (isSettled) {
      nextExpandedIds.add(normalizedMessageId)
    }
  } else {
    nextExpandedIds.delete(normalizedMessageId)
    if (!isSettled) {
      nextCollapsedIds.add(normalizedMessageId)
    }
  }

  return {
    expandedIds: [...nextExpandedIds],
    collapsedIds: [...nextCollapsedIds],
  }
}
