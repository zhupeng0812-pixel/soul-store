import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('shared workspace toolbar button style is defined globally', async () => {
  const source = await fs.readFile(
    new URL('../src/assets/main.css', import.meta.url),
    'utf8',
  )

  assert.match(source, /\.desktop-workspace-toolbar-button,/)
  assert.match(source, /width: 32px !important;/)
  assert.match(source, /cursor: pointer !important;/)
  assert.match(source, /background: transparent !important;/)
  assert.match(source, /box-shadow: none !important;/)
  assert.match(source, /\.desktop-workspace-toolbar-button-active/)
  assert.match(source, /\.desktop-workspace-toolbar-button-danger/)
})

test('shared pane toolbar style keeps split workspace headers aligned', async () => {
  const source = await fs.readFile(
    new URL('../src/assets/main.css', import.meta.url),
    'utf8',
  )

  assert.match(source, /--desktop-pane-toolbar-height: 48px;/)
  assert.match(source, /\.desktop-pane-toolbar \{[\s\S]*min-height: var\(--desktop-pane-toolbar-height\);/)
  assert.match(source, /\.desktop-pane-toolbar \{[\s\S]*padding: 8px 10px;/)
  assert.match(source, /\.desktop-pane-toolbar \{[\s\S]*background: var\(--desktop-panel\);/)
})

test('file and chat top toolbars use shared workspace toolbar button class', async () => {
  const remotePreview = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )
  const remoteAssistant = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )
  const remoteFileTree = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )
  const localFileTree = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileTree.vue', import.meta.url),
    'utf8',
  )
  const localPreview = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(remotePreview, /class="desktop-workspace-toolbar-button inline-flex items-center justify-center"/)
  assert.match(remotePreview, /desktop-workspace-toolbar-button-danger/)
  assert.match(remoteAssistant, /desktop-workspace-toolbar-button-active/)
  assert.match(remoteFileTree, /desktop-workspace-toolbar-button-active/)
  assert.match(localFileTree, /desktop-workspace-toolbar-button-active/)
  assert.match(localPreview, /class="desktop-workspace-toolbar-button"/)
})

test('remote split panes share the same toolbar container and button tone', async () => {
  const remotePreview = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )
  const remoteAssistant = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )
  const remoteFileTree = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )
  const remoteWorkspaceTree = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(remotePreview, /class="desktop-pane-toolbar flex items-center border-b border-\[var\(--desktop-border\)\] px-2\.5 py-2"/)
  assert.match(remoteAssistant, /class="desktop-remote-chat-toolbar desktop-pane-toolbar flex items-center border-b border-\[var\(--desktop-border\)\] px-2\.5 py-2"/)
  assert.doesNotMatch(remoteAssistant, /desktop-remote-chat-toolbar flex items-start/)
  assert.match(remoteFileTree, /class="desktop-remote-file-tree-header desktop-pane-toolbar border-b border-\[var\(--desktop-border\)\] px-2\.5 py-2"/)
  assert.match(remoteWorkspaceTree, /class="desktop-remote-workspace-tree-header desktop-pane-toolbar border-b border-\[var\(--desktop-border\)\] px-2\.5 py-2"/)
  assert.match(remoteWorkspaceTree, /class="desktop-workspace-toolbar-button inline-flex items-center justify-center"/)
  assert.doesNotMatch(remoteWorkspaceTree, /desktop-tree-toolbar-button inline-flex h-9 w-9 items-center justify-center rounded-\[10px\]/)
})
