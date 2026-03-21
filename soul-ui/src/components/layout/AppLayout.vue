<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useMessage } from 'naive-ui'
import AppHeader from './AppHeader.vue'
import AppSidebar from './AppSidebar.vue'
import { DashboardSkeleton } from '../ui'
import { onApiError } from '../../api/client'

const isLoading = ref(true)
const message = useMessage()

onMounted(() => {
  // 注册 API 错误提示
  onApiError((msg: string) => {
    message.error(msg)
  })
  
  // 模拟首屏加载完成
  setTimeout(() => {
    isLoading.value = false
  }, 300)
})
</script>

<template>
  <div class="flex h-full min-h-0 w-full overflow-hidden bg-gray-50">
    <AppSidebar />
    <div class="flex min-h-0 min-w-0 flex-1 flex-col">
      <AppHeader />
      <main
        id="app-main-content"
        class="relative flex-1 min-h-0 overflow-auto overscroll-contain p-2 sm:p-4 bg-white"
      >
        <DashboardSkeleton v-if="isLoading" />
        <router-view v-else :key="$route.fullPath" v-slot="{ Component, route }">
          <transition name="fade" mode="out-in">
            <component :is="Component" :key="route.fullPath" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.15s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

#app-main-content:fullscreen {
  background-color: #ffffff;
}

#app-main-content:-webkit-full-screen {
  background-color: #ffffff;
}
</style>
