<template>
  <NCard :title="title ?? '实例状态'" size="small">
    <template #header-extra>
      <NButton size="tiny" :loading="loading" quaternary @click="load">刷新</NButton>
    </template>
    <NSpin v-if="loading" :size="20" class="block mx-auto py-4" />
    <div v-else-if="stats" class="space-y-2 text-sm">
      <!-- 连接 & 部署状态 -->
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-24 shrink-0">Bridge</span>
        <NTag :type="stats.bridge_connected ? 'success' : 'error'" size="small">
          {{ stats.bridge_connected ? '在线' : '离线' }}
        </NTag>
      </div>
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-24 shrink-0">部署状态</span>
        <NTag :type="deployStatusType(stats.deploy_status)" size="small">
          {{ deployStatusLabel[stats.deploy_status] ?? stats.deploy_status }}
        </NTag>
      </div>
      <div v-if="stats.soul_agent_status" class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-24 shrink-0">soul-agent</span>
        <NTag :type="stats.soul_agent_status === 'online' ? 'success' : 'warning'" size="small">
          {{ stats.soul_agent_status === 'online' ? '在线' : stats.soul_agent_status }}
        </NTag>
        <span v-if="stats.soul_agent_last_sync" class="text-xs text-gray-400">
          同步 {{ formatDate(stats.soul_agent_last_sync) }}
        </span>
      </div>

      <!-- 模型 -->
      <div v-if="stats.model_provider || stats.model_name" class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-24 shrink-0">模型</span>
        <span class="text-gray-700">
          {{ [stats.model_provider, stats.model_name].filter(Boolean).join(' / ') }}
        </span>
      </div>

      <!-- 操作系统 -->
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-24 shrink-0">操作系统</span>
        <span>{{ stats.platform_os }}</span>
      </div>

      <!-- 技能 -->
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-24 shrink-0">已安装技能</span>
        <span>{{ stats.skill_count }} 个（{{ stats.enabled_skill_count }} 已启用）</span>
      </div>

      <!-- 聊天活跃度 -->
      <div class="flex items-center gap-2">
        <span class="text-xs text-gray-500 w-24 shrink-0">累计消息</span>
        <span>{{ stats.message_count }} 条</span>
        <span v-if="stats.last_message_at" class="text-xs text-gray-400">
          最近 {{ formatDate(stats.last_message_at) }}
        </span>
      </div>

      <!-- 可用工具 -->
      <div v-if="stats.available_bins.length > 0" class="flex items-start gap-2">
        <span class="text-xs text-gray-500 w-24 shrink-0 mt-0.5">可用工具</span>
        <div class="flex flex-wrap gap-1">
          <NTag v-for="b in stats.available_bins" :key="b" size="tiny">{{ b }}</NTag>
        </div>
      </div>

      <!-- 环境变量 -->
      <div v-if="stats.available_env.length > 0" class="flex items-start gap-2">
        <span class="text-xs text-gray-500 w-24 shrink-0 mt-0.5">已配置 ENV</span>
        <div class="flex flex-wrap gap-1">
          <NTag v-for="e in stats.available_env" :key="e" size="tiny" type="info">{{ e }}</NTag>
        </div>
      </div>
    </div>
    <div v-else class="text-center text-gray-400 py-4 text-sm">
      {{ loadError || '暂无数据' }}
    </div>
  </NCard>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { NButton, NCard, NSpin, NTag } from 'naive-ui'
import { getInstanceStats, type InstanceResourceStats } from '../../api/monitoring'

const props = defineProps<{
  instanceId: string
  title?: string
}>()

const stats = ref<InstanceResourceStats | null>(null)
const loading = ref(false)
const loadError = ref('')

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    stats.value = await getInstanceStats(props.instanceId)
  } catch {
    loadError.value = '实例状态加载失败'
  } finally {
    loading.value = false
  }
}

const deployStatusType = (s: string): 'success' | 'error' | 'warning' | 'info' | 'default' => {
  if (s === 'online') return 'success'
  if (s === 'failed') return 'error'
  if (s === 'deploying' || s === 'configuring' || s === 'connecting') return 'warning'
  if (s === 'deployed') return 'info'
  return 'default'
}

const deployStatusLabel: Record<string, string> = {
  pending: '未部署', configuring: '配置中', deploying: '部署中',
  deployed: '已部署', connecting: '连接中', online: '在线',
  failed: '失败', stopped: '已停止',
}

const formatDate = (s: string | null | undefined) => {
  if (!s) return '—'
  const d = new Date(s)
  if (Number.isNaN(d.getTime())) return '—'
  const mm = (d.getMonth() + 1).toString().padStart(2, '0')
  const dd = d.getDate().toString().padStart(2, '0')
  const hh = d.getHours().toString().padStart(2, '0')
  const mi = d.getMinutes().toString().padStart(2, '0')
  return `${mm}/${dd} ${hh}:${mi}`
}

onMounted(load)
</script>
