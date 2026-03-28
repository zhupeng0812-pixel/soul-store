import type {
  DesktopBridge,
  DesktopChatClientCapabilities,
  DesktopOpenClawConfigMode,
  DesktopOpenClawJsonConfigResponse,
  DesktopRemoteChannelSettings,
  DesktopSettings,
  DesktopWorkspace,
  DesktopWorkspaceViewState,
} from '../types'

function bridge(): DesktopBridge {
  if (!window.desktop) {
    throw new Error('Desktop bridge is not available in the current environment')
  }
  return window.desktop
}

function toPlainJson<T>(value: T): T {
  return JSON.parse(JSON.stringify(value))
}

function emitSettingsUpdated(settings: DesktopSettings) {
  window.dispatchEvent(new CustomEvent('desktop:settings-updated', { detail: settings }))
}

function emitWorkspacesUpdated() {
  window.dispatchEvent(new CustomEvent('desktop:workspaces-updated'))
}

function requireCloudMethod<K extends keyof DesktopBridge['cloud']>(
  methodName: K,
): DesktopBridge['cloud'][K] {
  const method = bridge().cloud[methodName]
  if (typeof method !== 'function') {
    throw new Error('桌面应用桥接已更新，请完全关闭并重新打开 desktop 后再试')
  }
  return method
}

export const desktopApi = {
  bridge,
  app: {
    getVersion: () => bridge().app.getVersion(),
    getLaunchState: () => bridge().app.getLaunchState(),
    getPaths: () => bridge().app.getPaths(),
    getUpdateState: () => bridge().app.getUpdateState(),
    checkForUpdates: () => bridge().app.checkForUpdates(),
    installUpdate: () => bridge().app.installUpdate(),
    onUpdate: (listener: Parameters<DesktopBridge['app']['onUpdate']>[0]) =>
      bridge().app.onUpdate(listener),
    selectDirectory: () => bridge().app.selectDirectory(),
    selectFiles: () => bridge().app.selectFiles(),
    getPathForFile: (file: File) => bridge().app.getPathForFile(file),
    materializeDroppedFiles: (files: Array<{ name: string; bytes: Uint8Array | ArrayBuffer }>) =>
      bridge().app.materializeDroppedFiles(files),
    saveClipboardImage: (filename?: string | null) => bridge().app.saveClipboardImage(filename),
    writeTextFile: (targetDir: string, filename: string, content: string) =>
      bridge().app.writeTextFile(targetDir, filename, content),
    openPath: (targetPath: string) => bridge().app.openPath(targetPath),
    openExternal: (targetUrl: string) => bridge().app.openExternal(targetUrl),
    revealPath: (targetPath: string) => bridge().app.revealPath(targetPath),
    sendSaveShortcut: () => bridge().app.sendSaveShortcut(),
    exportDiagnostics: () => bridge().app.exportDiagnostics(),
    minimizeWindow: () => bridge().app.minimizeWindow(),
    toggleMaximizeWindow: () => bridge().app.toggleMaximizeWindow(),
    closeWindow: () => bridge().app.closeWindow(),
  },
  workspaces: {
    list: () => bridge().workspaces.list(),
    listRecent: (limit = 8) => bridge().workspaces.listRecent(limit),
    get: (workspaceId: string) => bridge().workspaces.get(workspaceId),
    create: async (
      payload: Partial<DesktopWorkspace> & {
        name: string
        workspaceType: DesktopWorkspace['workspaceType']
      },
    ) => {
      const workspace = await bridge().workspaces.create(toPlainJson(payload))
      emitWorkspacesUpdated()
      return workspace
    },
    update: async (workspaceId: string, patch: Partial<DesktopWorkspace>) => {
      const workspace = await bridge().workspaces.update(workspaceId, toPlainJson(patch))
      emitWorkspacesUpdated()
      return workspace
    },
    delete: async (workspaceId: string) => {
      const result = await bridge().workspaces.delete(workspaceId)
      emitWorkspacesUpdated()
      return result
    },
    touch: async (workspaceId: string) => {
      const workspace = await bridge().workspaces.touch(workspaceId)
      emitWorkspacesUpdated()
      return workspace
    },
    upgradeToLocalShell: async (
      workspaceId: string,
      payload: { shellName: string; shellDescription?: string; memoryPolicy?: string },
    ) => {
      const workspace = await bridge().workspaces.upgradeToLocalShell(workspaceId, toPlainJson(payload))
      emitWorkspacesUpdated()
      return workspace
    },
    cloneToLocalTemp: async (
      workspaceId: string,
      payload: { targetRootPath: string; name: string; shellName?: string | null },
    ) => {
      const workspace = await bridge().workspaces.cloneToLocalTemp(workspaceId, toPlainJson(payload))
      emitWorkspacesUpdated()
      return workspace
    },
  },
  workspaceView: {
    getState: (workspaceId: string) => bridge().workspaceView.getState(workspaceId),
    updateState: (workspaceId: string, patch: Partial<DesktopWorkspaceViewState>) =>
      bridge().workspaceView.updateState(workspaceId, toPlainJson(patch)),
  },
  sessions: {
    list: (workspaceId: string) => bridge().sessions.list(workspaceId),
    get: (sessionId: string) => bridge().sessions.get(sessionId),
    create: (payload: {
      workspaceId: string
      title: string
      mode?: 'ask' | 'plan' | 'agent'
      modelId?: string | null
      contextRefs?: string[]
      backendSessionKey?: string | null
    }) => bridge().sessions.create(toPlainJson(payload)),
    update: (sessionId: string, patch: Record<string, unknown>) =>
      bridge().sessions.update(sessionId, toPlainJson(patch)),
    delete: (sessionId: string) => bridge().sessions.delete(sessionId),
    listMessages: (sessionId: string) => bridge().sessions.listMessages(sessionId),
    listRuns: (sessionId: string) => bridge().sessions.listRuns(sessionId),
    listArtifacts: (sessionId: string) => bridge().sessions.listArtifacts(sessionId),
    listEvents: (runId: string) => bridge().sessions.listEvents(runId),
    listActions: (workspaceId: string, limit = 20) =>
      bridge().sessions.listActions(workspaceId, limit),
  },
  cache: {
    getRemoteDirectoryCatalog: (
      workspaceId: string,
      remoteInstanceId: string,
      relativePath: string | null = '',
    ) => bridge().cache.getRemoteDirectoryCatalog(workspaceId, remoteInstanceId, relativePath),
  },
  settings: {
    get: () => bridge().settings.get(),
    set: async (patch: Partial<DesktopSettings>) => {
      const nextSettings = await bridge().settings.set(toPlainJson(patch))
      emitSettingsUpdated(nextSettings)
      return nextSettings
    },
    getSecret: (key: string) => bridge().settings.getSecret(key),
    setSecret: (key: string, value: string | null) =>
      bridge().settings.setSecret(key, value),
  },
  files: {
    list: (workspaceId: string, relativePath = '') =>
      bridge().files.list(workspaceId, relativePath),
    read: (workspaceId: string, relativePath: string) =>
      bridge().files.read(workspaceId, relativePath),
    write: (workspaceId: string, relativePath: string, content: string) =>
      bridge().files.write(workspaceId, relativePath, content),
    importLocal: (workspaceId: string, localPath: string, targetRelativePath: string) =>
      bridge().files.importLocal(workspaceId, localPath, targetRelativePath),
    mkdir: (workspaceId: string, relativePath: string) =>
      bridge().files.mkdir(workspaceId, relativePath),
    rename: (workspaceId: string, fromRelativePath: string, toRelativePath: string) =>
      bridge().files.rename(workspaceId, fromRelativePath, toRelativePath),
    delete: (workspaceId: string, relativePath: string) =>
      bridge().files.delete(workspaceId, relativePath),
  },
  runtime: {
    startRun: (payload: {
      workspaceId: string
      sessionId?: string | null
      mode: 'ask' | 'plan' | 'agent'
      message: string
      modelId: string
      contextRefs: string[]
      workspace?: DesktopWorkspace | null
    }) => bridge().runtime.startRun(toPlainJson(payload)),
    cancelRun: (runId: string) => bridge().runtime.cancelRun(runId),
    respondTool: (payload: {
      runId: string
      toolCallId: string
      decision: 'approve' | 'reject'
      targetRelativePath?: string
    }) => bridge().runtime.respondTool(toPlainJson(payload)),
    testProvider: (providerId: string) => bridge().runtime.testProvider(providerId),
    testModel: (modelId: string) => bridge().runtime.testModel(modelId),
    onEvent: (listener: Parameters<DesktopBridge['runtime']['onEvent']>[0]) =>
      bridge().runtime.onEvent(listener),
  },
  cloud: {
    login: (payload: { serverUrl: string; username: string; password: string }) =>
      bridge().cloud.login(toPlainJson(payload)),
    loginWithDingtalk: (payload: { serverUrl: string; authCode: string; orgId?: string | null }) =>
      requireCloudMethod('loginWithDingtalk')(toPlainJson(payload)),
    logout: () => bridge().cloud.logout(),
    getSession: () => bridge().cloud.getSession(),
    getDingtalkLoginOptions: (serverUrl: string) =>
      requireCloudMethod('getDingtalkLoginOptions')(serverUrl),
    getDingtalkConfig: (serverUrl: string, orgId?: string | null) =>
      requireCloudMethod('getDingtalkConfig')(serverUrl, orgId ?? null),
    startDingtalkDesktopLogin: (payload: {
      serverUrl: string
      orgId?: string | null
      redirect?: string | null
    }) => requireCloudMethod('startDingtalkDesktopLogin')(toPlainJson(payload)),
    getDingtalkDesktopLoginStatus: (payload: {
      serverUrl: string
      loginId: string
      pollToken: string
    }) => requireCloudMethod('getDingtalkDesktopLoginStatus')(toPlainJson(payload)),
    exchangeDingtalkDesktopLogin: (payload: {
      serverUrl: string
      loginId: string
      pollToken: string
    }) => requireCloudMethod('exchangeDingtalkDesktopLogin')(toPlainJson(payload)),
    startDingtalkDocsAuthorization: (payload: {
      capabilitySet: string[]
    }) => requireCloudMethod('startDingtalkDocsAuthorization')(toPlainJson(payload)),
    getDingtalkDocsAuthorizationStatus: (payload: {
      capabilitySet: string[]
    }) => requireCloudMethod('getDingtalkDocsAuthorizationStatus')(toPlainJson(payload)),
    getDingtalkDocsAuthorizationRequest: (authRequestId: string) =>
      requireCloudMethod('getDingtalkDocsAuthorizationRequest')(authRequestId),
    getDingtalkDocsResource: (resourceId: string) =>
      requireCloudMethod('getDingtalkDocsResource')(resourceId),
    createDingtalkDocsFolder: (payload: {
      workspaceId: string
      name: string
      parentResourceId?: string | null
    }) => requireCloudMethod('createDingtalkDocsFolder')(toPlainJson(payload)),
    createDingtalkDocsEditSession: (payload: {
      resourceId: string
      workspaceId?: string | null
      resourceName?: string | null
      contentFormat?: string | null
      sourceVersion?: string | null
      sourceContentHash?: string | null
      sourceContent: string
      changeRequest?: string | null
      proposedOperations?: Array<{
        op: string
        selector?: string | null
        description?: string | null
        content?: string | null
      }>
      traceId?: string | null
    }) => requireCloudMethod('createDingtalkDocsEditSession')(toPlainJson(payload)),
    getDingtalkDocsEditSession: (editSessionId: string) =>
      requireCloudMethod('getDingtalkDocsEditSession')(editSessionId),
    submitDingtalkDocsEditSessionResult: (
      editSessionId: string,
      payload: {
        status: string
        executor: string
        resultVersion?: string | null
        resultContentHash?: string | null
        resultContent?: string | null
        resultSummary?: string | null
        conflictReason?: string | null
        errorMessage?: string | null
        appliedOperations?: Array<{
          op: string
          selector?: string | null
          description?: string | null
          content?: string | null
        }>
      },
    ) => requireCloudMethod('submitDingtalkDocsEditSessionResult')(editSessionId, toPlainJson(payload)),
    startDingtalkDocsEditExecution: (editSessionId: string, payload: {
        executor: string
        executionMode?: string | null
        executorRef?: string | null
        requestedOperations?: Array<{
          op: string
          selector?: string | null
          description?: string | null
          content?: string | null
        }>
        traceId?: string | null
      },
    ) => requireCloudMethod('startDingtalkDocsEditExecution')(editSessionId, toPlainJson(payload)),
    issueDingtalkDocsEditExecutionHandoff: (editSessionId: string, executionId: string, payload: {
        handoffMode?: string | null
        ttlSeconds?: number | null
      },
    ) =>
      requireCloudMethod('issueDingtalkDocsEditExecutionHandoff')(
        editSessionId,
        executionId,
        toPlainJson(payload),
      ),
    appendDingtalkDocsEditExecutionEvent: (editSessionId: string, executionId: string, payload: {
        eventType: string
        level?: string | null
        message: string
        details?: Record<string, unknown>
        operations?: Array<{
          op: string
          selector?: string | null
          description?: string | null
          content?: string | null
        }>
      },
    ) =>
      requireCloudMethod('appendDingtalkDocsEditExecutionEvent')(
        editSessionId,
        executionId,
        toPlainJson(payload),
      ),
    finishDingtalkDocsEditExecution: (editSessionId: string, executionId: string, payload: {
        status: string
        resultVersion?: string | null
        resultContentHash?: string | null
        resultContent?: string | null
        resultSummary?: string | null
        conflictReason?: string | null
        errorMessage?: string | null
        appliedOperations?: Array<{
          op: string
          selector?: string | null
          description?: string | null
          content?: string | null
        }>
        resultResource?: {
          resourceId?: string | null
          resourceType?: string | null
          workspaceId?: string | null
          title?: string | null
          url?: string | null
        } | null
      },
    ) =>
      requireCloudMethod('finishDingtalkDocsEditExecution')(
        editSessionId,
        executionId,
        toPlainJson(payload),
      ),
    getDingtalkDocsEditTimeline: (editSessionId: string) =>
      requireCloudMethod('getDingtalkDocsEditTimeline')(editSessionId),
    requestRemoteInstance: (payload: {
      name: string
      reason?: string | null
      soulId?: string | null
      models?: string[]
      defaultModelId?: string | null
    }) =>
      bridge().cloud.requestRemoteInstance(toPlainJson(payload)),
    listRemoteModels: () => requireCloudMethod('listRemoteModels')(),
    listRemoteSouls: (limit = 200) => requireCloudMethod('listRemoteSouls')(limit),
    listRemoteInstanceRequests: (limit = 10) => bridge().cloud.listRemoteInstanceRequests(limit),
    getRemoteInstanceRequest: (requestId: string) => bridge().cloud.getRemoteInstanceRequest(requestId),
    retryRemoteInstanceRequest: (requestId: string) =>
      requireCloudMethod('retryRemoteInstanceRequest')(requestId),
    deleteRemoteInstanceRequest: (requestId: string) =>
      requireCloudMethod('deleteRemoteInstanceRequest')(requestId),
    listRemoteWorkspaces: () => bridge().cloud.listRemoteWorkspaces(),
    listRemoteWorkspacesPage: (params?: { search?: string; limit?: number; offset?: number }) =>
      requireCloudMethod('listRemoteWorkspacesPage')(toPlainJson(params || {})),
    openRemoteWorkspace: async (instanceId: string) => {
      const workspace = await bridge().cloud.openRemoteWorkspace(instanceId)
      emitWorkspacesUpdated()
      return workspace
    },
    updateRemoteWorkspace: async (
      instanceId: string,
      payload: {
        name: string
        soulId?: string | null
        modelIds: string[]
        defaultModelId?: string | null
      },
    ) => {
      const summary = await requireCloudMethod('updateRemoteWorkspace')(instanceId, toPlainJson(payload))
      emitWorkspacesUpdated()
      return summary
    },
    getRemoteChannelSettings: (instanceId: string) =>
      requireCloudMethod('getRemoteChannelSettings')(instanceId),
    updateRemoteChannelSettings: async (
      instanceId: string,
      payload: DesktopRemoteChannelSettings,
    ) => {
      const response = await requireCloudMethod('updateRemoteChannelSettings')(
        instanceId,
        toPlainJson(payload),
      )
      emitWorkspacesUpdated()
      return response
    },
    getRemoteOpenClawConfig: (instanceId: string) =>
      requireCloudMethod('getRemoteOpenClawConfig')(instanceId),
    listRemoteRuntimeModels: (instanceId: string) =>
      requireCloudMethod('listRemoteRuntimeModels')(instanceId),
    updateRemoteOpenClawConfig: async (
      instanceId: string,
      payload: {
        mode: DesktopOpenClawConfigMode
        config: Record<string, unknown> | null
      },
    ): Promise<DesktopOpenClawJsonConfigResponse> => {
      const response = await requireCloudMethod('updateRemoteOpenClawConfig')(
        instanceId,
        toPlainJson(payload),
      )
      emitWorkspacesUpdated()
      return response
    },
    restartRemoteWorkspace: (instanceId: string) =>
      requireCloudMethod('restartRemoteWorkspace')(instanceId),
    deleteRemoteWorkspace: async (instanceId: string) => {
      const result = await requireCloudMethod('deleteRemoteWorkspace')(instanceId)
      emitWorkspacesUpdated()
      return result
    },
    getRemoteLogSummary: (instanceId: string) => bridge().cloud.getRemoteLogSummary(instanceId),
    getRemoteEnvironmentOverview: (instanceId: string) =>
      requireCloudMethod('getRemoteEnvironmentOverview')(instanceId),
    listRemoteEnvironmentRecipes: (instanceId: string) =>
      requireCloudMethod('listRemoteEnvironmentRecipes')(instanceId),
    diagnoseRemoteEnvironment: (
      instanceId: string,
      payload?: { skillId?: string | null; skillSlug?: string | null },
    ) => requireCloudMethod('diagnoseRemoteEnvironment')(instanceId, toPlainJson(payload || {})),
    createRemoteEnvironmentTask: (
      instanceId: string,
      payload: { recipeKey: string; triggerSource?: string; skillId?: string | null; skillSlug?: string | null },
    ) => requireCloudMethod('createRemoteEnvironmentTask')(instanceId, toPlainJson(payload)),
    listRemoteEnvironmentTasks: (instanceId: string) =>
      requireCloudMethod('listRemoteEnvironmentTasks')(instanceId),
    getRemoteEnvironmentTask: (instanceId: string, taskId: string) =>
      requireCloudMethod('getRemoteEnvironmentTask')(instanceId, taskId),
    listAppSkills: (instanceId: string) => requireCloudMethod('listAppSkills')(instanceId),
    listRuntimeSkills: (instanceId: string) => requireCloudMethod('listRuntimeSkills')(instanceId),
    updateRuntimeSkill: (
      instanceId: string,
      slug: string,
      payload: { enabled?: boolean; config?: Record<string, unknown> },
    ) => bridge().cloud.updateRuntimeSkill(instanceId, slug, toPlainJson(payload)),
    listFiles: (instanceId: string, relativePath = '') => bridge().cloud.listFiles(instanceId, relativePath),
    readFile: (instanceId: string, relativePath: string) => bridge().cloud.readFile(instanceId, relativePath),
    writeFile: (
      instanceId: string,
      relativePath: string,
      content: string,
      options?: { baseVersionToken?: string | null; force?: boolean; captureConflict?: boolean },
    ) => bridge().cloud.writeFile(instanceId, relativePath, content, options ? toPlainJson(options) : undefined),
    mkdir: (instanceId: string, relativePath: string) => bridge().cloud.mkdir(instanceId, relativePath),
    renameFile: (instanceId: string, fromRelativePath: string, toRelativePath: string) => bridge().cloud.renameFile(instanceId, fromRelativePath, toRelativePath),
    deleteFile: (instanceId: string, relativePath: string) => bridge().cloud.deleteFile(instanceId, relativePath),
    startUploadFiles: (instanceId: string, localPaths: string[], targetDir?: string) =>
      requireCloudMethod('startUploadFiles')(instanceId, localPaths, targetDir),
    waitForUpload: (uploadId: string) => requireCloudMethod('waitForUpload')(uploadId),
    cancelUpload: (uploadId: string) => requireCloudMethod('cancelUpload')(uploadId),
    uploadFiles: (instanceId: string, localPaths: string[], targetDir?: string) => bridge().cloud.uploadFiles(instanceId, localPaths, targetDir),
    downloadFile: (instanceId: string, relativePath: string, targetDir: string) => bridge().cloud.downloadFile(instanceId, relativePath, targetDir),
    createRemoteHtmlPreview: (instanceId: string, relativePath: string) =>
      requireCloudMethod('createRemoteHtmlPreview')(instanceId, relativePath),
    disposeRemoteHtmlPreview: (previewId: string) =>
      requireCloudMethod('disposeRemoteHtmlPreview')(previewId),
    getRemoteOfficeConfig: (instanceId: string, relativePath: string) =>
      requireCloudMethod('getRemoteOfficeConfig')(instanceId, relativePath),
    forceSaveOfficeDocument: (
      instanceId: string,
      relativePath: string,
      payload?: { documentKey?: string | null },
    ) => requireCloudMethod('forceSaveOfficeDocument')(instanceId, relativePath, toPlainJson(payload || {})),
    openOfficeDocument: (instanceId: string, relativePath: string) =>
      requireCloudMethod('openOfficeDocument')(instanceId, relativePath),
    listRemoteInstanceModels: (instanceId: string) =>
      requireCloudMethod('listRemoteInstanceModels')(instanceId),
    listChatSessions: (instanceId: string) => bridge().cloud.listChatSessions(instanceId),
    listChatMessages: (
      instanceId: string,
      sessionKey: string,
      options?: {
        limit?: number
        beforeMessageId?: string | null
        afterMessageId?: string | null
        summaryFingerprint?: string | null
      },
    ) => bridge().cloud.listChatMessages(instanceId, sessionKey, options ? toPlainJson(options) : undefined),
    sendChatMessage: (payload: {
      instanceId: string
      sessionKey?: string
      message: string
      model?: string | null
      thinking?: string | null
      reasoningLevel?: 'on' | 'off' | 'stream' | null
      verboseLevel?: 'off' | 'on' | 'full' | null
      clientCapabilities?: DesktopChatClientCapabilities | null
      attachments?: Array<{
        path: string
        name: string
        size: number
        type: 'image' | 'file'
        mimeType?: string | null
      }>
    }) => bridge().cloud.sendChatMessage(toPlainJson(payload)),
    updateChatSession: (
      instanceId: string,
      sessionKey: string,
      patch: { title?: string | null; model?: string | null },
    ) => bridge().cloud.updateChatSession(instanceId, sessionKey, toPlainJson(patch)),
    renameChatSession: (instanceId: string, sessionKey: string, title: string) =>
      bridge().cloud.renameChatSession(instanceId, sessionKey, title),
    deleteChatSession: (instanceId: string, sessionKey: string) =>
      bridge().cloud.deleteChatSession(instanceId, sessionKey),
    startChatStream: (instanceId: string, sessionKey: string, channelId: string) =>
      bridge().cloud.startChatStream(instanceId, sessionKey, channelId),
    stopChatStream: (channelId: string) => bridge().cloud.stopChatStream(channelId),
    onEvent: (listener: Parameters<DesktopBridge['cloud']['onEvent']>[0]) =>
      bridge().cloud.onEvent(listener),
    listSkills: (params?: { q?: string; category?: string; status?: string }) =>
      bridge().cloud.listSkills(params ? toPlainJson(params) : undefined),
    listInstanceSkillCatalog: (instanceId: string) => bridge().cloud.listInstanceSkillCatalog(instanceId),
    listInstanceSkills: (instanceId: string) => bridge().cloud.listInstanceSkills(instanceId),
    installSkill: (
      instanceId: string,
      payload: { skillId?: string; releaseId?: string; config?: Record<string, unknown> },
    ) => bridge().cloud.installSkill(instanceId, toPlainJson(payload)),
    updateInstanceSkill: (
      instanceId: string,
      skillId: string,
      payload: { enabled?: boolean; config?: Record<string, unknown> },
    ) => bridge().cloud.updateInstanceSkill(instanceId, skillId, toPlainJson(payload)),
    uninstallSkill: (instanceId: string, skillId: string) =>
      bridge().cloud.uninstallSkill(instanceId, skillId),
    listCronJobs: (instanceId: string, params?: { refreshStatus?: boolean }) =>
      bridge().cloud.listCronJobs(instanceId, params ? toPlainJson(params) : undefined),
    getCronJob: (instanceId: string, jobId: string) => bridge().cloud.getCronJob(instanceId, jobId),
    updateCronJob: (
      instanceId: string,
      jobId: string,
      payload: {
        name?: string
        description?: string
        enabled?: boolean
        scheduleType?: string
        scheduleValue?: string
        timezone?: string
        sessionTarget?: string
        delivery?: Record<string, unknown>
        rawPatch?: Record<string, unknown>
      },
    ) => bridge().cloud.updateCronJob(instanceId, jobId, toPlainJson(payload)),
    runCronJob: (instanceId: string, jobId: string) => bridge().cloud.runCronJob(instanceId, jobId),
    deleteCronJob: (instanceId: string, jobId: string) => bridge().cloud.deleteCronJob(instanceId, jobId),
    listCronRuns: (instanceId: string, params?: { jobId?: string; limit?: number }) =>
      bridge().cloud.listCronRuns(instanceId, params ? toPlainJson(params) : undefined),
  },
  handoff: {
    export: (payload: {
      workspaceId: string
      sessionId: string
      title: string
      summary: string
      nextSteps: string[]
      messageIds: string[]
      artifactIds: string[]
    }) => bridge().handoff.export(toPlainJson(payload)),
  },
}
