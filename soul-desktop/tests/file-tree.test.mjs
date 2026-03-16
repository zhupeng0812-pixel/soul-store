import test from 'node:test'
import assert from 'node:assert/strict'

import {
  deriveInitialExpandedKeys,
  filterTreeNodes,
  getHiddenWorkspaceRootKey,
  normalizeExpandedKeys,
} from '../src/desktop/utils/file-tree.mjs'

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

test('getHiddenWorkspaceRootKey only hides the sole workspace wrapper directory', () => {
  assert.equal(
    getHiddenWorkspaceRootKey([
      { key: 'workspace', relativePath: 'workspace', name: 'workspace', isDir: true },
    ]),
    'workspace',
  )

  assert.equal(
    getHiddenWorkspaceRootKey([
      { key: 'materials', relativePath: 'materials', name: 'materials', isDir: true },
    ]),
    null,
  )

  assert.equal(
    getHiddenWorkspaceRootKey([
      { key: 'workspace', relativePath: 'workspace', name: 'Workspace Root', isDir: true },
    ]),
    null,
  )

  assert.equal(
    getHiddenWorkspaceRootKey([
      { key: 'workspace', relativePath: 'workspace', name: 'workspace', isDir: true },
      { key: 'README.md', relativePath: 'README.md', name: 'README.md', isDir: false },
    ]),
    null,
  )
})

test('normalizeExpandedKeys strips the hidden workspace root key and de-duplicates', () => {
  assert.deepEqual(
    normalizeExpandedKeys(['workspace', 'workspace/src', 'workspace', 'workspace/src'], 'workspace'),
    ['workspace/src'],
  )

  assert.deepEqual(normalizeExpandedKeys(['workspace/src', 'workspace/src']), ['workspace/src'])
})


test('filterTreeNodes keeps matching descendants and expands their ancestors', () => {
  const { nodes, expandedKeys } = filterTreeNodes(
    [
      {
        key: 'materials',
        relativePath: 'materials',
        label: 'materials',
        name: 'materials',
        isDir: true,
        children: [
          {
            key: 'materials/brief.md',
            relativePath: 'materials/brief.md',
            label: 'brief.md',
            name: 'brief.md',
            isDir: false,
          },
          {
            key: 'materials/spec.md',
            relativePath: 'materials/spec.md',
            label: 'spec.md',
            name: 'spec.md',
            isDir: false,
          },
        ],
      },
    ],
    'brief',
  )

  assert.deepEqual(nodes, [
    {
      key: 'materials',
      relativePath: 'materials',
      label: 'materials',
      name: 'materials',
      isDir: true,
      children: [
        {
          key: 'materials/brief.md',
          relativePath: 'materials/brief.md',
          label: 'brief.md',
          name: 'brief.md',
          isDir: false,
          children: undefined,
        },
      ],
    },
  ])
  assert.deepEqual(expandedKeys, ['materials'])
})

test('filterTreeNodes keeps a matching directory subtree expanded', () => {
  const { nodes, expandedKeys } = filterTreeNodes(
    [
      {
        key: 'src',
        relativePath: 'src',
        label: 'src',
        name: 'src',
        isDir: true,
        children: [
          {
            key: 'src/components',
            relativePath: 'src/components',
            label: 'components',
            name: 'components',
            isDir: true,
            children: [
              {
                key: 'src/components/App.vue',
                relativePath: 'src/components/App.vue',
                label: 'App.vue',
                name: 'App.vue',
                isDir: false,
              },
            ],
          },
        ],
      },
    ],
    'src',
  )

  assert.equal(nodes.length, 1)
  assert.equal(nodes[0].key, 'src')
  assert.equal(nodes[0].children?.[0]?.key, 'src/components')
  assert.deepEqual(expandedKeys, ['src', 'src/components'])
})
