import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote workspaces page header keeps title and description bottom-aligned on desktop', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspacesView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /class="workspaces-shell desktop-panel-strong/)
  assert.match(source, /\.workspaces-shell\s*\{[\s\S]*min-height:\s*100%;/)
  assert.match(source, /desktop-page-header workspaces-page-header min-w-0/)
  assert.match(source, /desktop-section-copy workspaces-page-copy/)
  assert.match(source, /\.workspaces-page-header\s*\{[\s\S]*align-items:\s*flex-end;/)
  assert.match(source, /\.workspaces-page-copy\s*\{[\s\S]*padding-bottom:\s*1px;/)
  assert.match(source, /@media \(max-width: 720px\)\s*\{[\s\S]*\.workspaces-page-header\s*\{[\s\S]*flex-direction:\s*column;/)
})

test('remote workspaces header only shows workspace count stat', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspacesView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /class="workspaces-header-controls shrink-0"/)
  assert.match(source, /class="workspaces-search-input"/)
  assert.match(source, /density-stat-label">Workspaces</)
  assert.match(source, /density-stat-value">\{\{ remoteWorkspaceOverallTotal \}\}</)
  assert.doesNotMatch(source, /workspaces-toolbar-copy/)
  assert.doesNotMatch(source, /density-stat-label">Entries</)
  assert.doesNotMatch(source, /density-stat-label">Requests</)
  assert.doesNotMatch(source, /density-stat-label">Instances</)
})

test('remote workspaces view uses backend pagination and search controls', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspacesView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /\bNInput\b/)
  assert.match(source, /\bNPagination\b/)
  assert.match(source, /v-model:value="remoteWorkspaceSearch"/)
  assert.match(source, /placeholder="搜索名称、实例 ID、服务地址、模型"/)
  assert.match(source, /desktopApi\.cloud\.listRemoteWorkspacesPage\(/)
  assert.match(source, /REMOTE_WORKSPACE_PAGE_SIZE = 10/)
  assert.match(source, /@update:page="handleRemoteWorkspacePageChange"/)
})

test('remote workspaces bridge exposes paginated page loading', async () => {
  const typesSource = await fs.readFile(
    new URL('../src/desktop/types.ts', import.meta.url),
    'utf8',
  )
  const apiSource = await fs.readFile(
    new URL('../src/desktop/api/desktop.ts', import.meta.url),
    'utf8',
  )
  const preloadSource = await fs.readFile(
    new URL('../electron/preload.mjs', import.meta.url),
    'utf8',
  )
  const mainSource = await fs.readFile(
    new URL('../electron/main.mjs', import.meta.url),
    'utf8',
  )
  const cloudSource = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(typesSource, /export interface DesktopRemoteWorkspacePage/)
  assert.match(typesSource, /listRemoteWorkspacesPage\(params\?:/)
  assert.match(apiSource, /listRemoteWorkspacesPage: \(params\?:/)
  assert.match(preloadSource, /listRemoteWorkspacesPage: \(params = \{\}\) => ipcRenderer\.invoke\('desktop:cloud:list-workspaces-page', params\)/)
  assert.match(mainSource, /ipcMain\.handle\('desktop:cloud:list-workspaces-page', \(_event, params\) => listRemoteWorkspacesPage\(params\)\)/)
  assert.match(cloudSource, /export async function listRemoteWorkspacesPage\(params = \{\}\)/)
  assert.match(cloudSource, /unwrapRemoteCollectionTotal/)
})
