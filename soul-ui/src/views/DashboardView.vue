<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  NButton,
  NCard,
  NEmpty,
  NGi,
  NGrid,
  NProgress,
  NSpin,
  NSpace,
  NTag,
  NTimeline,
  NTimelineItem,
} from 'naive-ui'
import BreadcrumbNav from '../components/layout/BreadcrumbNav.vue'
import {
  fetchDashboardStats,
  type DashboardAttentionInstance,
  type DashboardBreakdownItem,
  type DashboardEcsOverviewItem,
  type DashboardModelBreakdownItem,
  type DashboardRecentActivitySummary,
  type DashboardStats,
  type DashboardStatusSummary,
} from '../api/dashboard'
import { listEcs } from '../api/ecs'
import { getEcsStats, type EcsResourceStats } from '../api/monitoring'
import { listOpenClawInstances } from '../api/openclaw'
import { listSouls } from '../api/souls'
import type { EcsListResponse, OpenClawInstanceListResponse, SoulListResponse } from '../types'
import { useResponsive } from '../composables/useResponsive'
import { useAuthStore } from '../stores/auth'
import { formatRelative } from '../utils/format'
import { isAdmin } from '../utils/permission'

type TagType = 'default' | 'success' | 'warning' | 'info' | 'error'
type DeployStatusMeta = { label: string; type: TagType; color: string }

const HEALTHY_ECS_STATUSES = new Set(['running', 'online', 'active', 'available', 'ok'])
const BRIDGE_REQUIRED_STATUSES = new Set(['online', 'deployed', 'connecting'])
const defaultDeployStatusMeta: DeployStatusMeta = {
  label: '未知',
  type: 'default',
  color: '#94a3b8',
}

const deployStatusMeta: Record<string, DeployStatusMeta> = {
  online: { label: '在线', type: 'success', color: '#16a34a' },
  deployed: { label: '已部署', type: 'info', color: '#0284c7' },
  connecting: { label: '连接中', type: 'warning', color: '#f59e0b' },
  configuring: { label: '配置中', type: 'warning', color: '#f59e0b' },
  deploying: { label: '部署中', type: 'warning', color: '#f97316' },
  failed: { label: '失败', type: 'error', color: '#dc2626' },
  stopped: { label: '已停止', type: 'default', color: '#64748b' },
  needs_redeploy: { label: '待重部署', type: 'warning', color: '#ca8a04' },
  pending: { label: '未部署', type: 'default', color: '#94a3b8' },
  unknown: defaultDeployStatusMeta,
}

const activityTypeMap: Record<string, { label: string; type: TagType }> = {
  deploy: { label: '部署', type: 'success' },
  sync: { label: '同步', type: 'info' },
  chat: { label: '聊天', type: 'default' },
  create: { label: '创建', type: 'warning' },
}

const router = useRouter()
const { gridCols } = useResponsive()
const auth = useAuthStore()

const breadcrumbItems = [{ label: '总览' }]
const adminUser = computed(() => isAdmin(auth.user))

const souls = ref<SoulListResponse[]>([])
const allInstances = ref<OpenClawInstanceListResponse[]>([])
const ecsList = ref<EcsListResponse[]>([])
const stats = ref<DashboardStats | null>(null)
const focusEcsStats = ref<Record<string, EcsResourceStats | null>>({})
const loading = ref(true)
const focusEcsLoading = ref(false)

function normalizeStatus(value: string | null | undefined): string {
  return (value ?? 'unknown').trim().toLowerCase() || 'unknown'
}

function isHealthyEcsStatus(value: string | null | undefined): boolean {
  return HEALTHY_ECS_STATUSES.has(normalizeStatus(value))
}

function getDeployStatusMeta(status: string | null | undefined): DeployStatusMeta {
  const normalized = normalizeStatus(status)
  return deployStatusMeta[normalized] ?? defaultDeployStatusMeta
}

function getDeployStatusLabel(status: string | null | undefined) {
  return getDeployStatusMeta(status).label
}

function getDeployStatusType(status: string | null | undefined): TagType {
  return getDeployStatusMeta(status).type
}

function getDeployStatusColor(status: string | null | undefined) {
  return getDeployStatusMeta(status).color
}

function getEcsStatusType(status: string | null | undefined): TagType {
  const normalized = normalizeStatus(status)
  if (isHealthyEcsStatus(normalized)) return 'success'
  if (normalized === 'unknown') return 'warning'
  return 'error'
}

function getEcsStatusLabel(status: string | null | undefined): string {
  const normalized = normalizeStatus(status)
  if (normalized === 'running') return '运行中'
  if (normalized === 'online') return '在线'
  if (normalized === 'active') return '活跃'
  if (normalized === 'available') return '可用'
  if (normalized === 'ok') return '正常'
  if (normalized === 'unknown') return '未知'
  return normalized
}

function buildBreakdown(statuses: Array<string | null | undefined>): DashboardBreakdownItem[] {
  const counter = new Map<string, number>()
  statuses.forEach((status) => {
    const key = normalizeStatus(status)
    counter.set(key, (counter.get(key) ?? 0) + 1)
  })
  return Array.from(counter.entries())
    .map(([status, count]) => ({ status, count }))
    .sort((a, b) => b.count - a.count || a.status.localeCompare(b.status))
}

function buildModelBreakdown(instances: OpenClawInstanceListResponse[]): DashboardModelBreakdownItem[] {
  const counter = new Map<string, number>()
  instances.forEach((instance) => {
    const key = instance.model_name ?? instance.model_provider
    if (!key) return
    counter.set(key, (counter.get(key) ?? 0) + 1)
  })
  return Array.from(counter.entries())
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name))
    .slice(0, 6)
}

function getAttentionReason(instance: OpenClawInstanceListResponse): string | null {
  const status = normalizeStatus(instance.deploy_status)
  if (status === 'failed') return '最近部署失败'
  if (!instance.bridge_connected && BRIDGE_REQUIRED_STATUSES.has(status)) return 'Bridge 离线'
  if (status === 'needs_redeploy') return '配置变更待重部署'
  if (status === 'stopped') return '实例已停止'
  return null
}

function getAttentionPriority(instance: Pick<OpenClawInstanceListResponse, 'deploy_status' | 'bridge_connected'>): number {
  const status = normalizeStatus(instance.deploy_status)
  if (status === 'failed') return 0
  if (!instance.bridge_connected && BRIDGE_REQUIRED_STATUSES.has(status)) return 1
  if (status === 'needs_redeploy') return 2
  if (status === 'stopped') return 3
  return 9
}

function buildAttentionInstances(instances: OpenClawInstanceListResponse[]): DashboardAttentionInstance[] {
  return instances
    .map((instance) => {
      const reason = getAttentionReason(instance)
      if (!reason) return null
      return {
        id: instance.id,
        name: instance.name,
        reason,
        deploy_status: normalizeStatus(instance.deploy_status),
        bridge_connected: instance.bridge_connected,
        model_name: instance.model_name,
        updated_at: instance.updated_at,
      }
    })
    .filter((item): item is DashboardAttentionInstance => item !== null)
    .sort((a, b) => {
      const severityDiff = getAttentionPriority(a) - getAttentionPriority(b)
      if (severityDiff !== 0) return severityDiff
      return Date.parse(b.updated_at) - Date.parse(a.updated_at)
    })
    .slice(0, 6)
}

function buildEcsOverview(
  items: EcsListResponse[],
  instances: OpenClawInstanceListResponse[],
): DashboardEcsOverviewItem[] {
  const instanceCountMap = new Map<string, number>()
  instances.forEach((instance) => {
    if (!instance.ecs_id) return
    instanceCountMap.set(instance.ecs_id, (instanceCountMap.get(instance.ecs_id) ?? 0) + 1)
  })

  return items
    .map((item) => ({
      id: item.id,
      name: item.name,
      status: normalizeStatus(item.status),
      provider: item.provider,
      region: item.region,
      instance_count: instanceCountMap.get(item.id) ?? 0,
      updated_at: item.updated_at,
    }))
    .sort((a, b) => {
      const abnormalDiff = Number(isHealthyEcsStatus(a.status)) - Number(isHealthyEcsStatus(b.status))
      if (abnormalDiff !== 0) return abnormalDiff
      if (a.instance_count !== b.instance_count) return b.instance_count - a.instance_count
      return Date.parse(b.updated_at) - Date.parse(a.updated_at)
    })
    .slice(0, 5)
}

function calcShare(count: number, total: number) {
  if (!total) return 0
  return Math.min(100, Math.round((count / total) * 100))
}

function clampPercent(value: number | null | undefined) {
  if (value == null || Number.isNaN(value)) return 0
  return Math.max(0, Math.min(100, value))
}

function formatPercent(value: number | null | undefined, digits = 0) {
  if (value == null || Number.isNaN(value)) return '—'
  return `${value.toFixed(digits)}%`
}

function formatLoad(value: number | null | undefined) {
  if (value == null || Number.isNaN(value)) return '—'
  return value.toFixed(2)
}

function formatStorage(used: number | null | undefined, total: number | null | undefined, unit: 'MB' | 'GB') {
  if (used == null || total == null || Number.isNaN(used) || Number.isNaN(total)) return '—'
  const digits = unit === 'GB' ? 1 : 0
  return `${used.toFixed(digits)} / ${total.toFixed(digits)} ${unit}`
}

function formatUptime(seconds: number | null | undefined) {
  if (seconds == null || Number.isNaN(seconds)) return '—'
  const days = Math.floor(seconds / 86400)
  const hours = Math.floor((seconds % 86400) / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  if (days > 0) return `${days} 天 ${hours} 小时`
  if (hours > 0) return `${hours} 小时 ${minutes} 分`
  return `${minutes} 分钟`
}

const onlineInstances = computed(() => allInstances.value.filter((instance) => instance.bridge_connected))
const instanceTotal = computed(() => stats.value?.instances_count ?? allInstances.value.length)
const onlineCount = computed(() => stats.value?.instances_online ?? onlineInstances.value.length)
const hasNoInstances = computed(() => allInstances.value.length === 0)
const hasNoOnline = computed(() => onlineInstances.value.length === 0 && allInstances.value.length > 0)

const fallbackDeployStatusBreakdown = computed(() => buildBreakdown(allInstances.value.map((item) => item.deploy_status)))
const fallbackEcsStatusBreakdown = computed(() => buildBreakdown(ecsList.value.map((item) => item.status)))
const fallbackModelBreakdown = computed(() => buildModelBreakdown(allInstances.value))
const fallbackAttentionInstances = computed(() => buildAttentionInstances(allInstances.value))
const fallbackEcsOverview = computed(() => buildEcsOverview(ecsList.value, allInstances.value))

const statusSummary = computed<DashboardStatusSummary>(() => {
  if (stats.value?.status_summary) return stats.value.status_summary
  const failedInstances = allInstances.value.filter((item) => normalizeStatus(item.deploy_status) === 'failed').length
  const redeployRequired = allInstances.value.filter((item) => normalizeStatus(item.deploy_status) === 'needs_redeploy').length
  const stoppedInstances = allInstances.value.filter((item) => normalizeStatus(item.deploy_status) === 'stopped').length
  const deployingInstances = allInstances.value.filter((item) => ['configuring', 'deploying', 'connecting'].includes(normalizeStatus(item.deploy_status))).length
  const offlineInstances = allInstances.value.filter((item) => !item.bridge_connected && BRIDGE_REQUIRED_STATUSES.has(normalizeStatus(item.deploy_status))).length
  const ecsAbnormal = ecsList.value.filter((item) => !isHealthyEcsStatus(item.status)).length
  return {
    online_rate: instanceTotal.value ? Number(((onlineCount.value / instanceTotal.value) * 100).toFixed(1)) : 0,
    healthy_instances: onlineCount.value,
    attention_instances: fallbackAttentionInstances.value.length,
    failed_instances: failedInstances,
    offline_instances: offlineInstances,
    redeploy_required: redeployRequired,
    stopped_instances: stoppedInstances,
    deploying_instances: deployingInstances,
    active_models: fallbackModelBreakdown.value.length,
    ecs_abnormal: ecsAbnormal,
    ecs_running: ecsList.value.length - ecsAbnormal,
  }
})

const deployStatusBreakdown = computed(() => stats.value?.deploy_status_breakdown ?? fallbackDeployStatusBreakdown.value)
const ecsStatusBreakdown = computed(() => stats.value?.ecs_status_breakdown ?? fallbackEcsStatusBreakdown.value)
const modelBreakdown = computed(() => stats.value?.model_breakdown ?? fallbackModelBreakdown.value)
const attentionInstances = computed(() => stats.value?.attention_instances ?? fallbackAttentionInstances.value)
const ecsOverview = computed(() => stats.value?.ecs_overview ?? fallbackEcsOverview.value)
const recentActivitySummary = computed<DashboardRecentActivitySummary>(() => {
  return stats.value?.recent_activity_summary ?? {
    deploy_count_24h: 0,
    sync_count_24h: 0,
    chat_count_24h: 0,
  }
})

const overviewCols = computed(() => (gridCols.value >= 3 ? 2 : 1))
const focusEcsCols = computed(() => Math.min(3, gridCols.value))
const focusEcsCards = computed(() =>
  ecsOverview.value.slice(0, 3).map((item) => ({
    ...item,
    live: focusEcsStats.value[item.id] ?? null,
  })),
)

const quickActions = computed(() => {
  const base = [
    { label: '实例列表', icon: '🤖', path: '/openclaw', type: 'primary' },
    { label: '部署新实例', icon: '🚀', path: '/openclaw/create', type: 'info' },
    { label: '开始聊天', icon: '💬', path: '/chat', type: 'success' },
  ]
  return adminUser.value
    ? [...base, { label: 'ECS 资源池', icon: '☁️', path: '/ecs', type: 'default' }]
    : [...base, { label: '创建灵魂', icon: '🌀', path: '/souls/create', type: 'warning' }]
})

const heroSummary = computed(() => {
  if (hasNoInstances.value) {
    return adminUser.value
      ? '当前还没有实例。建议先补齐 ECS、灵魂和 OpenClaw 部署链路，再回到这里看运行态势。'
      : '当前还没有实例。建议先创建灵魂并部署一个 OpenClaw 实例，让首页进入可观测状态。'
  }
  if (statusSummary.value.attention_instances > 0) {
    return `当前有 ${statusSummary.value.attention_instances} 个实例需要处理，其中失败 ${statusSummary.value.failed_instances} 个、Bridge 离线 ${statusSummary.value.offline_instances} 个。`
  }
  return `当前实例在线率 ${statusSummary.value.online_rate.toFixed(0)}%，近 24 小时有 ${recentActivitySummary.value.chat_count_24h} 条用户消息进入系统。`
})

async function loadFocusEcsStats() {
  if (!adminUser.value) return
  const targets = ecsOverview.value.slice(0, 3)
  if (targets.length === 0) {
    focusEcsStats.value = {}
    return
  }

  focusEcsLoading.value = true
  try {
    const entries = await Promise.all(
      targets.map(async (item) => {
        try {
          return [item.id, await getEcsStats(item.id)] as const
        } catch {
          return [item.id, null] as const
        }
      }),
    )
    focusEcsStats.value = Object.fromEntries(entries)
  } finally {
    focusEcsLoading.value = false
  }
}

onMounted(async () => {
  try {
    const [soulList, instanceList, ecsItems, dashboardStats] = await Promise.all([
      listSouls({ limit: 100 }),
      listOpenClawInstances({ limit: 100 }),
      adminUser.value ? listEcs().catch(() => []) : Promise.resolve([]),
      fetchDashboardStats().catch(() => null),
    ])

    souls.value = soulList.items.slice(0, 5)
    allInstances.value = instanceList.items
    ecsList.value = ecsItems
    stats.value = dashboardStats
  } catch {
    souls.value = []
    allInstances.value = []
    ecsList.value = []
    stats.value = null
  } finally {
    loading.value = false
  }

  void loadFocusEcsStats()
})
</script>

<template>
  <div class="space-y-6">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <NCard class="dashboard-hero" :bordered="false">
        <div class="flex flex-col gap-5 xl:flex-row xl:items-start xl:justify-between">
          <div class="max-w-3xl space-y-4">
            <div class="dashboard-eyebrow">运营预览</div>
            <div class="space-y-2">
              <h1 class="text-2xl font-semibold tracking-tight text-slate-900">
                首屏先看可用性、风险和宿主机负载
              </h1>
              <p class="text-sm leading-6 text-slate-600">
                {{ heroSummary }}
              </p>
            </div>
            <NSpace wrap>
              <div class="hero-chip">
                <span class="hero-chip__label">24h 部署</span>
                <strong class="hero-chip__value">{{ recentActivitySummary.deploy_count_24h }}</strong>
              </div>
              <div class="hero-chip">
                <span class="hero-chip__label">24h 同步</span>
                <strong class="hero-chip__value">{{ recentActivitySummary.sync_count_24h }}</strong>
              </div>
              <div class="hero-chip">
                <span class="hero-chip__label">24h 聊天</span>
                <strong class="hero-chip__value">{{ recentActivitySummary.chat_count_24h }}</strong>
              </div>
              <div class="hero-chip">
                <span class="hero-chip__label">{{ adminUser ? 'ECS 异常' : '待处理实例' }}</span>
                <strong class="hero-chip__value">
                  {{ adminUser ? statusSummary.ecs_abnormal : statusSummary.attention_instances }}
                </strong>
              </div>
            </NSpace>
          </div>

          <NSpace wrap>
            <NButton
              v-for="action in quickActions"
              :key="action.path"
              :type="action.type as any"
              @click="router.push(action.path)"
            >
              <template #icon>
                <span>{{ action.icon }}</span>
              </template>
              {{ action.label }}
            </NButton>
          </NSpace>
        </div>

        <NGrid class="mt-6" :cols="gridCols" :x-gap="16" :y-gap="16">
          <NGi>
            <div class="metric-card cursor-pointer" @click="router.push('/openclaw')">
              <div class="flex items-start justify-between gap-3">
                <div>
                  <div class="metric-card__label">实例可用率</div>
                  <div class="mt-2 flex items-end gap-2">
                    <span class="metric-card__value">{{ statusSummary.online_rate.toFixed(0) }}%</span>
                    <span class="metric-card__sub">{{ onlineCount }}/{{ instanceTotal }}</span>
                  </div>
                </div>
                <NTag type="success" size="small">可聊天</NTag>
              </div>
              <NProgress
                class="mt-4"
                type="line"
                :percentage="clampPercent(statusSummary.online_rate)"
                :show-indicator="false"
                color="#16a34a"
                rail-color="rgba(148, 163, 184, 0.16)"
              />
              <p class="metric-card__hint">在线实例优先作为首屏主指标。</p>
            </div>
          </NGi>

          <NGi>
            <div class="metric-card cursor-pointer" @click="router.push('/openclaw')">
              <div class="flex items-start justify-between gap-3">
                <div>
                  <div class="metric-card__label">待处理实例</div>
                  <div class="mt-2 flex items-end gap-2">
                    <span class="metric-card__value">{{ statusSummary.attention_instances }}</span>
                    <span class="metric-card__sub">个</span>
                  </div>
                </div>
                <NTag :type="statusSummary.attention_instances ? 'error' : 'success'" size="small">
                  {{ statusSummary.attention_instances ? '需介入' : '稳定' }}
                </NTag>
              </div>
              <p class="metric-card__hint">
                失败 {{ statusSummary.failed_instances }} · Bridge 离线 {{ statusSummary.offline_instances }} · 待重部署 {{ statusSummary.redeploy_required }}
              </p>
            </div>
          </NGi>

          <NGi>
            <div class="metric-card cursor-pointer" @click="router.push('/openclaw')">
              <div class="flex items-start justify-between gap-3">
                <div>
                  <div class="metric-card__label">部署流转</div>
                  <div class="mt-2 flex items-end gap-2">
                    <span class="metric-card__value">{{ statusSummary.deploying_instances }}</span>
                    <span class="metric-card__sub">个变更中</span>
                  </div>
                </div>
                <NTag :type="statusSummary.deploying_instances ? 'warning' : 'default'" size="small">
                  近 24h {{ recentActivitySummary.deploy_count_24h }} 次部署
                </NTag>
              </div>
              <p class="metric-card__hint">
                停止 {{ statusSummary.stopped_instances }} · 活跃模型 {{ statusSummary.active_models }}
              </p>
            </div>
          </NGi>

          <NGi>
            <div
              class="metric-card cursor-pointer"
              @click="router.push(adminUser ? '/ecs' : '/chat')"
            >
              <div class="flex items-start justify-between gap-3">
                <div>
                  <div class="metric-card__label">{{ adminUser ? '宿主机健康' : '聊天入口' }}</div>
                  <div class="mt-2 flex items-end gap-2">
                    <span class="metric-card__value">
                      {{ adminUser ? stats?.ecs_count ?? ecsList.length : recentActivitySummary.chat_count_24h }}
                    </span>
                    <span class="metric-card__sub">{{ adminUser ? '台 ECS' : '条消息 / 24h' }}</span>
                  </div>
                </div>
                <NTag :type="adminUser && statusSummary.ecs_abnormal ? 'warning' : 'info'" size="small">
                  {{ adminUser ? `异常 ${statusSummary.ecs_abnormal}` : '进入聊天' }}
                </NTag>
              </div>
              <p class="metric-card__hint">
                {{ adminUser ? `健康 ${statusSummary.ecs_running} 台，可直接下钻到宿主机快照。` : '直接进入实例聊天与会话列表。' }}
              </p>
            </div>
          </NGi>
        </NGrid>
      </NCard>

      <NCard v-if="!loading && hasNoInstances" class="mt-6" title="🚀 快速开始">
        <div class="space-y-3 text-sm text-slate-600">
          <p>首屏已经切换为运维视角；要看到有效数据，先补齐第一条实例链路：</p>
          <div v-if="adminUser" class="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div class="flex items-center justify-between gap-3">
              <div>
                <div class="font-medium text-slate-800">1. 注册 ECS</div>
                <div class="mt-1 text-slate-500">把真实可部署的宿主机接入资源池。</div>
              </div>
              <NButton size="small" @click="router.push('/ecs/create')">添加 ECS</NButton>
            </div>
          </div>
          <div class="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div class="flex items-center justify-between gap-3">
              <div>
                <div class="font-medium text-slate-800">{{ adminUser ? '2' : '1' }}. 创建灵魂</div>
                <div class="mt-1 text-slate-500">准备实例人格、工具和同步内容。</div>
              </div>
              <NButton size="small" @click="router.push('/souls/create')">创建灵魂</NButton>
            </div>
          </div>
          <div class="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <div class="flex items-center justify-between gap-3">
              <div>
                <div class="font-medium text-slate-800">{{ adminUser ? '3' : '2' }}. 创建 OpenClaw 实例</div>
                <div class="mt-1 text-slate-500">实例部署完成后，这里会自动出现风险、负载和活动数据。</div>
              </div>
              <NButton size="small" type="primary" @click="router.push('/openclaw/create')">创建实例</NButton>
            </div>
          </div>
        </div>
      </NCard>

      <div
        v-if="!loading && hasNoOnline"
        class="mt-6 rounded-xl border border-yellow-200 bg-yellow-50 p-4 text-sm text-yellow-800"
      >
        当前没有可聊天实例。进入
        <button class="font-medium underline" @click="router.push('/openclaw')">
          OpenClaw 实例列表
        </button>
        优先处理 Bridge 离线、失败部署或待重部署实例。
      </div>

      <!-- 第一行：实例状态（待处理 + 在线） -->
      <NGrid class="mt-6" :cols="overviewCols" :x-gap="16" :y-gap="16">
        <NGi>
          <NCard title="待处理实例" size="small">
            <template #header-extra>
              <NTag :type="attentionInstances.length ? 'error' : 'success'" size="small">
                {{ attentionInstances.length ? `${attentionInstances.length} 个待处理` : '运行平稳' }}
              </NTag>
            </template>

            <div class="min-h-[160px]">
              <NEmpty
                v-if="attentionInstances.length === 0"
                description="当前没有需要优先处理的实例"
                class="py-8"
              />

              <ul v-else class="space-y-3">
                <li
                  v-for="item in attentionInstances"
                  :key="item.id"
                  class="rounded-xl border border-slate-200 bg-slate-50/70 p-4"
                >
                  <div class="flex items-start justify-between gap-3">
                    <div class="min-w-0">
                      <div class="flex flex-wrap items-center gap-2">
                        <span class="font-medium text-slate-900">{{ item.name }}</span>
                        <NTag :type="getDeployStatusType(item.deploy_status)" size="small">
                          {{ getDeployStatusLabel(item.deploy_status) }}
                        </NTag>
                        <NTag :type="item.bridge_connected ? 'success' : 'error'" size="small">
                          {{ item.bridge_connected ? 'Bridge 在线' : 'Bridge 离线' }}
                        </NTag>
                      </div>
                      <p class="mt-2 text-sm text-slate-600">
                        {{ item.reason }}
                        <span v-if="item.model_name"> · {{ item.model_name }}</span>
                      </p>
                      <p class="mt-1 text-xs text-slate-400">
                        最近变更 {{ formatRelative(item.updated_at) }}
                      </p>
                    </div>
                    <NButton size="small" quaternary @click="router.push(`/openclaw/${item.id}`)">
                      查看
                    </NButton>
                  </div>
                </li>
              </ul>
            </div>
          </NCard>
        </NGi>

        <NGi>
          <NCard title="在线实例" size="small">
            <template #header-extra>
              <NTag v-if="onlineInstances.length > 0" type="success" size="small">
                {{ onlineInstances.length }} 个在线
              </NTag>
            </template>

            <div class="min-h-[160px]">
              <NEmpty
                v-if="!loading && onlineInstances.length === 0"
                description="暂无在线实例"
                class="py-8"
              />
              <div v-else-if="loading" class="flex min-h-[120px] items-center justify-center">
                <NSpin size="small" />
              </div>
              <ul v-else class="space-y-2">
                <li
                  v-for="inst in onlineInstances.slice(0, 5)"
                  :key="inst.id"
                  class="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3"
                >
                  <div class="flex min-w-0 items-center gap-2">
                    <NTag type="success" size="small">在线</NTag>
                    <span class="truncate font-medium text-slate-900">{{ inst.name }}</span>
                    <span v-if="inst.model_name" class="truncate text-sm text-slate-400">{{ inst.model_name }}</span>
                  </div>
                  <NButton size="small" @click="router.push(`/chat/${inst.id}`)">聊天</NButton>
                </li>
              </ul>
            </div>
          </NCard>
        </NGi>
      </NGrid>

      <!-- 第二行：分布统计 -->
      <NGrid class="mt-4" :cols="overviewCols" :x-gap="16" :y-gap="16">
        <NGi>
          <NCard title="部署与模型分布" size="small">
            <div class="space-y-5">
              <div class="space-y-3">
                <div class="section-label">部署状态</div>
                <div v-if="deployStatusBreakdown.length === 0" class="text-sm text-slate-400">
                  暂无实例数据
                </div>
                <div v-for="item in deployStatusBreakdown.slice(0, 6)" :key="item.status" class="space-y-2">
                  <div class="flex items-center justify-between text-sm">
                    <div class="flex items-center gap-2 text-slate-700">
                      <span
                        class="h-2.5 w-2.5 rounded-full"
                        :style="{ backgroundColor: getDeployStatusColor(item.status) }"
                      />
                      <span>{{ getDeployStatusLabel(item.status) }}</span>
                    </div>
                    <span class="text-slate-500">{{ item.count }}</span>
                  </div>
                  <div class="h-2 rounded-full bg-slate-100">
                    <div
                      class="h-2 rounded-full transition-all"
                      :style="{
                        width: `${calcShare(item.count, instanceTotal)}%`,
                        backgroundColor: getDeployStatusColor(item.status),
                      }"
                    />
                  </div>
                </div>
              </div>

              <div class="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                <div class="section-label">模型覆盖</div>
                <div v-if="modelBreakdown.length === 0" class="mt-2 text-sm text-slate-400">
                  暂无已配置模型
                </div>
                <ul v-else class="mt-3 space-y-2">
                  <li
                    v-for="item in modelBreakdown"
                    :key="item.name"
                    class="flex items-center justify-between gap-3 text-sm"
                  >
                    <span class="truncate text-slate-700">{{ item.name }}</span>
                    <span class="shrink-0 text-slate-500">{{ item.count }} 个实例</span>
                  </li>
                </ul>
              </div>
            </div>
          </NCard>
        </NGi>

        <NGi>
          <NCard title="24 小时运行活动" size="small">
            <div class="grid grid-cols-3 gap-3">
              <div class="activity-box">
                <div class="activity-box__label">部署</div>
                <div class="activity-box__value">{{ recentActivitySummary.deploy_count_24h }}</div>
                <div class="activity-box__hint">变更动作</div>
              </div>
              <div class="activity-box">
                <div class="activity-box__label">同步</div>
                <div class="activity-box__value">{{ recentActivitySummary.sync_count_24h }}</div>
                <div class="activity-box__hint">配置推送</div>
              </div>
              <div class="activity-box">
                <div class="activity-box__label">聊天</div>
                <div class="activity-box__value">{{ recentActivitySummary.chat_count_24h }}</div>
                <div class="activity-box__hint">用户消息</div>
              </div>
            </div>

            <div v-if="adminUser && ecsStatusBreakdown.length > 0" class="mt-5 border-t border-slate-200 pt-4">
              <div class="section-label">ECS 状态分布</div>
              <div class="mt-3 flex flex-wrap gap-2">
                <NTag
                  v-for="item in ecsStatusBreakdown"
                  :key="item.status"
                  :type="getEcsStatusType(item.status)"
                  size="small"
                >
                  {{ getEcsStatusLabel(item.status) }} {{ item.count }}
                </NTag>
              </div>
            </div>
          </NCard>
        </NGi>
      </NGrid>

      <NCard
        v-if="adminUser && focusEcsCards.length > 0"
        class="mt-6"
        title="重点宿主机实时快照"
        size="small"
      >
        <template #header-extra>
          <NButton size="small" quaternary :loading="focusEcsLoading" @click="loadFocusEcsStats">
            刷新
          </NButton>
        </template>

        <NGrid :cols="focusEcsCols" :x-gap="16" :y-gap="16">
          <NGi v-for="item in focusEcsCards" :key="item.id">
            <div class="host-card">
              <div class="flex items-start justify-between gap-3">
                <div class="min-w-0">
                  <div class="flex flex-wrap items-center gap-2">
                    <span class="font-medium text-slate-900">{{ item.name }}</span>
                    <NTag :type="getEcsStatusType(item.status)" size="small">
                      {{ getEcsStatusLabel(item.status) }}
                    </NTag>
                  </div>
                  <p class="mt-1 text-xs text-slate-500">
                    {{ item.provider }}
                    <span v-if="item.region"> · {{ item.region }}</span>
                    · 绑定 {{ item.instance_count }} 个实例
                  </p>
                </div>
                <NTag v-if="item.live" :type="item.live.from_cache ? 'default' : 'info'" size="small">
                  {{ item.live.from_cache ? '缓存' : '实时' }}
                </NTag>
              </div>

              <div v-if="focusEcsLoading && !item.live" class="py-8 text-center text-sm text-slate-400">
                正在采集宿主机数据...
              </div>
              <div
                v-else-if="item.live?.error"
                class="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800"
              >
                {{ item.live.error }}
              </div>
              <div v-else-if="item.live" class="mt-4 space-y-4">
                <div class="space-y-2">
                  <div class="flex items-center justify-between text-sm">
                    <span class="text-slate-600">CPU</span>
                    <span class="text-slate-900">{{ formatPercent(item.live.cpu_usage_percent, 1) }}</span>
                  </div>
                  <NProgress
                    type="line"
                    :percentage="clampPercent(item.live.cpu_usage_percent)"
                    :show-indicator="false"
                    color="#0f766e"
                    rail-color="rgba(148, 163, 184, 0.16)"
                  />
                </div>

                <div class="space-y-2">
                  <div class="flex items-center justify-between text-sm">
                    <span class="text-slate-600">内存</span>
                    <span class="text-slate-900">{{ formatPercent(item.live.memory_usage_percent, 1) }}</span>
                  </div>
                  <NProgress
                    type="line"
                    :percentage="clampPercent(item.live.memory_usage_percent)"
                    :show-indicator="false"
                    color="#2563eb"
                    rail-color="rgba(148, 163, 184, 0.16)"
                  />
                  <div class="text-xs text-slate-500">
                    {{ formatStorage(item.live.memory_used_mb, item.live.memory_total_mb, 'MB') }}
                  </div>
                </div>

                <div class="space-y-2">
                  <div class="flex items-center justify-between text-sm">
                    <span class="text-slate-600">磁盘</span>
                    <span class="text-slate-900">{{ formatPercent(item.live.disk_usage_percent, 1) }}</span>
                  </div>
                  <NProgress
                    type="line"
                    :percentage="clampPercent(item.live.disk_usage_percent)"
                    :show-indicator="false"
                    color="#7c3aed"
                    rail-color="rgba(148, 163, 184, 0.16)"
                  />
                  <div class="text-xs text-slate-500">
                    {{ formatStorage(item.live.disk_used_gb, item.live.disk_total_gb, 'GB') }}
                  </div>
                </div>

                <div class="grid grid-cols-2 gap-3">
                  <div class="host-stat-box">
                    <div class="host-stat-box__label">1m 负载</div>
                    <div class="host-stat-box__value">{{ formatLoad(item.live.load_avg_1m) }}</div>
                  </div>
                  <div class="host-stat-box">
                    <div class="host-stat-box__label">Docker</div>
                    <div class="host-stat-box__value">{{ item.live.docker_running ?? '—' }}</div>
                  </div>
                  <div class="host-stat-box">
                    <div class="host-stat-box__label">进程数</div>
                    <div class="host-stat-box__value">{{ item.live.process_count ?? '—' }}</div>
                  </div>
                  <div class="host-stat-box">
                    <div class="host-stat-box__label">运行时长</div>
                    <div class="host-stat-box__value">{{ formatUptime(item.live.uptime_seconds) }}</div>
                  </div>
                </div>
              </div>
              <div v-else class="mt-4 text-sm text-slate-400">暂未获取到宿主机快照</div>

              <div class="mt-4 flex items-center justify-between text-xs text-slate-400">
                <span>资源记录 {{ formatRelative(item.updated_at) }}</span>
                <span v-if="item.live?.collected_at">采集 {{ formatRelative(item.live.collected_at) }}</span>
              </div>
            </div>
          </NGi>
        </NGrid>
      </NCard>


      <NCard v-if="stats?.recent_activities?.length" class="mt-6" title="最近活动" size="small">
        <NTimeline>
          <NTimelineItem
            v-for="activity in stats.recent_activities.slice(0, 10)"
            :key="activity.id"
            :type="activityTypeMap[activity.type]?.type || 'default'"
          >
            <div class="flex items-center gap-2">
              <NTag :type="activityTypeMap[activity.type]?.type || 'default'" size="small">
                {{ activityTypeMap[activity.type]?.label || activity.type }}
              </NTag>
              <span class="font-medium text-slate-900">{{ activity.title }}</span>
              <span class="text-xs text-slate-400">{{ formatRelative(activity.created_at) }}</span>
            </div>
            <div v-if="activity.description" class="mt-1 text-sm text-slate-500">
              {{ activity.description }}
            </div>
          </NTimelineItem>
        </NTimeline>
      </NCard>

      <NCard v-if="souls.length" class="mt-6" title="最近灵魂" size="small">
        <ul class="space-y-2">
          <li
            v-for="soul in souls"
            :key="soul.id"
            class="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3"
          >
            <button
              class="truncate text-left font-medium text-slate-900"
              @click="router.push(`/souls/${soul.id}`)"
            >
              {{ soul.name }}
            </button>
            <span class="text-sm text-slate-500">
              v{{ soul.version }} · {{ formatRelative(soul.updated_at) }}
            </span>
          </li>
        </ul>
        <template #footer>
          <NSpace>
            <NButton quaternary size="small" @click="router.push('/souls')">查看全部</NButton>
            <NButton type="primary" size="small" @click="router.push('/souls/create')">创建灵魂</NButton>
          </NSpace>
        </template>
      </NCard>
    </NSpin>
  </div>
</template>

<style scoped>
.dashboard-hero {
  background:
    radial-gradient(circle at top right, rgba(14, 165, 233, 0.14), transparent 28%),
    radial-gradient(circle at left bottom, rgba(34, 197, 94, 0.14), transparent 32%),
    linear-gradient(180deg, rgba(248, 250, 252, 0.96), rgba(255, 255, 255, 1));
  box-shadow: 0 10px 28px rgba(15, 23, 42, 0.06);
}

.dashboard-eyebrow {
  color: #0f766e;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

.hero-chip {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 9999px;
  background: rgba(255, 255, 255, 0.78);
  padding: 8px 14px;
}

.hero-chip__label {
  color: #64748b;
  font-size: 12px;
}

.hero-chip__value {
  color: #0f172a;
  font-size: 16px;
  font-weight: 700;
}

.metric-card {
  height: 100%;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.72);
  padding: 18px;
  transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
}

.metric-card:hover {
  border-color: rgba(14, 165, 233, 0.34);
  box-shadow: 0 10px 28px rgba(15, 23, 42, 0.08);
  transform: translateY(-1px);
}

.metric-card__label {
  color: #64748b;
  font-size: 12px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.metric-card__value {
  color: #0f172a;
  font-size: 32px;
  font-weight: 700;
  line-height: 1;
}

.metric-card__sub {
  color: #94a3b8;
  font-size: 13px;
}

.metric-card__hint {
  margin-top: 14px;
  color: #64748b;
  font-size: 13px;
  line-height: 1.5;
}

.section-label {
  color: #64748b;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.activity-box {
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 14px;
  background: rgba(248, 250, 252, 0.86);
  padding: 14px;
}

.activity-box__label {
  color: #64748b;
  font-size: 12px;
}

.activity-box__value {
  margin-top: 8px;
  color: #0f172a;
  font-size: 24px;
  font-weight: 700;
  line-height: 1;
}

.activity-box__hint {
  margin-top: 6px;
  color: #94a3b8;
  font-size: 12px;
}

.host-card {
  height: 100%;
  border: 1px solid rgba(148, 163, 184, 0.18);
  border-radius: 18px;
  background:
    linear-gradient(180deg, rgba(248, 250, 252, 0.94), rgba(255, 255, 255, 0.94));
  padding: 18px;
}

.host-stat-box {
  border-radius: 14px;
  background: rgba(248, 250, 252, 0.92);
  padding: 12px;
}

.host-stat-box__label {
  color: #64748b;
  font-size: 12px;
}

.host-stat-box__value {
  margin-top: 6px;
  color: #0f172a;
  font-size: 18px;
  font-weight: 700;
}
</style>
