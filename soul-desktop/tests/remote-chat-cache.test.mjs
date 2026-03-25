import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildRemoteSessionSummaryFingerprint,
  buildRemoteWorkspaceScopeKey,
  resolveRemoteSessionCacheStatus,
} from '../src/desktop/utils/remote-chat-cache.mjs'

test('buildRemoteWorkspaceScopeKey normalizes the cloud workspace scope', () => {
  assert.equal(
    buildRemoteWorkspaceScopeKey({
      serverOrigin: 'https://soulstore.ciqtek.com/',
      accountId: 'user-1',
      workspaceId: 'ws-1',
      remoteInstanceId: 'instance-1',
    }),
    'https://soulstore.ciqtek.com::user-1::ws-1::instance-1',
  )
  assert.equal(buildRemoteWorkspaceScopeKey({ workspaceId: 'ws-1' }), null)
})

test('buildRemoteSessionSummaryFingerprint only tracks summary-level freshness fields', () => {
  const first = buildRemoteSessionSummaryFingerprint({
    title: '分析会话',
    model: 'openrouter/z-ai/glm-5-turbo',
    messageCount: 12,
    lastMessageAt: '2026-03-25T09:20:00.000Z',
    totalTokens: 4096,
  })
  const second = buildRemoteSessionSummaryFingerprint({
    title: '分析会话',
    model: 'openrouter/z-ai/glm-5-turbo',
    messageCount: 12,
    lastMessageAt: '2026-03-25T09:20:00.000Z',
    totalTokens: 4096,
    firstMessage: '这个字段不应影响 fingerprint',
  })

  assert.equal(first, second)
})

test('resolveRemoteSessionCacheStatus marks changed summaries as dirty', () => {
  assert.equal(
    resolveRemoteSessionCacheStatus({
      syncedFingerprint: 'a',
      latestFingerprint: 'b',
      lastRemoteMessagesSyncedAt: '2026-03-25T09:00:00.000Z',
      currentStatus: 'fresh',
    }),
    'dirty',
  )
  assert.equal(
    resolveRemoteSessionCacheStatus({
      syncedFingerprint: 'a',
      latestFingerprint: 'a',
      lastRemoteMessagesSyncedAt: '2026-03-25T09:00:00.000Z',
      currentStatus: 'dirty',
    }),
    'fresh',
  )
  assert.equal(
    resolveRemoteSessionCacheStatus({
      syncedFingerprint: null,
      latestFingerprint: '',
      currentStatus: 'error',
    }),
    'error',
  )
})
