import { describe, it, expect, vi, afterEach } from 'vitest'
import { exportChatAsMarkdown, exportChatAsJson, triggerBrowserDownload } from '../chatExport'
import type { ChatMessageResponse } from '../../types'

const sampleMessages: ChatMessageResponse[] = [
  {
    id: 'msg-1',
    instance_id: 'inst-1',
    session_key: 'session-abc',
    role: 'user',
    content: '你好，帮我分析这份数据',
    metadata_json: null,
    run_id: null,
    parent_message_id: null,
    created_at: '2026-03-04T10:00:00.000Z',
    attachments: [
      { type: 'file', path: 'uploads/data.csv', name: 'data.csv', size: 2048 },
    ],
  },
  {
    id: 'msg-2',
    instance_id: 'inst-1',
    session_key: 'session-abc',
    role: 'assistant',
    content: '好的，我来分析这份 CSV 数据...',
    metadata_json: null,
    run_id: null,
    parent_message_id: null,
    created_at: '2026-03-04T10:00:05.000Z',
    attachments: [],
  },
]

describe('exportChatAsMarkdown', () => {
  it('generates markdown with instance name and session key', () => {
    const result = exportChatAsMarkdown(sampleMessages, {
      instanceName: '产品助手',
      sessionKey: 'session-abc',
      exportedAt: new Date('2026-03-04T10:00:00Z'),
    })
    expect(result).toContain('# 对话记录：产品助手')
    expect(result).toContain('会话：session-abc')
  })

  it('includes user and assistant messages with role labels', () => {
    const result = exportChatAsMarkdown(sampleMessages, {
      instanceName: 'Test',
      sessionKey: 'test',
    })
    expect(result).toContain('**用户**')
    expect(result).toContain('**AI**')
    expect(result).toContain('你好，帮我分析这份数据')
    expect(result).toContain('我来分析这份 CSV 数据')
  })

  it('includes attachment info in markdown', () => {
    const result = exportChatAsMarkdown(sampleMessages, {
      instanceName: 'Test',
      sessionKey: 'test',
    })
    expect(result).toContain('data.csv')
    expect(result).toContain('文件')
    expect(result).toContain('uploads/data.csv')
  })

  it('handles empty messages array', () => {
    const result = exportChatAsMarkdown([], {
      instanceName: 'Test',
      sessionKey: 'empty',
    })
    expect(result).toContain('# 对话记录：Test')
    expect(result).not.toContain('**用户**')
  })

  it('handles null content gracefully', () => {
    const msgs: ChatMessageResponse[] = [{
      ...(sampleMessages[0] as ChatMessageResponse),
      content: null as unknown as string,
    }]
    const result = exportChatAsMarkdown(msgs, { instanceName: 'T', sessionKey: 's' })
    expect(result).toBeDefined()
  })

  it('supports exporting snippets without header metadata', () => {
    const result = exportChatAsMarkdown(sampleMessages, {
      instanceName: 'Test',
      sessionKey: 'test',
      includeHeader: false,
    })
    expect(result).not.toContain('# 对话记录：')
    expect(result).toContain('**用户**')
  })

  it('supports omitting exported and message timestamps', () => {
    const result = exportChatAsMarkdown(sampleMessages, {
      instanceName: 'Test',
      sessionKey: 'test',
      includeExportedAt: false,
      includeMessageTime: false,
      exportedAt: new Date('2026-03-04T10:00:00Z'),
    })
    expect(result).not.toContain('导出时间：')
    expect(result).toContain('**用户**：')
    expect(result).not.toContain('10:00:00')
  })
})

describe('exportChatAsJson', () => {
  it('returns valid JSON string', () => {
    const result = exportChatAsJson(sampleMessages, {
      instanceId: 'inst-1',
      instanceName: '产品助手',
      sessionKey: 'session-abc',
    })
    const parsed = JSON.parse(result)
    expect(parsed.instance_id).toBe('inst-1')
    expect(parsed.instance_name).toBe('产品助手')
    expect(parsed.session_key).toBe('session-abc')
    expect(parsed.message_count).toBe(2)
    expect(parsed.messages).toHaveLength(2)
  })

  it('includes exported_at timestamp', () => {
    const result = exportChatAsJson(sampleMessages, {
      instanceId: 'inst-1',
      instanceName: 'T',
      sessionKey: null,
    })
    const parsed = JSON.parse(result)
    expect(parsed.exported_at).toBeDefined()
    expect(new Date(parsed.exported_at)).toBeInstanceOf(Date)
  })

  it('handles null session key', () => {
    const result = exportChatAsJson([], {
      instanceId: 'inst-1',
      instanceName: 'T',
      sessionKey: null,
    })
    const parsed = JSON.parse(result)
    expect(parsed.session_key).toBeNull()
    expect(parsed.messages).toHaveLength(0)
  })
})

describe('triggerBrowserDownload', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('creates a download link and clicks it', () => {
    const mockClick = vi.fn()
    const mockCreateElement = vi.spyOn(document, 'createElement').mockReturnValue({
      href: '',
      download: '',
      click: mockClick,
    } as unknown as HTMLAnchorElement)
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:test')
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})

    triggerBrowserDownload('content', 'test.md', 'text/markdown')

    expect(mockCreateElement).toHaveBeenCalledWith('a')
    expect(mockClick).toHaveBeenCalled()
  })
})
