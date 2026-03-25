import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('browser quote design document records v1 scope and snapshot storage', async () => {
  const source = await fs.readFile(
    new URL('../../docs/desktop/embedded-browser-quote-design-20260324.md', import.meta.url),
    'utf8',
  )

  assert.match(source, /引用选中文本/)
  assert.match(source, /引用链接/)
  assert.match(source, /引用当前页面摘要/)
  assert.match(source, /引用当前页面结构/)
  assert.match(source, /`DesktopEmbeddedBrowserQuotePayload`/)
  assert.match(source, /`DesktopWorkspaceBrowserQuoteRequest`/)
  assert.match(source, /`webview` 的 `context-menu` 事件/)
  assert.match(source, /\.soul\/browser\//)
  assert.match(source, /交给 OpenClaw/)
  assert.match(source, /发送时会把这个 JSON 快照作为聊天附件发送/)
  assert.match(source, /如果输入框当前为空，会自动填入一段默认提示词/)
})

test('desktop embedded browser pane exposes quote menu actions from webview context-menu events', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopEmbeddedBrowserPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /quoteEnabled\?: boolean/)
  assert.match(source, /\(e: 'quote-browser', payload: DesktopEmbeddedBrowserQuotePayload\): void/)
  assert.match(source, /\(e: 'continue-browser', payload: DesktopEmbeddedBrowserQuotePayload\): void/)
  assert.match(source, /executeJavaScript: \(code: string, userGesture\?: boolean\) => Promise<unknown>/)
  assert.match(source, /interface DesktopWebviewContextMenuParams/)
  assert.match(source, /addEventListener\('context-menu', handleWebviewContextMenu as EventListener\)/)
  assert.match(source, /const browserQuoteMenuOptions = computed<BrowserQuoteMenuItem\[\]>\(\(\) => \{/)
  assert.match(source, /label: '引用选中文本'/)
  assert.match(source, /label: '引用链接'/)
  assert.match(source, /label: '引用当前页面摘要'/)
  assert.match(source, /label: '引用当前页面结构'/)
  assert.match(source, /function buildBrowserQuoteScript\(kind: DesktopWorkspaceBrowserQuoteKind/)
  assert.match(source, /document\.querySelector\('main, article, \[role="main"\]'\) \|\| document\.body/)
  assert.match(source, /document\.querySelector\('meta\[name="description"\]'\)/)
  assert.match(source, /emit\('quote-browser', payload\)/)
  assert.match(source, /async function continueWithOpenClaw\(\)/)
  assert.match(source, /emit\('continue-browser', payload\)/)
  assert.match(source, /const rawX = Number\(params\?\.x\)/)
  assert.match(source, /const rawY = Number\(params\?\.y\)/)
  assert.match(source, /const anchorX = Number\.isFinite\(rawX\) \? Math\.round\(rawX\)/)
  assert.match(source, /const anchorY = Number\.isFinite\(rawY\) \? Math\.round\(rawY\)/)
  assert.doesNotMatch(source, /\(surfaceBounds\?\.left \|\| 0\) \+ Number\(params\?\.x \|\| 0\)/)
  assert.match(source, /class="desktop-embedded-browser-context-menu absolute overflow-hidden rounded-\[16px\] border border-\[var\(--desktop-border\)\]"/)
  assert.match(source, /页面引用/)
  assert.match(source, /aria-label="交给 OpenClaw"/)
  assert.match(source, /@click="void handleBrowserQuoteMenuAction\(item\.key\)"/)
})

test('remote preview pane converts browser quotes into remote workspace snapshots and chat quote requests', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /DesktopEmbeddedBrowserQuotePayload/)
  assert.match(source, /DesktopWorkspaceBrowserQuoteRequest/)
  assert.match(source, /serializeWorkspaceBrowserStructureJson,/)
  assert.match(source, /\(e: 'quote-browser', request: DesktopWorkspaceBrowserQuoteRequest\): void/)
  assert.match(source, /\(e: 'continue-browser', request: DesktopWorkspaceBrowserQuoteRequest\): void/)
  assert.match(source, /async function ensureRemoteBrowserSnapshotDirectory\(instanceId: string, relativePath: string\)/)
  assert.match(source, /await desktopApi\.cloud\.mkdir\(instanceId, currentPath\)/)
  assert.match(source, /async function createRemoteBrowserStructureSnapshot\(/)
  assert.match(source, /async function resolveBrowserQuoteRequest\(/)
  assert.match(source, /await ensureRemoteBrowserSnapshotDirectory\(props\.instanceId, '\.soul\/browser'\)/)
  assert.match(source, /const jsonPath = `\.soul\/browser\/\$\{baseStem\}\.json`/)
  assert.match(source, /serializeWorkspaceBrowserStructureJson\(structure\)/)
  assert.match(source, /if \(payload\.kind === 'page-structure'\)/)
  assert.match(source, /emit\('quote-browser', await resolveBrowserQuoteRequest\(payload\)\)/)
  assert.match(source, /async function handleBrowserContinuation\(payload: DesktopEmbeddedBrowserQuotePayload\)/)
  assert.match(source, /emit\('continue-browser', await resolveBrowserQuoteRequest\(payload\)\)/)
  assert.match(source, /quote-enabled/)
  assert.match(source, /@quote-browser="\(\s*payload\s*\) => \{ void handleBrowserQuote\(payload\) \}"/)
  assert.match(source, /@continue-browser="\(\s*payload\s*\) => \{ void handleBrowserContinuation\(payload\) \}"/)
})

test('workspace browser quote requests route from file views into the remote assistant composer', async () => {
  const filesViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )
  const commandEventsSource = await fs.readFile(
    new URL('../src/desktop/commands/command-events.ts', import.meta.url),
    'utf8',
  )
  const assistantSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )
  const quoteUtilSource = await fs.readFile(
    new URL('../src/desktop/utils/workspace-browser-quote.ts', import.meta.url),
    'utf8',
  )

  assert.match(commandEventsSource, /DesktopWorkspaceBrowserQuoteRequest/)
  assert.match(commandEventsSource, /DESKTOP_WORKSPACE_BROWSER_CONTINUATION_REQUEST/)
  assert.match(commandEventsSource, /export type DesktopWorkspaceChatQuoteRequestDetail =[\s\S]*DesktopWorkspaceBrowserQuoteRequest/)

  assert.match(filesViewSource, /DesktopWorkspaceBrowserQuoteRequest/)
  assert.match(filesViewSource, /async function dispatchQuoteToWorkbench\(\s*request: DesktopWorkspaceFileQuoteRequest \| DesktopWorkspaceBrowserQuoteRequest,\s*eventName = DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST,\s*\)/)
  assert.match(filesViewSource, /async function dispatchBrowserContinuationToWorkbench\(request: DesktopWorkspaceBrowserQuoteRequest\)/)
  assert.match(filesViewSource, /@quote-browser="dispatchQuoteToWorkbench"/)
  assert.match(filesViewSource, /@continue-browser="dispatchBrowserContinuationToWorkbench"/)

  assert.match(workbenchSource, /DesktopWorkspaceBrowserQuoteRequest/)
  assert.match(workbenchSource, /insertBrowserQuote\?: \(request: DesktopWorkspaceBrowserQuoteRequest\)/)
  assert.match(workbenchSource, /continueFromBrowserRequest\?: \(request: DesktopWorkspaceBrowserQuoteRequest\)/)
  assert.match(workbenchSource, /async function handleWorkspaceBrowserQuote\(request: DesktopWorkspaceBrowserQuoteRequest\)/)
  assert.match(workbenchSource, /async function handleWorkspaceBrowserContinuation\(request: DesktopWorkspaceBrowserQuoteRequest\)/)
  assert.match(workbenchSource, /if \(!String\(request\.pageUrl \|\| ''\)\.trim\(\)\) return/)
  assert.match(workbenchSource, /assistantPanelRef\.value\?\.insertBrowserQuote/)
  assert.match(workbenchSource, /assistantPanelRef\.value\?\.continueFromBrowserRequest/)
  assert.match(workbenchSource, /if \('filePath' in detail\) \{/)
  assert.match(workbenchSource, /@quote-browser="handleWorkspaceBrowserQuote"/)
  assert.match(workbenchSource, /@continue-browser="handleWorkspaceBrowserContinuation"/)
  assert.match(workbenchSource, /DESKTOP_WORKSPACE_BROWSER_CONTINUATION_REQUEST/)

  assert.match(assistantSource, /DesktopWorkspaceBrowserQuoteRequest/)
  assert.match(assistantSource, /buildWorkspaceBrowserContinuationPrompt,/)
  assert.match(assistantSource, /formatWorkspaceBrowserQuote,/)
  assert.match(assistantSource, /formatWorkspaceBrowserQuotePreview,/)
  assert.match(assistantSource, /const pendingBrowserQuotes = ref<PendingBrowserQuote\[\]>\(\[\]\)/)
  assert.match(assistantSource, /const pendingQuoteCount = computed\(/)
  assert.match(assistantSource, /function insertBrowserQuote\(\s*request: DesktopWorkspaceBrowserQuoteRequest,\s*options\?: \{ silent\?: boolean \},\s*\)/)
  assert.match(assistantSource, /message\.success\('已添加页面引用'\)/)
  assert.match(assistantSource, /function removeBrowserQuote\(targetKey: string\)/)
  assert.match(assistantSource, /function continueFromBrowserRequest\(request: DesktopWorkspaceBrowserQuoteRequest\)/)
  assert.match(assistantSource, /composer\.value = buildWorkspaceBrowserContinuationPrompt\(request\)/)
  assert.match(assistantSource, /message\.success\('已把当前页面带入对话'\)/)
  assert.match(assistantSource, /const browserQuoteText = pendingBrowserQuotes\.value/)
  assert.match(assistantSource, /pendingBrowserQuotes\.value = \[\]/)
  assert.match(assistantSource, /insertBrowserQuote,/)
  assert.match(assistantSource, /continueFromBrowserRequest,/)
  assert.match(assistantSource, /quote\.request\.kind === 'link' \? 'link' : 'layout-browser'/)

  assert.match(quoteUtilSource, /export function formatWorkspaceBrowserQuotePreview/)
  assert.match(quoteUtilSource, /export function formatWorkspaceBrowserQuote\(/)
  assert.match(quoteUtilSource, /export function buildWorkspaceBrowserContinuationPrompt\(/)
  assert.match(quoteUtilSource, /export function buildWorkspaceBrowserSnapshotStem\(/)
  assert.match(quoteUtilSource, /export function serializeWorkspaceBrowserStructureJson\(/)
  assert.match(quoteUtilSource, /网页结构快照/)
  assert.match(quoteUtilSource, /const jsonLabel = fileBasename\(request\.structureJsonPath \|\| ''\)/)
  assert.match(quoteUtilSource, /parts\.push\(`- JSON 快照文件：\\`\$\{jsonLabel\}\\``\)/)
  assert.match(quoteUtilSource, /对应 JSON 快照会随当前消息一起发送/)
  assert.match(quoteUtilSource, /请优先读取该工作区文件以获取页面结构/)
  assert.match(quoteUtilSource, /请基于当前页面继续处理：/)
})

test('workspace browser open requests route from chat actions into the workbench browser pane', async () => {
  const commandEventsSource = await fs.readFile(
    new URL('../src/desktop/commands/command-events.ts', import.meta.url),
    'utf8',
  )
  const workbenchSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(commandEventsSource, /export const DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST = 'desktop:workspace-browser-open-requested'/)
  assert.match(commandEventsSource, /export interface DesktopWorkspaceBrowserOpenRequestDetail \{/)
  assert.match(commandEventsSource, /url: string/)
  assert.match(commandEventsSource, /source\?: 'assistant' \| 'user'/)

  assert.match(workbenchSource, /DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST/)
  assert.match(workbenchSource, /DesktopWorkspaceBrowserOpenRequestDetail/)
  assert.match(workbenchSource, /normalizeSafeEmbeddedBrowserUrl/)
  assert.match(workbenchSource, /async function handleWorkspaceBrowserOpen\(request: DesktopWorkspaceBrowserOpenRequestDetail\)/)
  assert.match(workbenchSource, /context\.updatePreviewState\(\{\s*filePreviewMode: 'browser',\s*lastBrowserUrl: safeUrl,\s*lastBrowserTitle:/)
  assert.match(workbenchSource, /if \(activeMode\.value === 'chat'\) \{\s*await navigateToMode\('split'\)/)
  assert.match(workbenchSource, /window\.addEventListener\(DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST, handleWorkspaceBrowserOpenRequest\)/)
  assert.match(workbenchSource, /window\.removeEventListener\(DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST, handleWorkspaceBrowserOpenRequest\)/)
})
