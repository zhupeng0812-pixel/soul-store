import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildRemoteTraceMarkdown,
  formatRemoteChatMessageForCopy,
  formatRemoteChatMessageForQuote,
  getRemoteTraceDetail,
  getRemoteTraceTitle,
  isRemoteTraceMessage,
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

test('formatRemoteChatMessageForCopy includes only content and attachments', () => {
  const text = formatRemoteChatMessageForCopy(sampleMessage)

  assert.doesNotMatch(text, /^\[/)
  assert.doesNotMatch(text, /AI|用户|系统/)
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

  assert.equal(text, '系统提示')
})

test('buildRemoteTraceMarkdown merges process, reasoning, and tools into one block', () => {
  const markdown = buildRemoteTraceMarkdown({
    statusLabel: '正在生成回复',
    statusDetail: '已读取 2 个文件',
    reasoning: '先整理需求，再输出结果。',
    tools: [
      {
        toolName: 'read',
        phaseLabel: '执行完成',
        argsSummary: 'MEMORY.md',
        resultSummary: 'loaded',
        isError: false,
      },
      {
        toolName: 'grep',
        phaseLabel: '执行失败',
        argsSummary: 'REMOTE_TRACE',
        resultSummary: 'permission denied',
        isError: true,
      },
    ],
  })

  assert.match(markdown, /\*\*运行过程\*\*/)
  assert.match(markdown, /当前状态：正在生成回复 · 已读取 2 个文件/)
  assert.match(markdown, /\*\*思考\*\*/)
  assert.match(markdown, /先整理需求，再输出结果。/)
  assert.match(markdown, /\*\*工具调用\*\*/)
  assert.match(markdown, /`read` · 执行完成/)
  assert.match(markdown, /关键信息：MEMORY\.md/)
  assert.match(markdown, /结果：loaded/)
  assert.match(markdown, /`grep` · 执行失败/)
  assert.match(markdown, /错误：permission denied/)
})

test('buildRemoteTraceMarkdown condenses structured args and results to key details', () => {
  const markdown = buildRemoteTraceMarkdown({
    statusLabel: '正在生成回复',
    statusDetail: JSON.stringify({
      path: 'docs/spec.md',
      query: 'remote trace',
      blob: 'x'.repeat(240),
    }),
    reasoning: `第一步检查 trace 展示。第二步只保留关键字段。${'补充说明'.repeat(40)}`,
    tools: [
      {
        toolName: 'search',
        phaseLabel: '执行完成',
        argsSummary: JSON.stringify({
          path: 'docs/spec.md',
          query: 'remote trace',
          limit: 20,
          raw: 'y'.repeat(240),
        }),
        resultSummary: JSON.stringify({
          matches: 12,
          items: ['a.md', 'b.md', 'c.md', 'd.md'],
          preview: 'z'.repeat(240),
        }),
        isError: false,
      },
    ],
  })

  assert.match(markdown, /当前状态：正在生成回复 · path=docs\/spec\.md · query=remote trace · blob=/)
  assert.doesNotMatch(markdown, /x{80,}/)
  assert.match(markdown, /关键信息：path=docs\/spec\.md · query=remote trace · limit=20/)
  assert.doesNotMatch(markdown, /y{80,}/)
  assert.match(markdown, /结果：matches=12 · items=a\.md, b\.md, c\.md 等 4 项 · preview=/)
  assert.doesNotMatch(markdown, /z{80,}/)
  assert.match(markdown, /第一步检查 trace 展示。第二步只保留关键字段。/)
})

test('trace helpers derive collapsed summary from the merged block', () => {
  const traceMessage = {
    messageId: 'remote-trace:session-a:trace:run-1',
    role: 'system',
    content: buildRemoteTraceMarkdown({
      statusLabel: '开始处理请求',
      statusDetail: '准备工具调用',
      tools: [],
    }),
  }

  assert.equal(isRemoteTraceMessage(traceMessage), true)
  assert.equal(getRemoteTraceTitle(traceMessage), '运行过程')
  assert.equal(getRemoteTraceDetail(traceMessage), '当前状态：开始处理请求 · 准备工具调用')
})
