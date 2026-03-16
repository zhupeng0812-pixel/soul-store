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
  NForm,
  NFormItem,
  NInput,
  NModal,
  NSpin,
  NTag,
  useMessage,
} from 'naive-ui'
import { resolveAvatarUrl } from '../../api/client'
import {
  getLLMGatewayAccessInfo,
  listLLMGatewayRequests,
  type LLMGatewayAccessInfoResponse,
  type LLMGatewayRequestResponse,
} from '../../api/llmGateway'
import { getMyQuotaSummary, type UserQuotaSummary } from '../../api/monitoring'
import { changeMyPassword, getMe, getMyResourceOverview } from '../../api/users'
import { useAuthStore } from '../../stores/auth'
import type {
  UserResourceGroupType,
  UserResourceOverviewResponse,
  UserResourceSummary,
  UserResponse,
} from '../../types'
import { formatDate } from '../../utils/format'

const router = useRouter()
const message = useMessage()
const auth = useAuthStore()

const loading = ref(false)
const profile = ref<UserResponse | null>(null)
const overview = ref<UserResourceOverviewResponse | null>(null)
const quotaSummary = ref<UserQuotaSummary | null>(null)
const llmAccessInfo = ref<LLMGatewayAccessInfoResponse | null>(null)
const llmRequests = ref<LLMGatewayRequestResponse[]>([])

const showPasswordModal = ref(false)
const passwordLoading = ref(false)
const passwordError = ref('')
const passwordForm = ref({
  old_password: '',
  new_password: '',
  confirm_password: '',
})

function getGroup(groupType: UserResourceGroupType) {
  return overview.value?.groups.find((group) => group.group_type === groupType) ?? null
}

const soulItems = computed(() => getGroup('souls')?.items ?? [])
const recentSouls = computed(() =>
  [...soulItems.value]
    .sort(
      (a, b) =>
        new Date(b.updated_at || b.created_at).getTime()
        - new Date(a.updated_at || a.created_at).getTime(),
    )
    .slice(0, 6),
)
const limitedNormalUser = computed(() => (profile.value?.type ?? auth.user?.type) === 'normal')
const canCreateSoul = computed(() => !limitedNormalUser.value || soulItems.value.length === 0)
const hasPassword = computed(() => profile.value?.has_password ?? auth.user?.has_password ?? true)
const passwordActionLabel = computed(() => (hasPassword.value ? '修改密码' : '设置密码'))
const latestLlmRequest = computed(() => llmRequests.value[0] ?? null)

const displayName = computed(() => profile.value?.display_name || profile.value?.username || '用户')

function resetPasswordForm() {
  passwordError.value = ''
  passwordForm.value = {
    old_password: '',
    new_password: '',
    confirm_password: '',
  }
}

function handlePasswordModalUpdate(show: boolean) {
  showPasswordModal.value = show
  if (!show) resetPasswordForm()
}

function soulVisibilityLabel(status: string | null | undefined) {
  return status === 'public' ? '公开' : '私有'
}

function soulVisibilityType(status: string | null | undefined) {
  return status === 'public' ? 'success' as const : 'default' as const
}

async function load() {
  loading.value = true
  try {
    const [meResult, overviewResult, quotaResult, llmInfoResult, llmRequestsResult] = await Promise.allSettled([
      getMe(),
      getMyResourceOverview(),
      getMyQuotaSummary(),
      getLLMGatewayAccessInfo(),
      listLLMGatewayRequests({ limit: 5 }),
    ])

    profile.value = meResult.status === 'fulfilled'
      ? meResult.value
      : (overviewResult.status === 'fulfilled' ? overviewResult.value.user : null)
    overview.value = overviewResult.status === 'fulfilled' ? overviewResult.value : null
    quotaSummary.value = quotaResult.status === 'fulfilled' ? quotaResult.value : null
    llmAccessInfo.value = llmInfoResult.status === 'fulfilled' ? llmInfoResult.value : null
    llmRequests.value = llmRequestsResult.status === 'fulfilled' ? llmRequestsResult.value : []

    if (meResult.status === 'rejected' && overviewResult.status === 'rejected') {
      message.error('个人中心数据加载失败')
    } else if (overviewResult.status === 'rejected' && quotaResult.status === 'rejected') {
      message.error('个人中心部分数据加载失败')
    } else if (overviewResult.status === 'rejected') {
      message.error('我的 Souls 加载失败')
    } else if (quotaResult.status === 'rejected') {
      message.error('Token 配额加载失败')
    } else if (llmInfoResult.status === 'rejected') {
      message.error('LLM 接入信息加载失败')
    }
  } finally {
    loading.value = false
  }
}

async function handleChangePassword() {
  passwordError.value = ''

  if (hasPassword.value && !passwordForm.value.old_password) {
    passwordError.value = '请输入当前密码'
    return
  }
  if (passwordForm.value.new_password.length < 8) {
    passwordError.value = '新密码至少需要 8 位'
    return
  }
  if (passwordForm.value.new_password !== passwordForm.value.confirm_password) {
    passwordError.value = '两次输入的密码不一致'
    return
  }

  passwordLoading.value = true
  try {
    await changeMyPassword({
      old_password: hasPassword.value ? passwordForm.value.old_password : undefined,
      new_password: passwordForm.value.new_password,
    })
    await auth.loadUser()
    profile.value = await getMe()
    message.success('密码已修改')
    showPasswordModal.value = false
    resetPasswordForm()
  } catch (e: unknown) {
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    if (detail === '旧密码错误') {
      passwordError.value = '旧密码不正确'
    } else if (detail === '请输入当前密码') {
      passwordError.value = '请输入当前密码'
    } else {
      passwordError.value = detail ?? '修改失败'
    }
  } finally {
    passwordLoading.value = false
  }
}

function openSoulDetail(item: UserResourceSummary) {
  router.push(`/souls/${item.id}`)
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

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="space-y-6">
    <NSpin :show="loading">
      <div class="space-y-6">
        <div class="grid gap-6 xl:grid-cols-[minmax(0,400px),minmax(0,1fr)]">
        <div class="space-y-6">
          <NCard title="账号概览" size="large">
            <div class="space-y-5">
              <div class="flex items-start gap-4">
                <NAvatar
                  round
                  :size="72"
                  :src="resolveAvatarUrl(profile?.avatar)"
                >
                  <template v-if="!resolveAvatarUrl(profile?.avatar)">
                    {{ displayName.slice(0, 1) }}
                  </template>
                </NAvatar>

                <div class="min-w-0 space-y-2">
                  <div>
                    <div class="text-xl font-semibold text-slate-900">{{ displayName }}</div>
                    <div class="text-sm text-slate-500">@{{ profile?.username || 'unknown' }}</div>
                  </div>
                  <NTag size="small" type="warning">
                    {{ profile?.type || 'normal' }}
                  </NTag>
                </div>
              </div>

              <NDescriptions :column="1" label-placement="left" size="small">
                <NDescriptionsItem label="显示名">{{ profile?.display_name || '—' }}</NDescriptionsItem>
                <NDescriptionsItem label="用户名">{{ profile?.username || '—' }}</NDescriptionsItem>
                <NDescriptionsItem label="邮箱">{{ profile?.email || '—' }}</NDescriptionsItem>
                <NDescriptionsItem label="手机号">{{ profile?.phone || '—' }}</NDescriptionsItem>
                <NDescriptionsItem label="用户类型">{{ profile?.type || '—' }}</NDescriptionsItem>
              </NDescriptions>

              <div class="flex flex-wrap gap-3">
                <NButton type="primary" @click="handlePasswordModalUpdate(true)">{{ passwordActionLabel }}</NButton>
              </div>
            </div>
          </NCard>
        </div>

        <NCard title="我的 Souls" size="large">
          <template #header-extra>
            <NButton
              v-if="canCreateSoul"
              size="small"
              type="primary"
              @click="router.push('/souls/create')"
            >
              创建 Soul
            </NButton>
          </template>

          <div v-if="recentSouls.length" class="space-y-3">
            <NAlert v-if="limitedNormalUser" type="info">
              普通用户当前只开放 1 个 Soul，可继续编辑现有 Soul。
            </NAlert>
            <div
              v-for="item in recentSouls"
              :key="item.id"
              class="rounded-2xl border border-slate-200 bg-slate-50/70 p-4"
            >
              <div class="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div class="min-w-0 space-y-2">
                  <div class="flex flex-wrap items-center gap-2">
                    <div class="text-base font-medium text-slate-900">{{ item.name }}</div>
                    <NTag size="small" :type="soulVisibilityType(item.status)">
                      {{ soulVisibilityLabel(item.status) }}
                    </NTag>
                  </div>
                  <div class="text-sm text-slate-600">
                    {{ item.subtitle || '继续完善这个 Soul 的设定与人格内容。' }}
                  </div>
                  <div class="text-xs text-slate-400">
                    最近更新：{{ formatDate(item.updated_at || item.created_at) }}
                  </div>
                </div>

                <div class="flex gap-3">
                  <NButton @click="openSoulDetail(item)">查看详情</NButton>
                </div>
              </div>
            </div>
          </div>

          <NEmpty v-else description="还没有 Soul">
            <template #extra>
              <div class="space-y-3 text-center">
                <div class="text-sm text-slate-500">
                  先创建第一个 Soul，后续管理员会基于它协助开通聊天实例。
                </div>
                <NButton type="primary" @click="router.push('/souls/create')">现在创建</NButton>
              </div>
            </template>
          </NEmpty>
        </NCard>
        </div>

        <NCard title="Token 配额" size="large">
          <div v-if="quotaSummary" class="space-y-4">
            <NAlert
              v-if="quotaSummary.warning_reached && !quotaSummary.hard_limit_reached"
              type="warning"
            >
              当前 Token 用量已达到预算预警阈值。
            </NAlert>
            <NAlert
              v-if="quotaSummary.hard_limit_reached"
              type="error"
            >
              当前 Token 配额已耗尽，新的请求可能会被阻断。
            </NAlert>

            <NDescriptions :column="1" label-placement="left" size="small">
              <NDescriptionsItem label="预算">
                {{ quotaSummary.is_unlimited ? '未设置 / 不限额' : formatNumber(quotaSummary.monthly_budget_tokens) }}
              </NDescriptionsItem>
              <NDescriptionsItem label="已用">
                {{ formatNumber(quotaSummary.used_tokens) }}
              </NDescriptionsItem>
              <NDescriptionsItem label="预留中">
                {{ formatNumber(quotaSummary.reserved_tokens) }}
              </NDescriptionsItem>
              <NDescriptionsItem label="剩余">
                {{ quotaSummary.is_unlimited ? '—' : formatNumber(quotaSummary.remaining_tokens) }}
              </NDescriptionsItem>
              <NDescriptionsItem label="周期">
                {{ formatPeriod(quotaSummary.period_start, quotaSummary.period_end) }}
              </NDescriptionsItem>
            </NDescriptions>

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
          </div>
          <NEmpty v-else description="暂未读取到 Token 配额信息" />
        </NCard>

        <NCard title="LLM 接入概览" size="large">
          <div v-if="llmAccessInfo" class="space-y-4">
            <NAlert type="info">
              默认 Key：{{ llmAccessInfo.default_key_prefix }}，
              最近来源：{{ latestLlmRequest?.source_type || '暂无调用' }}
            </NAlert>

            <NDescriptions :column="1" label-placement="left" size="small">
              <NDescriptionsItem label="Gateway URL">{{ llmAccessInfo.base_url }}</NDescriptionsItem>
              <NDescriptionsItem label="预算">
                {{ llmAccessInfo.quota_summary.is_unlimited ? '不限额' : formatNumber(llmAccessInfo.quota_summary.monthly_budget_tokens) }}
              </NDescriptionsItem>
              <NDescriptionsItem label="已用">
                {{ formatNumber(llmAccessInfo.quota_summary.used_tokens) }}
              </NDescriptionsItem>
              <NDescriptionsItem label="最近调用">
                {{ latestLlmRequest ? formatDate(latestLlmRequest.created_at) : '暂无' }}
              </NDescriptionsItem>
            </NDescriptions>

            <div class="flex flex-wrap gap-2">
              <NTag size="small" type="success">默认 Key 已开通</NTag>
              <NTag size="small">{{ llmAccessInfo.models.length }} 个可用模型</NTag>
            </div>

            <div class="flex flex-wrap gap-3">
              <NButton type="primary" @click="router.push('/me/llm-access')">查看接入信息</NButton>
              <NButton @click="router.push('/me/llm-access')">管理 Keys</NButton>
            </div>
          </div>
          <NEmpty v-else description="暂未读取到 LLM 接入信息">
            <template #extra>
              <NButton @click="router.push('/me/llm-access')">进入接入中心</NButton>
            </template>
          </NEmpty>
        </NCard>
      </div>
    </NSpin>

    <NModal
      :show="showPasswordModal"
      preset="card"
      :title="passwordActionLabel"
      style="width: 420px"
      :mask-closable="false"
      @update:show="handlePasswordModalUpdate"
    >
      <NForm label-placement="top">
        <div v-if="passwordError" class="mb-3 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">
          {{ passwordError }}
        </div>

        <NAlert v-if="!hasPassword" type="info" class="mb-3">
          当前账号还未设置密码。完成后，你也可以使用账号密码登录。
        </NAlert>

        <NFormItem v-if="hasPassword" label="当前密码">
          <NInput
            v-model:value="passwordForm.old_password"
            type="password"
            show-password-on="click"
            placeholder="请输入当前密码"
          />
        </NFormItem>
        <NFormItem label="新密码">
          <NInput
            v-model:value="passwordForm.new_password"
            type="password"
            show-password-on="click"
            placeholder="至少 8 位"
          />
        </NFormItem>
        <NFormItem label="确认新密码">
          <NInput
            v-model:value="passwordForm.confirm_password"
            type="password"
            show-password-on="click"
            placeholder="再次输入新密码"
          />
        </NFormItem>

        <div class="flex justify-end gap-3">
          <NButton @click="handlePasswordModalUpdate(false)">取消</NButton>
          <NButton type="primary" :loading="passwordLoading" @click="handleChangePassword">{{ passwordActionLabel }}</NButton>
        </div>
      </NForm>
    </NModal>
  </div>
</template>
