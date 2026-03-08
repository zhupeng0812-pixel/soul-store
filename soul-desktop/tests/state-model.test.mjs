import test from 'node:test'
import assert from 'node:assert/strict'

import {
  defaultState,
  getLaunchStateSnapshot,
  markLaunchExitedClean,
  markLaunchStarted,
  mergeState,
  updateWorkspaceViewStateInMemory,
  withWorkspaceDefaults,
} from '../electron/state-model.mjs'

test('defaultState initializes workspace recovery settings', () => {
  const state = defaultState()
  assert.deepEqual(state.workspaceStates, [])
  assert.equal(state.settings.workspace.reopenLastWorkspaceOnLaunch, true)
  assert.equal(state.settings.workspace.restoreTabsOnLaunch, true)
  assert.equal(state.settings.workspace.confirmBeforeDiscardingChanges, true)
})

test('mergeState normalizes workspace view state and new settings', () => {
  const merged = mergeState({
    workspaces: [{ name: 'Alpha', workspaceType: 'local_temp' }],
    workspaceStates: [{
      workspaceId: 'ws-1',
      selectedFile: 'materials/brief.md',
      openTabs: ['materials/brief.md'],
      activeTab: 'materials/brief.md',
    }],
    settings: {
      workspace: {
        confirmBeforeDiscardingChanges: false,
      },
    },
  })

  assert.equal(merged.workspaces.length, 1)
  assert.equal(merged.workspaceStates[0].workspaceId, 'ws-1')
  assert.equal(merged.workspaceStates[0].selectedFile, 'materials/brief.md')
  assert.equal(merged.settings.workspace.confirmBeforeDiscardingChanges, false)
  assert.equal(merged.settings.workspace.reopenLastWorkspaceOnLaunch, true)
  assert.deepEqual(merged.settings.modelProviders, [])
  assert.deepEqual(merged.settings.models, [])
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
  })

  assert.equal(created.workspaceId, 'ws-1')
  assert.equal(created.selectedFile, 'outputs/result.md')
  assert.deepEqual(created.expandedKeys, ['materials'])
  assert.deepEqual(created.openTabs, ['outputs/result.md'])

  const updated = updateWorkspaceViewStateInMemory(state, 'ws-1', {
    selectedFile: 'materials/brief.md',
  })
  assert.equal(updated.selectedFile, 'materials/brief.md')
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
