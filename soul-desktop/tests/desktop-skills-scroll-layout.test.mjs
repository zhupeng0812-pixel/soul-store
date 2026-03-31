import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('skills list shell keeps a bounded flex chain through NSpin wrappers', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )
  const listShellBlock = source.match(/\.skills-list-shell\s*\{[\s\S]*?\n\}/)?.[0] || ''
  const listBlock = source.match(/\.skills-list\s*\{[\s\S]*?\n\}/)?.[0] || ''

  assert.match(source, /<div class="skills-list-shell">/)
  assert.match(source, /<NSpin :show="loading \|\| targetLoading \|\| \(activeView === 'store' && storeLoading\)">/)
  assert.match(listShellBlock, /display:\s*flex;/)
  assert.match(listShellBlock, /min-height:\s*0;/)
  assert.match(listShellBlock, /flex:\s*1;/)
  assert.match(listShellBlock, /flex-direction:\s*column;/)
  assert.match(listShellBlock, /overflow:\s*hidden;/)
  assert.match(source, /:deep\(\.skills-list-shell > \.n-spin-container\)/)
  assert.match(source, /:deep\(\.skills-list-shell > \.n-spin-container > \.n-spin-content\)/)
  assert.match(listBlock, /min-height:\s*0;/)
  assert.match(listBlock, /flex:\s*1;/)
  assert.match(listBlock, /overflow-y:\s*auto;/)
})
