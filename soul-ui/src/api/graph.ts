import { apiClient } from './client'
import type { GraphResponse } from '../types'

export async function getTopology(params?: {
  center_type?: string
  center_id?: string
}): Promise<GraphResponse> {
  const { data } = await apiClient.get<GraphResponse>('/api/v1/graph/topology', { params })
  return data
}

export async function getOrgTree(params?: {
  include_users?: boolean
  org_id?: string
}): Promise<GraphResponse> {
  const { data } = await apiClient.get<GraphResponse>('/api/v1/graph/org-tree', { params })
  return data
}
