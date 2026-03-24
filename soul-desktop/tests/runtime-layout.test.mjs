import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('runtime view uses fixed header and fills remaining height with embedded environment panel', async () => {
  const runtimeSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceRuntimeView.vue', import.meta.url),
    'utf8',
  )
  const environmentSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopEnvironmentConfigPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(runtimeSource, /class="runtime-view flex h-full min-h-0 flex-col gap-3 overflow-hidden pr-1"/)
  assert.match(runtimeSource, /runtime-surface--main flex min-h-0 flex-1 flex-col p-4/)
  assert.match(runtimeSource, /<div class="mt-3 flex min-h-0 flex-1 flex-col">/)
  assert.match(runtimeSource, /<DesktopEnvironmentConfigPanel[\s\S]*class="h-full min-h-0"[\s\S]*embedded/)
  assert.match(runtimeSource, /\.runtime-surface--main \{\s*overflow: hidden;/)

  assert.match(environmentSource, /class="environment-panel flex h-full min-h-0 flex-col"/)
  assert.match(environmentSource, /embeddedMode \? 'flex h-full min-h-0 flex-1 flex-col' : 'mt-3 flex min-h-0 flex-1 flex-col'/)
  assert.match(environmentSource, /<div v-if="overview" class="flex min-h-0 flex-1 flex-col gap-3">/)
  assert.match(environmentSource, /\.environment-panel--embedded \{\s*height: 100%;\s*overflow: hidden;/)
  assert.match(environmentSource, /\.environment-panel--embedded \.environment-capability-scroll \{\s*max-height: none;/)
  assert.match(environmentSource, /\.environment-panel--embedded \.environment-metric-card,[\s\S]*background: color-mix\(in srgb, var\(--desktop-panel-muted-bg\) 84%, var\(--desktop-border-strong\) 16%\);/)
  assert.match(environmentSource, /\.environment-panel--embedded \.environment-chip \{[\s\S]*background: color-mix\(in srgb, var\(--desktop-panel-muted-bg\) 78%, var\(--desktop-border-strong\) 22%\);/)
  assert.match(environmentSource, /\.environment-inline-recipe \{[\s\S]*background: color-mix\(in srgb, var\(--desktop-panel-muted-bg\) 78%, var\(--desktop-border-strong\) 22%\);/)
  assert.match(environmentSource, /\.environment-inline-note--warning \{[\s\S]*background: color-mix\(in srgb, #f59e0b 12%, var\(--desktop-panel-muted-bg\)\);/)
  assert.match(environmentSource, /\.environment-inline-note--error \{[\s\S]*background: color-mix\(in srgb, #ef4444 12%, var\(--desktop-panel-muted-bg\)\);/)
  assert.doesNotMatch(environmentSource, /color-mix\(in srgb, var\(--desktop-sidebar-hover-bg\) 54%, white 46%\)/)
  assert.doesNotMatch(environmentSource, /bg-amber-50|bg-rose-50|text-amber-900|text-rose-900/)
  assert.match(environmentSource, /:deep\(\.n-spin-container\) \{[\s\S]*display: flex;[\s\S]*flex: 1;/)
  assert.match(environmentSource, /:deep\(\.n-spin-content\) \{[\s\S]*display: flex;[\s\S]*flex: 1;/)
})
