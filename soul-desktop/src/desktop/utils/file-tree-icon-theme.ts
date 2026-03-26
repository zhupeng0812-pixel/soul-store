import { inferTextLanguageId } from '../../../shared/file-language.mjs'
import setiTheme from './seti/vs-seti-icon-theme.json' with { type: 'json' }

interface FileTreeIconTarget {
  name: string
  path: string
  previewKind?: string
  isDir: boolean
}

interface SetiIconDefinition {
  fontCharacter: string
  fontColor?: string
}

interface SetiThemeDefinition {
  file: string
  fileExtensions?: Record<string, string>
  fileNames?: Record<string, string>
  languageIds?: Record<string, string>
  iconDefinitions: Record<string, SetiIconDefinition>
}

interface FileTreeFontIcon {
  kind: 'font'
  glyph: string
  color: string
}

interface FileTreeSvgIcon {
  kind: 'svg'
  svg: string
  color: string
}

type FileTreeResolvedIcon = FileTreeFontIcon | FileTreeSvgIcon

const theme = setiTheme as SetiThemeDefinition

const SETI_FOLDER_SVG =
  '<svg viewBox="0 0 32 32"><path d="M28.8 6.9H16.1V5.7c0-1.4-1.1-2.5-2.5-2.5H.6v25.6h30.6V9.4c.1-1.4-1-2.5-2.4-2.5z"/></svg>'
const SETI_FOLDER_COLOR = 'var(--desktop-soft)'

const PREVIEW_KIND_ICON_ID = new Map<string, string>([
  ['audio', '_audio'],
  ['csv', '_csv'],
  ['image', '_image'],
  ['json', '_json'],
  ['markdown', '_markdown'],
  ['pdf', '_pdf'],
  ['video', '_video'],
])

const BASENAME_LANGUAGE_ID = new Map<string, string>([
  ['.env', 'dotenv'],
  ['dockerfile', 'dockerfile'],
  ['makefile', 'makefile'],
])

function extractBaseName(name = '', path = '') {
  const source = String(path || name || '').trim().replace(/\\/g, '/')
  const segments = source.split('/').filter(Boolean)
  return (segments.pop() || source).trim().toLowerCase()
}

function toGlyph(fontCharacter = '') {
  const normalized = String(fontCharacter || '').trim()
  const hex = normalized.startsWith('\\')
    ? normalized.slice(1)
    : normalized.startsWith('&#x')
      ? normalized.slice(3, -1)
      : normalized
  const codePoint = Number.parseInt(hex, 16)
  return Number.isFinite(codePoint) ? String.fromCodePoint(codePoint) : ''
}

function getSetiIconDefinition(iconId: string) {
  const fallbackId = String(theme.file || '_default')
  return theme.iconDefinitions[iconId] || theme.iconDefinitions[fallbackId]
}

function resolveFontIcon(iconId: string) {
  const definition = getSetiIconDefinition(iconId)
  return {
    kind: 'font',
    glyph: toGlyph(definition?.fontCharacter || ''),
    color: String(definition?.fontColor || theme.iconDefinitions[theme.file]?.fontColor || '#d4d7d6'),
  } satisfies FileTreeFontIcon
}

function resolveExtensionIconId(baseName: string) {
  const normalized = String(baseName || '').trim().toLowerCase().replace(/^\./, '')
  if (!normalized) return ''

  let candidate = normalized
  while (candidate) {
    const match = theme.fileExtensions?.[candidate]
    if (match) {
      return match
    }
    const nextDotIndex = candidate.indexOf('.')
    if (nextDotIndex < 0) {
      break
    }
    candidate = candidate.slice(nextDotIndex + 1)
  }

  return ''
}

function resolveLanguageIdIconId(target: FileTreeIconTarget, baseName: string) {
  const basenameLanguageId = BASENAME_LANGUAGE_ID.get(baseName)
  if (basenameLanguageId && theme.languageIds?.[basenameLanguageId]) {
    return theme.languageIds[basenameLanguageId]
  }

  const inferredLanguageId = inferTextLanguageId(target.path || target.name, target.previewKind)
  if (theme.languageIds?.[inferredLanguageId]) {
    return theme.languageIds[inferredLanguageId]
  }

  return ''
}

export function resolveFileTreeIcon(target: FileTreeIconTarget): FileTreeResolvedIcon {
  if (target.isDir) {
    return {
      kind: 'svg',
      svg: SETI_FOLDER_SVG,
      color: SETI_FOLDER_COLOR,
    }
  }

  const baseName = extractBaseName(target.name, target.path)
  if (!baseName) {
    return resolveFontIcon(String(theme.file || '_default'))
  }

  const exactFileNameIconId = theme.fileNames?.[baseName]
  if (exactFileNameIconId) {
    return resolveFontIcon(exactFileNameIconId)
  }

  const extensionIconId = resolveExtensionIconId(baseName)
  if (extensionIconId) {
    return resolveFontIcon(extensionIconId)
  }

  const languageIconId = resolveLanguageIdIconId(target, baseName)
  if (languageIconId) {
    return resolveFontIcon(languageIconId)
  }

  const normalizedPreviewKind = String(target.previewKind || '').trim().toLowerCase()
  const previewIconId = PREVIEW_KIND_ICON_ID.get(normalizedPreviewKind)
  if (previewIconId) {
    return resolveFontIcon(previewIconId)
  }

  return resolveFontIcon(String(theme.file || '_default'))
}

export type { FileTreeIconTarget, FileTreeResolvedIcon }
