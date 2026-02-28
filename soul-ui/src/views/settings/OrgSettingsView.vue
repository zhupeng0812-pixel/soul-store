<script setup lang="ts">
import { ref, onMounted, h, computed } from 'vue'
import { NDataTable, NButton, NInput, NSpin, NModal, NForm, NFormItem, useMessage, useDialog } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listOrgs, listDepartments, createOrg, createDepartment, deleteOrg, deleteDepartment } from '../../api/orgs'
import type { OrgListResponse, DepartmentResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()
const dialog = useDialog()
const orgs = ref<OrgListResponse[]>([])
const departments = ref<DepartmentResponse[]>([])
const loading = ref(true)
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

const filteredOrgs = computed(() =>
  orgs.value.filter((o) => !orgSearch.value || o.name.toLowerCase().includes(orgSearch.value.toLowerCase()))
)
const filteredDepts = computed(() =>
  departments.value.filter((d) => !deptSearch.value || d.name.toLowerCase().includes(deptSearch.value.toLowerCase()))
)

const orgColumns: DataTableColumns<OrgListResponse> = [
  { title: '名称', key: 'name', ellipsis: { tooltip: true }, sorter: (a, b) => a.name.localeCompare(b.name) },
  { title: '计划', key: 'plan', width: 100 },
  {
    title: '创建时间',
    key: 'created_at',
    width: 180,
    render: (r) => formatDate(r.created_at),
    sorter: (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
  },
  {
    title: '操作',
    key: 'actions',
    width: 100,
    render: (r) =>
      h(NButton, { size: 'small', type: 'error', onClick: () => handleDeleteOrg(r.id, r.name) }, () => '删除'),
  },
]

const deptColumns: DataTableColumns<DepartmentResponse> = [
  { title: '部门名称', key: 'name', ellipsis: { tooltip: true }, sorter: (a, b) => a.name.localeCompare(b.name) },
  { title: '排序', key: 'sort_order', width: 80 },
  {
    title: '创建时间',
    key: 'created_at',
    width: 180,
    render: (r) => formatDate(r.created_at),
    sorter: (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
  },
  {
    title: '操作',
    key: 'actions',
    width: 100,
    render: (r) =>
      h(NButton, { size: 'small', type: 'error', onClick: () => handleDeleteDept(r.id, r.name) }, () => '删除'),
  },
]

async function loadOrgs() {
  orgs.value = await listOrgs()
  if (orgs.value.length && orgs.value[0]) {
    selectedOrgId.value = orgs.value[0].id
    await loadDepts(orgs.value[0].id)
  } else {
    selectedOrgId.value = null
    departments.value = []
  }
}

async function loadDepts(orgId: string) {
  departments.value = await listDepartments(orgId)
}

function handleDeleteOrg(id: string, name: string) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除组织「${name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteOrg(id)
        .then(() => {
          message.success('已删除')
          loadOrgs()
        })
        .catch(() => message.error('删除失败'))
    },
  })
}

function handleDeleteDept(id: string, name: string) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除部门「${name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteDepartment(id)
        .then(() => {
          message.success('已删除')
          if (selectedOrgId.value) loadDepts(selectedOrgId.value)
        })
        .catch(() => message.error('删除失败'))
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
    await createOrg({ name: newOrgName.value.trim() })
    message.success('创建成功')
    showOrgModal.value = false
    newOrgName.value = ''
    await loadOrgs()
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

function onOrgModalShow(v: boolean) {
  showOrgModal.value = v
  if (!v) newOrgName.value = ''
}
function onDeptModalShow(v: boolean) {
  showDeptModal.value = v
  if (!v) newDeptName.value = ''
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
      <NCard title="组织列表">
        <div class="mb-4 flex flex-wrap items-center gap-4">
          <NInput
            v-model:value="orgSearch"
            placeholder="搜索组织名称"
            clearable
            style="max-width: 240px"
          />
          <NButton type="primary" @click="showOrgModal = true">新增组织</NButton>
        </div>
        <NDataTable :columns="orgColumns" :data="filteredOrgs" :row-key="(r) => r.id" />
      </NCard>

      <NCard class="mt-6" title="部门列表">
        <div class="mb-4 flex flex-wrap items-center gap-4">
          <NInput
            v-model:value="deptSearch"
            placeholder="搜索部门名称"
            clearable
            style="max-width: 240px"
          />
          <NButton type="primary" :disabled="!selectedOrgId" @click="showDeptModal = true">新增部门</NButton>
        </div>
        <NDataTable :columns="deptColumns" :data="filteredDepts" :row-key="(r) => r.id" />
      </NCard>
    </NSpin>

    <NModal :show="showOrgModal" title="新增组织" preset="card" style="width: 400px" @update:show="onOrgModalShow">
      <NForm label-placement="top">
        <NFormItem label="组织名称">
          <NInput v-model:value="newOrgName" placeholder="请输入" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreateOrg">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <NModal :show="showDeptModal" title="新增部门" preset="card" style="width: 400px" @update:show="onDeptModalShow">
      <NForm label-placement="top">
        <NFormItem label="部门名称">
          <NInput v-model:value="newDeptName" placeholder="请输入" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreateDept">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>
