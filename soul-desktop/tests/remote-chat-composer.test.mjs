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

test('remote assistant chat bubbles can expand to the full message row width', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /desktop-remote-chat-bubble relative max-w-full rounded-\[14px\]/)
  assert.match(source, /desktop-remote-chat-bubble desktop-remote-chat-bubble-stream max-w-full rounded-\[14px\]/)
})
