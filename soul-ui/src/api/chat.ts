import { apiClient, getAccessToken } from './client'
import type {
  ChatSendRequest,
  ChatSendResponse,
  ChatMessageResponse,
  ChatSessionResponse,
  ChatStatusEventPayload,
  ChatToolEventPayload,
  ChatReasoningEventPayload,
} from '../types'

export async function sendChatMessage(
  body: ChatSendRequest,
): Promise<ChatSendResponse> {
  const { data } = await apiClient.post<ChatSendResponse>(
    '/api/v1/chat/send',
    body,
  )
  return data
}

export async function listChatMessages(params: {
  instance_id: string
  session_key: string
  limit?: number
  after_id?: string
  before_id?: string
}): Promise<ChatMessageResponse[]> {
  const { data } = await apiClient.get<ChatMessageResponse[]>(
    '/api/v1/chat/messages',
    { params },
  )
  return data
}

export async function listChatSessions(params: {
  instance_id: string
  limit?: number
  offset?: number
}): Promise<ChatSessionResponse[]> {
  const { data } = await apiClient.get<ChatSessionResponse[]>(
    '/api/v1/chat/sessions',
    { params },
  )
  return data
}

export async function deleteChatSession(params: {
  instance_id: string
  session_key: string
}): Promise<void> {
  await apiClient.delete(
    `/api/v1/chat/sessions/${encodeURIComponent(params.session_key)}`,
    { params: { instance_id: params.instance_id } },
  )
}

export async function updateChatSession(params: {
  instance_id: string
  session_key: string
  title?: string | null
  model?: string | null
}): Promise<{ session_key: string; title: string | null; model: string | null }> {
  const { data } = await apiClient.patch<{ session_key: string; title: string | null; model: string | null }>(
    `/api/v1/chat/sessions/${encodeURIComponent(params.session_key)}`,
    {
      title: params.title,
      model: params.model,
    },
    { params: { instance_id: params.instance_id } },
  )
  return data
}

export async function updateChatSessionTitle(params: {
  instance_id: string
  session_key: string
  title: string
}): Promise<void> {
  await updateChatSession(params)
}

export interface ChatStreamHandlers {
  onConnected: () => void
  onToken: (delta: string) => void
  onMessage: (content: string, payload?: { runId?: string | null; sessionKey?: string }) => void
  onError: (msg: string) => void
  onStatus?: (payload: ChatStatusEventPayload) => void
  onTool?: (payload: ChatToolEventPayload) => void
  onReasoning?: (payload: ChatReasoningEventPayload) => void
  onReconnecting?: (attempt: number) => void
}

/**
 * 打开 SSE 聊天流，支持断线自动重连（指数退避，最多 5 次）。
 * 返回 cleanup 函数。
 */
export function openChatStream(
  instanceId: string,
  sessionKey: string,
  handlers: ChatStreamHandlers,
): () => void {
  let aborted = false
  let currentController: AbortController | null = null
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null
  const MAX_RETRIES = 5

  async function connect(attempt: number) {
    if (aborted) return

    const controller = new AbortController()
    currentController = controller
    const baseURL = (apiClient.defaults.baseURL as string | undefined) ?? ''
    const token = getAccessToken()
    const params = new URLSearchParams({ instance_id: instanceId, session_key: sessionKey })
    const url = `${baseURL}/api/v1/chat/stream?${params.toString()}`

    try {
      const resp = await fetch(url, {
        signal: controller.signal,
        headers: { Authorization: token ? `Bearer ${token}` : '' },
      })
      if (!resp.ok || !resp.body) {
        handlers.onError(`HTTP ${resp.status}`)
        scheduleReconnect(attempt)
        return
      }

      // 连接成功，重置重试计数
      const reader = resp.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let currentEvent = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() ?? ''
        for (const line of lines) {
          if (line.startsWith('event:')) {
            currentEvent = line.slice(6).trim()
          } else if (line.startsWith('data:')) {
            const rawData = line.slice(5).trim()
            if (currentEvent === 'connected') {
              handlers.onConnected()
            } else if (currentEvent === 'chat.token') {
              try {
                const parsed = JSON.parse(rawData)
                handlers.onToken(parsed.delta ?? parsed.content ?? rawData)
              } catch {
                handlers.onToken(rawData)
              }
            } else if (currentEvent === 'chat.message') {
              try {
                const parsed = JSON.parse(rawData)
                handlers.onMessage(parsed.content ?? rawData, parsed)
              } catch {
                handlers.onMessage(rawData)
              }
            } else if (currentEvent === 'chat.error') {
              try {
                const parsed = JSON.parse(rawData)
                handlers.onError(parsed.message ?? parsed.detail ?? rawData)
              } catch {
                handlers.onError(rawData)
              }
            } else if (currentEvent === 'chat.status') {
              try {
                handlers.onStatus?.(JSON.parse(rawData) as ChatStatusEventPayload)
              } catch {
                // ignore malformed status payloads
              }
            } else if (currentEvent === 'chat.tool') {
              try {
                handlers.onTool?.(JSON.parse(rawData) as ChatToolEventPayload)
              } catch {
                // ignore malformed tool payloads
              }
            } else if (currentEvent === 'chat.reasoning') {
              try {
                handlers.onReasoning?.(JSON.parse(rawData) as ChatReasoningEventPayload)
              } catch {
                // ignore malformed reasoning payloads
              }
            }
            currentEvent = ''
          }
        }
      }

      // 流正常结束（服务端关闭），尝试重连
      if (!aborted) {
        scheduleReconnect(0)
      }
    } catch (e) {
      if ((e as Error).name === 'AbortError') return
      if (!aborted) {
        handlers.onError((e as Error).message ?? 'SSE connection failed')
        scheduleReconnect(attempt)
      }
    }
  }

  function scheduleReconnect(attempt: number) {
    if (aborted || attempt >= MAX_RETRIES) return
    const delay = Math.min(1000 * Math.pow(2, attempt), 16000)
    handlers.onReconnecting?.(attempt + 1)
    reconnectTimer = setTimeout(() => {
      if (!aborted) connect(attempt + 1)
    }, delay)
  }

  connect(0)

  return () => {
    aborted = true
    if (reconnectTimer) clearTimeout(reconnectTimer)
    if (currentController) currentController.abort()
  }
}
