function formatRoleLabel(role) {
  if (role === 'user') return '用户'
  if (role === 'assistant') return 'AI'
  return '系统'
}

export const REMOTE_TRACE_MESSAGE_PREFIX = 'remote-trace'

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

export function isRemoteTraceMessage(message) {
  const messageId = String(message?.messageId || '')
  return message?.role === 'system' && messageId.startsWith(`${REMOTE_TRACE_MESSAGE_PREFIX}:`)
}

export function getRemoteTraceLines(message) {
  return String(message?.content || '')
    .split('\n')
    .map((line) => line.replace(/\*\*/g, '').trim())
    .filter(Boolean)
}

export function getRemoteTraceTitle(message) {
  return getRemoteTraceLines(message)[0] || '运行过程'
}

export function getRemoteTraceDetail(message) {
  const details = getRemoteTraceLines(message).slice(1)
  return (
    details.find((line) => !['思考', '工具调用', '运行过程'].includes(String(line).trim())) ||
    details[0] ||
    ''
  )
}

export function formatRemoteStatusPhase(phase) {
  switch (phase) {
    case 'start':
      return '开始处理请求'
    case 'answering':
      return '正在生成回复'
    case 'end':
      return '本轮处理完成'
    case 'error':
      return '处理失败'
    default:
      return phase ? `状态更新：${phase}` : '状态更新'
  }
}

export function formatRemoteToolPhase(phase) {
  switch (phase) {
    case 'start':
      return '开始执行'
    case 'partial':
      return '返回中间结果'
    case 'result':
      return '执行完成'
    case 'error':
      return '执行失败'
    default:
      return phase ? `阶段：${phase}` : ''
  }
}

export function buildRemoteTraceMarkdown(snapshot) {
  const lines = ['**运行过程**']
  const statusLabel = String(snapshot?.statusLabel || '').trim()
  const statusDetail = String(snapshot?.statusDetail || '').trim()
  const reasoning = String(snapshot?.reasoning || '').trim()
  const tools = Array.isArray(snapshot?.tools) ? snapshot.tools : []

  if (statusLabel || statusDetail) {
    lines.push('')
    if (statusLabel && statusDetail) {
      lines.push(`当前状态：${statusLabel} · ${statusDetail}`)
    } else if (statusLabel) {
      lines.push(`当前状态：${statusLabel}`)
    } else {
      lines.push(`当前状态：${statusDetail}`)
    }
  }

  if (reasoning) {
    lines.push('', '**思考**', '', reasoning)
  }

  if (tools.length > 0) {
    lines.push('', '**工具调用**')
    for (const tool of tools) {
      const toolName = String(tool?.toolName || 'tool').trim() || 'tool'
      const phaseLabel = String(tool?.phaseLabel || '').trim()
      const argsSummary = String(tool?.argsSummary || '').trim()
      const resultSummary = String(tool?.resultSummary || '').trim()
      const isError = Boolean(tool?.isError)

      lines.push('')
      lines.push(phaseLabel ? `\`${toolName}\` · ${phaseLabel}` : `\`${toolName}\``)
      if (argsSummary) {
        lines.push(`参数：${argsSummary}`)
      }
      if (resultSummary) {
        lines.push(`${isError ? '错误' : '结果'}：${resultSummary}`)
      } else if (isError) {
        lines.push('错误：工具执行失败')
      }
    }
  }

  if (lines.length === 1) {
    lines.push('', '等待运行事件...')
  }

  return lines.join('\n')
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
