import test from 'node:test'
import assert from 'node:assert/strict'

import {
  formatRemoteChatMessageForCopy,
  formatRemoteChatMessageForQuote,
} from '../src/desktop/utils/remote-chat-format.mjs'

const sampleMessage = {
  messageId: 'msg-1',
  role: 'assistant',
  content: '第一行\n第二行',
  attachments: [
    {
      type: 'image',
      name: 'diagram.png',
      path: 'uploads/diagram.png',
      size: 1024,
    },
    {
      type: 'file',
      name: 'notes.md',
      path: 'docs/notes.md',
      size: 256,
    },
  ],
  createdAt: '2026-03-12T12:34:56.000Z',
}

test('formatRemoteChatMessageForCopy includes header, content, and attachments', () => {
  const text = formatRemoteChatMessageForCopy(sampleMessage)

  assert.match(text, /^\[AI \| /)
  assert.match(text, /第一行\n第二行/)
  assert.match(text, /附件：diagram\.png（图片）uploads\/diagram\.png/)
  assert.match(text, /附件：notes\.md（文件）docs\/notes\.md/)
})

test('formatRemoteChatMessageForQuote formats every line as a blockquote', () => {
  const text = formatRemoteChatMessageForQuote(sampleMessage)

  assert.match(text, /^> 引用 AI /)
  assert.match(text, /\n> 第一行\n> 第二行\n/)
  assert.match(text, /> 附件：diagram\.png（图片）uploads\/diagram\.png/)
  assert.match(text, /> 附件：notes\.md（文件）docs\/notes\.md/)
  assert.ok(text.endsWith('\n\n'))
})

test('formatRemoteChatMessageForCopy supports system messages without attachments', () => {
  const text = formatRemoteChatMessageForCopy({
    role: 'system',
    content: '系统提示',
    attachments: [],
    createdAt: '',
  })

  assert.equal(text, '[系统]\n系统提示')
})
