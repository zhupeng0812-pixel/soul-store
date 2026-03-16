import test from 'node:test'
import assert from 'node:assert/strict'

import {
  normalizeRemoteRootEntry,
  toActualRemoteWorkspacePath,
  toDisplayRemoteWorkspacePath,
} from '../src/desktop/utils/remote-files.mjs'

test('normalizeRemoteRootEntry collapses absolute root paths to the root name', () => {
  assert.deepEqual(
    normalizeRemoteRootEntry({ path: '/workspace', name: 'workspace' }),
    {
      name: 'workspace',
      path: 'workspace',
      isDir: true,
      size: 0,
    },
  )

  assert.deepEqual(
    normalizeRemoteRootEntry({ path: '/home/node/.openclaw/workspace', name: 'workspace' }),
    {
      name: 'workspace',
      path: 'workspace',
      isDir: true,
      size: 0,
    },
  )
})

test('normalizeRemoteRootEntry preserves a usable root name for string payloads', () => {
  assert.deepEqual(
    normalizeRemoteRootEntry('/workspace'),
    {
      name: 'workspace',
      path: 'workspace',
      isDir: true,
      size: 0,
    },
  )
})

test('toDisplayRemoteWorkspacePath hides the workspace wrapper prefix when present', () => {
  assert.equal(toDisplayRemoteWorkspacePath('workspace/src/app.ts', 'workspace'), 'src/app.ts')
  assert.equal(toDisplayRemoteWorkspacePath('workspace', 'workspace'), '')
  assert.equal(toDisplayRemoteWorkspacePath('notes/todo.md', 'workspace'), 'notes/todo.md')
})

test('toActualRemoteWorkspacePath restores hidden workspace prefix while keeping old paths compatible', () => {
  assert.equal(toActualRemoteWorkspacePath('src/app.ts', 'workspace'), 'workspace/src/app.ts')
  assert.equal(toActualRemoteWorkspacePath('workspace/src/app.ts', 'workspace'), 'workspace/src/app.ts')
  assert.equal(toActualRemoteWorkspacePath('', 'workspace', { allowRoot: true }), 'workspace')
  assert.equal(toActualRemoteWorkspacePath('notes/todo.md', null), 'notes/todo.md')
})
