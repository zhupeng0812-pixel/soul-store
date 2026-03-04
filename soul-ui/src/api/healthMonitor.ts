import { apiClient } from './client'
import type { ProviderHealthLog, ProbeAllResult } from '../types'

export const probeProvider = (providerId: string) =>
  apiClient.post<ProviderHealthLog>(`/api/v1/model-providers/${providerId}/probe`).then(r => r.data)

export const getProviderHealthLogs = (providerId: string, limit = 20) =>
  apiClient.get<ProviderHealthLog[]>(`/api/v1/model-providers/${providerId}/health-logs`, { params: { limit } }).then(r => r.data)

export const probeAll = () =>
  apiClient.post<ProbeAllResult>('/api/v1/model-providers/probe-all').then(r => r.data)
