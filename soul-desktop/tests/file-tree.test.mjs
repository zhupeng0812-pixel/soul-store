import test from 'node:test'
import assert from 'node:assert/strict'

import { deriveInitialExpandedKeys } from '../src/desktop/utils/file-tree.mjs'

test('deriveInitialExpandedKeys expands the sole root directory by default', () => {
  const entries = [
    {
      key: 'workspace',
      relativePath: 'workspace',
      isDir: true,
    },
  ]

  assert.deepEqual(deriveInitialExpandedKeys(entries), ['workspace'])
})

test('deriveInitialExpandedKeys preserves existing expanded keys', () => {
  const entries = [
    {
      key: 'workspace',
      relativePath: 'workspace',
      isDir: true,
    },
  ]

  assert.deepEqual(deriveInitialExpandedKeys(entries, ['workspace/.git']), ['workspace/.git'])
})

test('deriveInitialExpandedKeys does not expand when root is not a single directory', () => {
  assert.deepEqual(
    deriveInitialExpandedKeys([
      { key: 'README.md', relativePath: 'README.md', isDir: false },
    ]),
    [],
  )

  assert.deepEqual(
    deriveInitialExpandedKeys([
      { key: 'workspace', relativePath: 'workspace', isDir: true },
      { key: 'README.md', relativePath: 'README.md', isDir: false },
    ]),
    [],
  )
})
