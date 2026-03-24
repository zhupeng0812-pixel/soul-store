import { apiClient } from './client'

// ─── Token 用量 ────────────────────────────────────────────────────────────────

export interface TokenUsageRecord {
  id: string
  instance_id?: string
  user_id?: string
  org_id?: string
  client_key_id?: string
  gateway_request_id?: string
  session_key?: string
  run_id?: string
  source_request_id?: string
  source_event_id?: string
  provider?: string
  provider_id?: string
  model: string
  model_id?: string
  source_type: string
  record_status: string
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  charged_tokens?: number
  cost_usd_snapshot?: number
  quota_period_start?: string
  quota_period_end?: string
  created_at: string
}

export interface TokenUsageSummary {
  total_prompt_tokens: number
  total_completion_tokens: number
  total_tokens: number
  call_count: number
  provider_breakdown: Record<string, number>
  model_breakdown: Record<string, number>
  source_breakdown: Record<string, number>
  status_breakdown: Record<string, number>
  daily_usage: Array<{ date: string; total_tokens: number }>
  period_start: string
  period_end: string
}

export interface TokenUsageByInstance {
  instance_id: string
  total_tokens: number
  call_count: number
}

export interface TokenUsageByUser {
  user_id: string | null
  total_tokens: number
  prompt_tokens: number
  completion_tokens: number
  call_count: number
}

export interface TokenUsageByProvider {
  provider: string
  total_tokens: number
  prompt_tokens: number
  completion_tokens: number
  call_count: number
}

export interface TokenUsageByClientKey {
  client_key_id: string
  total_tokens: number
  prompt_tokens: number
  completion_tokens: number
  call_count: number
}

export interface ReconciliationResult {
  instance_id: string
  session_key: string
  provider?: string
  model?: string
  snapshot_total_tokens: number
  ledger_total_tokens: number
  diff_tokens: number
  status: string
  observed_at: string
}

export interface DatabasePoolSnapshot {
  implementation: string
  size: number
  checked_in: number
  checked_out: number
  overflow: number
  raw_status: string
}

export interface DatabaseTransactionSnapshot {
  idle_in_transaction: number
  oldest_idle_in_transaction_seconds?: number | null
  idle_in_transaction_session_timeout: string
}

export interface DatabaseRuntimeHealth {
  status: string
  checked_at: string
  issues: string[]
  pool: DatabasePoolSnapshot
  transactions: DatabaseTransactionSnapshot
}

export interface UserQuotaSummary {
  user_id: string
  org_id: string | null
  monthly_budget_tokens: number | null
  used_tokens: number
  reserved_tokens: number
  remaining_tokens: number | null
  warning_threshold_ratio: number
  hard_limit_enabled: boolean
  is_unlimited: boolean
  active: boolean
  warning_reached: boolean
  hard_limit_reached: boolean
  default_chat_reservation_tokens: number | null
  default_playground_reservation_tokens: number | null
  notes: string | null
  period_start: string
  period_end: string
}

export interface UserQuotaListItem extends UserQuotaSummary {
  username: string
  display_name: string
  status: string
}

export interface UserQuotaUpsertRequest {
  monthly_budget_tokens: number
  warning_threshold_ratio?: number
  hard_limit_enabled?: boolean
  default_chat_reservation_tokens?: number | null
  default_playground_reservation_tokens?: number | null
  active?: boolean
  notes?: string
}

export interface ReconcileTokenUsageParams {
  instance_id?: string
  limit?: number
  only_mismatched?: boolean
}

export const getMyTokenUsage = (limit = 50, offset = 0) =>
  apiClient.get<TokenUsageRecord[]>('/api/v1/token-usage/my', { params: { limit, offset } })
    .then(r => r.data)

export const getMyQuotaSummary = () =>
  apiClient.get<UserQuotaSummary>('/api/v1/token-usage/me/quota-summary')
    .then(r => r.data)

export const getTokenUsageSummary = (days = 7, instance_id?: string) =>
  apiClient.get<TokenUsageSummary>('/api/v1/token-usage/summary', {
    params: { days, ...(instance_id ? { instance_id } : {}) }
  }).then(r => r.data)

export const getTokenUsageByInstance = (days = 7) =>
  apiClient.get<TokenUsageByInstance[]>('/api/v1/token-usage/by-instance', { params: { days } })
    .then(r => r.data)

export const getTokenUsageByUser = (days = 7) =>
  apiClient.get<TokenUsageByUser[]>('/api/v1/token-usage/by-user', { params: { days } })
    .then(r => r.data)

export const getTokenUsageByProvider = (days = 7) =>
  apiClient.get<TokenUsageByProvider[]>('/api/v1/token-usage/by-provider', { params: { days } })
    .then(r => r.data)

export const getTokenUsageByClientKey = (days = 7) =>
  apiClient.get<TokenUsageByClientKey[]>('/api/v1/token-usage/by-client-key', { params: { days } })
    .then(r => r.data)

export const listUserQuotas = () =>
  apiClient.get<UserQuotaListItem[]>('/api/v1/token-usage/quotas')
    .then(r => r.data)

export const upsertUserQuota = (userId: string, payload: UserQuotaUpsertRequest) =>
  apiClient.put<UserQuotaSummary>(`/api/v1/token-usage/quotas/${userId}`, payload)
    .then(r => r.data)

export const deleteUserQuota = (userId: string) =>
  apiClient.delete(`/api/v1/token-usage/quotas/${userId}`)
    .then(r => r.data)

export const reconcileTokenUsage = (params: ReconcileTokenUsageParams = {}) =>
  apiClient.post<ReconciliationResult[]>('/api/v1/token-usage/reconcile', null, { params })
    .then(r => r.data)

export const getDatabaseRuntimeHealth = () =>
  apiClient.get<DatabaseRuntimeHealth>('/api/v1/runtime-health/database')
    .then(r => r.data)

// ─── ECS 监控 ──────────────────────────────────────────────────────────────────

export interface EcsResourceStats {
  ecs_id: string
  cpu_usage_percent?: number
  memory_total_mb?: number
  memory_used_mb?: number
  memory_usage_percent?: number
  disk_total_gb?: number
  disk_used_gb?: number
  disk_usage_percent?: number
  load_avg_1m?: number
  load_avg_5m?: number
  load_avg_15m?: number
  uptime_seconds?: number
  process_count?: number
  net_rx_mb?: number
  net_tx_mb?: number
  docker_running?: number
  collected_at: string
  from_cache: boolean
  error?: string
}

export interface InstanceResourceStats {
  instance_id: string
  bridge_connected: boolean
  deploy_status: string
  soul_agent_status?: string
  soul_agent_last_sync?: string
  available_bins: string[]
  available_env: string[]
  platform_os: string
  skill_count: number
  enabled_skill_count: number
  model_provider?: string
  model_name?: string
  last_message_at?: string
  message_count: number
  collected_at: string
}

export const getEcsStats = (ecsId: string, forceRefresh = false) =>
  apiClient.get<EcsResourceStats>(`/api/v1/ecs/${ecsId}/stats`, {
    params: { force_refresh: forceRefresh }
  }).then(r => r.data)

export const getInstanceStats = (instanceId: string) =>
  apiClient.get<InstanceResourceStats>(`/api/v1/instances/${instanceId}/stats`)
    .then(r => r.data)
