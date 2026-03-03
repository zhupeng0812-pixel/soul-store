<script setup lang="ts">
import { computed } from 'vue'
import { NAlert } from 'naive-ui'
import { useNetworkStatus } from '../../composables/useNetworkStatus'

const { isOnline, wasOffline } = useNetworkStatus()

const showOfflineBanner = computed(() => !isOnline.value)
const showRecoveredBanner = computed(() => isOnline.value && wasOffline.value)
</script>

<template>
  <div class="network-status-banner">
    <NAlert
      v-if="showOfflineBanner"
      type="warning"
      :show-icon="true"
      class="sticky top-0 z-50"
    >
      <template #header>
        <span class="font-medium">网络已断开</span>
      </template>
      您的设备已离线，部分功能可能无法使用。请检查网络连接。
    </NAlert>
    
    <NAlert
      v-if="showRecoveredBanner"
      type="success"
      :show-icon="true"
      class="sticky top-0 z-50"
    >
      <template #header>
        <span class="font-medium">网络已恢复</span>
      </template>
      网络连接已恢复，您可以继续使用所有功能。
    </NAlert>
  </div>
</template>

<style scoped>
.network-status-banner :deep(.n-alert) {
  border-radius: 0;
}
</style>
