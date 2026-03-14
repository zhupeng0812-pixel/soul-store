function formatRoleLabel(role) {
  if (role === 'user') return '用户'
  if (role === 'assistant') return 'AI'
  return '系统'
}

function formatTimestamp(value) {
  const date = new Date(String(value || ''))
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString('zh-CN')
}

function formatAttachmentSummary(attachments = []) {
  if (!Array.isArray(attachments) || attachments.length === 0) {
    return []
  }

  return attachments.map((attachment) => {
    const typeLabel = attachment?.type === 'image' ? '图片' : '文件'
    const name = String(attachment?.name || attachment?.path || '未命名附件')
    const path = String(attachment?.path || '').trim()
    return path ? `附件：${name}（${typeLabel}）${path}` : `附件：${name}（${typeLabel}）`
  })
}

export function formatRemoteChatMessageForCopy(message) {
  const roleLabel = formatRoleLabel(message?.role)
  const timeLabel = formatTimestamp(message?.createdAt)
  const header = timeLabel ? `[${roleLabel} | ${timeLabel}]` : `[${roleLabel}]`
  const parts = [header, String(message?.content || '')]
  const attachments = formatAttachmentSummary(message?.attachments)
  if (attachments.length > 0) {
    parts.push(...attachments)
  }
  return parts.filter(Boolean).join('\n')
}

export function formatRemoteChatMessageForQuote(message) {
  const roleLabel = formatRoleLabel(message?.role)
  const timeLabel = formatTimestamp(message?.createdAt)
  const quoteHeader = timeLabel ? `> 引用 ${roleLabel} ${timeLabel}` : `> 引用 ${roleLabel}`
  const lines = [quoteHeader]
  const contentLines = String(message?.content || '').split('\n')
  if (contentLines.length > 0) {
    lines.push(...contentLines.map((line) => `> ${line}`))
  }

  const attachments = formatAttachmentSummary(message?.attachments)
  if (attachments.length > 0) {
    lines.push(...attachments.map((line) => `> ${line}`))
  }

  return `${lines.join('\n')}\n\n`
}
