import { apiClient } from './client'

// ─── Token 用量 ────────────────────────────────────────────────────────────────

export interface TokenUsageRecord {
  id: string
  instance_id?: string
  user_id?: string
  session_key?: string
  model: string
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  created_at: string
}

export interface TokenUsageSummary {
  total_prompt_tokens: number
  total_completion_tokens: number
  total_tokens: number
  call_count: number
  model_breakdown: Record<string, number>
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

export const getMyTokenUsage = (limit = 50, offset = 0) =>
  apiClient.get<TokenUsageRecord[]>('/api/v1/token-usage/my', { params: { limit, offset } })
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
