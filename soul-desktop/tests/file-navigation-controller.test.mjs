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

test('controller keeps directory selection out of activeTab and openTabs', async () => {
  const updates = []
  const controller = createDesktopFileNavigationController({
    notifySaveFailure: () => {},
    getWorkspaceState: () => ({
      selectedFile: 'src/old.ts',
      openTabs: ['src/old.ts'],
      activeTab: 'src/old.ts',
    }),
    persistWorkspaceState: (patch) => updates.push({ persist: patch }),
    updateSelectedEntry: (entry) => updates.push({ selectedEntry: entry?.relativePath || null, isDir: entry?.isDir || false }),
  })

  const directoryEntry = {
    key: 'src/components',
    name: 'components',
    relativePath: 'src/components',
    isDir: true,
    size: 0,
    updatedAt: '',
    previewKind: 'directory',
  }

  await controller.openEntry(directoryEntry)

  assert.equal(controller.currentPath.value, 'src/components')
  assert.deepEqual(updates[0], {
    persist: {
      activeTab: 'src/old.ts',
      openTabs: ['src/old.ts'],
    },
  })
  assert.deepEqual(updates[1], {
    selectedEntry: 'src/components',
    isDir: true,
  })
})

test('controller reset clears transient workspace state and restores a new entry', async () => {
  let previewFactoryCalls = 0
  let backgroundSaveCalls = 0
  const failures = []
  const controller = createDesktopFileNavigationController({
    notifySaveFailure: (payload) => failures.push(payload),
    getWorkspaceState: () => ({ openTabs: ['workspace-a/dirty.md'], activeTab: 'workspace-a/dirty.md' }),
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
  })

  controller.registerPreviewSource(() => {
    previewFactoryCalls += 1
    return {
      relativePath: 'workspace-a/dirty.md',
      dirty: true,
      draft: 'draft from workspace a',
      saveInBackground: async () => {
        backgroundSaveCalls += 1
        throw new Error('workspace a failed save')
      },
    }
  })

  await controller.openEntry({
    key: 'workspace-a/next.md',
    name: 'next.md',
    relativePath: 'workspace-a/next.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  })
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(previewFactoryCalls, 1)
  assert.equal(backgroundSaveCalls, 1)
  assert.equal(controller.pendingSaveFailures.value['workspace-a/dirty.md']?.message, 'workspace a failed save')
  assert.equal(failures.length, 1)

  controller.reset({
    key: 'workspace-b/restored.md',
    name: 'restored.md',
    relativePath: 'workspace-b/restored.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  })

  assert.deepEqual(controller.pendingSaveFailures.value, {})
  assert.equal(controller.currentPath.value, 'workspace-b/restored.md')

  await controller.openEntry({
    key: 'workspace-b/final.md',
    name: 'final.md',
    relativePath: 'workspace-b/final.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  })
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(controller.currentPath.value, 'workspace-b/final.md')
  assert.equal(previewFactoryCalls, 1)
  assert.equal(backgroundSaveCalls, 1)
  assert.equal(failures.length, 1)
})

test('controller reset ignores stale background save failures from a previous workspace generation', async () => {
  const saveDeferred = createDeferred()
  const failures = []
  const controller = createDesktopFileNavigationController({
    notifySaveFailure: (payload) => failures.push(payload),
    getWorkspaceState: () => ({ openTabs: ['workspace-a/dirty.md'], activeTab: 'workspace-a/dirty.md' }),
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
  })

  controller.registerPreviewSource(() => ({
    relativePath: 'workspace-a/dirty.md',
    dirty: true,
    draft: 'draft from workspace a',
    saveInBackground: async () => {
      await saveDeferred.promise
    },
  }))

  await controller.openEntry({
    key: 'workspace-a/next.md',
    name: 'next.md',
    relativePath: 'workspace-a/next.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  })

  controller.reset({
    key: 'workspace-b/restored.md',
    name: 'restored.md',
    relativePath: 'workspace-b/restored.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  })

  saveDeferred.reject(new Error('stale workspace failure'))
  await new Promise((resolve) => setImmediate(resolve))

  assert.deepEqual(controller.pendingSaveFailures.value, {})
  assert.equal(controller.currentPath.value, 'workspace-b/restored.md')
  assert.equal(failures.length, 0)
})

test('controller exposes pending save failure lookup and clearing helpers', async () => {
  const controller = createDesktopFileNavigationController({
    notifySaveFailure: () => {},
    getWorkspaceState: () => ({ openTabs: ['workspace-a/dirty.md'], activeTab: 'workspace-a/dirty.md' }),
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
  })

  controller.registerPreviewSource(() => ({
    relativePath: 'workspace-a/dirty.md',
    dirty: true,
    draft: 'draft from failed background save',
    saveInBackground: async () => {
      throw new Error('failed to save in background')
    },
  }))

  await controller.openEntry({
    key: 'workspace-a/next.md',
    name: 'next.md',
    relativePath: 'workspace-a/next.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  })
  await new Promise((resolve) => setImmediate(resolve))

  assert.deepEqual(controller.getPendingSaveFailure('workspace-a/dirty.md'), {
    message: 'failed to save in background',
    draftSnapshot: 'draft from failed background save',
  })

  controller.clearPendingSaveFailure('workspace-a/dirty.md')

  assert.equal(controller.getPendingSaveFailure('workspace-a/dirty.md'), null)
  assert.deepEqual(controller.pendingSaveFailures.value, {})
})

test('controller ignores late failure for a path after a newer clear advances the revision', async () => {
  const saveDeferred = createDeferred()
  const failures = []
  const controller = createDesktopFileNavigationController({
    notifySaveFailure: (payload) => failures.push(payload),
    getWorkspaceState: () => ({ openTabs: ['workspace-a/dirty.md'], activeTab: 'workspace-a/dirty.md' }),
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
  })

  controller.registerPreviewSource(() => ({
    relativePath: 'workspace-a/dirty.md',
    dirty: true,
    draft: 'stale draft',
    saveInBackground: async () => {
      await saveDeferred.promise
    },
  }))

  await controller.openEntry({
    key: 'workspace-a/next.md',
    name: 'next.md',
    relativePath: 'workspace-a/next.md',
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: 'markdown',
  })

  controller.clearPendingSaveFailure('workspace-a/dirty.md')
  saveDeferred.reject(new Error('late failure should be ignored'))
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(controller.getPendingSaveFailure('workspace-a/dirty.md'), null)
  assert.deepEqual(controller.pendingSaveFailures.value, {})
  assert.equal(failures.length, 0)
})

test('DesktopWorkspaceView resets file navigation controller when restoring a workspace entry', async () => {
  const source = await readFile(
    new URL('../src/desktop/views/DesktopWorkspaceView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /resolveInitialWorkspaceFilePath/)
  assert.match(source, /const restorableFilePath =[\s\S]*resolveInitialWorkspaceFilePath\(\{/)
  assert.match(source, /const restorableEntry = buildRestorableEntry\(restorableFilePath\)/)
  assert.match(source, /fileNavigation\.reset\(restorableEntry\)/)
  assert.match(source, /function mapEntriesToBreadcrumbOptions\(entries: DesktopFileEntry\[\]\)/)
  assert.match(source, /desktopApi\.files\.list\(workspace\.value\.workspaceId, normalizedRootPath\)/)
  assert.match(source, /desktopApi\.cache\s*\.getRemoteDirectoryCatalog\(workspaceIdValue, remoteInstanceId, normalizedRootPath\)/)
  assert.match(source, /desktopApi\.cloud\.listFiles\(remoteInstanceId, normalizedRootPath\)/)
  assert.match(source, /filterDefaultWorkspaceEntries\(/)
  assert.match(source, /listDirectory: async \(rootPath: string\) => \{/)
  assert.match(source, /getCachedDirectory: async \(rootPath: string\) => \{/)
})

test('DesktopWorkspaceView hydrates remote workspace visibility before first fallback file selection', async () => {
  const source = await readFile(
    new URL('../src/desktop/views/DesktopWorkspaceView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /shouldHydrateRemoteWorkspaceBeforeInitialSelection/)
  assert.match(
    source,
    /if \(shouldHydrateRemoteWorkspaceBeforeInitialSelection\(nextWorkspace, nextWorkspaceState\)\) \{\s*await hydrateRemoteWorkspaceSummary\(nextWorkspace, requestToken\)/s,
  )
})
