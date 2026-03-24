import { API_BASE_URL } from '../constants/config';
import { getAccessToken, refreshAccessToken } from './client';

async function requestWithToken(url, token, options = {}) {
  const headers = {
    ...(options.headers || {}),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  return await fetch(url, {
    ...options,
    headers,
  });
}

async function authorizedFetch(url, options = {}) {
  let token = await getAccessToken();
  let response = await requestWithToken(url, token, options);

  if (response.status === 401) {
    try {
      token = await refreshAccessToken();
      response = await requestWithToken(url, token, options);
    } catch {
      throw new Error('HTTP 401');
    }
  }

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }

  return response;
}

// 发送消息
export async function sendChatMessage(body) {
  const response = await authorizedFetch(`${API_BASE_URL}/api/v1/chat/send`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(body),
  });

  return await response.json();
}

// 获取消息列表
export async function listChatMessages(params) {
  const queryString = new URLSearchParams(params).toString();
  const response = await authorizedFetch(`${API_BASE_URL}/api/v1/chat/messages?${queryString}`);

  return await response.json();
}

// 获取会话列表
export async function listChatSessions(params) {
  const queryString = new URLSearchParams(params).toString();
  const response = await authorizedFetch(`${API_BASE_URL}/api/v1/chat/sessions?${queryString}`);

  return await response.json();
}

export async function updateChatSession(instanceId, sessionKey, patch) {
  const encodedSessionKey = encodeURIComponent(sessionKey);
  const response = await authorizedFetch(
    `${API_BASE_URL}/api/v1/chat/sessions/${encodedSessionKey}?instance_id=${instanceId}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(patch || {}),
    },
  );

  return await response.json();
}

// 删除会话
export async function deleteChatSession(instanceId, sessionKey) {
  const encodedSessionKey = encodeURIComponent(sessionKey);
  await authorizedFetch(`${API_BASE_URL}/api/v1/chat/sessions/${encodedSessionKey}?instance_id=${instanceId}`, {
    method: 'DELETE',
  });
}

// 更新会话标题
export async function updateChatSessionTitle(instanceId, sessionKey, title) {
  await updateChatSession(instanceId, sessionKey, { title });
}

// SSE 聊天流
export function createChatStream(instanceId, sessionKey, callbacks) {
  const {
    onConnected,
    onToken,
    onMessage,
    onError,
    onReconnecting,
    onStatus,
    onTool,
    onReasoning,
  } = callbacks;

  let aborted = false;
  let request = null;
  let reconnectTimer = null;
  let retryCount = 0;
  const MAX_RETRIES = 5;
  let buffer = '';
  let lastProcessedIndex = 0;
  let currentEvent = '';

  function processChunk(chunk) {
    if (!chunk) {
      return;
    }

    buffer += chunk.replace(/\r\n/g, '\n');
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (!line) {
        currentEvent = '';
        continue;
      }

      if (line.startsWith(':')) {
        continue;
      }

      if (line.startsWith('event:')) {
        currentEvent = line.slice(6).trim();
        continue;
      }

      if (!line.startsWith('data:')) {
        continue;
      }

      const rawData = line.slice(5).trim();

      try {
        if (currentEvent === 'connected') {
          retryCount = 0;
          onConnected?.();
        } else if (currentEvent === 'chat.token') {
          const parsed = JSON.parse(rawData);
          onToken?.(parsed.delta ?? parsed.content ?? rawData);
        } else if (currentEvent === 'chat.status') {
          const parsed = JSON.parse(rawData);
          onStatus?.(parsed);
        } else if (currentEvent === 'chat.tool') {
          const parsed = JSON.parse(rawData);
          onTool?.(parsed);
        } else if (currentEvent === 'chat.reasoning') {
          const parsed = JSON.parse(rawData);
          onReasoning?.(parsed);
        } else if (currentEvent === 'chat.message') {
          const parsed = JSON.parse(rawData);
          onMessage?.(parsed);
        } else if (currentEvent === 'chat.error') {
          const parsed = JSON.parse(rawData);
          onError?.(parsed.message ?? parsed.detail ?? rawData, { type: 'chat' });
        }
      } catch (e) {
        if (currentEvent === 'chat.token') {
          onToken?.(rawData);
        } else if (currentEvent === 'chat.status') {
          onStatus?.({ message: rawData });
        } else if (currentEvent === 'chat.tool') {
          onTool?.({ resultSummary: rawData });
        } else if (currentEvent === 'chat.reasoning') {
          onReasoning?.({ text: rawData, delta: rawData });
        } else if (currentEvent === 'chat.error') {
          onError?.(rawData, { type: 'chat' });
        }
      }

      currentEvent = '';
    }
  }

  async function connect() {
    if (aborted) return;

    async function openStreamWithToken(token) {
      const params = new URLSearchParams({
        instance_id: instanceId,
        session_key: sessionKey,
      });
      const url = `${API_BASE_URL}/api/v1/chat/stream?${params.toString()}`;
      buffer = '';
      currentEvent = '';
      lastProcessedIndex = 0;

      await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        request = xhr;

        xhr.open('GET', url, true);
        xhr.setRequestHeader('Authorization', `Bearer ${token}`);
        xhr.setRequestHeader('Accept', 'text/event-stream');

        xhr.onreadystatechange = () => {
          if (xhr.readyState === XMLHttpRequest.HEADERS_RECEIVED && xhr.status >= 400) {
            reject(new Error(`HTTP ${xhr.status}`));
          }

          if (xhr.readyState === XMLHttpRequest.DONE) {
            if (aborted) {
              resolve();
              return;
            }

            if (xhr.status >= 200 && xhr.status < 300) {
              const remaining = xhr.responseText?.slice(lastProcessedIndex) || '';
              processChunk(remaining);
              lastProcessedIndex = xhr.responseText?.length || lastProcessedIndex;
              resolve();
              return;
            }

            reject(new Error(`HTTP ${xhr.status || 0}`));
          }
        };

        xhr.onprogress = () => {
          const nextText = xhr.responseText?.slice(lastProcessedIndex) || '';
          if (!nextText) {
            return;
          }

          lastProcessedIndex = xhr.responseText.length;
          processChunk(nextText);
        };

        xhr.onerror = () => {
          reject(new Error('连接失败'));
        };

        xhr.ontimeout = () => {
          reject(new Error('连接超时'));
        };

        xhr.onabort = () => {
          resolve();
        };

        xhr.send();
      });
    }

    try {
      let token = await getAccessToken();

      try {
        await openStreamWithToken(token);
      } catch (error) {
        if (error?.message === 'HTTP 401') {
          token = await refreshAccessToken();
          await openStreamWithToken(token);
        } else {
          throw error;
        }
      }

      if (!aborted) {
        scheduleReconnect();
      }
    } catch (error) {
      if (error.name === 'AbortError') return;

      onError?.(error.message ?? '连接失败', { type: 'transport' });

      if (!aborted) {
        scheduleReconnect();
      }
    }
  }

  function scheduleReconnect() {
    if (aborted || retryCount >= MAX_RETRIES) return;

    const delay = Math.min(1000 * Math.pow(2, retryCount), 16000);
    retryCount++;

    onReconnecting?.(retryCount);

    reconnectTimer = setTimeout(() => {
      if (!aborted) connect();
    }, delay);
  }

  // 开始连接
  connect();

  // 返回清理函数
  return function cleanup() {
    aborted = true;
    if (reconnectTimer) clearTimeout(reconnectTimer);
    if (request) {
      request.abort();
      request = null;
    }
  };
}
