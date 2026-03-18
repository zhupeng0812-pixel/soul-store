import { spawn } from 'node:child_process'
import { createWriteStream } from 'node:fs'
import fs from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { Readable, Transform } from 'node:stream'
import { pipeline } from 'node:stream/promises'
import { app } from 'electron'
import { getSettings } from './state.mjs'
import {
  buildClientUpdateCheckUrl,
  createDesktopUpdateState,
  DESKTOP_UPDATE_NOT_CONFIGURED_DETAIL,
  DESKTOP_UPDATE_UNSUPPORTED_DETAIL,
  formatDownloadProgressDetail,
  normalizeServerOrigin,
  normalizeUpdateReleaseDate,
  parseContentDispositionFilename,
  resolveAbsoluteUrl,
  resolveClientUpdateChannel,
  resolveClientUpdatePlatform,
  sanitizeDownloadedFilename,
} from './update-shared.mjs'

let updateState = createDesktopUpdateState(app.getVersion())
let updateEventBroadcaster = null
let activeDownloadKey = null
let activeDownloadPromise = null
const updateChannel = resolveClientUpdateChannel(process.env.SOUL_DESKTOP_UPDATE_CHANNEL)

function snapshotUpdateState() {
  return { ...updateState }
}

function broadcastUpdateState() {
  updateEventBroadcaster?.(snapshotUpdateState())
}

function setUpdateState(patch) {
  updateState = {
    ...updateState,
    currentVersion: app.getVersion(),
    ...patch,
  }
  broadcastUpdateState()
  return snapshotUpdateState()
}

async function fileExists(targetPath) {
  if (!targetPath) return false
  try {
    await fs.access(targetPath)
    return true
  } catch {
    return false
  }
}

async function resolveUpdateContext() {
  const platform = resolveClientUpdatePlatform(process.platform)
  if (!platform) {
    return {
      platform: null,
      serverUrl: null,
      supported: false,
      detail: DESKTOP_UPDATE_UNSUPPORTED_DETAIL,
    }
  }
  const settings = await getSettings()
  const serverUrl = normalizeServerOrigin(settings?.account?.serverUrl)
  if (!serverUrl) {
    return {
      platform,
      serverUrl: null,
      supported: false,
      detail: DESKTOP_UPDATE_NOT_CONFIGURED_DETAIL,
    }
  }
  return {
    platform,
    serverUrl,
    supported: true,
    detail: '已连接更新服务，可手动检查更新。',
  }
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

async function fetchJson(url) {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 30000)
  try {
    const response = await fetch(url, {
      method: 'GET',
      signal: controller.signal,
      headers: { Accept: 'application/json' },
    })
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }
    return await response.json()
  } finally {
    clearTimeout(timeout)
  }
}

async function prepareDownloadTarget(version, filename) {
  const updateDir = path.join(app.getPath('temp'), 'soul-desktop', 'updates')
  await fs.mkdir(updateDir, { recursive: true })
  const targetName = sanitizeDownloadedFilename(
    filename,
    version ? `soul-desktop-${version}` : 'soul-desktop-update.bin',
  )
  return {
    targetName,
    targetPath: path.join(updateDir, `${Date.now()}-${targetName}`),
  }
}

async function downloadUpdateAsset({ version, downloadUrl }) {
  const response = await fetch(downloadUrl)
  if (!response.ok || !response.body) {
    throw new Error(`下载更新失败：HTTP ${response.status}`)
  }

  const filename =
    parseContentDispositionFilename(response.headers.get('content-disposition'))
    || path.basename(new URL(response.url).pathname)
    || null

  const { targetName, targetPath } = await prepareDownloadTarget(version, filename)
  const totalBytes = Number(response.headers.get('content-length') || Number.NaN)
  let downloadedBytes = 0

  setUpdateState({
    status: 'downloading',
    detail: formatDownloadProgressDetail({ percent: null, transferred: 0, total: totalBytes }),
    downloadPercent: null,
    downloadedBytes: 0,
    totalBytes: Number.isFinite(totalBytes) ? totalBytes : null,
    canInstall: false,
    downloadedFileName: targetName,
    downloadedFilePath: targetPath,
  })

  const progressTap = new Transform({
    transform(chunk, _encoding, callback) {
      downloadedBytes += chunk.length
      const percent = Number.isFinite(totalBytes) && totalBytes > 0 ? (downloadedBytes / totalBytes) * 100 : null
      setUpdateState({
        status: 'downloading',
        detail: formatDownloadProgressDetail({
          percent,
          transferred: downloadedBytes,
          total: totalBytes,
        }),
        downloadPercent: percent,
        downloadedBytes,
        totalBytes: Number.isFinite(totalBytes) ? totalBytes : null,
        canInstall: false,
      })
      callback(null, chunk)
    },
  })

  try {
    await pipeline(Readable.fromWeb(response.body), progressTap, createWriteStream(targetPath))
  } catch (error) {
    await fs.rm(targetPath, { force: true }).catch(() => {})
    throw error
  }

  setUpdateState({
    status: 'downloaded',
    detail: version ? `新版本 ${version} 已下载完成，点击安装即可继续。` : '更新已下载完成，点击安装即可继续。',
    downloadPercent: 100,
    downloadedBytes,
    totalBytes: Number.isFinite(totalBytes) ? totalBytes : downloadedBytes,
    canInstall: true,
    downloadedFileName: targetName,
    downloadedFilePath: targetPath,
  })
}

function startDetached(command, args = []) {
  const child = spawn(command, args, {
    detached: true,
    stdio: 'ignore',
  })
  child.unref()
}

async function launchDownloadedInstaller(filePath) {
  const ext = path.extname(filePath).toLowerCase()
  if (process.platform === 'win32') {
    if (ext === '.msi') {
      startDetached('msiexec.exe', ['/i', filePath])
    } else {
      startDetached(filePath)
    }
    setTimeout(() => {
      app.quit()
    }, 250)
    return
  }

  if (process.platform === 'darwin') {
    startDetached('open', [filePath])
    setUpdateState({
      detail: '安装包已打开，请按系统提示完成升级。',
    })
    return
  }

  throw new Error(DESKTOP_UPDATE_UNSUPPORTED_DETAIL)
}

async function refreshCapabilityState() {
  const context = await resolveUpdateContext()
  if (!context.supported) {
    return setUpdateState({
      supported: false,
      status: 'not_configured',
      detail: context.detail,
      canInstall: false,
    })
  }
  return setUpdateState({
    supported: true,
    status:
      updateState.supported
      && ['checking', 'update_available', 'downloading', 'downloaded', 'up_to_date', 'error'].includes(updateState.status)
        ? updateState.status
        : 'idle',
    detail:
      updateState.supported
      && updateState.status !== 'not_configured'
      && updateState.detail
        ? updateState.detail
        : context.detail,
  })
}

export async function initializeUpdateManager() {
  return refreshCapabilityState()
}

export function setUpdateEventBroadcaster(listener) {
  updateEventBroadcaster = typeof listener === 'function' ? listener : null
}

export async function getUpdateState() {
  return refreshCapabilityState()
}

export async function checkForUpdates() {
  const context = await resolveUpdateContext()
  if (!context.supported) {
    return setUpdateState({
      supported: false,
      status: 'not_configured',
      detail: context.detail,
      canInstall: false,
    })
  }

  setUpdateState({
    supported: true,
    status: 'checking',
    detail: '正在检查更新…',
    canInstall: false,
    downloadPercent: null,
    downloadedBytes: null,
    totalBytes: null,
  })

  try {
    const payload = await fetchJson(
      buildClientUpdateCheckUrl(context.serverUrl, {
        product: 'desktop',
        platform: context.platform,
        channel: updateChannel,
        current_version: app.getVersion(),
      }),
    )

    const latestVersion = payload?.latest_version ? String(payload.latest_version) : null
    const downloadUrl = resolveAbsoluteUrl(context.serverUrl, payload?.download_url)
    const downloadPageUrl = resolveAbsoluteUrl(context.serverUrl, payload?.download_page_url)
    const upgradeNotes = payload?.upgrade_notes ? String(payload.upgrade_notes) : null

    if (!payload?.has_update) {
      return setUpdateState({
        supported: true,
        latestVersion: latestVersion || app.getVersion(),
        releaseDate: normalizeUpdateReleaseDate(payload?.published_at),
        status: 'up_to_date',
        detail: '当前已是最新版本。',
        canInstall: false,
        upgradeNotes,
        downloadUrl,
        downloadPageUrl,
      })
    }

    if (!downloadUrl) {
      return setUpdateState({
        supported: true,
        latestVersion,
        releaseDate: normalizeUpdateReleaseDate(payload?.published_at),
        status: 'update_available',
        detail: latestVersion ? `发现新版本 ${latestVersion}，但暂时没有可用下载地址。` : '发现新版本，但暂时没有可用下载地址。',
        canInstall: false,
        upgradeNotes,
        downloadUrl: null,
        downloadPageUrl,
      })
    }

    const downloadedAlready =
      latestVersion
      && updateState.status === 'downloaded'
      && updateState.latestVersion === latestVersion
      && updateState.downloadUrl === downloadUrl
      && (await fileExists(updateState.downloadedFilePath))

    if (downloadedAlready) {
      return setUpdateState({
        supported: true,
        latestVersion,
        releaseDate: normalizeUpdateReleaseDate(payload?.published_at),
        status: 'downloaded',
        detail: `新版本 ${latestVersion} 已下载完成，点击安装即可继续。`,
        canInstall: true,
        upgradeNotes,
        downloadUrl,
        downloadPageUrl,
      })
    }

    setUpdateState({
      supported: true,
      latestVersion,
      releaseDate: normalizeUpdateReleaseDate(payload?.published_at),
      status: 'update_available',
      detail: latestVersion ? `发现新版本 ${latestVersion}，正在下载…` : '发现新版本，正在下载…',
      canInstall: false,
      upgradeNotes,
      downloadUrl,
      downloadPageUrl,
      downloadedFileName: null,
      downloadedFilePath: null,
    })

    const downloadKey = `${latestVersion || 'unknown'}:${downloadUrl}`
    if (activeDownloadKey !== downloadKey || !activeDownloadPromise) {
      activeDownloadKey = downloadKey
      activeDownloadPromise = downloadUpdateAsset({
        version: latestVersion,
        downloadUrl,
      }).catch((error) => {
        setUpdateState({
          supported: true,
          status: 'error',
          detail: normalizeUpdateErrorMessage(error),
          canInstall: false,
        })
      }).finally(() => {
        activeDownloadPromise = null
      })
    }

    return snapshotUpdateState()
  } catch (error) {
    return setUpdateState({
      supported: true,
      status: 'error',
      detail: normalizeUpdateErrorMessage(error),
      canInstall: false,
    })
  }
}

export async function installDownloadedUpdate() {
  const context = await resolveUpdateContext()
  if (!context.supported) {
    throw new Error(context.detail)
  }
  if (!updateState.canInstall || updateState.status !== 'downloaded' || !updateState.downloadedFilePath) {
    throw new Error('更新尚未下载完成，请稍后再试。')
  }
  if (!(await fileExists(updateState.downloadedFilePath))) {
    throw new Error('更新安装包不存在，请重新检查更新。')
  }

  setUpdateState({
    supported: true,
    detail: process.platform === 'win32' ? '正在启动安装器并退出应用…' : '正在打开安装包…',
  })

  await launchDownloadedInstaller(updateState.downloadedFilePath)
  return { ok: true }
}
