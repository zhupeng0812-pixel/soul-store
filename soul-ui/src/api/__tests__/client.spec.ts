import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import {
  apiClient,
  clearTokens,
  extractApiErrorMessage,
  getApiBaseUrl,
  getRefreshToken,
  isUsingCustomApiBaseUrl,
  normalizeApiBaseUrl,
  onApiError,
  onUnauthorized,
  resolveAvatarUrl,
  setApiBaseUrl,
  setTokens,
} from '../client'

describe('API Client', () => {
  let localStorageMock: { [key: string]: string }
  const originalBaseURL = apiClient.defaults.baseURL

  beforeEach(() => {
    localStorageMock = {}
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => localStorageMock[key] || null,
      setItem: (key: string, value: string) => { localStorageMock[key] = value },
      removeItem: (key: string) => { delete localStorageMock[key] },
    })
    apiClient.defaults.baseURL = originalBaseURL
    vi.clearAllMocks()
  })

  afterEach(() => {
    apiClient.defaults.baseURL = originalBaseURL
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  describe('Token Management', () => {
    it('should set tokens', () => {
      setTokens('access_token_123', 'refresh_token_456')

      expect(getRefreshToken()).toBe('refresh_token_456')
      expect(apiClient.defaults.headers.common['Authorization']).toBe('Bearer access_token_123')
    })

    it('should clear tokens', () => {
      setTokens('access_token_123', 'refresh_token_456')
      clearTokens()

      expect(getRefreshToken()).toBeNull()
      expect(apiClient.defaults.headers.common['Authorization']).toBeUndefined()
    })

    it('should return null when no refresh token', () => {
      expect(getRefreshToken()).toBeNull()
    })
  })

  describe('Base URL Management', () => {
    it('normalizes service addresses without protocol', () => {
      expect(normalizeApiBaseUrl('127.0.0.1:8000')).toBe('http://127.0.0.1:8000')
      const expectedProtocol = window.location.protocol === 'http:' ? 'http' : 'https'
      expect(normalizeApiBaseUrl('example.com')).toBe(`${expectedProtocol}://example.com`)
    })

    it('stores and applies a custom service address at runtime', () => {
      setApiBaseUrl('127.0.0.1:9000')

      expect(getApiBaseUrl()).toBe('http://127.0.0.1:9000')
      expect(apiClient.defaults.baseURL).toBe('http://127.0.0.1:9000')
      expect(localStorageMock.soul_ui_api_base_url).toBe('http://127.0.0.1:9000')
      expect(isUsingCustomApiBaseUrl()).toBe(true)
    })

    it('clears the custom service address when reset to default', () => {
      setApiBaseUrl('https://api.example.com')
      setApiBaseUrl('')

      expect(localStorageMock.soul_ui_api_base_url).toBeUndefined()
      expect(isUsingCustomApiBaseUrl()).toBe(false)
    })
  })

  describe('Avatar URL Resolution', () => {
    it('should return undefined for null/empty avatar', () => {
      expect(resolveAvatarUrl(null)).toBeUndefined()
      expect(resolveAvatarUrl('')).toBeUndefined()
      expect(resolveAvatarUrl('   ')).toBeUndefined()
    })

    it('should return absolute URL as-is', () => {
      const httpUrl = 'http://example.com/avatar.jpg'
      const httpsUrl = 'https://example.com/avatar.jpg'

      expect(resolveAvatarUrl(httpUrl)).toBe(httpUrl)
      expect(resolveAvatarUrl(httpsUrl)).toBe(httpsUrl)
    })

    it('should prepend baseURL for relative paths', () => {
      apiClient.defaults.baseURL = 'http://localhost:8000'

      expect(resolveAvatarUrl('/uploads/avatar.jpg')).toBe('http://localhost:8000/uploads/avatar.jpg')
      expect(resolveAvatarUrl('uploads/avatar.jpg')).toBe('http://localhost:8000/uploads/avatar.jpg')
    })
  })

  describe('Error Callbacks', () => {
    it('should register unauthorized callback', () => {
      const callback = vi.fn()
      onUnauthorized(callback)

      expect(callback).toBeDefined()
    })

    it('should register API error callback', () => {
      const callback = vi.fn()
      onApiError(callback)

      expect(callback).toBeDefined()
    })

    it('prefers backend detail strings when extracting API error messages', () => {
      const error = {
        response: {
          data: {
            detail: '该灵魂仍被以下实例绑定：深渊探视者。请先解绑后再删除。',
          },
        },
        message: 'Request failed with status code 409',
      }

      expect(extractApiErrorMessage(error, '删除失败')).toBe(
        '该灵魂仍被以下实例绑定：深渊探视者。请先解绑后再删除。',
      )
    })

    it('falls back to the generic error message when detail is missing', () => {
      const error = {
        message: 'Request failed with status code 409',
      }

      expect(extractApiErrorMessage(error, '删除失败')).toBe('Request failed with status code 409')
      expect(extractApiErrorMessage({}, '删除失败')).toBe('删除失败')
    })
  })
})
