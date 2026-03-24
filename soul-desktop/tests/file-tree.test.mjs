import test from 'node:test'
import assert from 'node:assert/strict'

import {
  deriveInitialExpandedKeys,
  filterDefaultWorkspaceEntries,
  filterTreeNodes,
  getHiddenWorkspaceRootKey,
  isDefaultHiddenWorkspaceEntry,
  normalizeExpandedKeys,
  resolveTreeMoveDestination,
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

test('isDefaultHiddenWorkspaceEntry hides top-level workspace memory files and utility folders only', () => {
  assert.equal(
    isDefaultHiddenWorkspaceEntry({
      key: 'workspace/AGENTS.md',
      relativePath: 'workspace/AGENTS.md',
      name: 'AGENTS.md',
      isDir: false,
    }, 'workspace'),
    true,
  )

  assert.equal(
    isDefaultHiddenWorkspaceEntry({
      key: 'workspace/SOUL.md',
      relativePath: 'workspace/SOUL.md',
      name: 'SOUL.md',
      isDir: false,
    }, 'workspace'),
    true,
  )

  assert.equal(
    isDefaultHiddenWorkspaceEntry({
      key: 'workspace/MEMORY.md',
      relativePath: 'workspace/MEMORY.md',
      name: 'MEMORY.md',
      isDir: false,
    }, 'workspace'),
    true,
  )

  assert.equal(
    isDefaultHiddenWorkspaceEntry({
      key: 'workspace/.openclaw',
      relativePath: 'workspace/.openclaw',
      name: '.openclaw',
      isDir: true,
    }, 'workspace'),
    true,
  )

  assert.equal(
    isDefaultHiddenWorkspaceEntry({
      key: 'workspace/skills',
      relativePath: 'workspace/skills',
      name: 'skills',
      isDir: true,
    }, 'workspace'),
    true,
  )

  assert.equal(
    isDefaultHiddenWorkspaceEntry({
      key: 'workspace/scripts',
      relativePath: 'workspace/scripts',
      name: 'scripts',
      isDir: true,
    }, 'workspace'),
    true,
  )

  assert.equal(
    isDefaultHiddenWorkspaceEntry({
      key: 'workspace/src/scripts',
      relativePath: 'workspace/src/scripts',
      name: 'scripts',
      isDir: true,
    }, 'workspace'),
    false,
  )

  assert.equal(
    isDefaultHiddenWorkspaceEntry({
      key: 'workspace/README.md',
      relativePath: 'workspace/README.md',
      name: 'README.md',
      isDir: false,
    }, 'workspace'),
    false,
  )
})

test('filterDefaultWorkspaceEntries keeps regular files visible until show all is requested', () => {
  const entries = [
    { key: 'workspace/AGENTS.md', relativePath: 'workspace/AGENTS.md', name: 'AGENTS.md', isDir: false },
    { key: 'workspace/MEMORY.md', relativePath: 'workspace/MEMORY.md', name: 'MEMORY.md', isDir: false },
    { key: 'workspace/.openclaw', relativePath: 'workspace/.openclaw', name: '.openclaw', isDir: true },
    { key: 'workspace/skills', relativePath: 'workspace/skills', name: 'skills', isDir: true },
    { key: 'workspace/project', relativePath: 'workspace/project', name: 'project', isDir: true },
  ]

  assert.deepEqual(
    filterDefaultWorkspaceEntries(entries, { hiddenRootKey: 'workspace' }).map((entry) => entry.name),
    ['project'],
  )

  assert.deepEqual(
    filterDefaultWorkspaceEntries(entries, { hiddenRootKey: 'workspace', showAll: true }).map((entry) => entry.name),
    ['AGENTS.md', 'MEMORY.md', '.openclaw', 'skills', 'project'],
  )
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

test('resolveTreeMoveDestination normalizes valid move targets', () => {
  assert.deepEqual(
    resolveTreeMoveDestination('docs/brief.md', false, 'archive/review'),
    {
      ok: true,
      changed: true,
      nextPath: 'archive/review/brief.md',
      targetDirectory: 'archive/review',
    },
  )

  assert.deepEqual(
    resolveTreeMoveDestination('docs', true, ''),
    {
      ok: true,
      changed: false,
      nextPath: 'docs',
      targetDirectory: '',
    },
  )
})

test('resolveTreeMoveDestination blocks unsafe and recursive moves', () => {
  assert.equal(
    resolveTreeMoveDestination('docs/brief.md', false, '../archive').message,
    '目标目录不能包含 . 或 ..',
  )

  assert.equal(
    resolveTreeMoveDestination('docs', true, 'docs/archive').message,
    '不能移动到当前目录自身或其子目录中',
  )

  assert.equal(
    resolveTreeMoveDestination('docs/brief.md', false, 'docs').changed,
    false,
  )
})
