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
  assert.match(workbenchView, /if \(!isRemote\) return/)
  assert.match(workbenchView, /if \(mode === 'split'\) \{\s*remoteFileTreeCollapsed\.value = true/)

  assert.match(previewPane, /import \{ NButton, NCascader, NEmpty, NInput, NModal, NPopconfirm, NSpin, NTag, NTooltip, useMessage, type CascaderOption \} from 'naive-ui'/)
  assert.match(previewPane, /import \{ filterDefaultWorkspaceEntries, getHiddenWorkspaceRootKey \} from '\.\.\/utils\/file-tree\.mjs'/)
  assert.match(previewPane, /selectedPath\?: string \| null/)
  assert.match(previewPane, /sidebarCollapsed\?: boolean/)
  assert.match(previewPane, /onSelectEntry\?: \(entry: DesktopFileEntry \| null\) => void \| Promise<void>/)
  assert.match(previewPane, /onToggleSidebar\?: \(\) => void/)
  assert.match(previewPane, /v-if="onToggleSidebar"/)
  assert.match(previewPane, /interface RemoteFileCascaderOption extends CascaderOption/)
  assert.match(previewPane, /const fileCascaderVisible = ref\(false\)/)
  assert.match(previewPane, /const fileCascaderLoading = ref\(false\)/)
  assert.match(previewPane, /const fileCascaderOptions = ref<RemoteFileCascaderOption\[\]>\(\[\]\)/)
  assert.match(previewPane, /const FILE_CASCADER_COLUMN_WIDTH = 232/)
  assert.match(previewPane, /const fileCascaderMenuProps = \{\s*class: 'desktop-remote-preview-cascader-menu',\s*style: \{\s*maxHeight: '1000px',\s*\},\s*\} as const/)
  assert.match(previewPane, /const currentSelectedFilePath = computed\(\(\) => props\.selectedPath \|\| props\.entry\?\.relativePath \|\| null\)/)
  assert.match(previewPane, /const canShowFileCascader = computed\(\(\) => Boolean\(props\.onSelectEntry && props\.sidebarCollapsed\)\)/)
  assert.match(previewPane, /function createFileCascaderOptions\(entries: DesktopFileEntry\[\]\): RemoteFileCascaderOption\[\]/)
  assert.match(previewPane, /async function loadFileCascaderRoot\(\)/)
  assert.match(previewPane, /const rootEntries = await desktopApi\.cloud\.listFiles\(props\.instanceId\)/)
  assert.match(previewPane, /const hiddenRootKey = getHiddenWorkspaceRootKey\(rootEntries\)/)
  assert.match(previewPane, /function getFileCascaderColumnStyle\(\)/)
  assert.match(previewPane, /flex: '0 0 auto',\s*display: 'block',\s*height: 'auto',\s*maxHeight: '1000px',\s*alignSelf: 'flex-start',/)
  assert.match(previewPane, /async function handleFileCascaderLoad\(option: CascaderOption\)/)
  assert.match(previewPane, /if \(!entries\.length\) \{\s*target\.children = undefined\s*target\.isLeaf = true\s*target\.disabled = true/)
  assert.match(previewPane, /async function ensureFileCascaderPathLoaded\(targetPath: string \| null\)/)
  assert.match(previewPane, /async function handleFileCascaderShowUpdate\(show: boolean\)/)
  assert.match(previewPane, /if \(!canShowFileCascader\.value\) \{\s*fileCascaderVisible\.value = false\s*fileCascaderLoading\.value = false\s*return\s*\}/)
  assert.match(previewPane, /if \(!show\) \{\s*fileCascaderLoading\.value = false\s*return\s*\}/)
  assert.match(previewPane, /fileCascaderLoading\.value = true/)
  assert.match(previewPane, /await loadFileCascaderRoot\(\)/)
  assert.match(previewPane, /await ensureFileCascaderPathLoaded\(currentSelectedFilePath\.value\)/)
  assert.match(previewPane, /finally \{\s*fileCascaderLoading\.value = false\s*\}/)
  assert.match(previewPane, /watch\(\s*canShowFileCascader,\s*\(visible\) => \{\s*if \(!visible\) \{\s*fileCascaderVisible\.value = false\s*fileCascaderLoading\.value = false\s*\}\s*\},\s*\{ immediate: true \},\s*\)/)
  assert.match(previewPane, /async function handleFileCascaderUpdate\(_value: string \| number \| null, option: CascaderOption \| null\)/)
  assert.match(previewPane, /await props\.onSelectEntry\?\.\(createFileEntryFromCascaderOption\(target\)\)/)
  assert.match(previewPane, /fileCascaderVisible\.value = false/)
  assert.match(previewPane, /function handleFileCascaderTriggerClick\(\) \{\s*if \(props\.bridgeConnected === false \|\| !canShowFileCascader\.value\) return\s*void handleFileCascaderShowUpdate\(!fileCascaderVisible\.value\)\s*\}/)
  assert.match(previewPane, /class="desktop-remote-preview-cascader-trigger relative shrink-0"/)
  assert.match(previewPane, /class="desktop-remote-chat-toolbar-button desktop-remote-preview-cascader-button inline-flex h-8 w-8 items-center justify-center rounded-\[10px\]"/)
  assert.match(previewPane, /DesktopIcon[\s\S]*name="menu"[\s\S]*class="desktop-remote-preview-cascader__icon"[\s\S]*:size="16"/)
  assert.match(previewPane, /<NCascader[\s\S]*class="desktop-remote-preview-cascader-anchor"/)
  assert.match(previewPane, /remote/)
  assert.match(previewPane, /check-strategy="child"/)
  assert.match(previewPane, /:virtual-scroll="false"/)
  assert.match(previewPane, /:options="fileCascaderOptions"/)
  assert.match(previewPane, /:value="currentSelectedFilePath"/)
  assert.match(previewPane, /:menu-props="fileCascaderMenuProps"/)
  assert.match(previewPane, /:on-load="handleFileCascaderLoad"/)
  assert.match(previewPane, /:get-column-style="getFileCascaderColumnStyle"/)
  assert.match(previewPane, /@update:show="\(\s*value\s*\) => \{ void handleFileCascaderShowUpdate\(value\) \}"/)
  assert.match(previewPane, /@update:value="\(\s*value,\s*option\s*\) => \{ void handleFileCascaderUpdate\(value, option\) \}"/)
  assert.match(previewPane, /<template #empty>/)
  assert.match(previewPane, /v-if="fileCascaderLoading"/)
  assert.match(previewPane, /加载文件中…/)
  assert.match(previewPane, /暂无文件/)
  assert.match(previewPane, /:deep\(\.desktop-remote-preview-cascader-trigger\)/)
  assert.match(previewPane, /:deep\(\.desktop-remote-preview-cascader-button\)/)
  assert.match(previewPane, /:deep\(\.desktop-remote-preview-cascader-anchor\)/)
  assert.match(previewPane, /:deep\(\.desktop-remote-preview-cascader-trigger-spinner\)/)
  assert.match(previewPane, /:global\(\.desktop-remote-preview-cascader-menu \.desktop-remote-preview-cascader-empty-state\)/)
  assert.match(previewPane, /:global\(\.desktop-remote-preview-cascader-menu \.n-cascader-submenu\)/)
  assert.match(previewPane, /:global\(\.desktop-remote-preview-cascader-menu\) \{\s*max-height: 1000px;/)
  assert.match(previewPane, /:global\(\.desktop-remote-preview-cascader-menu \.n-cascader-submenu \.n-scrollbar-content\)/)
  assert.match(previewPane, /height: fit-content !important;/)
  assert.match(previewPane, /overflow-y: auto !important;/)
  assert.match(previewPane, /background: transparent !important;/)
  assert.match(previewPane, /gap: 8px;/)
  assert.match(previewPane, /background: var\(--desktop-panel-strong\);/)
  assert.match(previewPane, /box-shadow: var\(--desktop-shadow-strong\);/)
  assert.match(previewPane, /:global\(\.desktop-remote-preview-cascader-menu \.n-cascader-submenu:not\(:first-child\)\) \{\s*border-left: 0;/)
  assert.match(previewPane, /:deep\(\.desktop-remote-preview-cascader-anchor \.n-base-selection\) \{[\s\S]*visibility: hidden !important;[\s\S]*pointer-events: none !important;/)
  assert.match(previewPane, /:deep\(\.desktop-remote-preview-cascader-anchor \.n-base-selection__border\),[\s\S]*:deep\(\.desktop-remote-preview-cascader-anchor \.n-base-selection-input\) \{[\s\S]*visibility: hidden !important;[\s\S]*pointer-events: none !important;/)
  assert.match(previewPane, /max-height: 1000px;/)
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
