import { apiClient } from './client'
import type { OrgResponse, OrgListResponse, DepartmentResponse } from '../types'

export async function listOrgs(): Promise<OrgListResponse[]> {
  const { data } = await apiClient.get<OrgListResponse[]>('/api/v1/orgs')
  return data
}

export async function getOrg(id: string): Promise<OrgResponse> {
  const { data } = await apiClient.get<OrgResponse>(`/api/v1/orgs/${id}`)
  return data
}

export async function createOrg(body: { name: string; logo?: string; plan?: string; settings?: Record<string, unknown> }): Promise<OrgResponse> {
  const { data } = await apiClient.post<OrgResponse>('/api/v1/orgs', body)
  return data
}

export async function updateOrg(
  id: string,
  body: { name?: string; logo?: string; plan?: string; settings?: Record<string, unknown> }
): Promise<OrgResponse> {
  const { data } = await apiClient.put<OrgResponse>(`/api/v1/orgs/${id}`, body)
  return data
}

export async function deleteOrg(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/orgs/${id}`)
}

export async function listDepartments(orgId: string): Promise<DepartmentResponse[]> {
  const { data } = await apiClient.get<DepartmentResponse[]>(`/api/v1/orgs/${orgId}/departments`)
  return data
}

export async function createDepartment(
  orgId: string,
  body: { name: string; parent_id?: string | null; sort_order?: number; leader_user_id?: string | null }
): Promise<DepartmentResponse> {
  const { data } = await apiClient.post<DepartmentResponse>(
    `/api/v1/orgs/${orgId}/departments`,
    body
  )
  return data
}

export async function updateDepartment(
  id: string,
  body: { name?: string; parent_id?: string | null; sort_order?: number; leader_user_id?: string | null }
): Promise<DepartmentResponse> {
  const { data } = await apiClient.put<DepartmentResponse>(`/api/v1/departments/${id}`, body)
  return data
}

export async function deleteDepartment(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/departments/${id}`)
}

export async function setDepartmentMembers(id: string, user_ids: string[]): Promise<void> {
  await apiClient.put(`/api/v1/departments/${id}/members`, { user_ids })
}
