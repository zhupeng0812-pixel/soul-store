import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { login as apiLogin, dingtalkLogin as apiDingtalkLogin, logout as apiLogout, fetchMe } from '../api/auth'
import { getRefreshToken, clearTokens } from '../api/client'
import type { UserInfo } from '../types'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserInfo | null>(null)

  const isLoggedIn = computed(() => !!getRefreshToken())
  const displayName = computed(() => user.value?.display_name || user.value?.username || '')

  async function login(username: string, password: string) {
    await apiLogin({ username, password })
    await loadUser()
  }

  async function loginWithDingtalk(authCode: string, orgId?: string | null) {
    await apiDingtalkLogin(authCode, orgId)
    await loadUser()
  }

  function logout() {
    user.value = null
    clearTokens()
    apiLogout().catch(() => {})
  }

  async function loadUser() {
    const me = await fetchMe()
    user.value = me
    return me
  }

  function initTokenFromStorage() {
    const refresh = getRefreshToken()
    if (!refresh) return
    // Token will be set by interceptor on first request, or we could decode and set from storage
    // For now we rely on interceptor to add Bearer after refresh
  }

  return {
    user,
    isLoggedIn,
    displayName,
    login,
    loginWithDingtalk,
    logout,
    loadUser,
    initTokenFromStorage,
  }
})
