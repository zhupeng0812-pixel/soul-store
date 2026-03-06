import { API_BASE_URL } from '../constants/config';
import { getAccessToken } from './client';

// 发送消息
export async function sendChatMessage(body) {
  const token = await getAccessToken();
  const response = await fetch(`${API_BASE_URL}/api/v1/chat/send`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify(body),
  });
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  
  return await response.json();
}

// 获取消息列表
export async function listChatMessages(params) {
  const token = await getAccessToken();
  const queryString = new URLSearchParams(params).toString();
  const response = await fetch(`${API_BASE_URL}/api/v1/chat/messages?${queryString}`, {
    headers: {
      'Authorization': `Bearer ${token}`,
    },
  });
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  
  return await response.json();
}

// 获取会话列表
export async function listChatSessions(params) {
  const token = await getAccessToken();
  const queryString = new URLSearchParams(params).toString();
  const response = await fetch(`${API_BASE_URL}/api/v1/chat/sessions?${queryString}`, {
    headers: {
      'Authorization': `Bearer ${token}`,
    },
  });
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  
  return await response.json();
}

// 删除会话
export async function deleteChatSession(instanceId, sessionKey) {
  const token = await getAccessToken();
  const encodedSessionKey = encodeURIComponent(sessionKey);
  const response = await fetch(`${API_BASE_URL}/api/v1/chat/sessions/${encodedSessionKey}?instance_id=${instanceId}`, {
    method: 'DELETE',
    headers: {
      'Authorization': `Bearer ${token}`,
    },
  });
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
}

// 更新会话标题
export async function updateChatSessionTitle(instanceId, sessionKey, title) {
  const token = await getAccessToken();
  const encodedSessionKey = encodeURIComponent(sessionKey);
  const response = await fetch(`${API_BASE_URL}/api/v1/chat/sessions/${encodedSessionKey}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify({ title }),
  });
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
}

// SSE 聊天流
export function createChatStream(instanceId, sessionKey, callbacks) {
  const { onConnected, onToken, onMessage, onError, onReconnecting } = callbacks;
  
  let aborted = false;
  let controller = null;
  let reconnectTimer = null;
  let retryCount = 0;
  const MAX_RETRIES = 5;
  
  async function connect() {
    if (aborted) return;
    
    try {
      const token = await getAccessToken();
      const params = new URLSearchParams({ 
        instance_id: instanceId, 
        session_key: sessionKey 
      });
      const url = `${API_BASE_URL}/api/v1/chat/stream?${params.toString()}`;
      
      controller = new AbortController();
      const response = await fetch(url, {
        signal: controller.signal,
        headers: { 
          'Authorization': `Bearer ${token}`,
        },
      });
      
      if (!response.ok || !response.body) {
        throw new Error(`HTTP ${response.status}`);
      }
      
      // 连接成功
      retryCount = 0;
      onConnected?.();
      
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let currentEvent = '';
      
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';
        
        for (const line of lines) {
          if (line.startsWith('event:')) {
            currentEvent = line.slice(6).trim();
          } else if (line.startsWith('data:')) {
            const rawData = line.slice(5).trim();
            
            try {
              if (currentEvent === 'connected') {
                // 连接确认
              } else if (currentEvent === 'chat.token') {
                const parsed = JSON.parse(rawData);
                onToken?.(parsed.delta ?? parsed.content ?? rawData);
              } else if (currentEvent === 'chat.message') {
                const parsed = JSON.parse(rawData);
                onMessage?.(parsed);
              } else if (currentEvent === 'chat.error') {
                const parsed = JSON.parse(rawData);
                onError?.(parsed.message ?? parsed.detail ?? rawData);
              }
            } catch (e) {
              // 解析失败，返回原始数据
              if (currentEvent === 'chat.token') {
                onToken?.(rawData);
              }
            }
            currentEvent = '';
          }
        }
      }
      
      // 流正常结束，尝试重连
      if (!aborted) {
        scheduleReconnect();
      }
    } catch (error) {
      if (error.name === 'AbortError') return;
      
      onError?.(error.message ?? '连接失败');
      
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
    if (controller) controller.abort();
  };
}
