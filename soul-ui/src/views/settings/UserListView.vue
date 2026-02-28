<script setup lang="ts">
import { ref, onMounted, h, computed } from 'vue'
import { NDataTable, NButton, NInput, NSpin, NModal, NForm, NFormItem, useMessage, useDialog } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listUsers, createUser, deleteUser } from '../../api/users'
import type { UserListResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()
const dialog = useDialog()
const list = ref<UserListResponse[]>([])
const loading = ref(true)
const search = ref('')
const showCreate = ref(false)
const createLoading = ref(false)
const form = ref({ username: '', display_name: '', password: '' })

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '用户管理' },
]

const filteredList = computed(() =>
  list.value.filter(
    (u) =>
      !search.value ||
      u.username.toLowerCase().includes(search.value.toLowerCase()) ||
      (u.display_name && u.display_name.toLowerCase().includes(search.value.toLowerCase()))
  )
)

const columns: DataTableColumns<UserListResponse> = [
  { title: '用户名', key: 'username', sorter: (a, b) => a.username.localeCompare(b.username) },
  { title: '显示名', key: 'display_name', sorter: (a, b) => (a.display_name || '').localeCompare(b.display_name || '') },
  { title: '类型', key: 'type', width: 100 },
  { title: '状态', key: 'status', width: 80 },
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
    width: 150,
    render: (r) =>
      h(NButton, { size: 'small', onClick: () => handleDelete(r.id, r.username) }, () => '删除'),
  },
]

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
    list.value = await listUsers({ limit: 100 })
  } finally {
    loading.value = false
  }
}

async function handleCreate() {
  if (!form.value.username.trim() || !form.value.password) {
    message.warning('请输入用户名和密码')
    return
  }
  createLoading.value = true
  try {
    await createUser({
      username: form.value.username.trim(),
      display_name: form.value.display_name.trim() || form.value.username.trim(),
      password: form.value.password,
    })
    message.success('创建成功')
    showCreate.value = false
    form.value = { username: '', display_name: '', password: '' }
    await load()
  } catch (e: unknown) {
    message.error((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? '创建失败')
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
      <div class="flex gap-4">
        <NInput
          v-model:value="search"
          placeholder="搜索用户名或显示名"
          clearable
          style="max-width: 240px"
        />
      </div>
      <NButton type="primary" @click="showCreate = true">新增</NButton>
    </div>
    <NSpin :show="loading">
      <NDataTable :columns="columns" :data="filteredList" :row-key="(r) => r.id" />
    </NSpin>

    <NModal
      :show="showCreate"
      title="新增用户"
      preset="card"
      style="width: 420px"
      :mask-closable="false"
      @update:show="(v: boolean) => { showCreate = v }"
    >
      <NForm label-placement="top">
        <NFormItem label="用户名" required>
          <NInput v-model:value="form.username" placeholder="登录用户名" />
        </NFormItem>
        <NFormItem label="显示名">
          <NInput v-model:value="form.display_name" placeholder="可选" />
        </NFormItem>
        <NFormItem label="密码" required>
          <NInput v-model:value="form.password" type="password" placeholder="初始密码" show-password-on="click" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreate">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>
