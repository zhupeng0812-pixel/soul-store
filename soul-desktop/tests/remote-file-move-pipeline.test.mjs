import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

import {
  detectMovedDestinationConflict,
  rewriteMovedFileEntry,
  rewriteMovedRelativePath,
  rewriteMovedWorkspaceFileState,
} from '../src/desktop/utils/remote-file-move.mjs'

test('rewriteMovedRelativePath rewrites moved file and directory descendants', () => {
  assert.equal(
    rewriteMovedRelativePath('docs/user.md', 'docs/user.md', 'archive/user.md', false),
    'archive/user.md',
  )
  assert.equal(
    rewriteMovedRelativePath('docs/api/index.md', 'docs', 'archive/docs', true),
    'archive/docs/api/index.md',
  )
  assert.equal(
    rewriteMovedRelativePath('notes/todo.md', 'docs', 'archive/docs', true),
    'notes/todo.md',
  )
})

test('rewriteMovedFileEntry and workspace state keep tabs and selection in sync', () => {
  const nextEntry = rewriteMovedFileEntry(
    {
      key: 'docs/guide/intro.md',
      name: 'intro.md',
      relativePath: 'docs/guide/intro.md',
      isDir: false,
      size: 12,
      updatedAt: '',
      previewKind: 'markdown',
    },
    'docs',
    'archive/docs',
    true,
  )

  assert.equal(nextEntry?.relativePath, 'archive/docs/guide/intro.md')
  assert.equal(nextEntry?.name, 'intro.md')

  assert.deepEqual(
    rewriteMovedWorkspaceFileState(
      {
        workspaceId: 'ws',
        selectedFile: 'docs/guide/intro.md',
        expandedKeys: [],
        openTabs: ['docs/guide/intro.md', 'notes/todo.md', 'docs/guide/intro.md'],
        activeTab: 'docs/guide/intro.md',
        lastSessionId: null,
        lastWorkbenchMode: 'file',
        workspaceSidebarCollapsed: null,
        fileSidebarCollapsed: null,
        collaborateSidebarWidth: null,
        fileSidebarWidth: null,
        workbenchSplitRatio: null,
        preferredRemoteModel: null,
        filePreviewMode: 'file',
        lastBrowserUrl: null,
        lastBrowserTitle: null,
        updatedAt: '',
      },
      'docs',
      'archive/docs',
      true,
    ),
    {
      selectedFile: 'archive/docs/guide/intro.md',
      activeTab: 'archive/docs/guide/intro.md',
      openTabs: ['archive/docs/guide/intro.md', 'notes/todo.md'],
    },
  )
})

test('detectMovedDestinationConflict flags same-name target entries before move', () => {
  assert.equal(
    detectMovedDestinationConflict(
      [
        { relativePath: 'archive/docs' },
        { relativePath: 'notes/todo.md' },
      ],
      'docs',
      'archive/docs',
    ),
    'archive/docs',
  )

  assert.equal(
    detectMovedDestinationConflict(
      [
        { relativePath: 'archive/user.md' },
        { relativePath: 'notes/todo.md' },
      ],
      'docs/user.md',
      'archive/user.md',
    ),
    'archive/user.md',
  )

  assert.equal(
    detectMovedDestinationConflict(
      [
        { relativePath: 'archive/guide.md' },
      ],
      'docs/user.md',
      'archive/user.md',
    ),
    null,
  )
})

test('remote file move is delegated to parent pipeline instead of tree-local rename', async () => {
  const treeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )
  const filesViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(treeSource, /\(e: 'request-move', request: RemoteFileMoveRequest, respond:/)
  assert.match(treeSource, /emit\(\s*'request-move'/)
  assert.doesNotMatch(treeSource, /await desktopApi\.cloud\.renameFile\(props\.instanceId, node\.relativePath, move\.nextPath\)/)
  assert.match(filesViewSource, /await desktopApi\.cloud\.listFiles\(instanceId, move\.targetDirectory\)/)
  assert.match(filesViewSource, /detectMovedDestinationConflict\(targetEntries, request\.sourcePath, move\.nextPath\)/)
  assert.match(workbenchViewSource, /await desktopApi\.cloud\.listFiles\(instanceId, move\.targetDirectory\)/)
  assert.match(workbenchViewSource, /detectMovedDestinationConflict\(targetEntries, request\.sourcePath, move\.nextPath\)/)
  assert.match(filesViewSource, /@request-move="handleRemoteTreeMove"/)
  assert.match(workbenchViewSource, /@request-move="handleRemoteTreeMove"/)
})
