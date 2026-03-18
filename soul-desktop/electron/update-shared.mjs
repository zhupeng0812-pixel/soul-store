import path from 'node:path'

export const DESKTOP_UPDATE_NOT_CONFIGURED_DETAIL = '当前未配置可用的服务端地址，无法检查更新。'
export const DESKTOP_UPDATE_UNSUPPORTED_DETAIL = '当前平台暂未接入自动更新。'
export const DESKTOP_UPDATE_DEFAULT_CHANNEL = 'stable'
export const DESKTOP_UPDATE_ALLOWED_CHANNELS = ['stable', 'beta', 'internal']

export function normalizeServerOrigin(value) {
  const raw = String(value || '').trim()
  if (!raw) {
    return null
  }
  try {
    const url = new URL(raw)
    if (!/^https?:$/i.test(url.protocol)) {
      return null
    }
    url.hash = ''
    url.search = ''
    url.pathname = url.pathname.replace(/\/+$/, '')
    return url.toString().replace(/\/+$/, '')
  } catch {
    return null
  }
}

export function resolveClientUpdatePlatform(platform) {
  if (platform === 'win32') {
    return 'windows'
  }
  if (platform === 'darwin') {
    return 'macos'
  }
  return null
}

export function resolveClientUpdateChannel(value) {
  const raw = String(value || '').trim().toLowerCase()
  if (!raw) {
    return DESKTOP_UPDATE_DEFAULT_CHANNEL
  }
  return DESKTOP_UPDATE_ALLOWED_CHANNELS.includes(raw) ? raw : DESKTOP_UPDATE_DEFAULT_CHANNEL
}

export function createDesktopUpdateState(currentVersion, patch = {}) {
  return {
    supported: false,
    currentVersion,
    latestVersion: null,
    status: 'not_configured',
    detail: DESKTOP_UPDATE_NOT_CONFIGURED_DETAIL,
    releaseDate: null,
    downloadPercent: null,
    downloadedBytes: null,
    totalBytes: null,
    canInstall: false,
    upgradeNotes: null,
    downloadUrl: null,
    downloadPageUrl: null,
    downloadedFileName: null,
    downloadedFilePath: null,
    ...patch,
  }
}

export function formatByteSize(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) {
    return '0 B'
  }
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let value = bytes
  let unitIndex = 0
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024
    unitIndex += 1
  }
  const digits = value >= 100 || unitIndex === 0 ? 0 : value >= 10 ? 1 : 2
  return `${value.toFixed(digits)} ${units[unitIndex]}`
}

export function formatDownloadProgressDetail(progress) {
  const percent = Number.isFinite(progress?.percent) ? Math.max(0, Math.min(100, progress.percent)) : null
  const transferred = Number.isFinite(progress?.transferred) ? progress.transferred : null
  const total = Number.isFinite(progress?.total) ? progress.total : null
  const ratioLabel = transferred !== null && total !== null ? `${formatByteSize(transferred)} / ${formatByteSize(total)}` : null

  if (percent === null && !ratioLabel) {
    return '正在下载更新…'
  }
  if (percent === null) {
    return `正在下载更新… ${ratioLabel}`
  }

  const percentLabel = `${percent.toFixed(percent >= 10 ? 0 : 1)}%`
  return ratioLabel ? `正在下载更新… ${percentLabel} (${ratioLabel})` : `正在下载更新… ${percentLabel}`
}

export function normalizeUpdateReleaseDate(value) {
  if (!value) {
    return null
  }
  const nextDate = new Date(value)
  return Number.isNaN(nextDate.getTime()) ? null : nextDate.toISOString()
}

export function resolveAbsoluteUrl(baseUrl, relativeOrAbsoluteUrl) {
  const raw = String(relativeOrAbsoluteUrl || '').trim()
  if (!raw) {
    return null
  }
  try {
    return new URL(raw, baseUrl).toString()
  } catch {
    return null
  }
}

export function buildClientUpdateCheckUrl(serverUrl, params) {
  const url = new URL('/api/v1/public/client-updates/check', `${serverUrl}/`)
  Object.entries(params).forEach(([key, value]) => {
    if (value == null || value === '') {
      return
    }
    url.searchParams.set(key, String(value))
  })
  return url.toString()
}

export function parseContentDispositionFilename(value) {
  const raw = String(value || '')
  if (!raw) {
    return null
  }
  const filenameStarMatch = raw.match(/filename\*\s*=\s*UTF-8''([^;]+)/i)
  if (filenameStarMatch?.[1]) {
    try {
      return decodeURIComponent(filenameStarMatch[1].trim().replace(/^"(.*)"$/, '$1'))
    } catch {
      return filenameStarMatch[1].trim().replace(/^"(.*)"$/, '$1')
    }
  }
  const filenameMatch = raw.match(/filename\s*=\s*("?)([^";]+)\1/i)
  return filenameMatch?.[2]?.trim() || null
}

export function sanitizeDownloadedFilename(filename, fallbackName = 'soul-desktop-update.bin') {
  const candidate = path.basename(String(filename || '').trim() || fallbackName)
  return candidate.replace(/[\\/:*?"<>|]+/g, '-').replace(/\s+/g, '-').slice(0, 160) || fallbackName
}
