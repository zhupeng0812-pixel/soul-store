import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote preview pane mounts ONLYOFFICE inline editor for office documents', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import DesktopRemoteOfficeEditor from '\.\/DesktopRemoteOfficeEditor\.vue'/)
  assert.match(source, /\/\\\.\(doc\|docx\|wps\|wpt\|xls\|xlsx\|xlsm\|xlsb\|ods\|csv\|et\|ett\|ppt\|pptx\|dps\|dpt\)\$\/i/)
  assert.match(source, /<DesktopRemoteOfficeEditor[\s\S]*:instance-id="instanceId"/)
  assert.match(source, /v-else-if="isOfficeDocumentSelected"/)
})

test('remote office editor loads config before falling back to desktop app', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteOfficeEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const REMOTE_OFFICE_RETRY_ATTEMPTS = 2/)
  assert.match(source, /const REMOTE_OFFICE_RETRY_DELAY_MS = 450/)
  assert.match(source, /async function runRemoteOfficeRequestWithRetry<[^>]+>\(/)
  assert.match(source, /console\.warn\('\[desktop-onlyoffice\] remote\.retry'/)
  assert.match(source, /await wait\(REMOTE_OFFICE_RETRY_DELAY_MS\)/)
  assert.match(source, /runRemoteOfficeRequestWithRetry\(\s*'config'/)
  assert.match(source, /desktopApi\.cloud\.getRemoteOfficeConfig\(/)
  assert.match(source, /desktopApi\.cloud\.forceSaveOfficeDocument\(/)
  assert.match(source, /desktopApi\.app\.sendSaveShortcut\(/)
  assert.match(source, /new docsApi\.DocEditor\(editorHostId, createEditorConfig\(loadToken\)\)/)
  assert.match(source, /ONLYOFFICE 在线编辑/)
  assert.match(source, /用桌面版打开/)
  assert.match(source, /defineExpose\(\{\s*save,\s*triggerSaveShortcut,\s*\}\)/)
})

test('remote office editor downgrades to fallback when manual save loses remote access', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteOfficeEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /normalizeDesktopErrorMessage/)
  assert.match(source, /isFatalRemoteWorkspaceError/)
  assert.match(source, /function handleFatalRemoteOfficeSaveError\(/)
  assert.match(source, /destroyEditor\(\)/)
  assert.match(source, /editorSurfaceVisible\.value = false/)
  assert.match(source, /fallbackReason\.value =[\s\S]*已退出在线编辑/)
  assert.match(source, /async function save\(\): Promise<DesktopRemoteOfficeForceSaveResult \| null> \{/)
  assert.match(source, /runRemoteOfficeRequestWithRetry\(\s*'save'/)
  assert.match(source, /catch \(error\) \{\s*if \(isFatalRemoteWorkspaceError\(error\)\) \{\s*handleFatalRemoteOfficeSaveError\(error\)\s*return null\s*\}\s*throw error\s*\}/)
})

test('remote office editor renders host before marking online', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteOfficeEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const editorSurfaceVisible = ref\(false\)/)
  assert.match(source, /const isCsvDocument = computed\(\(\) =>/)
  assert.match(source, /editorSurfaceVisible\.value = true[\s\S]*await nextTick\(\)[\s\S]*await mountEditor/)
  assert.match(source, /v-if="editorSurfaceVisible"/)
  assert.match(source, /onDocumentReady:/)
  assert.match(source, /if \(isCsvDocument\.value\) \{/)
  assert.match(source, /markEditorReady\(loadToken, 'app'\)/)
  assert.match(source, /markEditorReady\(loadToken, 'document'\)/)
})

test('electron main imports remote office config handler directly', async () => {
  const mainSource = await fs.readFile(
    new URL('../electron/main.mjs', import.meta.url),
    'utf8',
  )
  const preloadSource = await fs.readFile(
    new URL('../electron/preload.mjs', import.meta.url),
    'utf8',
  )
  const desktopApiSource = await fs.readFile(
    new URL('../src/desktop/api/desktop.ts', import.meta.url),
    'utf8',
  )

  assert.match(mainSource, /getRemoteOfficeConfig,/)
  assert.match(mainSource, /forceSaveRemoteOfficeDocument,/)
  assert.match(mainSource, /desktop:cloud:force-save-office-document/)
  assert.match(mainSource, /desktop:app:send-save-shortcut/)
  assert.doesNotMatch(mainSource, /cloudManagerModule\.getRemoteOfficeConfig/)
  assert.match(preloadSource, /forceSaveOfficeDocument: \(instanceId, relativePath, payload\) => ipcRenderer\.invoke\('desktop:cloud:force-save-office-document', instanceId, relativePath, payload\)/)
  assert.match(preloadSource, /sendSaveShortcut: \(\) => ipcRenderer\.invoke\('desktop:app:send-save-shortcut'\)/)
  assert.match(desktopApiSource, /requireCloudMethod\('forceSaveOfficeDocument'\)\(instanceId, relativePath, toPlainJson\(payload \|\| \{\}\)\)/)
  assert.match(desktopApiSource, /sendSaveShortcut: \(\) => bridge\(\)\.app\.sendSaveShortcut\(\)/)
})

test('workspace file views no longer auto-launch desktop ONLYOFFICE on selection', async () => {
  const filesView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(filesView, /async function handleSelected\(entry:[\s\S]*context\.updateSelectedEntry\(entry\)[\s\S]*\}/)
  assert.doesNotMatch(filesView, /const session = await desktopApi\.cloud\.openOfficeDocument\(/)
  assert.match(workbenchView, /async function handleSelected\(entry:[\s\S]*context\.updateSelectedEntry\(entry\)[\s\S]*\}/)
  assert.doesNotMatch(workbenchView, /const session = await desktopApi\.cloud\.openOfficeDocument\(/)
})

test('remote files view can collapse the Remote Files tree from the editor side', async () => {
  const routerSource = await fs.readFile(
    new URL('../src/router/index.ts', import.meta.url),
    'utf8',
  )
  const workbenchView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )
  const previewPane = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(routerSource, /name: 'DesktopWorkspaceFiles'[\s\S]*DesktopWorkspaceWorkbenchView\.vue/)
  assert.match(workbenchView, /const remoteFileTreeCollapsed = ref\(false\)/)
  assert.match(workbenchView, /const canToggleRemoteFileTree = computed\(/)
  assert.match(workbenchView, /const showFileTreePane = computed\(\(\) => activeMode\.value !== 'chat'\)/)
  assert.match(
    workbenchView,
    /const canToggleRemoteFileTree = computed\(\s*\(\) => context\.isRemoteWorkspace\.value && activeMode\.value !== 'chat',\s*\)/,
  )
  assert.match(workbenchView, /const remoteFilePaneGridStyle = computed\(\(\) => \(\{/)
  assert.match(workbenchView, /const FILE_SIDEBAR_DEFAULT_WIDTH = 184/)
  assert.match(workbenchView, /const showFileSidebarDivider = computed\(/)
  assert.match(
    workbenchView,
    /showRemoteFileTree\.value[\s\S]*showFileSidebarDivider\.value[\s\S]*`\$\{fileSidebarWidth\.value\}px \$\{FILE_SIDEBAR_DIVIDER_WIDTH\}px minmax\(0,1fr\)`[\s\S]*`\$\{fileSidebarWidth\.value\}px minmax\(0,1fr\)`/,
  )
  assert.match(workbenchView, /function toggleRemoteFileTree\(\)/)
  assert.match(workbenchView, /function runWithVisibleRemoteFileTree\(/)
  assert.match(workbenchView, /const showRemoteFileTree = computed\(\(\) => showFileTreePane\.value && !remoteFileTreeCollapsed\.value\)/)
  assert.match(workbenchView, /v-if="showRemoteFileTree"/)
  assert.match(workbenchView, /:selected-path="context\.selectedPath\.value"/)
  assert.match(workbenchView, /:on-select-entry="handleSelected"/)
  assert.match(workbenchView, /:sidebar-collapsed="canToggleRemoteFileTree \? remoteFileTreeCollapsed : false"/)
  assert.match(workbenchView, /:on-toggle-sidebar="canToggleRemoteFileTree \? toggleRemoteFileTree : undefined"/)
  assert.match(workbenchView, /if \(!context\.isRemoteWorkspace\.value\) return/)

  assert.match(previewPane, /import \{ NButton, NEmpty, NInput, NModal, NPopconfirm, NSpin, NTag, NTooltip, useMessage \} from 'naive-ui'/)
  assert.match(previewPane, /import \{ useDesktopWorkspaceContext \} from '\.\.\/workspace\/context'/)
  assert.match(previewPane, /import DesktopFileBreadcrumbNavigator from '\.\/DesktopFileBreadcrumbNavigator\.vue'/)
  assert.match(previewPane, /selectedPath\?: string \| null/)
  assert.match(previewPane, /sidebarCollapsed\?: boolean/)
  assert.match(previewPane, /onSelectEntry\?: \(entry: DesktopFileEntry \| null\) => void \| Promise<void>/)
  assert.match(previewPane, /onToggleSidebar\?: \(\) => void/)
  assert.match(previewPane, /v-if="onToggleSidebar"/)
  assert.match(previewPane, /const context = useDesktopWorkspaceContext\(\)/)
  assert.match(previewPane, /context\.fileNavigation\.registerPreviewSource\(/)
  assert.match(previewPane, /relativePath: props\.entry\.relativePath/)
  assert.match(previewPane, /dirty: isDirty\.value/)
  assert.match(previewPane, /draft: draft\.value/)
  assert.match(previewPane, /async function savePreviewInBackground\(\)/)
  assert.match(previewPane, /async function handleOpenBreadcrumbDirectory\(path: string\)/)
  assert.match(previewPane, /await context\.fileNavigation\.openDirectoryPopover\(path\)/)
  assert.match(previewPane, /message\.error\(error instanceof Error \? error\.message : '加载目录失败'\)/)
  assert.match(previewPane, /await saveFile\(\{ silent: true,\s*throwOnFailure: true \}\)/)
  assert.match(previewPane, /saveInBackground: savePreviewInBackground/)
  assert.match(previewPane, /const recoveredPendingSaveFailure = computed\(\(\) => \{/)
  assert.match(previewPane, /if \(!targetPath \|\| !isTextLike\.value \|\| saveConflict\.value\) return null/)
  assert.match(previewPane, /const previousState = options\?\.useRemoteContentOnly\s*\?\s*\{/)
  assert.match(previewPane, /current: current\.value,/)
  assert.match(previewPane, /draft: draft\.value,/)
  assert.match(previewPane, /saveConflict: saveConflict\.value,/)
  assert.match(previewPane, /const pendingSaveFailure = options\?\.useRemoteContentOnly\s*\?\s*null\s*:\s*context\.fileNavigation\.getPendingSaveFailure\(targetPath\)/)
  assert.match(previewPane, /draft\.value = pendingSaveFailure\?\.draftSnapshot \?\? file\.content \?\? ''/)
  assert.match(previewPane, /if \(options\?\.useRemoteContentOnly && previousState\) \{\s*current\.value = previousState\.current\s*draft\.value = previousState\.draft\s*saveConflict\.value = previousState\.saveConflict\s*\}/)
  assert.match(previewPane, /已恢复未保存草稿。当前编辑区显示的是上次后台保存失败时保留的本地草稿。/)
  assert.match(previewPane, /const failureMessage = options\?\.silent[\s\S]*'当前文件在远端已更新，已阻止自动保存'[\s\S]*'远程文件已在其他位置更新，请先处理冲突'/)
  assert.match(previewPane, /if \(String\(props\.entry\?\.relativePath \|\| ''\) === targetPath\) \{\s*saveConflict\.value = result\s*\}/)
  assert.match(previewPane, /if \(String\(props\.entry\?\.relativePath \|\| ''\) === targetPath\) \{\s*saveConflict\.value = null/)
  assert.match(previewPane, /context\.fileNavigation\.clearPendingSaveFailure\(targetPath\)/)
  assert.match(previewPane, /async function loadFile\(options\?: \{ useRemoteContentOnly\?: boolean \}\)/)
  assert.match(previewPane, /async function reloadRemoteVersion\(\) \{[\s\S]*const reloaded = await loadFile\(\{ useRemoteContentOnly: true \}\)[\s\S]*if \(!reloaded \|\| !targetPath \|\| String\(props\.entry\?\.relativePath \|\| ''\) !== targetPath\) return[\s\S]*context\.fileNavigation\.clearPendingSaveFailure\(targetPath\)/)
  assert.doesNotMatch(previewPane, /async function reloadRemoteVersion\(\) \{\s*context\.fileNavigation\.clearPendingSaveFailure\(props\.entry\?\.relativePath \|\| null\)\s*await loadFile\(\)/)
  assert.match(previewPane, /const breadcrumbPopoverStatus = computed\([^]*?=> \{/)
  assert.match(previewPane, /<DesktopFileBreadcrumbNavigator[\s\S]*:segments="context\.fileNavigation\.breadcrumbSegments\.value"/)
  assert.match(previewPane, /:popover-root-path="context\.fileNavigation\.breadcrumbPopover\.value\.visible[\s\S]*\? context\.fileNavigation\.breadcrumbPopover\.value\.rootPath : null"/)
  assert.match(previewPane, /:popover-status="breadcrumbPopoverStatus"/)
  assert.match(previewPane, /:popover-options="context\.fileNavigation\.getPopoverOptions\(context\.fileNavigation\.breadcrumbPopover\.value\.rootPath\)"/)
  assert.match(previewPane, /:pending-save-failures="context\.fileNavigation\.pendingSaveFailures\.value"/)
  assert.match(previewPane, /@open-directory="\(\s*path\s*\) => \{ void handleOpenBreadcrumbDirectory\(path\) \}"/)
  assert.match(previewPane, /@select-file="\(\s*path\s*\) => \{ void context\.fileNavigation\.openRelativePath\(path\) \}"/)
  assert.match(previewPane, /DesktopIcon :name="sidebarCollapsed \? 'sidebar-open' : 'sidebar-close'"/)
  assert.doesNotMatch(previewPane, /RemoteFileCascaderOption/)
  assert.doesNotMatch(previewPane, /fileCascaderVisible/)
  assert.doesNotMatch(previewPane, /fileCascaderLoading/)
  assert.doesNotMatch(previewPane, /fileCascaderOptions/)
  assert.doesNotMatch(previewPane, /hiddenFileCascaderRootKey/)
  assert.doesNotMatch(previewPane, /fileCascaderTriggerRef/)
  assert.doesNotMatch(previewPane, /FILE_CASCADER_COLUMN_WIDTH/)
  assert.doesNotMatch(previewPane, /fileCascaderMenuProps/)
  assert.doesNotMatch(previewPane, /handleFileCascaderLoad/)
  assert.doesNotMatch(previewPane, /ensureFileCascaderPathLoaded/)
  assert.doesNotMatch(previewPane, /closeFileCascader/)
  assert.doesNotMatch(previewPane, /openFileCascader/)
  assert.doesNotMatch(previewPane, /handleFileCascaderUpdate/)
  assert.doesNotMatch(previewPane, /handleFileCascaderTriggerClick/)
  assert.doesNotMatch(previewPane, /handleWindowPointerDown/)
  assert.doesNotMatch(previewPane, /<NCascader/)
  assert.doesNotMatch(previewPane, /--n-menu-height/)
  assert.match(previewPane, /DesktopIcon :name="sidebarCollapsed \? 'sidebar-open' : 'sidebar-close'"/)
  assert.doesNotMatch(previewPane, /DesktopRemoteFileTree/)
  assert.doesNotMatch(previewPane, /<NPopover/)
  assert.doesNotMatch(previewPane, /Remote Editor/)
  assert.doesNotMatch(previewPane, /Remote Preview/)
})

test('remote preview pane delegates office save to ONLYOFFICE editor before switching files', async () => {
  const previewPane = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(previewPane, /const officeEditorRef = ref</)
  assert.match(previewPane, /if \(props\.entry && isOfficeDocumentSelected\.value\) \{/)
  assert.match(previewPane, /const result = await officeEditorRef\.value\?\.save\?\.\(\)/)
  assert.match(previewPane, /async function handleToolbarSave\(\)/)
  assert.match(previewPane, /const triggered = await officeEditorRef\.value\?\.triggerSaveShortcut\?\.\(\)/)
  assert.match(previewPane, /shouldBypassSilentRemoteOfficeSaveError\(/)
  assert.match(previewPane, /if \(shouldBypassSilentRemoteOfficeSaveError\(error, options\)\) \{\s*return true\s*\}/)
  assert.match(previewPane, /if \(isTextLike\.value \|\| isOfficeDocumentSelected\.value\) \{/)
  assert.match(previewPane, /@click="\(\) => \{ void handleToolbarSave\(\) \}"/)
  assert.match(previewPane, /<DesktopIcon name="save" :size="14" \/>/)
  assert.match(previewPane, /<DesktopRemoteOfficeEditor[\s\S]*ref="officeEditorRef"/)
})

test('desktop office sync manager supports spreadsheets, csv, and presentations', async () => {
  const source = await fs.readFile(
    new URL('../electron/office-sync-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(source, /const OFFICE_DOCUMENT_PATTERN = \/\\\.\(doc\|docx\|wps\|wpt\|xls\|xlsx\|xlsm\|xlsb\|ods\|csv\|et\|ett\|ppt\|pptx\|dps\|dpt\)\$\/i/)
})
