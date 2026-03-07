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
  <div class="flex min-h-screen bg-gray-50">
    <AppSidebar />
    <div class="flex flex-1 flex-col min-w-0">
      <AppHeader />
      <main class="flex-1 p-4 sm:p-6 overflow-auto">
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
</style>
