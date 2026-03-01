import { apiClient } from './client'
import type {
  OpenClawInstanceCreate,
  OpenClawInstanceUpdate,
  OpenClawInstanceResponse,
  OpenClawInstanceListResponse,
} from '../types'

export async function listOpenClawInstances(params?: {
  ecs_id?: string
}): Promise<OpenClawInstanceListResponse[]> {
  const { data } = await apiClient.get<OpenClawInstanceListResponse[]>(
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
