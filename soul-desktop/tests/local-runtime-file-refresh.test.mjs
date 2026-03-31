import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('local runtime workspace writes broadcast a file event to the renderer bridge', async () => {
  const stateSource = await fs.readFile(
    new URL('../electron/state.mjs', import.meta.url),
    'utf8',
  )
  const mainSource = await fs.readFile(
    new URL('../electron/main.mjs', import.meta.url),
    'utf8',
  )
  const preloadSource = await fs.readFile(
    new URL('../electron/preload.mjs', import.meta.url),
    'utf8',
  )
  const apiSource = await fs.readFile(
    new URL('../src/desktop/api/desktop.ts', import.meta.url),
    'utf8',
  )
  const typesSource = await fs.readFile(
    new URL('../src/desktop/types.ts', import.meta.url),
    'utf8',
  )

  assert.match(stateSource, /let workspaceFileEventBroadcaster = \(\) => \{\}/)
  assert.match(stateSource, /export function setWorkspaceFileEventBroadcaster\(fn\) \{\s*workspaceFileEventBroadcaster = fn\s*\}/)
  assert.match(stateSource, /function emitWorkspaceFileEvent\(event\) \{\s*workspaceFileEventBroadcaster\(event\)\s*\}/)
  assert.match(
    stateSource,
    /export async function writeWorkspaceFile\(workspaceId, relativePath, content, options = \{\}\) \{[\s\S]*emitWorkspaceFileEvent\(\{\s*workspaceId,\s*type: 'changed',[\s\S]*action: 'write',[\s\S]*relativePath,\s*origin: options\.origin \|\| 'system',[\s\S]*\}\)/,
  )

  assert.match(mainSource, /setWorkspaceFileEventBroadcaster,\s*[\s\S]*from '\.\/state\.mjs'/)
  assert.match(
    mainSource,
    /ipcMain\.handle\('desktop:files:write', \(_event, workspaceId, relativePath, content\) =>[\s\S]*writeWorkspaceFile\(workspaceId, relativePath, content, \{ origin: 'user' \}\)/,
  )
  assert.match(
    mainSource,
    /setWorkspaceFileEventBroadcaster\(\(event\) => \{\s*mainWindow\?\.webContents\.send\('desktop:files:event', event\)\s*\}\)/,
  )

  assert.match(
    preloadSource,
    /onEvent: \(listener\) => \{\s*const wrapped = \(_event, payload\) => listener\(payload\)\s*ipcRenderer\.on\('desktop:files:event', wrapped\)\s*return \(\) => ipcRenderer\.removeListener\('desktop:files:event', wrapped\)\s*\}/,
  )
  assert.match(
    apiSource,
    /onEvent: \(listener: Parameters<DesktopBridge\['files'\]\['onEvent'\]>\[0\]\) =>\s*bridge\(\)\.files\.onEvent\(listener\)/,
  )
  assert.match(typesSource, /export interface DesktopWorkspaceFileEvent \{/)
  assert.match(typesSource, /origin: 'user' \| 'runtime' \| 'system'/)
  assert.match(typesSource, /onEvent\(listener: \(event: DesktopWorkspaceFileEvent\) => void\): \(\) => void/)
})

test('workspace workbench silently refreshes visible local files when runtime writes arrive', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(
    source,
    /function handleLocalFileEvent\(event: Parameters<Parameters<typeof desktopApi\.files\.onEvent>\[0\]>\[0\]\) \{[\s\S]*if \(context\.isRemoteWorkspace\.value\) return[\s\S]*if \(event\.workspaceId !== workspace\.value\?\.workspaceId\) return[\s\S]*if \(event\.payload\.origin !== 'runtime'\) return[\s\S]*refreshWorkspaceFilesArea\(\)\.catch\(\(\) => \{\}\)/,
  )
  assert.match(source, /let unsubscribeLocalFiles: \(\(\) => void\) \| null = null/)
  assert.match(source, /unsubscribeLocalFiles = desktopApi\.files\.onEvent\(handleLocalFileEvent\)/)
  assert.match(source, /unsubscribeLocalFiles\?\.\(\)/)
})
