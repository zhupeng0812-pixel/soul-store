import fs from 'node:fs/promises'
import path from 'node:path'

const TEXT_EXTENSIONS = new Set([
  '.txt', '.txet', '.md', '.markdown', '.json', '.yaml', '.yml', '.csv', '.tsv',
  '.js', '.ts', '.tsx', '.jsx', '.py', '.java', '.go', '.rs', '.css',
  '.html', '.xml', '.ini', '.toml', '.sql', '.sh', '.bat',
])
const AUDIO_EXTENSIONS = new Set(['.mp3', '.wav', '.m4a', '.aac', '.ogg', '.amr'])
const VIDEO_EXTENSIONS = new Set(['.mp4', '.webm', '.mov', '.mkv', '.avi', '.flv', '.wmv'])
const MEDIA_PREVIEW_LIMITS = {
  audio: 25 * 1024 * 1024,
  video: 80 * 1024 * 1024,
}

function sanitizeRelativePath(targetPath) {
  return String(targetPath || '')
    .replace(/\\/g, '/')
    .replace(/^\/+/, '')
}

export function resolveWorkspacePath(localRootPath, relativePath = '') {
  if (!localRootPath) {
    throw new Error('This workspace does not have a local root path')
  }
  const root = path.resolve(localRootPath)
  const target = path.resolve(root, sanitizeRelativePath(relativePath) || '.')
  if (!(target === root || target.startsWith(`${root}${path.sep}`))) {
    throw new Error('Path escapes workspace root')
  }
  return target
}

export function fileKindForPath(filePath) {
  const ext = path.extname(filePath).toLowerCase()
  if (ext === '.md' || ext === '.markdown') return 'markdown'
  if (ext === '.json') return 'json'
  if (ext === '.csv' || ext === '.tsv') return 'csv'
  if (ext === '.pdf') return 'pdf'
  if (['.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg'].includes(ext)) return 'image'
  if (AUDIO_EXTENSIONS.has(ext)) return 'audio'
  if (VIDEO_EXTENSIONS.has(ext)) return 'video'
  if (TEXT_EXTENSIONS.has(ext)) return 'text'
  return 'binary'
}

function inferMimeType(filePath, kind) {
  const ext = path.extname(filePath).toLowerCase()
  if (kind === 'pdf') return 'application/pdf'
  if (kind === 'image') {
    if (ext === '.svg') return 'image/svg+xml'
    if (ext === '.png') return 'image/png'
    if (ext === '.webp') return 'image/webp'
    if (ext === '.gif') return 'image/gif'
    return 'image/jpeg'
  }
  if (kind === 'audio') {
    if (ext === '.wav') return 'audio/wav'
    if (ext === '.m4a') return 'audio/mp4'
    if (ext === '.aac') return 'audio/aac'
    if (ext === '.ogg') return 'audio/ogg'
    if (ext === '.amr') return 'audio/amr'
    return 'audio/mpeg'
  }
  if (kind === 'video') {
    if (ext === '.webm') return 'video/webm'
    if (ext === '.mov') return 'video/quicktime'
    if (ext === '.mkv') return 'video/x-matroska'
    if (ext === '.avi') return 'video/x-msvideo'
    if (ext === '.flv') return 'video/x-flv'
    if (ext === '.wmv') return 'video/x-ms-wmv'
    return 'video/mp4'
  }
  return 'application/octet-stream'
}

function formatPreviewLimit(limitInBytes) {
  return `${Math.round(limitInBytes / (1024 * 1024))}MB`
}

function createTooLargePreview(kind, size, filePath, absolutePath) {
  const limit = MEDIA_PREVIEW_LIMITS[kind]
  return {
    kind,
    size,
    mimeType: inferMimeType(filePath, kind),
    absolutePath,
    previewState: 'too_large',
    previewMessage: `文件超过 ${formatPreviewLimit(limit)} 预览上限，请使用系统播放器打开。`,
  }
}

function toRelativePath(parentRelativePath, entryName) {
  return path.posix.join(parentRelativePath.replace(/\\/g, '/'), entryName).replace(/^\//, '')
}

export async function listWorkspaceFilesOnDisk(localRootPath, relativePath = '', options = {}) {
  const target = resolveWorkspacePath(localRootPath, relativePath)
  const entries = await fs.readdir(target, { withFileTypes: true })
  const filtered = entries.filter((entry) => options.showHiddenFiles || !entry.name.startsWith('.'))
  const sorted = [...filtered].sort((a, b) => {
    if (a.isDirectory() && !b.isDirectory()) return -1
    if (!a.isDirectory() && b.isDirectory()) return 1
    return a.name.localeCompare(b.name)
  })
  return Promise.all(sorted.map(async (entry) => {
    const entryPath = path.join(target, entry.name)
    const stat = await fs.stat(entryPath)
    const nextRelativePath = toRelativePath(relativePath, entry.name)
    return {
      key: nextRelativePath,
      name: entry.name,
      relativePath: nextRelativePath,
      isDir: entry.isDirectory(),
      size: stat.size,
      updatedAt: stat.mtime.toISOString(),
      previewKind: entry.isDirectory() ? 'directory' : fileKindForPath(entry.name),
    }
  }))
}

export async function readWorkspaceFileFromDisk(localRootPath, relativePath) {
  const target = resolveWorkspacePath(localRootPath, relativePath)
  const stat = await fs.stat(target)
  const kind = fileKindForPath(target)
  if (kind === 'image' || kind === 'pdf' || kind === 'audio' || kind === 'video') {
    if ((kind === 'audio' || kind === 'video') && stat.size > MEDIA_PREVIEW_LIMITS[kind]) {
      return createTooLargePreview(kind, stat.size, target, target)
    }
    const buffer = await fs.readFile(target)
    const mimeType = inferMimeType(target, kind)
    return {
      kind,
      size: stat.size,
      mimeType,
      dataUrl: `data:${mimeType};base64,${buffer.toString('base64')}`,
      absolutePath: target,
      previewState: 'ready',
    }
  }
  if (kind === 'binary') {
    return {
      kind,
      size: stat.size,
      absolutePath: target,
    }
  }
  const content = await fs.readFile(target, 'utf-8')
  return {
    kind,
    size: stat.size,
    content,
    absolutePath: target,
  }
}

export async function writeWorkspaceFileToDisk(localRootPath, relativePath, content) {
  const target = resolveWorkspacePath(localRootPath, relativePath)
  await fs.mkdir(path.dirname(target), { recursive: true })
  await fs.writeFile(target, content ?? '', 'utf-8')
  return { ok: true, absolutePath: target }
}

export async function importLocalFileToWorkspace(localRootPath, localPath, targetRelativePath) {
  const sourcePath = path.resolve(String(localPath || ''))
  if (!sourcePath) {
    throw new Error('导入源文件无效')
  }
  const targetRelative = sanitizeRelativePath(targetRelativePath) || path.basename(sourcePath)
  const target = resolveWorkspacePath(localRootPath, targetRelative)
  await fs.mkdir(path.dirname(target), { recursive: true })
  await fs.copyFile(sourcePath, target)
  return {
    ok: true,
    absolutePath: target,
    relativePath: targetRelative,
  }
}

export async function mkdirWorkspacePathOnDisk(localRootPath, relativePath) {
  const target = resolveWorkspacePath(localRootPath, relativePath)
  await fs.mkdir(target, { recursive: true })
  return { ok: true, absolutePath: target }
}

export async function renameWorkspacePathOnDisk(localRootPath, fromRelativePath, toRelativePath) {
  const fromTarget = resolveWorkspacePath(localRootPath, fromRelativePath)
  const toTarget = resolveWorkspacePath(localRootPath, toRelativePath)
  await fs.mkdir(path.dirname(toTarget), { recursive: true })
  await fs.rename(fromTarget, toTarget)
  return { ok: true, fromAbsolutePath: fromTarget, toAbsolutePath: toTarget }
}

export async function deleteWorkspacePathOnDisk(localRootPath, relativePath) {
  const target = resolveWorkspacePath(localRootPath, relativePath)
  const trashRoot = resolveWorkspacePath(localRootPath, '.trash')
  await fs.mkdir(trashRoot, { recursive: true })
  const trashName = `${path.basename(relativePath)}-${Date.now()}`
  const trashTarget = path.join(trashRoot, trashName)
  await fs.rename(target, trashTarget)
  return {
    ok: true,
    trashedTo: trashTarget,
  }
}
