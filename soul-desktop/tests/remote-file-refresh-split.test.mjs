import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote preview refresh button only targets current file refresh', async () => {
  const preview = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(preview, /onRefreshCurrentFile\?: \(\) => void \| Promise<void>/)
  assert.match(preview, /aria-label="刷新当前文件"/)
  assert.match(preview, /@click="onRefreshCurrentFile\?\.\(\)"/)
  assert.match(preview, /刷新当前文件/)
})

test('workspace file views split tree refresh and current file refresh', async () => {
  const filesView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  for (const source of [filesView, workbenchView]) {
    assert.match(source, /async function refreshRemoteFileTreeOnly\(\)/)
    assert.match(source, /await fileTreeRef\.value\?\.refresh\(\)/)
    assert.match(source, /async function refreshCurrentRemoteFileOnly\(\)/)
    assert.match(source, /await previewPaneRef\.value\?\.refresh\(\)/)
    assert.match(source, /async function refreshWorkspaceFilesArea\(\) \{\s*await Promise\.allSettled\(\[\s*refreshRemoteFileTreeOnly\(\),\s*refreshCurrentRemoteFileOnly\(\),/s)
    assert.match(source, /:on-refresh-current-file="refreshCurrentRemoteFileOnly"/)
  }
})

test('remote file tree header exposes a dedicated tree refresh trigger', async () => {
  const tree = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(tree, /aria-label="刷新文件树"/)
  assert.match(tree, /@click="void loadRoot\(\)"/)
  assert.match(tree, /刷新文件树/)
})
