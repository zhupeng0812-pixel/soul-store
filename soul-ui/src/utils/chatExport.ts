import type { ChatMessageResponse } from '../types'

/**
 * 将聊天记录导出为 Markdown 格式字符串
 */
export function exportChatAsMarkdown(
  messages: ChatMessageResponse[],
  options: {
    instanceName: string
    sessionKey: string
    exportedAt?: Date
    includeHeader?: boolean
    includeExportedAt?: boolean
    includeMessageTime?: boolean
    title?: string
  },
): string {
  const {
    instanceName,
    sessionKey,
    exportedAt = new Date(),
    includeHeader = true,
    includeExportedAt = includeHeader,
    includeMessageTime = true,
    title = `对话记录：${instanceName}`,
  } = options
  const dateStr = exportedAt.toLocaleString('zh-CN')

  let content = ''
  if (includeHeader) {
    content += `# ${title}\n`
    content += `会话：${sessionKey}\n`
    if (includeExportedAt) {
      content += `导出时间：${dateStr}\n`
    }
    content += '\n---\n\n'
  }

  for (const msg of messages) {
    const role = msg.role === 'user' ? '**用户**' : '**AI**'
    const messageLabel = includeMessageTime
      ? `${role} (${new Date(msg.created_at).toLocaleTimeString('zh-CN')})：`
      : `${role}：`
    content += `${messageLabel}\n\n${msg.content ?? ''}\n\n`

    if (msg.attachments && msg.attachments.length > 0) {
      for (const att of msg.attachments) {
        const typeLabel = att.type === 'image' ? '图片' : '文件'
        content += `> 附件：${att.name}（${typeLabel}，${att.path}）\n`
      }
      content += '\n'
    }

    content += '---\n\n'
  }

  return content.trimEnd()
}

/**
 * 将聊天记录导出为 JSON 格式字符串
 */
export function exportChatAsJson(
  messages: ChatMessageResponse[],
  options: {
    instanceId: string
    instanceName: string
    sessionKey: string | null
  },
): string {
  const data = {
    instance_id: options.instanceId,
    instance_name: options.instanceName,
    session_key: options.sessionKey,
    exported_at: new Date().toISOString(),
    message_count: messages.length,
    messages,
  }
  return JSON.stringify(data, null, 2)
}

/**
 * 触发浏览器文件下载
 */
export function triggerBrowserDownload(content: string, filename: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
}
