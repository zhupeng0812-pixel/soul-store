import { apiClient } from './client'
import type { ModelResponse, ModelCreate, TestResult, InstanceModelItem, InstanceModelResponse } from '../types'

export const listModels = (params?: { enabled?: boolean; search?: string }) =>
  apiClient.get<ModelResponse[]>('/api/v1/models', { params }).then(r => r.data)

export const getModel = (id: string) =>
  apiClient.get<ModelResponse>(`/api/v1/models/${id}`).then(r => r.data)

export const updateModel = (id: string, body: Partial<ModelCreate>) =>
  apiClient.put<ModelResponse>(`/api/v1/models/${id}`, body).then(r => r.data)

export const deleteModel = (id: string) =>
  apiClient.delete(`/api/v1/models/${id}`)

export const testModel = (id: string) =>
  apiClient.post<TestResult>(`/api/v1/models/${id}/test`).then(r => r.data)

export const testModelCompletion = (body: {
  provider_id?: string
  api_type?: string
  base_url?: string
  api_key?: string
  model_id: string
}) =>
  apiClient.post<TestResult>('/api/v1/models/test-completion', body).then(r => r.data)

// Instance models
export const setInstanceModels = (instanceId: string, body: { models: InstanceModelItem[] }) =>
  apiClient.put<InstanceModelResponse[]>(`/api/v1/models/instances/${instanceId}/models`, body).then(r => r.data)

export const getInstanceModels = (instanceId: string) =>
  apiClient.get<InstanceModelResponse[]>(`/api/v1/models/instances/${instanceId}/models`).then(r => r.data)
