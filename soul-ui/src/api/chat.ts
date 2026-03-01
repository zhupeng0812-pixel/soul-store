import { apiClient } from './client'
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
