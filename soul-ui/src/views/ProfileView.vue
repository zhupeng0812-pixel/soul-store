<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import {
  NCard,
  NDescriptions,
  NDescriptionsItem,
  NButton,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NAvatar,
  NAlert,
  NDivider,
  useMessage,
} from 'naive-ui'
import { useAuthStore } from '../stores/auth'
import { resolveAvatarUrl } from '../api/client'
import { listOrgs, listDepartments } from '../api/orgs'
import { listRoles } from '../api/roles'
import { getMe, patchMe, changeMyPassword } from '../api/users'
import { getMyQuotaSummary, type UserQuotaSummary } from '../api/monitoring'
import type { OrgListResponse, DepartmentResponse, RoleListResponse, UserResponse } from '../types'
import BreadcrumbNav from '../components/layout/BreadcrumbNav.vue'

const auth = useAuthStore()
const message = useMessage()
const orgs = ref<OrgListResponse[]>([])
const departments = ref<DepartmentResponse[]>([])
const roles = ref<RoleListResponse[]>([])
const loading = ref(false)
const showEdit = ref(false)
const editLoading = ref(false)
const profileData = ref<UserResponse | null>(null)
const quotaSummary = ref<UserQuotaSummary | null>(null)
const editForm = ref({
  display_name: '',
  avatar: '',
})

// Password change
const showPassword = ref(false)
const pwLoading = ref(false)
const pwForm = ref({
  old_password: '',
  new_password: '',
  confirm_password: '',
})
const pwError = ref('')

const breadcrumbItems = [{ label: '个人中心', path: '/me' }, { label: '个人设置' }]
const hasPassword = computed(() => profileData.value?.has_password ?? auth.user?.has_password ?? true)
const passwordActionLabel = computed(() => (hasPassword.value ? '修改密码' : '设置密码'))

const orgName = computed(() => {
  if (!auth.user?.org_id) return '—'
  return orgs.value.find((o) => o.id === auth.user!.org_id)?.name ?? auth.user.org_id
})

const departmentNames = computed(() => {
  const ids = auth.user?.department_ids ?? []
  if (!ids.length) return '—'
  const names = ids.map((id) => departments.value.find((d) => d.id === id)?.name ?? id)
  return names.join('、')
})

const roleNames = computed(() => {
  const ids = auth.user?.role_ids ?? []
  if (!ids.length) return '—'
  const names = ids.map(
    (id) =>
      (roles.value.find((r) => r.id === id)?.display_name || roles.value.find((r) => r.id === id)?.name) ?? id,
  )
  return names.join('、')
})

async function loadRefs() {
  loading.value = true
  try {
    const [orgsResult, rolesResult, meResult, quotaResult] = await Promise.allSettled([
      listOrgs(),
      listRoles(),
      getMe(),
      getMyQuotaSummary(),
    ])
    orgs.value = orgsResult.status === 'fulfilled' ? orgsResult.value : []
    roles.value = rolesResult.status === 'fulfilled' ? rolesResult.value : []
    profileData.value = meResult.status === 'fulfilled' ? meResult.value : null
    quotaSummary.value = quotaResult.status === 'fulfilled' ? quotaResult.value : null

    const orgId = profileData.value?.org_id ?? auth.user?.org_id
    if (orgId) {
      const depts = await listDepartments(orgId).catch(() => [] as DepartmentResponse[])
      departments.value = depts
    } else {
      departments.value = []
    }
  } catch {
    orgs.value = []
    roles.value = []
    departments.value = []
    profileData.value = null
    quotaSummary.value = null
  } finally {
    loading.value = false
  }
}

function openEdit() {
  editForm.value = {
    display_name: profileData.value?.display_name ?? auth.user?.display_name ?? '',
    avatar: profileData.value?.avatar ?? auth.user?.avatar ?? '',
  }
  showEdit.value = true
}

async function handleEditSubmit() {
  editLoading.value = true
  try {
    await patchMe({
      display_name: editForm.value.display_name || undefined,
      avatar: editForm.value.avatar || null,
    })
    await auth.loadUser()
    profileData.value = await getMe()
    message.success('已保存')
    showEdit.value = false
  } catch (e: unknown) {
    message.error((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? '保存失败')
  } finally {
    editLoading.value = false
  }
}

async function handleChangePassword() {
  pwError.value = ''
  if (hasPassword.value && !pwForm.value.old_password) {
    pwError.value = '请输入当前密码'
    return
  }
  if (pwForm.value.new_password.length < 8) {
    pwError.value = '新密码至少需要 8 位'
    return
  }
  if (pwForm.value.new_password !== pwForm.value.confirm_password) {
    pwError.value = '两次输入的密码不一致'
    return
  }
  pwLoading.value = true
  try {
    await changeMyPassword({
      old_password: hasPassword.value ? pwForm.value.old_password : undefined,
      new_password: pwForm.value.new_password,
    })
    await auth.loadUser()
    profileData.value = await getMe()
    message.success('密码已修改')
    showPassword.value = false
    pwForm.value = { old_password: '', new_password: '', confirm_password: '' }
  } catch (e: unknown) {
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    if (detail === '旧密码错误') {
      pwError.value = '旧密码不正确'
    } else if (detail === '请输入当前密码') {
      pwError.value = '请输入当前密码'
    } else {
      pwError.value = detail ?? '修改失败'
    }
  } finally {
    pwLoading.value = false
  }
}

onMounted(() => {
  loadRefs()
})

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
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <NCard title="账号信息">
      <template #header-extra>
        <NButton size="small" @click="openEdit">编辑个人信息</NButton>
      </template>
      <div class="flex items-start gap-6">
        <NAvatar
          :size="80"
          :src="resolveAvatarUrl(profileData?.avatar ?? auth.user?.avatar)"
          round
          style="flex-shrink: 0"
        >
          <template v-if="!resolveAvatarUrl(profileData?.avatar ?? auth.user?.avatar)">
            {{ (profileData?.display_name ?? auth.user?.display_name ?? '?').slice(0, 1) }}
          </template>
        </NAvatar>
        <NDescriptions :column="1" label-placement="left">
          <NDescriptionsItem label="用户名">{{ auth.user?.username ?? '—' }}</NDescriptionsItem>
          <NDescriptionsItem label="显示名">{{ profileData?.display_name ?? auth.user?.display_name ?? '—' }}</NDescriptionsItem>
          <NDescriptionsItem label="邮箱">{{ profileData?.email ?? auth.user?.email ?? '—' }}</NDescriptionsItem>
          <NDescriptionsItem label="手机号">{{ profileData?.phone ?? auth.user?.phone ?? '—' }}</NDescriptionsItem>
          <NDescriptionsItem label="类型">{{ auth.user?.type ?? '—' }}</NDescriptionsItem>
          <NDescriptionsItem label="组织">{{ orgName }}</NDescriptionsItem>
          <NDescriptionsItem label="部门">{{ departmentNames }}</NDescriptionsItem>
          <NDescriptionsItem label="角色">{{ roleNames }}</NDescriptionsItem>
        </NDescriptions>
      </div>
    </NCard>

    <NCard title="安全设置">
      <NButton size="small" @click="showPassword = !showPassword">
        {{ showPassword ? '收起' : passwordActionLabel }}
      </NButton>
      <div v-if="showPassword" class="mt-4 max-w-sm">
        <NAlert v-if="pwError" type="error" class="mb-3">{{ pwError }}</NAlert>
        <NAlert v-if="!hasPassword" type="info" class="mb-3">
          当前账号还未设置密码。完成后，你也可以使用账号密码登录。
        </NAlert>
        <NForm label-placement="top">
          <NFormItem v-if="hasPassword" label="当前密码">
            <NInput
              v-model:value="pwForm.old_password"
              type="password"
              show-password-on="click"
              placeholder="当前密码"
            />
          </NFormItem>
          <NDivider v-if="hasPassword" />
          <NFormItem label="新密码">
            <NInput
              v-model:value="pwForm.new_password"
              type="password"
              show-password-on="click"
              placeholder="至少 8 位"
            />
          </NFormItem>
          <NFormItem label="确认新密码">
            <NInput
              v-model:value="pwForm.confirm_password"
              type="password"
              show-password-on="click"
              placeholder="再次输入新密码"
            />
          </NFormItem>
          <NFormItem>
            <NButton type="primary" :loading="pwLoading" @click="handleChangePassword">{{ passwordActionLabel }}</NButton>
          </NFormItem>
        </NForm>
      </div>
    </NCard>

    <NCard title="Token 配额">
      <NAlert
        v-if="quotaSummary && quotaSummary.warning_reached && !quotaSummary.hard_limit_reached"
        type="warning"
        class="mb-3"
      >
        当前 Token 用量已达到预算预警阈值。
      </NAlert>
      <NAlert
        v-if="quotaSummary && quotaSummary.hard_limit_reached"
        type="error"
        class="mb-3"
      >
        当前 Token 配额已耗尽，新的 LLM 请求会被阻断。
      </NAlert>
      <NDescriptions :column="1" label-placement="left">
        <NDescriptionsItem label="预算">
          {{ quotaSummary?.is_unlimited ? '未设置 / 不限额' : formatNumber(quotaSummary?.monthly_budget_tokens) }}
        </NDescriptionsItem>
        <NDescriptionsItem label="已用">
          {{ formatNumber(quotaSummary?.used_tokens) }}
        </NDescriptionsItem>
        <NDescriptionsItem label="预留中">
          {{ formatNumber(quotaSummary?.reserved_tokens) }}
        </NDescriptionsItem>
        <NDescriptionsItem label="剩余">
          {{ quotaSummary?.is_unlimited ? '—' : formatNumber(quotaSummary?.remaining_tokens) }}
        </NDescriptionsItem>
        <NDescriptionsItem label="周期">
          {{ formatPeriod(quotaSummary?.period_start, quotaSummary?.period_end) }}
        </NDescriptionsItem>
      </NDescriptions>
    </NCard>

    <NCard title="快捷入口">
      <div class="flex flex-wrap gap-3">
        <NButton @click="$router.push('/settings/apikeys')">管理 API Key</NButton>
      </div>
    </NCard>

    <!-- Edit modal -->
    <NModal
      :show="showEdit"
      title="编辑个人信息"
      preset="card"
      style="width: 420px"
      :mask-closable="false"
      @update:show="(v: boolean) => { showEdit = v }"
    >
      <NForm label-placement="top">
        <NFormItem label="显示名">
          <NInput v-model:value="editForm.display_name" placeholder="显示名" />
        </NFormItem>
        <NFormItem label="头像 URL">
          <NInput v-model:value="editForm.avatar" placeholder="https://example.com/avatar.png" />
        </NFormItem>
        <div v-if="editForm.avatar" class="mb-3 flex justify-center">
          <NAvatar :size="64" :src="editForm.avatar" round />
        </div>
        <NFormItem>
          <NButton type="primary" :loading="editLoading" @click="handleEditSubmit">保存</NButton>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>
