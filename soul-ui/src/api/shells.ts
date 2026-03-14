import { apiClient } from './client'
import type { ShellCreate, ShellResponse, PaginatedShellListResponse } from '../types'

export async function listShells(params?: {
  shell_type?: string
  ecs_id?: string
  search?: string
  limit?: number
  offset?: number
}): Promise<PaginatedShellListResponse> {
  const { data } = await apiClient.get<PaginatedShellListResponse>('/api/v1/shells', { params })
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
