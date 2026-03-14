import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildRemoteChatExportFilename,
  exportRemoteChatAsJson,
  exportRemoteChatAsMarkdown,
} from '../src/desktop/utils/remote-chat-export.mjs'

const sampleMessages = [
  {
    messageId: 'msg-1',
    role: 'user',
    content: '你好',
    attachments: [],
    createdAt: '2026-03-12T12:00:00.000Z',
  },
  {
    messageId: 'msg-2',
    role: 'assistant',
    content: '已完成',
    attachments: [
      {
        type: 'file',
        name: 'report.md',
        path: 'exports/report.md',
        size: 1024,
      },
    ],
    createdAt: '2026-03-12T12:01:00.000Z',
  },
]

test('exportRemoteChatAsMarkdown includes header and attachment lines', () => {
  const text = exportRemoteChatAsMarkdown(sampleMessages, {
    workspaceName: 'Demo Workspace',
    sessionKey: 'session-1',
    exportedAt: new Date('2026-03-12T12:05:00.000Z'),
  })

  assert.match(text, /^# 对话记录：Demo Workspace/m)
  assert.match(text, /会话：session-1/)
  assert.match(text, /\*\*用户\*\*/)
  assert.match(text, /\*\*AI\*\*/)
  assert.match(text, /> 附件：report\.md（文件）exports\/report\.md/)
})

test('exportRemoteChatAsJson preserves metadata and messages', () => {
  const text = exportRemoteChatAsJson(sampleMessages, {
    workspaceId: 'workspace-1',
    workspaceName: 'Demo Workspace',
    remoteInstanceId: 'instance-1',
    sessionKey: 'session-1',
  })
  const payload = JSON.parse(text)

  assert.equal(payload.workspace_id, 'workspace-1')
  assert.equal(payload.workspace_name, 'Demo Workspace')
  assert.equal(payload.remote_instance_id, 'instance-1')
  assert.equal(payload.session_key, 'session-1')
  assert.equal(payload.message_count, 2)
  assert.equal(payload.messages[1].attachments[0].path, 'exports/report.md')
})

test('buildRemoteChatExportFilename sanitizes the session key and extension', () => {
  const filename = buildRemoteChatExportFilename({
    sessionKey: 'session:/unsafe name',
    exportedAt: new Date('2026-03-12T12:05:00.000Z'),
    extension: '.md',
  })

  assert.match(filename, /^chat-session-unsafe-name-2026-03-12T12-05-00\.md$/)
})
