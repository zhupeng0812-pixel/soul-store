function pad(value) {
  return String(value).padStart(2, '0')
}

export function toLocalDayKey(value) {
  if (!value) return null
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function formatSessionDividerLabel(value) {
  if (!value) return null
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return `${date.getFullYear()}/${date.getMonth() + 1}/${date.getDate()}`
}

export function buildRemoteChatSessionListItems(sessions = [], now = new Date()) {
  const todayKey = toLocalDayKey(now.toISOString())
  const items = []
  let lastDayKey = null

  for (const session of sessions) {
    const dayKey = toLocalDayKey(session?.lastMessageAt)
    if (dayKey && dayKey !== todayKey && dayKey !== lastDayKey) {
      items.push({
        type: 'divider',
        key: `divider-${dayKey}`,
        label: formatSessionDividerLabel(session.lastMessageAt) || dayKey,
      })
    }
    items.push({
      type: 'session',
      key: String(session?.sessionKey || ''),
      session,
    })
    lastDayKey = dayKey
  }

  return items
}

export function formatRemoteChatSessionTokens(totalTokens) {
  const numeric = Number(totalTokens || 0)
  if (!Number.isFinite(numeric) || numeric <= 0) return ''
  return numeric >= 1000 ? `~${(numeric / 1000).toFixed(1)}k ctx` : `~${numeric} ctx`
}
