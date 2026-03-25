import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote file tree restores local directory cache before remote fetch', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )
  const filesView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )
  const instanceWatcher = source.match(
    /watch\(\s*\(\) => props\.instanceId,[\s\S]*?\{ immediate: true \},\s*\)/,
  )?.[0]

  assert.match(source, /workspaceId: string/)
  assert.match(source, /function buildVisibleTreeFromLocalCache\(entries: DesktopFileEntry\[\]\)/)
  assert.match(source, /desktopApi\.cache\s*\.getRemoteDirectoryCatalog\(props\.workspaceId, props\.instanceId, ''\)/)
  assert.match(source, /const cached = await desktopApi\.cache\s*\.getRemoteDirectoryCatalog\(props\.workspaceId, props\.instanceId, node\.relativePath\)/)
  assert.match(source, /hydratedFromLocal = true/)
  assert.match(source, /if \(!hydratedFromLocal\) \{\s*loading\.value = true/s)
  assert.ok(instanceWatcher, 'expected instanceId watcher to exist')
  assert.doesNotMatch(instanceWatcher, /treeData\.value = \[\]/)
  assert.match(source, /if \(!hydratedFromLocal \|\| nextFingerprint !== currentRootFingerprint\) \{/)
  assert.match(source, /if \(!hydratedFromLocal && !alreadyLoaded\) \{\s*throw error/)
  assert.match(filesView, /:workspace-id="workspace\.workspaceId"/)
  assert.match(workbenchView, /:workspace-id="workspace\.workspaceId"/)
})
