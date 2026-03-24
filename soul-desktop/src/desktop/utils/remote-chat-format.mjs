function formatRoleLabel(role) {
  if (role === 'user') return '用户'
  if (role === 'assistant') return 'AI'
  return '系统'
}

export const REMOTE_TRACE_MESSAGE_PREFIX = 'remote-trace'

const TRACE_SUMMARY_MAX_ENTRIES = 3
const TRACE_ARGS_MAX_LENGTH = 120
const TRACE_RESULT_MAX_LENGTH = 160
const TRACE_STATUS_MAX_LENGTH = 120
const TRACE_REASONING_MAX_LENGTH = 180
const TRACE_IMPORTANT_KEYS = [
  'path',
  'paths',
  'file',
  'filePath',
  'filepath',
  'target',
  'targetPath',
  'directory',
  'cwd',
  'query',
  'pattern',
  'keyword',
  'url',
  'command',
  'cmd',
  'model',
  'provider',
  'name',
  'id',
  'count',
  'limit',
  'matches',
  'exitCode',
  'status',
]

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

function normalizeTraceText(value) {
  return String(value || '')
    .replace(/\s+/g, ' ')
    .trim()
}

function truncateTraceText(value, maxLength) {
  const normalized = normalizeTraceText(value)
  if (!normalized || normalized.length <= maxLength) {
    return normalized
  }
  return `${normalized.slice(0, Math.max(0, maxLength - 1)).trimEnd()}…`
}

function maybeParseTraceValue(value) {
  const normalized = String(value || '').trim()
  if (!normalized) return undefined
  const firstChar = normalized[0]
  const lastChar = normalized[normalized.length - 1]
  const couldBeJson =
    (firstChar === '{' && lastChar === '}') ||
    (firstChar === '[' && lastChar === ']') ||
    (firstChar === '"' && lastChar === '"')
  if (!couldBeJson) return undefined
  try {
    return JSON.parse(normalized)
  } catch {
    return undefined
  }
}

function summarizeTraceArray(value, maxLength) {
  if (!Array.isArray(value) || value.length === 0) return ''
  const items = value
    .slice(0, TRACE_SUMMARY_MAX_ENTRIES)
    .map((item) => summarizeTraceLeaf(item, 36))
    .filter(Boolean)
  if (!items.length) {
    return `${value.length} 项`
  }
  const summary = value.length > TRACE_SUMMARY_MAX_ENTRIES
    ? `${items.join(', ')} 等 ${value.length} 项`
    : items.join(', ')
  return truncateTraceText(summary, maxLength)
}

function summarizeTraceLeaf(value, maxLength) {
  if (value == null) return ''
  if (typeof value === 'string') {
    return truncateTraceText(value, maxLength)
  }
  if (typeof value === 'number' || typeof value === 'boolean') {
    return String(value)
  }
  if (Array.isArray(value)) {
    return summarizeTraceArray(value, maxLength)
  }
  if (typeof value === 'object') {
    return summarizeStructuredTraceValue(value, Math.min(maxLength, 80))
  }
  return truncateTraceText(String(value), maxLength)
}

function summarizeStructuredTraceValue(value, maxLength) {
  if (value == null) return ''
  if (Array.isArray(value)) {
    return summarizeTraceArray(value, maxLength)
  }
  if (typeof value !== 'object') {
    return summarizeTraceLeaf(value, maxLength)
  }

  const entries = []
  const objectValue = value
  for (const key of TRACE_IMPORTANT_KEYS) {
    if (!(key in objectValue)) continue
    const itemSummary = summarizeTraceLeaf(objectValue[key], 48)
    if (!itemSummary) continue
    entries.push(`${key}=${itemSummary}`)
    if (entries.length >= TRACE_SUMMARY_MAX_ENTRIES) {
      return truncateTraceText(entries.join(' · '), maxLength)
    }
  }

  for (const [key, entryValue] of Object.entries(objectValue)) {
    if (TRACE_IMPORTANT_KEYS.includes(key)) continue
    const itemSummary = summarizeTraceLeaf(entryValue, 40)
    if (!itemSummary) continue
    entries.push(`${key}=${itemSummary}`)
    if (entries.length >= TRACE_SUMMARY_MAX_ENTRIES) {
      break
    }
  }

  if (entries.length > 0) {
    return truncateTraceText(entries.join(' · '), maxLength)
  }

  const keys = Object.keys(objectValue)
  return keys.length ? `${keys.length} 个字段` : ''
}

function summarizeTraceValue(value, maxLength) {
  const normalized = normalizeTraceText(value)
  if (!normalized) return ''
  const parsed = maybeParseTraceValue(normalized)
  if (parsed !== undefined) {
    return summarizeStructuredTraceValue(parsed, maxLength)
  }
  return truncateTraceText(normalized, maxLength)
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
  const statusDetail = summarizeTraceValue(snapshot?.statusDetail, TRACE_STATUS_MAX_LENGTH)
  const reasoning = summarizeTraceValue(snapshot?.reasoning, TRACE_REASONING_MAX_LENGTH)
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
      const argsSummary = summarizeTraceValue(tool?.argsSummary, TRACE_ARGS_MAX_LENGTH)
      const resultSummary = summarizeTraceValue(tool?.resultSummary, TRACE_RESULT_MAX_LENGTH)
      const isError = Boolean(tool?.isError)

      lines.push('')
      lines.push(phaseLabel ? `\`${toolName}\` · ${phaseLabel}` : `\`${toolName}\``)
      if (argsSummary) {
        lines.push(`关键信息：${argsSummary}`)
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
  const parts = [String(message?.content || '')]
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
