import { apiClient } from './client'
import type { OpenClawImageResponse, OpenClawImageSourceType } from '../types'

export interface OpenClawImageFormPayload {
  name: string
  source_type: OpenClawImageSourceType
  image_ref: string
  archive_url?: string | null
  note?: string | null
  enabled?: boolean
  file?: File | null
}

function toFormData(payload: OpenClawImageFormPayload): FormData {
  const form = new FormData()
  form.set('name', payload.name)
  form.set('source_type', payload.source_type)
  form.set('image_ref', payload.image_ref)
  if (payload.archive_url != null) form.set('archive_url', payload.archive_url)
  if (payload.note != null) form.set('note', payload.note)
  if (payload.enabled != null) form.set('enabled', String(payload.enabled))
  if (payload.file) form.set('file', payload.file)
  return form
}

export const listOpenClawImages = (params?: { enabled?: boolean }) =>
  apiClient.get<OpenClawImageResponse[]>('/api/v1/openclaw-images', { params }).then((r) => r.data)

export const getOpenClawImage = (id: string) =>
  apiClient.get<OpenClawImageResponse>(`/api/v1/openclaw-images/${id}`).then((r) => r.data)

export const createOpenClawImage = (payload: OpenClawImageFormPayload) =>
  apiClient.post<OpenClawImageResponse>('/api/v1/openclaw-images', toFormData(payload), {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then((r) => r.data)

export const updateOpenClawImage = (id: string, payload: Partial<OpenClawImageFormPayload>) => {
  const form = new FormData()
  if (payload.name != null) form.set('name', payload.name)
  if (payload.source_type != null) form.set('source_type', payload.source_type)
  if (payload.image_ref != null) form.set('image_ref', payload.image_ref)
  if (payload.archive_url != null) form.set('archive_url', payload.archive_url)
  if (payload.note != null) form.set('note', payload.note)
  if (payload.enabled != null) form.set('enabled', String(payload.enabled))
  if (payload.file) form.set('file', payload.file)
  return apiClient.put<OpenClawImageResponse>(`/api/v1/openclaw-images/${id}`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then((r) => r.data)
}

export const deleteOpenClawImage = (id: string) =>
  apiClient.delete(`/api/v1/openclaw-images/${id}`)

