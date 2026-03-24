import test from 'node:test'
import assert from 'node:assert/strict'

import {
  isRemoteChatViewportNearBottom,
  mergeRemoteChatMessages,
  resolveRemoteChatMessagesForSession,
  resolveRemoteSessionKeyAfterRefresh,
  shouldRefreshRemoteSessionAfterSwitch,
} from '../src/desktop/utils/remote-chat.mjs'

test('resolveRemoteSessionKeyAfterRefresh keeps the current session when it is still listed', () => {
  assert.equal(
    resolveRemoteSessionKeyAfterRefresh({
      currentSessionKey: 'session-current',
      restoredSessionKey: 'session-restored',
      remoteSessionKeys: ['session-current', 'session-restored'],
    }),
    'session-current',
  )
})

test('resolveRemoteSessionKeyAfterRefresh preserves an in-flight current session missing from the latest refresh', () => {
  assert.equal(
    resolveRemoteSessionKeyAfterRefresh({
      currentSessionKey: 'session-pending',
      restoredSessionKey: 'session-restored',
      remoteSessionKeys: ['session-restored'],
      preserveMissingCurrentSession: true,
    }),
    'session-pending',
  )
})

test('resolveRemoteSessionKeyAfterRefresh falls back to a restored or first remote session', () => {
  assert.equal(
    resolveRemoteSessionKeyAfterRefresh({
      currentSessionKey: 'session-missing',
      restoredSessionKey: 'session-restored',
      remoteSessionKeys: ['session-restored', 'session-other'],
    }),
    'session-restored',
  )

  assert.equal(
    resolveRemoteSessionKeyAfterRefresh({
      currentSessionKey: 'session-missing',
      restoredSessionKey: 'session-restored',
      remoteSessionKeys: ['session-other'],
    }),
    'session-other',
  )
})

test('shouldRefreshRemoteSessionAfterSwitch marks interrupted reply sessions for revalidation', () => {
  assert.equal(
    shouldRefreshRemoteSessionAfterSwitch({
      previousSessionKey: 'session-a',
      nextSessionKey: 'session-b',
      pendingReplySessionKey: 'session-a',
      activeStreamSessionKey: '',
      awaitingRemoteReply: true,
      streamStatus: 'idle',
    }),
    true,
  )

  assert.equal(
    shouldRefreshRemoteSessionAfterSwitch({
      previousSessionKey: 'session-a',
      nextSessionKey: 'session-b',
      pendingReplySessionKey: '',
      activeStreamSessionKey: 'session-a',
      liveRemoteReply: 'partial reply',
      streamStatus: 'connected',
    }),
    true,
  )

  assert.equal(
    shouldRefreshRemoteSessionAfterSwitch({
      previousSessionKey: 'session-a',
      nextSessionKey: 'session-a',
      pendingReplySessionKey: 'session-a',
      activeStreamSessionKey: 'session-a',
      awaitingRemoteReply: true,
      streamStatus: 'connected',
    }),
    false,
  )

  assert.equal(
    shouldRefreshRemoteSessionAfterSwitch({
      previousSessionKey: 'session-a',
      nextSessionKey: 'session-b',
      pendingReplySessionKey: '',
      activeStreamSessionKey: 'session-a',
      awaitingRemoteReply: false,
      sending: false,
      liveRemoteReply: '',
      streamStatus: 'idle',
    }),
    false,
  )
})

test('isRemoteChatViewportNearBottom only follows when the user stays close to the bottom', () => {
  assert.equal(
    isRemoteChatViewportNearBottom({
      scrollTop: 804,
      clientHeight: 300,
      scrollHeight: 1200,
      thresholdPx: 96,
    }),
    true,
  )

  assert.equal(
    isRemoteChatViewportNearBottom({
      scrollTop: 720,
      clientHeight: 300,
      scrollHeight: 1200,
      thresholdPx: 96,
    }),
    false,
  )

  assert.equal(
    isRemoteChatViewportNearBottom({
      scrollTop: NaN,
      clientHeight: 300,
      scrollHeight: 1200,
      thresholdPx: 96,
    }),
    true,
  )
})

test('mergeRemoteChatMessages preserves recent local messages when the fetched window is stale', () => {
  const merged = mergeRemoteChatMessages(
    [
      {
        messageId: 'remote-1',
        role: 'user',
        content: 'old-1',
        attachments: [],
        createdAt: '2026-03-11T10:00:00.000Z',
      },
      {
        messageId: 'remote-2',
        role: 'assistant',
        content: 'old-2',
        attachments: [],
        createdAt: '2026-03-11T10:01:00.000Z',
      },
    ],
    [
      {
        messageId: 'remote-1',
        role: 'user',
        content: 'old-1',
        attachments: [],
        createdAt: '2026-03-11T10:00:00.000Z',
      },
      {
        messageId: 'local-user',
        role: 'user',
        content: '你好',
        attachments: [],
        createdAt: '2026-03-11T10:05:00.000Z',
      },
      {
        messageId: 'local-assistant',
        role: 'assistant',
        content: '你好，我在。',
        attachments: [],
        createdAt: '2026-03-11T10:05:02.000Z',
      },
    ],
  )

  assert.deepEqual(
    merged.map((item) => item.messageId),
    ['remote-1', 'remote-2', 'local-user', 'local-assistant'],
  )
})

test('mergeRemoteChatMessages drops local synthetic messages once fetched history contains an equivalent reply', () => {
  const merged = mergeRemoteChatMessages(
    [
      {
        messageId: 'remote-user',
        role: 'user',
        content: '你好',
        attachments: [],
        createdAt: '2026-03-11T10:05:00.000Z',
      },
      {
        messageId: 'remote-assistant',
        role: 'assistant',
        content: '你好，我在。',
        attachments: [],
        createdAt: '2026-03-11T10:05:03.000Z',
      },
    ],
    [
      {
        messageId: 'remote-user',
        role: 'user',
        content: '你好',
        attachments: [],
        createdAt: '2026-03-11T10:05:00.000Z',
      },
      {
        messageId: 'synthetic-assistant',
        role: 'assistant',
        content: '你好，我在。',
        attachments: [],
        createdAt: '2026-03-11T10:05:04.000Z',
      },
    ],
  )

  assert.deepEqual(
    merged.map((item) => item.messageId),
    ['remote-user', 'remote-assistant'],
  )
})

test('mergeRemoteChatMessages preserves paginated older messages outside the latest fetched window', () => {
  const merged = mergeRemoteChatMessages(
    [
      {
        messageId: 'remote-2',
        role: 'user',
        content: 'recent-1',
        attachments: [],
        createdAt: '2026-03-11T10:10:00.000Z',
      },
      {
        messageId: 'remote-3',
        role: 'assistant',
        content: 'recent-2',
        attachments: [],
        createdAt: '2026-03-11T10:11:00.000Z',
      },
    ],
    [
      {
        messageId: 'remote-1',
        role: 'user',
        content: 'older',
        attachments: [],
        createdAt: '2026-03-11T10:05:00.000Z',
      },
      {
        messageId: 'remote-2',
        role: 'user',
        content: 'recent-1',
        attachments: [],
        createdAt: '2026-03-11T10:10:00.000Z',
      },
      {
        messageId: 'remote-3',
        role: 'assistant',
        content: 'recent-2',
        attachments: [],
        createdAt: '2026-03-11T10:11:00.000Z',
      },
    ],
  )

  assert.deepEqual(
    merged.map((item) => item.messageId),
    ['remote-1', 'remote-2', 'remote-3'],
  )
})

test('mergeRemoteChatMessages preserves local runtime traces after the assistant reply is fetched', () => {
  const merged = mergeRemoteChatMessages(
    [
      {
        messageId: 'remote-user',
        role: 'user',
        content: '请帮我查下日志',
        attachments: [],
        createdAt: '2026-03-11T10:05:00.000Z',
      },
      {
        messageId: 'remote-assistant',
        role: 'assistant',
        content: '我已经查完了。',
        attachments: [],
        createdAt: '2026-03-11T10:05:20.000Z',
      },
    ],
    [
      {
        messageId: 'remote-user',
        role: 'user',
        content: '请帮我查下日志',
        attachments: [],
        createdAt: '2026-03-11T10:05:00.000Z',
      },
      {
        messageId: 'remote-trace:session-a:trace:run-1',
        role: 'system',
        content: '**运行过程**\n\n当前状态：本轮处理完成\n\n**工具调用**\n\n`logs` · 执行完成\n结果：found 12 lines',
        attachments: [],
        createdAt: '2026-03-11T10:05:10.000Z',
      },
    ],
  )

  assert.deepEqual(
    merged.map((item) => item.messageId),
    ['remote-user', 'remote-trace:session-a:trace:run-1', 'remote-assistant'],
  )
})

test('resolveRemoteChatMessagesForSession replaces stale messages after switching sessions', () => {
  const resolved = resolveRemoteChatMessagesForSession({
    incomingSessionKey: 'session-b',
    loadedSessionKey: 'session-a',
    fetchedMessages: [
      {
        messageId: 'remote-b-1',
        role: 'user',
        content: 'session-b',
        attachments: [],
        createdAt: '2026-03-11T10:06:00.000Z',
      },
    ],
    localMessages: [
      {
        messageId: 'remote-a-1',
        role: 'user',
        content: 'session-a',
        attachments: [],
        createdAt: '2026-03-11T10:05:00.000Z',
      },
    ],
  })

  assert.deepEqual(
    resolved.map((item) => item.messageId),
    ['remote-b-1'],
  )
})
