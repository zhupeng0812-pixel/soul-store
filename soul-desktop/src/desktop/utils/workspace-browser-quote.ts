import type {
  DesktopEmbeddedBrowserPageStructureSnapshot,
  DesktopWorkspaceBrowserQuoteRequest,
} from '../types'

function normalizeText(value: string | null | undefined) {
  return String(value || '')
    .replace(/\u00a0/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function truncateText(value: string | null | undefined, maxLength: number) {
  const normalized = normalizeText(value)
  if (!normalized) return ''
  if (normalized.length <= maxLength) return normalized
  return `${normalized.slice(0, Math.max(0, maxLength - 1)).trimEnd()}…`
}

function toQuoteBlock(value: string | null | undefined) {
  const normalized = String(value || '').trim()
  if (!normalized) return ''
  return normalized
    .split(/\r?\n/)
    .map((line) => `> ${line}`)
    .join('\n')
}

function formatPageLabel(title: string | null | undefined, url: string | null | undefined) {
  const normalizedTitle = normalizeText(title)
  if (normalizedTitle) return normalizedTitle
  return normalizeText(url) || '网页'
}

function formatUrlLabel(url: string | null | undefined) {
  const normalized = normalizeText(url)
  if (!normalized) return ''
  return normalized.replace(/^https?:\/\//i, '')
}

function fileBasename(filePath: string | null | undefined) {
  return String(filePath || '').split(/[\\/]/).filter(Boolean).pop() || String(filePath || '')
}

function slugifySegment(value: string | null | undefined, fallback = 'page') {
  const normalized = normalizeText(value)
    .toLowerCase()
    .replace(/[^a-z0-9\u4e00-\u9fa5]+/g, '-')
    .replace(/^-+|-+$/g, '')
  return normalized.slice(0, 48) || fallback
}

function extractHostname(url: string | null | undefined) {
  try {
    return new URL(String(url || '')).hostname
  } catch {
    return ''
  }
}

export function formatWorkspaceBrowserQuotePreview(request: DesktopWorkspaceBrowserQuoteRequest) {
  const pageLabel = formatPageLabel(request.pageTitle, request.pageUrl)
  const urlLabel = formatUrlLabel(request.pageUrl)

  if (request.kind === 'selection') {
    return {
      title: `网页选中内容 · ${pageLabel}`,
      detail: urlLabel || '当前页面',
    }
  }

  if (request.kind === 'link') {
    return {
      title: `网页链接 · ${truncateText(request.linkText || request.linkUrl, 48) || pageLabel}`,
      detail: truncateText(request.linkUrl || request.pageUrl, 96) || urlLabel || '当前页面',
    }
  }

  if (request.kind === 'page-structure') {
    const markdownLabel = fileBasename(request.structureMarkdownPath || '')
    return {
      title: `网页结构快照 · ${pageLabel}`,
      detail: markdownLabel || urlLabel || '当前页面',
    }
  }

  return {
    title: `网页摘要 · ${pageLabel}`,
    detail: urlLabel || '当前页面',
  }
}

export function formatWorkspaceBrowserQuote(request: DesktopWorkspaceBrowserQuoteRequest) {
  const pageLabel = formatPageLabel(request.pageTitle, request.pageUrl)
  const pageUrl = normalizeText(request.pageUrl)

  if (request.kind === 'selection') {
    const selectionText = String(request.selectionText || '').trim()
    if (!selectionText) {
      return pageUrl ? `请参考网页「${pageLabel}」：${pageUrl}` : `请参考网页「${pageLabel}」`
    }
    return [
      `引用网页「${pageLabel}」${pageUrl ? `（${pageUrl}）` : ''}的选中文本：`,
      '',
      toQuoteBlock(selectionText),
    ].join('\n')
  }

  if (request.kind === 'link') {
    const parts = [
      `引用网页「${pageLabel}」${pageUrl ? `（${pageUrl}）` : ''}中的链接：`,
      '',
      `- 链接文本：${normalizeText(request.linkText) || '未命名链接'}`,
      `- 链接地址：${normalizeText(request.linkUrl) || '未知'}`,
    ]
    const contextText = truncateText(request.contextText, 240)
    if (contextText) {
      parts.push(`- 邻近上下文：${contextText}`)
    }
    return parts.join('\n')
  }

  if (request.kind === 'page-structure') {
    const markdownLabel = fileBasename(request.structureMarkdownPath || '')
    const jsonLabel = fileBasename(request.structureJsonPath || '')
    const parts = [
      `引用网页结构快照「${pageLabel}」${pageUrl ? `（${pageUrl}）` : ''}：`,
      '',
    ]
    if (request.summaryText) {
      parts.push(`- 页面摘要：${truncateText(request.summaryText, 220)}`)
    }
    if (markdownLabel) {
      parts.push(`- Markdown 快照文件：\`${markdownLabel}\``)
    }
    if (jsonLabel) {
      parts.push(`- JSON 快照文件：\`${jsonLabel}\``)
    }
    parts.push('- 对应快照文件会随当前消息一起发送。')
    parts.push('- 请优先读取以上工作区文件以获取页面结构。')
    return parts.join('\n')
  }

  const summaryText = truncateText(request.summaryText, 1200)
  if (!summaryText) {
    return pageUrl ? `请参考网页摘要「${pageLabel}」：${pageUrl}` : `请参考网页摘要「${pageLabel}」`
  }
  return [
    `引用网页摘要「${pageLabel}」${pageUrl ? `（${pageUrl}）` : ''}：`,
    '',
    summaryText,
  ].join('\n')
}

export function buildWorkspaceBrowserContinuationPrompt(
  request: DesktopWorkspaceBrowserQuoteRequest,
) {
  const pageLabel = formatPageLabel(request.pageTitle, request.pageUrl)
  const pageUrl = normalizeText(request.pageUrl)
  const lines = [
    `请基于当前页面继续处理：${pageLabel}${pageUrl ? `（${pageUrl}）` : ''}。`,
  ]
  if (request.structureMarkdownPath || request.structureJsonPath) {
    lines.push('我已经附上页面结构快照，请先读取引用的工作区文件了解页面结构。')
  } else if (request.summaryText) {
    lines.push('我已经附上当前页面摘要，请先参考这些上下文。')
  }
  if (pageUrl) {
    lines.push('如果需要进一步操作，请在你的浏览器工具中打开这个 URL 再继续分析、点击或提取信息。')
  }
  return lines.join('\n')
}

export function buildWorkspaceBrowserSnapshotStem(
  snapshot: DesktopEmbeddedBrowserPageStructureSnapshot,
) {
  const hostname = slugifySegment(extractHostname(snapshot.url), 'web')
  const title = slugifySegment(snapshot.title, 'page')
  const stamp = String(snapshot.capturedAt || new Date().toISOString())
    .replace(/[^\dT]/g, '')
    .replace('T', '-')
    .slice(0, 20)
  return `${hostname}-${title}-${stamp || Date.now()}`
}

export function serializeWorkspaceBrowserStructureMarkdown(
  snapshot: DesktopEmbeddedBrowserPageStructureSnapshot,
) {
  const lines: string[] = [
    '# 页面结构快照',
    '',
    `- 标题：${formatPageLabel(snapshot.title, snapshot.url)}`,
    `- 地址：${normalizeText(snapshot.url) || '未知'}`,
    `- 抓取时间：${normalizeText(snapshot.capturedAt) || '未知'}`,
    '',
    '## 页面摘要',
    '',
    truncateText(snapshot.summaryText, 2000) || '无摘要',
  ]

  if (snapshot.excerptBlocks.length) {
    lines.push('', '## 主要内容摘录', '')
    snapshot.excerptBlocks.forEach((item, index) => {
      lines.push(`${index + 1}. ${truncateText(item, 320)}`)
    })
  }

  if (snapshot.headings.length) {
    lines.push('', '## 标题结构', '')
    snapshot.headings.forEach((heading) => {
      lines.push(`- H${heading.level} ${heading.text}`)
    })
  }

  if (snapshot.links.length) {
    lines.push('', '## 主要链接', '')
    snapshot.links.forEach((link) => {
      const text = normalizeText(link.text) || '未命名链接'
      lines.push(`- [${text}](${link.url})`)
    })
  }

  if (snapshot.buttons.length) {
    lines.push('', '## 按钮', '')
    snapshot.buttons.forEach((button) => {
      lines.push(`- ${button.text}${button.type ? ` (${button.type})` : ''}`)
    })
  }

  if (snapshot.forms.length) {
    lines.push('', '## 表单', '')
    snapshot.forms.forEach((form, index) => {
      lines.push(`### 表单 ${index + 1}`, '')
      lines.push(`- action: ${normalizeText(form.action) || '无'}`)
      lines.push(`- method: ${normalizeText(form.method) || 'get'}`)
      if (form.controls.length) {
        lines.push('- 控件：')
        form.controls.forEach((control) => {
          const label = normalizeText(control.label)
          const name = normalizeText(control.name)
          const type = normalizeText(control.type)
          lines.push(`  - ${label || name || control.tagName}${type ? ` [${type}]` : ''}`)
        })
      }
      lines.push('')
    })
  }

  if (snapshot.tables.length) {
    lines.push('', '## 表格', '')
    snapshot.tables.forEach((table, index) => {
      lines.push(`### 表格 ${index + 1}`, '')
      lines.push(`- caption: ${normalizeText(table.caption) || '无'}`)
      lines.push(`- 行数: ${table.rowCount}`)
      lines.push(`- 列数: ${table.columnCount}`)
      if (table.headers.length) {
        lines.push(`- 表头: ${table.headers.join(' | ')}`)
      }
      if (table.sampleRows.length) {
        lines.push('- 样例行：')
        table.sampleRows.forEach((row) => {
          lines.push(`  - ${row.join(' | ')}`)
        })
      }
      lines.push('')
    })
  }

  return `${lines.join('\n').trim()}\n`
}

export function serializeWorkspaceBrowserStructureJson(
  snapshot: DesktopEmbeddedBrowserPageStructureSnapshot,
) {
  return `${JSON.stringify(snapshot, null, 2)}\n`
}
