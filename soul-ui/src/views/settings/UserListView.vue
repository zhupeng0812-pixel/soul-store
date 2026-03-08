<script setup lang="ts">
import { ref, onMounted, h, computed, watch } from 'vue'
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
import type {
  UserListResponse,
  UserResponse,
  OrgListResponse,
  DepartmentResponse,
  RoleListResponse,
  UserType,
} from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import UserResourceOverviewModal from '../../components/UserResourceOverviewModal.vue'
import { useAuthStore } from '../../stores/auth'

const message = useMessage()
const dialog = useDialog()
const auth = useAuthStore()
const list = ref<UserListResponse[]>([])
const orgs = ref<OrgListResponse[]>([])
const roles = ref<RoleListResponse[]>([])
const loading = ref(true)
const search = ref('')
const filterOrgId = ref<string | null>(null)
const showCreate = ref(false)
const showEdit = ref(false)
const showResourceOverview = ref(false)
const createLoading = ref(false)
const editLoading = ref(false)
const editUserId = ref<string | null>(null)
const detailUser = ref<UserListResponse | null>(null)
const departmentOptions = ref<{ label: string; value: string }[]>([])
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

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '用户管理' },
]

const isSuperadmin = computed(() => auth.user?.type === 'superadmin')

const filteredList = computed(() => {
  let rows = list.value.filter(
    (u) =>
      !search.value ||
      u.username.toLowerCase().includes(search.value.toLowerCase()) ||
      (u.display_name && u.display_name.toLowerCase().includes(search.value.toLowerCase()))
  )
  if (filterOrgId.value) rows = rows.filter((u) => u.org_id === filterOrgId.value)
  return rows
})

const orgOptions = computed(() =>
  orgs.value.map((o) => ({ label: o.name, value: o.id }))
)
const roleOptions = computed(() =>
  roles.value.map((r) => ({ label: r.display_name || r.name, value: r.id }))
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
  { title: '用户名', key: 'username', width: 120, sorter: (a, b) => a.username.localeCompare(b.username) },
  { title: '显示名', key: 'display_name', width: 120, sorter: (a, b) => (a.display_name || '').localeCompare(b.display_name || '') },
  { title: '组织', key: 'org_id', width: 120, render: (r) => renderOrgName(r.org_id) },
  { title: '部门', key: 'department_ids', width: 160, ellipsis: { tooltip: true }, render: (r) => renderDeptNames(r.department_ids || []) },
  { title: '角色', key: 'role_ids', width: 160, ellipsis: { tooltip: true }, render: (r) => renderRoleNames(r.role_ids || []) },
  { title: '类型', key: 'type', width: 100 },
  { title: '状态', key: 'status', width: 80 },
  {
    title: '创建时间',
    key: 'created_at',
    width: 170,
    render: (r) => formatDate(r.created_at),
    sorter: (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
  },
  {
    title: '操作',
    key: 'actions',
    width: 220,
    render: (r) =>
      h('div', { class: 'flex gap-1' }, [
        h(NButton, { size: 'small', type: 'info', ghost: true, onClick: () => openResourceOverview(r) }, () => '详情'),
        h(NButton, { size: 'small', onClick: () => openEdit(r.id) }, () => '编辑'),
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
    const [userList, orgList, roleList] = await Promise.all([
      listUsers({ limit: 100, org_id: filterOrgId.value || undefined }),
      listOrgs(),
      listRoles(),
    ])
    list.value = userList
    orgs.value = orgList
    roles.value = roleList
    await loadDeptNamesForUserList()
  } finally {
    loading.value = false
  }
}

function openEdit(userId: string) {
  editUserId.value = userId
  showEdit.value = true
  getUser(userId).then((u: UserResponse) => {
    editForm.value = {
      display_name: u.display_name || '',
      org_id: u.org_id,
      department_ids: u.department_ids || [],
      role_ids: u.role_ids || [],
      type: u.type,
      status: u.status,
    }
    loadDepartmentOptions(u.org_id)
  }).catch(() => {
    message.error('加载用户失败')
    showEdit.value = false
  })
}

function openResourceOverview(user: UserListResponse) {
  detailUser.value = user
  showResourceOverview.value = true
}

async function handleEditSubmit() {
  if (!editUserId.value) return
  editLoading.value = true
  try {
    await updateUser(editUserId.value, {
      display_name: editForm.value.display_name,
      org_id: editForm.value.org_id,
      department_ids: editForm.value.department_ids,
      role_ids: editForm.value.role_ids,
      type: editForm.value.type,
      status: editForm.value.status,
    })
    message.success('已保存')
    showEdit.value = false
    await load()
  } catch (e: unknown) {
    message.error((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? '保存失败')
  } finally {
    editLoading.value = false
  }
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
        />
        <NSelect
          v-model:value="filterOrgId"
          :options="([{ label: '全部组织', value: null }] as any[]).concat(orgOptions)"
          clearable
          placeholder="按组织筛选"
          style="width: 160px"
          @update:value="load"
        />
      </div>
      <NButton type="primary" @click="showCreate = true">新增用户</NButton>
    </div>
    <NSpin :show="loading">
      <NDataTable :columns="columns" :data="filteredList" :row-key="(r) => r.id" />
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
        </NFormItem>
        <NFormItem label="密码" required>
          <NInput v-model:value="createForm.password" type="password" placeholder="初始密码" show-password-on="click" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreate">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <NModal
      :show="showEdit"
      title="编辑用户"
      preset="card"
      style="width: 480px"
      :mask-closable="false"
      @update:show="(v: boolean) => { showEdit = v }"
    >
      <NForm label-placement="top">
        <NFormItem label="显示名">
          <NInput v-model:value="editForm.display_name" placeholder="显示名" />
        </NFormItem>
        <NFormItem label="所属组织">
          <NSelect
            v-model:value="editForm.org_id"
            :options="orgOptions"
            placeholder="选择组织"
            clearable
          />
        </NFormItem>
        <NFormItem v-if="editForm.org_id" label="部门">
          <NSelect
            v-model:value="editForm.department_ids"
            :options="departmentOptions"
            placeholder="可多选"
            multiple
          />
        </NFormItem>
        <NFormItem label="角色">
          <NSelect
            v-model:value="editForm.role_ids"
            :options="roleOptions"
            placeholder="可多选"
            multiple
          />
        </NFormItem>
        <NFormItem label="类型">
          <NSelect
            v-model:value="editForm.type"
            :options="[
              { label: '普通用户', value: 'normal' },
              { label: '管理员', value: 'admin' },
              { label: '超级管理员', value: 'superadmin' },
            ]"
          />
        </NFormItem>
        <NFormItem label="状态">
          <NSelect
            v-model:value="editForm.status"
            :options="[
              { label: '正常', value: 'active' },
              { label: '禁用', value: 'disabled' },
            ]"
          />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="editLoading" @click="handleEditSubmit">保存</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <UserResourceOverviewModal
      v-model:show="showResourceOverview"
      :user="detailUser"
      :org-name="detailUserOrgName"
      :department-text="detailUserDepartmentText"
      :role-text="detailUserRoleText"
    />
  </div>
</template>
