import { app, BrowserWindow, clipboard, dialog, ipcMain, session, shell } from 'electron'
import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import {
  isAllowedInAppNavigation,
  isEmbeddedBrowserBlankUrl,
  normalizeSafeEmbeddedBrowserUrl,
  normalizeSafeExternalUrl,
} from '../shared/external-links.mjs'
import {
  createSession,
  createWorkspace,
  deleteWorkspace,
  deleteSession,
  exportDiagnostics,
  getDesktopPathInfo,
  getLaunchState,
  getRemoteDirectoryCatalog,
  getSecret,
  getSettings,
  getSession,
  getWorkspace,
  getWorkspaceViewState,
  listRunEvents,
  listSessionArtifacts,
  listSessionMessages,
  listSessionRuns,
  listWorkspaceActionRecords,
  listWorkspaceSessions,
  listRecentWorkspaces,
  listWorkspaceFiles,
  listWorkspaces,
  markAppExitClean,
  markAppLaunch,
  importWorkspaceLocalFile,
  mkdirWorkspacePath,
  readWorkspaceFile,
  cloneWorkspaceToLocalTemp,
  upgradeWorkspaceToLocalShell,
  renameWorkspacePath,
  setSecret,
  touchWorkspace,
  updateSettings,
  updateSession,
  updateWorkspaceViewState,
  updateWorkspace,
  writeWorkspaceFile,
  deleteWorkspacePath,
} from './state.mjs'
import {
  cancelDesktopRun,
  respondDesktopTool,
  setRuntimeEventBroadcaster,
  startDesktopRun,
  testDesktopProvider,
  testDesktopModel,
} from './runtime-manager.mjs'
import {
  createRemoteEnvironmentTask,
  cloudLogin,
  cloudLoginWithDingtalk,
  cloudLogout,
  deleteRemoteChatSession,
  downloadRemoteFile,
  getCloudSession,
  getDingtalkConfig,
  getDingtalkDocsAuthorizationRequest,
  getDingtalkDocsAuthorizationStatus,
  getDingtalkDocsEditTimeline,
  getDingtalkDocsEditSession,
  getDingtalkDocsResource,
  getDingtalkDesktopLoginStatus,
  getDingtalkLoginOptions,
  issueDingtalkDocsEditExecutionHandoff,
  deleteRemoteInstanceRequest,
  getRemoteEnvironmentOverview,
  getRemoteEnvironmentTask,
  getRemoteInstanceRequest,
  getRemoteChannelSettings,
  getRemoteOpenClawConfig,
  getRemoteOfficeConfig,
  getRemoteLogSummary,
  listRemoteAppSkills,
  listRemoteEnvironmentRecipes,
  listRemoteEnvironmentTasks,
  listRemoteInstanceSkillCatalog,
  listRemoteRuntimeSkills,
  installRemoteSkill,
  deleteRemoteWorkspace,
  listRemoteInstanceModels,
  listRemoteRuntimeModels,
  listRemoteChatMessages,
  listRemoteChatSessions,
  listRemoteFiles,
  listRemoteInstanceRequests,
  listRemoteInstanceSkills,
  listRemoteModels,
  listRemoteSkills,
  listRemoteSouls,
  listRemoteWorkspaces,
  listRemoteWorkspacesPage,
  listRemoteCronJobs,
  getRemoteCronJob,
  updateRemoteCronJob,
  updateRemoteChannelSettings,
  updateRemoteOpenClawConfig,
  runRemoteCronJob,
  deleteRemoteCronJob,
  listRemoteCronRuns,
  mkdirRemoteFile,
  openRemoteWorkspace,
  readRemoteFile,
  updateRemoteWorkspace,
  restartRemoteWorkspace,
  renameRemoteChatSession,
  updateRemoteChatSession,
  renameRemoteFile,
  requestRemoteInstance,
  retryRemoteInstanceRequest,
  sendRemoteChatMessage,
  setCloudEventBroadcaster,
  appendDingtalkDocsEditExecutionEvent,
  createDingtalkDocsEditSession,
  createDingtalkDocsFolder,
  finishDingtalkDocsEditExecution,
  startDingtalkDocsAuthorization,
  startDingtalkDocsEditExecution,
  startDingtalkDesktopLogin,
  startRemoteChatStream,
  stopRemoteChatStream,
  uninstallRemoteSkill,
  submitDingtalkDocsEditSessionResult,
  updateRemoteInstanceSkill,
  updateRemoteRuntimeSkill,
  startRemoteFileUpload,
  waitForRemoteFileUpload,
  cancelRemoteFileUpload,
  uploadRemoteFiles,
  writeRemoteFile,
  deleteRemoteFile,
  diagnoseRemoteEnvironment,
  exchangeDingtalkDesktopLogin,
  forceSaveRemoteOfficeDocument,
} from './cloud-manager.mjs'
import { exportDesktopHandoff } from './handoff-manager.mjs'
import {
  disposeOfficeSyncSessions,
  openRemoteOfficeDocument,
  setOfficeSyncEventBroadcaster,
} from './office-sync-manager.mjs'
import {
  checkForUpdates,
  getUpdateState,
  initializeUpdateManager,
  installDownloadedUpdate,
  setUpdateEventBroadcaster,
} from './update-manager.mjs'
import {
  createRemoteHtmlPreview,
  disposeRemoteHtmlPreview,
  disposeRemoteHtmlPreviewSessions,
} from './preview-server.mjs'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const isDev = !app.isPackaged
const isWindows = process.platform === 'win32'
const initialDesktopHash = '/desktop/home'
const shouldOpenDevTools =
  isDev && ['1', 'true', 'yes'].includes(process.env.SOUL_DESKTOP_OPEN_DEVTOOLS?.trim().toLowerCase() ?? '')
const gotSingleInstanceLock = app.requestSingleInstanceLock()
const mainWindowLoadRetryLimit = isDev ? 4 : 2

let mainWindow = null
let startupLogPathPromise = null
let embeddedBrowserSessionConfigured = false
let appQuitRequested = false

const EMBEDDED_BROWSER_PARTITION = 'persist:soul-embedded-browser'

if (!gotSingleInstanceLock) {
  app.quit()
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function getAppIconPath() {
  return path.join(app.getAppPath(), 'public', 'favicon.ico')
}

function serializeForLog(value) {
  if (value instanceof Error) {
    return {
      name: value.name,
      message: value.message,
      stack: value.stack,
    }
  }
  if (value == null) return null
  if (typeof value === 'string') return value
  if (typeof value === 'object') {
    try {
      return JSON.parse(JSON.stringify(value))
    } catch {
      return String(value)
    }
  }
  return value
}

async function getStartupLogPath() {
  if (!startupLogPathPromise) {
    startupLogPathPromise = (async () => {
      const diagnosticsDir = path.join(app.getPath('userData'), 'soul-desktop', 'diagnostics')
      await fs.mkdir(diagnosticsDir, { recursive: true })
      return path.join(diagnosticsDir, `startup-${Date.now()}.log`)
    })()
  }
  return startupLogPathPromise
}

async function appendStartupLog(message, details = null) {
  const payload = details == null ? '' : ` ${JSON.stringify(serializeForLog(details))}`
  const line = `[${new Date().toISOString()}] ${message}${payload}\n`
  try {
    const logPath = await getStartupLogPath()
    await fs.appendFile(logPath, line, 'utf-8')
  } catch {
    // Startup logging is best-effort only.
  }
  console.log(`[desktop:start] ${message}`, details ?? '')
}

function getMainWindowTarget() {
  const devServerUrl = process.env.VITE_DEV_SERVER_URL?.trim()
  if (isDev && devServerUrl) {
    return {
      kind: 'url',
      value: `${devServerUrl}/#${initialDesktopHash}`,
    }
  }
  const fileUrl = pathToFileURL(path.join(__dirname, '../dist/index.html'))
  return {
    kind: 'url',
    value: fileUrl.toString(),
  }
}

async function showStartupFailurePage(window, error) {
  if (!window || window.isDestroyed()) {
    return
  }
  const logPath = await getStartupLogPath().catch(() => '')
  const escapedError = String(error?.message || error || 'Unknown startup error')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
  const escapedLogPath = String(logPath || 'Unavailable')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
  const html = `<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <title>Soul Desktop Startup Failed</title>
    <style>
      :root {
        color-scheme: light;
        font-family: "Segoe UI", sans-serif;
      }
      body {
        margin: 0;
        min-height: 100vh;
        display: flex;
        align-items: center;
        justify-content: center;
        background: linear-gradient(135deg, #f6f0e7 0%, #f1f4f7 100%);
        color: #1f2937;
      }
      main {
        width: min(720px, calc(100vw - 48px));
        border: 1px solid rgba(31, 41, 55, 0.1);
        border-radius: 24px;
        background: rgba(255, 255, 255, 0.92);
        box-shadow: 0 24px 60px rgba(15, 23, 42, 0.12);
        padding: 28px 32px;
      }
      h1 {
        margin: 0 0 12px;
        font-size: 28px;
      }
      p {
        margin: 0 0 12px;
        line-height: 1.6;
      }
      pre {
        margin: 16px 0;
        padding: 16px;
        border-radius: 16px;
        background: #111827;
        color: #f9fafb;
        white-space: pre-wrap;
        word-break: break-word;
        font-family: "Cascadia Code", "SFMono-Regular", Consolas, monospace;
      }
      .meta {
        color: #6b7280;
        font-size: 13px;
      }
    </style>
  </head>
  <body>
    <main>
      <div class="meta">Soul Desktop</div>
      <h1>启动没有成功</h1>
      <p>桌面端已经自动重试过多次，但主页面仍然没有加载出来。</p>
      <p>建议优先使用新的 Windows 启动脚本重新拉起，它会先确认 Vite 页面真正可用，再启动 Electron。</p>
      <pre>${escapedError}</pre>
      <p class="meta">启动日志: ${escapedLogPath}</p>
    </main>
  </body>
</html>`
  await window.loadURL(`data:text/html;charset=utf-8,${encodeURIComponent(html)}`)
}

function openExternalSafely(targetUrl, metadata = {}) {
  const safeUrl = normalizeSafeExternalUrl(targetUrl)
  if (!safeUrl) {
    void appendStartupLog('blocked-external-url', {
      targetUrl,
      ...metadata,
    })
    return false
  }

  void shell.openExternal(safeUrl).catch((error) => {
    void appendStartupLog('open-external-failed', {
      targetUrl: safeUrl,
      ...metadata,
      error,
    })
  })
  return true
}

function configureEmbeddedBrowserSession() {
  if (embeddedBrowserSessionConfigured) {
    return
  }
  embeddedBrowserSessionConfigured = true
  const browserSession = session.fromPartition(EMBEDDED_BROWSER_PARTITION)
  browserSession.setPermissionCheckHandler(() => false)
  browserSession.setPermissionRequestHandler((webContents, permission, callback, details) => {
    void appendStartupLog('blocked-webview-permission', {
      permission,
      url: details?.requestingUrl || webContents?.getURL?.() || '',
      webContentsType: webContents?.getType?.() || 'unknown',
    })
    callback(false)
  })
}

function registerEmbeddedBrowserGuestGuards() {
  app.on('web-contents-created', (_event, contents) => {
    if (contents.getType() !== 'webview') {
      return
    }

    contents.on('before-input-event', (event, input) => {
      interceptCloseWindowShortcut(event, input)
    })

    contents.on('will-navigate', (event, targetUrl) => {
      const safeUrl = normalizeSafeEmbeddedBrowserUrl(targetUrl)
      if (safeUrl) {
        return
      }

      event.preventDefault()
      const openedExternally = openExternalSafely(targetUrl, {
        source: 'webview-will-navigate',
        currentUrl: contents.getURL(),
      })
      void appendStartupLog('blocked-webview-navigation', {
        source: 'webview-will-navigate',
        currentUrl: contents.getURL(),
        targetUrl,
        openedExternally,
      })
    })

    contents.setWindowOpenHandler(({ url }) => {
      const safeUrl = normalizeSafeEmbeddedBrowserUrl(url, contents.getURL())
      if (safeUrl) {
        void contents.loadURL(safeUrl).catch((error) => {
          void appendStartupLog('webview-window-open-load-failed', {
            currentUrl: contents.getURL(),
            targetUrl: url,
            safeUrl,
            error,
          })
        })
        void appendStartupLog('rewritten-webview-window-open', {
          currentUrl: contents.getURL(),
          targetUrl: url,
          safeUrl,
        })
        return { action: 'deny' }
      }

      const openedExternally = openExternalSafely(url, {
        source: 'webview-window-open',
        currentUrl: contents.getURL(),
      })
      void appendStartupLog('blocked-webview-window-open', {
        source: 'webview-window-open',
        currentUrl: contents.getURL(),
        targetUrl: url,
        openedExternally,
      })
      return { action: 'deny' }
    })
  })
}

function registerNavigationGuards(window) {
  const appEntryUrl = getMainWindowTarget().value

  window.webContents.on('will-navigate', (event, targetUrl) => {
    if (isAllowedInAppNavigation(targetUrl, appEntryUrl)) {
      return
    }

    event.preventDefault()
    const openedExternally = openExternalSafely(targetUrl, {
      source: 'will-navigate',
      currentUrl: window.webContents.getURL(),
    })
    void appendStartupLog('blocked-navigation', {
      source: 'will-navigate',
      currentUrl: window.webContents.getURL(),
      targetUrl,
      openedExternally,
    })
  })

  window.webContents.setWindowOpenHandler(({ url }) => {
    const openedExternally = openExternalSafely(url, {
      source: 'window-open',
      currentUrl: window.webContents.getURL(),
    })
    void appendStartupLog('blocked-window-open', {
      source: 'window-open',
      currentUrl: window.webContents.getURL(),
      targetUrl: url,
      openedExternally,
    })
    return { action: 'deny' }
  })

  window.webContents.on('will-attach-webview', (event, webPreferences, params) => {
    const safeUrl = normalizeSafeEmbeddedBrowserUrl(params.src)
    if (!safeUrl) {
      event.preventDefault()
      void appendStartupLog('blocked-webview-attach', {
        src: params.src,
        partition: params.partition,
      })
      return
    }

    params.src = safeUrl
    params.partition = EMBEDDED_BROWSER_PARTITION
    params.allowpopups = 'false'

    delete webPreferences.preload
    delete webPreferences.preloadURL
    webPreferences.nodeIntegration = false
    webPreferences.nodeIntegrationInSubFrames = false
    webPreferences.contextIsolation = true
    webPreferences.sandbox = true
    webPreferences.webSecurity = true
    webPreferences.allowRunningInsecureContent = false
    webPreferences.partition = EMBEDDED_BROWSER_PARTITION

    if (isEmbeddedBrowserBlankUrl(safeUrl)) {
      return
    }
  })
}

function focusMainWindow() {
  const existingWindow =
    mainWindow && !mainWindow.isDestroyed()
      ? mainWindow
      : BrowserWindow.getAllWindows().find((window) => !window.isDestroyed()) ?? null

  if (!existingWindow) {
    return
  }

  mainWindow = existingWindow
  if (existingWindow.isMinimized()) {
    existingWindow.restore()
  }
  existingWindow.show()
  existingWindow.focus()
}

function getActiveDesktopWindow() {
  return BrowserWindow.getFocusedWindow()
    ?? (mainWindow && !mainWindow.isDestroyed()
      ? mainWindow
      : BrowserWindow.getAllWindows().find((window) => !window.isDestroyed()) ?? null)
}

function isCloseWindowShortcut(input) {
  if (!input || input.type !== 'keyDown' || input.isAutoRepeat) {
    return false
  }

  const key = String(input.key || '').toLowerCase()
  const primaryModifierPressed = process.platform === 'darwin'
    ? Boolean(input.meta)
    : Boolean(input.control)

  if (!primaryModifierPressed || input.alt || input.shift) {
    return false
  }

  return key === 'w'
}

function requestDesktopWindowClose(targetWindow = getActiveDesktopWindow()) {
  if (!targetWindow || targetWindow.isDestroyed()) {
    return false
  }

  targetWindow.close()
  return true
}

function interceptCloseWindowShortcut(event, input, targetWindow = getActiveDesktopWindow()) {
  if (!isCloseWindowShortcut(input)) {
    return false
  }

  event.preventDefault()
  requestDesktopWindowClose(targetWindow)
  return true
}

function registerWindowCloseConfirmation(window) {
  let allowWindowClose = false
  let closeConfirmationPending = false

  window.on('close', (event) => {
    if (allowWindowClose || appQuitRequested) {
      return
    }

    event.preventDefault()
    if (closeConfirmationPending) {
      return
    }

    closeConfirmationPending = true
    void dialog.showMessageBox(window, {
      type: 'question',
      title: '确认退出',
      message: '确定要退出 Soul Desktop 吗？',
      detail: '当前窗口将被关闭。',
      buttons: ['退出', '取消'],
      defaultId: 1,
      cancelId: 1,
      noLink: true,
      normalizeAccessKeys: true,
    }).then(({ response }) => {
      closeConfirmationPending = false
      if (response !== 0 || window.isDestroyed()) {
        return
      }

      allowWindowClose = true
      window.close()
    }).catch((error) => {
      closeConfirmationPending = false
      void appendStartupLog('close-confirmation-dialog-failed', { error })
    })
  })
}

function sendSaveShortcutToDesktopWindow() {
  const window = getActiveDesktopWindow()
  if (!window) {
    return { ok: false }
  }

  const modifierKey = process.platform === 'darwin' ? 'Meta' : 'Control'
  const modifier = process.platform === 'darwin' ? 'meta' : 'control'
  window.focus()
  window.webContents.sendInputEvent({ type: 'keyDown', keyCode: modifierKey })
  window.webContents.sendInputEvent({ type: 'keyDown', keyCode: 'S', modifiers: [modifier] })
  window.webContents.sendInputEvent({ type: 'char', keyCode: 's', modifiers: [modifier] })
  window.webContents.sendInputEvent({ type: 'keyUp', keyCode: 'S', modifiers: [modifier] })
  window.webContents.sendInputEvent({ type: 'keyUp', keyCode: modifierKey })
  return { ok: true }
}

function registerWindowDiagnostics(window) {
  window.webContents.on('did-start-loading', () => {
    void appendStartupLog('did-start-loading', {
      url: window.webContents.getURL(),
    })
  })
  window.webContents.on('dom-ready', () => {
    void appendStartupLog('dom-ready', {
      url: window.webContents.getURL(),
    })
  })
  window.webContents.on('did-finish-load', () => {
    void appendStartupLog('did-finish-load', {
      url: window.webContents.getURL(),
      title: window.getTitle(),
    })
  })
  window.webContents.on('did-fail-load', (_event, errorCode, errorDescription, validatedURL, isMainFrame) => {
    if (!isMainFrame || errorCode === -3) return
    void appendStartupLog('did-fail-load', {
      errorCode,
      errorDescription,
      validatedURL,
    })
  })
  window.webContents.on('preload-error', (_event, preloadPath, error) => {
    void appendStartupLog('preload-error', {
      preloadPath,
      error,
    })
  })
  window.webContents.on('render-process-gone', (_event, details) => {
    void appendStartupLog('render-process-gone', details)
  })
  window.webContents.on('console-message', (_event, level, message, line, sourceId) => {
    if (level < 2 && !/ERR_|Failed to load|Cannot find module/i.test(message)) {
      return
    }
    void appendStartupLog('console-message', {
      level,
      message,
      line,
      sourceId,
    })
  })
  window.on('unresponsive', () => {
    void appendStartupLog('window-unresponsive', {
      url: window.webContents.getURL(),
    })
  })
  window.on('responsive', () => {
    void appendStartupLog('window-responsive', {
      url: window.webContents.getURL(),
    })
  })
}

async function loadMainWindow(window) {
  let lastError = null
  const loadTimeoutMs = isDev ? 20_000 : 8_000

  const isTargetLoaded = (target) => {
    if (!window || window.isDestroyed()) {
      return false
    }
    const currentUrl = window.webContents.getURL()
    if (!currentUrl || currentUrl.startsWith('data:text/html')) {
      return false
    }
    return currentUrl === target.value && !window.webContents.isLoadingMainFrame()
  }

  for (let attempt = 1; attempt <= mainWindowLoadRetryLimit; attempt += 1) {
    if (!window || window.isDestroyed()) {
      return
    }
    const target = getMainWindowTarget()
    if (isTargetLoaded(target)) {
      await appendStartupLog('load-skip-already-loaded', {
        attempt,
        url: window.webContents.getURL(),
      })
      return
    }
    await appendStartupLog('load-attempt', {
      attempt,
      target,
    })

    try {
      await new Promise((resolve, reject) => {
        let settled = false
        let failTimer = null
        let pendingFailure = null
        const loadTimeout = setTimeout(() => {
          finish(reject, new Error(`Timed out loading ${target.value}`))
        }, loadTimeoutMs)
        const cleanup = () => {
          clearTimeout(loadTimeout)
          if (failTimer) {
            clearTimeout(failTimer)
            failTimer = null
          }
          window.webContents.removeListener('did-fail-load', handleFail)
          window.webContents.removeListener('did-finish-load', handleFinish)
        }
        const finish = (callback, value) => {
          if (settled) return
          settled = true
          cleanup()
          callback(value)
        }
        const handleFinish = () => {
          finish(resolve)
        }
        const handleFail = (_event, errorCode, errorDescription, validatedURL, isMainFrame) => {
          if (!isMainFrame || errorCode === -3) return
          pendingFailure = new Error(
            `Failed to load ${validatedURL || target.value}: ${errorDescription} (${errorCode})`,
          )
          const shouldDeferFailure =
            errorCode === -6 &&
            typeof validatedURL === 'string' &&
            validatedURL.startsWith('file:///') &&
            validatedURL.includes('.html#')
          if (!shouldDeferFailure) {
            finish(reject, pendingFailure)
            return
          }
          if (failTimer) {
            clearTimeout(failTimer)
          }
          failTimer = setTimeout(() => {
            finish(reject, pendingFailure)
          }, 400)
        }

        window.webContents.on('did-fail-load', handleFail)
        window.webContents.once('did-finish-load', handleFinish)

        void window.loadURL(target.value).catch((error) => {
          void appendStartupLog('load-task-rejected', {
            attempt,
            target,
            error,
          })
        })
      })

      await appendStartupLog('load-success', {
        attempt,
        url: window.webContents.getURL(),
      })
      return
    } catch (error) {
      if (isTargetLoaded(target)) {
        await appendStartupLog('load-recovered-after-timeout', {
          attempt,
          url: window.webContents.getURL(),
        })
        return
      }
      lastError = error
      await appendStartupLog('load-failed', {
        attempt,
        error,
      })
      if (attempt < mainWindowLoadRetryLimit) {
        await delay(900 * attempt)
      }
    }
  }

  const finalTarget = getMainWindowTarget()
  if (isTargetLoaded(finalTarget)) {
    await appendStartupLog('load-recovered-before-failure-page', {
      url: window.webContents.getURL(),
    })
    return
  }
  await appendStartupLog('load-exhausted', { error: lastError })
  await showStartupFailurePage(window, lastError)
}

function createMainWindow() {
  const window = new BrowserWindow({
    width: 1480,
    height: 960,
    minWidth: 1200,
    minHeight: 760,
    icon: getAppIconPath(),
    backgroundColor: '#f4efe5',
    frame: !isWindows,
    autoHideMenuBar: isWindows,
    titleBarStyle: process.platform === 'darwin' ? 'hiddenInset' : 'default',
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.mjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
      webviewTag: true,
    },
  })

  mainWindow = window
  registerWindowCloseConfirmation(window)
  registerNavigationGuards(window)
  registerWindowDiagnostics(window)
  window.webContents.on('before-input-event', (event, input) => {
    interceptCloseWindowShortcut(event, input, window)
  })
  void appendStartupLog('window-created', {
    isDev,
    isWindows,
    target: getMainWindowTarget(),
  })
  void loadMainWindow(window)

  window.once('ready-to-show', () => {
    window.show()
    void appendStartupLog('window-ready-to-show', {
      url: window.webContents.getURL(),
    })
    if (shouldOpenDevTools) {
      window.webContents.openDevTools({ mode: 'detach' })
    }
  })

  window.on('closed', () => {
    if (mainWindow === window) {
      mainWindow = null
    }
  })
}

function sanitizeExportFilename(filename) {
  const rawName = path.basename(String(filename || '').trim() || 'export.txt')
  const parsed = path.parse(rawName)
  const safeBase =
    parsed.name
      .replace(/[\\/:*?"<>|]+/g, '-')
      .replace(/\s+/g, '-')
      .slice(0, 80) || 'export'
  const safeExt =
    parsed.ext
      .replace(/[\\/:*?"<>|]+/g, '')
      .slice(0, 16) || '.txt'
  return `${safeBase}${safeExt}`
}

function createUniqueFilename(filename, usedNames) {
  const parsed = path.parse(filename)
  const safeBase = parsed.name || 'file'
  const safeExt = parsed.ext || ''
  let attempt = 0
  let candidate = `${safeBase}${safeExt}`
  while (usedNames.has(candidate)) {
    attempt += 1
    candidate = `${safeBase}-${attempt}${safeExt}`
  }
  usedNames.add(candidate)
  return candidate
}

function registerHandlers() {
  ipcMain.handle('desktop:app:get-version', () => app.getVersion())
  ipcMain.handle('desktop:app:get-launch-state', () => getLaunchState())
  ipcMain.handle('desktop:app:get-paths', () => getDesktopPathInfo())
  ipcMain.handle('desktop:app:get-update-state', () => getUpdateState())
  ipcMain.handle('desktop:app:check-updates', () => checkForUpdates())
  ipcMain.handle('desktop:app:install-update', () => installDownloadedUpdate())
  ipcMain.handle('desktop:app:select-directory', async () => {
    const result = await dialog.showOpenDialog(mainWindow, {
      properties: ['openDirectory', 'createDirectory'],
    })
    return result.canceled ? null : result.filePaths[0]
  })
  ipcMain.handle('desktop:app:select-files', async () => {
    const result = await dialog.showOpenDialog(mainWindow, {
      properties: ['openFile', 'multiSelections'],
    })
    return result.canceled ? [] : result.filePaths
  })
  ipcMain.handle('desktop:app:save-clipboard-image', async (_event, filename = null) => {
    const image = clipboard.readImage()
    if (image.isEmpty()) {
      return null
    }

    const tempDir = path.join(app.getPath('temp'), 'soul-desktop', 'clipboard-images')
    await fs.mkdir(tempDir, { recursive: true })

    const targetPath = path.join(
      tempDir,
      sanitizeExportFilename(
        filename || `clipboard-${Date.now()}-${Math.random().toString(36).slice(2)}.png`,
      ),
    )
    await fs.writeFile(targetPath, image.toPNG())
    return targetPath
  })
  ipcMain.handle('desktop:app:write-text-file', async (_event, targetDir, filename, content) => {
    const resolvedDir = path.resolve(String(targetDir || ''))
    if (!resolvedDir) {
      throw new Error('导出目录无效')
    }
    const safeFilename = sanitizeExportFilename(filename)
    await fs.mkdir(resolvedDir, { recursive: true })
    const targetPath = path.join(resolvedDir, safeFilename)
    await fs.writeFile(targetPath, String(content ?? ''), 'utf-8')
    return {
      ok: true,
      savedTo: targetPath,
    }
  })
  ipcMain.handle('desktop:app:materialize-dropped-files', async (_event, files) => {
    const normalizedFiles = Array.isArray(files) ? files : []
    if (!normalizedFiles.length) {
      return []
    }

    const tempDir = path.join(
      app.getPath('temp'),
      'soul-desktop',
      'dropped-files',
      `${Date.now()}-${Math.random().toString(36).slice(2)}`,
    )
    await fs.mkdir(tempDir, { recursive: true })

    const usedNames = new Set()
    const savedPaths = []

    for (let index = 0; index < normalizedFiles.length; index += 1) {
      const file = normalizedFiles[index]
      const safeFilename = createUniqueFilename(
        sanitizeExportFilename(file?.name || `dropped-${index + 1}.bin`),
        usedNames,
      )
      const rawBytes = file?.bytes
      const buffer = rawBytes instanceof Uint8Array
        ? Buffer.from(rawBytes)
        : rawBytes instanceof ArrayBuffer
          ? Buffer.from(rawBytes)
          : ArrayBuffer.isView(rawBytes)
            ? Buffer.from(rawBytes.buffer, rawBytes.byteOffset, rawBytes.byteLength)
            : Buffer.from([])
      const targetPath = path.join(tempDir, safeFilename)
      await fs.writeFile(targetPath, buffer)
      savedPaths.push(targetPath)
    }

    return savedPaths
  })
  ipcMain.handle('desktop:app:open-path', async (_event, targetPath) => shell.openPath(targetPath))
  ipcMain.handle('desktop:app:open-external', async (_event, targetUrl) => {
    const safeUrl = normalizeSafeExternalUrl(targetUrl)
    if (!safeUrl) {
      throw new Error('只允许打开 http / https 外部链接')
    }
    await shell.openExternal(safeUrl)
  })
  ipcMain.handle('desktop:app:reveal-path', async (_event, targetPath) => shell.showItemInFolder(targetPath))
  ipcMain.handle('desktop:app:send-save-shortcut', () => sendSaveShortcutToDesktopWindow())
  ipcMain.handle('desktop:app:export-diagnostics', () => exportDiagnostics())
  ipcMain.handle('desktop:app:window-minimize', () => {
    mainWindow?.minimize()
    return { ok: true }
  })
  ipcMain.handle('desktop:app:window-toggle-maximize', () => {
    if (!mainWindow) return { ok: false, isMaximized: false }
    if (mainWindow.isMaximized()) {
      mainWindow.unmaximize()
    } else {
      mainWindow.maximize()
    }
    return { ok: true, isMaximized: mainWindow.isMaximized() }
  })
  ipcMain.handle('desktop:app:window-close', () => {
    requestDesktopWindowClose()
    return { ok: true }
  })

  ipcMain.handle('desktop:workspaces:list', () => listWorkspaces())
  ipcMain.handle('desktop:workspaces:list-recent', (_event, limit) => listRecentWorkspaces(limit))
  ipcMain.handle('desktop:workspaces:get', (_event, workspaceId) => getWorkspace(workspaceId))
  ipcMain.handle('desktop:workspaces:create', (_event, payload) => createWorkspace(payload))
  ipcMain.handle('desktop:workspaces:update', (_event, workspaceId, patch) => updateWorkspace(workspaceId, patch))
  ipcMain.handle('desktop:workspaces:delete', (_event, workspaceId) => deleteWorkspace(workspaceId))
  ipcMain.handle('desktop:workspaces:touch', (_event, workspaceId) => touchWorkspace(workspaceId))
  ipcMain.handle('desktop:workspaces:upgrade-local-shell', (_event, workspaceId, payload) =>
    upgradeWorkspaceToLocalShell(workspaceId, payload),
  )
  ipcMain.handle('desktop:workspaces:clone-local-temp', (_event, workspaceId, payload) =>
    cloneWorkspaceToLocalTemp(workspaceId, payload),
  )
  ipcMain.handle('desktop:workspace-view:get-state', (_event, workspaceId) =>
    getWorkspaceViewState(workspaceId),
  )
  ipcMain.handle('desktop:workspace-view:update-state', (_event, workspaceId, patch) =>
    updateWorkspaceViewState(workspaceId, patch),
  )

  ipcMain.handle('desktop:sessions:list', (_event, workspaceId) => listWorkspaceSessions(workspaceId))
  ipcMain.handle('desktop:sessions:get', (_event, sessionId) => getSession(sessionId))
  ipcMain.handle('desktop:sessions:create', (_event, payload) => createSession(payload))
  ipcMain.handle('desktop:sessions:update', (_event, sessionId, patch) => updateSession(sessionId, patch))
  ipcMain.handle('desktop:sessions:delete', (_event, sessionId) => deleteSession(sessionId))
  ipcMain.handle('desktop:sessions:list-messages', (_event, sessionId) => listSessionMessages(sessionId))
  ipcMain.handle('desktop:sessions:list-runs', (_event, sessionId) => listSessionRuns(sessionId))
  ipcMain.handle('desktop:sessions:list-artifacts', (_event, sessionId) => listSessionArtifacts(sessionId))
  ipcMain.handle('desktop:sessions:list-events', (_event, runId) => listRunEvents(runId))
  ipcMain.handle('desktop:sessions:list-actions', (_event, workspaceId, limit) =>
    listWorkspaceActionRecords(workspaceId, limit),
  )

  ipcMain.handle(
    'desktop:cache:get-remote-directory-catalog',
    (_event, workspaceId, remoteInstanceId, relativePath) =>
      getRemoteDirectoryCatalog(workspaceId, remoteInstanceId, relativePath),
  )

  ipcMain.handle('desktop:settings:get', () => getSettings())
  ipcMain.handle('desktop:settings:set', (_event, patch) => updateSettings(patch))
  ipcMain.handle('desktop:settings:get-secret', (_event, key) => getSecret(key))
  ipcMain.handle('desktop:settings:set-secret', (_event, key, value) => setSecret(key, value))

  ipcMain.handle('desktop:files:list', (_event, workspaceId, relativePath) => listWorkspaceFiles(workspaceId, relativePath))
  ipcMain.handle('desktop:files:read', (_event, workspaceId, relativePath) => readWorkspaceFile(workspaceId, relativePath))
  ipcMain.handle('desktop:files:write', (_event, workspaceId, relativePath, content) => writeWorkspaceFile(workspaceId, relativePath, content))
  ipcMain.handle('desktop:files:import-local', (_event, workspaceId, localPath, targetRelativePath) =>
    importWorkspaceLocalFile(workspaceId, localPath, targetRelativePath))
  ipcMain.handle('desktop:files:mkdir', (_event, workspaceId, relativePath) => mkdirWorkspacePath(workspaceId, relativePath))
  ipcMain.handle('desktop:files:rename', (_event, workspaceId, fromRelativePath, toRelativePath) => renameWorkspacePath(workspaceId, fromRelativePath, toRelativePath))
  ipcMain.handle('desktop:files:delete', (_event, workspaceId, relativePath) => deleteWorkspacePath(workspaceId, relativePath))

  ipcMain.handle('desktop:runtime:start-run', (_event, payload) => startDesktopRun(payload))
  ipcMain.handle('desktop:runtime:cancel-run', (_event, runId) => cancelDesktopRun(runId))
  ipcMain.handle('desktop:runtime:respond-tool', (_event, payload) => respondDesktopTool(payload))
  ipcMain.handle('desktop:runtime:test-provider', (_event, providerId) => testDesktopProvider(providerId))
  ipcMain.handle('desktop:runtime:test-model', (_event, profileId) => testDesktopModel(profileId))

  ipcMain.handle('desktop:cloud:login', (_event, payload) => cloudLogin(payload))
  ipcMain.handle('desktop:cloud:login-dingtalk', (_event, payload) => cloudLoginWithDingtalk(payload))
  ipcMain.handle('desktop:cloud:logout', () => cloudLogout())
  ipcMain.handle('desktop:cloud:get-session', () => getCloudSession())
  ipcMain.handle('desktop:cloud:get-dingtalk-login-options', (_event, serverUrl) =>
    getDingtalkLoginOptions(serverUrl),
  )
  ipcMain.handle('desktop:cloud:get-dingtalk-config', (_event, serverUrl, orgId) =>
    getDingtalkConfig(serverUrl, orgId),
  )
  ipcMain.handle('desktop:cloud:start-dingtalk-desktop-login', (_event, payload) =>
    startDingtalkDesktopLogin(payload),
  )
  ipcMain.handle('desktop:cloud:get-dingtalk-desktop-login-status', (_event, payload) =>
    getDingtalkDesktopLoginStatus(payload),
  )
  ipcMain.handle('desktop:cloud:exchange-dingtalk-desktop-login', (_event, payload) =>
    exchangeDingtalkDesktopLogin(payload),
  )
  ipcMain.handle('desktop:cloud:start-dingtalk-docs-authorization', (_event, payload) =>
    startDingtalkDocsAuthorization(payload),
  )
  ipcMain.handle('desktop:cloud:get-dingtalk-docs-authorization-status', (_event, payload) =>
    getDingtalkDocsAuthorizationStatus(payload),
  )
  ipcMain.handle('desktop:cloud:get-dingtalk-docs-authorization-request', (_event, authRequestId) =>
    getDingtalkDocsAuthorizationRequest(authRequestId),
  )
  ipcMain.handle('desktop:cloud:get-dingtalk-docs-resource', (_event, resourceId) =>
    getDingtalkDocsResource(resourceId),
  )
  ipcMain.handle('desktop:cloud:create-dingtalk-docs-folder', (_event, payload) =>
    createDingtalkDocsFolder(payload),
  )
  ipcMain.handle('desktop:cloud:create-dingtalk-docs-edit-session', (_event, payload) =>
    createDingtalkDocsEditSession(payload),
  )
  ipcMain.handle('desktop:cloud:get-dingtalk-docs-edit-session', (_event, editSessionId) =>
    getDingtalkDocsEditSession(editSessionId),
  )
  ipcMain.handle('desktop:cloud:submit-dingtalk-docs-edit-session-result', (_event, editSessionId, payload) =>
    submitDingtalkDocsEditSessionResult(editSessionId, payload),
  )
  ipcMain.handle('desktop:cloud:start-dingtalk-docs-edit-execution', (_event, editSessionId, payload) =>
    startDingtalkDocsEditExecution(editSessionId, payload),
  )
  ipcMain.handle('desktop:cloud:issue-dingtalk-docs-edit-execution-handoff', (_event, editSessionId, executionId, payload) =>
    issueDingtalkDocsEditExecutionHandoff(editSessionId, executionId, payload),
  )
  ipcMain.handle('desktop:cloud:append-dingtalk-docs-edit-execution-event', (_event, editSessionId, executionId, payload) =>
    appendDingtalkDocsEditExecutionEvent(editSessionId, executionId, payload),
  )
  ipcMain.handle('desktop:cloud:finish-dingtalk-docs-edit-execution', (_event, editSessionId, executionId, payload) =>
    finishDingtalkDocsEditExecution(editSessionId, executionId, payload),
  )
  ipcMain.handle('desktop:cloud:get-dingtalk-docs-edit-timeline', (_event, editSessionId) =>
    getDingtalkDocsEditTimeline(editSessionId),
  )
  ipcMain.handle('desktop:cloud:request-instance', (_event, payload) => requestRemoteInstance(payload))
  ipcMain.handle('desktop:cloud:list-models', () => listRemoteModels())
  ipcMain.handle('desktop:cloud:list-souls', (_event, limit) => listRemoteSouls(limit))
  ipcMain.handle('desktop:cloud:list-instance-requests', (_event, limit) => listRemoteInstanceRequests(limit))
  ipcMain.handle('desktop:cloud:get-instance-request', (_event, requestId) => getRemoteInstanceRequest(requestId))
  ipcMain.handle('desktop:cloud:retry-instance-request', (_event, requestId) => retryRemoteInstanceRequest(requestId))
  ipcMain.handle('desktop:cloud:delete-instance-request', (_event, requestId) => deleteRemoteInstanceRequest(requestId))
  ipcMain.handle('desktop:cloud:list-workspaces', () => listRemoteWorkspaces())
  ipcMain.handle('desktop:cloud:list-workspaces-page', (_event, params) => listRemoteWorkspacesPage(params))
  ipcMain.handle('desktop:cloud:open-workspace', (_event, instanceId) => openRemoteWorkspace(instanceId))
  ipcMain.handle('desktop:cloud:update-workspace', (_event, instanceId, payload) => updateRemoteWorkspace(instanceId, payload))
  ipcMain.handle('desktop:cloud:get-channel-settings', (_event, instanceId) => getRemoteChannelSettings(instanceId))
  ipcMain.handle('desktop:cloud:update-channel-settings', (_event, instanceId, payload) => updateRemoteChannelSettings(instanceId, payload))
  ipcMain.handle('desktop:cloud:get-openclaw-config', (_event, instanceId) => getRemoteOpenClawConfig(instanceId))
  ipcMain.handle('desktop:cloud:list-runtime-models', (_event, instanceId) => listRemoteRuntimeModels(instanceId))
  ipcMain.handle('desktop:cloud:update-openclaw-config', (_event, instanceId, payload) => updateRemoteOpenClawConfig(instanceId, payload))
  ipcMain.handle('desktop:cloud:restart-workspace', (_event, instanceId) => restartRemoteWorkspace(instanceId))
  ipcMain.handle('desktop:cloud:delete-workspace', (_event, instanceId) => deleteRemoteWorkspace(instanceId))
  ipcMain.handle('desktop:cloud:get-log-summary', (_event, instanceId) => getRemoteLogSummary(instanceId))
  ipcMain.handle('desktop:cloud:get-environment-overview', (_event, instanceId) =>
    getRemoteEnvironmentOverview(instanceId),
  )
  ipcMain.handle('desktop:cloud:list-environment-recipes', (_event, instanceId) =>
    listRemoteEnvironmentRecipes(instanceId),
  )
  ipcMain.handle('desktop:cloud:diagnose-environment', (_event, instanceId, payload) =>
    diagnoseRemoteEnvironment(instanceId, payload),
  )
  ipcMain.handle('desktop:cloud:create-environment-task', (_event, instanceId, payload) =>
    createRemoteEnvironmentTask(instanceId, payload),
  )
  ipcMain.handle('desktop:cloud:list-environment-tasks', (_event, instanceId) =>
    listRemoteEnvironmentTasks(instanceId),
  )
  ipcMain.handle('desktop:cloud:get-environment-task', (_event, instanceId, taskId) =>
    getRemoteEnvironmentTask(instanceId, taskId),
  )
  ipcMain.handle('desktop:cloud:list-app-skills', (_event, instanceId) => listRemoteAppSkills(instanceId))
  ipcMain.handle('desktop:cloud:list-runtime-skills', (_event, instanceId) =>
    listRemoteRuntimeSkills(instanceId),
  )
  ipcMain.handle('desktop:cloud:update-runtime-skill', (_event, instanceId, slug, payload) =>
    updateRemoteRuntimeSkill(instanceId, slug, payload),
  )
  ipcMain.handle('desktop:cloud:list-files', (_event, instanceId, relativePath) => listRemoteFiles(instanceId, relativePath))
  ipcMain.handle('desktop:cloud:read-file', (_event, instanceId, relativePath) => readRemoteFile(instanceId, relativePath))
  ipcMain.handle('desktop:cloud:write-file', (_event, instanceId, relativePath, content, options) =>
    writeRemoteFile(instanceId, relativePath, content, options),
  )
  ipcMain.handle('desktop:cloud:mkdir', (_event, instanceId, relativePath) => mkdirRemoteFile(instanceId, relativePath))
  ipcMain.handle('desktop:cloud:rename-file', (_event, instanceId, fromRelativePath, toRelativePath) => renameRemoteFile(instanceId, fromRelativePath, toRelativePath))
  ipcMain.handle('desktop:cloud:delete-file', (_event, instanceId, relativePath) => deleteRemoteFile(instanceId, relativePath))
  ipcMain.handle('desktop:cloud:start-upload-files', (_event, instanceId, localPaths, targetDir) =>
    startRemoteFileUpload(instanceId, localPaths, targetDir),
  )
  ipcMain.handle('desktop:cloud:wait-for-upload', (_event, uploadId) =>
    waitForRemoteFileUpload(uploadId),
  )
  ipcMain.handle('desktop:cloud:cancel-upload', (_event, uploadId) =>
    cancelRemoteFileUpload(uploadId),
  )
  ipcMain.handle('desktop:cloud:upload-files', (_event, instanceId, localPaths, targetDir) => uploadRemoteFiles(instanceId, localPaths, targetDir))
  ipcMain.handle('desktop:cloud:download-file', (_event, instanceId, relativePath, targetDir) => downloadRemoteFile(instanceId, relativePath, targetDir))
  ipcMain.handle('desktop:cloud:create-html-preview', (_event, instanceId, relativePath) =>
    createRemoteHtmlPreview(instanceId, relativePath),
  )
  ipcMain.handle('desktop:cloud:dispose-html-preview', (_event, previewId) =>
    disposeRemoteHtmlPreview(previewId),
  )
  ipcMain.handle('desktop:cloud:get-office-config', (_event, instanceId, relativePath) =>
    getRemoteOfficeConfig(instanceId, relativePath),
  )
  ipcMain.handle('desktop:cloud:force-save-office-document', (_event, instanceId, relativePath, payload) =>
    forceSaveRemoteOfficeDocument(instanceId, relativePath, payload),
  )
  ipcMain.handle('desktop:cloud:open-office-document', (_event, instanceId, relativePath) =>
    openRemoteOfficeDocument(instanceId, relativePath),
  )
  ipcMain.handle('desktop:cloud:list-instance-models', (_event, instanceId) => listRemoteInstanceModels(instanceId))
  ipcMain.handle('desktop:cloud:list-chat-sessions', (_event, instanceId) => listRemoteChatSessions(instanceId))
  ipcMain.handle('desktop:cloud:list-chat-messages', (_event, instanceId, sessionKey, options) =>
    listRemoteChatMessages(instanceId, sessionKey, options),
  )
  ipcMain.handle('desktop:cloud:send-chat-message', (_event, payload) => sendRemoteChatMessage(payload))
  ipcMain.handle('desktop:cloud:update-chat-session', (_event, instanceId, sessionKey, patch) =>
    updateRemoteChatSession(instanceId, sessionKey, patch),
  )
  ipcMain.handle('desktop:cloud:rename-chat-session', (_event, instanceId, sessionKey, title) => renameRemoteChatSession(instanceId, sessionKey, title))
  ipcMain.handle('desktop:cloud:delete-chat-session', (_event, instanceId, sessionKey) => deleteRemoteChatSession(instanceId, sessionKey))
  ipcMain.handle('desktop:cloud:start-chat-stream', (_event, instanceId, sessionKey, channelId) => startRemoteChatStream(instanceId, sessionKey, channelId))
  ipcMain.handle('desktop:cloud:stop-chat-stream', (_event, channelId) => stopRemoteChatStream(channelId))
  ipcMain.handle('desktop:cloud:list-skills', (_event, params) => listRemoteSkills(params))
  ipcMain.handle('desktop:cloud:list-instance-skill-catalog', (_event, instanceId) => listRemoteInstanceSkillCatalog(instanceId))
  ipcMain.handle('desktop:cloud:list-instance-skills', (_event, instanceId) => listRemoteInstanceSkills(instanceId))
  ipcMain.handle('desktop:cloud:install-skill', (_event, instanceId, skillId, releaseId, config) =>
    installRemoteSkill(instanceId, { skillId, releaseId, config }),
  )
  ipcMain.handle('desktop:cloud:update-instance-skill', (_event, instanceId, skillId, payload) => updateRemoteInstanceSkill(instanceId, skillId, payload))
  ipcMain.handle('desktop:cloud:uninstall-instance-skill', (_event, instanceId, skillId) => uninstallRemoteSkill(instanceId, skillId))
  ipcMain.handle('desktop:cloud:list-cron-jobs', (_event, instanceId, params) => listRemoteCronJobs(instanceId, params))
  ipcMain.handle('desktop:cloud:get-cron-job', (_event, instanceId, jobId) => getRemoteCronJob(instanceId, jobId))
  ipcMain.handle('desktop:cloud:update-cron-job', (_event, instanceId, jobId, payload) => updateRemoteCronJob(instanceId, jobId, payload))
  ipcMain.handle('desktop:cloud:run-cron-job', (_event, instanceId, jobId) => runRemoteCronJob(instanceId, jobId))
  ipcMain.handle('desktop:cloud:delete-cron-job', (_event, instanceId, jobId) => deleteRemoteCronJob(instanceId, jobId))
  ipcMain.handle('desktop:cloud:list-cron-runs', (_event, instanceId, params) => listRemoteCronRuns(instanceId, params))

  ipcMain.handle('desktop:handoff:export', (_event, payload) => exportDesktopHandoff(payload, mainWindow))
}

process.on('uncaughtException', (error) => {
  void appendStartupLog('uncaught-exception', error)
})

process.on('unhandledRejection', (reason) => {
  void appendStartupLog('unhandled-rejection', reason)
})

if (gotSingleInstanceLock) {
  app.on('second-instance', () => {
    focusMainWindow()
  })

  app.whenReady().then(async () => {
    await markAppLaunch()
    await initializeUpdateManager()
    configureEmbeddedBrowserSession()
    registerEmbeddedBrowserGuestGuards()
    registerHandlers()
    setRuntimeEventBroadcaster((event) => {
      mainWindow?.webContents.send('desktop:runtime:event', event)
    })
    setCloudEventBroadcaster((event) => {
      mainWindow?.webContents.send('desktop:cloud:event', event)
    })
    setOfficeSyncEventBroadcaster((event) => {
      mainWindow?.webContents.send('desktop:cloud:event', event)
    })
    setUpdateEventBroadcaster((event) => {
      mainWindow?.webContents.send('desktop:app:update-event', event)
    })
    createMainWindow()

    app.on('activate', () => {
      if (BrowserWindow.getAllWindows().length === 0) {
        createMainWindow()
        return
      }
      focusMainWindow()
    })
  })
}

app.on('before-quit', () => {
  appQuitRequested = true
  markAppExitClean().catch(() => {})
  disposeOfficeSyncSessions().catch(() => {})
  disposeRemoteHtmlPreviewSessions().catch(() => {})
})

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit()
  }
})
