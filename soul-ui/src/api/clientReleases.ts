import type { AxiosProgressEvent } from 'axios'
import { apiClient } from './client'
import type {
  ClientReleaseAssetDeliveryType,
  ClientReleaseAssetRole,
  ClientReleaseAssetResponse,
  ClientReleaseChannel,
  ClientReleaseCreate,
  ClientReleasePlatform,
  ClientReleaseProduct,
  ClientReleaseResponse,
  ClientReleaseStatus,
  ClientReleaseUpdate,
  ClientUpdateCheckResponse,
  PublicClientDownloadCatalogResponse,
  PublicClientDownloadItemResponse,
} from '../types'

export interface ClientReleaseAssetFormPayload {
  platform: ClientReleasePlatform
  asset_role: ClientReleaseAssetRole
  delivery_type: ClientReleaseAssetDeliveryType
  is_primary?: boolean
  is_public?: boolean
  label?: string | null
  external_url?: string | null
  sort_order?: number
  note?: string | null
  file?: File | null
}

export interface ClientReleaseAssetUploadOptions {
  onUploadProgress?: (event: AxiosProgressEvent) => void
}

function toAssetFormData(payload: Partial<ClientReleaseAssetFormPayload>): FormData {
  const form = new FormData()
  if (payload.platform != null) form.set('platform', payload.platform)
  if (payload.asset_role != null) form.set('asset_role', payload.asset_role)
  if (payload.delivery_type != null) form.set('delivery_type', payload.delivery_type)
  if (payload.is_primary != null) form.set('is_primary', String(payload.is_primary))
  if (payload.is_public != null) form.set('is_public', String(payload.is_public))
  if (payload.label != null) form.set('label', payload.label)
  if (payload.external_url != null) form.set('external_url', payload.external_url)
  if (payload.sort_order != null) form.set('sort_order', String(payload.sort_order))
  if (payload.note != null) form.set('note', payload.note)
  if (payload.file) form.set('file', payload.file)
  return form
}

export const listClientReleases = (params?: {
  product?: ClientReleaseProduct
  channel?: ClientReleaseChannel
  status?: ClientReleaseStatus
  platform?: ClientReleasePlatform
}) => apiClient.get<ClientReleaseResponse[]>('/api/v1/client-releases', { params }).then((r) => r.data)

export const getClientRelease = (id: string) =>
  apiClient.get<ClientReleaseResponse>(`/api/v1/client-releases/${id}`).then((r) => r.data)

export const createClientRelease = (payload: ClientReleaseCreate) =>
  apiClient.post<ClientReleaseResponse>('/api/v1/client-releases', payload).then((r) => r.data)

export const updateClientRelease = (id: string, payload: ClientReleaseUpdate) =>
  apiClient.put<ClientReleaseResponse>(`/api/v1/client-releases/${id}`, payload).then((r) => r.data)

export const deleteClientRelease = (id: string) =>
  apiClient.delete(`/api/v1/client-releases/${id}`)

export const publishClientRelease = (id: string) =>
  apiClient.post<ClientReleaseResponse>(`/api/v1/client-releases/${id}/publish`).then((r) => r.data)

export const unpublishClientRelease = (id: string) =>
  apiClient.post<ClientReleaseResponse>(`/api/v1/client-releases/${id}/unpublish`).then((r) => r.data)

export const archiveClientRelease = (id: string) =>
  apiClient.post<ClientReleaseResponse>(`/api/v1/client-releases/${id}/archive`).then((r) => r.data)

export const createClientReleaseAsset = (
  releaseId: string,
  payload: ClientReleaseAssetFormPayload,
  options?: ClientReleaseAssetUploadOptions,
) =>
  apiClient.post<ClientReleaseAssetResponse>(`/api/v1/client-releases/${releaseId}/assets`, toAssetFormData(payload), {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 30 * 60 * 1000,
    onUploadProgress: options?.onUploadProgress,
  }).then((r) => r.data)

export const updateClientReleaseAsset = (
  assetId: string,
  payload: Partial<ClientReleaseAssetFormPayload>,
  options?: ClientReleaseAssetUploadOptions,
) =>
  apiClient.put<ClientReleaseAssetResponse>(`/api/v1/client-release-assets/${assetId}`, toAssetFormData(payload), {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 30 * 60 * 1000,
    onUploadProgress: options?.onUploadProgress,
  }).then((r) => r.data)

export const deleteClientReleaseAsset = (assetId: string) =>
  apiClient.delete(`/api/v1/client-release-assets/${assetId}`)

export const getPublicClientDownloadCatalog = () =>
  apiClient.get<PublicClientDownloadCatalogResponse>('/api/v1/public/client-downloads/catalog').then((r) => r.data)

export const getPublicClientDownloadLatest = (params: {
  product: ClientReleaseProduct
  platform: ClientReleasePlatform
  channel?: ClientReleaseChannel
}) => apiClient.get<PublicClientDownloadItemResponse>('/api/v1/public/client-downloads/latest', { params }).then((r) => r.data)

export const checkClientUpdate = (params: {
  product: ClientReleaseProduct
  platform: ClientReleasePlatform
  channel?: ClientReleaseChannel
  current_version?: string
  current_build_number?: number
}) => apiClient.get<ClientUpdateCheckResponse>('/api/v1/public/client-updates/check', { params }).then((r) => r.data)
