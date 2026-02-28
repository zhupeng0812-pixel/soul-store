<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NConfigProvider, NMessageProvider, NDialogProvider } from 'naive-ui'
import { useAuthStore } from './stores/auth'
import { onUnauthorized, getRefreshToken } from './api/client'

const router = useRouter()
const auth = useAuthStore()

onUnauthorized(() => {
  router.replace({ path: '/login', query: { redirect: router.currentRoute.value.fullPath } })
})

onMounted(async () => {
  if (getRefreshToken() && !auth.user) {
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
        <router-view />
      </NDialogProvider>
    </NMessageProvider>
  </NConfigProvider>
</template>
