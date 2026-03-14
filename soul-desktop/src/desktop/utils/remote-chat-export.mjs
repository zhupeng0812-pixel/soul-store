function formatRoleLabel(role) {
  if (role === 'user') return '**用户**'
  if (role === 'assistant') return '**AI**'
  return '**系统**'
}

function formatAttachmentLine(attachment) {
  const typeLabel = attachment?.type === 'image' ? '图片' : '文件'
  const name = String(attachment?.name || attachment?.path || '未命名附件')
  const path = String(attachment?.path || '').trim()
  return path ? `> 附件：${name}（${typeLabel}）${path}` : `> 附件：${name}（${typeLabel}）`
}

function formatTime(value, mode) {
  const date = new Date(String(value || ''))
  if (Number.isNaN(date.getTime())) return ''
  return mode === 'time' ? date.toLocaleTimeString('zh-CN') : date.toLocaleString('zh-CN')
}

export function exportRemoteChatAsMarkdown(
  messages = [],
  options = {},
) {
  const {
    workspaceName = 'Remote Tasks',
    sessionKey = 'session',
    exportedAt = new Date(),
    includeHeader = true,
    title = `任务记录：${workspaceName}`,
  } = options

  const parts = []
  if (includeHeader) {
    parts.push(`# ${title}`)
    parts.push(`任务：${sessionKey}`)
    parts.push(`导出时间：${formatTime(exportedAt, 'full')}`)
    parts.push('')
    parts.push('---')
    parts.push('')
  }

  for (const message of messages) {
    const roleLabel = formatRoleLabel(message?.role)
    const timeLabel = formatTime(message?.createdAt, 'time')
    parts.push(timeLabel ? `${roleLabel} (${timeLabel})：` : `${roleLabel}：`)
    parts.push('')
    parts.push(String(message?.content || ''))
    parts.push('')

    const attachments = Array.isArray(message?.attachments) ? message.attachments : []
    for (const attachment of attachments) {
      parts.push(formatAttachmentLine(attachment))
    }

    if (attachments.length > 0) {
      parts.push('')
    }

    parts.push('---')
    parts.push('')
  }

  return parts.join('\n').trimEnd()
}

export function exportRemoteChatAsJson(
  messages = [],
  options = {},
) {
  const payload = {
    workspace_id: options.workspaceId ?? null,
    workspace_name: options.workspaceName ?? 'Remote Tasks',
    remote_instance_id: options.remoteInstanceId ?? null,
    session_key: options.sessionKey ?? null,
    exported_at: new Date().toISOString(),
    message_count: Array.isArray(messages) ? messages.length : 0,
    messages: Array.isArray(messages) ? messages : [],
  }
  return JSON.stringify(payload, null, 2)
}

export function buildRemoteChatExportFilename({
  sessionKey,
  exportedAt = new Date(),
  extension,
}) {
  const stamp = new Date(exportedAt)
    .toISOString()
    .replace(/[:.]/g, '-')
    .slice(0, 19)
  const normalizedSession = String(sessionKey || 'session')
    .replace(/[\\/:*?"<>|]+/g, '-')
    .replace(/\s+/g, '-')
    .slice(0, 80) || 'session'
  const normalizedExtension = String(extension || 'txt').replace(/^\.+/, '') || 'txt'
  return `task-${normalizedSession}-${stamp}.${normalizedExtension}`
}
