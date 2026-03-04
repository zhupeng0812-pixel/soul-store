<template>
  <NCard :title="title || '实例状态'" size="small">
    <NSpin v-if="loading" :size="20" class="block mx-auto py-4" />
    <div v-else-if="stats" class="space-y-2 text-sm">
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-20 shrink-0">Bridge</span>
        <NTag :type="stats.bridge_connected ? 'success' : 'error'" size="small">
          {{ stats.bridge_connected ? '在线' : '离线' }}
        </NTag>
      </div>
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-20 shrink-0">操作系统</span>
        <span>{{ stats.platform_os }}</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-20 shrink-0">已安装技能</span>
        <span>{{ stats.skill_count }} 个（{{ stats.enabled_skill_count }} 已启用）</span>
      </div>
      <div v-if="stats.available_bins.length > 0" class="flex items-start gap-2">
        <span class="text-xs text-gray-500 w-20 shrink-0 mt-0.5">可用工具</span>
        <div class="flex flex-wrap gap-1">
          <NTag v-for="b in stats.available_bins" :key="b" size="tiny">{{ b }}</NTag>
        </div>
      </div>
      <div v-if="stats.available_env.length > 0" class="flex items-start gap-2">
        <span class="text-xs text-gray-500 w-20 shrink-0 mt-0.5">环境变量</span>
        <div class="flex flex-wrap gap-1">
          <NTag v-for="e in stats.available_env" :key="e" size="tiny" type="info">{{ e }}</NTag>
        </div>
      </div>
    </div>
    <div v-else class="text-center text-gray-400 py-4 text-sm">暂无数据</div>
  </NCard>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { NCard, NSpin, NTag } from 'naive-ui'
import { getInstanceStats, type InstanceResourceStats } from '../../api/monitoring'

const props = defineProps<{
  instanceId: string
  title?: string
}>()

const stats = ref<InstanceResourceStats | null>(null)
const loading = ref(false)

onMounted(async () => {
  loading.value = true
  try {
    stats.value = await getInstanceStats(props.instanceId)
  } finally {
    loading.value = false
  }
})
</script>
