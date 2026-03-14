import { apiClient, setTokens, clearTokens } from './client'
import type {
  DingtalkConfig,
  DingtalkDesktopLoginCompleteResponse,
  DingtalkLoginOptionsResponse,
  LoginRequest,
  TokenResponse,
  UserInfo,
} from '../types'

export async function login(body: LoginRequest): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>('/api/v1/auth/login', body)
  setTokens(data.access_token, data.refresh_token)
  return data
}

export async function dingtalkLogin(authCode: string, orgId?: string | null): Promise<TokenResponse> {
  const { data } = await apiClient.post<TokenResponse>('/api/v1/auth/dingtalk', {
    auth_code: authCode,
    org_id: orgId,
  })
  setTokens(data.access_token, data.refresh_token)
  return data
}

export async function getDingtalkLoginOptions(): Promise<DingtalkLoginOptionsResponse> {
  const { data } = await apiClient.get<DingtalkLoginOptionsResponse>('/api/v1/auth/dingtalk/login-options')
  return data
}

export async function getDingtalkConfig(orgId?: string | null): Promise<DingtalkConfig> {
  const { data } = await apiClient.get<DingtalkConfig>('/api/v1/auth/dingtalk/config', {
    params: orgId ? { org_id: orgId } : undefined,
  })
  return data
}

export async function completeDesktopDingtalkLogin(
  authCode: string,
  state: string,
): Promise<DingtalkDesktopLoginCompleteResponse> {
  const { data } = await apiClient.post<DingtalkDesktopLoginCompleteResponse>(
    '/api/v1/auth/dingtalk/desktop/complete',
    {
      auth_code: authCode,
      state,
    },
  )
  return data
}

export async function bindDingtalk(authCode: string, orgId?: string | null): Promise<UserInfo> {
  const { data } = await apiClient.post<UserInfo>('/api/v1/auth/dingtalk/bind', {
    auth_code: authCode,
    org_id: orgId,
  })
  return data
}

export async function unbindDingtalk(): Promise<UserInfo> {
  const { data } = await apiClient.delete<UserInfo>('/api/v1/auth/dingtalk/bind')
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
