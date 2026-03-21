const IMAGE_EXTENSIONS = new Set(['.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg'])
const AUDIO_EXTENSIONS = new Set(['.mp3', '.wav', '.m4a', '.aac', '.ogg', '.amr'])
const VIDEO_EXTENSIONS = new Set(['.mp4', '.webm', '.mov', '.mkv', '.avi', '.flv', '.wmv'])

const LANGUAGE_ID_BY_EXTENSION = new Map([
  ['.js', 'javascript'],
  ['.cjs', 'javascript'],
  ['.mjs', 'javascript'],
  ['.jsx', 'jsx'],
  ['.ts', 'typescript'],
  ['.cts', 'typescript'],
  ['.mts', 'typescript'],
  ['.tsx', 'tsx'],
  ['.py', 'python'],
  ['.html', 'html'],
  ['.htm', 'html'],
  ['.css', 'css'],
  ['.xml', 'xml'],
  ['.yaml', 'yaml'],
  ['.yml', 'yaml'],
  ['.sh', 'shell'],
  ['.bash', 'shell'],
  ['.zsh', 'shell'],
  ['.fish', 'shell'],
  ['.ps1', 'shell'],
  ['.sql', 'sql'],
  ['.vue', 'vue'],
  ['.java', 'java'],
  ['.go', 'go'],
  ['.rs', 'rust'],
  ['.toml', 'toml'],
  ['.ini', 'ini'],
  ['.conf', 'ini'],
  ['.cfg', 'ini'],
  ['.properties', 'ini'],
  ['.txt', 'text'],
  ['.text', 'text'],
  ['.txet', 'text'],
])

const LANGUAGE_ID_BY_BASENAME = new Map([
  ['dockerfile', 'shell'],
  ['makefile', 'text'],
  ['.env', 'ini'],
])

const LANGUAGE_LABELS = new Map([
  ['text', 'Text'],
  ['markdown', 'Markdown'],
  ['json', 'JSON'],
  ['csv', 'CSV'],
  ['javascript', 'JavaScript'],
  ['jsx', 'JSX'],
  ['typescript', 'TypeScript'],
  ['tsx', 'TSX'],
  ['python', 'Python'],
  ['html', 'HTML'],
  ['css', 'CSS'],
  ['xml', 'XML'],
  ['yaml', 'YAML'],
  ['shell', 'Shell'],
  ['sql', 'SQL'],
  ['vue', 'Vue'],
  ['java', 'Java'],
  ['go', 'Go'],
  ['rust', 'Rust'],
  ['toml', 'TOML'],
  ['ini', 'INI'],
])

function normalizeFilePath(filePath = '') {
  return String(filePath || '').trim().replace(/\\/g, '/')
}

function getBasename(filePath = '') {
  const normalized = normalizeFilePath(filePath)
  const segments = normalized.split('/').filter(Boolean)
  return (segments.pop() || normalized).toLowerCase()
}

function getExtension(filePath = '') {
  const basename = getBasename(filePath)
  const lastDotIndex = basename.lastIndexOf('.')
  if (lastDotIndex <= 0) return ''
  return basename.slice(lastDotIndex)
}

function isTextLikePreviewKind(kind = '') {
  return ['text', 'markdown', 'json', 'csv'].includes(String(kind || '').trim().toLowerCase())
}

function inferTextLanguageId(filePath = '', kind = '') {
  const normalizedKind = String(kind || '').trim().toLowerCase()
  if (normalizedKind === 'markdown') return 'markdown'
  if (normalizedKind === 'json') return 'json'
  if (normalizedKind === 'csv') return 'csv'

  const basename = getBasename(filePath)
  const basenameLanguage = LANGUAGE_ID_BY_BASENAME.get(basename)
  if (basenameLanguage) return basenameLanguage

  const extensionLanguage = LANGUAGE_ID_BY_EXTENSION.get(getExtension(filePath))
  if (extensionLanguage) return extensionLanguage

  return 'text'
}

function formatTextLanguageLabel(languageId = '', kind = '') {
  const normalizedLanguageId = String(languageId || '').trim().toLowerCase()
  if (normalizedLanguageId && LANGUAGE_LABELS.has(normalizedLanguageId)) {
    return LANGUAGE_LABELS.get(normalizedLanguageId)
  }
  const fallbackLanguageId = inferTextLanguageId('', kind)
  return LANGUAGE_LABELS.get(fallbackLanguageId) || 'Text'
}

function guessPreviewKindFromPath(filePath = '') {
  const extension = getExtension(filePath)
  if (extension === '.md' || extension === '.markdown') return 'markdown'
  if (extension === '.json') return 'json'
  if (extension === '.csv' || extension === '.tsv') return 'csv'
  if (extension === '.pdf') return 'pdf'
  if (IMAGE_EXTENSIONS.has(extension)) return 'image'
  if (AUDIO_EXTENSIONS.has(extension)) return 'audio'
  if (VIDEO_EXTENSIONS.has(extension)) return 'video'
  const basename = getBasename(filePath)
  if (LANGUAGE_ID_BY_BASENAME.has(basename) || LANGUAGE_ID_BY_EXTENSION.has(extension)) {
    return 'text'
  }
  return 'binary'
}

export {
  formatTextLanguageLabel,
  guessPreviewKindFromPath,
  inferTextLanguageId,
  isTextLikePreviewKind,
}
