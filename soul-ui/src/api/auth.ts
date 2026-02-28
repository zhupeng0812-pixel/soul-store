import { apiClient, setTokens, clearTokens } from './client'
import type { LoginRequest, TokenResponse, UserInfo } from '../types'

export async function login(body: LoginRequest): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>('/api/v1/auth/login', body)
  setTokens(data.access_token, data.refresh_token)
  return data
}

export async function logout(): Promise<void> {
  try {
    await apiClient.post('/api/v1/auth/logout')
  } finally {
    clearTokens()
  }
}

export function logoutLocal(): void {
  clearTokens()
}

export async function fetchMe(): Promise<UserInfo> {
  const { data } = await apiClient.get<UserInfo>('/api/v1/auth/me')
  return data
}
