import { apiClient } from './client'
import type { ModelProviderCreate, ModelProviderResponse, ModelCreate, ModelResponse, TestResult } from '../types'

// Provider CRUD
export const createProvider = (body: ModelProviderCreate) =>
  apiClient.post<ModelProviderResponse>('/api/v1/model-providers', body).then(r => r.data)

export const listProviders = (params?: { enabled?: boolean }) =>
  apiClient.get<ModelProviderResponse[]>('/api/v1/model-providers', { params }).then(r => r.data)

export const getProvider = (id: string) =>
  apiClient.get<ModelProviderResponse>(`/api/v1/model-providers/${id}`).then(r => r.data)

export const updateProvider = (id: string, body: Partial<ModelProviderCreate>) =>
  apiClient.put<ModelProviderResponse>(`/api/v1/model-providers/${id}`, body).then(r => r.data)

export const deleteProvider = (id: string) =>
  apiClient.delete(`/api/v1/model-providers/${id}`)

export const testProvider = (id: string) =>
  apiClient.post<TestResult>(`/api/v1/model-providers/${id}/test`).then(r => r.data)

export const testProviderConnection = (body: { api_type: string; base_url: string; api_key: string }) =>
  apiClient.post<TestResult>('/api/v1/model-providers/test-connection', body).then(r => r.data)

// Models under provider
export const createModel = (providerId: string, body: ModelCreate) =>
  apiClient.post<ModelResponse>(`/api/v1/model-providers/${providerId}/models`, body).then(r => r.data)

export const listProviderModels = (providerId: string) =>
  apiClient.get<ModelResponse[]>(`/api/v1/model-providers/${providerId}/models`).then(r => r.data)
