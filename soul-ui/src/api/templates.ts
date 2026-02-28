import { apiClient } from './client'
import type {
  TemplateCreate,
  TemplateUpdate,
  TemplateResponse,
  TemplateListResponse,
} from '../types'

export async function listTemplates(params?: {
  category?: string
  is_builtin?: boolean
  limit?: number
  offset?: number
}): Promise<TemplateListResponse[]> {
  const { data } = await apiClient.get<TemplateListResponse[]>('/api/v1/templates', { params })
  return data
}

export async function listBuiltinTemplates(): Promise<TemplateListResponse[]> {
  const { data } = await apiClient.get<TemplateListResponse[]>('/api/v1/templates/builtin')
  return data
}

export async function getTemplate(id: string): Promise<TemplateResponse> {
  const { data } = await apiClient.get<TemplateResponse>(`/api/v1/templates/${id}`)
  return data
}

export async function createTemplate(body: TemplateCreate): Promise<TemplateResponse> {
  const { data } = await apiClient.post<TemplateResponse>('/api/v1/templates', body)
  return data
}

export async function updateTemplate(
  id: string,
  body: TemplateUpdate
): Promise<TemplateResponse> {
  const { data } = await apiClient.patch<TemplateResponse>(`/api/v1/templates/${id}`, body)
  return data
}

export async function deleteTemplate(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/templates/${id}`)
}

export async function forkTemplate(id: string, body?: { name?: string }): Promise<TemplateResponse> {
  const { data } = await apiClient.post<TemplateResponse>(`/api/v1/templates/${id}/fork`, body ?? {})
  return data
}
