import { apiClient } from './client'
import type {
  EcsCreate,
  EcsUpdate,
  EcsResponse,
  EcsListResponse,
  SshTestResult,
  SshExecRequest,
  SshExecResponse,
} from '../types'

export async function listEcs(params?: {
  limit?: number
  offset?: number
  status?: string
  tag?: string
  search?: string
}): Promise<EcsListResponse[]> {
  const { data } = await apiClient.get<EcsListResponse[]>('/api/v1/ecs', { params })
  return data
}

export async function getEcs(id: string): Promise<EcsResponse> {
  const { data } = await apiClient.get<EcsResponse>(`/api/v1/ecs/${id}`)
  return data
}

export async function createEcs(body: EcsCreate): Promise<EcsResponse> {
  const { data } = await apiClient.post<EcsResponse>('/api/v1/ecs', body)
  return data
}

export async function updateEcs(id: string, body: EcsUpdate): Promise<EcsResponse> {
  const { data } = await apiClient.put<EcsResponse>(`/api/v1/ecs/${id}`, body)
  return data
}

export async function deleteEcs(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/ecs/${id}`)
}

export async function ecsSshTest(id: string): Promise<SshTestResult> {
  const { data } = await apiClient.post<SshTestResult>(`/api/v1/ecs/${id}/ssh/test`)
  return data
}

export async function ecsSshExec(id: string, body: SshExecRequest): Promise<SshExecResponse> {
  const { data } = await apiClient.post<SshExecResponse>(`/api/v1/ecs/${id}/ssh/exec`, body)
  return data
}

export async function batchUpdateSoulAgents(
  ecsId: string,
): Promise<{ updated: number; failed: number; log: string }> {
  const { data } = await apiClient.post<{ updated: number; failed: number; log: string }>(
    `/api/v1/shells/ecs/${ecsId}/update-soul-agents`,
  )
  return data
}
