import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

import { createDesktopFileNavigationController } from '../src/desktop/workspace/file-navigation.mjs'

function createDeferred() {
  let resolve
  let reject
  const promise = new Promise((nextResolve, nextReject) => {
    resolve = nextResolve
    reject = nextReject
  })
  return { promise, resolve, reject }
}

test('controller switches selection immediately without waiting for outgoing background save', async () => {
  const updates = []
  let saved = 0
  const saveDeferred = createDeferred()
  const controller = createDesktopFileNavigationController({
    isRemote: false,
    notifySaveFailure: () => {},
    getWorkspaceState: () => ({ openTabs: ['src/old.ts'], activeTab: 'src/old.ts' }),
    persistWorkspaceState: (patch) => updates.push(patch),
    updateSelectedEntry: (entry) => updates.push({ selectedEntry: entry?.relativePath || null }),
  })

  controller.registerPreviewSource(() => ({
    relativePath: 'src/old.ts',
    dirty: true,
    saveInBackground: async () => {
      saved += 1
      await saveDeferred.promise
    },
  }))

  let settled = false
  const openPromise = controller.openEntry({
    key: 'src/new.ts',
    name: 'new.ts',
    relativePath: 'src/new.ts',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'typescript',
  }).then(() => {
    settled = true
  })

  try {
    await Promise.resolve()

    assert.equal(controller.currentPath.value, 'src/new.ts')
    assert.equal(saved, 1)
    assert.equal(settled, true)
    assert.deepEqual(updates[0], {
      selectedFile: 'src/new.ts',
      activeTab: 'src/new.ts',
      openTabs: ['src/old.ts', 'src/new.ts'],
    })
  } finally {
    saveDeferred.resolve()
    await openPromise
  }
})

test('controller keeps the new file active when background save fails after the switch', async () => {
  const failures = []
  const saveDeferred = createDeferred()
  const controller = createDesktopFileNavigationController({
    isRemote: true,
    notifySaveFailure: (payload) => failures.push(payload),
    getWorkspaceState: () => ({ openTabs: ['notes/todo.md'], activeTab: 'notes/todo.md' }),
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
  })

  controller.registerPreviewSource(() => ({
    relativePath: 'notes/todo.md',
    dirty: true,
    draft: 'dirty draft',
    saveInBackground: async () => {
      await saveDeferred.promise
    },
  }))

  let settled = false
  const openPromise = controller.openEntry({
    key: 'notes/done.md',
    name: 'done.md',
    relativePath: 'notes/done.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  }).then(() => {
    settled = true
  })

  await Promise.resolve()
  assert.equal(settled, true)

  saveDeferred.reject(new Error('remote conflict'))
  await openPromise
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(controller.currentPath.value, 'notes/done.md')
  assert.equal(controller.pendingSaveFailures.value['notes/todo.md']?.message, 'remote conflict')
  assert.equal(failures.length, 1)
})

test('DesktopWorkspaceView syncs restored entry into file navigation controller', async () => {
  const source = await readFile(
    new URL('../src/desktop/views/DesktopWorkspaceView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const restorableEntry = buildRestorableEntry\(restorableFilePath\)/)
  assert.match(source, /fileNavigation\.syncCurrentEntry\(restorableEntry\)/)
})
