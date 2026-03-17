import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote preview pane keeps markdown preview in its own scroll container', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /class="desktop-panel-muted desktop-scrollbar desktop-remote-preview-surface h-full min-h-0 p-2\.5"/)
  assert.match(source, /\.desktop-remote-preview-surface\s*\{[\s\S]*overflow-y:\s*auto;/)
  assert.match(source, /\.desktop-remote-preview-surface\s*\{[\s\S]*scrollbar-gutter:\s*stable;/)
  assert.match(source, /<NSpin :show="loading" class="h-full min-h-0">/)
})

test('local preview pane keeps markdown preview in its own scroll container', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /class="desktop-file-preview-surface desktop-panel-muted desktop-scrollbar h-full min-h-0 p-2\.5"/)
  assert.match(source, /\.desktop-file-preview-surface\s*\{[\s\S]*overflow-y:\s*auto;/)
  assert.match(source, /\.desktop-file-preview-surface\s*\{[\s\S]*scrollbar-gutter:\s*stable;/)
  assert.match(source, /<NSpin :show="loading" class="h-full min-h-0">/)
})
