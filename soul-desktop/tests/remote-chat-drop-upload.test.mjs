import test from 'node:test'
import assert from 'node:assert/strict'
import {
  extractDroppedFilesFromTransfer,
  extractDroppedLocalPathsFromTransfer,
} from '../src/desktop/utils/remote-chat-drop-upload.mjs'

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

test('extractDroppedLocalPaths resolves dropped files through desktop bridge when File.path is unavailable', async () => {
  const previousWindow = globalThis.window
  globalThis.window = {
    desktop: {
      app: {
        getPathForFile(file) {
          assert.equal(file?.name, 'notes.md')
          return '/Users/new/Desktop/notes.md'
        },
      },
    },
  }

  try {
    const paths = await extractDroppedLocalPathsFromTransfer({
      items: [{
        kind: 'file',
        webkitGetAsEntry() {
          return { isDirectory: false, name: 'notes.md' }
        },
        getAsFile() {
          return { name: 'notes.md' }
        },
      }],
      files: [{ name: 'notes.md' }],
    })

    assert.deepEqual(paths, ['/Users/new/Desktop/notes.md'])
  } finally {
    globalThis.window = previousWindow
  }
})

test('extractDroppedFiles returns dropped file objects when local paths are unavailable', async () => {
  const droppedFile = {
    name: 'notes.md',
    size: 12,
    lastModified: 123,
    arrayBuffer: async () => new Uint8Array([1, 2, 3]).buffer,
  }
  const files = await extractDroppedFilesFromTransfer({
    items: [{
      kind: 'file',
      webkitGetAsEntry() {
        return { isDirectory: false, name: 'notes.md' }
      },
      getAsFile() {
        return droppedFile
      },
    }],
    files: [droppedFile],
  })

  assert.deepEqual(files, [droppedFile])
})

test('extractDroppedLocalPaths still falls back to the dropped file list when entries are unavailable', async () => {
  const paths = await extractDroppedLocalPathsFromTransfer({
    items: [],
    files: [{ name: 'report.pdf', path: 'D:\\\\work\\\\report.pdf' }],
  })

  assert.deepEqual(paths, ['D:\\\\work\\\\report.pdf'])
})
