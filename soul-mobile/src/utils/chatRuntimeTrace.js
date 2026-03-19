export const REMOTE_TRACE_MESSAGE_PREFIX = 'remote-trace';

function getMessageId(message) {
  return String(message?.id || message?.messageId || '');
}

function getMessageCreatedAt(message) {
  return message?.created_at || message?.createdAt || null;
}

function toTimestamp(value) {
  const timestamp = Date.parse(String(value || ''));
  return Number.isFinite(timestamp) ? timestamp : null;
}

export function normalizeRuntimeTraceText(value) {
  const text = String(value || '').trim();
  return text || '';
}

export function buildRuntimeTraceMessageId(sessionKey, scope) {
  return [
    REMOTE_TRACE_MESSAGE_PREFIX,
    sessionKey || 'session',
    'trace',
    scope || 'active',
  ]
    .filter(Boolean)
    .join(':');
}

export function createRuntimeTraceSnapshot(sessionKey, scope) {
  return {
    messageId: buildRuntimeTraceMessageId(sessionKey, scope),
    scope,
    statusLabel: '',
    statusDetail: '',
    reasoning: '',
    tools: new Map(),
  };
}

export function getRuntimeTraceScope(payload = {}) {
  return normalizeRuntimeTraceText(payload.runId) || 'active';
}

export function getRuntimeTraceTimestamp(payload = {}) {
  const ts = Number(payload.ts);
  if (Number.isFinite(ts) && ts > 0) {
    return new Date(ts).toISOString();
  }
  return new Date().toISOString();
}

export function isRuntimeTraceMessage(message) {
  return (
    message?.role === 'system' &&
    getMessageId(message).startsWith(`${REMOTE_TRACE_MESSAGE_PREFIX}:`)
  );
}

export function getRuntimeTraceLines(message) {
  return String(message?.content || '')
    .split('\n')
    .map((line) => line.replace(/\*\*/g, '').trim())
    .filter(Boolean);
}

export function getRuntimeTraceTitle(message) {
  return getRuntimeTraceLines(message)[0] || '运行过程';
}

export function getRuntimeTraceDetail(message) {
  const details = getRuntimeTraceLines(message).slice(1);
  return (
    details.find((line) => !['思考', '工具调用', '运行过程'].includes(String(line).trim())) ||
    details[0] ||
    ''
  );
}

export function formatRuntimeStatusPhase(phase) {
  switch (phase) {
    case 'start':
      return '开始处理请求';
    case 'answering':
      return '正在生成回复';
    case 'end':
      return '本轮处理完成';
    case 'error':
      return '处理失败';
    default:
      return phase ? `状态更新：${phase}` : '状态更新';
  }
}

export function formatRuntimeToolPhase(phase) {
  switch (phase) {
    case 'start':
      return '开始执行';
    case 'partial':
      return '返回中间结果';
    case 'result':
      return '执行完成';
    case 'error':
      return '执行失败';
    default:
      return phase ? `阶段：${phase}` : '';
  }
}

export function buildRuntimeTraceMarkdown(snapshot = {}) {
  const lines = ['**运行过程**'];
  const statusLabel = String(snapshot.statusLabel || '').trim();
  const statusDetail = String(snapshot.statusDetail || '').trim();
  const reasoning = String(snapshot.reasoning || '').trim();
  const tools = Array.isArray(snapshot.tools) ? snapshot.tools : [];

  if (statusLabel || statusDetail) {
    lines.push('');
    if (statusLabel && statusDetail) {
      lines.push(`当前状态：${statusLabel} · ${statusDetail}`);
    } else if (statusLabel) {
      lines.push(`当前状态：${statusLabel}`);
    } else {
      lines.push(`当前状态：${statusDetail}`);
    }
  }

  if (reasoning) {
    lines.push('', '**思考**', '', reasoning);
  }

  if (tools.length > 0) {
    lines.push('', '**工具调用**');
    tools.forEach((tool) => {
      const toolName = String(tool?.toolName || 'tool').trim() || 'tool';
      const phaseLabel = String(tool?.phaseLabel || '').trim();
      const argsSummary = String(tool?.argsSummary || '').trim();
      const resultSummary = String(tool?.resultSummary || '').trim();
      const isError = Boolean(tool?.isError);

      lines.push('');
      lines.push(phaseLabel ? `\`${toolName}\` · ${phaseLabel}` : `\`${toolName}\``);
      if (argsSummary) {
        lines.push(`参数：${argsSummary}`);
      }
      if (resultSummary) {
        lines.push(`${isError ? '错误' : '结果'}：${resultSummary}`);
      } else if (isError) {
        lines.push('错误：工具执行失败');
      }
    });
  }

  if (lines.length === 1) {
    lines.push('', '等待运行事件...');
  }

  return lines.join('\n');
}

export function mergeMessagesWithRuntimeTraces(fetchedMessages = [], localMessages = []) {
  if (!Array.isArray(localMessages) || localMessages.length === 0) {
    return Array.isArray(fetchedMessages) ? [...fetchedMessages] : [];
  }

  const runtimeMessages = localMessages.filter(isRuntimeTraceMessage);
  if (runtimeMessages.length === 0) {
    return Array.isArray(fetchedMessages) ? [...fetchedMessages] : [];
  }

  const fetchedIds = new Set(
    fetchedMessages.map((message) => getMessageId(message)).filter(Boolean)
  );

  return [...fetchedMessages, ...runtimeMessages.filter((message) => !fetchedIds.has(getMessageId(message)))]
    .map((message, index) => ({ message, index }))
    .sort((left, right) => {
      const leftTimestamp = toTimestamp(getMessageCreatedAt(left.message));
      const rightTimestamp = toTimestamp(getMessageCreatedAt(right.message));
      if (leftTimestamp == null && rightTimestamp == null) return left.index - right.index;
      if (leftTimestamp == null) return 1;
      if (rightTimestamp == null) return -1;
      if (leftTimestamp === rightTimestamp) return left.index - right.index;
      return leftTimestamp - rightTimestamp;
    })
    .map((entry) => entry.message);
}
