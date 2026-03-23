<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, h, computed, watch } from 'vue'
import {
  NDataTable,
  NButton,
  NInput,
  NSpin,
  NModal,
  NForm,
  NFormItem,
  NSelect,
  useMessage,
  useDialog,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listUsers, createUser, updateUser, deleteUser, getUser } from '../../api/users'
import { listOrgs } from '../../api/orgs'
import { listDepartments } from '../../api/orgs'
import { listRoles } from '../../api/roles'
import {
  listUserQuotas,
  upsertUserQuota,
  deleteUserQuota,
  type UserQuotaListItem,
} from '../../api/monitoring'
import type {
  UserListResponse,
  UserResponse,
  OrgListResponse,
  DepartmentResponse,
  RoleListResponse,
  UserType,
} from '../../types'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import UserResourceOverviewModal from '../../components/UserResourceOverviewModal.vue'
import { useAuthStore } from '../../stores/auth'
import { canAssignUserType } from '../../utils/permission'

const message = useMessage()
const dialog = useDialog()
const auth = useAuthStore()
const list = ref<UserListResponse[]>([])
const totalUsers = ref(0)
const orgs = ref<OrgListResponse[]>([])
const roles = ref<RoleListResponse[]>([])
const loading = ref(true)
const search = ref('')
const filterOrgId = ref<string | null>(null)
const currentPage = ref(1)
const pageSize = ref(20)
const showCreate = ref(false)
const showResourceOverview = ref(false)
const createLoading = ref(false)
const editLoading = ref(false)
const quotaLoading = ref(false)
const detailUser = ref<UserListResponse | null>(null)
const departmentOptions = ref<{ label: string; value: string }[]>([])
const quotaMap = ref<Record<string, UserQuotaListItem>>({})
const createForm = ref({
  username: '',
  display_name: '',
  password: '',
  org_id: null as string | null,
  department_ids: [] as string[],
  role_ids: [] as string[],
})
const editForm = ref({
  display_name: '',
  org_id: null as string | null,
  department_ids: [] as string[],
  role_ids: [] as string[],
  type: 'normal' as UserType,
  status: 'active',
})
const quotaForm = ref({
  monthly_budget_tokens: 50000,
  warning_threshold_ratio: 0.8,
  hard_limit_enabled: true,
  default_chat_reservation_tokens: 4096 as number | null,
  default_playground_reservation_tokens: 4096 as number | null,
  active: true,
  notes: '',
})

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '用户管理' },
]

const isSuperadmin = computed(() => auth.user?.type === 'superadmin')
let searchTimer: ReturnType<typeof setTimeout> | null = null

const pagination = computed(() => ({
  page: currentPage.value,
  pageSize: pageSize.value,
  itemCount: totalUsers.value,
  showSizePicker: true,
  pageSizes: [20, 50, 100],
  prefix: (info: {
    startIndex: number
    endIndex: number
    page: number
    pageSize: number
    pageCount: number
    itemCount?: number
  }) => `共 ${info.itemCount ?? totalUsers.value} 条`,
  onChange: handlePageChange,
  onUpdatePageSize: handlePageSizeChange,
}))

const orgOptions = computed(() =>
  orgs.value.map((o) => ({ label: o.name, value: o.id }))
)
const roleOptions = computed(() =>
  roles.value.map((r) => ({ label: r.display_name || r.name, value: r.id }))
)
const userTypeOptions = computed(() =>
  [
    { label: '普通用户', value: 'normal' as UserType },
    { label: '管理员', value: 'admin' as UserType },
    { label: '超级管理员', value: 'superadmin' as UserType },
  ].filter((option) => canAssignUserType(auth.user ?? null, option.value))
)
const orgNameMap = computed(() => {
  const m = new Map<string, string>()
  orgs.value.forEach((o) => m.set(o.id, o.name))
  return m
})
const roleNameMap = computed(() => {
  const m = new Map<string, string>()
  roles.value.forEach((r) => m.set(r.id, r.display_name || r.name))
  return m
})
const deptNameMap = ref(new Map<string, string>())
const detailUserOrgName = computed(() => detailUser.value ? renderOrgName(detailUser.value.org_id) : '—')
const detailUserDepartmentText = computed(() => detailUser.value ? renderDeptNames(detailUser.value.department_ids || []) : '—')
const detailUserRoleText = computed(() => detailUser.value ? renderRoleNames(detailUser.value.role_ids || []) : '—')
const activeDetailQuota = computed(() => detailUser.value ? quotaMap.value[detailUser.value.id] ?? null : null)
const userTableScrollX = 940

function quotaText(userId: string) {
  const quota = quotaMap.value[userId]
  if (!quota || quota.is_unlimited) return '未设置'
  return `${formatToken(quota.used_tokens)} / ${formatToken(quota.monthly_budget_tokens || 0)}`
}

function quotaRemainingText(userId: string) {
  const quota = quotaMap.value[userId]
  if (!quota || quota.is_unlimited) return '—'
  return formatToken(quota.remaining_tokens || 0)
}

function renderOrgName(orgId: string | null) {
  if (!orgId) return '—'
  return orgNameMap.value.get(orgId) ?? orgId
}
function renderDeptNames(ids: string[]) {
  if (!ids?.length) return '—'
  return ids.map((id) => deptNameMap.value.get(id) ?? id).join('、') || '—'
}
function renderRoleNames(ids: string[]) {
  if (!ids?.length) return '—'
  return ids.map((id) => roleNameMap.value.get(id) ?? id).join('、') || '—'
}

const columns: DataTableColumns<UserListResponse> = [
  { title: '用户名', key: 'username', width: 112, ellipsis: { tooltip: true }, sorter: (a, b) => a.username.localeCompare(b.username) },
  { title: '显示名', key: 'display_name', width: 112, ellipsis: { tooltip: true }, sorter: (a, b) => (a.display_name || '').localeCompare(b.display_name || '') },
  { title: '组织', key: 'org_id', width: 110, ellipsis: { tooltip: true }, render: (r) => renderOrgName(r.org_id) },
  { title: '部门', key: 'department_ids', width: 136, ellipsis: { tooltip: true }, render: (r) => renderDeptNames(r.department_ids || []) },
  { title: '角色', key: 'role_ids', width: 136, ellipsis: { tooltip: true }, render: (r) => renderRoleNames(r.role_ids || []) },
  { title: '类型', key: 'type', width: 84 },
  { title: '状态', key: 'status', width: 78 },
  { title: '额度', key: 'quota', width: 124, ellipsis: { tooltip: true }, render: (r) => quotaText(r.id) },
  { title: '剩余', key: 'quota_remaining', width: 104, render: (r) => quotaRemainingText(r.id) },
  {
    title: '操作',
    key: 'actions',
    width: 128,
    render: (r) =>
      h('div', { class: 'flex gap-1' }, [
        h(NButton, { size: 'small', type: 'info', ghost: true, onClick: () => openResourceOverview(r) }, () => '详情'),
        h(NButton, { size: 'small', type: 'error', onClick: () => handleDelete(r.id, r.username) }, () => '删除'),
      ]),
  },
]

async function loadDeptNamesForUserList() {
  const orgIds = [...new Set(list.value.map((u) => u.org_id).filter(Boolean))] as string[]
  const map = new Map<string, string>()
  for (const orgId of orgIds) {
    try {
      const depts = await listDepartments(orgId)
      depts.forEach((d: DepartmentResponse) => map.set(d.id, d.name))
    } catch {
      // ignore
    }
  }
  deptNameMap.value = map
}

async function loadDepartmentOptions(orgId: string | null) {
  if (!orgId) {
    departmentOptions.value = []
    return
  }
  try {
    const depts = await listDepartments(orgId)
    departmentOptions.value = depts.map((d: DepartmentResponse) => ({ label: d.name, value: d.id }))
  } catch {
    departmentOptions.value = []
  }
}

watch(
  () => editForm.value.org_id,
  (orgId, prev) => {
    loadDepartmentOptions(orgId)
    if (prev !== orgId) editForm.value.department_ids = []
  }
)
watch(
  () => createForm.value.org_id,
  (orgId, prev) => {
    if (showCreate.value) loadDepartmentOptions(orgId)
    if (prev !== orgId) createForm.value.department_ids = []
  }
)

function handleDelete(id: string, name: string) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除用户「${name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteUser(id)
        .then(() => {
          message.success('已删除')
          load()
        })
        .catch(() => message.error('删除失败'))
    },
  })
}

async function load() {
  loading.value = true
  try {
    const offset = (currentPage.value - 1) * pageSize.value
    const keyword = search.value.trim()
    const [paginated, orgList, roleList, quotaList] = await Promise.all([
      listUsers({
        limit: pageSize.value,
        offset,
        org_id: filterOrgId.value || undefined,
        search: keyword || undefined,
      }),
      listOrgs(),
      listRoles(),
      listUserQuotas().catch(() => [] as UserQuotaListItem[]),
    ])

    const maxPage = Math.max(1, Math.ceil(paginated.total / pageSize.value))
    if (currentPage.value > maxPage) {
      currentPage.value = maxPage
      await load()
      return
    }

    list.value = paginated.items
    totalUsers.value = paginated.total
    orgs.value = orgList
    roles.value = roleList
    quotaMap.value = Object.fromEntries(quotaList.map((item) => [item.user_id, item]))
    await loadDeptNamesForUserList()
  } finally {
    loading.value = false
  }
}

function handlePageChange(page: number) {
  if (page === currentPage.value) return
  currentPage.value = page
  load()
}

function handlePageSizeChange(size: number) {
  if (size === pageSize.value && currentPage.value === 1) return
  pageSize.value = size
  currentPage.value = 1
  load()
}

function handleFilterChange() {
  currentPage.value = 1
  load()
}

function handleSearchInput() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    currentPage.value = 1
    load()
  }, 300)
}

function fillEditForm(user: Pick<UserResponse, 'display_name' | 'org_id' | 'department_ids' | 'role_ids' | 'type' | 'status'>) {
  editForm.value = {
    display_name: user.display_name || '',
    org_id: user.org_id,
    department_ids: user.department_ids || [],
    role_ids: user.role_ids || [],
    type: user.type,
    status: user.status,
  }
}

function fillQuotaForm(userId: string) {
  const current = quotaMap.value[userId]
  quotaForm.value = {
    monthly_budget_tokens: current?.monthly_budget_tokens || 50000,
    warning_threshold_ratio: current?.warning_threshold_ratio || 0.8,
    hard_limit_enabled: current?.hard_limit_enabled ?? true,
    default_chat_reservation_tokens: current?.default_chat_reservation_tokens ?? 4096,
    default_playground_reservation_tokens: current?.default_playground_reservation_tokens ?? 4096,
    active: current?.active ?? true,
    notes: current?.notes || '',
  }
}

async function hydrateDetailUser(userId: string) {
  try {
    const user = await getUser(userId)
    if (detailUser.value?.id !== userId) return
    detailUser.value = user
    fillEditForm(user)
    await loadDepartmentOptions(user.org_id)
  } catch {
    message.error('加载用户详情失败')
  }
}

function openResourceOverview(user: UserListResponse) {
  detailUser.value = user
  fillEditForm(user)
  fillQuotaForm(user.id)
  void loadDepartmentOptions(user.org_id)
  showResourceOverview.value = true
  void hydrateDetailUser(user.id)
}

async function handleEditSubmit() {
  if (!detailUser.value) return
  editLoading.value = true
  try {
    const updated = await updateUser(detailUser.value.id, {
      display_name: editForm.value.display_name,
      org_id: editForm.value.org_id,
      department_ids: editForm.value.department_ids,
      role_ids: editForm.value.role_ids,
      type: editForm.value.type,
      status: editForm.value.status,
    })
    detailUser.value = updated
    message.success('已保存')
    await load()
  } catch (e: unknown) {
    message.error((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? '保存失败')
  } finally {
    editLoading.value = false
  }
}

async function handleQuotaSubmit() {
  if (!detailUser.value) return
  quotaLoading.value = true
  try {
    await upsertUserQuota(detailUser.value.id, {
      monthly_budget_tokens: quotaForm.value.monthly_budget_tokens,
      warning_threshold_ratio: quotaForm.value.warning_threshold_ratio,
      hard_limit_enabled: quotaForm.value.hard_limit_enabled,
      default_chat_reservation_tokens: quotaForm.value.default_chat_reservation_tokens,
      default_playground_reservation_tokens: quotaForm.value.default_playground_reservation_tokens,
      active: quotaForm.value.active,
      notes: quotaForm.value.notes || undefined,
    })
    message.success('额度已保存')
    await load()
  } catch {
    message.error('额度保存失败')
  } finally {
    quotaLoading.value = false
  }
}

function handleQuotaDelete() {
  if (!detailUser.value) return
  dialog.warning({
    title: '确认删除额度配置',
    content: `确定清空用户「${detailUser.value.username}」的 Token 配额配置吗？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deleteUserQuota(detailUser.value!.id)
        message.success('额度配置已删除')
        await load()
        fillQuotaForm(detailUser.value!.id)
      } catch {
        message.error('删除额度配置失败')
      }
    },
  })
}

function formatToken(value: number | null | undefined) {
  const n = Number(value ?? 0)
  if (!Number.isFinite(n)) return '0'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return String(Math.floor(n))
}

async function handleCreate() {
  if (!createForm.value.username.trim() || !createForm.value.password) {
    message.warning('请输入用户名和密码')
    return
  }
  createLoading.value = true
  try {
    await createUser({
      username: createForm.value.username.trim(),
      display_name: createForm.value.display_name.trim() || createForm.value.username.trim(),
      password: createForm.value.password,
      org_id: createForm.value.org_id || undefined,
      department_ids: createForm.value.department_ids,
      role_ids: createForm.value.role_ids,
    })
    message.success('创建成功')
    showCreate.value = false
    createForm.value = { username: '', display_name: '', password: '', org_id: null, department_ids: [], role_ids: [] }
    await load()
  } catch (e: unknown) {
    message.error((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? '创建失败')
  } finally {
    createLoading.value = false
  }
}

function onShowCreate(v: boolean) {
  showCreate.value = v
  if (!v) {
    createForm.value = { username: '', display_name: '', password: '', org_id: null, department_ids: [], role_ids: [] }
  } else if (isSuperadmin.value && orgs.value.length) {
    createForm.value.org_id = orgs.value[0]?.id ?? null
    loadDepartmentOptions(createForm.value.org_id)
  }
}

onBeforeUnmount(() => {
  if (searchTimer) clearTimeout(searchTimer)
})

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <div class="flex flex-wrap items-center justify-between gap-4">
      <div class="flex flex-wrap items-center gap-3">
        <NInput
          v-model:value="search"
          placeholder="搜索用户名或显示名"
          clearable
          style="width: 200px"
          @update:value="handleSearchInput"
        />
        <NSelect
          v-model:value="filterOrgId"
          :options="([{ label: '全部组织', value: null }] as any[]).concat(orgOptions)"
          clearable
          placeholder="按组织筛选"
          style="width: 160px"
          @update:value="handleFilterChange"
        />
      </div>
      <NButton type="primary" @click="showCreate = true">新增用户</NButton>
    </div>
    <NSpin :show="loading">
      <div class="overflow-x-auto">
        <NDataTable
          :columns="columns"
          :data="list"
          :pagination="pagination"
          remote
          :row-key="(r) => r.id"
          size="small"
          :scroll-x="userTableScrollX"
        />
      </div>
    </NSpin>

    <NModal
      :show="showCreate"
      title="新增用户"
      preset="card"
      style="width: 480px"
      :mask-closable="false"
      @update:show="onShowCreate"
    >
      <NForm label-placement="top">
        <NFormItem label="用户名" required>
          <NInput v-model:value="createForm.username" placeholder="登录用户名" />
        </NFormItem>
        <NFormItem label="显示名">
          <NInput v-model:value="createForm.display_name" placeholder="可选" />
        </NFormItem>
        <NFormItem v-if="isSuperadmin" label="所属组织">
          <NSelect
            v-model:value="createForm.org_id"
            :options="orgOptions"
            placeholder="选择组织"
            clearable
          />
        </NFormItem>
        <NFormItem v-if="createForm.org_id" label="部门">
          <NSelect
            v-model:value="createForm.department_ids"
            :options="departmentOptions"
            placeholder="可多选"
            multiple
          />
        </NFormItem>
        <NFormItem label="角色">
          <NSelect
            v-model:value="createForm.role_ids"
            :options="roleOptions"
            placeholder="可多选"
            multiple
          />
          <div v-if="!roleOptions.length" class="mt-2 text-xs text-slate-500">
            当前没有可分配角色。系统会按用户类型自动分配默认角色，也可先到“角色权限”页创建角色。
          </div>
        </NFormItem>
        <NFormItem label="密码" required>
          <NInput v-model:value="createForm.password" type="password" placeholder="初始密码" show-password-on="click" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreate">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <UserResourceOverviewModal
      v-model:show="showResourceOverview"
      :user="detailUser"
      :org-name="detailUserOrgName"
      :department-text="detailUserDepartmentText"
      :role-text="detailUserRoleText"
      :quota-summary="activeDetailQuota"
      :quota-form="quotaForm"
      :quota-loading="quotaLoading"
      :edit-form="editForm"
      :edit-loading="editLoading"
      :org-options="orgOptions"
      :role-options="roleOptions"
      :user-type-options="userTypeOptions"
      :department-options="departmentOptions"
      :is-superadmin="isSuperadmin"
      @submit-edit="handleEditSubmit"
      @submit-quota="handleQuotaSubmit"
      @delete-quota="handleQuotaDelete"
    />
  </div>
</template>
