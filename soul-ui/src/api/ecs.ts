import { apiClient } from './client'
import type { EcsListResponse, EcsResponse, EcsCreate, EcsUpdate, SshTestResult, SshExecRequest, SshExecResponse } from '../types'

export async function listEcs(): Promise<EcsListResponse[]> {
  const { data } = await apiClient.get('/api/v1/ecs')
  return data
}

export async function getEcs(id: string): Promise<EcsResponse> {
  const { data } = await apiClient.get(`/api/v1/ecs/${id}`)
  return data
}

export async function createEcs(body: EcsCreate): Promise<EcsResponse> {
  const { data } = await apiClient.post('/api/v1/ecs', body)
  return data
}

export async function updateEcs(id: string, body: EcsUpdate): Promise<EcsResponse> {
  const { data } = await apiClient.put(`/api/v1/ecs/${id}`, body)
  return data
}

export async function deleteEcs(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/ecs/${id}`)
}

export async function ecsSshTest(id: string): Promise<SshTestResult> {
  const { data } = await apiClient.post(`/api/v1/ecs/${id}/ssh/test`)
  return data
}

export async function ecsSshExec(id: string, req: SshExecRequest): Promise<SshExecResponse> {
  const { data } = await apiClient.post(`/api/v1/ecs/${id}/ssh/exec`, req)
  return data
}

export async function batchUpdateSoulAgents(id: string): Promise<{ updated: number; failed: number; details: string[] }> {
  const { data } = await apiClient.post(`/api/v1/ecs/${id}/batch-update-sidecars`)
  return data
}
