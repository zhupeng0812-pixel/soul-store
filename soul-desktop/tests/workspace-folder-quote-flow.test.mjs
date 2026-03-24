import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('workspace views pass directory references through quote request creation', async () => {
  const workbenchSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )
  const filesSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )

  assert.match(workbenchSource, /entry\.isDir \? 'directory' : entry\.previewKind \|\| inferPreviewKind\(entry\.name\)/)
  assert.match(filesSource, /entry\.isDir \? 'directory' : entry\.previewKind \|\| guessPreviewKindFromPath\(entry\.name\)/)
  assert.doesNotMatch(workbenchSource, /if \(!workspace\.value \|\| entry\.isDir\) return/)
  assert.doesNotMatch(filesSource, /if \(!workspace\.value \|\| entry\.isDir\) return/)
})

test('file tree quote actions allow folders to emit references', async () => {
  const remoteTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )
  const localTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileTree.vue', import.meta.url),
    'utf8',
  )

  assert.doesNotMatch(remoteTreeSource, /if \(!node \|\| node\.isDir\) return/)
  assert.doesNotMatch(localTreeSource, /if \(!node \|\| node\.isDir\) return/)
  assert.match(remoteTreeSource, /case 'quote':\s*return !contextMenuNode\.value/)
  assert.match(remoteTreeSource, /引用文件夹到对话/)
  assert.match(localTreeSource, /引用文件夹到对话/)
})
