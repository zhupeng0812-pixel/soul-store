import { apiClient } from './client'
import type { ApiKeyListResponse, ApiKeyCreateResponse } from '../types'

export async function listApiKeys(): Promise<ApiKeyListResponse[]> {
  const { data } = await apiClient.get<ApiKeyListResponse[]>('/api/v1/apikeys')
  return data
}

export async function createApiKey(body: { name: string; permissions?: string[] }): Promise<ApiKeyCreateResponse> {
  const { data } = await apiClient.post<ApiKeyCreateResponse>('/api/v1/apikeys', body)
  return data
}

export async function deleteApiKey(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/apikeys/${id}`)
}
