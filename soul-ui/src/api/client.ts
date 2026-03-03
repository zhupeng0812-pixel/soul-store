import axios, { type AxiosError } from 'axios'
import type { TokenResponse } from '../types'

// 开发时留空则走 Vite 代理 /api -> Core
const baseURL =
  (import.meta.env.VITE_API_BASE_URL as string)?.trim() || ''

export const apiClient = axios.create({
  baseURL,
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' },
})

/** 将后端返回的头像路径转为可请求的完整 URL（相对路径会加上 API baseURL） */
export function resolveAvatarUrl(avatar: string | null | undefined): string | undefined {
  if (avatar == null || typeof avatar !== 'string' || !avatar.trim()) return undefined
  const s = avatar.trim()
  if (s.startsWith('http://') || s.startsWith('https://')) return s
  const base = (apiClient.defaults.baseURL as string) || ''
  return base ? `${base.replace(/\/$/, '')}${s.startsWith('/') ? s : `/${s}`}` : s
}

const REFRESH_KEY = 'soul_ui_refresh_token'

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY)
}

export function setTokens(access: string, refresh: string) {
  localStorage.setItem(REFRESH_KEY, refresh)
  apiClient.defaults.headers.common['Authorization'] = `Bearer ${access}`
}

export function clearTokens() {
  localStorage.removeItem(REFRESH_KEY)
  delete apiClient.defaults.headers.common['Authorization']
}

export function setAccessToken(access: string) {
  apiClient.defaults.headers.common['Authorization'] = `Bearer ${access}`
}

export function getAccessToken(): string | null {
  const auth = apiClient.defaults.headers.common['Authorization'] as string | undefined
  return auth ? auth.replace('Bearer ', '') : null
}

let refreshPromise: Promise<string> | null = null

async function doRefresh(): Promise<string> {
  const refresh = getRefreshToken()
  if (!refresh) throw new Error('No refresh token')
  const { data } = await axios.post<TokenResponse>(`${baseURL}/api/v1/auth/refresh`, {
    refresh_token: refresh,
  })
  setTokens(data.access_token, data.refresh_token)
  return data.access_token
}

export function onUnauthorized(callback: () => void) {
  apiClient.interceptors.response.use(
    (res) => res,
    async (err: AxiosError) => {
      const original = err.config
      if (err.response?.status !== 401 || !original || (original as { _retry?: boolean })._retry) {
        if (err.response?.status === 401) callback()
        return Promise.reject(err)
      }
      try {
        if (!refreshPromise) refreshPromise = doRefresh()
        const token = await refreshPromise
        refreshPromise = null
        ;(original as { _retry?: boolean })._retry = true
        original.headers.Authorization = `Bearer ${token}`
        return apiClient(original)
      } catch {
        refreshPromise = null
        clearTokens()
        callback()
        return Promise.reject(err)
      }
    }
  )
}
