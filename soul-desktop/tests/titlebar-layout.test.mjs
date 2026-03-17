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
  const registrySource = await fs.readFile(
    new URL('../src/desktop/components/desktop-icon-names.ts', import.meta.url),
    'utf8',
  )
  const iconSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopIcon.vue', import.meta.url),
    'utf8',
  )

  assert.match(registrySource, /\| 'feedback'/)
  assert.match(iconSource, /case 'feedback':/)
})

test('workspace titlebar supports layout icons for mode switches', async () => {
  const layoutSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopLayout.vue', import.meta.url),
    'utf8',
  )
  const registrySource = await fs.readFile(
    new URL('../src/desktop/components/desktop-icon-names.ts', import.meta.url),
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

  assert.match(layoutSource, /titlebarActionsPlacement === 'right' \? 'justify-end' : 'justify-center'/)
  assert.match(layoutSource, /titlebarActionsIconOnly/)
  assert.match(layoutSource, /<NTooltip v-if="action\.iconOnly && action\.icon" trigger="hover">/)
  assert.match(layoutSource, /class="wc-btn wc-btn-feedback desktop-titlebar-icon-action"/)
  assert.match(layoutSource, /<DesktopIcon name="command" :size="20" \/>/)
  assert.match(layoutSource, /<DesktopIcon :name="action\.icon" :size="20" \/>/)
  assert.match(layoutSource, /<DesktopIcon name="feedback" :size="20" \/>/)
  assert.match(layoutSource, /<DesktopIcon name="close" :size="20" \/>/)
  assert.match(layoutSource, /desktop-titlebar-actions--icon-only/)
  assert.match(layoutSource, /:aria-label="action\.label"/)
  assert.match(registrySource, /\| 'layout-single'/)
  assert.match(registrySource, /\| 'layout-split'/)
  assert.match(registrySource, /\| 'layout-browser'/)
  assert.match(iconSource, /case 'layout-single':/)
  assert.match(iconSource, /case 'layout-split':/)
  assert.match(iconSource, /case 'layout-browser':/)
  assert.match(workbenchSource, /icon: 'layout-single'/)
  assert.match(workbenchSource, /iconOnly: true/)
  assert.match(workbenchSource, /placement: 'right'/)
  assert.match(workbenchSource, /icon: 'layout-split'/)
  assert.match(workbenchSource, /icon: 'layout-browser'/)
})
