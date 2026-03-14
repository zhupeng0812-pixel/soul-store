import { apiClient } from './client'
import type {
  UserCreate,
  UserUpdate,
  UserResponse,
  PaginatedUserListResponse,
  UserResourceOverviewResponse,
} from '../types'

export async function listUsers(params?: {
  org_id?: string
  department_id?: string
  search?: string
  limit?: number
  offset?: number
}): Promise<PaginatedUserListResponse> {
  const { data } = await apiClient.get<PaginatedUserListResponse>('/api/v1/users', { params })
  return data
}

export async function getUser(id: string): Promise<UserResponse> {
  const { data } = await apiClient.get<UserResponse>(`/api/v1/users/${id}`)
  return data
}

export async function getUserResourceOverview(id: string): Promise<UserResourceOverviewResponse> {
  const { data } = await apiClient.get<UserResourceOverviewResponse>(`/api/v1/users/${id}/resource-overview`)
  return data
}

export async function getMyResourceOverview(): Promise<UserResourceOverviewResponse> {
  const { data } = await apiClient.get<UserResourceOverviewResponse>('/api/v1/users/me/resource-overview')
  return data
}

export async function createUser(body: UserCreate): Promise<UserResponse> {
  const { data } = await apiClient.post<UserResponse>('/api/v1/users', body)
  return data
}

export async function updateUser(id: string, body: UserUpdate): Promise<UserResponse> {
  const { data } = await apiClient.put<UserResponse>(`/api/v1/users/${id}`, body)
  return data
}

export async function deleteUser(id: string): Promise<void> {
  await apiClient.delete(`/api/v1/users/${id}`)
}

export async function updateUserPassword(id: string, password: string): Promise<void> {
  await apiClient.put(`/api/v1/users/${id}/password`, { password })
}

export async function updateUserRoles(id: string, role_ids: string[]): Promise<void> {
  await apiClient.put(`/api/v1/users/${id}/roles`, { role_ids })
}

export async function getMe(): Promise<UserResponse> {
  const { data } = await apiClient.get<UserResponse>('/api/v1/users/me')
  return data
}

export async function patchMe(body: { display_name?: string; avatar?: string | null }): Promise<UserResponse> {
  const { data } = await apiClient.patch<UserResponse>('/api/v1/users/me', body)
  return data
}

export async function changeMyPassword(body: { old_password?: string; new_password: string }): Promise<void> {
  await apiClient.put('/api/v1/users/me/password', body)
}
