<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { NGrid, NGi, NCard, NStatistic, NSpin, NButton, NTag, NSpace, NTimeline, NTimelineItem } from 'naive-ui'
import BreadcrumbNav from '../components/layout/BreadcrumbNav.vue'
import { listSouls } from '../api/souls'
import { listTemplates } from '../api/templates'
import { listShells } from '../api/shells'
import { listEcs } from '../api/ecs'
import { listOpenClawInstances } from '../api/openclaw'
import { fetchDashboardStats, type DashboardStats } from '../api/dashboard'
import type { SoulListResponse, OpenClawInstanceListResponse } from '../types'
import { formatRelative } from '../utils/format'
import { useResponsive } from '../composables/useResponsive'
import { useAuthStore } from '../stores/auth'
import { isAdmin } from '../utils/permission'

const router = useRouter()
const { gridCols } = useResponsive()
const auth = useAuthStore()

const souls = ref<SoulListResponse[]>([])
const soulCount = ref(0)
const templateCount = ref(0)
const shellCount = ref(0)
const ecsCount = ref(0)
const onlineInstances = ref<OpenClawInstanceListResponse[]>([])
const allInstances = ref<OpenClawInstanceListResponse[]>([])
const loading = ref(true)
const breadcrumbItems = [{ label: '总览' }]

// Dashboard stats
const stats = ref<DashboardStats | null>(null)
const statsLoading = ref(true)
const adminUser = computed(() => isAdmin(auth.user))

const hasNoInstances = computed(() => allInstances.value.length === 0)
const hasNoOnline = computed(() => onlineInstances.value.length === 0 && allInstances.value.length > 0)

// 快捷入口数据
const quickActions = [
  { label: '创建灵魂', icon: '🌀', path: '/souls/create', color: 'primary' },
  { label: '创建实例', icon: '🤖', path: '/openclaw/create', color: 'info' },
  { label: '查看技能', icon: '📦', path: '/skills', color: 'default' },
  { label: '开始聊天', icon: '💬', path: '/chat', color: 'success' },
]

onMounted(async () => {
  try {
    const [soulList, templateList, shellList, instanceList, dashboardStats] = await Promise.all([
      listSouls({ limit: 100 }),
      listTemplates({ limit: 1 }).then((list) => list),
      listShells(),
      listOpenClawInstances(),
      fetchDashboardStats().catch(() => null),
    ])
    const ecsList = adminUser.value ? await listEcs().catch(() => []) : []
    souls.value = soulList.slice(0, 5)
    soulCount.value = soulList.length
    templateCount.value = templateList.length
    shellCount.value = shellList.length
    ecsCount.value = ecsList.length
    allInstances.value = instanceList
    onlineInstances.value = instanceList.filter((i) => i.bridge_connected)
    stats.value = dashboardStats
  } catch {
    soulCount.value = 0
    templateCount.value = 0
    shellCount.value = 0
    ecsCount.value = 0
  } finally {
    loading.value = false
    statsLoading.value = false
  }
})

// 活动类型映射
const activityTypeMap: Record<string, { label: string; type: 'default' | 'success' | 'warning' | 'info' | 'error' }> = {
  deploy: { label: '部署', type: 'success' },
  sync: { label: '同步', type: 'info' },
  chat: { label: '聊天', type: 'default' },
  create: { label: '创建', type: 'warning' },
}
</script>

<template>
  <div class="space-y-6">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <!-- 统计卡片 - 响应式网格 -->
      <NGrid :cols="gridCols" :x-gap="16" :y-gap="16">
        <NGi>
          <NCard 
            class="cursor-pointer transition-shadow hover:shadow-md" 
            @click="router.push('/souls')"
          >
            <NStatistic label="灵魂总数" :value="stats?.souls_count ?? soulCount">
              <template #prefix>
                <span class="mr-1">🌀</span>
              </template>
            </NStatistic>
          </NCard>
        </NGi>
        <NGi>
          <NCard 
            class="cursor-pointer transition-shadow hover:shadow-md" 
            @click="router.push('/openclaw')"
          >
            <NStatistic label="实例总数" :value="stats?.instances_count ?? allInstances.length">
              <template #prefix>
                <span class="mr-1">🤖</span>
              </template>
              <template #suffix>
                <span class="text-xs text-gray-500 ml-1.5">在线 {{ stats?.instances_online ?? onlineInstances.length }}</span>
              </template>
            </NStatistic>
          </NCard>
        </NGi>
        <NGi>
          <NCard 
            class="cursor-pointer transition-shadow hover:shadow-md" 
            @click="adminUser ? router.push('/ecs') : null"
          >
            <NStatistic :label="adminUser ? 'ECS 数量' : '我的 ECS'" :value="stats?.ecs_count ?? ecsCount">
              <template #prefix>
                <span class="mr-1">☁️</span>
              </template>
            </NStatistic>
          </NCard>
        </NGi>
        <NGi>
          <NCard
            class="cursor-pointer transition-shadow hover:shadow-md"
            @click="router.push('/chat')"
          >
            <NStatistic label="开始聊天">
              <template #default>
                <span class="text-lg">💬</span>
              </template>
            </NStatistic>
          </NCard>
        </NGi>
      </NGrid>

      <!-- 快捷入口 -->
      <NCard v-if="!loading" class="mt-6" title="⚡ 快捷入口">
        <NSpace wrap>
          <NButton 
            v-for="action in quickActions" 
            :key="action.path"
            :type="action.color as any"
            @click="router.push(action.path)"
          >
            <template #icon>
              <span>{{ action.icon }}</span>
            </template>
            {{ action.label }}
          </NButton>
        </NSpace>
      </NCard>

      <!-- 最近活动 -->
      <NCard v-if="stats?.recent_activities?.length" class="mt-6" title="📋 最近活动">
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
              <span class="font-medium">{{ activity.title }}</span>
              <span class="text-xs text-gray-400">{{ formatRelative(activity.created_at) }}</span>
            </div>
            <div v-if="activity.description" class="mt-1 text-sm text-gray-500">
              {{ activity.description }}
            </div>
          </NTimelineItem>
        </NTimeline>
      </NCard>

      <!-- Quick start guide -->
      <NCard v-if="!loading && hasNoInstances" class="mt-6" title="🚀 快速开始">
        <div class="space-y-3 text-sm text-gray-600">
          <p>按以下步骤创建你的第一个 AI 实例：</p>
          <div v-if="adminUser" class="flex items-start gap-3 rounded-lg bg-gray-50 p-3">
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-500 text-xs text-white">1</span>
            <div>
              <span class="font-medium text-gray-800">注册 ECS</span>
              <span class="text-gray-500"> — 添加一台用于部署的服务器</span>
              <div class="mt-1">
                <NButton size="tiny" @click="router.push('/ecs/create')">添加 ECS</NButton>
              </div>
            </div>
          </div>
          <div class="flex items-start gap-3 rounded-lg bg-gray-50 p-3">
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-500 text-xs text-white">2</span>
            <div>
              <span class="font-medium text-gray-800">创建灵魂</span>
              <span class="text-gray-500"> — 定义 AI 的人格和能力</span>
              <div class="mt-1">
                <NButton size="tiny" @click="router.push('/souls/create')">创建灵魂</NButton>
              </div>
            </div>
          </div>
          <div class="flex items-start gap-3 rounded-lg bg-gray-50 p-3">
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-500 text-xs text-white">{{ adminUser ? '3' : '2' }}</span>
            <div>
              <span class="font-medium text-gray-800">创建 OpenClaw 实例</span>
              <span class="text-gray-500"> — 选择 ECS、灵魂和 AI 模型</span>
              <div class="mt-1">
                <NButton size="tiny" type="primary" @click="router.push('/openclaw/create')">创建实例</NButton>
              </div>
            </div>
          </div>
        </div>
      </NCard>

      <!-- Online instances quick access -->
      <NCard v-if="!loading && onlineInstances.length > 0" class="mt-6" title="🟢 在线实例">
        <ul class="space-y-2">
          <li
            v-for="inst in onlineInstances.slice(0, 5)"
            :key="inst.id"
            class="flex items-center justify-between rounded px-3 py-2 hover:bg-gray-50"
          >
            <div class="flex items-center gap-2">
              <NTag type="success" size="small">在线</NTag>
              <span class="font-medium text-gray-800">{{ inst.name }}</span>
              <span class="text-sm text-gray-400">{{ inst.model_name }}</span>
            </div>
            <NButton size="small" @click="router.push(`/chat/${inst.id}`)">聊天</NButton>
          </li>
        </ul>
        <template #footer>
          <NButton quaternary size="small" @click="router.push('/chat')">查看全部</NButton>
        </template>
      </NCard>

      <!-- No online instances warning -->
      <div
        v-if="!loading && hasNoOnline"
        class="mt-6 rounded-lg border border-yellow-200 bg-yellow-50 p-4 text-sm text-yellow-800"
      >
        当前没有在线实例。前往
        <router-link to="/openclaw" class="font-medium underline">OpenClaw 实例列表</router-link>
        部署一个实例后即可开始聊天。
      </div>

      <NCard v-if="souls.length" class="mt-6" title="🌀 最近灵魂">
        <ul class="space-y-2">
          <li
            v-for="s in souls"
            :key="s.id"
            class="flex items-center justify-between rounded px-3 py-2 hover:bg-gray-50"
          >
            <router-link :to="`/souls/${s.id}`" class="font-medium text-gray-800">
              {{ s.name }}
            </router-link>
            <span class="text-sm text-gray-500">v{{ s.version }} · {{ formatRelative(s.updated_at) }}</span>
          </li>
        </ul>
        <template #footer>
          <router-link to="/souls">
            <NButton quaternary size="small">查看全部</NButton>
          </router-link>
          <router-link to="/souls/create" class="ml-2">
            <NButton type="primary" size="small">创建灵魂</NButton>
          </router-link>
        </template>
      </NCard>
    </NSpin>
  </div>
</template>
