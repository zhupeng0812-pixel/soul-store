import test from 'node:test'
import assert from 'node:assert/strict'
import { extractDroppedLocalPathsFromTransfer } from '../src/desktop/utils/remote-chat-drop-upload.mjs'

test('extractDroppedLocalPaths keeps Electron file drops whose path is only exposed via item.getAsFile()', async () => {
  const paths = await extractDroppedLocalPathsFromTransfer({
    items: [{
      kind: 'file',
      webkitGetAsEntry() {
        return { isDirectory: false, name: 'notes.md' }
      },
      getAsFile() {
        return { name: 'notes.md', path: 'C:\\\\Users\\\\zhuyu\\\\Desktop\\\\notes.md' }
      },
    }],
    files: [{ name: 'notes.md' }],
  })

  assert.deepEqual(paths, ['C:\\\\Users\\\\zhuyu\\\\Desktop\\\\notes.md'])
})

test('extractDroppedLocalPaths still falls back to the dropped file list when entries are unavailable', async () => {
  const paths = await extractDroppedLocalPathsFromTransfer({
    items: [],
    files: [{ name: 'report.pdf', path: 'D:\\\\work\\\\report.pdf' }],
  })

  assert.deepEqual(paths, ['D:\\\\work\\\\report.pdf'])
})
