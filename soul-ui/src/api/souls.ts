import { apiClient } from './client'
import type {
  SoulCreate,
  SoulUpdate,
  SoulResponse,
  PaginatedSoulListResponse,
  SoulVersionResponse,
  TemplateResponse,
} from '../types'

export async function listSouls(params?: {
  limit?: number
  offset?: number
  search?: string
  department_id?: string
}): Promise<PaginatedSoulListResponse> {
  const { data } = await apiClient.get<PaginatedSoulListResponse>('/api/v1/souls', { params })
  return data
}

export async function getSoul(id: string): Promise<SoulResponse> {
  const { data } = await apiClient.get<SoulResponse>(`/api/v1/souls/${id}`)
  return data
}

export async function createSoul(body: SoulCreate): Promise<SoulResponse> {
  const { data } = await apiClient.post<SoulResponse>('/api/v1/souls', body)
  return data
}

export async function updateSoul(
  id: string,
  body: SoulUpdate,
  changeSummary?: string
): Promise<SoulResponse> {
  const { data } = await apiClient.patch<SoulResponse>(`/api/v1/souls/${id}`, body, {
    params: changeSummary ? { change_summary: changeSummary } : undefined,
  })
  return data
}

export async function patchSoul(
  id: string,
  data: Partial<SoulUpdate>
): Promise<SoulResponse> {
  return updateSoul(id, data)
}

export async function deleteSoul(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/souls/${id}`)
}

export async function importSoul(body: SoulCreate): Promise<SoulResponse> {
  const { data } = await apiClient.post<SoulResponse>('/api/v1/souls/import', body)
  return data
}

export async function exportSoul(id: string): Promise<SoulResponse> {
  const { data } = await apiClient.post<SoulResponse>(`/api/v1/souls/${id}/export`)
  return data
}

export async function saveAsTemplate(
  soulId: string,
  body?: { name?: string }
): Promise<TemplateResponse> {
  const { data } = await apiClient.post(`/api/v1/souls/${soulId}/save-as-template`, body ?? {})
  return data
}

export async function listSoulVersions(soulId: string): Promise<SoulVersionResponse[]> {
  const { data } = await apiClient.get<SoulVersionResponse[]>(`/api/v1/souls/${soulId}/versions`)
  return data
}

export async function getSoulVersion(soulId: string, version: number): Promise<SoulVersionResponse> {
  const { data } = await apiClient.get<SoulVersionResponse>(
    `/api/v1/souls/${soulId}/versions/${version}`
  )
  return data
}
