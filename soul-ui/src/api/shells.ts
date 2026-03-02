import { apiClient } from './client'
import type { ShellCreate, ShellResponse, ShellListResponse } from '../types'

export async function listShells(): Promise<ShellListResponse[]> {
  const { data } = await apiClient.get<ShellListResponse[]>('/api/v1/shells')
  return data
}

export async function getShell(id: string): Promise<ShellResponse> {
  const { data } = await apiClient.get<ShellResponse>(`/api/v1/shells/${id}`)
  return data
}

export async function createShell(body: ShellCreate): Promise<ShellResponse> {
  const { data } = await apiClient.post<ShellResponse>('/api/v1/shells', body)
  return data
}

export async function shellHeartbeat(
  id: string,
  body: { health?: Record<string, unknown>; endpoints?: Record<string, unknown> }
): Promise<ShellResponse> {
  const { data } = await apiClient.put<ShellResponse>(`/api/v1/shells/${id}/heartbeat`, body)
  return data
}

export async function updateShell(
  id: string,
  body: { name?: string }
): Promise<ShellResponse> {
  const { data } = await apiClient.put<ShellResponse>(`/api/v1/shells/${id}`, body)
  return data
}

export async function deleteShell(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/shells/${id}`)
}
