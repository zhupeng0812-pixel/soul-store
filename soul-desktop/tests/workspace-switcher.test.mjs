import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildWorkspaceSwitchRouteTarget,
  getAdjacentOpenedWorkspace,
  getOpenedWorkspaceAt,
  getPreviousOpenedWorkspace,
  hasOpenedWorkspaces,
  hasPreviousOpenedWorkspace,
  listOpenedWorkspaces,
  rememberOpenedWorkspace,
  removeOpenedWorkspace,
  resetWorkspaceSwitcherForTests,
} from '../src/desktop/workspace/use-workspace-switcher.ts'

function createWorkspace(overrides = {}) {
  return {
    workspaceId: 'ws-1',
    name: 'Workspace 1',
    workspaceType: 'local_temp',
    ...overrides,
  }
}

test('workspace switcher keeps a stable open order and updates active/previous pointers', () => {
  resetWorkspaceSwitcherForTests()
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-1', name: 'One' }))
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-2', name: 'Two' }))
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-3', name: 'Three' }))
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-2', name: 'Two renamed' }))

  assert.deepEqual(
    listOpenedWorkspaces().map((item) => [item.workspaceId, item.name]),
    [
      ['ws-1', 'One'],
      ['ws-2', 'Two renamed'],
      ['ws-3', 'Three'],
    ],
  )
  assert.equal(hasOpenedWorkspaces(3), true)
  assert.equal(hasPreviousOpenedWorkspace('ws-2'), true)
  assert.equal(getPreviousOpenedWorkspace('ws-2')?.workspaceId, 'ws-3')
})

test('workspace switcher wraps next/previous navigation over the stable ring', () => {
  resetWorkspaceSwitcherForTests()
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-1', name: 'One' }))
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-2', name: 'Two' }))
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-3', name: 'Three' }))

  assert.equal(getAdjacentOpenedWorkspace('ws-1', 1)?.workspaceId, 'ws-2')
  assert.equal(getAdjacentOpenedWorkspace('ws-3', 1)?.workspaceId, 'ws-1')
  assert.equal(getAdjacentOpenedWorkspace('ws-1', -1)?.workspaceId, 'ws-3')
  assert.equal(getOpenedWorkspaceAt(1)?.workspaceId, 'ws-2')
})

test('workspace switcher removes deleted workspaces from the ring', () => {
  resetWorkspaceSwitcherForTests()
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-1', name: 'One' }))
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-2', name: 'Two' }))
  rememberOpenedWorkspace(createWorkspace({ workspaceId: 'ws-3', name: 'Three' }))

  removeOpenedWorkspace('ws-2')

  assert.deepEqual(
    listOpenedWorkspaces().map((item) => item.workspaceId),
    ['ws-1', 'ws-3'],
  )
  assert.equal(getAdjacentOpenedWorkspace('ws-1', 1)?.workspaceId, 'ws-3')
})

test('workspace switch route target preserves files, split, and runtime semantics', () => {
  const filesRoute = {
    name: 'DesktopWorkspaceFiles',
    query: {},
  }
  const splitRoute = {
    name: 'DesktopWorkspace',
    query: { mode: 'split' },
  }
  const runtimeRoute = {
    name: 'DesktopWorkspaceRuntime',
    query: {},
  }

  assert.equal(
    buildWorkspaceSwitchRouteTarget(filesRoute, createWorkspace({ workspaceId: 'ws-files' })),
    '/desktop/workspaces/ws-files/files',
  )
  assert.deepEqual(
    buildWorkspaceSwitchRouteTarget(splitRoute, createWorkspace({ workspaceId: 'ws-split' })),
    {
      path: '/desktop/workspaces/ws-split',
      query: { mode: 'split' },
    },
  )
  assert.equal(
    buildWorkspaceSwitchRouteTarget(runtimeRoute, createWorkspace({ workspaceId: 'ws-runtime' })),
    '/desktop/workspaces/ws-runtime/runtime',
  )
  assert.equal(
    buildWorkspaceSwitchRouteTarget(
      runtimeRoute,
      createWorkspace({ workspaceId: 'ws-remote', workspaceType: 'remote_shell' }),
    ),
    '/desktop/workspaces/ws-remote',
  )
})
