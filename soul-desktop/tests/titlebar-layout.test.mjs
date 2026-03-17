import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop layout exposes a subtle titlebar feedback entry', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopLayout.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /建议反馈/)
  assert.match(source, /wc-btn wc-btn-feedback/)
  assert.match(source, /desktopApi\.app\.openExternal\(feedbackFormUrl\)/)
  assert.match(
    source,
    /https:\/\/alidocs\.dingtalk\.com\/notable\/share\/form\/v01J9LnW6j6Q7MEZlvD_2vM99EP_ciphHVL/,
  )
})

test('desktop icon registry includes feedback glyph', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopIcon.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /\| 'feedback'/)
  assert.match(source, /case 'feedback':/)
})

test('workspace titlebar supports layout icons for mode switches', async () => {
  const layoutSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopLayout.vue', import.meta.url),
    'utf8',
  )
  const iconSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopIcon.vue', import.meta.url),
    'utf8',
  )
  const workbenchSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(layoutSource, /<template v-if="action\.icon" #icon>/)
  assert.match(iconSource, /\| 'layout-single'/)
  assert.match(iconSource, /\| 'layout-split'/)
  assert.match(iconSource, /\| 'layout-browser'/)
  assert.match(iconSource, /case 'layout-single':/)
  assert.match(iconSource, /case 'layout-split':/)
  assert.match(iconSource, /case 'layout-browser':/)
  assert.match(workbenchSource, /icon: 'layout-single'/)
  assert.match(workbenchSource, /icon: 'layout-split'/)
  assert.match(workbenchSource, /icon: 'layout-browser'/)
})
