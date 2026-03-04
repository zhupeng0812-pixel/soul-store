<template>
  <NCard :title="title" size="small" class="w-full">
    <template #header-extra>
      <NButton
        size="tiny"
        :loading="loading"
        quaternary
        @click="refresh(true)"
      >
        🔄 刷新
      </NButton>
    </template>

    <NSpin v-if="loading && !stats" :size="20" class="block mx-auto py-6" />

    <div v-else-if="error" class="text-red-500 text-sm py-4 text-center">
      {{ error }}
    </div>

    <div v-else-if="stats" class="space-y-3">
      <!-- CPU -->
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-16 shrink-0">CPU</span>
        <NProgress
          type="line"
          :percentage="stats.cpu_usage_percent ?? 0"
          :status="progressStatus(stats.cpu_usage_percent ?? 0)"
          :show-indicator="false"
          class="flex-1"
        />
        <span class="text-sm font-medium w-12 text-right">
          {{ stats.cpu_usage_percent != null ? `${stats.cpu_usage_percent}%` : 'N/A' }}
        </span>
      </div>

      <!-- 内存 -->
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-16 shrink-0">内存</span>
        <NProgress
          type="line"
          :percentage="stats.memory_usage_percent ?? 0"
          :status="progressStatus(stats.memory_usage_percent ?? 0)"
          :show-indicator="false"
          class="flex-1"
        />
        <span class="text-sm font-medium w-12 text-right">
          <template v-if="stats.memory_used_mb != null && stats.memory_total_mb != null">
            {{ formatMB(stats.memory_used_mb) }}/{{ formatMB(stats.memory_total_mb) }}
          </template>
          <template v-else>N/A</template>
        </span>
      </div>

      <!-- 磁盘 -->
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-16 shrink-0">磁盘</span>
        <NProgress
          type="line"
          :percentage="stats.disk_usage_percent ?? 0"
          :status="progressStatus(stats.disk_usage_percent ?? 0)"
          :show-indicator="false"
          class="flex-1"
        />
        <span class="text-sm font-medium w-12 text-right">
          <template v-if="stats.disk_used_gb != null && stats.disk_total_gb != null">
            {{ stats.disk_used_gb.toFixed(0) }}G/{{ stats.disk_total_gb.toFixed(0) }}G
          </template>
          <template v-else>N/A</template>
        </span>
      </div>

      <!-- 其他信息 -->
      <div class="flex gap-4 pt-1 text-xs text-gray-500">
        <span v-if="stats.load_avg_1m != null">负载 {{ stats.load_avg_1m }}</span>
        <span v-if="stats.uptime_seconds != null">运行 {{ formatUptime(stats.uptime_seconds) }}</span>
        <span v-if="stats.from_cache" class="text-gray-400">（缓存）</span>
        <span v-if="stats.error" class="text-red-400">{{ stats.error }}</span>
      </div>
    </div>

    <div v-else class="text-center text-gray-400 py-6 text-sm">暂无数据</div>
  </NCard>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { NButton, NCard, NProgress, NSpin } from 'naive-ui'
import { getEcsStats, type EcsResourceStats } from '../../api/monitoring'

const props = defineProps<{
  ecsId: string
  title?: string
}>()

const stats = ref<EcsResourceStats | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)

async function refresh(force = false) {
  loading.value = true
  error.value = null
  try {
    stats.value = await getEcsStats(props.ecsId, force)
  } catch (e: unknown) {
    error.value = e instanceof Error ? e.message : '采集失败'
  } finally {
    loading.value = false
  }
}

const progressStatus = (pct: number) =>
  pct >= 90 ? 'error' : pct >= 70 ? 'warning' : 'success'

const formatMB = (mb: number) =>
  mb >= 1024 ? `${(mb / 1024).toFixed(1)}G` : `${mb}M`

const formatUptime = (s: number) => {
  const d = Math.floor(s / 86400)
  const h = Math.floor((s % 86400) / 3600)
  return d > 0 ? `${d}天${h}时` : `${h}时`
}

onMounted(() => refresh())
</script>
