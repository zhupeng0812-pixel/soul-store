import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote workspace tree switches selection optimistically before async navigation settles', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const optimisticWorkspaceId = ref<string \| null>\(null\)/)
  assert.match(source, /const optimisticSessionId = ref<string \| null \| undefined>\(undefined\)/)
  assert.match(source, /function applyOptimisticSelection\(workspaceId: string, sessionId: string \| null = null\)/)
  assert.match(source, /void router\.push\(buildWorkspaceSwitchRouteTarget\(route, workspace\)\)\.catch\(\(\) => \{\s*clearOptimisticSelection\(\)/)
  assert.match(source, /void desktopApi\.workspaceView\.updateState\(workspaceId, \{/)
  assert.match(source, /if \(workspaceId === props\.currentWorkspaceId\) \{\s*window\.setTimeout\(dispatchSessionRequest, 0\)/)
  assert.match(source, /isWorkspaceActive\(workspace\.workspaceId\)/)
  assert.match(source, /isSessionActive\(session\.localSessionId\)/)
})

test('remote assistant prefers cache hydration before clearing workspace sessions and messages', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /function clearRemoteWorkspaceHydratedState\(\)/)
  assert.match(source, /if \(hydrateFromWorkspaceCache\(\)\) \{[\s\S]*?void refresh\(\)\.catch\(\(\) => \{\}\)[\s\S]*?return[\s\S]*?hydrateFromLocalCache\(\)/)
  assert.match(source, /hydrateFromLocalCache\(\)\s*\.then\(\(hydrated\) => \{\s*if \(!hydrated\) \{\s*clearRemoteWorkspaceHydratedState\(\)/)
  assert.match(
    source,
    /watch\(\s*\(\) => props\.workspace\.workspaceId,[\s\S]*?if \(hydrateFromWorkspaceCache\(\)\) \{[\s\S]*?return[\s\S]*?hydrateFromLocalCache\(\)[\s\S]*?clearRemoteWorkspaceHydratedState\(\)[\s\S]*?\}\s*\)\s*\.finally\(\(\) => \{/,
  )
})
