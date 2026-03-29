import test from 'node:test'
import assert from 'node:assert/strict'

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

test('loadDirectoryBranch hydrates from cache before revalidating the branch', async () => {
  const events = []
  const controller = createDesktopFileNavigationController({
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    listDirectory: async () => [
      {
        key: 'src/new.ts',
        name: 'new.ts',
        relativePath: 'src/new.ts',
        isDir: false,
        size: 0,
        updatedAt: '',
        previewKind: 'typescript',
      },
    ],
    getCachedDirectory: async () => ({
      items: [
        {
          key: 'src/old.ts',
          name: 'old.ts',
          relativePath: 'src/old.ts',
          isDir: false,
          size: 0,
          updatedAt: '',
          previewKind: 'typescript',
        },
      ],
      fingerprint: 'cached',
    }),
    onDirectoryState: (payload) => events.push(payload),
  })

  await controller.loadDirectoryBranch('src')

  assert.equal(controller.breadcrumbPopover.value.rootPath, 'src')
  assert.equal(controller.breadcrumbPopover.value.activePath, 'src')
  assert.equal(controller.getPopoverOptions('src')[0].relativePath, 'src/old.ts')
  await Promise.resolve()
  assert.equal(controller.getPopoverOptions('src')[0].relativePath, 'src/new.ts')
  assert.equal(events[0].status, 'cached')
  assert.equal(events.at(-1).status, 'fresh')
})

test('stale directory revalidation does not replace the currently opened branch', async () => {
  const srcDeferred = createDeferred()
  const docsDeferred = createDeferred()
  const controller = createDesktopFileNavigationController({
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    getCachedDirectory: async () => null,
    listDirectory: async (rootPath) => {
      if (rootPath === 'src') return srcDeferred.promise
      if (rootPath === 'docs') return docsDeferred.promise
      return []
    },
  })

  const srcOpenPromise = controller.loadDirectoryBranch('src')
  await Promise.resolve()
  const docsOpenPromise = controller.loadDirectoryBranch('docs')
  await Promise.resolve()

  srcDeferred.resolve([
    {
      key: 'src/late.ts',
      name: 'late.ts',
      relativePath: 'src/late.ts',
      isDir: false,
      size: 0,
      updatedAt: '',
      previewKind: 'typescript',
    },
  ])
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(controller.breadcrumbPopover.value.rootPath, 'docs')
  assert.equal(controller.breadcrumbPopover.value.activePath, 'docs')

  docsDeferred.resolve([
    {
      key: 'docs/fresh.md',
      name: 'fresh.md',
      relativePath: 'docs/fresh.md',
      isDir: false,
      size: 0,
      updatedAt: '',
      previewKind: 'markdown',
    },
  ])
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(controller.breadcrumbPopover.value.rootPath, 'docs')
  assert.equal(controller.breadcrumbPopover.value.activePath, 'docs')
  assert.equal(controller.breadcrumbPopover.value.status, 'fresh')
  assert.equal(controller.getPopoverOptions('src')[0].relativePath, 'src/late.ts')
  assert.equal(controller.getPopoverOptions('docs')[0].relativePath, 'docs/fresh.md')
  await Promise.all([srcOpenPromise, docsOpenPromise])
})

test('cached branch stays visible and flips to error when refresh fails', async () => {
  const events = []
  const controller = createDesktopFileNavigationController({
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    getCachedDirectory: async () => ({
      items: [],
      fingerprint: 'empty-cache',
    }),
    listDirectory: async () => {
      throw new Error('remote unavailable')
    },
    onDirectoryState: (payload) => events.push(payload),
  })

  await controller.loadDirectoryBranch('empty-dir')
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(controller.breadcrumbPopover.value.rootPath, 'empty-dir')
  assert.equal(controller.breadcrumbPopover.value.activePath, 'empty-dir')
  assert.equal(controller.breadcrumbPopover.value.status, 'error')
  assert.deepEqual(controller.getPopoverOptions('empty-dir'), [])
  assert.equal(events[0].status, 'cached')
  assert.equal(events[0].fingerprint, 'empty-cache')
  assert.equal(events.at(-1).status, 'error')
})

test('loadDirectoryBranch throws when no cache exists and remote refresh fails but still marks popover error', async () => {
  const controller = createDesktopFileNavigationController({
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    getCachedDirectory: async () => null,
    listDirectory: async () => {
      throw new Error('remote unavailable')
    },
  })

  await assert.rejects(
    () => controller.loadDirectoryBranch('src'),
    /remote unavailable/,
  )

  assert.equal(controller.breadcrumbPopover.value.rootPath, 'src')
  assert.equal(controller.breadcrumbPopover.value.activePath, 'src')
  assert.equal(controller.breadcrumbPopover.value.status, 'error')
  assert.deepEqual(controller.getPopoverOptions('src'), [])
})

test('openDirectoryPopover loads sibling entries so root-level files can switch within the hidden workspace root', async () => {
  const requestedPaths = []
  const controller = createDesktopFileNavigationController({
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    getCachedDirectory: async () => null,
    listDirectory: async (rootPath) => {
      requestedPaths.push(rootPath)
      return [
        {
          label: 'README.md',
          value: 'README.md',
          relativePath: 'README.md',
          kind: 'file',
          isLeaf: true,
        },
        {
          label: 'PROJECT_STRUCTURE.md',
          value: 'PROJECT_STRUCTURE.md',
          relativePath: 'PROJECT_STRUCTURE.md',
          kind: 'file',
          isLeaf: true,
        },
      ]
    },
  })

  await controller.openDirectoryPopover('README.md')

  assert.deepEqual(requestedPaths, [''])
  assert.equal(controller.breadcrumbPopover.value.anchorPath, 'README.md')
  assert.equal(controller.breadcrumbPopover.value.rootPath, '')
  assert.equal(controller.breadcrumbPopover.value.activePath, '')
  assert.equal(controller.getPopoverOptions('')[1].relativePath, 'PROJECT_STRUCTURE.md')
})

test('closeDirectoryPopover hides the breadcrumb directory popover', async () => {
  const controller = createDesktopFileNavigationController({
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    getCachedDirectory: async () => null,
    listDirectory: async () => [],
  })

  await controller.openDirectoryPopover('src')
  controller.closeDirectoryPopover()

  assert.equal(controller.breadcrumbPopover.value.visible, false)
  assert.equal(controller.breadcrumbPopover.value.rootPath, null)
  assert.equal(controller.breadcrumbPopover.value.activePath, null)
  assert.equal(controller.breadcrumbPopover.value.status, 'idle')
})

test('loadDirectoryBranch hydrates nested directory options from cache before refreshing', async () => {
  const events = []
  const controller = createDesktopFileNavigationController({
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    getCachedDirectory: async (rootPath) => {
      if (rootPath === 'src') {
        return {
          items: [
            {
              label: 'components',
              value: 'src/components',
              relativePath: 'src/components',
              kind: 'dir',
              isLeaf: false,
            },
          ],
          fingerprint: 'src-cache',
        }
      }
      if (rootPath === 'src/components') {
        return {
          items: [
            {
              label: 'Button.old.vue',
              value: 'src/components/Button.old.vue',
              relativePath: 'src/components/Button.old.vue',
              kind: 'file',
              isLeaf: true,
            },
          ],
          fingerprint: 'components-cache',
        }
      }
      return null
    },
    listDirectory: async (rootPath) => {
      if (rootPath === 'src') {
        return [
          {
            label: 'components',
            value: 'src/components',
            relativePath: 'src/components',
            kind: 'dir',
            isLeaf: false,
          },
        ]
      }
      if (rootPath === 'src/components') {
        return [
          {
            label: 'Button.vue',
            value: 'src/components/Button.vue',
            relativePath: 'src/components/Button.vue',
            kind: 'file',
            isLeaf: true,
          },
        ]
      }
      return []
    },
    onDirectoryState: (payload) => events.push(payload),
  })

  await controller.openDirectoryPopover('src')
  await controller.loadDirectoryBranch('src')
  await controller.loadDirectoryBranch('src/components')

  assert.equal(controller.getPopoverOptions('src/components')[0].relativePath, 'src/components/Button.old.vue')
  await Promise.resolve()
  assert.equal(controller.getPopoverOptions('src/components')[0].relativePath, 'src/components/Button.vue')
  assert.equal(events.some((event) => event.rootPath === 'src/components' && event.status === 'cached'), true)
  assert.equal(events.some((event) => event.rootPath === 'src/components' && event.status === 'fresh'), true)
})

test('reopening the same root keeps the latest branch options when an older request finishes last', async () => {
  const firstDeferred = createDeferred()
  const secondDeferred = createDeferred()
  let listCallCount = 0
  const controller = createDesktopFileNavigationController({
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    getCachedDirectory: async () => null,
    listDirectory: async () => {
      listCallCount += 1
      return listCallCount === 1 ? firstDeferred.promise : secondDeferred.promise
    },
  })

  const firstOpenPromise = controller.loadDirectoryBranch('src')
  await Promise.resolve()
  const secondOpenPromise = controller.loadDirectoryBranch('src')
  await Promise.resolve()

  secondDeferred.resolve([
    {
      key: 'src/new.ts',
      name: 'new.ts',
      relativePath: 'src/new.ts',
      isDir: false,
      size: 0,
      updatedAt: '',
      previewKind: 'typescript',
    },
  ])
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(controller.getPopoverOptions('src')[0].relativePath, 'src/new.ts')
  assert.equal(controller.breadcrumbPopover.value.rootPath, 'src')
  assert.equal(controller.breadcrumbPopover.value.activePath, 'src')
  assert.equal(controller.breadcrumbPopover.value.status, 'fresh')

  firstDeferred.resolve([
    {
      key: 'src/old.ts',
      name: 'old.ts',
      relativePath: 'src/old.ts',
      isDir: false,
      size: 0,
      updatedAt: '',
      previewKind: 'typescript',
    },
  ])
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(controller.getPopoverOptions('src')[0].relativePath, 'src/new.ts')
  assert.equal(controller.breadcrumbPopover.value.rootPath, 'src')
  assert.equal(controller.breadcrumbPopover.value.activePath, 'src')
  assert.equal(controller.breadcrumbPopover.value.status, 'fresh')

  await Promise.all([firstOpenPromise, secondOpenPromise])
})

test('slow cached hydration does not overwrite a newer fresh branch for the same root', async () => {
  const firstCachedDeferred = createDeferred()
  let cacheCallCount = 0
  let listCallCount = 0
  const controller = createDesktopFileNavigationController({
    persistWorkspaceState: () => {},
    updateSelectedEntry: () => {},
    notifySaveFailure: () => {},
    getCachedDirectory: async () => {
      cacheCallCount += 1
      if (cacheCallCount === 1) return firstCachedDeferred.promise
      return null
    },
    listDirectory: async () => {
      listCallCount += 1
      return [
        {
          key: 'src/new.ts',
          name: 'new.ts',
          relativePath: 'src/new.ts',
          isDir: false,
          size: 0,
          updatedAt: '',
          previewKind: 'typescript',
        },
      ]
    },
  })

  const firstOpenPromise = controller.loadDirectoryBranch('src')
  await Promise.resolve()
  const secondOpenPromise = controller.loadDirectoryBranch('src')
  await Promise.resolve()
  await secondOpenPromise

  assert.equal(listCallCount, 1)
  assert.equal(controller.getPopoverOptions('src')[0].relativePath, 'src/new.ts')
  assert.equal(controller.breadcrumbPopover.value.rootPath, 'src')
  assert.equal(controller.breadcrumbPopover.value.activePath, 'src')
  assert.equal(controller.breadcrumbPopover.value.status, 'fresh')

  firstCachedDeferred.resolve({
    items: [
      {
        key: 'src/old.ts',
        name: 'old.ts',
        relativePath: 'src/old.ts',
        isDir: false,
        size: 0,
        updatedAt: '',
        previewKind: 'typescript',
      },
    ],
    fingerprint: 'stale-cache',
  })
  await firstOpenPromise
  await new Promise((resolve) => setImmediate(resolve))

  assert.equal(listCallCount, 1)
  assert.equal(controller.getPopoverOptions('src')[0].relativePath, 'src/new.ts')
  assert.equal(controller.breadcrumbPopover.value.rootPath, 'src')
  assert.equal(controller.breadcrumbPopover.value.activePath, 'src')
  assert.equal(controller.breadcrumbPopover.value.status, 'fresh')
})
