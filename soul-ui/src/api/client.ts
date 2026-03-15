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

export function resolveApiUrl(resource: string | null | undefined): string | undefined {
  if (resource == null || typeof resource !== 'string' || !resource.trim()) return undefined
  const normalized = resource.trim()
  if (normalized.startsWith('http://') || normalized.startsWith('https://')) return normalized
  const base = (apiClient.defaults.baseURL as string) || ''
  return base ? `${base.replace(/\/$/, '')}${normalized.startsWith('/') ? normalized : `/${normalized}`}` : normalized
}

/** 将后端返回的头像路径转为可请求的完整 URL（相对路径会加上 API baseURL） */
export function resolveAvatarUrl(avatar: string | null | undefined): string | undefined {
  return resolveApiUrl(avatar)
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

/**
 * 页面刷新后主动恢复 access token（避免首次请求 401）。
 * 有 refresh token 但没有 access token 时，先静默 refresh 一次。
 */
export async function ensureAccessToken(): Promise<boolean> {
  if (getAccessToken()) return true
  if (!getRefreshToken()) return false
  try {
    if (!refreshPromise) refreshPromise = doRefresh()
    await refreshPromise
    refreshPromise = null
    return true
  } catch {
    refreshPromise = null
    return false
  }
}

// 401 回调
let unauthorizedCallback: (() => void) | null = null

export function onUnauthorized(callback: () => void) {
  unauthorizedCallback = callback
}

// 错误提示回调
let errorMessageCallback: ((msg: string) => void) | null = null

export function onApiError(callback: (msg: string) => void) {
  errorMessageCallback = callback
}

// HTTP 状态码错误消息映射
const errorMessages: Record<number, string> = {
  400: '请求参数错误',
  401: '登录已过期，请重新登录',
  403: '无权访问该资源',
  404: '请求的资源不存在',
  422: '数据校验失败',
  429: '请求过于频繁，请稍后再试',
  500: '服务器内部错误',
  502: '网关错误',
  503: '服务暂时不可用',
}

// 全局响应拦截器
apiClient.interceptors.response.use(
  (res) => res,
  async (err: AxiosError) => {
    const { response, config, message: axiosMessage } = err
    const status = response?.status
    
    // 处理 401 - Token 过期
    if (status === 401) {
      const original = config
      if (!original || (original as { _retry?: boolean })._retry) {
        clearTokens()
        unauthorizedCallback?.()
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
        unauthorizedCallback?.()
        return Promise.reject(err)
      }
    }
    
    // 处理 422 - 表单校验错误
    if (status === 422) {
      const detail = (response?.data as { detail?: string | string[] })?.detail
      const msg = Array.isArray(detail) ? detail.join(', ') : (detail || '表单校验失败')
      errorMessageCallback?.(msg)
      return Promise.reject(err)
    }
    
    // 处理其他 HTTP 错误
    if (status && errorMessages[status]) {
      errorMessageCallback?.(errorMessages[status])
    } else if (!response) {
      // 网络错误
      if (axiosMessage?.includes('timeout')) {
        errorMessageCallback?.('请求超时，请稍后重试')
      } else if (axiosMessage?.includes('Network Error')) {
        errorMessageCallback?.('网络连接失败，请检查网络')
      }
    }
    
    return Promise.reject(err)
  }
)

// 全局请求拦截器 - 添加请求日志（开发环境）
if (import.meta.env.DEV) {
  apiClient.interceptors.request.use(
    (config) => {
      console.log(`[API] ${config.method?.toUpperCase()} ${config.url}`)
      return config
    },
    (error) => Promise.reject(error)
  )
}
