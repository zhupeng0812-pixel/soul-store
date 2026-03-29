import test from 'node:test'
import assert from 'node:assert/strict'

import { createDesktopFileNavigationController } from '../src/desktop/workspace/file-navigation.mjs'

test('controller switches selection immediately and saves outgoing dirty snapshot in background', async () => {
  const updates = []
  let saved = 0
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
    },
  }))

  await controller.openEntry({
    key: 'src/new.ts',
    name: 'new.ts',
    relativePath: 'src/new.ts',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'typescript',
  })

  assert.equal(controller.currentPath.value, 'src/new.ts')
  assert.equal(saved, 1)
  assert.deepEqual(updates[0], {
    selectedFile: 'src/new.ts',
    activeTab: 'src/new.ts',
    openTabs: ['src/old.ts', 'src/new.ts'],
  })
})

test('controller keeps the new file active when background save fails', async () => {
  const failures = []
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
      throw new Error('remote conflict')
    },
  }))

  await controller.openEntry({
    key: 'notes/done.md',
    name: 'done.md',
    relativePath: 'notes/done.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  })

  assert.equal(controller.currentPath.value, 'notes/done.md')
  assert.equal(controller.pendingSaveFailures.value['notes/todo.md']?.message, 'remote conflict')
  assert.equal(failures.length, 1)
})
