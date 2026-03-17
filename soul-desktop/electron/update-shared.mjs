export const DESKTOP_UPDATE_NOT_CONFIGURED_DETAIL =
  '当前版本未接入自动更新发布通道，请使用安装包手动升级。'

export function normalizeUpdateBaseUrl(value) {
  const normalized = String(value || '').trim().replace(/\/+$/, '')
  if (!normalized) {
    return null
  }
  if (!/^https?:\/\//i.test(normalized)) {
    return null
  }
  return normalized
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
