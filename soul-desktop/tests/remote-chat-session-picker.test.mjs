import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant session picker uses a custom popover with 300px trigger and three-state rows', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /v-model:show="sessionPickerVisible"/)
  assert.match(source, /trigger="click"/)
  assert.match(source, /:show-arrow="false"/)
  assert.match(source, /content-style="padding: 3px 0; border-radius: 12px; overflow: hidden"/)
  assert.doesNotMatch(source, /\bNSelect\b/)
  assert.match(source, /desktop-remote-session-trigger/)
  assert.match(source, /desktop-remote-session-popover/)
  assert.doesNotMatch(source, /desktop-panel desktop-remote-session-popover/)
  assert.match(source, /width: 300px;/)
  assert.match(source, /desktop-remote-session-option\[data-state='current'\]/)
  assert.match(source, /desktop-remote-session-option:hover/)
  assert.match(source, /desktop-remote-session-option-icon/)
  assert.doesNotMatch(source, /desktop-remote-session-option group[^\n]*rounded-\[12px\]/)
  assert.match(source, /group-hover:opacity-100 group-hover:pointer-events-auto/)
  assert.match(source, /desktop-remote-session-trigger:hover/)
})
