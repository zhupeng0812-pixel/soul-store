import { apiClient } from './client'

export interface DashboardStatusSummary {
  online_rate: number
  healthy_instances: number
  attention_instances: number
  failed_instances: number
  offline_instances: number
  redeploy_required: number
  stopped_instances: number
  deploying_instances: number
  active_models: number
  ecs_abnormal: number
  ecs_running: number
}

export interface DashboardBreakdownItem {
  status: string
  count: number
}

export interface DashboardModelBreakdownItem {
  name: string
  count: number
}

export interface DashboardAttentionInstance {
  id: string
  name: string
  reason: string
  deploy_status: string
  bridge_connected: boolean
  model_name: string | null
  updated_at: string
}

export interface DashboardEcsOverviewItem {
  id: string
  name: string
  status: string
  provider: string
  region: string | null
  instance_count: number
  updated_at: string
}

export interface DashboardRecentActivitySummary {
  deploy_count_24h: number
  sync_count_24h: number
  chat_count_24h: number
}

export interface DashboardStats {
  souls_count: number
  instances_count: number
  instances_online: number
  ecs_count: number
  status_summary: DashboardStatusSummary
  deploy_status_breakdown: DashboardBreakdownItem[]
  ecs_status_breakdown: DashboardBreakdownItem[]
  model_breakdown: DashboardModelBreakdownItem[]
  attention_instances: DashboardAttentionInstance[]
  ecs_overview: DashboardEcsOverviewItem[]
  recent_activity_summary: DashboardRecentActivitySummary
  recent_activities: Array<{
    id: string
    type: string
    title: string
    description?: string
    created_at: string
  }>
}

export async function fetchDashboardStats(): Promise<DashboardStats> {
  const { data } = await apiClient.get('/api/v1/dashboard/stats')
  return data
}
