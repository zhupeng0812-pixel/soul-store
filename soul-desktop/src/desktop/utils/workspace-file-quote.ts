import type { DesktopWorkspaceFileQuoteRequest } from '../types'
import { inferTextLanguageId } from '../../../shared/file-language.mjs'

function normalizeFenceLanguage(value: string | null | undefined) {
  const normalized = String(value || '').trim().toLowerCase()
  return normalized || ''
}

function normalizeFileExt(filePath: string) {
  return String(filePath || '').split('.').pop()?.trim().toLowerCase() || ''
}

export function describeWorkspaceFileQuoteSubject(filePath: string, fileKind: string) {
  const normalizedKind = String(fileKind || '').trim().toLowerCase()
  const ext = normalizeFileExt(filePath)

  if (normalizedKind === 'directory') return '文件夹'
  if (['doc', 'docx', 'wps', 'wpt'].includes(ext)) return 'Word 文档'
  if (['xls', 'xlsx', 'xlsm', 'xlsb', 'ods', 'csv', 'et', 'ett'].includes(ext)) return 'Excel 表格'
  if (['ppt', 'pptx', 'dps', 'dpt'].includes(ext)) return 'PowerPoint 演示文稿'
  if (ext === 'pdf') return 'PDF 文件'
  if (['png', 'jpg', 'jpeg', 'webp', 'gif', 'svg'].includes(ext)) return '图片文件'
  if (['mp3', 'wav', 'ogg', 'm4a', 'mp4', 'mov', 'webm'].includes(ext)) return '媒体文件'

  if (normalizedKind === 'markdown') return 'Markdown 文件'
  if (normalizedKind === 'json') return 'JSON 文件'
  if (normalizedKind === 'csv') return 'CSV 文件'
  if (normalizedKind === 'image') return '图片文件'
  if (normalizedKind === 'pdf') return 'PDF 文件'
  if (normalizedKind === 'video' || normalizedKind === 'audio') return '媒体文件'
  return '文件'
}

export function inferWorkspaceFileQuoteLanguage(filePath: string, fileKind: string) {
  const normalizedKind = String(fileKind || '').trim().toLowerCase()
  if (normalizedKind === 'directory') return null
  if (normalizedKind === 'markdown') return 'md'
  if (normalizedKind === 'json') return 'json'
  if (normalizedKind === 'csv') return 'csv'
  if (normalizedKind === 'text' || normalizedKind === '') {
    const inferredLanguage = inferTextLanguageId(filePath, normalizedKind || 'text')
    if (inferredLanguage === 'javascript') return 'js'
    if (inferredLanguage === 'typescript') return 'ts'
    if (inferredLanguage === 'shell') return 'bash'
    return inferredLanguage || 'text'
  }
  return normalizedKind || null
}

function formatLineLabel(lineStart: number | null, lineEnd: number | null) {
  if (lineStart == null || lineEnd == null) return ''
  if (lineStart === lineEnd) {
    return `第 ${lineStart} 行`
  }
  return `第 ${lineStart}-${lineEnd} 行`
}

function fileBasename(filePath: string) {
  return String(filePath || '').split(/[\\/]/).filter(Boolean).pop() || filePath
}

function formatPositionLabel(line: number | null, column: number | null) {
  if (line == null) return ''
  if (column == null) return `第 ${line} 行`
  return `第 ${line} 行 ${column} 字`
}

export function formatWorkspaceFileQuotePreview(request: DesktopWorkspaceFileQuoteRequest) {
  const filePath = String(request.filePath || '').trim()
  const subject = describeWorkspaceFileQuoteSubject(filePath, request.fileKind)
  const title = filePath ? `${subject} · ${fileBasename(filePath)}` : subject

  if (!filePath || !String(request.selectionText || '').trim()) {
    return {
      title,
      detail: filePath
        ? String(request.fileKind || '').trim().toLowerCase() === 'directory'
          ? '当前文件夹'
          : '当前文件'
        : '',
    }
  }

  const startLabel = formatPositionLabel(request.lineStart, request.columnStart)
  const endLabel = formatPositionLabel(request.lineEnd, request.columnEnd)
  return {
    title,
    detail: startLabel && endLabel ? `${startLabel} 到 ${endLabel}` : formatLineLabel(request.lineStart, request.lineEnd),
  }
}

export function formatWorkspaceFileQuote(request: DesktopWorkspaceFileQuoteRequest) {
  const filePath = String(request.filePath || '').trim()
  const selectionText = String(request.selectionText || '').replace(/\s+$/, '')
  const subject = describeWorkspaceFileQuoteSubject(filePath, request.fileKind)
  if (!filePath || !selectionText) {
    if (String(request.fileKind || '').trim().toLowerCase() === 'directory') {
      return filePath ? `请参考文件夹路径 \`${filePath}\`` : ''
    }
    return filePath ? `请参考${subject} \`${filePath}\`` : ''
  }
  const lineLabel = formatLineLabel(request.lineStart, request.lineEnd)
  const header = lineLabel
    ? `引用${subject} \`${filePath}\` ${lineLabel}：`
    : `引用${subject} \`${filePath}\`：`
  const language = normalizeFenceLanguage(request.language)
  return `${header}\n\n\`\`\`${language}\n${selectionText}\n\`\`\``
}

export function createWorkspaceFileReferenceRequest(
  workspaceId: string,
  filePath: string,
  fileKind: string,
): DesktopWorkspaceFileQuoteRequest {
  return {
    workspaceId,
    filePath,
    fileKind,
    selectionText: '',
    lineStart: null,
    lineEnd: null,
    columnStart: null,
    columnEnd: null,
    language: inferWorkspaceFileQuoteLanguage(filePath, fileKind),
  }
}
