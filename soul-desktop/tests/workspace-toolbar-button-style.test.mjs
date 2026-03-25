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
