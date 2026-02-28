<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { NDataTable, NButton, NInput, NSpin, NModal, NForm, NFormItem, useMessage } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listRoles, createRole } from '../../api/roles'
import type { RoleListResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()
const list = ref<RoleListResponse[]>([])
const loading = ref(true)
const search = ref('')
const showCreate = ref(false)
const createLoading = ref(false)
const form = ref({ name: '', display_name: '', description: '' })

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '角色权限' },
]

const filteredList = computed(() =>
  list.value.filter(
    (r) =>
      !search.value ||
      r.name.toLowerCase().includes(search.value.toLowerCase()) ||
      (r.display_name && r.display_name.toLowerCase().includes(search.value.toLowerCase()))
  )
)

const columns: DataTableColumns<RoleListResponse> = [
  { title: '标识', key: 'name', sorter: (a, b) => a.name.localeCompare(b.name) },
  { title: '显示名', key: 'display_name', sorter: (a, b) => (a.display_name || '').localeCompare(b.display_name || '') },
  { title: '内置', key: 'is_builtin', width: 80, render: (r) => (r.is_builtin ? '是' : '否') },
  {
    title: '创建时间',
    key: 'created_at',
    width: 180,
    render: (r) => formatDate(r.created_at),
    sorter: (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
  },
]

async function load() {
  loading.value = true
  try {
    list.value = await listRoles()
  } finally {
    loading.value = false
  }
}

async function handleCreate() {
  if (!form.value.name.trim() || !form.value.display_name.trim()) {
    message.warning('请输入标识和显示名')
    return
  }
  createLoading.value = true
  try {
    await createRole({
      name: form.value.name.trim(),
      display_name: form.value.display_name.trim(),
      description: form.value.description.trim() || '',
      permissions: [],
    })
    message.success('创建成功')
    showCreate.value = false
    form.value = { name: '', display_name: '', description: '' }
    await load()
  } catch {
    message.error('创建失败')
  } finally {
    createLoading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <div class="flex items-center justify-between">
      <NButton type="primary" @click="showCreate = true">新增</NButton>
    </div>
    <div class="flex gap-4">
      <NInput
        v-model:value="search"
        placeholder="搜索角色"
        clearable
        style="max-width: 240px"
      />
    </div>
    <NSpin :show="loading">
      <NDataTable :columns="columns" :data="filteredList" :row-key="(r) => r.id" />
    </NSpin>

    <NModal :show="showCreate" title="新增角色" @update:show="(v: boolean) => { showCreate = v }">
      <NForm label-placement="top">
        <NFormItem label="标识" required>
          <NInput v-model:value="form.name" placeholder="如 custom-role" />
        </NFormItem>
        <NFormItem label="显示名" required>
          <NInput v-model:value="form.display_name" placeholder="如 自定义角色" />
        </NFormItem>
        <NFormItem label="描述">
          <NInput v-model:value="form.description" type="textarea" placeholder="可选" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreate">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>
