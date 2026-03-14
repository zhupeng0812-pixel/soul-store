import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildRemoteChatSessionListItems,
  formatRemoteChatSessionTokens,
} from '../src/desktop/utils/remote-chat-session-list.mjs'

test('buildRemoteChatSessionListItems inserts date dividers for non-today sessions', () => {
  const items = buildRemoteChatSessionListItems(
    [
      {
        sessionKey: 'today',
        lastMessageAt: '2026-03-12T12:00:00.000Z',
      },
      {
        sessionKey: 'older-a',
        lastMessageAt: '2026-03-11T12:00:00.000Z',
      },
      {
        sessionKey: 'older-b',
        lastMessageAt: '2026-03-11T08:00:00.000Z',
      },
      {
        sessionKey: 'oldest',
        lastMessageAt: '2026-03-10T12:00:00.000Z',
      },
    ],
    new Date('2026-03-12T15:00:00.000Z'),
  )

  assert.deepEqual(
    items.map((item) => item.type === 'divider' ? `divider:${item.label}` : `session:${item.session.sessionKey}`),
    [
      'session:today',
      'divider:2026/3/11',
      'session:older-a',
      'session:older-b',
      'divider:2026/3/10',
      'session:oldest',
    ],
  )
})

test('formatRemoteChatSessionTokens returns a compact ctx label', () => {
  assert.equal(formatRemoteChatSessionTokens(0), '')
  assert.equal(formatRemoteChatSessionTokens(456), '~456 ctx')
  assert.equal(formatRemoteChatSessionTokens(1540), '~1.5k ctx')
})
