<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NDataTable, NButton, NSpace, NTag, NSpin, useMessage } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { h } from 'vue'
import { listShells, deleteShell } from '../../api/shells'
import type { ShellListResponse } from '../../types'
import { formatDate } from '../../utils/format'

const router = useRouter()
const message = useMessage()
const list = ref<ShellListResponse[]>([])
const loading = ref(true)

const columns: DataTableColumns<ShellListResponse> = [
  { title: '名称', key: 'name', ellipsis: { tooltip: true } },
  { title: '类型', key: 'agent_type', width: 100 },
  {
    title: '状态',
    key: 'health',
    width: 100,
    render: (r) => {
      const status = (r.health?.status as string) ?? 'unknown'
      const type = status === 'online' ? 'success' : 'default'
      return h(NTag, { type, size: 'small' }, () => status)
    },
  },
  { title: '创建时间', key: 'created_at', width: 180, render: (r) => formatDate(r.created_at) },
  {
    title: '操作',
    key: 'actions',
    width: 200,
    render: (r) =>
      h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'small', onClick: () => router.push(`/shells/${r.id}`) }, () => '详情'),
          h(NButton, { size: 'small', onClick: () => router.push(`/shells/${r.id}/files`) }, () => '文件'),
          h(NButton, { size: 'small', type: 'error', onClick: () => handleDelete(r.id, r.name) }, () => '注销'),
        ],
      }),
  },
]

function handleDelete(id: string, name: string) {
  if (!confirm(`确定注销壳「${name}」？`)) return
  deleteShell(id)
    .then(() => {
      message.success('已注销')
      list.value = list.value.filter((x) => x.id !== id)
    })
    .catch(() => message.error('注销失败'))
}

onMounted(async () => {
  loading.value = true
  try {
    list.value = await listShells()
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-2xl font-semibold text-gray-800">壳列表</h1>
    <NSpin :show="loading">
      <NDataTable :columns="columns" :data="list" :row-key="(r) => r.id" />
    </NSpin>
  </div>
</template>
