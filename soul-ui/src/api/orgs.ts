import { apiClient } from './client'
import type {
  DepartmentResponse,
  DingtalkConfigVerifyResponse,
  DingtalkSyncJobResponse,
  OrgDingtalkConfigResponse,
  OrgDingtalkConfigUpsert,
  OrgListResponse,
  OrgOpenClawWebSearchConfigResponse,
  OrgOpenClawWebSearchConfigUpsert,
  OrgResponse,
} from '../types'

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

export async function listDepartments(
  orgId: string,
  options?: { includeAll?: boolean; parentId?: string | null },
): Promise<DepartmentResponse[]> {
  const params: Record<string, string | boolean> = {}
  if (options?.includeAll) params.include_all = true
  if (options?.parentId) params.parent_id = options.parentId
  const { data } = await apiClient.get<DepartmentResponse[]>(`/api/v1/orgs/${orgId}/departments`, {
    params: Object.keys(params).length > 0 ? params : undefined,
  })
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

export async function getOrgDingtalkConfig(orgId: string): Promise<OrgDingtalkConfigResponse> {
  const { data } = await apiClient.get<OrgDingtalkConfigResponse>(`/api/v1/orgs/${orgId}/dingtalk/config`)
  return data
}

export async function updateOrgDingtalkConfig(
  orgId: string,
  body: OrgDingtalkConfigUpsert,
): Promise<OrgDingtalkConfigResponse> {
  const { data } = await apiClient.put<OrgDingtalkConfigResponse>(`/api/v1/orgs/${orgId}/dingtalk/config`, body)
  return data
}

export async function verifyOrgDingtalkConfig(orgId: string): Promise<DingtalkConfigVerifyResponse> {
  const { data } = await apiClient.post<DingtalkConfigVerifyResponse>(`/api/v1/orgs/${orgId}/dingtalk/config/verify`)
  return data
}

export async function getOrgOpenClawWebSearchConfig(orgId: string): Promise<OrgOpenClawWebSearchConfigResponse> {
  const { data } = await apiClient.get<OrgOpenClawWebSearchConfigResponse>(`/api/v1/orgs/${orgId}/openclaw/web-search/config`)
  return data
}

export async function updateOrgOpenClawWebSearchConfig(
  orgId: string,
  body: OrgOpenClawWebSearchConfigUpsert,
): Promise<OrgOpenClawWebSearchConfigResponse> {
  const { data } = await apiClient.put<OrgOpenClawWebSearchConfigResponse>(`/api/v1/orgs/${orgId}/openclaw/web-search/config`, body)
  return data
}

export async function syncOrgDingtalk(orgId: string): Promise<DingtalkSyncJobResponse> {
  const { data } = await apiClient.post<DingtalkSyncJobResponse>(`/api/v1/orgs/${orgId}/dingtalk/sync`)
  return data
}

export async function listOrgDingtalkSyncJobs(orgId: string): Promise<DingtalkSyncJobResponse[]> {
  const { data } = await apiClient.get<DingtalkSyncJobResponse[]>(`/api/v1/orgs/${orgId}/dingtalk/sync-jobs`)
  return data
}

export async function getOrgDingtalkSyncJob(orgId: string, jobId: string): Promise<DingtalkSyncJobResponse> {
  const { data } = await apiClient.get<DingtalkSyncJobResponse>(`/api/v1/orgs/${orgId}/dingtalk/sync-jobs/${jobId}`)
  return data
}
