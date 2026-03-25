import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('workspace mode sidebar policy opens chat sidebar in chat mode, collapses both in split mode, and opens file sidebar in file mode', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /function applyWorkbenchModeSidebarPolicy\(mode: DesktopWorkbenchMode \| null, options: \{ persist\?: boolean \} = \{\}\)/)
  assert.match(source, /if \(mode !== 'chat' && mode !== 'split' && mode !== 'file'\) return/)
  assert.match(source, /const shouldCollapseWorkspaceSidebar = mode !== 'chat'/)
  assert.match(source, /if \(layoutChrome\.sidebarCollapsed\.value !== shouldCollapseWorkspaceSidebar\) \{\s*layoutChrome\.sidebarCollapsed\.value = shouldCollapseWorkspaceSidebar\s*\}/)
  assert.match(source, /if \(workspaceState\.value\?\.workspaceSidebarCollapsed !== shouldCollapseWorkspaceSidebar\) \{\s*patch\.workspaceSidebarCollapsed = shouldCollapseWorkspaceSidebar\s*\}/)
  assert.match(source, /if \(mode === 'split' && workspaceState\.value\?\.fileSidebarCollapsed !== true\) \{\s*patch\.fileSidebarCollapsed = true\s*\}/)
  assert.match(source, /if \(mode === 'file' && workspaceState\.value\?\.fileSidebarCollapsed !== false\) \{\s*patch\.fileSidebarCollapsed = false\s*\}/)
  assert.match(source, /if \(!previousWorkspaceId && explicitWorkbenchMode\) \{\s*applyWorkbenchModeSidebarPolicy\(explicitWorkbenchMode\)\s*\}/)
  assert.match(source, /watch\(\s*\(\) => resolveExplicitWorkbenchModeFromRoute\(\),[\s\S]*?applyWorkbenchModeSidebarPolicy\(mode\)/)
})

test('workspace files view syncs remote file sidebar collapse through workspace state', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /watch\(\s*\(\) => context\.workspaceState\.value\?\.fileSidebarCollapsed,[\s\S]*?remoteFileTreeCollapsed\.value = collapsed/)
  assert.match(source, /watch\(remoteFileTreeCollapsed, \(collapsed\) => \{[\s\S]*?context\.persistWorkspaceState\(\{ fileSidebarCollapsed: collapsed \}\)/)
})
