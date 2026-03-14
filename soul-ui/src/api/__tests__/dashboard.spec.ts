import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { fetchDashboardStats } from '../dashboard'
import { apiClient } from '../client'

// Mock apiClient
vi.mock('../client', () => ({
  apiClient: {
    get: vi.fn(),
  },
}))

describe('Dashboard API', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('should fetch dashboard stats successfully', async () => {
    const mockStats = {
      souls_count: 10,
      instances_count: 5,
      instances_online: 3,
      ecs_count: 2,
      status_summary: {
        online_rate: 60,
        healthy_instances: 3,
        attention_instances: 2,
        failed_instances: 1,
        offline_instances: 1,
        redeploy_required: 0,
        stopped_instances: 0,
        deploying_instances: 1,
        active_models: 2,
        ecs_abnormal: 1,
        ecs_running: 1,
      },
      deploy_status_breakdown: [
        { status: 'online', count: 3 },
        { status: 'failed', count: 1 },
        { status: 'deploying', count: 1 },
      ],
      ecs_status_breakdown: [
        { status: 'running', count: 1 },
        { status: 'unknown', count: 1 },
      ],
      model_breakdown: [
        { name: 'claude-sonnet', count: 3 },
        { name: 'gpt-4.1', count: 2 },
      ],
      attention_instances: [
        {
          id: 'inst-1',
          name: 'prod-agent',
          reason: '最近部署失败',
          deploy_status: 'failed',
          bridge_connected: false,
          model_name: 'claude-sonnet',
          updated_at: '2026-03-03T10:30:00Z',
        },
      ],
      ecs_overview: [
        {
          id: 'ecs-1',
          name: 'ecs-prod-1',
          status: 'running',
          provider: 'aliyun',
          region: 'cn-shanghai',
          instance_count: 3,
          updated_at: '2026-03-03T10:30:00Z',
        },
      ],
      recent_activity_summary: {
        deploy_count_24h: 3,
        sync_count_24h: 2,
        chat_count_24h: 15,
      },
      recent_activities: [
        {
          id: '1',
          type: 'deploy',
          title: 'test-instance - deploy',
          description: '状态: success',
          created_at: '2026-03-03T10:00:00Z',
        },
      ],
    }

    vi.mocked(apiClient.get).mockResolvedValueOnce({ data: mockStats })

    const result = await fetchDashboardStats()

    expect(apiClient.get).toHaveBeenCalledWith('/api/v1/dashboard/stats')
    expect(result).toEqual(mockStats)
    expect(result.souls_count).toBe(10)
    expect(result.instances_count).toBe(5)
    expect(result.instances_online).toBe(3)
    expect(result.ecs_count).toBe(2)
    expect(result.status_summary.attention_instances).toBe(2)
    expect(result.deploy_status_breakdown[0]?.status).toBe('online')
    expect(result.model_breakdown[0]?.name).toBe('claude-sonnet')
    expect(result.recent_activities).toHaveLength(1)
  })

  it('should handle empty activities', async () => {
    const mockStats = {
      souls_count: 0,
      instances_count: 0,
      instances_online: 0,
      ecs_count: 0,
      status_summary: {
        online_rate: 0,
        healthy_instances: 0,
        attention_instances: 0,
        failed_instances: 0,
        offline_instances: 0,
        redeploy_required: 0,
        stopped_instances: 0,
        deploying_instances: 0,
        active_models: 0,
        ecs_abnormal: 0,
        ecs_running: 0,
      },
      deploy_status_breakdown: [],
      ecs_status_breakdown: [],
      model_breakdown: [],
      attention_instances: [],
      ecs_overview: [],
      recent_activity_summary: {
        deploy_count_24h: 0,
        sync_count_24h: 0,
        chat_count_24h: 0,
      },
      recent_activities: [],
    }

    vi.mocked(apiClient.get).mockResolvedValueOnce({ data: mockStats })

    const result = await fetchDashboardStats()

    expect(result.recent_activities).toEqual([])
    expect(result.attention_instances).toEqual([])
  })

  it('should throw error when API fails', async () => {
    vi.mocked(apiClient.get).mockRejectedValueOnce(new Error('Network Error'))

    await expect(fetchDashboardStats()).rejects.toThrow('Network Error')
  })

  it('should handle API error with response', async () => {
    const error = {
      response: {
        status: 500,
        data: { detail: 'Internal Server Error' },
      },
    }
    vi.mocked(apiClient.get).mockRejectedValueOnce(error)

    await expect(fetchDashboardStats()).rejects.toEqual(error)
  })
})
