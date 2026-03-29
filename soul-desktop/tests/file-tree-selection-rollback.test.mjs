import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('file tree components expose silent selection sync for rollback', async () => {
  const remoteTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )
  const localTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(remoteTreeSource, /async function syncSelection\(targetPath: string \| null, emitSelection = false\)/)
  assert.match(remoteTreeSource, /await syncSelection\(targetPath, emitSelection\)/)
  assert.match(remoteTreeSource, /if \(!emitSelection\) \{\s*return\s*\}/)
  assert.match(remoteTreeSource, /defineExpose\(\{\s*refresh: loadRoot,\s*focusTree,\s*syncSelection,/)

  assert.match(localTreeSource, /async function syncSelection\(targetPath: string \| null, emitSelection = false\)/)
  assert.match(localTreeSource, /await syncSelection\(targetPath, emitSelection\)/)
  assert.match(localTreeSource, /if \(!emitSelection\) \{\s*return\s*\}/)
  assert.match(localTreeSource, /defineExpose\(\{\s*refresh: loadRoot,\s*focusTree,\s*syncSelection,/)

  assert.match(localTreeSource, /function getFirstChildFileNode\(node: FileTreeNode\)/)
  assert.match(localTreeSource, /await selectNode\(node\)/)
  assert.match(localTreeSource, /if \(firstFileNode\) \{\s*emit\('selected', buildEntryFromNode\(firstFileNode\)\)/)

  assert.match(remoteTreeSource, /function getFirstChildFileNode\(node: FileTreeNode\)/)
  assert.match(remoteTreeSource, /if \(firstFileNode\) \{\s*emit\('selected', buildEntryFromNode\(firstFileNode\)\)/)
})

test('workspace views still roll file tree selection back when silent save blocks remote move actions', async () => {
  const filesViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(filesViewSource, /const previousSelectionPath = context\.selectedEntry\.value\?\.relativePath \|\| null/)
  assert.match(filesViewSource, /async function handleRemoteTreeMove\(/)
  assert.match(filesViewSource, /if \(saved === false\) \{\s*await fileTreeRef\.value\?\.syncSelection\?\.\(previousSelectionPath\)\s*respond\(\{ ok: false, message: '当前文件未保存，已取消移动' \}\)\s*return\s*\}/)
  assert.match(workbenchSource, /const previousSelectionPath = context\.selectedEntry\.value\?\.relativePath \|\| null/)
  assert.match(workbenchSource, /async function handleRemoteTreeMove\(/)
  assert.match(workbenchSource, /if \(saved === false\) \{\s*await fileTreeRef\.value\?\.syncSelection\?\.\(previousSelectionPath\)\s*respond\(\{ ok: false, message: '当前文件未保存，已取消移动' \}\)\s*return\s*\}/)
})
