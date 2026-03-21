import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote workspace upsert preserves lastOpenedAt so home recency stays tied to actual opens', async () => {
  const stateSource = await fs.readFile(
    new URL('../electron/state.mjs', import.meta.url),
    'utf8',
  )
  const homeSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopHomeView.vue', import.meta.url),
    'utf8',
  )

  assert.match(stateSource, /const \{ lastOpenedAt: _ignoredLastOpenedAt, \.\.\.safeInput \} = input \|\| \{\}/)
  assert.match(stateSource, /Object\.assign\(existing, safeInput, \{ updatedAt: nowIso\(\) \}\)/)
  assert.doesNotMatch(stateSource, /Object\.assign\(existing, input, \{ updatedAt: nowIso\(\), lastOpenedAt: nowIso\(\) \}\)/)
  assert.match(homeSource, /const recentWorkspaces = computed\(\(\) => scopedRemoteWorkspaces\.value\.slice\(0, 14\)\)/)
})
