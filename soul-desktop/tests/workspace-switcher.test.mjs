import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

import {
  buildWorkspaceChatRouteTarget,
  buildWorkspaceCollaborateRouteTarget,
  buildWorkspaceDefaultRouteTarget,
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

test('workspace collaborate route target opens the split workbench by default', () => {
  assert.deepEqual(
    buildWorkspaceCollaborateRouteTarget(createWorkspace({ workspaceId: 'ws-split-default' })),
    {
      path: '/desktop/workspaces/ws-split-default',
      query: { mode: 'split' },
    },
  )
})

test('workspace default and chat route helpers expose restore and explicit chat entries', () => {
  assert.equal(
    buildWorkspaceDefaultRouteTarget(createWorkspace({ workspaceId: 'ws-default-route' })),
    '/desktop/workspaces/ws-default-route',
  )
  assert.deepEqual(
    buildWorkspaceChatRouteTarget(createWorkspace({ workspaceId: 'ws-chat-route' })),
    {
      path: '/desktop/workspaces/ws-chat-route',
      query: { mode: 'chat' },
    },
  )
})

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

test('workspace switch route target preserves tool pages and restores workbench layouts per workspace', () => {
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
  const defaultRoute = {
    name: 'DesktopWorkspace',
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
  assert.deepEqual(
    buildWorkspaceSwitchRouteTarget(
      defaultRoute,
      createWorkspace({ workspaceId: 'ws-default', workspaceType: 'remote_shell' }),
    ),
    {
      path: '/desktop/workspaces/ws-default',
      query: { mode: 'chat' },
    },
  )
})

test('desktop default workspace entry restores the remembered workbench layout', async () => {
  const routerSource = await fs.readFile(
    new URL('../src/router/index.ts', import.meta.url),
    'utf8',
  )
  const homeSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopHomeView.vue', import.meta.url),
    'utf8',
  )
  const sidebarSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopSidebar.vue', import.meta.url),
    'utf8',
  )
  const paletteSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopCommandPalette.vue', import.meta.url),
    'utf8',
  )
  const workspaceViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceView.vue', import.meta.url),
    'utf8',
  )
  const workbenchViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(routerSource, /return buildWorkspaceDefaultRouteTarget\(workspace\)/)
  assert.match(routerSource, /return buildWorkspaceDefaultRouteTarget\(fallbackWorkspace\)/)
  assert.match(homeSource, /router\.replace\(buildWorkspaceDefaultRouteTarget\(nextPrimaryWorkspace\)\)/)
  assert.match(homeSource, /router\.push\(buildWorkspaceDefaultRouteTarget\(workspace\)\)/)
  assert.match(sidebarSource, /target: buildWorkspaceDefaultRouteTarget\(primaryWorkspace\.value\)/)
  assert.match(sidebarSource, /@click="router\.push\(item\.target \|\| item\.path\)"/)
  assert.match(paletteSource, /await router\.push\(buildWorkspaceDefaultRouteTarget\(workspace\)\)/)
  assert.match(paletteSource, /await router\.push\(buildWorkspaceCollaborateRouteTarget\(workspaceId\)\)/)
  assert.match(workspaceViewSource, /function resolveStoredWorkbenchMode\(\)/)
  assert.match(workspaceViewSource, /const preferredMode = resolveStoredWorkbenchMode\(\) \|\| 'chat'/)
  assert.match(workspaceViewSource, /persistWorkspaceState\(\{ lastWorkbenchMode: nextMode \}\)/)
  assert.match(workspaceViewSource, /persistWorkspaceState\(\{ workspaceSidebarCollapsed: collapsed \}\)/)
  assert.match(workspaceViewSource, /query: \{ mode: 'split' \},/)
  assert.match(workspaceViewSource, /buildWorkspaceChatRouteTarget\(workspaceId\.value\)/)
  assert.match(workbenchViewSource, /if \(routeMode === 'chat'\) return 'chat'/)
  assert.match(workbenchViewSource, /normalizeWorkbenchMode\(context\.workspaceState\.value\?\.lastWorkbenchMode\)/)
  assert.match(workbenchViewSource, /return 'chat'/)
  assert.match(workbenchViewSource, /persistWorkspaceState\(\{ fileSidebarCollapsed: collapsed \}\)/)
})

test('split workbench keeps the resize handle without a persistent center divider line', async () => {
  const workbenchViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(workbenchViewSource, /\.desktop-workbench-divider::before \{[\s\S]*background: transparent;/)
  assert.match(workbenchViewSource, /\.desktop-workbench-divider:hover::after,[\s\S]*background: var\(--desktop-highlight\);/)
})

test('workspace and file sidebars persist draggable widths', async () => {
  const workspaceViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceView.vue', import.meta.url),
    'utf8',
  )
  const workbenchViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )
  const filesViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const remoteWorkspaceTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(workspaceViewSource, /remoteWorkspaceSidebarWidth/)
  assert.match(workspaceViewSource, /persistWorkspaceState\(\{ collaborateSidebarWidth: value \}\)/)
  assert.match(workspaceViewSource, /aria-label="调整工作区侧栏宽度"/)
  assert.match(workspaceViewSource, /:expanded-width="remoteWorkspaceSidebarWidth"/)
  assert.match(workbenchViewSource, /fileSidebarWidth/)
  assert.match(workbenchViewSource, /persistWorkspaceState\(\{ fileSidebarWidth: value \}\)/)
  assert.match(workbenchViewSource, /aria-label="调整文件树宽度"/)
  assert.match(filesViewSource, /persistWorkspaceState\(\{ fileSidebarWidth: value \}\)/)
  assert.match(filesViewSource, /aria-label="调整文件树宽度"/)
  assert.match(remoteWorkspaceTreeSource, /expandedWidth\?: number \| null/)
  assert.match(remoteWorkspaceTreeSource, /const treeWidthStyle = computed\(/)
})
