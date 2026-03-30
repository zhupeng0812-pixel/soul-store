import test from 'node:test'
import assert from 'node:assert/strict'

import {
  resolveInitialWorkspaceFilePath,
  shouldHydrateRemoteWorkspaceBeforeInitialSelection,
} from '../src/desktop/workspace/initial-file-selection.mjs'

test('initial file selection prefers the persisted selected file', async () => {
  let listed = false
  const result = await resolveInitialWorkspaceFilePath({
    workspaceState: {
      selectedFile: 'docs/brief.md',
      activeTab: 'docs/other.md',
      openTabs: ['docs/third.md'],
    },
    listDirectory: async () => {
      listed = true
      return []
    },
  })

  assert.equal(result, 'docs/brief.md')
  assert.equal(listed, false)
})

test('initial file selection falls back to the first root file when there is no history', async () => {
  const result = await resolveInitialWorkspaceFilePath({
    workspaceState: null,
    listDirectory: async (rootPath) => {
      assert.equal(rootPath, '')
      return [
        { relativePath: 'alpha', kind: 'dir' },
        { relativePath: 'docs/brief.md', kind: 'file' },
        { relativePath: 'docs/zzz.md', kind: 'file' },
      ]
    },
  })

  assert.equal(result, 'docs/brief.md')
})

test('initial file selection falls back to the first nested file when the root only has directories', async () => {
  const calls = []
  const result = await resolveInitialWorkspaceFilePath({
    workspaceState: {
      selectedFile: null,
      activeTab: null,
      openTabs: [],
    },
    listDirectory: async (rootPath) => {
      calls.push(rootPath)
      if (!rootPath) {
        return [
          { relativePath: 'alpha', kind: 'dir' },
          { relativePath: 'beta', kind: 'dir' },
        ]
      }
      if (rootPath === 'alpha') {
        return [
          { relativePath: 'alpha/notes', kind: 'dir' },
          { relativePath: 'alpha/brief.md', kind: 'file' },
        ]
      }
      return []
    },
  })

  assert.equal(result, 'alpha/brief.md')
  assert.deepEqual(calls, ['', 'alpha'])
})

test('remote workspaces without persisted file history hydrate before picking a fallback file', () => {
  assert.equal(
    shouldHydrateRemoteWorkspaceBeforeInitialSelection(
      { workspaceType: 'remote_shell' },
      null,
    ),
    true,
  )
  assert.equal(
    shouldHydrateRemoteWorkspaceBeforeInitialSelection(
      { workspaceType: 'remote_shell' },
      { selectedFile: 'notes/todo.md', activeTab: null, openTabs: [] },
    ),
    false,
  )
  assert.equal(
    shouldHydrateRemoteWorkspaceBeforeInitialSelection(
      { workspaceType: 'local' },
      null,
    ),
    false,
  )
})
