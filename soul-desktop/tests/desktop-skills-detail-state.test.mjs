import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('skills detail state guards stale async loads and keeps env drafts outside the drawer', async () => {
  const viewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )
  const drawerSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopSkillDetailDrawer.vue', import.meta.url),
    'utf8',
  )

  assert.match(viewSource, /let detailRequestToken = 0/)
  assert.match(viewSource, /const envDrafts = ref<Record<string, string>>\(\{\}\)/)
  assert.match(viewSource, /function resetEnvDrafts\(\)/)
  assert.match(viewSource, /const requestToken = \+\+detailRequestToken/)
  assert.match(viewSource, /requestToken !== detailRequestToken/)
  assert.match(viewSource, /:env-drafts="envDrafts"/)
  assert.match(viewSource, /@update-env-draft="updateEnvDraft"/)

  assert.match(drawerSource, /envDrafts\?: Record<string, string>/)
  assert.match(drawerSource, /updateEnvDraft/)
  assert.doesNotMatch(drawerSource, /const envDrafts = reactive/)
  assert.doesNotMatch(drawerSource, /envDrafts\[key\] = ''\s*\n\s*emit\('saveEnv'/)
})
