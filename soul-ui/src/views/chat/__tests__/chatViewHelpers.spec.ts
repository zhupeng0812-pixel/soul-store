import { describe, expect, it } from 'vitest'
import type { ChatMessageResponse, ChatSessionResponse } from '../../../types'
import {
  buildSessionListItems,
  formatMessageForCopy,
  formatMessageForQuote,
} from '../chatViewHelpers'

function makeSession(sessionKey: string, lastMessageAt: string | null): ChatSessionResponse {
  return {
    session_key: sessionKey,
    instance_id: 'inst-1',
    owner_id: null,
    model: null,
    message_count: 1,
    last_message_at: lastMessageAt,
    first_message: sessionKey,
    title: sessionKey,
    total_tokens: 0,
  }
}

const sampleMessage: ChatMessageResponse = {
  id: 'msg-1',
  instance_id: 'inst-1',
  session_key: 'session-a',
  role: 'assistant',
  content: '第一行\n第二行',
  metadata_json: null,
  run_id: null,
  parent_message_id: null,
  created_at: '2026-03-12T02:30:00.000Z',
  attachments: [
    {
      type: 'file',
      path: 'uploads/report.md',
      name: 'report.md',
      size: 1024,
    },
  ],
}

describe('buildSessionListItems', () => {
  it('adds dividers for non-today sessions and skips today divider', () => {
    const sessions = [
      makeSession('today-a', '2026-03-12T08:00:00.000Z'),
      makeSession('yesterday-a', '2026-03-11T08:00:00.000Z'),
      makeSession('yesterday-b', '2026-03-11T06:00:00.000Z'),
      makeSession('older-a', '2026-03-09T09:00:00.000Z'),
    ]

    const items = buildSessionListItems(sessions, new Date('2026-03-12T10:00:00.000Z'))

    expect(items.map((item) => item.type)).toEqual([
      'session',
      'divider',
      'session',
      'session',
      'divider',
      'session',
    ])
    expect(items[1]).toMatchObject({ type: 'divider', label: '2026/3/11' })
    expect(items[4]).toMatchObject({ type: 'divider', label: '2026/3/9' })
  })
})

describe('message formatting helpers', () => {
  it('formats copy text with only content and attachments', () => {
    const text = formatMessageForCopy(sampleMessage)
    expect(text).not.toContain('[AI]')
    expect(text).not.toContain('用户')
    expect(text).not.toContain('2026')
    expect(text).toContain('第一行')
    expect(text).toContain('附件：report.md')
  })

  it('formats quote text as markdown blockquote', () => {
    const text = formatMessageForQuote(sampleMessage)
    expect(text).toContain('> 引用 AI')
    expect(text).toContain('> 第一行')
    expect(text).toContain('> 第二行')
    expect(text).toContain('> 附件：report.md')
  })
})
