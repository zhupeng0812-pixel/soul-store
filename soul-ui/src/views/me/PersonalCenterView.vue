<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert,
  NAvatar,
  NButton,
  NCard,
  NDescriptions,
  NDescriptionsItem,
  NEmpty,
  NSpace,
  NSpin,
  NTag,
  useMessage,
} from 'naive-ui'
import { resolveAvatarUrl } from '../../api/client'
import { getMyQuotaSummary, type UserQuotaSummary } from '../../api/monitoring'
import { getMe, getMyResourceOverview } from '../../api/users'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import type {
  UserResourceGroupType,
  UserResourceOverviewResponse,
  UserResourceSummary,
  UserResponse,
} from '../../types'
import { formatDate } from '../../utils/format'

const router = useRouter()
const message = useMessage()

const loading = ref(false)
const profile = ref<UserResponse | null>(null)
const overview = ref<UserResourceOverviewResponse | null>(null)
const quotaSummary = ref<UserQuotaSummary | null>(null)

const breadcrumbItems = [{ label: '个人中心' }]

function getGroup(groupType: UserResourceGroupType) {
  return overview.value?.groups.find((group) => group.group_type === groupType) ?? null
}

const soulItems = computed(() => getGroup('souls')?.items ?? [])
const instanceItems = computed(() => getGroup('openclaw_instances')?.items ?? [])
const templateItems = computed(() => getGroup('templates')?.items ?? [])
const skillItems = computed(() => getGroup('skills')?.items ?? [])
const onlineInstanceCount = computed(() =>
  instanceItems.value.filter(
    (item) => item.status === 'online' || getBooleanExtra(item, 'bridge_connected'),
  ).length,
)

const summaryCards = computed(() => [
  {
    label: '我的 Souls',
    count: soulItems.value.length,
    hint: soulItems.value.length > 0 ? '继续维护人格与配置' : '先创建第一个 Soul',
    actionText: soulItems.value.length > 0 ? '查看列表' : '创建 Soul',
    actionPath: soulItems.value.length > 0 ? '/souls' : '/souls/create',
  },
  {
    label: '我的实例',
    count: instanceItems.value.length,
    hint: instanceItems.value.length > 0 ? `${onlineInstanceCount.value} 个可聊天实例` : '由管理员协助开通',
    actionText: '查看实例',
    actionPath: '/openclaw',
  },
  {
    label: '我的模板',
    count: templateItems.value.length,
    hint: templateItems.value.length > 0 ? '管理复用模板' : '还没有自建模板',
    actionText: '查看模板',
    actionPath: '/templates',
  },
  {
    label: '我的 Skills',
    count: skillItems.value.length,
    hint: skillItems.value.length > 0 ? '继续维护技能资产' : '还没有上传 Skill',
    actionText: '查看技能',
    actionPath: '/skills',
  },
])

const onboardingAlert = computed(() => {
  if (!soulItems.value.length) {
    return {
      type: 'warning' as const,
      title: '先创建你的第一个 Soul',
      description: '当前阶段普通用户的第一步是先完成 Soul 配置。创建完成后，管理员才能基于它为你开通 OpenClaw 实例。',
    }
  }
  if (!instanceItems.value.length) {
    return {
      type: 'info' as const,
      title: '等待管理员开通实例',
      description: '你已经具备可交付的 Soul。当前 ECS 资源池仍由管理员维护，OpenClaw 实例需要由管理员协助创建和部署。',
    }
  }
  if (!onlineInstanceCount.value) {
    return {
      type: 'warning' as const,
      title: '实例已交付，等待可用',
      description: '你已经拥有实例，但当前没有在线实例可聊天。请联系管理员检查部署状态或分配可用实例。',
    }
  }
  return {
    type: 'success' as const,
    title: '可以开始聊天了',
    description: '至少有一个实例已在线。你可以直接进入聊天，也可以继续维护 Soul、模板和技能资产。',
  }
})

const recentSouls = computed(() => soulItems.value.slice(0, 4))
const recentInstances = computed(() => instanceItems.value.slice(0, 4))

function getBooleanExtra(item: UserResourceSummary, key: string): boolean {
  return item.extra[key] === true
}

function getStringExtra(item: UserResourceSummary, key: string): string | null {
  const value = item.extra[key]
  return typeof value === 'string' && value.trim() ? value : null
}

function instanceTagType(status: string | null | undefined) {
  if (status === 'online') return 'success' as const
  if (status === 'failed') return 'error' as const
  if (status === 'needs_redeploy' || status === 'deploying' || status === 'configuring') return 'warning' as const
  if (status === 'deployed' || status === 'connecting') return 'info' as const
  return 'default' as const
}

function instanceStatusLabel(status: string | null | undefined) {
  const labels: Record<string, string> = {
    pending: '未部署',
    configuring: '配置中',
    deploying: '部署中',
    deployed: '已部署',
    connecting: '连接中',
    online: '在线',
    needs_redeploy: '待重部署',
    failed: '失败',
    stopped: '已停止',
  }
  if (!status) return '未知'
  return labels[status] || status
}

function formatNumber(value: number | null | undefined): string {
  const n = Number(value ?? 0)
  if (!Number.isFinite(n)) return '0'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return String(Math.floor(n))
}

function formatPeriod(start?: string | null, end?: string | null): string {
  if (!start || !end) return '—'
  return `${start.slice(0, 10)} ~ ${end.slice(0, 10)}`
}

async function load() {
  loading.value = true
  try {
    const [meResult, overviewResult, quotaResult] = await Promise.allSettled([
      getMe(),
      getMyResourceOverview(),
      getMyQuotaSummary(),
    ])

    overview.value = overviewResult.status === 'fulfilled' ? overviewResult.value : null
    profile.value = meResult.status === 'fulfilled'
      ? meResult.value
      : (overviewResult.status === 'fulfilled' ? overviewResult.value.user : null)
    quotaSummary.value = quotaResult.status === 'fulfilled' ? quotaResult.value : null

    if (overviewResult.status === 'rejected') {
      message.error('个人中心数据加载失败')
    }
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <NSpin :show="loading">
      <div class="space-y-4">
        <NCard title="账号概览">
          <div class="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
            <div class="flex items-start gap-4">
              <NAvatar
                round
                :size="72"
                :src="resolveAvatarUrl(profile?.avatar)"
              >
                <template v-if="!resolveAvatarUrl(profile?.avatar)">
                  {{ (profile?.display_name || profile?.username || '?').slice(0, 1) }}
                </template>
              </NAvatar>
              <NDescriptions :column="1" label-placement="left">
                <NDescriptionsItem label="显示名">{{ profile?.display_name || '—' }}</NDescriptionsItem>
                <NDescriptionsItem label="用户名">{{ profile?.username || '—' }}</NDescriptionsItem>
                <NDescriptionsItem label="邮箱">{{ profile?.email || '—' }}</NDescriptionsItem>
                <NDescriptionsItem label="手机号">{{ profile?.phone || '—' }}</NDescriptionsItem>
                <NDescriptionsItem label="角色">{{ profile?.type || '—' }}</NDescriptionsItem>
              </NDescriptions>
            </div>
            <NSpace>
              <NButton @click="router.push('/profile')">个人设置</NButton>
              <NButton @click="router.push('/settings/apikeys')">API Key</NButton>
              <NButton type="primary" @click="router.push('/souls/create')">创建 Soul</NButton>
            </NSpace>
          </div>
        </NCard>

        <NAlert :type="onboardingAlert.type" :title="onboardingAlert.title">
          {{ onboardingAlert.description }}
        </NAlert>

        <div class="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          <NCard
            v-for="card in summaryCards"
            :key="card.label"
            size="small"
          >
            <div class="space-y-3">
              <div class="flex items-center justify-between">
                <div class="text-sm text-gray-500">{{ card.label }}</div>
                <div class="text-2xl font-semibold text-gray-900">{{ card.count }}</div>
              </div>
              <div class="text-sm text-gray-500">{{ card.hint }}</div>
              <NButton text type="primary" @click="router.push(card.actionPath)">
                {{ card.actionText }}
              </NButton>
            </div>
          </NCard>
        </div>

        <div class="grid gap-4 xl:grid-cols-[1.4fr,1fr]">
          <NCard title="我的实例">
            <template #header-extra>
              <NButton text type="primary" @click="router.push('/openclaw')">查看全部</NButton>
            </template>

            <div v-if="recentInstances.length" class="space-y-3">
              <div
                v-for="item in recentInstances"
                :key="item.id"
                class="rounded-lg border border-gray-200 p-4"
              >
                <div class="flex flex-wrap items-start justify-between gap-3">
                  <div class="space-y-2">
                    <div class="flex items-center gap-2">
                      <span class="font-medium text-gray-900">{{ item.name }}</span>
                      <NTag size="small" :type="instanceTagType(item.status)">
                        {{ instanceStatusLabel(item.status) }}
                      </NTag>
                      <NTag
                        size="small"
                        :type="getBooleanExtra(item, 'bridge_connected') ? 'success' : 'default'"
                      >
                        {{ getBooleanExtra(item, 'bridge_connected') ? 'Bridge 在线' : 'Bridge 离线' }}
                      </NTag>
                    </div>
                    <div class="text-sm text-gray-500">{{ item.subtitle || '未配置镜像与模型' }}</div>
                    <div class="text-xs text-gray-400">
                      Soul：{{ getStringExtra(item, 'soul_id') || '未绑定' }} · 更新时间：{{ formatDate(item.updated_at || item.created_at) }}
                    </div>
                  </div>
                  <NSpace>
                    <NButton size="small" @click="router.push(`/openclaw/${item.id}`)">详情</NButton>
                    <NButton
                      size="small"
                      type="primary"
                      :disabled="!getBooleanExtra(item, 'bridge_connected') && item.status !== 'online'"
                      @click="router.push(`/chat/${item.id}`)"
                    >
                      聊天
                    </NButton>
                  </NSpace>
                </div>
              </div>
            </div>
            <NEmpty v-else description="还没有分配给你的 OpenClaw 实例">
              <template #extra>
                <div class="text-sm text-gray-500">
                  先创建 Soul，然后联系管理员协助开通实例。
                </div>
              </template>
            </NEmpty>
          </NCard>

          <NCard title="Token 配额">
            <div v-if="quotaSummary" class="space-y-3">
              <div class="grid gap-3 sm:grid-cols-2">
                <div class="rounded-lg bg-gray-50 p-3">
                  <div class="text-xs text-gray-500">已使用</div>
                  <div class="mt-1 text-xl font-semibold">{{ formatNumber(quotaSummary.used_tokens) }}</div>
                </div>
                <div class="rounded-lg bg-gray-50 p-3">
                  <div class="text-xs text-gray-500">剩余</div>
                  <div class="mt-1 text-xl font-semibold">
                    {{ quotaSummary.is_unlimited ? '不限额' : formatNumber(quotaSummary.remaining_tokens) }}
                  </div>
                </div>
              </div>
              <div class="text-sm text-gray-500">
                统计周期：{{ formatPeriod(quotaSummary.period_start, quotaSummary.period_end) }}
              </div>
              <div class="flex flex-wrap gap-2">
                <NTag v-if="quotaSummary.warning_reached && !quotaSummary.hard_limit_reached" type="warning">
                  已达到预警阈值
                </NTag>
                <NTag v-if="quotaSummary.hard_limit_reached" type="error">
                  已达到硬限制
                </NTag>
                <NTag v-if="quotaSummary.active" type="success">
                  配额生效中
                </NTag>
                <NTag v-else type="default">
                  配额未启用
                </NTag>
              </div>
              <NButton text type="primary" @click="router.push('/profile')">查看配额详情</NButton>
            </div>
            <NEmpty v-else description="暂未读取到配额信息" />
          </NCard>
        </div>

        <NCard title="我的 Souls">
          <template #header-extra>
            <NSpace>
              <NButton text type="primary" @click="router.push('/souls')">查看全部</NButton>
              <NButton size="small" type="primary" @click="router.push('/souls/create')">创建 Soul</NButton>
            </NSpace>
          </template>

          <div v-if="recentSouls.length" class="space-y-3">
            <div
              v-for="item in recentSouls"
              :key="item.id"
              class="flex flex-wrap items-start justify-between gap-3 rounded-lg border border-gray-200 p-4"
            >
              <div class="space-y-2">
                <div class="flex items-center gap-2">
                  <span class="font-medium text-gray-900">{{ item.name }}</span>
                  <NTag size="small" :type="item.status === 'public' ? 'success' : 'default'">
                    {{ item.status === 'public' ? '公开' : '私有' }}
                  </NTag>
                </div>
                <div class="text-sm text-gray-500">{{ item.subtitle || '未命名版本' }}</div>
                <div class="text-xs text-gray-400">
                  更新时间：{{ formatDate(item.updated_at || item.created_at) }}
                </div>
              </div>
              <NSpace>
                <NButton size="small" @click="router.push(`/souls/${item.id}`)">查看</NButton>
              </NSpace>
            </div>
          </div>
          <NEmpty v-else description="还没有 Soul">
            <template #extra>
              <NButton type="primary" @click="router.push('/souls/create')">现在创建</NButton>
            </template>
          </NEmpty>
        </NCard>
      </div>
    </NSpin>
  </div>
</template>
