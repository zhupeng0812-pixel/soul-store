import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote workspace tree restores local workspaces and sessions before remote revalidation', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /function buildTreeSessionsFromLocalSessions\(items: DesktopSession\[\]\)/)
  assert.match(source, /function syncCurrentWorkspaceSessionMirror\(workspaceId: string, sessions: TreeSessionEntry\[\]\)/)
  assert.match(source, /const localItems = await desktopApi\.workspaces\.list\(\)\.catch\(\(\) => \[\]\)/)
  assert.match(source, /hydratedFromLocal = true/)
  assert.match(source, /loading\.value = !hydratedFromLocal/)
  assert.match(source, /const localSessions = await desktopApi\.sessions\.list\(workspace\.workspaceId\)\.catch\(\(\) => \[\]\)/)
  assert.match(source, /const localEntries = buildTreeSessionsFromLocalSessions\(localSessions\)/)
  assert.match(source, /currentWorkspaceSessions\.value = cloneTreeSessions\(localEntries\)/)
  assert.match(source, /syncCurrentWorkspaceSessionMirror\(workspace\.workspaceId, localEntries\)/)
  assert.match(source, /const nextFingerprint = buildTreeSessionCatalogFingerprint\(nextSessions\)/)
  assert.match(source, /syncCurrentWorkspaceSessionMirror\(workspace\.workspaceId, nextSessions\)/)
  assert.match(source, /if \(nextFingerprint !== currentFingerprint\) \{\s*currentWorkspaceSessions\.value = cloneTreeSessions\(nextSessions\)/)
  assert.match(source, /return \(\s*collapsedWorkspaceSessionsById\.value\[workspace\.workspaceId\]\s*\|\|\s*cachedRemoteWorkspaceSessions\.get\(workspace\.workspaceId\)\s*\|\|\s*\[\]\s*\)/)
  assert.match(source, /void loadCurrentWorkspaceSessions\(\)\.then\(\(\) => \{\s*if \(currentWorkspace\.value\) \{\s*syncCurrentWorkspaceSessionMirror\(currentWorkspace\.value\.workspaceId, currentWorkspaceSessions\.value\)/)
})
