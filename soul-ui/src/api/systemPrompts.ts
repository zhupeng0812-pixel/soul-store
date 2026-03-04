import { apiClient } from './client'
import type { SystemPromptTemplate } from '../types'

export const listSystemPromptTemplates = () =>
  apiClient.get<SystemPromptTemplate[]>('/api/v1/system-prompt-templates').then(r => r.data)

export const createSystemPromptTemplate = (body: { name: string; content: string }) =>
  apiClient.post<SystemPromptTemplate>('/api/v1/system-prompt-templates', body).then(r => r.data)

export const updateSystemPromptTemplate = (id: string, body: { name: string; content: string }) =>
  apiClient.put<SystemPromptTemplate>(`/api/v1/system-prompt-templates/${id}`, body).then(r => r.data)

export const deleteSystemPromptTemplate = (id: string) =>
  apiClient.delete(`/api/v1/system-prompt-templates/${id}`)
