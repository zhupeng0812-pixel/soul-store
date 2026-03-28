import { contextBridge, ipcRenderer, webUtils } from 'electron'

contextBridge.exposeInMainWorld('desktop', {
  env: {
    isDesktop: true,
    platform: process.platform,
  },
  app: {
    getVersion: () => ipcRenderer.invoke('desktop:app:get-version'),
    getLaunchState: () => ipcRenderer.invoke('desktop:app:get-launch-state'),
    getPaths: () => ipcRenderer.invoke('desktop:app:get-paths'),
    getUpdateState: () => ipcRenderer.invoke('desktop:app:get-update-state'),
    checkForUpdates: () => ipcRenderer.invoke('desktop:app:check-updates'),
    installUpdate: () => ipcRenderer.invoke('desktop:app:install-update'),
    onUpdate: (listener) => {
      const wrapped = (_event, payload) => listener(payload)
      ipcRenderer.on('desktop:app:update-event', wrapped)
      return () => ipcRenderer.removeListener('desktop:app:update-event', wrapped)
    },
    selectDirectory: () => ipcRenderer.invoke('desktop:app:select-directory'),
    selectFiles: () => ipcRenderer.invoke('desktop:app:select-files'),
    getPathForFile: (file) => {
      try {
        return webUtils.getPathForFile(file)
      } catch {
        return ''
      }
    },
    materializeDroppedFiles: (files) => ipcRenderer.invoke('desktop:app:materialize-dropped-files', files),
    saveClipboardImage: (filename = null) => ipcRenderer.invoke('desktop:app:save-clipboard-image', filename),
    writeTextFile: (targetDir, filename, content) =>
      ipcRenderer.invoke('desktop:app:write-text-file', targetDir, filename, content),
    openPath: (targetPath) => ipcRenderer.invoke('desktop:app:open-path', targetPath),
    openExternal: (targetUrl) => ipcRenderer.invoke('desktop:app:open-external', targetUrl),
    revealPath: (targetPath) => ipcRenderer.invoke('desktop:app:reveal-path', targetPath),
    sendSaveShortcut: () => ipcRenderer.invoke('desktop:app:send-save-shortcut'),
    exportDiagnostics: () => ipcRenderer.invoke('desktop:app:export-diagnostics'),
    minimizeWindow: () => ipcRenderer.invoke('desktop:app:window-minimize'),
    toggleMaximizeWindow: () => ipcRenderer.invoke('desktop:app:window-toggle-maximize'),
    closeWindow: () => ipcRenderer.invoke('desktop:app:window-close'),
  },
  workspaces: {
    list: () => ipcRenderer.invoke('desktop:workspaces:list'),
    listRecent: (limit) => ipcRenderer.invoke('desktop:workspaces:list-recent', limit),
    get: (workspaceId) => ipcRenderer.invoke('desktop:workspaces:get', workspaceId),
    create: (payload) => ipcRenderer.invoke('desktop:workspaces:create', payload),
    update: (workspaceId, patch) => ipcRenderer.invoke('desktop:workspaces:update', workspaceId, patch),
    delete: (workspaceId) => ipcRenderer.invoke('desktop:workspaces:delete', workspaceId),
    touch: (workspaceId) => ipcRenderer.invoke('desktop:workspaces:touch', workspaceId),
    upgradeToLocalShell: (workspaceId, payload) => ipcRenderer.invoke('desktop:workspaces:upgrade-local-shell', workspaceId, payload),
    cloneToLocalTemp: (workspaceId, payload) => ipcRenderer.invoke('desktop:workspaces:clone-local-temp', workspaceId, payload),
  },
  workspaceView: {
    getState: (workspaceId) => ipcRenderer.invoke('desktop:workspace-view:get-state', workspaceId),
    updateState: (workspaceId, patch) => ipcRenderer.invoke('desktop:workspace-view:update-state', workspaceId, patch),
  },
  sessions: {
    list: (workspaceId) => ipcRenderer.invoke('desktop:sessions:list', workspaceId),
    get: (sessionId) => ipcRenderer.invoke('desktop:sessions:get', sessionId),
    create: (payload) => ipcRenderer.invoke('desktop:sessions:create', payload),
    update: (sessionId, patch) => ipcRenderer.invoke('desktop:sessions:update', sessionId, patch),
    delete: (sessionId) => ipcRenderer.invoke('desktop:sessions:delete', sessionId),
    listMessages: (sessionId) => ipcRenderer.invoke('desktop:sessions:list-messages', sessionId),
    listRuns: (sessionId) => ipcRenderer.invoke('desktop:sessions:list-runs', sessionId),
    listArtifacts: (sessionId) => ipcRenderer.invoke('desktop:sessions:list-artifacts', sessionId),
    listEvents: (runId) => ipcRenderer.invoke('desktop:sessions:list-events', runId),
    listActions: (workspaceId, limit) => ipcRenderer.invoke('desktop:sessions:list-actions', workspaceId, limit),
  },
  cache: {
    getRemoteDirectoryCatalog: (workspaceId, remoteInstanceId, relativePath = '') =>
      ipcRenderer.invoke('desktop:cache:get-remote-directory-catalog', workspaceId, remoteInstanceId, relativePath),
  },
  settings: {
    get: () => ipcRenderer.invoke('desktop:settings:get'),
    set: (patch) => ipcRenderer.invoke('desktop:settings:set', patch),
    getSecret: (key) => ipcRenderer.invoke('desktop:settings:get-secret', key),
    setSecret: (key, value) => ipcRenderer.invoke('desktop:settings:set-secret', key, value),
  },
  files: {
    list: (workspaceId, relativePath = '') => ipcRenderer.invoke('desktop:files:list', workspaceId, relativePath),
    read: (workspaceId, relativePath) => ipcRenderer.invoke('desktop:files:read', workspaceId, relativePath),
    write: (workspaceId, relativePath, content) => ipcRenderer.invoke('desktop:files:write', workspaceId, relativePath, content),
    importLocal: (workspaceId, localPath, targetRelativePath) =>
      ipcRenderer.invoke('desktop:files:import-local', workspaceId, localPath, targetRelativePath),
    mkdir: (workspaceId, relativePath) => ipcRenderer.invoke('desktop:files:mkdir', workspaceId, relativePath),
    rename: (workspaceId, fromRelativePath, toRelativePath) => ipcRenderer.invoke('desktop:files:rename', workspaceId, fromRelativePath, toRelativePath),
    delete: (workspaceId, relativePath) => ipcRenderer.invoke('desktop:files:delete', workspaceId, relativePath),
  },
  runtime: {
    startRun: (payload) => ipcRenderer.invoke('desktop:runtime:start-run', payload),
    cancelRun: (runId) => ipcRenderer.invoke('desktop:runtime:cancel-run', runId),
    respondTool: (payload) => ipcRenderer.invoke('desktop:runtime:respond-tool', payload),
    testProvider: (providerId) => ipcRenderer.invoke('desktop:runtime:test-provider', providerId),
    testModel: (profileId) => ipcRenderer.invoke('desktop:runtime:test-model', profileId),
    onEvent: (listener) => {
      const wrapped = (_event, payload) => listener(payload)
      ipcRenderer.on('desktop:runtime:event', wrapped)
      return () => ipcRenderer.removeListener('desktop:runtime:event', wrapped)
    },
  },
  cloud: {
    login: (payload) => ipcRenderer.invoke('desktop:cloud:login', payload),
    loginWithDingtalk: (payload) => ipcRenderer.invoke('desktop:cloud:login-dingtalk', payload),
    logout: () => ipcRenderer.invoke('desktop:cloud:logout'),
    getSession: () => ipcRenderer.invoke('desktop:cloud:get-session'),
    getDingtalkLoginOptions: (serverUrl) =>
      ipcRenderer.invoke('desktop:cloud:get-dingtalk-login-options', serverUrl),
    getDingtalkConfig: (serverUrl, orgId = null) =>
      ipcRenderer.invoke('desktop:cloud:get-dingtalk-config', serverUrl, orgId),
    startDingtalkDesktopLogin: (payload) =>
      ipcRenderer.invoke('desktop:cloud:start-dingtalk-desktop-login', payload),
    getDingtalkDesktopLoginStatus: (payload) =>
      ipcRenderer.invoke('desktop:cloud:get-dingtalk-desktop-login-status', payload),
    exchangeDingtalkDesktopLogin: (payload) =>
      ipcRenderer.invoke('desktop:cloud:exchange-dingtalk-desktop-login', payload),
    startDingtalkDocsAuthorization: (payload) =>
      ipcRenderer.invoke('desktop:cloud:start-dingtalk-docs-authorization', payload),
    getDingtalkDocsAuthorizationStatus: (payload) =>
      ipcRenderer.invoke('desktop:cloud:get-dingtalk-docs-authorization-status', payload),
    getDingtalkDocsAuthorizationRequest: (authRequestId) =>
      ipcRenderer.invoke('desktop:cloud:get-dingtalk-docs-authorization-request', authRequestId),
    getDingtalkDocsResource: (resourceId) =>
      ipcRenderer.invoke('desktop:cloud:get-dingtalk-docs-resource', resourceId),
    createDingtalkDocsFolder: (payload) =>
      ipcRenderer.invoke('desktop:cloud:create-dingtalk-docs-folder', payload),
    createDingtalkDocsEditSession: (payload) =>
      ipcRenderer.invoke('desktop:cloud:create-dingtalk-docs-edit-session', payload),
    getDingtalkDocsEditSession: (editSessionId) =>
      ipcRenderer.invoke('desktop:cloud:get-dingtalk-docs-edit-session', editSessionId),
    submitDingtalkDocsEditSessionResult: (editSessionId, payload) =>
      ipcRenderer.invoke('desktop:cloud:submit-dingtalk-docs-edit-session-result', editSessionId, payload),
    startDingtalkDocsEditExecution: (editSessionId, payload) =>
      ipcRenderer.invoke('desktop:cloud:start-dingtalk-docs-edit-execution', editSessionId, payload),
    issueDingtalkDocsEditExecutionHandoff: (editSessionId, executionId, payload) =>
      ipcRenderer.invoke('desktop:cloud:issue-dingtalk-docs-edit-execution-handoff', editSessionId, executionId, payload),
    appendDingtalkDocsEditExecutionEvent: (editSessionId, executionId, payload) =>
      ipcRenderer.invoke('desktop:cloud:append-dingtalk-docs-edit-execution-event', editSessionId, executionId, payload),
    finishDingtalkDocsEditExecution: (editSessionId, executionId, payload) =>
      ipcRenderer.invoke('desktop:cloud:finish-dingtalk-docs-edit-execution', editSessionId, executionId, payload),
    getDingtalkDocsEditTimeline: (editSessionId) =>
      ipcRenderer.invoke('desktop:cloud:get-dingtalk-docs-edit-timeline', editSessionId),
    requestRemoteInstance: (payload) => ipcRenderer.invoke('desktop:cloud:request-instance', payload),
    listRemoteModels: () => ipcRenderer.invoke('desktop:cloud:list-models'),
    listRemoteSouls: (limit = 200) => ipcRenderer.invoke('desktop:cloud:list-souls', limit),
    listRemoteInstanceRequests: (limit = 10) => ipcRenderer.invoke('desktop:cloud:list-instance-requests', limit),
    getRemoteInstanceRequest: (requestId) => ipcRenderer.invoke('desktop:cloud:get-instance-request', requestId),
    retryRemoteInstanceRequest: (requestId) => ipcRenderer.invoke('desktop:cloud:retry-instance-request', requestId),
    deleteRemoteInstanceRequest: (requestId) => ipcRenderer.invoke('desktop:cloud:delete-instance-request', requestId),
    listRemoteWorkspaces: () => ipcRenderer.invoke('desktop:cloud:list-workspaces'),
    listRemoteWorkspacesPage: (params = {}) => ipcRenderer.invoke('desktop:cloud:list-workspaces-page', params),
    openRemoteWorkspace: (instanceId) => ipcRenderer.invoke('desktop:cloud:open-workspace', instanceId),
    updateRemoteWorkspace: (instanceId, payload) => ipcRenderer.invoke('desktop:cloud:update-workspace', instanceId, payload),
    getRemoteChannelSettings: (instanceId) => ipcRenderer.invoke('desktop:cloud:get-channel-settings', instanceId),
    updateRemoteChannelSettings: (instanceId, payload) => ipcRenderer.invoke('desktop:cloud:update-channel-settings', instanceId, payload),
    getRemoteOpenClawConfig: (instanceId) => ipcRenderer.invoke('desktop:cloud:get-openclaw-config', instanceId),
    listRemoteRuntimeModels: (instanceId) => ipcRenderer.invoke('desktop:cloud:list-runtime-models', instanceId),
    updateRemoteOpenClawConfig: (instanceId, payload) => ipcRenderer.invoke('desktop:cloud:update-openclaw-config', instanceId, payload),
    restartRemoteWorkspace: (instanceId) => ipcRenderer.invoke('desktop:cloud:restart-workspace', instanceId),
    deleteRemoteWorkspace: (instanceId) => ipcRenderer.invoke('desktop:cloud:delete-workspace', instanceId),
    getRemoteLogSummary: (instanceId) => ipcRenderer.invoke('desktop:cloud:get-log-summary', instanceId),
    getRemoteEnvironmentOverview: (instanceId) => ipcRenderer.invoke('desktop:cloud:get-environment-overview', instanceId),
    listRemoteEnvironmentRecipes: (instanceId) => ipcRenderer.invoke('desktop:cloud:list-environment-recipes', instanceId),
    diagnoseRemoteEnvironment: (instanceId, payload) => ipcRenderer.invoke('desktop:cloud:diagnose-environment', instanceId, payload),
    createRemoteEnvironmentTask: (instanceId, payload) => ipcRenderer.invoke('desktop:cloud:create-environment-task', instanceId, payload),
    listRemoteEnvironmentTasks: (instanceId) => ipcRenderer.invoke('desktop:cloud:list-environment-tasks', instanceId),
    getRemoteEnvironmentTask: (instanceId, taskId) => ipcRenderer.invoke('desktop:cloud:get-environment-task', instanceId, taskId),
    listAppSkills: (instanceId) => ipcRenderer.invoke('desktop:cloud:list-app-skills', instanceId),
    listRuntimeSkills: (instanceId) => ipcRenderer.invoke('desktop:cloud:list-runtime-skills', instanceId),
    updateRuntimeSkill: (instanceId, slug, payload) =>
      ipcRenderer.invoke('desktop:cloud:update-runtime-skill', instanceId, slug, payload),
    listFiles: (instanceId, relativePath = '') => ipcRenderer.invoke('desktop:cloud:list-files', instanceId, relativePath),
    readFile: (instanceId, relativePath) => ipcRenderer.invoke('desktop:cloud:read-file', instanceId, relativePath),
    writeFile: (instanceId, relativePath, content, options) =>
      ipcRenderer.invoke('desktop:cloud:write-file', instanceId, relativePath, content, options),
    mkdir: (instanceId, relativePath) => ipcRenderer.invoke('desktop:cloud:mkdir', instanceId, relativePath),
    renameFile: (instanceId, fromRelativePath, toRelativePath) => ipcRenderer.invoke('desktop:cloud:rename-file', instanceId, fromRelativePath, toRelativePath),
    deleteFile: (instanceId, relativePath) => ipcRenderer.invoke('desktop:cloud:delete-file', instanceId, relativePath),
    startUploadFiles: (instanceId, localPaths, targetDir) => ipcRenderer.invoke('desktop:cloud:start-upload-files', instanceId, localPaths, targetDir),
    waitForUpload: (uploadId) => ipcRenderer.invoke('desktop:cloud:wait-for-upload', uploadId),
    cancelUpload: (uploadId) => ipcRenderer.invoke('desktop:cloud:cancel-upload', uploadId),
    uploadFiles: (instanceId, localPaths, targetDir) => ipcRenderer.invoke('desktop:cloud:upload-files', instanceId, localPaths, targetDir),
    downloadFile: (instanceId, relativePath, targetDir) => ipcRenderer.invoke('desktop:cloud:download-file', instanceId, relativePath, targetDir),
    createRemoteHtmlPreview: (instanceId, relativePath) => ipcRenderer.invoke('desktop:cloud:create-html-preview', instanceId, relativePath),
    disposeRemoteHtmlPreview: (previewId) => ipcRenderer.invoke('desktop:cloud:dispose-html-preview', previewId),
    getRemoteOfficeConfig: (instanceId, relativePath) => ipcRenderer.invoke('desktop:cloud:get-office-config', instanceId, relativePath),
    forceSaveOfficeDocument: (instanceId, relativePath, payload) => ipcRenderer.invoke('desktop:cloud:force-save-office-document', instanceId, relativePath, payload),
    openOfficeDocument: (instanceId, relativePath) => ipcRenderer.invoke('desktop:cloud:open-office-document', instanceId, relativePath),
    listRemoteInstanceModels: (instanceId) => ipcRenderer.invoke('desktop:cloud:list-instance-models', instanceId),
    listChatSessions: (instanceId) => ipcRenderer.invoke('desktop:cloud:list-chat-sessions', instanceId),
    listChatMessages: (instanceId, sessionKey, options) =>
      ipcRenderer.invoke('desktop:cloud:list-chat-messages', instanceId, sessionKey, options),
    sendChatMessage: (payload) => ipcRenderer.invoke('desktop:cloud:send-chat-message', payload),
    updateChatSession: (instanceId, sessionKey, patch) =>
      ipcRenderer.invoke('desktop:cloud:update-chat-session', instanceId, sessionKey, patch),
    renameChatSession: (instanceId, sessionKey, title) => ipcRenderer.invoke('desktop:cloud:rename-chat-session', instanceId, sessionKey, title),
    deleteChatSession: (instanceId, sessionKey) => ipcRenderer.invoke('desktop:cloud:delete-chat-session', instanceId, sessionKey),
    startChatStream: (instanceId, sessionKey, channelId) => ipcRenderer.invoke('desktop:cloud:start-chat-stream', instanceId, sessionKey, channelId),
    stopChatStream: (channelId) => ipcRenderer.invoke('desktop:cloud:stop-chat-stream', channelId),
    onEvent: (listener) => {
      const wrapped = (_event, payload) => listener(payload)
      ipcRenderer.on('desktop:cloud:event', wrapped)
      return () => ipcRenderer.removeListener('desktop:cloud:event', wrapped)
    },
    listSkills: (params) => ipcRenderer.invoke('desktop:cloud:list-skills', params),
    listInstanceSkillCatalog: (instanceId) => ipcRenderer.invoke('desktop:cloud:list-instance-skill-catalog', instanceId),
    listInstanceSkills: (instanceId) => ipcRenderer.invoke('desktop:cloud:list-instance-skills', instanceId),
    installSkill: (instanceId, payload) =>
      ipcRenderer.invoke(
        'desktop:cloud:install-skill',
        instanceId,
        payload?.skillId ?? null,
        payload?.releaseId ?? null,
        payload?.config ?? null,
      ),
    updateInstanceSkill: (instanceId, skillId, payload) => ipcRenderer.invoke('desktop:cloud:update-instance-skill', instanceId, skillId, payload),
    uninstallSkill: (instanceId, skillId) => ipcRenderer.invoke('desktop:cloud:uninstall-instance-skill', instanceId, skillId),
    listCronJobs: (instanceId, params) => ipcRenderer.invoke('desktop:cloud:list-cron-jobs', instanceId, params),
    getCronJob: (instanceId, jobId) => ipcRenderer.invoke('desktop:cloud:get-cron-job', instanceId, jobId),
    updateCronJob: (instanceId, jobId, payload) => ipcRenderer.invoke('desktop:cloud:update-cron-job', instanceId, jobId, payload),
    runCronJob: (instanceId, jobId) => ipcRenderer.invoke('desktop:cloud:run-cron-job', instanceId, jobId),
    deleteCronJob: (instanceId, jobId) => ipcRenderer.invoke('desktop:cloud:delete-cron-job', instanceId, jobId),
    listCronRuns: (instanceId, params) => ipcRenderer.invoke('desktop:cloud:list-cron-runs', instanceId, params),
  },
  handoff: {
    export: (payload) => ipcRenderer.invoke('desktop:handoff:export', payload),
  },
})
