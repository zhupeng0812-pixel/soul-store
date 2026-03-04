<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NConfigProvider, NMessageProvider, NDialogProvider } from 'naive-ui'
import { useAuthStore } from './stores/auth'
import { onUnauthorized, getRefreshToken, ensureAccessToken } from './api/client'
import NetworkStatusBanner from './components/layout/NetworkStatusBanner.vue'
import AppMessageHandler from './components/layout/AppMessageHandler.vue'

const router = useRouter()
const auth = useAuthStore()

// 401 跳转登录页
onUnauthorized(() => {
  router.replace({ path: '/login', query: { redirect: router.currentRoute.value.fullPath } })
})

onMounted(async () => {
  if (getRefreshToken() && !auth.user) {
    const ok = await ensureAccessToken()
    if (!ok) {
      auth.logout()
      return
    }
    try {
      await auth.loadUser()
    } catch {
      auth.logout()
    }
  }
})
</script>

<template>
  <NConfigProvider>
    <NMessageProvider>
      <NDialogProvider>
        <AppMessageHandler />
        <div class="app-wrapper">
          <NetworkStatusBanner />
          <router-view />
        </div>
      </NDialogProvider>
    </NMessageProvider>
  </NConfigProvider>
</template>

<style>
.app-wrapper {
  min-height: 100vh;
}
</style>
