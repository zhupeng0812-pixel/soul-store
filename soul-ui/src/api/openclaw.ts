import { apiClient } from './client'
import type {
  OpenClawChannelSettings,
  OpenClawChannelSettingsResponse,
  OpenClawInstanceCreate,
  OpenClawInstanceUpdate,
  OpenClawInstanceResponse,
  PaginatedOpenClawInstanceListResponse,
  DeployLogResponse,
  OpenClawJsonConfigMode,
  OpenClawJsonConfigResponse,
} from '../types'

export async function listOpenClawInstances(params?: {
  ecs_id?: string
  search?: string
  limit?: number
  offset?: number
}): Promise<PaginatedOpenClawInstanceListResponse> {
  const { data } = await apiClient.get<PaginatedOpenClawInstanceListResponse>(
    '/api/v1/shells/openclaw/list',
    { params },
  )
  return data
}

export async function getOpenClawInstance(
  id: string,
): Promise<OpenClawInstanceResponse> {
  const { data } = await apiClient.get<OpenClawInstanceResponse>(
    `/api/v1/shells/openclaw/${id}`,
  )
  return data
}

export async function createOpenClawInstance(
  body: OpenClawInstanceCreate,
): Promise<OpenClawInstanceResponse> {
  const { data } = await apiClient.post<OpenClawInstanceResponse>(
    '/api/v1/shells/openclaw',
    body,
  )
  return data
}

export async function updateOpenClawInstance(
  id: string,
  body: OpenClawInstanceUpdate,
): Promise<OpenClawInstanceResponse> {
  const { data } = await apiClient.put<OpenClawInstanceResponse>(
    `/api/v1/shells/openclaw/${id}`,
    body,
  )
  return data
}

export async function deployOpenClawInstance(
  id: string,
): Promise<OpenClawInstanceResponse> {
  const { data } = await apiClient.post<OpenClawInstanceResponse>(
    `/api/v1/shells/openclaw/${id}/deploy`,
  )
  return data
}

export async function stopOpenClawInstance(
  id: string,
): Promise<OpenClawInstanceResponse> {
  const { data } = await apiClient.post<OpenClawInstanceResponse>(
    `/api/v1/shells/openclaw/${id}/stop`,
  )
  return data
}

export async function restartOpenClawInstance(
  id: string,
): Promise<OpenClawInstanceResponse> {
  const { data } = await apiClient.post<OpenClawInstanceResponse>(
    `/api/v1/shells/openclaw/${id}/restart`,
  )
  return data
}

export async function getOpenClawInstanceLogs(
  id: string,
  lines = 100,
): Promise<string> {
  const { data } = await apiClient.get<{ logs: string }>(
    `/api/v1/shells/openclaw/${id}/logs`,
    { params: { lines } },
  )
  return data.logs
}

export async function patchOpenClawInstance(
  id: string,
  body: {
    name?: string
    soul_id?: string | null
    image_id?: string | null
    browser_enabled?: boolean
    kimi_web_search_enabled?: boolean
    llm_access_mode?: 'gateway' | 'direct'
  },
): Promise<OpenClawInstanceResponse> {
  const { data } = await apiClient.patch<OpenClawInstanceResponse>(
    `/api/v1/shells/openclaw/${id}`,
    body,
  )
  return data
}

export async function getOpenClawChannelSettings(
  id: string,
): Promise<OpenClawChannelSettingsResponse> {
  const { data } = await apiClient.get<OpenClawChannelSettingsResponse>(
    `/api/v1/shells/openclaw/${id}/channels`,
  )
  return data
}

export async function updateOpenClawChannelSettings(
  id: string,
  body: OpenClawChannelSettings,
): Promise<OpenClawChannelSettingsResponse> {
  const { data } = await apiClient.put<OpenClawChannelSettingsResponse>(
    `/api/v1/shells/openclaw/${id}/channels`,
    body,
  )
  return data
}

export async function getOpenClawJsonConfig(
  id: string,
): Promise<OpenClawJsonConfigResponse> {
  const { data } = await apiClient.get<OpenClawJsonConfigResponse>(
    `/api/v1/shells/openclaw/${id}/openclaw-config`,
  )
  return data
}

export async function updateOpenClawJsonConfig(
  id: string,
  body: { mode: OpenClawJsonConfigMode; config: Record<string, unknown> | null },
): Promise<OpenClawJsonConfigResponse> {
  const { data } = await apiClient.put<OpenClawJsonConfigResponse>(
    `/api/v1/shells/openclaw/${id}/openclaw-config`,
    body,
  )
  return data
}

/** 列出根目录内容时传 ROOT_PATH，会请求 GET .../files/ 使后端收到 path="" */
export const OPENCLAW_LIST_ROOT_PATH = '.' as const

export async function listOpenClawFiles(
  instanceId: string,
  path: string = '',
): Promise<unknown> {
  // path === '.' 时请求 .../files/（尾斜杠），后端 path 为空，用于列出根目录内容
  // 对路径各段分别 encode，保留 "/"，避免中文等导致 400
  const encodePath = (p: string) => p.split('/').map((s) => encodeURIComponent(s)).join('/')
  const url =
    path === OPENCLAW_LIST_ROOT_PATH
      ? `/api/v1/openclaw/${instanceId}/files/`
      : path
        ? `/api/v1/openclaw/${instanceId}/files/${encodePath(path)}`
        : `/api/v1/openclaw/${instanceId}/files`
  const { data } = await apiClient.get(url)
  return data
}

const encodeFilePath = (p: string) => p.split('/').map((s) => encodeURIComponent(s)).join('/')

export async function getOpenClawFile(
  instanceId: string,
  path: string,
  onProgress?: (percent: number) => void,
): Promise<string> {
  const { data } = await apiClient.get<string>(
    `/api/v1/openclaw/${instanceId}/files/${encodeFilePath(path)}`,
    {
      responseType: 'text',
      onDownloadProgress: onProgress
        ? (e) => { if (e.total) onProgress(Math.round((e.loaded / e.total) * 100)) }
        : undefined,
    },
  )
  return data
}

export async function getOpenClawFileBlob(
  instanceId: string,
  path: string,
  onProgress?: (percent: number) => void,
): Promise<Blob> {
  const { data } = await apiClient.get<Blob>(
    `/api/v1/openclaw/${instanceId}/files/${encodeFilePath(path)}`,
    {
      responseType: 'blob',
      onDownloadProgress: onProgress
        ? (e) => { if (e.total) onProgress(Math.round((e.loaded / e.total) * 100)) }
        : undefined,
    },
  )
  return data
}

export async function putOpenClawFile(
  instanceId: string,
  path: string,
  content: string,
): Promise<unknown> {
  const { data } = await apiClient.put(
    `/api/v1/openclaw/${instanceId}/files/${encodeFilePath(path)}`,
    content,
    { headers: { 'Content-Type': 'text/plain' } },
  )
  return data
}

export async function getDeployLogs(id: string, limit = 10): Promise<DeployLogResponse[]> {
  const { data } = await apiClient.get<DeployLogResponse[]>(
    `/api/v1/shells/openclaw/${id}/deploy-logs`,
    { params: { limit } },
  )
  return data
}

export async function createOpenClawDir(instanceId: string, path: string): Promise<unknown> {
  const { data } = await apiClient.post(
    `/api/v1/openclaw/${instanceId}/files/${encodeFilePath(path)}`,
  )
  return data
}

export async function renameOpenClawFile(
  instanceId: string,
  path: string,
  newPath: string,
): Promise<unknown> {
  const { data } = await apiClient.patch(
    `/api/v1/openclaw/${instanceId}/files/${encodeFilePath(path)}`,
    { new_path: newPath },
  )
  return data
}

export async function deleteOpenClawFile(instanceId: string, path: string): Promise<unknown> {
  const { data } = await apiClient.delete(
    `/api/v1/openclaw/${instanceId}/files/${encodeFilePath(path)}`,
  )
  return data
}

export async function uploadOpenClawFile(
  instanceId: string,
  path: string,
  file: File,
): Promise<unknown> {
  const { data } = await apiClient.put(
    `/api/v1/openclaw/${instanceId}/files/${encodeFilePath(path)}`,
    file,
    { headers: { 'Content-Type': file.type || 'application/octet-stream' } },
  )
  return data
}
