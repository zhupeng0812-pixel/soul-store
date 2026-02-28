<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { NDataTable, NSpin } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listRoles } from '../../api/roles'
import type { RoleListResponse } from '../../types'
import { formatDate } from '../../utils/format'

const list = ref<RoleListResponse[]>([])
const loading = ref(true)

const columns: DataTableColumns<RoleListResponse> = [
  { title: '标识', key: 'name' },
  { title: '显示名', key: 'display_name' },
  {
    title: '内置',
    key: 'is_builtin',
    width: 80,
    render: (r) => (r.is_builtin ? '是' : '否'),
  },
  { title: '创建时间', key: 'created_at', width: 180, render: (r) => formatDate(r.created_at) },
]

async function load() {
  loading.value = true
  try {
    list.value = await listRoles()
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-2xl font-semibold text-gray-800">角色权限</h1>
    <NSpin :show="loading">
      <NDataTable :columns="columns" :data="list" :row-key="(r) => r.id" />
    </NSpin>
  </div>
</template>
