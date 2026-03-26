import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop embedded browser pane uses a sandboxed webview with browser controls', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopEmbeddedBrowserPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import \{\s*isEmbeddedBrowserBlankUrl,\s*normalizeSafeEmbeddedBrowserUrl,\s*\} from '\.\.\/\.\.\/\.\.\/shared\/external-links\.mjs'/)
  assert.match(source, /const EMBEDDED_BROWSER_PARTITION = 'persist:soul-embedded-browser'/)
  assert.match(source, /const DEFAULT_EMBEDDED_BROWSER_URL = 'https:\/\/www\.bing\.com\/'/)
  assert.match(source, /sidebarCollapsed\?: boolean/)
  assert.match(source, /onToggleSidebar\?: \(\) => void/)
  assert.match(source, /interface DesktopWebviewElement extends HTMLElement/)
  assert.match(source, /loadURL: \(targetUrl: string\) => Promise<void> \| void/)
  assert.match(source, /const surfaceRef = ref<HTMLElement \| null>\(null\)/)
  assert.match(source, /let surfaceResizeObserver: ResizeObserver \| null = null/)
  assert.match(source, /let scheduledNavigationFrame: number \| null = null/)
  assert.match(source, /const webviewStyle = computed\(\(\) => \(\{/)
  assert.match(source, /const hasStableSurfaceSize = computed\(\(\) => surfaceWidth\.value > 0 && surfaceHeight\.value > 0\)/)
  assert.match(source, /const currentUrl = ref\(DEFAULT_EMBEDDED_BROWSER_URL\)/)
  assert.match(source, /const addressInput = ref\(DEFAULT_EMBEDDED_BROWSER_URL\)/)
  assert.match(source, /const webviewReady = ref\(false\)/)
  assert.match(source, /width: surfaceWidth\.value > 0 \? `\$\{surfaceWidth\.value\}px` : '100%'/)
  assert.match(source, /height: surfaceHeight\.value > 0 \? `\$\{surfaceHeight\.value\}px` : '100%'/)
  assert.match(source, /function syncSurfaceSize\(target: HTMLElement \| null = surfaceRef\.value\)/)
  assert.match(source, /function isAbortedNavigationError\(error: unknown\)/)
  assert.match(source, /await target\.loadURL\(targetUrl\)/)
  assert.match(source, /if \(!webviewReady\.value\) \{\s*pendingNavigationUrl\.value = targetUrl\s*return\s*\}/)
  assert.match(source, /if \(options\?\.suppressAborted !== false && isAbortedNavigationError\(error\)\) \{/)
  assert.match(source, /console\.error\('Unexpected error while loading URL', error\)/)
  assert.match(source, /function schedulePendingNavigation\(target: DesktopWebviewElement \| null = webviewRef\.value\)/)
  assert.match(source, /if \(!target \|\| !hasStableSurfaceSize\.value \|\| !webviewReady\.value\) \{/)
  assert.match(source, /scheduledNavigationFrame = window\.requestAnimationFrame\(\(\) => \{/)
  assert.match(source, /void loadUrlIntoWebview\(target, nextTarget\)/)
  assert.match(source, /did-start-loading/)
  assert.match(source, /did-stop-loading/)
  assert.match(source, /did-navigate/)
  assert.match(source, /page-title-updated/)
  assert.match(source, /did-fail-load/)
  assert.match(source, /webviewReady\.value = true/)
  assert.match(source, /void loadUrlIntoWebview\(target, safeUrl\)/)
  assert.match(source, /desktopApi\.app\.openExternal\(currentUrl\.value\)/)
  assert.match(source, /placeholder="输入网址，默认补全 https:\/\/"/)
  assert.match(source, /v-if="props\.onToggleSidebar"/)
  assert.match(source, /DesktopIcon :name="props\.sidebarCollapsed \? 'sidebar-open' : 'sidebar-close'"/)
  assert.match(source, /DesktopIcon name="arrow-left"/)
  assert.match(source, /DesktopIcon name="arrow-right"/)
  assert.match(source, /desktop-embedded-browser-pane flex min-h-0 flex-1 self-stretch flex-col overflow-hidden/)
  assert.match(source, /desktop-embedded-browser-content flex min-h-0 flex-1 overflow-hidden/)
  assert.match(source, /surfaceResizeObserver = new ResizeObserver\(\(\) => \{/)
  assert.match(source, /surfaceResizeObserver\.observe\(next\)/)
  assert.match(source, /schedulePendingNavigation\(next\)/)
  assert.match(source, /schedulePendingNavigation\(\)/)
  assert.match(source, /normalizeSafeEmbeddedBrowserUrl\(props\.initialUrl \|\| DEFAULT_EMBEDDED_BROWSER_URL\)/)
  assert.doesNotMatch(source, /\.desktop-embedded-browser-webview \{[\s\S]*display: block;/)
  assert.match(source, /\.desktop-embedded-browser-webview \{[\s\S]*flex: 1 1 auto;[\s\S]*min-height: 0;/)
  assert.match(source, /<webview/)
  assert.match(source, /:src="BLANK_EMBEDDED_BROWSER_URL"/)
  assert.match(source, /:style="webviewStyle"/)
  assert.match(source, /:partition="EMBEDDED_BROWSER_PARTITION"/)
  assert.match(source, /allowpopups="false"/)
})

test('embedded browser preserves pending navigation until the target URL is actually loaded', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopEmbeddedBrowserPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const handleStopLoading = \(\) => \{\s*loading\.value = false\s*syncNavigationState\(target\)\s*const pendingUrl = normalizeSafeEmbeddedBrowserUrl\(pendingNavigationUrl\.value \|\| ''\)/)
  assert.match(source, /const currentTargetUrl =\s*normalizeSafeEmbeddedBrowserUrl\(target\.getURL\(\) \|\| BLANK_EMBEDDED_BROWSER_URL\)\s*\|\|\s*BLANK_EMBEDDED_BROWSER_URL/)
  assert.match(source, /if \(pendingUrl && pendingUrl !== currentTargetUrl\) \{\s*schedulePendingNavigation\(target\)\s*return\s*\}\s*pendingNavigationUrl\.value = null/)
  assert.match(source, /const failedUrl = normalizeSafeEmbeddedBrowserUrl\(event\.validatedURL \|\| ''\)/)
  assert.match(source, /if \(failedUrl && pendingUrl && failedUrl === pendingUrl\) \{\s*pendingNavigationUrl\.value = null\s*\}/)
})

test('electron main enables webview and hardens embedded browser guests', async () => {
  const source = await fs.readFile(
    new URL('../electron/main.mjs', import.meta.url),
    'utf8',
  )

  assert.match(source, /import \{ app, BrowserWindow, clipboard, dialog, ipcMain, session, shell \} from 'electron'/)
  assert.match(source, /normalizeSafeEmbeddedBrowserUrl/)
  assert.match(source, /const EMBEDDED_BROWSER_PARTITION = 'persist:soul-embedded-browser'/)
  assert.match(source, /function configureEmbeddedBrowserSession\(\)/)
  assert.match(source, /session\.fromPartition\(EMBEDDED_BROWSER_PARTITION\)/)
  assert.match(source, /setPermissionCheckHandler\(\(\) => false\)/)
  assert.match(source, /setPermissionRequestHandler\(/)
  assert.match(source, /function registerEmbeddedBrowserGuestGuards\(\)/)
  assert.match(source, /app\.on\('web-contents-created', \(_event, contents\) => \{/)
  assert.match(source, /if \(contents\.getType\(\) !== 'webview'\)/)
  assert.match(source, /contents\.setWindowOpenHandler\(\(\{ url \}\) => \{/)
  assert.match(source, /const safeUrl = normalizeSafeEmbeddedBrowserUrl\(url, contents\.getURL\(\)\)/)
  assert.match(source, /void contents\.loadURL\(safeUrl\)\.catch\(\(error\) => \{/)
  assert.match(source, /rewritten-webview-window-open/)
  assert.match(source, /window\.webContents\.on\('will-attach-webview', \(event, webPreferences, params\) => \{/)
  assert.match(source, /params\.partition = EMBEDDED_BROWSER_PARTITION/)
  assert.match(source, /params\.allowpopups = 'false'/)
  assert.match(source, /webPreferences\.nodeIntegration = false/)
  assert.match(source, /webPreferences\.contextIsolation = true/)
  assert.match(source, /webPreferences\.sandbox = true/)
  assert.match(source, /webviewTag: true/)
})

test('cloud manager keeps remote file helpers active after the last block comment', async () => {
  const source = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )

  const lastBlockCommentEnd = source.lastIndexOf('*/')
  assert.ok(lastBlockCommentEnd >= 0, 'expected a block comment end marker in cloud-manager')
  assert.ok(
    source.indexOf('async function readRemoteFileImpl', lastBlockCommentEnd) > lastBlockCommentEnd,
    'readRemoteFileImpl should stay in active code after the last block comment',
  )
  assert.ok(
    source.indexOf('async function writeRemoteFileImpl', lastBlockCommentEnd) > lastBlockCommentEnd,
    'writeRemoteFileImpl should stay in active code after the last block comment',
  )
})

test('file preview panes persist and render embedded browser mode', async () => {
  const localPreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )
  const remotePreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )
  const filesViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )
  const viteSource = await fs.readFile(
    new URL('../vite.config.ts', import.meta.url),
    'utf8',
  )
  const envSource = await fs.readFile(
    new URL('../env.d.ts', import.meta.url),
    'utf8',
  )

  assert.match(viteSource, /isCustomElement: \(tag\) => tag === 'webview'/)
  assert.match(envSource, /interface HTMLElementTagNameMap \{\s*webview: HTMLElement\s*\}/)
  assert.match(envSource, /interface GlobalComponents \{\s*webview: any\s*\}/)

  assert.match(localPreviewSource, /import DesktopEmbeddedBrowserPane from '\.\/DesktopEmbeddedBrowserPane\.vue'/)
  assert.match(localPreviewSource, /const previewMode = ref<'file' \| 'browser'>\('file'\)/)
  assert.match(localPreviewSource, /const browserPaneMounted = ref\(false\)/)
  assert.match(localPreviewSource, /const browserUrl = ref<string \| null>\(null\)/)
  assert.match(localPreviewSource, /filePreviewMode: previewMode\.value/)
  assert.match(localPreviewSource, /lastBrowserUrl: browserUrl\.value/)
  assert.match(localPreviewSource, /browserPaneMounted\.value = true/)
  assert.match(localPreviewSource, /<DesktopEmbeddedBrowserPane[\s\S]*v-if="browserPaneMounted"[\s\S]*v-show="isBrowserMode"[\s\S]*@close="closeEmbeddedBrowser"[\s\S]*@state-change="handleBrowserStateChange"/)
  assert.match(localPreviewSource, /<div v-show="!isBrowserMode" class="flex min-h-0 flex-1 flex-col overflow-hidden">/)
  assert.match(localPreviewSource, /aria-label="打开浏览器"/)
  assert.match(localPreviewSource, /DesktopIcon name="chrome"/)
  assert.match(localPreviewSource, /打开浏览器/)

  assert.match(remotePreviewSource, /import DesktopEmbeddedBrowserPane from '\.\/DesktopEmbeddedBrowserPane\.vue'/)
  assert.match(remotePreviewSource, /workspaceState\?: DesktopWorkspaceViewState \| null/)
  assert.match(remotePreviewSource, /\(e: 'state-change', patch: Partial<DesktopWorkspaceViewState>\): void/)
  assert.match(remotePreviewSource, /const previewMode = ref<'file' \| 'browser'>\('file'\)/)
  assert.match(remotePreviewSource, /const browserPaneMounted = ref\(false\)/)
  assert.match(remotePreviewSource, /filePreviewMode: previewMode\.value/)
  assert.match(remotePreviewSource, /browserPaneMounted\.value = true/)
  assert.match(remotePreviewSource, /<DesktopEmbeddedBrowserPane[\s\S]*v-if="browserPaneMounted"[\s\S]*v-show="isBrowserMode"[\s\S]*:sidebar-collapsed="sidebarCollapsed"[\s\S]*:on-toggle-sidebar="onToggleSidebar"[\s\S]*@close="closeEmbeddedBrowser"[\s\S]*@state-change="handleBrowserStateChange"/)
  assert.match(remotePreviewSource, /<div v-show="!isBrowserMode" class="flex min-h-0 flex-1 flex-col overflow-hidden">/)
  assert.match(remotePreviewSource, /aria-label="打开浏览器"/)
  assert.match(remotePreviewSource, /DesktopIcon name="chrome"/)
  assert.match(remotePreviewSource, /打开浏览器/)

  assert.match(filesViewSource, /:workspace-state="context\.workspaceState\.value"/)
  assert.match(filesViewSource, /@state-change="context\.updatePreviewState"/)
  assert.match(workbenchViewSource, /:workspace-state="context\.workspaceState\.value"/)
  assert.match(workbenchViewSource, /@state-change="context\.updatePreviewState"/)
})
