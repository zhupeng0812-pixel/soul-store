import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('home recent remote workspaces use a two-column desktop grid', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopHomeView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /class="home-recent-list"/)
  assert.match(source, /@media \(min-width: 960px\)\s*\{[\s\S]*\.home-recent-list\s*\{[\s\S]*grid-template-columns:\s*repeat\(2, minmax\(0, 1fr\)\);/)
  assert.match(source, /\.home-recent-row\s*\{[\s\S]*border-radius:\s*12px;/)
})
