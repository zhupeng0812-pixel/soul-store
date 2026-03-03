import { apiClient } from './client'

export interface DashboardStats {
  souls_count: number
  instances_count: number
  instances_online: number
  ecs_count: number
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
