import { apiClient } from './client'
import type { RoleResponse, RoleListResponse } from '../types'

export async function listRoles(): Promise<RoleListResponse[]> {
  const { data } = await apiClient.get<RoleListResponse[]>('/api/v1/roles')
  return data
}

export async function getRole(id: string): Promise<RoleResponse> {
  const { data } = await apiClient.get<RoleResponse>(`/api/v1/roles/${id}`)
  return data
}

export async function createRole(body: {
  name: string
  display_name: string
  description?: string
  org_id?: string | null
  permissions?: string[]
}): Promise<RoleResponse> {
  const { data } = await apiClient.post<RoleResponse>('/api/v1/roles', body)
  return data
}

export async function updateRole(
  id: string,
  body: { name?: string; display_name?: string; description?: string; permissions?: string[] }
): Promise<RoleResponse> {
  const { data } = await apiClient.put<RoleResponse>(`/api/v1/roles/${id}`, body)
  return data
}

export async function deleteRole(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/roles/${id}`)
}
