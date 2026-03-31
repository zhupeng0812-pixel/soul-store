import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote workbench listens for remote assistant file refresh events', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(
    source,
    /<DesktopRemoteAssistantPanel[\s\S]*@files-changed="refreshRemoteFiles"/,
  )
})

test('remote assistant emits files-changed after successful workspace mutation tool events', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const REMOTE_WORKSPACE_MUTATION_TOOL_NAMES = new Set\(/)
  assert.match(
    source,
    /function shouldRefreshRemoteWorkspaceFilesFromToolPayload\(payload: Record<string, unknown>\) \{[\s\S]*phase !== 'result'[\s\S]*payload\.isError[\s\S]*REMOTE_WORKSPACE_MUTATION_TOOL_NAMES/,
  )
  assert.match(
    source,
    /function scheduleRemoteWorkspaceFilesChanged\(\) \{[\s\S]*emit\('files-changed'\)/,
  )
  assert.match(
    source,
    /if \(event\.type === 'tool' && shouldRefreshRemoteWorkspaceFilesFromToolPayload\(event\.payload\)\) \{[\s\S]*scheduleRemoteWorkspaceFilesChanged\(\)/,
  )
})
