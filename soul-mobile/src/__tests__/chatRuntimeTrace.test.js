import {
  buildRuntimeTraceMarkdown,
  getRuntimeTraceDetail,
  getRuntimeTraceTitle,
  isRuntimeTraceMessage,
  mergeMessagesWithRuntimeTraces,
} from '../utils/chatRuntimeTrace';

describe('chatRuntimeTrace', () => {
  test('buildRuntimeTraceMarkdown combines status, reasoning, and tool output', () => {
    const markdown = buildRuntimeTraceMarkdown({
      statusLabel: '正在生成回复',
      statusDetail: '已整理上下文',
      reasoning: '先确认需求，再生成结果。',
      tools: [
        {
          toolName: 'read',
          phaseLabel: '执行完成',
          argsSummary: '{"path":"README.md"}',
          resultSummary: '读取完成',
          isError: false,
        },
      ],
    });

    expect(markdown).toContain('**运行过程**');
    expect(markdown).toContain('当前状态：正在生成回复 · 已整理上下文');
    expect(markdown).toContain('**思考**');
    expect(markdown).toContain('先确认需求，再生成结果。');
    expect(markdown).toContain('`read` · 执行完成');
    expect(markdown).toContain('参数：{"path":"README.md"}');
    expect(markdown).toContain('结果：读取完成');
  });

  test('trace helpers expose title and summary detail', () => {
    const message = {
      id: 'remote-trace:session-a:trace:run-1',
      role: 'system',
      content: [
        '**运行过程**',
        '',
        '当前状态：开始处理请求 · 正在分析文件',
        '',
        '**思考**',
        '',
        '先整理上下文。',
      ].join('\n'),
    };

    expect(isRuntimeTraceMessage(message)).toBe(true);
    expect(getRuntimeTraceTitle(message)).toBe('运行过程');
    expect(getRuntimeTraceDetail(message)).toBe('当前状态：开始处理请求 · 正在分析文件');
  });

  test('mergeMessagesWithRuntimeTraces preserves local runtime messages by timestamp', () => {
    const fetchedMessages = [
      {
        id: 'user-1',
        role: 'user',
        content: 'hello',
        created_at: '2026-03-18T10:00:00.000Z',
      },
      {
        id: 'assistant-1',
        role: 'assistant',
        content: 'world',
        created_at: '2026-03-18T10:00:03.000Z',
      },
    ];
    const localMessages = [
      ...fetchedMessages,
      {
        id: 'remote-trace:session-a:trace:run-1',
        role: 'system',
        content: '**运行过程**\n\n当前状态：正在生成回复',
        created_at: '2026-03-18T10:00:02.000Z',
      },
    ];

    const merged = mergeMessagesWithRuntimeTraces(fetchedMessages, localMessages);

    expect(merged.map((message) => message.id)).toEqual([
      'user-1',
      'remote-trace:session-a:trace:run-1',
      'assistant-1',
    ]);
  });
});
