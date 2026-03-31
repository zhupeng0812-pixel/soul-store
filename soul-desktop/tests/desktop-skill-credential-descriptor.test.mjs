import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('skills detail loading and drawer rendering are wired to credential descriptors', async () => {
  const viewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )
  const drawerSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopSkillDetailDrawer.vue', import.meta.url),
    'utf8',
  )

  assert.match(viewSource, /collectSkillCredentialEnvKeys/)
  assert.match(viewSource, /resolveSkillCredentialFields/)
  assert.match(viewSource, /const envKeys = collectSkillCredentialEnvKeys\(item, detail\)/)

  assert.match(drawerSource, /env\.label/)
  assert.match(drawerSource, /env\.description/)
  assert.match(drawerSource, /env\.helpUrl/)
  assert.match(drawerSource, /env\.input === 'password'/)
})
