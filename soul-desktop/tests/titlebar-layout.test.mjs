import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop layout exposes a unified titlebar dropdown for tools and feedback', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopLayout.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /NDropdown/)
  assert.match(source, /const titlebarMenuOptions = computed<TitlebarMenuOption\[]>\(\(\) => \{/)
  assert.match(source, /key: 'command-palette', label: '命令面板'/)
  assert.match(source, /key: 'quick-open', label: '快速打开'/)
  assert.match(source, /key: 'shortcut-help', label: '快捷键'/)
  assert.match(source, /key: 'feedback', label: '反馈'/)
  assert.match(source, /label: formatTitlebarActionMenuLabel\(action\)/)
  assert.match(source, /if \(action\.emphasis === 'primary'\) return `\$\{action\.label\}（当前）`/)
  assert.match(source, /@select="handleTitlebarMenuSelect"/)
  assert.match(source, /<DesktopIcon name="menu" :size="18" \/>/)
  assert.match(source, /aria-label="标题栏功能菜单"/)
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

  assert.match(registrySource, /\| 'menu'/)
  assert.match(registrySource, /\| 'feedback'/)
  assert.match(iconSource, /from 'lucide-vue-next'/)
  assert.match(iconSource, /menu:\s*markRaw\(Menu\)/)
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
  assert.match(layoutSource, /titlebarMenuOptions/)
  assert.match(layoutSource, /<DesktopIcon name="menu" :size="18" \/>/)
  assert.match(layoutSource, /handleTitlebarMenuSelect/)
  assert.match(layoutSource, /resolveActionIcon\(action\)/)
  assert.match(layoutSource, /<DesktopIcon name="close" :size="20" \/>/)
  assert.match(layoutSource, /:aria-label="action\.label"/)
  assert.match(registrySource, /\| 'layout-single'/)
  assert.match(registrySource, /\| 'layout-split'/)
  assert.match(registrySource, /\| 'layout-browser'/)
  assert.match(iconSource, /'layout-single':\s*markRaw\(PanelTopOpen\)/)
  assert.match(iconSource, /'layout-split':\s*markRaw\(PanelsLeftBottom\)/)
  assert.match(iconSource, /'layout-browser':\s*markRaw\(LayoutPanelLeft\)/)
  assert.match(titlebarActionsSource, /icon: 'layout-single'/)
  assert.match(titlebarActionsSource, /placement: 'center'/)
  assert.match(titlebarActionsSource, /icon: 'layout-split'/)
  assert.match(titlebarActionsSource, /icon: 'layout-browser'/)
  assert.match(workbenchSource, /buildWorkspaceModeActions/)
})

test('workspace titlebar and sidebar use Chinese labels for remote tools', async () => {
  const titlebarActionsSource = await fs.readFile(
    new URL('../src/desktop/workspace/titlebar-actions.ts', import.meta.url),
    'utf8',
  )
  const sidebarSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopSidebar.vue', import.meta.url),
    'utf8',
  )
  const routerSource = await fs.readFile(
    new URL('../src/router/index.ts', import.meta.url),
    'utf8',
  )

  assert.match(titlebarActionsSource, /label: '定时任务'/)
  assert.match(titlebarActionsSource, /label: '运行时'/)
  assert.match(sidebarSource, /\{ key: 'cron', label: '定时任务', path: '\/desktop\/cron', icon: 'cron' \}/)
  assert.match(routerSource, /meta: \{ title: '工作区定时任务' \}/)
  assert.match(routerSource, /meta: \{ title: '定时任务面板' \}/)
})
