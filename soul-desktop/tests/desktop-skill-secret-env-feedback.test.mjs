import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('secret env bridge and view expose runtime sync feedback fields', async () => {
  const cloudSource = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )
  const typesSource = await fs.readFile(
    new URL('../src/desktop/types.ts', import.meta.url),
    'utf8',
  )
  const viewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )

  assert.match(cloudSource, /remoteSynced:/)
  assert.match(cloudSource, /runtimeApplied:/)
  assert.match(typesSource, /remoteSynced\?: boolean/)
  assert.match(typesSource, /runtimeApplied\?: boolean/)
  assert.match(viewSource, /response\.runtimeApplied/)
  assert.match(viewSource, /response\.remoteSynced/)
})
