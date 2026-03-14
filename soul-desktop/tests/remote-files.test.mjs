import test from 'node:test'
import assert from 'node:assert/strict'

import { normalizeRemoteRootEntry } from '../src/desktop/utils/remote-files.mjs'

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
