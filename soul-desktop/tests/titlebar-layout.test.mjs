import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop layout exposes a subtle titlebar feedback entry', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopLayout.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /建议反馈/)
  assert.match(source, /desktop-titlebar-stack-button desktop-titlebar-stack-button--default/)
  assert.match(source, /<DesktopIcon name="feedback" :size="18" \/>/)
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
  assert.match(iconSource, /from 'lucide-vue-next'/)
  assert.match(iconSource, /feedback:\s*markRaw\(MessageSquarePlus\)/)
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
  const titlebarActionsSource = await fs.readFile(
    new URL('../src/desktop/workspace/titlebar-actions.ts', import.meta.url),
    'utf8',
  )

  assert.match(layoutSource, /centerTitlebarActions/)
  assert.match(layoutSource, /rightTitlebarActions/)
  assert.match(layoutSource, /desktop-titlebar-stack-button/)
  assert.match(layoutSource, /<DesktopIcon name="command" :size="18" \/>/)
  assert.match(layoutSource, /resolveActionIcon\(action\)/)
  assert.match(layoutSource, /<DesktopIcon name="feedback" :size="18" \/>/)
  assert.match(layoutSource, /<DesktopIcon name="close" :size="20" \/>/)
  assert.match(layoutSource, /:aria-label="action\.label"/)
  assert.match(registrySource, /\| 'layout-single'/)
  assert.match(registrySource, /\| 'layout-split'/)
  assert.match(registrySource, /\| 'layout-browser'/)
  assert.match(iconSource, /'layout-single':\s*markRaw\(PanelTopOpen\)/)
  assert.match(iconSource, /'layout-split':\s*markRaw\(PanelsLeftBottom\)/)
  assert.match(iconSource, /'layout-browser':\s*markRaw\(LayoutPanelLeft\)/)
  assert.match(titlebarActionsSource, /icon: 'layout-single'/)
  assert.match(titlebarActionsSource, /placement: 'right'/)
  assert.match(titlebarActionsSource, /icon: 'layout-split'/)
  assert.match(titlebarActionsSource, /icon: 'layout-browser'/)
  assert.match(workbenchSource, /buildWorkspaceModeActions/)
})
