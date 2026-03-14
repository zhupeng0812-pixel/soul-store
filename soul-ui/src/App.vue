<script setup lang="ts">
import { onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NConfigProvider, NMessageProvider, NDialogProvider } from 'naive-ui'
import { useAuthStore } from './stores/auth'
import { onUnauthorized, getRefreshToken, ensureAccessToken } from './api/client'
import { isDingtalkBridgeCallbackRoute } from './router'
import NetworkStatusBanner from './components/layout/NetworkStatusBanner.vue'
import AppMessageHandler from './components/layout/AppMessageHandler.vue'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

// 401 跳转登录页
onUnauthorized(() => {
  router.replace({ path: '/login', query: { redirect: router.currentRoute.value.fullPath } })
})

onMounted(async () => {
  if (isDingtalkBridgeCallbackRoute(route.path, route.query)) {
    return
  }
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
          <div class="app-content">
            <router-view />
          </div>
        </div>
      </NDialogProvider>
    </NMessageProvider>
  </NConfigProvider>
</template>

<style>
.app-wrapper {
  display: flex;
  flex-direction: column;
  height: 100vh;
  min-height: 100vh;
}

.app-content {
  display: flex;
  flex: 1;
  min-width: 0;
  min-height: 0;
  width: 100%;
}

.app-content > * {
  flex: 1 1 auto;
  min-width: 0;
}
</style>
