import { apiClient } from './client'
import type { PossessionListResponse } from '../types'

export async function listPossessions(): Promise<PossessionListResponse[]> {
  const { data } = await apiClient.get<PossessionListResponse[]>('/api/v1/possessions')
  return data
}

export async function createPossession(body: { soul_id: string; shell_id: string }): Promise<{ id: string; soul_id: string; shell_id: string; created_at: string }> {
  const { data } = await apiClient.post('/api/v1/possessions', body)
  return data
}

export async function deletePossession(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/possessions/${id}`)
}
