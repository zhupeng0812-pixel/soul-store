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
  source_type: string
  visibility: string
  latest_release_id?: string | null
  latest_approved_release_id?: string | null
  latest_release_status?: string | null
  latest_approved_version?: string | null
}

export interface SkillArtifactResponse {
  id: string
  release_id: string
  artifact_type: string
  storage_backend: string
  oss_bucket: string | null
  oss_key: string | null
  sha256: string
  size: number
  compressed_size: number
  content_type: string | null
  install_required: boolean
  lazy_download: boolean
  artifact_manifest_json: Record<string, unknown>
  created_at: string
  download_url?: string | null
  download_path?: string | null
}

export interface SkillReleaseResponse {
  id: string
  skill_id: string
  version: string
  release_status: string
  manifest_json: Record<string, unknown>
  skill_content_snapshot: string
  extra_files_snapshot: Record<string, unknown>
  source_ref_json: Record<string, unknown>
  validation_summary: Record<string, unknown>
  review_note: string | null
  reviewed_by: string | null
  reviewed_at: string | null
  created_by: string | null
  artifact_digest: string | null
  artifact_count: number
  published_at: string | null
  created_at: string
  updated_at: string
  artifacts: SkillArtifactResponse[]
  skill?: SkillListItem | null
}

export interface SkillResponse extends SkillListItem {
  author_id: string | null
  source_type: string
  visibility: string
  skill_content: string
  extra_files: Record<string, unknown>
  requires_os: string[]
  review_note: string | null
  reviewed_by: string | null
  reviewed_at: string | null
  latest_release?: SkillReleaseResponse | null
  latest_approved_release?: SkillReleaseResponse | null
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
  visibility?: string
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
  visibility?: string
}

export interface SkillReleaseCreate {
  skill_content: string
  extra_files?: Record<string, string>
  description?: string
  version?: string
  requires_env?: string[]
  requires_bins?: string[]
  requires_os?: string[]
  source_ref?: Record<string, unknown>
}

export interface SkillBundleUploadPayload {
  bundle: File
  display_name?: string | null
  category?: string
  tags?: string[]
  slug?: string | null
  description?: string | null
  visibility?: string
  source_type?: string
  requires_env?: string[]
  requires_bins?: string[]
  requires_os?: string[]
}

export interface SkillReleaseBundleUploadPayload {
  bundle: File
  version?: string | null
  description?: string | null
  requires_env?: string[]
  requires_bins?: string[]
  requires_os?: string[]
  source_ref?: Record<string, unknown> | null
}

export interface SkillReviewRequest {
  action: 'approve' | 'reject'
  note?: string
}

export interface SkillInstallRequest {
  skill_id?: string
  release_id?: string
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
  release_id?: string | null
  enabled: boolean
  config: Record<string, unknown>
  install_state?: string
  runtime_status?: string | null
  last_synced_at?: string | null
  last_error?: string | null
  installed_at: string
  updated_at?: string
  skill?: SkillListItem
  release?: SkillReleaseResponse | null
}

export interface InstanceSkillCatalogItem {
  skill: SkillListItem
  latest_approved_release?: SkillReleaseResponse | null
  compatible: boolean
  missing_bins: string[]
  missing_env: string[]
  os_mismatch: boolean
}

export interface EnvReportRequest {
  available_bins: string[]
  available_env: string[]
  platform_os: string
}

function appendStringArray(form: FormData, key: string, value?: string[] | null) {
  if (value != null) form.set(key, JSON.stringify(value))
}

function appendJsonObject(form: FormData, key: string, value?: Record<string, unknown> | null) {
  if (value != null) form.set(key, JSON.stringify(value))
}

function toSkillBundleFormData(payload: SkillBundleUploadPayload): FormData {
  const form = new FormData()
  form.set('bundle', payload.bundle)
  if (payload.display_name != null) form.set('display_name', payload.display_name)
  if (payload.category != null) form.set('category', payload.category)
  if (payload.slug != null) form.set('slug', payload.slug)
  if (payload.description != null) form.set('description', payload.description)
  if (payload.visibility != null) form.set('visibility', payload.visibility)
  if (payload.source_type != null) form.set('source_type', payload.source_type)
  appendStringArray(form, 'tags', payload.tags)
  appendStringArray(form, 'requires_env', payload.requires_env)
  appendStringArray(form, 'requires_bins', payload.requires_bins)
  appendStringArray(form, 'requires_os', payload.requires_os)
  return form
}

function toSkillReleaseBundleFormData(payload: SkillReleaseBundleUploadPayload): FormData {
  const form = new FormData()
  form.set('bundle', payload.bundle)
  if (payload.version != null) form.set('version', payload.version)
  if (payload.description != null) form.set('description', payload.description)
  appendStringArray(form, 'requires_env', payload.requires_env)
  appendStringArray(form, 'requires_bins', payload.requires_bins)
  appendStringArray(form, 'requires_os', payload.requires_os)
  appendJsonObject(form, 'source_ref', payload.source_ref)
  return form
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

export async function listSkillReleases(id: string): Promise<SkillReleaseResponse[]> {
  const { data } = await apiClient.get<SkillReleaseResponse[]>(`/api/v1/skills/${id}/releases`)
  return data
}

export async function listAllSkillReleases(params?: {
  status?: string
  skill_id?: string
  q?: string
  limit?: number
  offset?: number
}): Promise<SkillReleaseResponse[]> {
  const { data } = await apiClient.get<SkillReleaseResponse[]>('/api/v1/skill-releases', { params })
  return data
}

export async function createSkill(body: SkillCreate): Promise<SkillResponse> {
  const { data } = await apiClient.post<SkillResponse>('/api/v1/skills', body)
  return data
}

export async function uploadSkillBundle(payload: SkillBundleUploadPayload): Promise<SkillResponse> {
  const { data } = await apiClient.post<SkillResponse>('/api/v1/skills/upload-bundle', toSkillBundleFormData(payload), {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function updateSkill(id: string, body: SkillUpdate): Promise<SkillResponse> {
  const { data } = await apiClient.put<SkillResponse>(`/api/v1/skills/${id}`, body)
  return data
}

export async function replaceSkillDraftBundle(id: string, payload: SkillBundleUploadPayload): Promise<SkillResponse> {
  const { data } = await apiClient.put<SkillResponse>(`/api/v1/skills/${id}/upload-bundle`, toSkillBundleFormData(payload), {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function createSkillRelease(id: string, body: SkillReleaseCreate): Promise<SkillReleaseResponse> {
  const { data } = await apiClient.post<SkillReleaseResponse>(`/api/v1/skills/${id}/releases`, body)
  return data
}

export async function uploadSkillReleaseBundle(
  id: string,
  payload: SkillReleaseBundleUploadPayload,
): Promise<SkillReleaseResponse> {
  const { data } = await apiClient.post<SkillReleaseResponse>(
    `/api/v1/skills/${id}/releases/upload-bundle`,
    toSkillReleaseBundleFormData(payload),
    { headers: { 'Content-Type': 'multipart/form-data' } },
  )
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

export async function submitSkillReleaseReview(id: string): Promise<SkillReleaseResponse> {
  const { data } = await apiClient.post<SkillReleaseResponse>(`/api/v1/skill-releases/${id}/submit-review`)
  return data
}

export async function reviewSkill(id: string, body: SkillReviewRequest): Promise<SkillResponse> {
  const { data } = await apiClient.post<SkillResponse>(`/api/v1/skills/${id}/review`, body)
  return data
}

export async function reviewSkillRelease(id: string, body: SkillReviewRequest): Promise<SkillReleaseResponse> {
  const { data } = await apiClient.post<SkillReleaseResponse>(`/api/v1/skill-releases/${id}/review`, body)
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

export async function listInstanceSkillCatalog(instanceId: string): Promise<InstanceSkillCatalogItem[]> {
  const { data } = await apiClient.get<InstanceSkillCatalogItem[]>(`/api/v1/instances/${instanceId}/skills/catalog`)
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
