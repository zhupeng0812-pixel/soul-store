import { apiClient, getAccessToken } from './client'
import type {
  ChatSendRequest,
  ChatSendResponse,
  ChatMessageResponse,
  ChatSessionResponse,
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

export function openChatStream(
  instanceId: string,
  sessionKey: string,
  handlers: {
    onConnected: () => void
    onToken: (delta: string) => void
    onMessage: (content: string) => void
    onError: (msg: string) => void
  },
): () => void {
  const controller = new AbortController()
  const baseURL = (apiClient.defaults.baseURL as string | undefined) ?? ''
  const token = getAccessToken()
  const params = new URLSearchParams({ instance_id: instanceId, session_key: sessionKey })
  const url = `${baseURL}/api/v1/chat/stream?${params.toString()}`

  ;(async () => {
    try {
      const resp = await fetch(url, {
        signal: controller.signal,
        headers: { Authorization: token ? `Bearer ${token}` : '' },
      })
      if (!resp.ok || !resp.body) {
        handlers.onError(`HTTP ${resp.status}`)
        return
      }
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
                handlers.onMessage(parsed.content ?? rawData)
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
            }
            currentEvent = ''
          }
        }
      }
    } catch (e) {
      if ((e as Error).name !== 'AbortError') {
        handlers.onError((e as Error).message ?? 'SSE connection failed')
      }
    }
  })()

  return () => controller.abort()
}
