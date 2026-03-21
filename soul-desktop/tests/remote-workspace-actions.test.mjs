import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote workspace cards no longer expose a primary-workspace action', async () => {
  const listViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspacesView.vue', import.meta.url),
    'utf8',
  )
  const cardSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceCard.vue', import.meta.url),
    'utf8',
  )

  assert.doesNotMatch(listViewSource, /togglePrimaryWorkspace/)
  assert.doesNotMatch(listViewSource, /取消主工作区/)
  assert.doesNotMatch(listViewSource, /设为主工作区/)
  assert.doesNotMatch(cardSource, /\(e: 'primary', workspace:/)
  assert.doesNotMatch(cardSource, /summary\.workspace\.primary \? '取消主工作区' : '设为主工作区'/)
  assert.doesNotMatch(cardSource, /DesktopIcon name="primary"/)
})
