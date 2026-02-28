<script setup lang="ts">
import { ref, onMounted, h, computed } from 'vue'
import { useRouter } from 'vue-router'
import { NDataTable, NButton, NSpace, NInput, NSpin, useMessage, useDialog } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listSouls, deleteSoul } from '../../api/souls'
import type { SoulListResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const list = ref<SoulListResponse[]>([])
const loading = ref(true)
const search = ref('')

const breadcrumbItems = [{ label: '总览', path: '/' }, { label: '灵魂列表' }]

const filteredList = computed(() => {
  let data = list.value.filter((s) => !search.value || s.name.toLowerCase().includes(search.value.toLowerCase()))
  data = [...data].sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime())
  return data
})

const columns: DataTableColumns<SoulListResponse> = [
  {
    title: '名称',
    key: 'name',
    ellipsis: { tooltip: true },
    sorter: (a, b) => a.name.localeCompare(b.name),
    render: (r) =>
      h(
        'span',
        { class: 'cursor-pointer text-primary hover:underline', onClick: () => router.push(`/souls/${r.id}`) },
        r.name
      ),
  },
  { title: '版本', key: 'version', width: 80, sorter: (a, b) => a.version - b.version },
  {
    title: '创建时间',
    key: 'created_at',
    width: 180,
    render: (r) => formatDate(r.created_at),
    sorter: (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
  },
  {
    title: '更新时间',
    key: 'updated_at',
    width: 180,
    render: (r) => formatDate(r.updated_at),
    sorter: (a, b) => new Date(a.updated_at).getTime() - new Date(b.updated_at).getTime(),
  },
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
  dialog.warning({
    title: '确认删除',
    content: `确定要删除灵魂「${name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteSoul(id)
        .then(() => {
          message.success('已删除')
          load()
        })
        .catch((e) => message.error((e as Error).message || '删除失败'))
    },
  })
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
          placeholder="搜索名称"
          clearable
          style="max-width: 240px"
        />
      </div>
      <NButton type="primary" @click="router.push('/souls/create')">新增</NButton>
    </div>
    <NSpin :show="loading">
      <NDataTable
        :columns="columns"
        :data="filteredList"
        :row-key="(r) => r.id"
      />
    </NSpin>
  </div>
</template>
