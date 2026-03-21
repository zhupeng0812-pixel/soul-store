import http from 'node:http'
import path from 'node:path'
import { randomUUID } from 'node:crypto'

const DEFAULT_HOST = '127.0.0.1'
const DEFAULT_IDLE_TIMEOUT_MS = 5 * 60 * 1000

const MIME_TYPE_BY_EXTENSION = new Map([
  ['.html', 'text/html; charset=utf-8'],
  ['.htm', 'text/html; charset=utf-8'],
  ['.js', 'application/javascript; charset=utf-8'],
  ['.mjs', 'application/javascript; charset=utf-8'],
  ['.cjs', 'application/javascript; charset=utf-8'],
  ['.css', 'text/css; charset=utf-8'],
  ['.json', 'application/json; charset=utf-8'],
  ['.map', 'application/json; charset=utf-8'],
  ['.svg', 'image/svg+xml'],
  ['.png', 'image/png'],
  ['.jpg', 'image/jpeg'],
  ['.jpeg', 'image/jpeg'],
  ['.gif', 'image/gif'],
  ['.webp', 'image/webp'],
  ['.ico', 'image/x-icon'],
  ['.bmp', 'image/bmp'],
  ['.txt', 'text/plain; charset=utf-8'],
  ['.xml', 'application/xml; charset=utf-8'],
  ['.woff', 'font/woff'],
  ['.woff2', 'font/woff2'],
  ['.ttf', 'font/ttf'],
  ['.otf', 'font/otf'],
  ['.eot', 'application/vnd.ms-fontobject'],
])

function normalizeWorkspaceRelativePath(targetPath, fallbackPath = '') {
  const rawPath = String(targetPath || '').trim().replace(/\\/g, '/')
  const fallback = String(fallbackPath || '').trim().replace(/\\/g, '/').replace(/^\/+/, '')
  const withFallback = rawPath === '' || rawPath === '/' ? fallback : rawPath
  const withoutLeadingSlash = withFallback.replace(/^\/+/, '')
  const withIndex = withoutLeadingSlash.endsWith('/') ? `${withoutLeadingSlash}index.html` : withoutLeadingSlash
  const normalized = path.posix.normalize(withIndex)
  if (!normalized || normalized === '.' || normalized === '..' || normalized.startsWith('../')) {
    return null
  }
  return normalized.replace(/^\/+/, '')
}

function encodePreviewPath(relativePath) {
  return String(relativePath || '')
    .split('/')
    .filter(Boolean)
    .map((segment) => encodeURIComponent(segment))
    .join('/')
}

function inferMimeType(relativePath, fallbackContentType = null) {
  const fallback = String(fallbackContentType || '').trim()
  const extension = path.posix.extname(String(relativePath || '').trim().toLowerCase())
  const inferred = MIME_TYPE_BY_EXTENSION.get(extension) || null
  const fallbackBaseType = fallback.split(';')[0]?.trim().toLowerCase() || ''

  if (fallbackBaseType && !['application/octet-stream', 'text/plain'].includes(fallbackBaseType)) {
    return fallback
  }

  return inferred || fallback || 'application/octet-stream'
}

function isMissingRemoteFileError(error) {
  const message = error instanceof Error ? error.message : String(error || '')
  return /不存在|不可见|404/i.test(message)
}

function respondJson(response, statusCode, payload) {
  response.writeHead(statusCode, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store, max-age=0',
  })
  response.end(JSON.stringify(payload))
}

function listen(server, host) {
  return new Promise((resolve, reject) => {
    const handleError = (error) => {
      server.off('listening', handleListening)
      reject(error)
    }
    const handleListening = () => {
      server.off('error', handleError)
      resolve()
    }
    server.once('error', handleError)
    server.once('listening', handleListening)
    server.listen(0, host)
  })
}

function closeServer(server) {
  return new Promise((resolve) => {
    server.close(() => resolve())
  })
}

function createServerRequestHandler(session, resolveRemoteFile, idleTimeoutMs, disposePreview) {
  return async (request, response) => {
    session.lastAccessAt = Date.now()
    if (session.disposeTimer) {
      clearTimeout(session.disposeTimer)
    }
    session.disposeTimer = setTimeout(() => {
      void disposePreview(session.previewId)
    }, idleTimeoutMs)

    if (!['GET', 'HEAD'].includes(request.method || 'GET')) {
      response.writeHead(405, {
        'Content-Type': 'text/plain; charset=utf-8',
        Allow: 'GET, HEAD',
      })
      response.end('Method Not Allowed')
      return
    }

    const requestUrl = new URL(request.url || '/', `http://${session.host}:${session.port}`)
    const relativePath = normalizeWorkspaceRelativePath(requestUrl.pathname, session.entryPath)
    if (!relativePath) {
      respondJson(response, 404, { detail: 'Preview asset not found' })
      return
    }

    try {
      const asset = await resolveRemoteFile(session.instanceId, relativePath)
      const mimeType = inferMimeType(relativePath, asset?.contentType)
      response.writeHead(200, {
        'Content-Type': mimeType,
        'Cache-Control': 'no-store, max-age=0',
        'X-Content-Type-Options': 'nosniff',
      })
      if ((request.method || 'GET') === 'HEAD') {
        response.end()
        return
      }
      response.end(asset.buffer)
    } catch (error) {
      if (isMissingRemoteFileError(error)) {
        respondJson(response, 404, {
          detail: `Preview asset not found: ${relativePath}`,
        })
        return
      }
      respondJson(response, 502, {
        detail: error instanceof Error ? error.message : 'Failed to load remote preview asset',
      })
    }
  }
}

export function createRemoteHtmlPreviewManager(options = {}) {
  const host = String(options.host || DEFAULT_HOST).trim() || DEFAULT_HOST
  const idleTimeoutMs = Math.max(Number(options.idleTimeoutMs) || DEFAULT_IDLE_TIMEOUT_MS, 15 * 1000)
  const resolveRemoteFile =
    typeof options.resolveRemoteFile === 'function'
      ? options.resolveRemoteFile
      : async (instanceId, relativePath) => {
          const cloudManagerModule = await import('./cloud-manager.mjs')
          return cloudManagerModule.fetchRemoteFileAsset(instanceId, relativePath)
        }
  const sessions = new Map()

  async function disposePreview(previewId) {
    const session = sessions.get(previewId)
    if (!session) {
      return { ok: true }
    }
    sessions.delete(previewId)
    if (session.disposeTimer) {
      clearTimeout(session.disposeTimer)
      session.disposeTimer = null
    }
    await closeServer(session.server).catch(() => {})
    return { ok: true }
  }

  async function createPreview(instanceId, relativePath) {
    const normalizedInstanceId = String(instanceId || '').trim()
    const entryPath = normalizeWorkspaceRelativePath(relativePath)
    if (!normalizedInstanceId) {
      throw new Error('缺少远程实例 ID')
    }
    if (!entryPath || !/\.html?$/i.test(entryPath)) {
      throw new Error('当前文件不是 HTML 页面')
    }

    const previewId = randomUUID()
    const session = {
      previewId,
      instanceId: normalizedInstanceId,
      entryPath,
      host,
      port: 0,
      lastAccessAt: Date.now(),
      disposeTimer: null,
      server: null,
    }

    const server = http.createServer(
      createServerRequestHandler(session, resolveRemoteFile, idleTimeoutMs, disposePreview),
    )
    server.on('clientError', (_error, socket) => {
      socket.end('HTTP/1.1 400 Bad Request\r\n\r\n')
    })
    session.server = server

    await listen(server, host)
    const address = server.address()
    session.port = typeof address === 'object' && address ? address.port : 0
    session.disposeTimer = setTimeout(() => {
      void disposePreview(previewId)
    }, idleTimeoutMs)
    sessions.set(previewId, session)

    return {
      ok: true,
      previewId,
      entryPath,
      url: `http://${host}:${session.port}/${encodePreviewPath(entryPath)}`,
    }
  }

  async function disposeAll() {
    await Promise.all([...sessions.keys()].map((previewId) => disposePreview(previewId)))
    return { ok: true }
  }

  return {
    createPreview,
    disposePreview,
    disposeAll,
  }
}

const defaultRemoteHtmlPreviewManager = createRemoteHtmlPreviewManager()

export async function createRemoteHtmlPreview(instanceId, relativePath) {
  return defaultRemoteHtmlPreviewManager.createPreview(instanceId, relativePath)
}

export async function disposeRemoteHtmlPreview(previewId) {
  return defaultRemoteHtmlPreviewManager.disposePreview(previewId)
}

export async function disposeRemoteHtmlPreviewSessions() {
  return defaultRemoteHtmlPreviewManager.disposeAll()
}
