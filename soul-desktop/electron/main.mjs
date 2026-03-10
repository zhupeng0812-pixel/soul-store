import { app, BrowserWindow, dialog, ipcMain, shell } from 'electron'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  createSession,
  createWorkspace,
  deleteWorkspace,
  deleteSession,
  exportDiagnostics,
  getDesktopPathInfo,
  getLaunchState,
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
  cloudLogin,
  cloudLogout,
  deleteRemoteChatSession,
  downloadRemoteFile,
  getCloudSession,
  deleteRemoteInstanceRequest,
  getRemoteInstanceRequest,
  getRemoteLogSummary,
  installRemoteSkill,
  deleteRemoteWorkspace,
  listRemoteInstanceModels,
  listRemoteChatMessages,
  listRemoteChatSessions,
  listRemoteFiles,
  listRemoteInstanceRequests,
  listRemoteInstanceSkills,
  listRemoteModels,
  listRemoteSkills,
  listRemoteSouls,
  listRemoteWorkspaces,
  mkdirRemoteFile,
  openRemoteWorkspace,
  readRemoteFile,
  updateRemoteWorkspace,
  restartRemoteWorkspace,
  renameRemoteChatSession,
  renameRemoteFile,
  requestRemoteInstance,
  retryRemoteInstanceRequest,
  sendRemoteChatMessage,
  setCloudEventBroadcaster,
  startRemoteChatStream,
  stopRemoteChatStream,
  uninstallRemoteSkill,
  updateRemoteInstanceSkill,
  uploadRemoteFiles,
  writeRemoteFile,
  deleteRemoteFile,
} from './cloud-manager.mjs'
import { exportDesktopHandoff } from './handoff-manager.mjs'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const isDev = !app.isPackaged
const isWindows = process.platform === 'win32'
const initialDesktopHash = '/desktop/home'

let mainWindow = null

function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1480,
    height: 960,
    minWidth: 1200,
    minHeight: 760,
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
    },
  })

  const devServerUrl = process.env.VITE_DEV_SERVER_URL?.trim()
  if (isDev && devServerUrl) {
    mainWindow.loadURL(`${devServerUrl}/#${initialDesktopHash}`)
    mainWindow.webContents.openDevTools({ mode: 'detach' })
  } else {
    mainWindow.loadFile(path.join(__dirname, '../dist/index.html'), {
      hash: initialDesktopHash,
    })
  }

  mainWindow.once('ready-to-show', () => {
    mainWindow?.show()
  })
}

function registerHandlers() {
  ipcMain.handle('desktop:app:get-version', () => app.getVersion())
  ipcMain.handle('desktop:app:get-launch-state', () => getLaunchState())
  ipcMain.handle('desktop:app:get-paths', () => getDesktopPathInfo())
  ipcMain.handle('desktop:app:check-updates', () => ({
    supported: false,
    currentVersion: app.getVersion(),
    latestVersion: null,
    status: 'not_configured',
    detail: '当前版本未接入自动更新发布通道，请使用安装包手动升级。',
  }))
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
  ipcMain.handle('desktop:app:open-path', async (_event, targetPath) => shell.openPath(targetPath))
  ipcMain.handle('desktop:app:reveal-path', async (_event, targetPath) => shell.showItemInFolder(targetPath))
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
    mainWindow?.close()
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

  ipcMain.handle('desktop:settings:get', () => getSettings())
  ipcMain.handle('desktop:settings:set', (_event, patch) => updateSettings(patch))
  ipcMain.handle('desktop:settings:get-secret', (_event, key) => getSecret(key))
  ipcMain.handle('desktop:settings:set-secret', (_event, key, value) => setSecret(key, value))

  ipcMain.handle('desktop:files:list', (_event, workspaceId, relativePath) => listWorkspaceFiles(workspaceId, relativePath))
  ipcMain.handle('desktop:files:read', (_event, workspaceId, relativePath) => readWorkspaceFile(workspaceId, relativePath))
  ipcMain.handle('desktop:files:write', (_event, workspaceId, relativePath, content) => writeWorkspaceFile(workspaceId, relativePath, content))
  ipcMain.handle('desktop:files:mkdir', (_event, workspaceId, relativePath) => mkdirWorkspacePath(workspaceId, relativePath))
  ipcMain.handle('desktop:files:rename', (_event, workspaceId, fromRelativePath, toRelativePath) => renameWorkspacePath(workspaceId, fromRelativePath, toRelativePath))
  ipcMain.handle('desktop:files:delete', (_event, workspaceId, relativePath) => deleteWorkspacePath(workspaceId, relativePath))

  ipcMain.handle('desktop:runtime:start-run', (_event, payload) => startDesktopRun(payload))
  ipcMain.handle('desktop:runtime:cancel-run', (_event, runId) => cancelDesktopRun(runId))
  ipcMain.handle('desktop:runtime:respond-tool', (_event, payload) => respondDesktopTool(payload))
  ipcMain.handle('desktop:runtime:test-provider', (_event, providerId) => testDesktopProvider(providerId))
  ipcMain.handle('desktop:runtime:test-model', (_event, profileId) => testDesktopModel(profileId))

  ipcMain.handle('desktop:cloud:login', (_event, payload) => cloudLogin(payload))
  ipcMain.handle('desktop:cloud:logout', () => cloudLogout())
  ipcMain.handle('desktop:cloud:get-session', () => getCloudSession())
  ipcMain.handle('desktop:cloud:request-instance', (_event, payload) => requestRemoteInstance(payload))
  ipcMain.handle('desktop:cloud:list-models', () => listRemoteModels())
  ipcMain.handle('desktop:cloud:list-souls', (_event, limit) => listRemoteSouls(limit))
  ipcMain.handle('desktop:cloud:list-instance-requests', (_event, limit) => listRemoteInstanceRequests(limit))
  ipcMain.handle('desktop:cloud:get-instance-request', (_event, requestId) => getRemoteInstanceRequest(requestId))
  ipcMain.handle('desktop:cloud:retry-instance-request', (_event, requestId) => retryRemoteInstanceRequest(requestId))
  ipcMain.handle('desktop:cloud:delete-instance-request', (_event, requestId) => deleteRemoteInstanceRequest(requestId))
  ipcMain.handle('desktop:cloud:list-workspaces', () => listRemoteWorkspaces())
  ipcMain.handle('desktop:cloud:open-workspace', (_event, instanceId) => openRemoteWorkspace(instanceId))
  ipcMain.handle('desktop:cloud:update-workspace', (_event, instanceId, payload) => updateRemoteWorkspace(instanceId, payload))
  ipcMain.handle('desktop:cloud:restart-workspace', (_event, instanceId) => restartRemoteWorkspace(instanceId))
  ipcMain.handle('desktop:cloud:delete-workspace', (_event, instanceId) => deleteRemoteWorkspace(instanceId))
  ipcMain.handle('desktop:cloud:get-log-summary', (_event, instanceId) => getRemoteLogSummary(instanceId))
  ipcMain.handle('desktop:cloud:list-files', (_event, instanceId, relativePath) => listRemoteFiles(instanceId, relativePath))
  ipcMain.handle('desktop:cloud:read-file', (_event, instanceId, relativePath) => readRemoteFile(instanceId, relativePath))
  ipcMain.handle('desktop:cloud:write-file', (_event, instanceId, relativePath, content) => writeRemoteFile(instanceId, relativePath, content))
  ipcMain.handle('desktop:cloud:mkdir', (_event, instanceId, relativePath) => mkdirRemoteFile(instanceId, relativePath))
  ipcMain.handle('desktop:cloud:rename-file', (_event, instanceId, fromRelativePath, toRelativePath) => renameRemoteFile(instanceId, fromRelativePath, toRelativePath))
  ipcMain.handle('desktop:cloud:delete-file', (_event, instanceId, relativePath) => deleteRemoteFile(instanceId, relativePath))
  ipcMain.handle('desktop:cloud:upload-files', (_event, instanceId, localPaths, targetDir) => uploadRemoteFiles(instanceId, localPaths, targetDir))
  ipcMain.handle('desktop:cloud:download-file', (_event, instanceId, relativePath, targetDir) => downloadRemoteFile(instanceId, relativePath, targetDir))
  ipcMain.handle('desktop:cloud:list-instance-models', (_event, instanceId) => listRemoteInstanceModels(instanceId))
  ipcMain.handle('desktop:cloud:list-chat-sessions', (_event, instanceId) => listRemoteChatSessions(instanceId))
  ipcMain.handle('desktop:cloud:list-chat-messages', (_event, instanceId, sessionKey) => listRemoteChatMessages(instanceId, sessionKey))
  ipcMain.handle('desktop:cloud:send-chat-message', (_event, payload) => sendRemoteChatMessage(payload))
  ipcMain.handle('desktop:cloud:rename-chat-session', (_event, instanceId, sessionKey, title) => renameRemoteChatSession(instanceId, sessionKey, title))
  ipcMain.handle('desktop:cloud:delete-chat-session', (_event, instanceId, sessionKey) => deleteRemoteChatSession(instanceId, sessionKey))
  ipcMain.handle('desktop:cloud:start-chat-stream', (_event, instanceId, sessionKey, channelId) => startRemoteChatStream(instanceId, sessionKey, channelId))
  ipcMain.handle('desktop:cloud:stop-chat-stream', (_event, channelId) => stopRemoteChatStream(channelId))
  ipcMain.handle('desktop:cloud:list-skills', (_event, params) => listRemoteSkills(params))
  ipcMain.handle('desktop:cloud:list-instance-skills', (_event, instanceId) => listRemoteInstanceSkills(instanceId))
  ipcMain.handle('desktop:cloud:install-skill', (_event, instanceId, skillId) => installRemoteSkill(instanceId, skillId))
  ipcMain.handle('desktop:cloud:update-instance-skill', (_event, instanceId, skillId, payload) => updateRemoteInstanceSkill(instanceId, skillId, payload))
  ipcMain.handle('desktop:cloud:uninstall-instance-skill', (_event, instanceId, skillId) => uninstallRemoteSkill(instanceId, skillId))

  ipcMain.handle('desktop:handoff:export', (_event, payload) => exportDesktopHandoff(payload, mainWindow))
}

app.whenReady().then(async () => {
  await markAppLaunch()
  registerHandlers()
  setRuntimeEventBroadcaster((event) => {
    mainWindow?.webContents.send('desktop:runtime:event', event)
  })
  setCloudEventBroadcaster((event) => {
    mainWindow?.webContents.send('desktop:cloud:event', event)
  })
  createMainWindow()

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createMainWindow()
    }
  })
})

app.on('before-quit', () => {
  markAppExitClean().catch(() => {})
})

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit()
  }
})
