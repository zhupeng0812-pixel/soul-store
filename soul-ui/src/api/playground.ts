import { apiClient } from './client'
import type { PlaygroundSessionCreate, PlaygroundSessionResponse, PlaygroundMessageResponse } from '../types'

export const createPlaygroundSession = (body: PlaygroundSessionCreate) =>
  apiClient.post<PlaygroundSessionResponse>('/api/v1/playground/sessions', body).then(r => r.data)

export const listPlaygroundSessions = () =>
  apiClient.get<PlaygroundSessionResponse[]>('/api/v1/playground/sessions').then(r => r.data)

export const getPlaygroundSession = (id: string) =>
  apiClient.get<PlaygroundSessionResponse>(`/api/v1/playground/sessions/${id}`).then(r => r.data)

export const deletePlaygroundSession = (id: string) =>
  apiClient.delete(`/api/v1/playground/sessions/${id}`)

export const getPlaygroundMessages = (sessionId: string, params?: { limit?: number; offset?: number }) =>
  apiClient.get<PlaygroundMessageResponse[]>(`/api/v1/playground/sessions/${sessionId}/messages`, { params }).then(r => r.data)

export const sendPlaygroundMessage = (sessionId: string, body: { message: string; params_override?: Record<string, any> }) =>
  apiClient.post<PlaygroundMessageResponse>(`/api/v1/playground/sessions/${sessionId}/send`, body).then(r => r.data)

// SSE stream URL builder
export function getPlaygroundStreamUrl(sessionId: string): string {
  return `/api/v1/playground/sessions/${sessionId}/stream`
}
