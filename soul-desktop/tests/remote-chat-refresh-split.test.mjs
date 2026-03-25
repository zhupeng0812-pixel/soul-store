import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant splits session-list refresh and current-chat refresh affordances', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /async function refreshSessionList\(/)
  assert.match(source, /async function refreshCurrentChat\(/)
  assert.match(source, /function handleSessionPickerRefresh\(event: MouseEvent\) \{[\s\S]*void refreshSessionList\(\)/)
  assert.match(source, /aria-label="刷新当前聊天"[\s\S]*@click="void refreshCurrentChat\(\{ forceScrollToBottom: true \}\)"/)
  assert.match(source, /defineExpose\(\{[\s\S]*refreshSessionList,[\s\S]*refreshCurrentChat,[\s\S]*openSession,/)
})

test('desktop assistant panels expose split refresh capabilities', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /async function refreshSessionList\(/)
  assert.match(source, /async function refreshCurrentChat\(/)
  assert.match(source, /defineExpose\(\{[\s\S]*refreshSessionList,[\s\S]*refreshCurrentChat,[\s\S]*openSession,/)
})

test('workspace collaboration refresh commands call both split refresh capabilities', async () => {
  const collaborateSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceCollaborateView.vue', import.meta.url),
    'utf8',
  )
  const workbenchSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(collaborateSource, /refreshSessionList: \(\) => Promise<void>/)
  assert.match(collaborateSource, /refreshCurrentChat: \(options\?: \{ forceScrollToBottom\?: boolean \}\) => Promise<void>/)
  assert.match(collaborateSource, /await assistantPanelRef\.value\?\.refreshSessionList\(\)/)
  assert.match(collaborateSource, /await assistantPanelRef\.value\?\.refreshCurrentChat\(\{ forceScrollToBottom: true \}\)/)

  assert.match(workbenchSource, /refreshSessionList: \(\) => Promise<void>/)
  assert.match(workbenchSource, /refreshCurrentChat: \(options\?: \{ forceScrollToBottom\?: boolean \}\) => Promise<void>/)
  assert.match(workbenchSource, /await assistantPanelRef\.value\?\.refreshSessionList\(\)/)
  assert.match(workbenchSource, /await assistantPanelRef\.value\?\.refreshCurrentChat\(\{ forceScrollToBottom: true \}\)/)
})
