import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant restores cached messages before deciding whether to revalidate from remote', async () => {
  const panelSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )
  const cloudSource = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(panelSource, /function shouldRefreshMessagesForSession\(/)
  assert.match(panelSource, /async function revalidateActiveSessionFromRemote\(/)
  assert.match(
    panelSource,
    /if \(restoreMessagesFromWorkspaceCache\(sessionKey\)\) \{\s*void revalidateActiveSessionFromRemote\(\{ forceScrollToBottom: true \}\)\.catch\(\(\) => \{\}\)/,
  )
  assert.match(
    panelSource,
    /if \(await hydrateMessagesFromLocalSession\(sessionKey\)\.catch\(\(\) => false\)\) \{\s*void revalidateActiveSessionFromRemote\(\{ forceScrollToBottom: true \}\)\.catch\(\(\) => \{\}\)/,
  )
  assert.match(panelSource, /await revalidateActiveSessionFromRemote\(\{ forceScrollToBottom: true \}\)/)
  assert.doesNotMatch(
    panelSource,
    /if \(loadedMessageSessionKey\.value && loadedMessageSessionKey\.value !== sessionKey\) \{\s*clearRemoteTraceState\(\)\s*chatMessages\.value = \[\]/,
  )
  assert.match(cloudSource, /summaryFingerprint: buildRemoteSessionSummaryFingerprint\(/)
  assert.match(cloudSource, /lastRemoteSummarySyncedAt: payload\.syncedAt,/)
  assert.match(cloudSource, /remoteCacheStatus: resolveRemoteSessionCacheStatus\(/)
  assert.match(cloudSource, /remoteSummaryFingerprint:\s*typeof options\.summaryFingerprint === 'string'/)
})
