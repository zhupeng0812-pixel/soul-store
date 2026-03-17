import fs from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { app } from 'electron'
import { autoUpdater } from 'electron-updater'
import {
  createDesktopUpdateState,
  DESKTOP_UPDATE_NOT_CONFIGURED_DETAIL,
  formatDownloadProgressDetail,
  normalizeUpdateBaseUrl,
  normalizeUpdateReleaseDate,
} from './update-shared.mjs'

let updateState = createDesktopUpdateState(app.getVersion())
let updateEventBroadcaster = null
let updateManagerInitialized = false
let updaterConfigured = false
let updaterListenersRegistered = false
let pendingUpdateCheck = null

function getCurrentVersion() {
  return app.getVersion()
}

function getUpdateConfigCandidates() {
  return [
    path.join(process.resourcesPath, 'app-update.yml'),
    path.join(app.getAppPath(), 'dev-app-update.yml'),
  ]
}

async function hasEmbeddedUpdateConfig() {
  for (const candidate of getUpdateConfigCandidates()) {
    try {
      await fs.access(candidate)
      return true
    } catch {
      continue
    }
  }
  return false
}

function snapshotUpdateState() {
  return { ...updateState }
}

function broadcastUpdateState() {
  updateEventBroadcaster?.(snapshotUpdateState())
}

function setUpdateState(patch) {
  updateState = {
    ...updateState,
    currentVersion: getCurrentVersion(),
    ...patch,
  }
  broadcastUpdateState()
  return snapshotUpdateState()
}

function normalizeUpdateErrorMessage(error) {
  if (error instanceof Error) {
    const detail = error.message.trim()
    if (detail) {
      return `更新检查失败：${detail}`
    }
  }
  const fallback = String(error || '').trim()
  return fallback ? `更新检查失败：${fallback}` : '更新检查失败，请稍后重试。'
}

function registerAutoUpdaterListeners() {
  if (updaterListenersRegistered) {
    return
  }
  updaterListenersRegistered = true

  autoUpdater.autoDownload = false
  autoUpdater.autoInstallOnAppQuit = true

  autoUpdater.on('checking-for-update', () => {
    setUpdateState({
      supported: true,
      status: 'checking',
      detail: '正在检查更新…',
      canInstall: false,
      downloadPercent: null,
      downloadedBytes: null,
      totalBytes: null,
    })
  })

  autoUpdater.on('update-not-available', (info) => {
    setUpdateState({
      supported: true,
      latestVersion: info?.version || getCurrentVersion(),
      releaseDate: normalizeUpdateReleaseDate(info?.releaseDate),
      status: 'up_to_date',
      detail: '当前已是最新版本。',
      canInstall: false,
      downloadPercent: null,
      downloadedBytes: null,
      totalBytes: null,
    })
  })

  autoUpdater.on('update-available', (info) => {
    setUpdateState({
      supported: true,
      latestVersion: info?.version || null,
      releaseDate: normalizeUpdateReleaseDate(info?.releaseDate),
      status: 'update_available',
      detail: info?.version ? `发现新版本 ${info.version}，正在准备下载…` : '发现新版本，正在准备下载…',
      canInstall: false,
      downloadPercent: null,
      downloadedBytes: null,
      totalBytes: null,
    })
    void autoUpdater.downloadUpdate().catch((error) => {
      setUpdateState({
        status: 'error',
        detail: normalizeUpdateErrorMessage(error),
        canInstall: false,
      })
    })
  })

  autoUpdater.on('download-progress', (progress) => {
    setUpdateState({
      supported: true,
      status: 'downloading',
      detail: formatDownloadProgressDetail(progress),
      downloadPercent: Number.isFinite(progress?.percent) ? progress.percent : null,
      downloadedBytes: Number.isFinite(progress?.transferred) ? progress.transferred : null,
      totalBytes: Number.isFinite(progress?.total) ? progress.total : null,
      canInstall: false,
    })
  })

  autoUpdater.on('update-downloaded', (info) => {
    setUpdateState({
      supported: true,
      latestVersion: info?.version || updateState.latestVersion,
      releaseDate: normalizeUpdateReleaseDate(info?.releaseDate || updateState.releaseDate),
      status: 'downloaded',
      detail: info?.version ? `新版本 ${info.version} 已下载完成，重启后安装。` : '更新已下载完成，重启后安装。',
      downloadPercent: 100,
      downloadedBytes: updateState.totalBytes ?? updateState.downloadedBytes,
      canInstall: true,
    })
  })

  autoUpdater.on('error', (error) => {
    setUpdateState({
      supported: updaterConfigured,
      status: 'error',
      detail: normalizeUpdateErrorMessage(error),
      canInstall: false,
    })
  })
}

export async function initializeUpdateManager() {
  if (updateManagerInitialized) {
    return snapshotUpdateState()
  }
  updateManagerInitialized = true

  const manualBaseUrl = normalizeUpdateBaseUrl(process.env.SOUL_DESKTOP_UPDATE_BASE_URL)
  const embeddedConfigExists = await hasEmbeddedUpdateConfig()

  if (!manualBaseUrl && !embeddedConfigExists) {
    return setUpdateState({
      supported: false,
      status: 'not_configured',
      detail: DESKTOP_UPDATE_NOT_CONFIGURED_DETAIL,
      canInstall: false,
    })
  }

  if (manualBaseUrl) {
    autoUpdater.setFeedURL({
      provider: 'generic',
      url: manualBaseUrl,
    })
  }

  updaterConfigured = true
  registerAutoUpdaterListeners()

  return setUpdateState({
    supported: true,
    status: 'idle',
    detail: '已接入自动更新通道，可手动检查更新。',
    canInstall: false,
  })
}

export function setUpdateEventBroadcaster(listener) {
  updateEventBroadcaster = typeof listener === 'function' ? listener : null
}

export function getUpdateState() {
  return snapshotUpdateState()
}

export async function checkForUpdates() {
  await initializeUpdateManager()
  if (!updaterConfigured) {
    return snapshotUpdateState()
  }
  if (pendingUpdateCheck) {
    return pendingUpdateCheck
  }

  pendingUpdateCheck = (async () => {
    try {
      await autoUpdater.checkForUpdates()
      return snapshotUpdateState()
    } catch (error) {
      setUpdateState({
        supported: true,
        status: 'error',
        detail: normalizeUpdateErrorMessage(error),
        canInstall: false,
      })
      return snapshotUpdateState()
    } finally {
      pendingUpdateCheck = null
    }
  })()

  return pendingUpdateCheck
}

export async function installDownloadedUpdate() {
  await initializeUpdateManager()
  if (!updaterConfigured) {
    throw new Error(DESKTOP_UPDATE_NOT_CONFIGURED_DETAIL)
  }
  if (!updateState.canInstall || updateState.status !== 'downloaded') {
    throw new Error('更新尚未下载完成，请稍后再试。')
  }

  setUpdateState({
    supported: true,
    detail: '正在退出并安装更新…',
  })

  setTimeout(() => {
    autoUpdater.quitAndInstall()
  }, 50)

  return { ok: true }
}
