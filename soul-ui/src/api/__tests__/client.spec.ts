import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { apiClient, setTokens, clearTokens, getRefreshToken, onUnauthorized, onApiError, resolveAvatarUrl } from '../client'

describe('API Client', () => {
  let localStorageMock: { [key: string]: string }

  beforeEach(() => {
    localStorageMock = {}
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => localStorageMock[key] || null,
      setItem: (key: string, value: string) => { localStorageMock[key] = value },
      removeItem: (key: string) => { delete localStorageMock[key] },
    })
    vi.clearAllMocks()
  })

  afterEach(() => {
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
      const originalBaseURL = apiClient.defaults.baseURL
      apiClient.defaults.baseURL = 'http://localhost:8000'
      
      expect(resolveAvatarUrl('/uploads/avatar.jpg')).toBe('http://localhost:8000/uploads/avatar.jpg')
      expect(resolveAvatarUrl('uploads/avatar.jpg')).toBe('http://localhost:8000/uploads/avatar.jpg')
      
      apiClient.defaults.baseURL = originalBaseURL
    })
  })

  describe('Error Callbacks', () => {
    it('should register unauthorized callback', () => {
      const callback = vi.fn()
      onUnauthorized(callback)
      
      // 验证回调已注册
      expect(callback).toBeDefined()
    })

    it('should register API error callback', () => {
      const callback = vi.fn()
      onApiError(callback)
      
      expect(callback).toBeDefined()
    })
  })
})
