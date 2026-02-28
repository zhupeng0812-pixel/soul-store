<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { NDataTable, NButton, NSpin, useMessage } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { h } from 'vue'
import { listUsers, deleteUser } from '../../api/users'
import type { UserListResponse } from '../../types'
import { formatDate } from '../../utils/format'

const message = useMessage()
const list = ref<UserListResponse[]>([])
const loading = ref(true)

const columns: DataTableColumns<UserListResponse> = [
  { title: '用户名', key: 'username' },
  { title: '显示名', key: 'display_name' },
  { title: '类型', key: 'type', width: 100 },
  { title: '状态', key: 'status', width: 80 },
  { title: '创建时间', key: 'created_at', width: 180, render: (r) => formatDate(r.created_at) },
  {
    title: '操作',
    key: 'actions',
    width: 150,
    render: (r) =>
      h(NButton, { size: 'small', onClick: () => handleDelete(r.id, r.username) }, () => '删除'),
  },
]

function handleDelete(id: string, name: string) {
  if (!confirm(`确定删除用户「${name}」？`)) return
  deleteUser(id)
    .then(() => {
      message.success('已删除')
      load()
    })
    .catch(() => message.error('删除失败'))
}

async function load() {
  loading.value = true
  try {
    list.value = await listUsers({ limit: 100 })
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-2xl font-semibold text-gray-800">用户管理</h1>
    <NSpin :show="loading">
      <NDataTable :columns="columns" :data="list" :row-key="(r) => r.id" />
    </NSpin>
  </div>
</template>
