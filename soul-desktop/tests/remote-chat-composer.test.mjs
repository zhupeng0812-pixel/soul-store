import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant composer uses a textarea with bounded autosize', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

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

  assert.match(source, /desktop-remote-chat-bubble relative max-w-full rounded-\[14px\]/)
  assert.match(source, /desktop-remote-chat-bubble desktop-remote-chat-bubble-stream max-w-full rounded-\[14px\]/)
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

test('remote assistant sends the current file as an attachment for normal messages', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /function buildRemoteEntryAttachment\(entry: DesktopFileEntry \| null \| undefined\)/)
  assert.match(source, /const currentEntryAttachment =\s*slashMode \|\| options\?\.retryMessageId \? null : buildRemoteEntryAttachment\(props\.currentEntry \|\| null\)/)
  assert.match(source, /const attachments = \[\s*\.\.\.pendingRetryAttachments,\s*\.\.\.autoMentionAttachments,\s*\.\.\.\(currentEntryAttachment \? \[currentEntryAttachment\] : \[\]\),\s*\]\.filter\(/)
})
