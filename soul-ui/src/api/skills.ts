import { apiClient } from './client'

export interface SkillListItem {
  id: string
  slug: string
  display_name: string
  description: string | null
  version: string
  category: string
  tags: string[]
  status: string
  is_builtin: boolean
  install_count: number
  created_at: string
  requires_bins: string[]
  requires_env: string[]
}

export interface SkillResponse extends SkillListItem {
  author_id: string | null
  skill_content: string
  extra_files: Record<string, string>
  requires_os: string[]
  review_note: string | null
  reviewed_by: string | null
  reviewed_at: string | null
  updated_at: string
}

export interface SkillCreate {
  display_name: string
  skill_content: string
  category?: string
  tags?: string[]
  slug?: string
  description?: string
  version?: string
  requires_env?: string[]
  requires_bins?: string[]
  requires_os?: string[]
  extra_files?: Record<string, string>
}

export interface SkillUpdate {
  display_name?: string
  skill_content?: string
  category?: string
  tags?: string[]
  description?: string
  version?: string
  requires_env?: string[]
  requires_bins?: string[]
  requires_os?: string[]
  extra_files?: Record<string, string>
}

export interface SkillReviewRequest {
  action: 'approve' | 'reject'
  note?: string
}

export interface SkillInstallRequest {
  skill_id: string
  config?: Record<string, unknown>
}

export interface SkillUpdateRequest {
  enabled?: boolean
  config?: Record<string, unknown>
}

export interface InstanceSkillResponse {
  id: string
  instance_id: string
  skill_id: string
  enabled: boolean
  config: Record<string, unknown>
  installed_at: string
  skill?: SkillListItem
}

export interface EnvReportRequest {
  available_bins: string[]
  available_env: string[]
  platform_os: string
}

// ─── Skill CRUD ───────────────────────────────────────────────────────────────

export async function listSkills(params?: {
  category?: string
  status?: string
  q?: string
  limit?: number
  offset?: number
}): Promise<SkillListItem[]> {
  const { data } = await apiClient.get<SkillListItem[]>('/api/v1/skills', { params })
  return data
}

export async function getSkill(id: string): Promise<SkillResponse> {
  const { data } = await apiClient.get<SkillResponse>(`/api/v1/skills/${id}`)
  return data
}

export async function createSkill(body: SkillCreate): Promise<SkillResponse> {
  const { data } = await apiClient.post<SkillResponse>('/api/v1/skills', body)
  return data
}

export async function updateSkill(id: string, body: SkillUpdate): Promise<SkillResponse> {
  const { data } = await apiClient.put<SkillResponse>(`/api/v1/skills/${id}`, body)
  return data
}

export async function deleteSkill(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/skills/${id}`)
}

// ─── 审核流程 ─────────────────────────────────────────────────────────────────

export async function submitReview(id: string): Promise<SkillResponse> {
  const { data } = await apiClient.post<SkillResponse>(`/api/v1/skills/${id}/submit-review`)
  return data
}

export async function reviewSkill(id: string, body: SkillReviewRequest): Promise<SkillResponse> {
  const { data } = await apiClient.post<SkillResponse>(`/api/v1/skills/${id}/review`, body)
  return data
}

export async function deprecateSkill(id: string): Promise<SkillResponse> {
  const { data } = await apiClient.post<SkillResponse>(`/api/v1/skills/${id}/deprecate`)
  return data
}

export async function restoreSkill(id: string): Promise<SkillResponse> {
  const { data } = await apiClient.post<SkillResponse>(`/api/v1/skills/${id}/restore`)
  return data
}

// ─── 实例技能 ─────────────────────────────────────────────────────────────────

export async function listInstanceSkills(instanceId: string): Promise<InstanceSkillResponse[]> {
  const { data } = await apiClient.get<InstanceSkillResponse[]>(`/api/v1/instances/${instanceId}/skills`)
  return data
}

export async function installSkill(instanceId: string, body: SkillInstallRequest): Promise<InstanceSkillResponse> {
  const { data } = await apiClient.post<InstanceSkillResponse>(`/api/v1/instances/${instanceId}/skills`, body)
  return data
}

export async function uninstallSkill(instanceId: string, skillId: string): Promise<void> {
  await apiClient.delete(`/api/v1/instances/${instanceId}/skills/${skillId}`)
}

export async function updateInstanceSkill(
  instanceId: string,
  skillId: string,
  body: SkillUpdateRequest,
): Promise<InstanceSkillResponse> {
  const { data } = await apiClient.patch<InstanceSkillResponse>(
    `/api/v1/instances/${instanceId}/skills/${skillId}`,
    body,
  )
  return data
}

// ─── 环境采集 ─────────────────────────────────────────────────────────────────

export async function reportEnv(instanceId: string, body: EnvReportRequest): Promise<void> {
  await apiClient.post(`/api/v1/instances/${instanceId}/env-report`, body)
}

export async function refreshEnv(instanceId: string): Promise<void> {
  await apiClient.post(`/api/v1/instances/${instanceId}/refresh-env`)
}
