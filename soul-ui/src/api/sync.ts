import { apiClient } from './client'
import type { SyncStatusResponse } from '../types'

export async function getSyncStatus(): Promise<SyncStatusResponse> {
  const { data } = await apiClient.get<SyncStatusResponse>('/api/v1/sync/status')
  return data
}

export async function syncPull(body?: { from_version?: number }): Promise<unknown> {
  const { data } = await apiClient.post('/api/v1/sync/pull', body ?? {})
  return data
}

export async function syncPush(body: { base_version: number; changes: unknown[] }): Promise<unknown> {
  const { data } = await apiClient.post('/api/v1/sync/push', body)
  return data
}
