<script setup lang="ts">
import { ref, onMounted, h } from 'vue'
import { useRouter } from 'vue-router'
import { NDataTable, NButton, NSpace, NInput, NSpin, useMessage } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listSouls, deleteSoul } from '../../api/souls'
import type { SoulListResponse } from '../../types'
import { formatDate } from '../../utils/format'

const router = useRouter()
const message = useMessage()
const list = ref<SoulListResponse[]>([])
const loading = ref(true)
const search = ref('')

const columns: DataTableColumns<SoulListResponse> = [
  { title: '名称', key: 'name', ellipsis: { tooltip: true } },
  { title: '版本', key: 'version', width: 80 },
  { title: '创建时间', key: 'created_at', width: 180, render: (r) => formatDate(r.created_at) },
  { title: '更新时间', key: 'updated_at', width: 180, render: (r) => formatDate(r.updated_at) },
  {
    title: '操作',
    key: 'actions',
    width: 220,
    render: (r) =>
      h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'small', onClick: () => router.push(`/souls/${r.id}`) }, () => '查看'),
          h(NButton, { size: 'small', onClick: () => handleDelete(r.id, r.name) }, () => '删除'),
        ],
      }),
  },
]

async function load() {
  loading.value = true
  try {
    list.value = await listSouls({ limit: 100, offset: 0 })
  } finally {
    loading.value = false
  }
}

function handleDelete(id: string, name: string) {
  if (!confirm(`确定删除灵魂「${name}」？`)) return
  deleteSoul(id)
    .then(() => {
      message.success('已删除')
      load()
    })
    .catch((e) => message.error((e as Error).message || '删除失败'))
}

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-semibold text-gray-800">灵魂列表</h1>
      <NButton type="primary" @click="router.push('/souls/create')">创建灵魂</NButton>
    </div>
    <div class="flex gap-4">
      <NInput
        v-model:value="search"
        placeholder="搜索名称"
        clearable
        style="max-width: 240px"
      />
    </div>
    <NSpin :show="loading">
      <NDataTable
        :columns="columns"
        :data="list.filter((s) => !search || s.name.includes(search))"
        :row-key="(r) => r.id"
      />
    </NSpin>
  </div>
</template>
