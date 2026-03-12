<template>
  <NCard :title="title ?? 'ECS 资源监控'" size="small" class="w-full">
    <template #header-extra>
      <NButton size="tiny" :loading="loading" quaternary @click="refresh(true)">
        刷新
      </NButton>
    </template>

    <NSpin v-if="loading && !stats" :size="20" class="block mx-auto py-6" />

    <div v-else-if="stats" class="space-y-4">
      <!-- 错误提示（不阻断显示） -->
      <NAlert v-if="stats.error" type="warning" size="small" :show-icon="false">
        {{ stats.error }}
      </NAlert>

      <!-- 核心指标：CPU / 内存 / 磁盘 -->
      <div class="space-y-2">
        <div class="flex items-center gap-2">
          <span class="text-xs text-gray-500 w-16 shrink-0">CPU</span>
          <NProgress
            type="line"
            :percentage="stats.cpu_usage_percent ?? 0"
            :status="progressStatus(stats.cpu_usage_percent ?? 0)"
            :show-indicator="false"
            class="flex-1"
          />
          <span class="text-sm font-medium w-14 text-right shrink-0">
            {{ stats.cpu_usage_percent != null ? `${stats.cpu_usage_percent}%` : 'N/A' }}
          </span>
        </div>

        <div class="flex items-center gap-2">
          <span class="text-xs text-gray-500 w-16 shrink-0">内存</span>
          <NProgress
            type="line"
            :percentage="stats.memory_usage_percent ?? 0"
            :status="progressStatus(stats.memory_usage_percent ?? 0)"
            :show-indicator="false"
            class="flex-1"
          />
          <span class="text-sm font-medium w-14 text-right shrink-0">
            <template v-if="stats.memory_used_mb != null && stats.memory_total_mb != null">
              {{ formatMB(stats.memory_used_mb) }}/{{ formatMB(stats.memory_total_mb) }}
            </template>
            <template v-else>N/A</template>
          </span>
        </div>

        <div class="flex items-center gap-2">
          <span class="text-xs text-gray-500 w-16 shrink-0">磁盘 /</span>
          <NProgress
            type="line"
            :percentage="stats.disk_usage_percent ?? 0"
            :status="progressStatus(stats.disk_usage_percent ?? 0)"
            :show-indicator="false"
            class="flex-1"
          />
          <span class="text-sm font-medium w-14 text-right shrink-0">
            <template v-if="stats.disk_used_gb != null && stats.disk_total_gb != null">
              {{ stats.disk_used_gb.toFixed(0) }}G/{{ stats.disk_total_gb.toFixed(0) }}G
            </template>
            <template v-else>N/A</template>
          </span>
        </div>
      </div>

      <!-- 次要指标：负载均值 -->
      <div v-if="stats.load_avg_1m != null" class="grid grid-cols-3 gap-2 text-center">
        <div class="rounded bg-gray-50 px-2 py-1">
          <div class="text-sm font-medium">{{ stats.load_avg_1m }}</div>
          <div class="text-xs text-gray-400">负载 1m</div>
        </div>
        <div v-if="stats.load_avg_5m != null" class="rounded bg-gray-50 px-2 py-1">
          <div class="text-sm font-medium">{{ stats.load_avg_5m }}</div>
          <div class="text-xs text-gray-400">负载 5m</div>
        </div>
        <div v-if="stats.load_avg_15m != null" class="rounded bg-gray-50 px-2 py-1">
          <div class="text-sm font-medium">{{ stats.load_avg_15m }}</div>
          <div class="text-xs text-gray-400">负载 15m</div>
        </div>
      </div>

      <!-- 其他指标网格 -->
      <div class="grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-gray-600">
        <span v-if="stats.uptime_seconds != null">
          <span class="text-gray-400 mr-1">运行时间</span>{{ formatUptime(stats.uptime_seconds) }}
        </span>
        <span v-if="stats.process_count != null">
          <span class="text-gray-400 mr-1">进程数</span>{{ stats.process_count }}
        </span>
        <span v-if="stats.docker_running != null">
          <span class="text-gray-400 mr-1">容器(运行)</span>{{ stats.docker_running }}
        </span>
        <span v-if="stats.net_rx_mb != null">
          <span class="text-gray-400 mr-1">网络 RX</span>{{ formatMB2(stats.net_rx_mb) }}
        </span>
        <span v-if="stats.net_tx_mb != null">
          <span class="text-gray-400 mr-1">网络 TX</span>{{ formatMB2(stats.net_tx_mb) }}
        </span>
        <span v-if="stats.from_cache" class="text-gray-400">（缓存数据）</span>
      </div>

      <div class="text-xs text-gray-300 text-right">
        采集时间 {{ formatTime(stats.collected_at) }}
      </div>
    </div>

    <div v-else class="text-center text-gray-400 py-6 text-sm">
      {{ loadError || '暂无数据' }}
    </div>
  </NCard>
</template>

<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { NAlert, NButton, NCard, NProgress, NSpin } from 'naive-ui'
import { getEcsStats, type EcsResourceStats } from '../../api/monitoring'

const props = defineProps<{
  ecsId: string
  title?: string
  autoRefreshMs?: number
  forceRefreshOnMount?: boolean
  forceRefreshOnInterval?: boolean
}>()

const emit = defineEmits<{
  (e: 'updated', stats: EcsResourceStats): void
  (e: 'refresh-error', message: string): void
}>()

const stats = ref<EcsResourceStats | null>(null)
const loading = ref(false)
const loadError = ref('')
let refreshTimer: number | null = null

async function refresh(force = false) {
  loading.value = true
  loadError.value = ''
  try {
    const nextStats = await getEcsStats(props.ecsId, force)
    stats.value = nextStats
    emit('updated', nextStats)
  } catch {
    loadError.value = '资源监控加载失败'
    emit('refresh-error', loadError.value)
  } finally {
    loading.value = false
  }
}

const progressStatus = (pct: number) =>
  pct >= 90 ? 'error' : pct >= 70 ? 'warning' : 'success'

const formatMB = (mb: number) =>
  mb >= 1024 ? `${(mb / 1024).toFixed(1)}G` : `${mb}M`

const formatMB2 = (mb: number) =>
  mb >= 1024 ? `${(mb / 1024).toFixed(2)} GB` : `${mb.toFixed(1)} MB`

const formatUptime = (s: number) => {
  const d = Math.floor(s / 86400)
  const h = Math.floor((s % 86400) / 3600)
  const m = Math.floor((s % 3600) / 60)
  if (d > 0) return `${d}天 ${h}时`
  if (h > 0) return `${h}时 ${m}分`
  return `${m}分`
}

const formatTime = (s: string) => {
  const d = new Date(s)
  if (Number.isNaN(d.getTime())) return '—'
  const h = d.getHours().toString().padStart(2, '0')
  const m = d.getMinutes().toString().padStart(2, '0')
  const sec = d.getSeconds().toString().padStart(2, '0')
  return `${h}:${m}:${sec}`
}

function stopAutoRefresh() {
  if (refreshTimer !== null) {
    clearInterval(refreshTimer)
    refreshTimer = null
  }
}

function startAutoRefresh() {
  stopAutoRefresh()
  if (!props.autoRefreshMs || props.autoRefreshMs <= 0) return
  refreshTimer = window.setInterval(() => {
    refresh(Boolean(props.forceRefreshOnInterval)).catch(() => {})
  }, props.autoRefreshMs)
}

onMounted(() => {
  refresh(Boolean(props.forceRefreshOnMount)).catch(() => {})
  startAutoRefresh()
})

onUnmounted(() => {
  stopAutoRefresh()
})

defineExpose({ refresh })
</script>
