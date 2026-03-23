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
  assert.match(workbenchView, /:sidebar-collapsed="canToggleRemoteFileTree \? remoteFileTreeCollapsed : false"/)
  assert.match(workbenchView, /:on-toggle-sidebar="canToggleRemoteFileTree \? toggleRemoteFileTree : undefined"/)
  assert.match(workbenchView, /if \(!isRemote\) return/)
  assert.match(workbenchView, /if \(mode === 'split'\) \{\s*remoteFileTreeCollapsed\.value = true/)

  assert.match(previewPane, /sidebarCollapsed\?: boolean/)
  assert.match(previewPane, /onToggleSidebar\?: \(\) => void/)
  assert.match(previewPane, /v-if="onToggleSidebar"/)
  assert.match(previewPane, /desktop-remote-chat-toolbar-button inline-flex h-8 w-8 items-center justify-center rounded-\[10px\]/)
  assert.match(previewPane, /DesktopIcon :name="sidebarCollapsed \? 'sidebar-open' : 'sidebar-close'"/)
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
