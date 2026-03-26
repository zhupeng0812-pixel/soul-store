import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant composer uses a textarea with bounded autosize', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const composer = ref\(String\(workspaceContext\.workspaceState\.value\?\.chatComposerDraft \|\| ''\)\)/)
  assert.match(source, /workspaceContext\.persistWorkspaceState\(\{ chatComposerDraft: value \|\| null \}\)/)
  assert.match(source, /composer\.value = String\(workspaceContext\.workspaceState\.value\?\.chatComposerDraft \|\| ''\)/)
  assert.match(
    source,
    /<NInput[\s\S]*?v-model:value="composer"[\s\S]*?type="textarea"[\s\S]*?:autosize="\{ minRows: 1, maxRows: 6 \}"/,
  )
  assert.match(source, /placeholder="输入消息\.\.\."/)
  assert.match(source, /desktop-remote-chat-model-trigger inline-flex w-\[270px\] max-w-\[270px\] shrink-0 items-center/)
  assert.doesNotMatch(source, /const slashCommandNotice = computed\(/)
  assert.doesNotMatch(source, /Slash 命令会原样发送到当前远程实例，由 OpenClaw 在实例侧执行。/)
})

test('remote assistant primary action switches to stop while awaiting reply', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const stoppingRemoteReply = ref\(false\)/)
  assert.match(source, /async function requestStopCurrentReply\(\)[\s\S]*?message: '\/stop'/)
  assert.match(source, /completeRemoteReplyPerf\('reply\.completed', \{ source: 'stop' \}\)[\s\S]*?finishReplyWait\(\)/)
  assert.match(source, /@click="void handleComposerPrimaryAction\(\)"/)
  assert.match(source, /\{\{ awaitingRemoteReply \? \(stoppingRemoteReply \? '停止中' : '停止'\) : '发送' \}\}/)
})

test('remote assistant toolbar adds a new-session button before export', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /aria-label="新建会话"[\s\S]*?@click="startNewSession"/)
  assert.match(source, /<DesktopIcon name="plus" :size="14" \/>[\s\S]*?新建会话/)
  assert.match(source, /新建会话[\s\S]*?<NDropdown trigger="click" :options="chatExportOptions" @select="handleChatExportSelect">/)
})

test('remote assistant sidebar toggle button uses high-contrast toolbar styling', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /class="desktop-remote-chat-toolbar-button inline-flex h-8 w-8 items-center justify-center rounded-\[10px\]"/)
  assert.match(source, /background: color-mix\(in srgb, var\(--desktop-panel-muted-bg\) 84%, var\(--desktop-border-strong\) 16%\);/)
  assert.match(source, /box-shadow: inset 0 0 0 1px color-mix\(in srgb, var\(--desktop-border-strong\) 78%, transparent\);/)
  assert.match(source, /color: color-mix\(in srgb, var\(--desktop-text\) 82%, var\(--desktop-soft\) 18%\);/)
  assert.match(source, /background: color-mix\(in srgb, var\(--desktop-panel-muted-bg\) 62%, var\(--desktop-highlight\) 38%\);/)
})

test('remote assistant chat bubbles can expand to the full message row width', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /desktop-remote-chat-bubble relative max-w-full rounded-\[14px\] px-3 py-2 text-\[14px\] leading-\[1\.6\]/)
  assert.match(source, /desktop-remote-chat-bubble desktop-remote-chat-bubble-stream max-w-full rounded-\[14px\] px-3 py-2 text-\[14px\] leading-\[1\.6\]/)
})

test('desktop chat panels use 14px message bubbles', async () => {
  const remoteSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )
  const localSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(remoteSource, /desktop-remote-chat-bubble relative max-w-full rounded-\[14px\] px-3 py-2 text-\[14px\] leading-\[1\.6\]/)
  assert.match(remoteSource, /desktop-remote-chat-bubble desktop-remote-chat-bubble-stream max-w-full rounded-\[14px\] px-3 py-2 text-\[14px\] leading-\[1\.6\]/)
  assert.match(localSource, /desktop-local-chat-bubble max-w-\[95%\] rounded-\[14px\] px-3 py-2 text-\[14px\] leading-\[1\.6\]/)
  assert.match(localSource, /desktop-local-chat-bubble desktop-local-chat-bubble-stream max-w-\[95%\] rounded-\[14px\] px-3 py-2 text-\[14px\] leading-\[1\.6\]/)
})

test('remote assistant markdown tables use bubble-friendly table styling', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /:class="item\.role === 'user' && item\.status !== 'failed' \? 'prose-invert prose-user' : ''"/)
  assert.match(source, /\.prose :deep\(table\) \{[\s\S]*overflow-x: auto;[\s\S]*border-radius: 12px;/)
  assert.match(source, /\.prose :deep\(tbody tr:nth-child\(2n\) td\)/)
  assert.match(source, /\.prose-user :deep\(table\) \{[\s\S]*linear-gradient\(180deg, rgba\(30, 64, 175, 0\.34\), rgba\(30, 41, 59, 0\.26\)\);/)
  assert.match(source, /\.prose-user :deep\(th\),[\s\S]*\.prose-user :deep\(td\) \{[\s\S]*color: #fff;/)
  assert.match(source, /\.prose-user :deep\(tbody tr:nth-child\(2n\) td\) \{[\s\S]*background: rgba\(15, 23, 42, 0\.14\);/)
})

test('remote assistant inline code wraps long quoted paths without affecting fenced code blocks', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /\.prose :deep\(code\) \{[\s\S]*overflow-wrap: anywhere;[\s\S]*word-break: break-word;[\s\S]*white-space: break-spaces;/)
  assert.match(source, /\.prose :deep\(pre code\) \{[\s\S]*overflow-wrap: normal;[\s\S]*word-break: normal;[\s\S]*white-space: pre;/)
})

test('remote assistant attachment cards constrain long names before the file tag', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /<div class="min-w-0 flex-1 overflow-hidden">/)
  assert.match(source, /<DesktopOverflowTooltip[\s\S]*?tag="div"[\s\S]*?class="block w-full truncate font-medium"[\s\S]*?:content="attachment\.name"/)
  assert.match(source, /<DesktopOverflowTooltip[\s\S]*?tag="div"[\s\S]*?class="mt-1 block w-full truncate opacity-70"[\s\S]*?:content="attachment\.path"/)
})

test('remote assistant opens clicked message links in the embedded browser pane', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import \{ useRoute, useRouter \} from 'vue-router'/)
  assert.match(source, /const route = useRoute\(\)/)
  assert.match(source, /workspaceContext\.updatePreviewState\(\{\s*filePreviewMode: 'browser',\s*lastBrowserUrl: targetUrl,\s*lastBrowserTitle: null,\s*\}\)/)
  assert.match(source, /if \(!\(route\.name === 'DesktopWorkspace' && String\(route\.query\.mode \|\| ''\)\.trim\(\) === 'split'\)\) \{/)
  assert.match(source, /await router\.push\(\{\s*path: `\/desktop\/workspaces\/\$\{props\.workspace\.workspaceId\}`,\s*query: \{ mode: 'split' \},\s*\}\)/)
  assert.doesNotMatch(source, /await desktopApi\.app\.openExternal\(targetUrl\)/)
})

test('remote assistant model picker highlights the effective current model row', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /findRemoteModelBindingByTarget,/)
  assert.match(source, /function resolveStoredRemoteModelFullName\(value: string \| null \| undefined\)/)
  assert.match(source, /return findRemoteModelBindingByTarget\(remoteInstanceModels\.value, normalized\)\?\.fullName \|\| normalized/)
  assert.match(source, /const pendingSessionModelOverrides = ref<Record<string, string>>\(\{\}\)/)
  assert.match(source, /findRemoteModelBindingByTarget\(remoteInstanceModels\.value, currentModelFullName\.value\)/)
  assert.match(source, /currentModelFullName\.value = resolveStoredRemoteModelFullName\(getRememberedSessionModel\(sessionKey\)\)/)
  assert.match(source, /const nextSessionModelFullNames = buildSessionModelMap\(remoteSessions\.value\)/)
  assert.match(source, /const nextPendingOverrides = \{ \.\.\.pendingSessionModelOverrides\.value \}/)
  assert.match(source, /for \(const \[sessionKey, overrideModel\] of Object\.entries\(nextPendingOverrides\)\)/)
  assert.match(source, /nextSessionModelFullNames\[sessionKey\] = overrideModel/)
  assert.match(source, /pendingSessionModelOverrides\.value = nextPendingOverrides/)
  assert.match(source, /rememberSessionModel\(result\.sessionKey, requestedSessionModel, \{\s*preserveUntilRemoteSync: true,\s*\}\)/)
  assert.match(source, /pendingSessionModelOverrides\.value = \{\}/)
  assert.match(source, /function isCurrentRemoteModel\(model: DesktopRemoteRuntimeModel \| null \| undefined\)/)
  assert.match(source, /return String\(model\.fullName \|\| ''\)\.trim\(\) === String\(currentModelBinding\.value\.fullName \|\| ''\)\.trim\(\)/)
  assert.match(source, /const leftBadge = getRemoteModelBadgeLabel\(left\)/)
  assert.match(source, /isCurrentRemoteModel\(model\)\s*\?\s*'desktop-remote-chat-model-option-active'/)
  assert.match(source, /v-if="isCurrentRemoteModel\(model\)"/)
  assert.match(source, /background: color-mix\(in srgb, var\(--desktop-brand-soft\) 88%, white 12%\);/)
  assert.match(source, /box-shadow: inset 0 0 0 1px color-mix\(in srgb, var\(--desktop-brand\) 14%, transparent\);/)
})

test('remote assistant revalidates sessions that were left while a reply was still in flight', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /shouldRefreshRemoteSessionAfterSwitch,/)
  assert.match(source, /const sessionsPendingRemoteRefresh = ref<Record<string, boolean>>\(\{\}\)/)
  assert.match(source, /function markSessionPendingRemoteRefresh\(sessionKey: string \| null \| undefined\)/)
  assert.match(source, /function clearSessionPendingRemoteRefresh\(sessionKey: string \| null \| undefined\)/)
  assert.match(source, /function hasSessionPendingRemoteRefresh\(sessionKey: string \| null \| undefined\)/)
  assert.match(source, /if \(shouldRefreshRemoteSessionAfterSwitch\(\{/)
  assert.match(source, /markSessionPendingRemoteRefresh\(previousSessionKey\)/)
  assert.match(source, /const shouldRefreshRestoredSession = hasSessionPendingRemoteRefresh\(sessionKey\)|void revalidateActiveSessionFromRemote/)
  assert.match(source, /clearSessionPendingRemoteRefresh\(sessionKey\)/)
})

test('remote assistant collapses settled runtime traces instead of hiding them once reply content appears', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /let assistantSeen = Boolean\(String\(liveRemoteReply\.value \|\| ''\)\.trim\(\)\)/)
  assert.match(source, /v-if="isCollapsedRemoteTrace\(item\)"/)
  assert.match(source, /@click\.stop="toggleRemoteTrace\(item\.messageId\)"/)
  assert.match(source, /class="desktop-remote-chat-trace-action shrink-0"/)
  assert.match(source, /class="desktop-remote-chat-trace-action desktop-remote-chat-trace-link"/)
  assert.match(source, /\.desktop-remote-chat-trace-action \{[\s\S]*font-size: 10px;[\s\S]*font-weight: 500;[\s\S]*color: var\(--desktop-brand-strong\);/)
})

test('remote assistant allows in-flight runtime traces to be manually collapsed', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const collapsedRemoteTraceIds = ref<string\[\]>\(\[\]\)/)
  assert.match(source, /function canToggleRemoteTrace\(message: DesktopMessage\) \{\s*return isRemoteTraceMessage\(message\)\s*\}/)
  assert.match(source, /function isCollapsedRemoteTrace\(message: DesktopMessage\) \{[\s\S]*collapsedIds: collapsedRemoteTraceIds\.value/)
  assert.match(source, /function toggleRemoteTrace\(messageId: string\) \{[\s\S]*collapsedIds: collapsedRemoteTraceIds\.value[\s\S]*collapsedRemoteTraceIds\.value = nextState\.collapsedIds/)
})

test('remote assistant only auto-scrolls streaming output while the viewport stays near the bottom', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /isRemoteChatViewportNearBottom,/)
  assert.match(source, /const shouldAutoScrollMessageViewport = ref\(true\)/)
  assert.match(source, /const AUTO_SCROLL_BOTTOM_THRESHOLD_PX = 96/)
  assert.match(source, /const shouldScroll =\s*force\s*\|\|\s*shouldAutoScrollMessageViewport\.value\s*\|\|\s*isRemoteChatViewportNearBottom\(/)
  assert.match(source, /if \(!shouldScroll\) \{\s*return\s*\}/)
  assert.match(source, /shouldAutoScrollMessageViewport\.value = true/)
  assert.match(source, /shouldAutoScrollMessageViewport\.value = isRemoteChatViewportNearBottom\(\{/)
  assert.match(source, /thresholdPx: AUTO_SCROLL_BOTTOM_THRESHOLD_PX/)
})

test('remote chat send disables desktop browser capability payload by default', async () => {
  const cloudSource = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(cloudSource, /function buildDefaultDesktopChatClientCapabilities\(/)
  assert.match(cloudSource, /overrides\?\.client \|\| 'soul-desktop'/)
  assert.match(cloudSource, /const DESKTOP_CHAT_BROWSER_OPEN_ENABLED = false/)
  assert.match(cloudSource, /DESKTOP_CHAT_BROWSER_OPEN_ENABLED[\s\S]*?\?\s*Array\.from/)
  assert.doesNotMatch(cloudSource, /rawVirtualSkills\.map\(\(item\) => String\(item \|\| ''\)\.trim\(\)\)\.filter\(Boolean\), 'desktop_browser_open'/)
  assert.match(cloudSource, /type:\s*'browser\.open'/)
  assert.match(cloudSource, /enabled:\s*DESKTOP_CHAT_BROWSER_OPEN_ENABLED && rawBrowserOpen\.enabled !== false/)
  assert.match(cloudSource, /client_capabilities:\s*buildDefaultDesktopChatClientCapabilities\(payload\.clientCapabilities \|\| null\)/)
})

test('desktop chat bridge types expose optional client capabilities for remote sends', async () => {
  const apiSource = await fs.readFile(
    new URL('../src/desktop/api/desktop.ts', import.meta.url),
    'utf8',
  )
  const typesSource = await fs.readFile(
    new URL('../src/desktop/types.ts', import.meta.url),
    'utf8',
  )

  assert.match(typesSource, /export interface DesktopChatClientCapabilities \{/)
  assert.match(typesSource, /virtualSkills:\s*string\[\]/)
  assert.match(typesSource, /actionType:\s*'browser\.open'/)
  assert.match(typesSource, /clientCapabilities\?: DesktopChatClientCapabilities \| null/)
  assert.match(apiSource, /clientCapabilities\?: DesktopChatClientCapabilities \| null/)
})

test('remote assistant ignores browser open action cards while the feature is disabled', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const DESKTOP_CHAT_BROWSER_OPEN_ENABLED = false/)
  assert.match(source, /interface AssistantBrowserOpenAction \{/)
  assert.match(source, /function extractAssistantBrowserOpenAction\(/)
  assert.match(source, /if \(!DESKTOP_CHAT_BROWSER_OPEN_ENABLED\) return null/)
  assert.match(source, /JSON\.parse\(/)
  assert.match(source, /type === 'browser\.open'/)
  assert.match(source, /normalizeSafeEmbeddedBrowserUrl\(/)
  assert.match(source, /function openAssistantBrowserAction\(/)
  assert.match(source, /DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST/)
  assert.match(source, /dispatchDesktopCommandEvent\(DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST, \{/)
  assert.match(source, /assistantBrowserAction = getAssistantBrowserOpenAction\(item\)/)
  assert.match(source, /在内置浏览器打开/)
  assert.match(source, /复制链接/)
})

test('remote assistant does not auto-attach the current file when sending normal messages', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /function buildRemoteEntryAttachment\(entry: DesktopFileEntry \| null \| undefined\)/)
  assert.doesNotMatch(source, /const currentEntryAttachment =/)
  assert.match(source, /function buildBrowserQuoteAttachments\(\)/)
  assert.match(source, /structureJsonPath,/)
  assert.match(source, /const snapshotPaths = \[\s*item\.request\.structureJsonPath,\s*\]/)
  assert.match(source, /const pendingBrowserSnapshotAttachmentCount = computed\(\(\) => \{/)
  assert.match(source, /页面快照 \$\{pendingBrowserSnapshotAttachmentCount\.value\} 个文件将随消息发送/)
  assert.match(source, /const browserQuoteAttachments = slashMode \? \[\] : buildBrowserQuoteAttachments\(\)/)
  assert.match(source, /const attachments = \[\s*\.\.\.pendingRetryAttachments,\s*\.\.\.browserQuoteAttachments,\s*\.\.\.autoMentionAttachments,\s*\]\.filter\(/)
})
