import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop bridge exposes structured remote file write options and results', async () => {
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

  assert.match(typesSource, /versionToken\?: string \| null/)
  assert.match(typesSource, /updatedAt\?: string \| null/)
  assert.match(typesSource, /export interface DesktopRemoteFileWriteOptions/)
  assert.match(typesSource, /baseVersionToken\?: string \| null/)
  assert.match(typesSource, /captureConflict\?: boolean/)
  assert.match(typesSource, /export interface DesktopRemoteFileWriteConflict/)
  assert.match(typesSource, /conflict: true/)
  assert.match(typesSource, /writeFile\(\s*instanceId: string,\s*relativePath: string,\s*content: string,\s*options\?: DesktopRemoteFileWriteOptions,\s*\): Promise<DesktopRemoteFileWriteResult>/s)

  assert.match(apiSource, /writeFile: \(\s*instanceId: string,\s*relativePath: string,\s*content: string,\s*options\?: \{ baseVersionToken\?: string \| null; force\?: boolean; captureConflict\?: boolean \},/s)
  assert.match(apiSource, /options \? toPlainJson\(options\) : undefined/)
  assert.match(preloadSource, /writeFile: \(instanceId, relativePath, content, options\) =>\s*ipcRenderer\.invoke\('desktop:cloud:write-file', instanceId, relativePath, content, options\)/s)
  assert.match(mainSource, /ipcMain\.handle\('desktop:cloud:write-file', \(_event, instanceId, relativePath, content, options\) =>\s*writeRemoteFile\(instanceId, relativePath, content, options\),/s)
})

test('cloud manager requests text metadata and returns structured conflict results', async () => {
  const source = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(source, /\?include_meta=true/)
  assert.match(source, /function mapRemoteFileConflictResult\(detail\)/)
  assert.match(source, /errorCode !== 'remote_file_conflict'/)
  assert.match(source, /base_version_token: normalizeRemoteFileVersionToken\(options\?\.baseVersionToken\)/)
  assert.match(source, /force: Boolean\(options\?\.force\)/)
  assert.match(source, /if \(conflictResult && options\?\.captureConflict\)/)
  assert.match(source, /return writeRemoteFileImpl\(instanceId, relativePath, content, options\)/)
  assert.match(source, /return readRemoteFileImpl\(instanceId, relativePath\)/)
})

test('remote preview pane saves text files with version tokens and blocks on conflict', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const saveConflict = ref<DesktopRemoteFileWriteConflict \| null>\(null\)/)
  assert.match(source, /baseVersionToken:\s*saveConflict\.value\?\.currentVersionToken\s*\?\?\s*current\.value\?\.versionToken\s*\?\?\s*null/s)
  assert.match(source, /captureConflict: true/)
  assert.match(source, /if \(!result\.ok\) \{/)
  assert.match(source, /saveConflict\.value = result/)
  assert.match(source, /已阻止自动保存/)
  assert.match(source, /versionToken: result\.versionToken \?\? current\.value\.versionToken \?\? null/)
  assert.match(source, /getConflictState: \(\) => saveConflict\.value/)
})

test('remote preview pane exposes conflict actions for reload, force save, and save copy', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /async function reloadRemoteVersion\(\)/)
  assert.match(source, /async function forceSaveConflict\(\)/)
  assert.match(source, /const saved = await saveFile\(\{ force: true \}\)/)
  assert.match(source, /function openSaveCopyModal\(\)/)
  assert.match(source, /async function saveConflictCopy\(\)/)
  assert.match(source, /baseVersionToken: null/)
  assert.match(source, /另存冲突副本/)
  assert.match(source, /重新加载远端/)
  assert.match(source, /覆盖保存/)
  assert.match(source, /另存副本/)
  assert.match(source, /buildConflictCopyPath\(/)
})
