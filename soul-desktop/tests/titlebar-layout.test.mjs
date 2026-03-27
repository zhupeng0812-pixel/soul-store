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
  assert.match(source, /<DesktopIcon name="menu" :size="17" \/>/)
  assert.match(source, /aria-label="标题栏功能菜单"/)
  assert.match(source, /title="标题栏功能菜单"/)
  assert.match(source, /desktopApi\.app\.openExternal\(feedbackFormUrl\)/)
  assert.doesNotMatch(source, /desktop-titlebar-stack-button__label/)
  assert.doesNotMatch(source, /desktop-titlebar-badge/)
  assert.doesNotMatch(source, />\s*Soul\s*</)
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
  const titlebarActionsSource = await fs.readFile(
    new URL('../src/desktop/workspace/titlebar-actions.ts', import.meta.url),
    'utf8',
  )

  assert.match(layoutSource, /centerTitlebarActions/)
  assert.match(layoutSource, /rightTitlebarActions/)
  assert.match(layoutSource, /titlebarMenuOptions/)
  assert.match(layoutSource, /<DesktopIcon name="menu" :size="17" \/>/)
  assert.match(layoutSource, /handleTitlebarMenuSelect/)
  assert.match(layoutSource, /resolveActionIcon\(action\)/)
  assert.match(layoutSource, /<DesktopIcon name="close" :size="18" \/>/)
  assert.match(layoutSource, /:aria-label="action\.label"/)
  assert.match(layoutSource, /:title="action\.label"/)
  assert.match(layoutSource, /min-width: 30px;/)
  assert.match(layoutSource, /height: 30px;/)
  assert.match(layoutSource, /width: 24px;/)
  assert.match(layoutSource, /height: 24px;/)
  assert.match(registrySource, /\| 'layout-single'/)
  assert.match(registrySource, /\| 'layout-split'/)
  assert.match(registrySource, /\| 'layout-browser'/)
  assert.match(iconSource, /'layout-single':\s*markRaw\(PanelTopOpen\)/)
  assert.match(iconSource, /'layout-split':\s*markRaw\(PanelsLeftBottom\)/)
  assert.match(iconSource, /'layout-browser':\s*markRaw\(LayoutPanelLeft\)/)
  assert.match(layoutSource, /globalTitlebarWorkspace = ref<DesktopWorkspace \| null>\(null\)/)
  assert.match(layoutSource, /globalRemoteToolWorkspace = ref<DesktopWorkspace \| null>\(null\)/)
  assert.match(layoutSource, /getActiveOpenedWorkspaceId/)
  assert.match(layoutSource, /desktopApi\.app\.getLaunchState\(\)/)
  assert.match(layoutSource, /desktopApi\.workspaces\.listRecent\(12\)/)
  assert.match(layoutSource, /desktopApi\.workspaces\.list\(\)/)
  assert.match(layoutSource, /const globalWorkspaceModeActions = computed\(\(\) =>/)
  assert.match(layoutSource, /const globalRightTitlebarActions = computed\(\(\) =>/)
  assert.match(layoutSource, /buildWorkspaceModeActions\(/)
  assert.match(layoutSource, /buildRemoteWorkspaceToolActions\(/)
  assert.match(titlebarActionsSource, /icon: 'layout-single'/)
  assert.match(titlebarActionsSource, /placement: 'center'/)
  assert.match(titlebarActionsSource, /icon: 'layout-split'/)
  assert.match(titlebarActionsSource, /icon: 'layout-browser'/)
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

test('desktop titlebar dropdown exposes skills center above runtime for remote workspaces', async () => {
  const layoutSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopLayout.vue', import.meta.url),
    'utf8',
  )

  assert.match(layoutSource, /key: 'remote-skills'/)
  assert.match(layoutSource, /label: route\.name === 'DesktopWorkspaceSkills' \? '技能中心（当前）' : '技能中心'/)
  assert.match(layoutSource, /actionOptions\.splice\(runtimeActionIndex, 0, remoteSkillsOption\)/)
  assert.match(layoutSource, /if \(key === 'remote-skills'\) \{[\s\S]*resolveRemoteSkillsWorkspaceId\(\)/)
})

test('desktop titlebar remote skills navigation prefers the current route workspace before cached fallback', async () => {
  const layoutSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopLayout.vue', import.meta.url),
    'utf8',
  )

  assert.match(layoutSource, /async function resolveRemoteSkillsWorkspaceId\(\)/)
  assert.match(layoutSource, /const routeWorkspaceId = typeof route\.params\.workspaceId === 'string' \? route\.params\.workspaceId\.trim\(\) : ''/)
  assert.match(layoutSource, /const routeWorkspace = await desktopApi\.workspaces\.get\(routeWorkspaceId\)\.catch\(\(\) => null\)/)
  assert.match(layoutSource, /if \(isRemoteToolWorkspaceCandidate\(routeWorkspace\)\) \{\s*return routeWorkspace\.workspaceId\s*\}/)
  assert.match(layoutSource, /const targetWorkspaceId = await resolveRemoteSkillsWorkspaceId\(\)/)
  assert.match(layoutSource, /void router\.push\(`\/desktop\/workspaces\/\$\{targetWorkspaceId\}\/skills`\)/)
})

test('desktop titlebar uses a more compact height token', async () => {
  const mainCssSource = await fs.readFile(
    new URL('../src/assets/main.css', import.meta.url),
    'utf8',
  )

  assert.match(mainCssSource, /--desktop-titlebar-height: 44px;/)
})
