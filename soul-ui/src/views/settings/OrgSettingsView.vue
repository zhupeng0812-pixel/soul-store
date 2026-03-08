<script setup lang="ts">
import { computed, h, onMounted, ref } from 'vue'
import {
  NButton,
  NDataTable,
  NEmpty,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NSpin,
  NTag,
  useDialog,
  useMessage,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import {
  createDepartment,
  createOrg,
  deleteDepartment,
  deleteOrg,
  listDepartments,
  listOrgs,
} from '../../api/orgs'
import { useAuthStore } from '../../stores/auth'
import type { DepartmentResponse, OrgListResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()
const dialog = useDialog()
const auth = useAuthStore()

const orgs = ref<OrgListResponse[]>([])
const departments = ref<DepartmentResponse[]>([])
const loading = ref(true)
const deptLoading = ref(false)
const orgSearch = ref('')
const deptSearch = ref('')
const showOrgModal = ref(false)
const showDeptModal = ref(false)
const newOrgName = ref('')
const newDeptName = ref('')
const selectedOrgId = ref<string | null>(null)
const createLoading = ref(false)

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '组织与部门' },
]

const isSuperAdmin = computed(() => auth.user?.type === 'superadmin')

const visibleOrgs = computed(() => {
  if (isSuperAdmin.value) return orgs.value

  const currentOrgId = auth.user?.org_id
  if (!currentOrgId) return []

  return orgs.value.filter((org) => org.id === currentOrgId)
})

const filteredOrgs = computed(() => {
  const keyword = orgSearch.value.trim().toLowerCase()
  if (!keyword) return visibleOrgs.value
  return visibleOrgs.value.filter((org) => org.name.toLowerCase().includes(keyword))
})

const selectedOrg = computed(
  () => visibleOrgs.value.find((org) => org.id === selectedOrgId.value) ?? null,
)

const deptNameMap = computed(() => {
  const map = new Map<string, string>()
  departments.value.forEach((dept) => map.set(dept.id, dept.name))
  return map
})

const filteredDepts = computed(() => {
  const keyword = deptSearch.value.trim().toLowerCase()
  if (!keyword) return departments.value
  return departments.value.filter((dept) => dept.name.toLowerCase().includes(keyword))
})

const orgPanelTitle = computed(() => (isSuperAdmin.value ? '组织列表' : '当前组织'))
const orgContextLabel = computed(() => (isSuperAdmin.value ? '当前选中组织' : '当前组织'))
const visibleOrgCountLabel = computed(() => `${visibleOrgs.value.length} 个组织`)
const departmentCountLabel = computed(() => `${departments.value.length} 个部门`)

function resolveNextSelectedOrg(preferredId?: string | null) {
  if (preferredId && visibleOrgs.value.some((org) => org.id === preferredId)) {
    return preferredId
  }

  const currentOrgId = auth.user?.org_id
  if (currentOrgId && visibleOrgs.value.some((org) => org.id === currentOrgId)) {
    return currentOrgId
  }

  return visibleOrgs.value[0]?.id ?? null
}

async function loadDepts(orgId: string) {
  deptLoading.value = true
  try {
    departments.value = await listDepartments(orgId)
  } finally {
    deptLoading.value = false
  }
}

async function selectOrg(orgId: string) {
  if (!visibleOrgs.value.some((org) => org.id === orgId)) return
  selectedOrgId.value = orgId
  deptSearch.value = ''
  await loadDepts(orgId)
}

async function loadOrgs(preferredId?: string | null) {
  orgs.value = await listOrgs()

  const nextOrgId = resolveNextSelectedOrg(preferredId)
  selectedOrgId.value = nextOrgId

  if (!nextOrgId) {
    departments.value = []
    return
  }

  await loadDepts(nextOrgId)
}

const deptColumns: DataTableColumns<DepartmentResponse> = [
  {
    title: '部门名称',
    key: 'name',
    ellipsis: { tooltip: true },
    sorter: (a, b) => a.name.localeCompare(b.name),
  },
  {
    title: '上级部门',
    key: 'parent_id',
    width: 150,
    render: (row) => {
      if (!row.parent_id) return '根部门'
      return deptNameMap.value.get(row.parent_id) ?? row.parent_id
    },
  },
  {
    title: '排序',
    key: 'sort_order',
    width: 90,
    sorter: (a, b) => a.sort_order - b.sort_order,
  },
  {
    title: '创建时间',
    key: 'created_at',
    width: 180,
    render: (row) => formatDate(row.created_at),
    sorter: (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
  },
  {
    title: '操作',
    key: 'actions',
    width: 100,
    render: (row) =>
      h(
        NButton,
        {
          size: 'small',
          type: 'error',
          onClick: () => handleDeleteDept(row.id, row.name),
        },
        () => '删除',
      ),
  },
]

function handleDeleteOrg(id: string, name: string) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除组织「${name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deleteOrg(id)
        message.success('已删除')
        await loadOrgs(selectedOrgId.value === id ? null : selectedOrgId.value)
      } catch {
        message.error('删除失败')
      }
    },
  })
}

function handleDeleteDept(id: string, name: string) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除部门「${name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deleteDepartment(id)
        message.success('已删除')
        if (selectedOrgId.value) await loadDepts(selectedOrgId.value)
      } catch {
        message.error('删除失败')
      }
    },
  })
}

async function handleCreateOrg() {
  if (!newOrgName.value.trim()) {
    message.warning('请输入组织名称')
    return
  }
  createLoading.value = true
  try {
    const created = await createOrg({ name: newOrgName.value.trim() })
    message.success('创建成功')
    showOrgModal.value = false
    newOrgName.value = ''
    await loadOrgs(created.id)
  } catch {
    message.error('创建失败')
  } finally {
    createLoading.value = false
  }
}

async function handleCreateDept() {
  if (!newDeptName.value.trim() || !selectedOrgId.value) {
    message.warning('请选择组织并输入部门名称')
    return
  }
  createLoading.value = true
  try {
    await createDepartment(selectedOrgId.value, { name: newDeptName.value.trim() })
    message.success('创建成功')
    showDeptModal.value = false
    newDeptName.value = ''
    await loadDepts(selectedOrgId.value)
  } catch {
    message.error('创建失败')
  } finally {
    createLoading.value = false
  }
}

function onOrgModalShow(show: boolean) {
  showOrgModal.value = show
  if (!show) newOrgName.value = ''
}

function onDeptModalShow(show: boolean) {
  showDeptModal.value = show
  if (!show) newDeptName.value = ''
}

onMounted(async () => {
  loading.value = true
  try {
    await loadOrgs()
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="space-y-6">
    <BreadcrumbNav :items="breadcrumbItems" />

    <NSpin :show="loading">
      <div class="grid gap-6 xl:grid-cols-[320px_minmax(0,1fr)]">
        <NCard :title="orgPanelTitle">
          <template #header-extra>
            <NTag size="small" :bordered="false">{{ visibleOrgCountLabel }}</NTag>
          </template>

          <div class="space-y-4">
            <div v-if="isSuperAdmin" class="flex flex-wrap items-center gap-3">
              <NInput
                v-model:value="orgSearch"
                placeholder="搜索组织名称"
                clearable
                style="max-width: 220px"
              />
              <NButton type="primary" @click="showOrgModal = true">新增组织</NButton>
            </div>

            <div
              v-else
              class="rounded-lg border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-700"
            >
              当前账号只展示所属组织，部门管理会始终作用于这个组织。
            </div>

            <NEmpty
              v-if="filteredOrgs.length === 0"
              :description="isSuperAdmin ? '暂无组织' : '当前账号未关联组织'"
            />

            <div v-else class="space-y-3">
              <div
                v-for="org in filteredOrgs"
                :key="org.id"
                class="cursor-pointer rounded-xl border p-4 transition"
                :class="
                  selectedOrgId === org.id
                    ? 'border-blue-500 bg-blue-50 shadow-sm'
                    : 'border-gray-200 bg-white hover:border-gray-300'
                "
                @click="selectOrg(org.id)"
              >
                <div class="flex items-start justify-between gap-3">
                  <div class="min-w-0">
                    <div class="truncate font-medium text-gray-900">{{ org.name }}</div>
                    <div class="mt-1 text-xs text-gray-500">创建于 {{ formatDate(org.created_at) }}</div>
                  </div>

                  <div class="flex items-center gap-2">
                    <NTag size="small" :bordered="false">{{ org.plan || 'free' }}</NTag>
                    <NButton
                      v-if="isSuperAdmin"
                      text
                      type="error"
                      size="tiny"
                      @click.stop="handleDeleteOrg(org.id, org.name)"
                    >
                      删除
                    </NButton>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </NCard>

        <div class="space-y-4">
          <NCard v-if="selectedOrg">
            <div class="flex flex-wrap items-start justify-between gap-4">
              <div class="min-w-0">
                <div class="text-xs font-medium uppercase tracking-[0.12em] text-gray-400">
                  {{ orgContextLabel }}
                </div>
                <div class="mt-2 text-2xl font-semibold text-gray-900">
                  {{ selectedOrg.name }}
                </div>
                <p class="mt-2 text-sm text-gray-500">
                  当前部门列表展示的是组织「{{ selectedOrg.name }}」下的全部部门，新增和删除操作也会作用于该组织。
                </p>
              </div>

              <div class="flex flex-wrap gap-2">
                <NTag size="small" :bordered="false">{{ selectedOrg.plan || 'free' }}</NTag>
                <NTag size="small" type="info" :bordered="false">{{ departmentCountLabel }}</NTag>
                <NTag size="small" type="default" :bordered="false">
                  创建于 {{ formatDate(selectedOrg.created_at) }}
                </NTag>
              </div>
            </div>
          </NCard>

          <NCard>
            <template #header>
              <div class="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div class="font-medium text-gray-900">部门列表</div>
                  <div v-if="selectedOrg" class="text-sm text-gray-500">
                    {{ selectedOrg.name }} 的全部部门
                  </div>
                </div>

                <div class="flex flex-wrap items-center gap-3">
                  <NInput
                    v-model:value="deptSearch"
                    placeholder="搜索部门名称"
                    clearable
                    style="max-width: 240px"
                  />
                  <NButton
                    type="primary"
                    :disabled="!selectedOrgId"
                    @click="showDeptModal = true"
                  >
                    新增部门
                  </NButton>
                </div>
              </div>
            </template>

            <NEmpty v-if="!selectedOrg" description="请先选择组织" />

            <NSpin v-else :show="deptLoading">
              <NEmpty
                v-if="filteredDepts.length === 0"
                :description="deptSearch ? '没有匹配的部门' : `${selectedOrg.name} 下暂无部门`"
              />

              <NDataTable
                v-else
                :columns="deptColumns"
                :data="filteredDepts"
                :row-key="(row) => row.id"
              />
            </NSpin>
          </NCard>
        </div>
      </div>
    </NSpin>

    <NModal
      :show="showOrgModal"
      title="新增组织"
      preset="card"
      style="width: 400px"
      @update:show="onOrgModalShow"
    >
      <NForm label-placement="top">
        <NFormItem label="组织名称">
          <NInput v-model:value="newOrgName" placeholder="请输入组织名称" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreateOrg">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <NModal
      :show="showDeptModal"
      :title="selectedOrg ? `新增部门 · ${selectedOrg.name}` : '新增部门'"
      preset="card"
      style="width: 400px"
      @update:show="onDeptModalShow"
    >
      <NForm label-placement="top">
        <NFormItem label="所属组织">
          <NInput :value="selectedOrg?.name ?? ''" readonly />
        </NFormItem>
        <NFormItem label="部门名称">
          <NInput v-model:value="newDeptName" placeholder="请输入部门名称" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreateDept">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>
