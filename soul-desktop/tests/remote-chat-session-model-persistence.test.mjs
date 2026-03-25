import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant persists per-session model through server-backed session metadata', async () => {
  const panelSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )
  const cloudSource = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(panelSource, /function buildSessionModelMap\(sessions: RemoteSessionSummary\[\]\)/)
  assert.match(panelSource, /const nextSessionModelFullNames = buildSessionModelMap\(remoteSessions\.value\)/)
  assert.match(panelSource, /desktopApi\.cloud\.updateChatSession\(\s*props\.workspace\.remoteInstanceId,\s*targetSessionKey,\s*\{ model: resolvedModelFullName \},?\s*\)/)
  assert.match(panelSource, /const requestedSessionModel = normalizeRemoteModelFullName\(slashSelectedModel\)/)
  assert.match(panelSource, /model: requestedSessionModel,/)
  assert.match(panelSource, /summaryFingerprint: getRemoteSessionSummary\(sessionKey\)\?\.summaryFingerprint \|\| null/)
  assert.match(cloudSource, /export async function updateRemoteChatSession\(instanceId, sessionKey, patch = \{\}\)/)
  assert.match(cloudSource, /model: item\.model \|\| null,/)
  assert.match(cloudSource, /remoteSummaryFingerprint: null,/)
  assert.match(cloudSource, /lastRemoteSummarySyncedAt: payload\.syncedAt,/)
  assert.match(cloudSource, /remoteCacheStatus: resolveRemoteSessionCacheStatus\(/)
  assert.match(cloudSource, /lastRemoteMessagesSyncedAt: new Date\(\)\.toISOString\(\),/)
})
