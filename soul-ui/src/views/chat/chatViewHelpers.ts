import type { ChatMessageResponse, ChatSessionResponse } from '../../types'

export interface SessionDividerItem {
  type: 'divider'
  key: string
  label: string
}

export interface SessionEntryItem {
  type: 'session'
  key: string
  session: ChatSessionResponse
}

export type SessionListItem = SessionDividerItem | SessionEntryItem

function pad(num: number): string {
  return String(num).padStart(2, '0')
}

export function toLocalDayKey(value: string | null | undefined): string | null {
  if (!value) return null
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function formatSessionDividerLabel(value: string | null | undefined): string | null {
  if (!value) return null
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return `${date.getFullYear()}/${date.getMonth() + 1}/${date.getDate()}`
}

export function buildSessionListItems(
  sessions: ChatSessionResponse[],
  now: Date = new Date(),
): SessionListItem[] {
  const todayKey = toLocalDayKey(now.toISOString())
  const items: SessionListItem[] = []
  let lastDayKey: string | null = null

  for (const session of sessions) {
    const dayKey = toLocalDayKey(session.last_message_at)
    if (dayKey && dayKey !== todayKey && dayKey !== lastDayKey) {
      items.push({
        type: 'divider',
        key: `divider-${dayKey}`,
        label: formatSessionDividerLabel(session.last_message_at) ?? dayKey,
      })
    }
    items.push({
      type: 'session',
      key: session.session_key,
      session,
    })
    lastDayKey = dayKey
  }

  return items
}

export function formatAttachmentSummary(message: ChatMessageResponse): string[] {
  if (!message.attachments || message.attachments.length === 0) return []
  return message.attachments.map((attachment) => {
    const typeLabel = attachment.type === 'image' ? '图片' : '文件'
    return `附件：${attachment.name}（${typeLabel}，${attachment.path}）`
  })
}

export function formatMessageForCopy(message: ChatMessageResponse): string {
  const roleLabel = message.role === 'user' ? '用户' : 'AI'
  const timeLabel = new Date(message.created_at).toLocaleString('zh-CN')
  const parts = [`[${roleLabel} | ${timeLabel}]`, message.content ?? '']
  const attachments = formatAttachmentSummary(message)
  if (attachments.length > 0) parts.push(...attachments)
  return parts.filter(Boolean).join('\n')
}

export function formatMessageForQuote(message: ChatMessageResponse): string {
  const roleLabel = message.role === 'user' ? '用户' : 'AI'
  const timeLabel = new Date(message.created_at).toLocaleString('zh-CN')
  const lines = [`> 引用 ${roleLabel} ${timeLabel}`]
  const content = (message.content ?? '').split('\n')
  if (content.length > 0) {
    lines.push(...content.map((line) => `> ${line}`))
  }
  const attachments = formatAttachmentSummary(message)
  if (attachments.length > 0) {
    lines.push(...attachments.map((line) => `> ${line}`))
  }
  return `${lines.join('\n')}\n\n`
}
