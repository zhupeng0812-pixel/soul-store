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
    expect(result.recent_activities).toHaveLength(1)
  })

  it('should handle empty activities', async () => {
    const mockStats = {
      souls_count: 0,
      instances_count: 0,
      instances_online: 0,
      ecs_count: 0,
      recent_activities: [],
    }

    vi.mocked(apiClient.get).mockResolvedValueOnce({ data: mockStats })

    const result = await fetchDashboardStats()

    expect(result.recent_activities).toEqual([])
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
