<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { NButton, NInput, NTooltip, useMessage } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import type {
  DesktopEmbeddedBrowserPageStructureSnapshot,
  DesktopEmbeddedBrowserQuotePayload,
  DesktopWorkspaceBrowserQuoteKind,
} from '../types'
import { resolveViewportContextMenuPosition } from '../utils/context-menu-position.mjs'
import DesktopIcon from './DesktopIcon.vue'
import DesktopOverflowTooltip from './DesktopOverflowTooltip.vue'
import {
  isEmbeddedBrowserBlankUrl,
  normalizeSafeEmbeddedBrowserUrl,
} from '../../../shared/external-links.mjs'

const BLANK_EMBEDDED_BROWSER_URL = 'about:blank'
const DEFAULT_EMBEDDED_BROWSER_URL = 'https://www.bing.com/'
const EMBEDDED_BROWSER_PARTITION = 'persist:soul-embedded-browser'
const EMBEDDED_BROWSER_ABORTED_ERROR = -3

interface DesktopEmbeddedBrowserStatePatch {
  lastBrowserUrl: string | null
  lastBrowserTitle: string | null
}

interface DesktopWebviewElement extends HTMLElement {
  canGoBack: () => boolean
  canGoForward: () => boolean
  executeJavaScript: (code: string, userGesture?: boolean) => Promise<unknown>
  getTitle: () => string
  getURL: () => string
  goBack: () => void
  goForward: () => void
  isLoading: () => boolean
  loadURL: (targetUrl: string) => Promise<void> | void
  reload: () => void
  stop: () => void
}

interface DesktopWebviewContextMenuParams {
  x: number
  y: number
  pageURL?: string
  linkURL?: string
  linkText?: string
  srcURL?: string
  mediaType?: string
  hasImageContents?: boolean
  isEditable?: boolean
  selectionText?: string
  titleText?: string
  altText?: string
}

interface DesktopWebviewContextMenuEvent extends Event {
  params?: DesktopWebviewContextMenuParams
}

interface DesktopWebviewNavigationEvent extends Event {
  url?: string
}

interface DesktopWebviewTitleEvent extends Event {
  title?: string
}

interface DesktopWebviewFailLoadEvent extends Event {
  errorCode?: number
  errorDescription?: string
  validatedURL?: string
}

const props = defineProps<{
  initialUrl?: string | null
  initialTitle?: string | null
  quoteEnabled?: boolean
  sidebarCollapsed?: boolean
  onToggleSidebar?: () => void
}>()

const emit = defineEmits<{
  (e: 'close'): void
  (e: 'state-change', patch: DesktopEmbeddedBrowserStatePatch): void
  (e: 'quote-browser', payload: DesktopEmbeddedBrowserQuotePayload): void
  (e: 'continue-browser', payload: DesktopEmbeddedBrowserQuotePayload): void
}>()

const message = useMessage()
const webviewRef = ref<DesktopWebviewElement | null>(null)
const surfaceRef = ref<HTMLElement | null>(null)
const currentUrl = ref(DEFAULT_EMBEDDED_BROWSER_URL)
const currentTitle = ref(String(props.initialTitle || '').trim())
const addressInput = ref(DEFAULT_EMBEDDED_BROWSER_URL)
const loading = ref(false)
const canGoBack = ref(false)
const canGoForward = ref(false)
const lastError = ref('')
const addressFocused = ref(false)
const pendingNavigationUrl = ref<string | null>(null)
const webviewReady = ref(false)
let detachWebviewListeners: (() => void) | null = null
let surfaceResizeObserver: ResizeObserver | null = null
const surfaceWidth = ref(0)
const surfaceHeight = ref(0)
let scheduledNavigationFrame: number | null = null
const browserQuoteMenuVisible = ref(false)
const browserQuoteMenuX = ref(0)
const browserQuoteMenuY = ref(0)
const browserContextMenuParams = ref<DesktopWebviewContextMenuParams | null>(null)

type BrowserQuoteMenuAction =
  | 'quote-selection'
  | 'quote-link'
  | 'quote-page-summary'
  | 'quote-page-structure'

interface BrowserQuoteMenuItem {
  key: BrowserQuoteMenuAction
  label: string
  icon: 'quote' | 'link' | 'layout-browser' | 'table'
  disabled?: boolean
}

const BROWSER_QUOTE_MENU_WIDTH = 216
const BROWSER_QUOTE_MENU_ITEM_HEIGHT = 38
const BROWSER_QUOTE_MENU_HEADER_HEIGHT = 44
const BROWSER_QUOTE_MENU_MARGIN = 12

const browserCaption = computed(() => {
  if (currentTitle.value.trim()) {
    return currentTitle.value.trim()
  }
  if (!isEmbeddedBrowserBlankUrl(currentUrl.value)) {
    return currentUrl.value
  }
  return '浏览器'
})

const webviewStyle = computed(() => ({
  width: surfaceWidth.value > 0 ? `${surfaceWidth.value}px` : '100%',
  height: surfaceHeight.value > 0 ? `${surfaceHeight.value}px` : '100%',
}))
const hasStableSurfaceSize = computed(() => surfaceWidth.value > 0 && surfaceHeight.value > 0)
const hasBrowserSelection = computed(() =>
  Boolean(String(browserContextMenuParams.value?.selectionText || '').trim()),
)
const hasBrowserLink = computed(() =>
  Boolean(String(browserContextMenuParams.value?.linkURL || '').trim()),
)
const canQuoteCurrentPage = computed(() =>
  !isEmbeddedBrowserBlankUrl(currentUrl.value) && webviewReady.value,
)
const browserQuoteMenuOptions = computed<BrowserQuoteMenuItem[]>(() => {
  if (!props.quoteEnabled) return []

  const options: BrowserQuoteMenuItem[] = []
  if (hasBrowserSelection.value) {
    options.push({
      key: 'quote-selection',
      label: '引用选中文本',
      icon: 'quote',
    })
  }
  if (hasBrowserLink.value) {
    options.push({
      key: 'quote-link',
      label: '引用链接',
      icon: 'link',
    })
  }
  options.push({
    key: 'quote-page-summary',
    label: '引用当前页面摘要',
    icon: 'layout-browser',
    disabled: !canQuoteCurrentPage.value,
  })
  options.push({
    key: 'quote-page-structure',
    label: '引用当前页面结构',
    icon: 'table',
    disabled: !canQuoteCurrentPage.value,
  })
  return options
})

function emitBrowserState() {
  emit('state-change', {
    lastBrowserUrl: isEmbeddedBrowserBlankUrl(currentUrl.value) ? null : currentUrl.value,
    lastBrowserTitle: currentTitle.value.trim() || null,
  })
}

function syncSurfaceSize(target: HTMLElement | null = surfaceRef.value) {
  const bounds = target?.getBoundingClientRect()
  surfaceWidth.value = bounds ? Math.max(1, Math.round(bounds.width)) : 0
  surfaceHeight.value = bounds ? Math.max(1, Math.round(bounds.height)) : 0
}

function normalizeBrowserText(value: unknown) {
  return String(value || '')
    .replace(/\u00a0/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function truncateBrowserText(value: unknown, maxLength: number) {
  const normalized = normalizeBrowserText(value)
  if (!normalized) return ''
  if (normalized.length <= maxLength) return normalized
  return `${normalized.slice(0, Math.max(0, maxLength - 1)).trimEnd()}…`
}

function buildBrowserQuoteScript(kind: DesktopWorkspaceBrowserQuoteKind, params?: DesktopWebviewContextMenuParams | null) {
  const serializedInput = JSON.stringify({
    kind,
    params: params || {},
  })
  return `(() => {
    const input = ${serializedInput};
    const normalizeText = (value) => String(value || '')
      .replace(/\\u00a0/g, ' ')
      .replace(/\\s+/g, ' ')
      .trim();
    const truncateText = (value, maxLength) => {
      const normalized = normalizeText(value);
      if (!normalized) return '';
      if (normalized.length <= maxLength) return normalized;
      return normalized.slice(0, Math.max(0, maxLength - 1)).trimEnd() + '…';
    };
    const absoluteUrl = (value) => {
      try {
        return new URL(String(value || ''), window.location.href).toString();
      } catch {
        return '';
      }
    };
    const pageTitle = normalizeText(document.title) || normalizeText(input.params.titleText) || normalizeText(window.location.hostname) || '网页';
    const pageUrl = absoluteUrl(window.location.href) || normalizeText(input.params.pageURL);
    const resolveMainRoot = () =>
      document.querySelector('main, article, [role="main"]') || document.body;
    const summaryFromPage = () => {
      const metaDescription = normalizeText(document.querySelector('meta[name="description"]')?.getAttribute('content'));
      if (metaDescription) {
        return truncateText(metaDescription, 960);
      }
      const mainRoot = resolveMainRoot();
      return truncateText(normalizeText(mainRoot?.innerText || mainRoot?.textContent || ''), 960);
    };
    const normalizeArrayText = (items, limit, maxLength) =>
      items
        .map((item) => truncateText(item, maxLength))
        .filter(Boolean)
        .slice(0, limit);
    const elementAtPoint = () => {
      const x = Number(input.params?.x || 0);
      const y = Number(input.params?.y || 0);
      return document.elementFromPoint(x, y);
    };
    const sanitizeLinkText = (value, fallback) => truncateText(value || fallback, 240);
    if (input.kind === 'selection') {
      const selectedText = truncateText(window.getSelection()?.toString() || input.params.selectionText, 4000);
      if (!selectedText) return null;
      return {
        kind: 'selection',
        pageTitle,
        pageUrl,
        selectionText: selectedText,
      };
    }
    if (input.kind === 'link') {
      const contextElement = elementAtPoint();
      const anchor = contextElement?.closest?.('a[href]') || null;
      const linkUrl = absoluteUrl(anchor?.getAttribute?.('href') || input.params.linkURL);
      if (!linkUrl) return null;
      const linkText = sanitizeLinkText(
        anchor?.innerText || anchor?.textContent || input.params.linkText || input.params.titleText || input.params.altText,
        linkUrl,
      );
      const contextRoot =
        anchor?.closest?.('p, li, article, section, div, td, th')
        || contextElement?.closest?.('p, li, article, section, div, td, th')
        || resolveMainRoot();
      const contextText = truncateText(normalizeText(contextRoot?.innerText || contextRoot?.textContent || ''), 280);
      return {
        kind: 'link',
        pageTitle,
        pageUrl,
        linkUrl,
        linkText,
        contextText,
      };
    }
    if (input.kind === 'page-summary') {
      return {
        kind: 'page-summary',
        pageTitle,
        pageUrl,
        summaryText: summaryFromPage(),
      };
    }
    const mainRoot = resolveMainRoot();
    const headings = Array.from(document.querySelectorAll('h1, h2, h3, h4, h5, h6'))
      .map((node) => ({
        level: Number(node.tagName.slice(1)) || 0,
        text: truncateText(node.textContent, 160),
        id: normalizeText(node.getAttribute('id')) || null,
      }))
      .filter((item) => item.text)
      .slice(0, 24);
    const links = Array.from(document.querySelectorAll('a[href]'))
      .map((node) => ({
        text: sanitizeLinkText(node.textContent, node.getAttribute('href')),
        url: absoluteUrl(node.getAttribute('href')),
      }))
      .filter((item) => item.text && item.url)
      .slice(0, 32);
    const buttons = Array.from(document.querySelectorAll('button, [role="button"], input[type="submit"], input[type="button"]'))
      .map((node) => ({
        text: truncateText(node.textContent || node.getAttribute('value'), 120),
        type: normalizeText(node.getAttribute('type')) || null,
      }))
      .filter((item) => item.text)
      .slice(0, 20);
    const forms = Array.from(document.querySelectorAll('form'))
      .map((form) => {
        const controls = Array.from(form.querySelectorAll('input, textarea, select, button'))
          .map((control) => {
            const id = normalizeText(control.getAttribute('id'));
            const escapedId =
              id && typeof CSS !== 'undefined' && typeof CSS.escape === 'function'
                ? CSS.escape(id)
                : id;
            const labelText = id
              ? normalizeText(document.querySelector('label[for="' + escapedId + '"]')?.textContent)
              : '';
            return {
              tagName: String(control.tagName || '').toLowerCase(),
              type: normalizeText(control.getAttribute('type')) || null,
              name: normalizeText(control.getAttribute('name')) || null,
              label: labelText || null,
              placeholder: truncateText(control.getAttribute('placeholder'), 120) || null,
            };
          })
          .slice(0, 12);
        return {
          action: absoluteUrl(form.getAttribute('action')) || null,
          method: normalizeText(form.getAttribute('method')) || null,
          controls,
        };
      })
      .slice(0, 8);
    const tables = Array.from(document.querySelectorAll('table'))
      .map((table) => {
        const rowNodes = Array.from(table.querySelectorAll('tr'));
        const headerCells = Array.from(table.querySelectorAll('th')).map((cell) => truncateText(cell.textContent, 80)).filter(Boolean);
        const rows = rowNodes
          .map((row) => Array.from(row.querySelectorAll('td, th')).map((cell) => truncateText(cell.textContent, 80)).filter(Boolean))
          .filter((row) => row.length);
        const caption = truncateText(table.querySelector('caption')?.textContent, 120) || null;
        return {
          caption,
          headers: headerCells.slice(0, 12),
          rowCount: rows.length,
          columnCount: Math.max(0, ...rows.map((row) => row.length)),
          sampleRows: rows.slice(0, 3),
        };
      })
      .slice(0, 8);
    const excerptBlocks = normalizeArrayText(
      Array.from(mainRoot.querySelectorAll('p, li, blockquote')).map((node) => node.textContent || ''),
      12,
      240,
    );
    return {
      kind: 'page-structure',
      pageTitle,
      pageUrl,
      summaryText: summaryFromPage(),
      structure: {
        title: pageTitle,
        url: pageUrl,
        capturedAt: new Date().toISOString(),
        summaryText: summaryFromPage(),
        excerptBlocks,
        headings,
        links,
        buttons,
        forms,
        tables,
      },
    };
  })()`
}

function closeBrowserQuoteMenu() {
  browserQuoteMenuVisible.value = false
  browserContextMenuParams.value = null
}

function getBrowserQuoteMenuHeight() {
  return BROWSER_QUOTE_MENU_HEADER_HEIGHT + browserQuoteMenuOptions.value.length * BROWSER_QUOTE_MENU_ITEM_HEIGHT
}

async function executeBrowserQuoteScript<T>(kind: DesktopWorkspaceBrowserQuoteKind, params?: DesktopWebviewContextMenuParams | null) {
  if (!webviewRef.value || !webviewReady.value) {
    lastError.value = '当前页面尚未准备好，无法提取引用'
    message.warning(lastError.value)
    return null
  }
  try {
    const result = await webviewRef.value.executeJavaScript(buildBrowserQuoteScript(kind, params), true)
    return (result || null) as T | null
  } catch (error) {
    lastError.value = error instanceof Error ? error.message : '页面内容提取失败'
    console.error('Unexpected error while extracting browser quote', error)
    message.error(lastError.value)
    return null
  }
}

function normalizeBrowserQuotePayload(
  payload: Partial<DesktopEmbeddedBrowserQuotePayload> | null | undefined,
): DesktopEmbeddedBrowserQuotePayload | null {
  if (!payload || typeof payload !== 'object') return null
  const kind = String(payload.kind || '').trim() as DesktopWorkspaceBrowserQuoteKind
  const pageUrl = normalizeBrowserText(payload.pageUrl)
  const pageTitle = normalizeBrowserText(payload.pageTitle)
  if (!kind || !pageUrl) return null
  const structure = payload.structure as DesktopEmbeddedBrowserPageStructureSnapshot | null | undefined
  return {
    kind,
    pageUrl,
    pageTitle: pageTitle || pageUrl,
    selectionText: truncateBrowserText(payload.selectionText, 4000) || undefined,
    linkUrl: normalizeBrowserText(payload.linkUrl) || null,
    linkText: truncateBrowserText(payload.linkText, 240) || null,
    contextText: truncateBrowserText(payload.contextText, 280) || null,
    summaryText: truncateBrowserText(payload.summaryText, 1600) || null,
    structure: structure
      ? {
          title: normalizeBrowserText(structure.title) || pageTitle || pageUrl,
          url: normalizeBrowserText(structure.url) || pageUrl,
          capturedAt: normalizeBrowserText(structure.capturedAt) || new Date().toISOString(),
          summaryText: truncateBrowserText(structure.summaryText, 1600),
          excerptBlocks: Array.isArray(structure.excerptBlocks)
            ? structure.excerptBlocks.map((item) => truncateBrowserText(item, 240)).filter(Boolean)
            : [],
          headings: Array.isArray(structure.headings)
            ? structure.headings
              .map((item) => ({
                level: Number(item.level) || 0,
                text: truncateBrowserText(item.text, 160),
                id: normalizeBrowserText(item.id) || null,
              }))
              .filter((item) => item.level > 0 && item.text)
            : [],
          links: Array.isArray(structure.links)
            ? structure.links
              .map((item) => ({
                text: truncateBrowserText(item.text, 160),
                url: normalizeBrowserText(item.url),
              }))
              .filter((item) => item.text && item.url)
            : [],
          buttons: Array.isArray(structure.buttons)
            ? structure.buttons
              .map((item) => ({
                text: truncateBrowserText(item.text, 120),
                type: normalizeBrowserText(item.type) || null,
              }))
              .filter((item) => item.text)
            : [],
          forms: Array.isArray(structure.forms)
            ? structure.forms.map((form) => ({
              action: normalizeBrowserText(form.action) || null,
              method: normalizeBrowserText(form.method) || null,
              controls: Array.isArray(form.controls)
                ? form.controls
                  .map((control) => ({
                    tagName: normalizeBrowserText(control.tagName) || 'input',
                    type: normalizeBrowserText(control.type) || null,
                    name: normalizeBrowserText(control.name) || null,
                    label: truncateBrowserText(control.label, 120) || null,
                    placeholder: truncateBrowserText(control.placeholder, 120) || null,
                  }))
                  .filter((control) => control.tagName)
                : [],
            }))
            : [],
          tables: Array.isArray(structure.tables)
            ? structure.tables.map((table) => ({
              caption: truncateBrowserText(table.caption, 120) || null,
              headers: Array.isArray(table.headers)
                ? table.headers.map((item) => truncateBrowserText(item, 80)).filter(Boolean)
                : [],
              rowCount: Number(table.rowCount) || 0,
              columnCount: Number(table.columnCount) || 0,
              sampleRows: Array.isArray(table.sampleRows)
                ? table.sampleRows
                  .map((row) => Array.isArray(row) ? row.map((cell) => truncateBrowserText(cell, 80)).filter(Boolean) : [])
                  .filter((row) => row.length)
                : [],
            }))
            : [],
        }
      : null,
  }
}

async function emitBrowserQuote(kind: DesktopWorkspaceBrowserQuoteKind) {
  const payload = normalizeBrowserQuotePayload(
    await executeBrowserQuoteScript<DesktopEmbeddedBrowserQuotePayload>(kind, browserContextMenuParams.value),
  )
  closeBrowserQuoteMenu()
  if (!payload) return
  emit('quote-browser', payload)
}

async function continueWithOpenClaw() {
  const payload = normalizeBrowserQuotePayload(
    await executeBrowserQuoteScript<DesktopEmbeddedBrowserQuotePayload>('page-structure', browserContextMenuParams.value),
  )
  closeBrowserQuoteMenu()
  if (!payload) return
  emit('continue-browser', payload)
}

async function handleBrowserQuoteMenuAction(action: BrowserQuoteMenuAction) {
  if (action === 'quote-selection') {
    await emitBrowserQuote('selection')
    return
  }
  if (action === 'quote-link') {
    await emitBrowserQuote('link')
    return
  }
  if (action === 'quote-page-summary') {
    await emitBrowserQuote('page-summary')
    return
  }
  await emitBrowserQuote('page-structure')
}

function handleWebviewContextMenu(event: DesktopWebviewContextMenuEvent) {
  if (!props.quoteEnabled) return
  const params = event.params || null
  browserContextMenuParams.value = params
  const options = browserQuoteMenuOptions.value.filter((item) => !item.disabled)
  if (!options.length) {
    return
  }
  event.preventDefault()
  event.stopPropagation()
  const rawX = Number(params?.x)
  const rawY = Number(params?.y)
  const anchorX = Number.isFinite(rawX) ? Math.round(rawX) : Math.round(surfaceRef.value?.getBoundingClientRect().left || 0)
  const anchorY = Number.isFinite(rawY) ? Math.round(rawY) : Math.round(surfaceRef.value?.getBoundingClientRect().top || 0)
  const position = resolveViewportContextMenuPosition({
    anchorX,
    anchorY,
    menuWidth: BROWSER_QUOTE_MENU_WIDTH,
    menuHeight: getBrowserQuoteMenuHeight(),
    margin: BROWSER_QUOTE_MENU_MARGIN,
    viewportWidth: window.innerWidth,
    viewportHeight: window.innerHeight,
  })
  browserQuoteMenuX.value = position.left
  browserQuoteMenuY.value = position.top
  browserQuoteMenuVisible.value = true
}

function isAbortedNavigationError(error: unknown) {
  const message = error instanceof Error ? error.message : String(error || '')
  return /ERR_ABORTED|\(-3\)/i.test(message)
}

async function loadUrlIntoWebview(
  target: DesktopWebviewElement,
  targetUrl: string,
  options?: { suppressAborted?: boolean },
) {
  if (!webviewReady.value) {
    pendingNavigationUrl.value = targetUrl
    return
  }
  try {
    await target.loadURL(targetUrl)
  } catch (error) {
    if (options?.suppressAborted !== false && isAbortedNavigationError(error)) {
      return
    }
    lastError.value = error instanceof Error ? error.message : '页面加载失败'
    console.error('Unexpected error while loading URL', error)
  }
}

function cancelScheduledNavigation() {
  if (scheduledNavigationFrame !== null) {
    window.cancelAnimationFrame(scheduledNavigationFrame)
    scheduledNavigationFrame = null
  }
}

function schedulePendingNavigation(target: DesktopWebviewElement | null = webviewRef.value) {
  if (!target || !hasStableSurfaceSize.value || !webviewReady.value) {
    return
  }
  const nextTarget =
    normalizeSafeEmbeddedBrowserUrl(pendingNavigationUrl.value || currentUrl.value || BLANK_EMBEDDED_BROWSER_URL)
    || BLANK_EMBEDDED_BROWSER_URL
  const currentTargetUrl = target.getURL() || BLANK_EMBEDDED_BROWSER_URL
  if (target.isLoading() || nextTarget === currentTargetUrl) {
    return
  }
  cancelScheduledNavigation()
  scheduledNavigationFrame = window.requestAnimationFrame(() => {
    scheduledNavigationFrame = window.requestAnimationFrame(() => {
      scheduledNavigationFrame = null
      void loadUrlIntoWebview(target, nextTarget)
    })
  })
}

function syncNavigationState(target: DesktopWebviewElement | null = webviewRef.value) {
  if (!target) {
    loading.value = false
    canGoBack.value = false
    canGoForward.value = false
    currentUrl.value = BLANK_EMBEDDED_BROWSER_URL
    if (!addressFocused.value) {
      addressInput.value = ''
    }
    emitBrowserState()
    return
  }

  if (!webviewReady.value) {
    loading.value = false
    canGoBack.value = false
    canGoForward.value = false
    if (!addressFocused.value) {
      addressInput.value = isEmbeddedBrowserBlankUrl(currentUrl.value) ? '' : currentUrl.value
    }
    emitBrowserState()
    return
  }

  try {
    loading.value = target.isLoading()
    canGoBack.value = target.canGoBack()
    canGoForward.value = target.canGoForward()
    currentUrl.value = target.getURL() || BLANK_EMBEDDED_BROWSER_URL
    currentTitle.value = target.getTitle() || currentTitle.value
    if (!addressFocused.value) {
      addressInput.value = isEmbeddedBrowserBlankUrl(currentUrl.value) ? '' : currentUrl.value
    }
    emitBrowserState()
  } catch {
    // Ignore transient webview state access errors during teardown.
  }
}

function normalizeAddressInput(value: string) {
  const rawValue = String(value || '').trim()
  if (!rawValue) {
    return BLANK_EMBEDDED_BROWSER_URL
  }
  return (
    normalizeSafeEmbeddedBrowserUrl(rawValue)
    || normalizeSafeEmbeddedBrowserUrl(`https://${rawValue}`)
    || null
  )
}

function navigateTo(targetUrl: string, options?: { preserveInput?: boolean }) {
  const safeUrl = normalizeSafeEmbeddedBrowserUrl(targetUrl)
  if (!safeUrl) {
    lastError.value = '仅支持打开 http 或 https 地址'
    return false
  }

  closeBrowserQuoteMenu()
  lastError.value = ''
  pendingNavigationUrl.value = safeUrl
  currentUrl.value = safeUrl
  if (!options?.preserveInput && !addressFocused.value) {
    addressInput.value = isEmbeddedBrowserBlankUrl(safeUrl) ? '' : safeUrl
  }

  const target = webviewRef.value
  if (!target || !webviewReady.value) {
    return true
  }

  void loadUrlIntoWebview(target, safeUrl)
  return true
}

function commitAddressInput() {
  const nextUrl = normalizeAddressInput(addressInput.value)
  if (!nextUrl) {
    lastError.value = '仅支持打开 http 或 https 地址'
    return
  }
  navigateTo(nextUrl, { preserveInput: true })
}

function handleGoBack() {
  if (!canGoBack.value || !webviewRef.value) return
  closeBrowserQuoteMenu()
  webviewRef.value.goBack()
}

function handleGoForward() {
  if (!canGoForward.value || !webviewRef.value) return
  closeBrowserQuoteMenu()
  webviewRef.value.goForward()
}

function handleReloadOrStop() {
  if (!webviewRef.value) return
  closeBrowserQuoteMenu()
  if (loading.value) {
    webviewRef.value.stop()
    return
  }
  lastError.value = ''
  webviewRef.value.reload()
}

function refreshCurrentPage() {
  if (!webviewRef.value) return
  closeBrowserQuoteMenu()
  lastError.value = ''
  webviewRef.value.reload()
}

async function openInExternalBrowser() {
  if (isEmbeddedBrowserBlankUrl(currentUrl.value)) return
  closeBrowserQuoteMenu()
  await desktopApi.app.openExternal(currentUrl.value)
}

function attachWebviewListeners(target: DesktopWebviewElement) {
  const handleStartLoading = () => {
    loading.value = true
    lastError.value = ''
    syncNavigationState(target)
  }
  const handleStopLoading = () => {
    loading.value = false
    syncNavigationState(target)
    const pendingUrl = normalizeSafeEmbeddedBrowserUrl(pendingNavigationUrl.value || '')
    const currentTargetUrl =
      normalizeSafeEmbeddedBrowserUrl(target.getURL() || BLANK_EMBEDDED_BROWSER_URL)
      || BLANK_EMBEDDED_BROWSER_URL
    if (pendingUrl && pendingUrl !== currentTargetUrl) {
      schedulePendingNavigation(target)
      return
    }
    pendingNavigationUrl.value = null
  }
  const handleNavigate = (event: DesktopWebviewNavigationEvent) => {
    closeBrowserQuoteMenu()
    if (event.url) {
      currentUrl.value = event.url
    }
    pendingNavigationUrl.value = null
    syncNavigationState(target)
  }
  const handlePageTitleUpdated = (event: DesktopWebviewTitleEvent) => {
    currentTitle.value = String(event.title || '').trim()
    syncNavigationState(target)
  }
  const handleFailLoad = (event: DesktopWebviewFailLoadEvent) => {
    if (event.errorCode === EMBEDDED_BROWSER_ABORTED_ERROR) {
      return
    }
    const failedUrl = normalizeSafeEmbeddedBrowserUrl(event.validatedURL || '')
    const pendingUrl = normalizeSafeEmbeddedBrowserUrl(pendingNavigationUrl.value || '')
    if (failedUrl && pendingUrl && failedUrl === pendingUrl) {
      pendingNavigationUrl.value = null
    }
    lastError.value = event.errorDescription || '页面加载失败'
    syncNavigationState(target)
  }
  const handleDomReady = () => {
    webviewReady.value = true
    syncNavigationState(target)
    schedulePendingNavigation(target)
  }

  target.addEventListener('did-start-loading', handleStartLoading)
  target.addEventListener('did-stop-loading', handleStopLoading)
  target.addEventListener('did-navigate', handleNavigate as EventListener)
  target.addEventListener('did-navigate-in-page', handleNavigate as EventListener)
  target.addEventListener('page-title-updated', handlePageTitleUpdated as EventListener)
  target.addEventListener('did-fail-load', handleFailLoad as EventListener)
  target.addEventListener('dom-ready', handleDomReady)
  target.addEventListener('context-menu', handleWebviewContextMenu as EventListener)

  detachWebviewListeners = () => {
    target.removeEventListener('did-start-loading', handleStartLoading)
    target.removeEventListener('did-stop-loading', handleStopLoading)
    target.removeEventListener('did-navigate', handleNavigate as EventListener)
    target.removeEventListener('did-navigate-in-page', handleNavigate as EventListener)
    target.removeEventListener('page-title-updated', handlePageTitleUpdated as EventListener)
    target.removeEventListener('did-fail-load', handleFailLoad as EventListener)
    target.removeEventListener('dom-ready', handleDomReady)
    target.removeEventListener('context-menu', handleWebviewContextMenu as EventListener)
  }
}

watch(
  webviewRef,
  (next, previous) => {
    detachWebviewListeners?.()
    detachWebviewListeners = null
    cancelScheduledNavigation()
    closeBrowserQuoteMenu()
    if (previous && previous !== next) {
      pendingNavigationUrl.value = currentUrl.value
    }
    webviewReady.value = false
    if (!next) {
      return
    }
    attachWebviewListeners(next)
    const initialUrl = normalizeSafeEmbeddedBrowserUrl(props.initialUrl || DEFAULT_EMBEDDED_BROWSER_URL)
      || DEFAULT_EMBEDDED_BROWSER_URL
    pendingNavigationUrl.value = initialUrl
    currentUrl.value = initialUrl
    if (!addressFocused.value) {
      addressInput.value = isEmbeddedBrowserBlankUrl(initialUrl) ? '' : initialUrl
    }
    schedulePendingNavigation(next)
  },
  { flush: 'post' },
)

watch(
  surfaceRef,
  (next, previous) => {
    surfaceResizeObserver?.disconnect()
    surfaceResizeObserver = null
    if (previous && previous !== next) {
      surfaceWidth.value = 0
      surfaceHeight.value = 0
    }
    if (!next) {
      return
    }
    syncSurfaceSize(next)
    surfaceResizeObserver = new ResizeObserver(() => {
      syncSurfaceSize(next)
      schedulePendingNavigation()
    })
    surfaceResizeObserver.observe(next)
  },
  { flush: 'post' },
)

watch(
  () => props.initialUrl,
  (value) => {
    const normalized = normalizeSafeEmbeddedBrowserUrl(value || DEFAULT_EMBEDDED_BROWSER_URL)
      || DEFAULT_EMBEDDED_BROWSER_URL
    if (normalized === currentUrl.value) {
      return
    }
    navigateTo(normalized)
  },
)

watch(
  () => [surfaceWidth.value, surfaceHeight.value, currentUrl.value, Boolean(webviewRef.value)],
  () => {
    schedulePendingNavigation()
  },
)

onBeforeUnmount(() => {
  closeBrowserQuoteMenu()
  detachWebviewListeners?.()
  detachWebviewListeners = null
  surfaceResizeObserver?.disconnect()
  surfaceResizeObserver = null
  cancelScheduledNavigation()
})

defineExpose({
  refresh: refreshCurrentPage,
})
</script>

<template>
  <div class="desktop-panel-strong desktop-embedded-browser-pane flex min-h-0 flex-1 self-stretch flex-col overflow-hidden">
    <div class="desktop-embedded-browser-toolbar flex shrink-0 items-center gap-1.5 border-b border-[var(--desktop-border)] px-2 py-1.5">
      <NTooltip v-if="props.onToggleSidebar" trigger="hover">
        <template #trigger>
          <NButton
            size="small"
            quaternary
            circle
            class="desktop-workspace-toolbar-button"
            :aria-label="props.sidebarCollapsed ? '展开 Remote Files' : '折叠 Remote Files'"
            @click="props.onToggleSidebar?.()"
          >
            <template #icon>
              <DesktopIcon :name="props.sidebarCollapsed ? 'sidebar-open' : 'sidebar-close'" :size="14" />
            </template>
          </NButton>
        </template>
        {{ props.sidebarCollapsed ? '展开 Remote Files' : '折叠 Remote Files' }}
      </NTooltip>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" quaternary circle :disabled="!canGoBack" aria-label="后退" @click="handleGoBack">
            <template #icon>
              <DesktopIcon name="arrow-left" :size="14" />
            </template>
          </NButton>
        </template>
        后退
      </NTooltip>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" quaternary circle :disabled="!canGoForward" aria-label="前进" @click="handleGoForward">
            <template #icon>
              <DesktopIcon name="arrow-right" :size="14" />
            </template>
          </NButton>
        </template>
        前进
      </NTooltip>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" quaternary circle :aria-label="loading ? '停止加载' : '刷新页面'" @click="handleReloadOrStop">
            <template #icon>
              <DesktopIcon :name="loading ? 'close' : 'refresh'" :size="14" />
            </template>
          </NButton>
        </template>
        {{ loading ? '停止加载' : '刷新页面' }}
      </NTooltip>
      <div class="min-w-0 flex-1 px-1">
        <NInput
          v-model:value="addressInput"
          size="small"
          placeholder="输入网址，默认补全 https://"
          @focus="addressFocused = true"
          @blur="addressFocused = false"
          @keydown.enter.prevent="commitAddressInput"
        />
      </div>
      <DesktopOverflowTooltip
        class="hidden max-w-[240px] truncate text-[11px] font-medium text-[var(--desktop-soft)] md:block"
        :content="browserCaption"
      >
        {{ browserCaption }}
      </DesktopOverflowTooltip>
      <NTooltip v-if="props.quoteEnabled" trigger="hover">
        <template #trigger>
          <NButton
            size="small"
            quaternary
            :disabled="!canQuoteCurrentPage"
            aria-label="引用到对话"
            @click="() => { void continueWithOpenClaw() }"
          >
            引用到对话
          </NButton>
        </template>
        生成页面结构快照并带入对话
      </NTooltip>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton
            size="small"
            quaternary
            circle
            :disabled="isEmbeddedBrowserBlankUrl(currentUrl)"
            aria-label="系统浏览器打开"
            @click="() => { void openInExternalBrowser() }"
          >
            <template #icon>
              <DesktopIcon name="share" :size="14" />
            </template>
          </NButton>
        </template>
        系统浏览器打开
      </NTooltip>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" quaternary circle aria-label="返回文件预览" @click="emit('close')">
            <template #icon>
              <DesktopIcon name="layout-single" :size="14" />
            </template>
          </NButton>
        </template>
        返回文件预览
      </NTooltip>
    </div>
    <div v-if="lastError" class="border-b border-[var(--desktop-border)] px-3 py-2 text-xs text-[var(--desktop-danger)]">
      {{ lastError }}
    </div>
    <div class="desktop-embedded-browser-content flex min-h-0 flex-1 overflow-hidden">
      <div
        ref="surfaceRef"
        class="desktop-embedded-browser-surface flex min-h-0 flex-1 overflow-hidden rounded-[12px] border border-[var(--desktop-border)]"
      >
        <webview
          ref="webviewRef"
          class="desktop-embedded-browser-webview"
          :src="BLANK_EMBEDDED_BROWSER_URL"
          :partition="EMBEDDED_BROWSER_PARTITION"
          :style="webviewStyle"
          allowpopups="false"
        />
      </div>
    </div>
    <Teleport to="body">
      <div
        v-if="browserQuoteMenuVisible"
        class="desktop-embedded-browser-context-backdrop fixed inset-0 z-[2400]"
        @mousedown="closeBrowserQuoteMenu"
        @contextmenu.prevent="closeBrowserQuoteMenu"
      >
        <div
          class="desktop-embedded-browser-context-menu absolute overflow-hidden rounded-[16px] border border-[var(--desktop-border)]"
          :style="{ left: `${browserQuoteMenuX}px`, top: `${browserQuoteMenuY}px`, width: `${BROWSER_QUOTE_MENU_WIDTH}px` }"
          @mousedown.stop
          @click.stop
          @contextmenu.prevent
        >
          <div class="desktop-embedded-browser-context-menu__header">
            页面引用
          </div>
          <button
            v-for="item in browserQuoteMenuOptions"
            :key="item.key"
            type="button"
            class="desktop-embedded-browser-context-menu__item"
            :disabled="item.disabled"
            @click="void handleBrowserQuoteMenuAction(item.key)"
          >
            <span class="desktop-embedded-browser-context-menu__item-icon">
              <DesktopIcon :name="item.icon" :size="14" />
            </span>
            <span class="truncate">{{ item.label }}</span>
          </button>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.desktop-embedded-browser-pane {
  min-width: 0;
}

.desktop-embedded-browser-toolbar {
  background: color-mix(in srgb, var(--desktop-panel) 92%, transparent);
}

.desktop-embedded-browser-content {
  min-width: 0;
  padding: 0;
}

.desktop-embedded-browser-surface {
  min-width: 0;
  background: #fff;
}

.desktop-embedded-browser-webview {
  flex: 1 1 auto;
  min-width: 0;
  min-height: 0;
  width: 100%;
  height: 100%;
  border: 0;
  background: #fff;
}

.desktop-embedded-browser-context-menu {
  background: color-mix(in srgb, var(--desktop-panel-strong) 92%, rgba(15, 23, 42, 0.08));
  box-shadow: var(--desktop-shadow-strong);
  backdrop-filter: blur(18px);
}

.desktop-embedded-browser-context-menu__header {
  border-bottom: 1px solid color-mix(in srgb, var(--desktop-border) 82%, transparent);
  padding: 10px 14px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.desktop-embedded-browser-context-menu__item {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 10px;
  border: 0;
  background: transparent;
  padding: 10px 14px;
  text-align: left;
  font-size: 13px;
  color: var(--desktop-text);
  transition: background 0.18s ease, color 0.18s ease;
}

.desktop-embedded-browser-context-menu__item:hover:not(:disabled) {
  background: color-mix(in srgb, var(--desktop-brand-soft) 86%, white 14%);
  color: var(--desktop-brand-strong);
}

.desktop-embedded-browser-context-menu__item:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.desktop-embedded-browser-context-menu__item-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: color-mix(in srgb, var(--desktop-text) 82%, var(--desktop-soft) 18%);
}
</style>
