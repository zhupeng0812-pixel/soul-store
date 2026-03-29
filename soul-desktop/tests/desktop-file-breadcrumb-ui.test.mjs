import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('breadcrumb navigator renders directory segments as buttons and files as terminal labels', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileBreadcrumbNavigator.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /defineProps<\{/)
  assert.match(source, /segments:\s*[^]*?\[\]/)
  assert.match(source, /popoverRootPath:\s*string\s*\|\s*null/)
  assert.match(source, /popoverStatus:\s*'idle'\s*\|\s*'loading'\s*\|\s*'cached'\s*\|\s*'fresh'\s*\|\s*'error'/)
  assert.match(source, /popoverOptions:\s*Record<string,\s*unknown>\[\]/)
  assert.match(source, /segment\.kind === 'dir'/)
  assert.match(source, /defineEmits<\{/)
  assert.match(source, /open-directory/)
  assert.match(source, /select-file/)
  assert.match(source, /NCascader/)
  assert.match(source, /@update:value="\(value, option\) => \{ void handleSelect\(value, option\) \}"/)
  assert.match(source, /if \(path == null\) return/)
  assert.doesNotMatch(source, /if \(!path\) return/)
  assert.match(source, /pendingSaveFailures/)
})

test('local preview pane wires shared breadcrumb navigation into workspace file navigation', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import \{ useDesktopWorkspaceContext \} from '\.\.\/workspace\/context'/)
  assert.match(source, /import DesktopFileBreadcrumbNavigator from '\.\/DesktopFileBreadcrumbNavigator\.vue'/)
  assert.match(source, /const context = useDesktopWorkspaceContext\(\)/)
  assert.match(source, /context\.fileNavigation\.registerPreviewSource\(/)
  assert.match(source, /relativePath: activeTab\.value\.filePath/)
  assert.match(source, /dirty: activeTab\.value\.dirty/)
  assert.match(source, /draft: activeTab\.value\.draft/)
  assert.match(source, /async function savePreviewInBackground\(\)/)
  assert.match(source, /async function handleOpenBreadcrumbDirectory\(path: string\)/)
  assert.match(source, /await context\.fileNavigation\.openDirectoryPopover\(path\)/)
  assert.match(source, /message\.error\(error instanceof Error \? error\.message : '加载目录失败'\)/)
  assert.match(source, /await saveFile\(\{ silent: true,\s*throwOnFailure: true \}\)/)
  assert.match(source, /saveInBackground: savePreviewInBackground/)
  assert.match(source, /context\.fileNavigation\.clearPendingSaveFailure\(targetPath\)/)
  assert.match(source, /<DesktopFileBreadcrumbNavigator[\s\S]*:segments="context\.fileNavigation\.breadcrumbSegments\.value"/)
  assert.match(source, /const breadcrumbPopoverStatus = computed\([^]*?=> \{/)
  assert.match(source, /:popover-root-path="context\.fileNavigation\.breadcrumbPopover\.value\.visible[\s\S]*\? context\.fileNavigation\.breadcrumbPopover\.value\.rootPath : null"/)
  assert.match(source, /:popover-status="breadcrumbPopoverStatus"/)
  assert.match(source, /:popover-options="context\.fileNavigation\.getPopoverOptions\(context\.fileNavigation\.breadcrumbPopover\.value\.rootPath\)"/)
  assert.match(source, /:pending-save-failures="context\.fileNavigation\.pendingSaveFailures\.value"/)
  assert.match(source, /@open-directory="\(\s*path\s*\) => \{ void handleOpenBreadcrumbDirectory\(path\) \}"/)
  assert.match(source, /@select-file="\(\s*path\s*\) => \{ void context\.fileNavigation\.openRelativePath\(path\) \}"/)
})

test('remote preview pane wires shared breadcrumb navigation and removes private file cascader state', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import \{ useDesktopWorkspaceContext \} from '\.\.\/workspace\/context'/)
  assert.match(source, /import DesktopFileBreadcrumbNavigator from '\.\/DesktopFileBreadcrumbNavigator\.vue'/)
  assert.match(source, /const context = useDesktopWorkspaceContext\(\)/)
  assert.match(source, /context\.fileNavigation\.registerPreviewSource\(/)
  assert.match(source, /relativePath: props\.entry\.relativePath/)
  assert.match(source, /dirty: isDirty\.value/)
  assert.match(source, /draft: draft\.value/)
  assert.match(source, /async function savePreviewInBackground\(\)/)
  assert.match(source, /async function handleOpenBreadcrumbDirectory\(path: string\)/)
  assert.match(source, /await context\.fileNavigation\.openDirectoryPopover\(path\)/)
  assert.match(source, /message\.error\(error instanceof Error \? error\.message : '加载目录失败'\)/)
  assert.match(source, /await saveFile\(\{ silent: true,\s*throwOnFailure: true \}\)/)
  assert.match(source, /saveInBackground: savePreviewInBackground/)
  assert.match(source, /const recoveredPendingSaveFailure = computed\(\(\) => \{/)
  assert.match(source, /const previousState = options\?\.useRemoteContentOnly\s*\?\s*\{/)
  assert.match(source, /current: current\.value,/)
  assert.match(source, /draft: draft\.value,/)
  assert.match(source, /saveConflict: saveConflict\.value,/)
  assert.match(source, /const pendingSaveFailure = options\?\.useRemoteContentOnly\s*\?\s*null\s*:\s*context\.fileNavigation\.getPendingSaveFailure\(targetPath\)/)
  assert.match(source, /draft\.value = pendingSaveFailure\?\.draftSnapshot \?\? file\.content \?\? ''/)
  assert.match(source, /if \(options\?\.useRemoteContentOnly && previousState\) \{\s*current\.value = previousState\.current\s*draft\.value = previousState\.draft\s*saveConflict\.value = previousState\.saveConflict\s*\}/)
  assert.match(source, /已恢复未保存草稿/)
  assert.match(source, /重新加载远端版本/)
  assert.match(source, /context\.fileNavigation\.clearPendingSaveFailure\(targetPath\)/)
  assert.match(source, /const reloaded = await loadFile\(\{ useRemoteContentOnly: true \}\)/)
  assert.doesNotMatch(source, /async function reloadRemoteVersion\(\) \{\s*context\.fileNavigation\.clearPendingSaveFailure\(props\.entry\?\.relativePath \|\| null\)\s*await loadFile\(\)/)
  assert.match(source, /<DesktopFileBreadcrumbNavigator/)
  assert.match(source, /:segments="context\.fileNavigation\.breadcrumbSegments\.value"/)
  assert.match(source, /const breadcrumbPopoverStatus = computed\([^]*?=> \{/)
  assert.match(source, /@open-directory="\(\s*path\s*\) => \{ void handleOpenBreadcrumbDirectory\(path\) \}"/)
  assert.match(source, /@select-file="\(\s*path\s*\) => \{ void context\.fileNavigation\.openRelativePath\(path\) \}"/)
  assert.doesNotMatch(source, /fileCascaderVisible/)
  assert.doesNotMatch(source, /handleFileCascaderLoad/)
  assert.doesNotMatch(source, /openFileCascader/)
})
