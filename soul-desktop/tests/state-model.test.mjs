import test from 'node:test'
import assert from 'node:assert/strict'

import { DEFAULT_CLOUD_SERVER_URL } from '../src/shared/cloud-config.mjs'
import {
  defaultState,
  getLaunchStateSnapshot,
  listRemoteWorkspaceIdsToClearOnServerChange,
  markLaunchExitedClean,
  markLaunchStarted,
  mergeState,
  updateWorkspaceViewStateInMemory,
  withWorkspaceDefaults,
} from '../electron/state-model.mjs'

test('defaultState initializes workspace recovery settings', () => {
  const state = defaultState()
  assert.deepEqual(state.workspaceStates, [])
  assert.equal(state.settings.account.serverUrl, DEFAULT_CLOUD_SERVER_URL)
  assert.equal(state.settings.themePreset, 'default')
  assert.equal(state.settings.workspace.reopenLastWorkspaceOnLaunch, true)
  assert.equal(state.settings.workspace.restoreTabsOnLaunch, true)
  assert.equal(state.settings.workspace.confirmBeforeDiscardingChanges, true)
  assert.equal(state.settings.workspace.lastWorkbenchMode, null)
  assert.equal(state.settings.workspace.collaborateSidebarWidth, null)
  assert.equal(state.settings.workspace.fileSidebarWidth, null)
  assert.equal(state.settings.workspace.workbenchSplitRatio, null)
})

test('mergeState normalizes workspace view state and user layout settings', () => {
  const merged = mergeState({
    workspaces: [{ name: 'Alpha', workspaceType: 'local_temp', primary: true }],
    workspaceStates: [{
      workspaceId: 'ws-1',
      selectedFile: 'materials/brief.md',
      openTabs: ['materials/brief.md'],
      activeTab: 'materials/brief.md',
      chatComposerDraft: '继续分析这个文件',
      lastWorkbenchMode: 'split',
      workspaceSidebarCollapsed: true,
      fileSidebarCollapsed: false,
      collaborateSidebarWidth: 236,
      fileSidebarWidth: 248,
      workbenchSplitRatio: 0.4,
    }],
    settings: {
      workspace: {
        confirmBeforeDiscardingChanges: false,
        lastWorkbenchMode: 'split',
        collaborateSidebarWidth: 236,
        fileSidebarWidth: 248,
        workbenchSplitRatio: 0.4,
      },
    },
  })

  assert.equal(merged.workspaces.length, 1)
  assert.equal(merged.workspaces[0].primary, true)
  assert.equal(merged.workspaceStates[0].workspaceId, 'ws-1')
  assert.equal(merged.workspaceStates[0].selectedFile, 'materials/brief.md')
  assert.equal(merged.workspaceStates[0].chatComposerDraft, '继续分析这个文件')
  assert.equal(merged.workspaceStates[0].filePreviewMode, 'file')
  assert.equal(merged.workspaceStates[0].lastBrowserUrl, null)
  assert.equal(merged.workspaceStates[0].lastWorkbenchMode, 'split')
  assert.equal(merged.workspaceStates[0].workspaceSidebarCollapsed, true)
  assert.equal(merged.workspaceStates[0].fileSidebarCollapsed, false)
  assert.equal(merged.workspaceStates[0].collaborateSidebarWidth, 236)
  assert.equal(merged.workspaceStates[0].fileSidebarWidth, 248)
  assert.equal(merged.workspaceStates[0].workbenchSplitRatio, 0.4)
  assert.equal(merged.settings.workspace.confirmBeforeDiscardingChanges, false)
  assert.equal(merged.settings.workspace.reopenLastWorkspaceOnLaunch, true)
  assert.equal(merged.settings.workspace.lastWorkbenchMode, 'split')
  assert.equal(merged.settings.workspace.collaborateSidebarWidth, 236)
  assert.equal(merged.settings.workspace.fileSidebarWidth, 248)
  assert.equal(merged.settings.workspace.workbenchSplitRatio, 0.4)
  assert.equal(merged.settings.themePreset, 'default')
  assert.deepEqual(merged.settings.modelProviders, [])
  assert.deepEqual(merged.settings.models, [])
})

test('mergeState migrates legacy workspace layout from last opened workspace state', () => {
  const merged = mergeState({
    meta: {
      lastOpenedWorkspaceId: 'ws-2',
    },
    workspaceStates: [
      {
        workspaceId: 'ws-1',
        lastWorkbenchMode: 'chat',
        collaborateSidebarWidth: 220,
      },
      {
        workspaceId: 'ws-2',
        lastWorkbenchMode: 'file',
        collaborateSidebarWidth: 280,
        fileSidebarWidth: 244,
        workbenchSplitRatio: 0.38,
      },
    ],
  })

  assert.equal(merged.settings.workspace.lastWorkbenchMode, 'file')
  assert.equal(merged.settings.workspace.collaborateSidebarWidth, 280)
  assert.equal(merged.settings.workspace.fileSidebarWidth, 244)
  assert.equal(merged.settings.workspace.workbenchSplitRatio, 0.38)
  assert.equal(merged.workspaceStates[1].workspaceId, 'ws-2')
  assert.equal(merged.workspaceStates[1].lastWorkbenchMode, 'file')
  assert.equal(merged.workspaceStates[1].collaborateSidebarWidth, 280)
  assert.equal(merged.workspaceStates[1].fileSidebarWidth, 244)
  assert.equal(merged.workspaceStates[1].workbenchSplitRatio, 0.38)
})

test('withWorkspaceDefaults sets primary flag to false unless explicitly selected', () => {
  const primary = withWorkspaceDefaults({
    workspaceId: 'ws-primary',
    name: 'Primary',
    workspaceType: 'local_shell',
    primary: true,
  })
  const secondary = withWorkspaceDefaults({
    workspaceId: 'ws-secondary',
    name: 'Secondary',
    workspaceType: 'local_temp',
  })

  assert.equal(primary.primary, true)
  assert.equal(secondary.primary, false)
})

test('mergeState keeps only one primary workspace when legacy data is dirty', () => {
  const merged = mergeState({
    workspaces: [
      { workspaceId: 'ws-1', name: 'Primary A', workspaceType: 'local_shell', primary: true },
      { workspaceId: 'ws-2', name: 'Primary B', workspaceType: 'local_temp', primary: true },
    ],
  })

  assert.equal(merged.workspaces[0].primary, true)
  assert.equal(merged.workspaces[1].primary, false)
})

test('mergeState migrates legacy modelProfiles into provider and model catalog', () => {
  const merged = mergeState({
    settings: {
      modelProfiles: [{
        profileId: 'legacy-1',
        name: '历史 Qwen',
        providerType: 'ollama',
        baseUrl: 'http://127.0.0.1:11434',
        modelName: 'qwen2.5-coder:7b',
        apiKeyRef: 'legacy-secret',
        supportsTools: true,
      }],
    },
  })

  assert.equal(merged.settings.modelProviders.length, 1)
  assert.equal(merged.settings.models.length, 1)
  assert.equal(merged.settings.modelProviders[0].apiType, 'ollama')
  assert.equal(merged.settings.models[0].name, 'qwen2.5-coder:7b')
})

test('mergeState normalizes remote session cache metadata', () => {
  const merged = mergeState({
    sessions: [{
      sessionId: 'session-1',
      workspaceId: 'ws-1',
      backendSessionKey: 'remote-session-1',
      title: '远程会话',
      remoteWorkspaceScopeKey: 'https://cloud.example.com::user-1::ws-1::instance-1',
      remoteSummaryFingerprint: 'fingerprint-1',
      lastRemoteSummarySyncedAt: '2026-03-25T08:00:00.000Z',
      remoteCacheStatus: 'dirty',
    }],
  })

  assert.equal(merged.sessions.length, 1)
  assert.equal(merged.sessions[0].backendSessionKey, 'remote-session-1')
  assert.equal(
    merged.sessions[0].remoteWorkspaceScopeKey,
    'https://cloud.example.com::user-1::ws-1::instance-1',
  )
  assert.equal(merged.sessions[0].remoteSummaryFingerprint, 'fingerprint-1')
  assert.equal(merged.sessions[0].lastRemoteSummarySyncedAt, '2026-03-25T08:00:00.000Z')
  assert.equal(merged.sessions[0].lastRemoteMessagesSyncedAt, null)
  assert.equal(merged.sessions[0].remoteCacheStatus, 'dirty')
  assert.equal(merged.sessions[0].modelId, null)
  assert.equal(merged.sessions[0].modelProfileId, null)
})

test('updateWorkspaceViewStateInMemory creates and updates persisted workspace view state', () => {
  const state = defaultState()
  const workspace = withWorkspaceDefaults({
    workspaceId: 'ws-1',
    name: 'Alpha',
    workspaceType: 'local_temp',
    localRootPath: '/tmp/alpha',
  })
  state.workspaces.push(workspace)

  const created = updateWorkspaceViewStateInMemory(state, 'ws-1', {
    selectedFile: 'outputs/result.md',
    expandedKeys: ['materials'],
    openTabs: ['outputs/result.md'],
    activeTab: 'outputs/result.md',
    chatComposerDraft: '分析下这个结果',
    lastWorkbenchMode: 'chat',
    workspaceSidebarCollapsed: false,
    fileSidebarCollapsed: true,
    collaborateSidebarWidth: 320,
    fileSidebarWidth: 244,
    workbenchSplitRatio: 0.34,
  })

  assert.equal(created.workspaceId, 'ws-1')
  assert.equal(created.selectedFile, 'outputs/result.md')
  assert.deepEqual(created.expandedKeys, ['materials'])
  assert.deepEqual(created.openTabs, ['outputs/result.md'])
  assert.equal(created.chatComposerDraft, '分析下这个结果')
  assert.equal(created.filePreviewMode, 'file')
  assert.equal(created.lastBrowserUrl, null)
  assert.equal(created.lastWorkbenchMode, 'chat')
  assert.equal(created.workspaceSidebarCollapsed, false)
  assert.equal(created.fileSidebarCollapsed, true)
  assert.equal(created.collaborateSidebarWidth, 320)
  assert.equal(created.fileSidebarWidth, 244)
  assert.equal(created.workbenchSplitRatio, 0.34)

  const updated = updateWorkspaceViewStateInMemory(state, 'ws-1', {
    selectedFile: 'materials/brief.md',
    chatComposerDraft: '继续追问',
    filePreviewMode: 'browser',
    lastBrowserUrl: 'https://example.com',
  })
  assert.equal(updated.selectedFile, 'materials/brief.md')
  assert.equal(updated.chatComposerDraft, '继续追问')
  assert.equal(updated.filePreviewMode, 'browser')
  assert.equal(updated.lastBrowserUrl, 'https://example.com')
  assert.equal(state.workspaceStates.length, 1)
})

test('launch lifecycle detects previous unclean exit', () => {
  const cleanState = defaultState()
  cleanState.meta.lastOpenedWorkspaceId = 'ws-1'
  updateWorkspaceViewStateInMemory(cleanState, 'ws-1', {
    selectedFile: 'outputs/result.md',
  })

  const firstLaunch = markLaunchStarted(cleanState)
  assert.equal(firstLaunch.previousExitWasClean, true)
  assert.equal(firstLaunch.launchInProgress, true)
  assert.equal(firstLaunch.lastOpenedFile, 'outputs/result.md')

  markLaunchExitedClean(cleanState)
  const postExit = getLaunchStateSnapshot(cleanState)
  assert.equal(postExit.launchInProgress, false)

  const crashedState = mergeState({
    meta: {
      launchInProgress: true,
      lastOpenedWorkspaceId: 'ws-1',
    },
    workspaceStates: [{
      workspaceId: 'ws-1',
      selectedFile: 'materials/brief.md',
    }],
  })
  const crashedLaunch = markLaunchStarted(crashedState)
  assert.equal(crashedLaunch.previousExitWasClean, false)
  assert.equal(crashedLaunch.lastOpenedFile, 'materials/brief.md')
})


test('mergeState normalizes invalid theme values to safe defaults', () => {
  const merged = mergeState({
    settings: {
      theme: 'aurora',
      themePreset: 'enterprise-x',
    },
  })

  assert.equal(merged.settings.theme, 'system')
  assert.equal(merged.settings.themePreset, 'default')
})

test('listRemoteWorkspaceIdsToClearOnServerChange removes only remote workspaces from previous server', () => {
  const merged = mergeState({
    workspaces: [
      {
        workspaceId: 'remote-old-a',
        name: 'Old A',
        workspaceType: 'remote_shell',
        remoteInstanceId: 'instance-a',
        serverOrigin: 'https://old.example.com/',
      },
      {
        workspaceId: 'remote-old-b',
        name: 'Old B',
        workspaceType: 'remote_shell',
        remoteInstanceId: 'instance-b',
        serverOrigin: 'https://old.example.com',
      },
      {
        workspaceId: 'remote-new',
        name: 'New',
        workspaceType: 'remote_shell',
        remoteInstanceId: 'instance-c',
        serverOrigin: 'https://new.example.com',
      },
      {
        workspaceId: 'local-temp',
        name: 'Local',
        workspaceType: 'local_temp',
        localRootPath: '/tmp/local',
      },
    ],
  })

  assert.deepEqual(
    listRemoteWorkspaceIdsToClearOnServerChange(
      merged,
      'https://old.example.com',
      'https://new.example.com/',
    ),
    ['remote-old-a', 'remote-old-b'],
  )
})

test('listRemoteWorkspaceIdsToClearOnServerChange ignores equivalent urls and empty previous server', () => {
  const merged = mergeState({
    workspaces: [
      {
        workspaceId: 'remote-old',
        name: 'Old',
        workspaceType: 'remote_shell',
        remoteInstanceId: 'instance-a',
        serverOrigin: 'https://same.example.com/',
      },
    ],
  })

  assert.deepEqual(
    listRemoteWorkspaceIdsToClearOnServerChange(
      merged,
      'https://same.example.com/',
      'https://same.example.com',
    ),
    [],
  )
  assert.deepEqual(
    listRemoteWorkspaceIdsToClearOnServerChange(
      merged,
      '',
      'https://other.example.com',
    ),
    [],
  )
})
