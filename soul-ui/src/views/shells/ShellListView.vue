<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, h, computed } from 'vue'
import { useRouter } from 'vue-router'
import { NDataTable, NButton, NSpace, NInput, NTag, NSpin, useMessage, useDialog } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listShells, deleteShell } from '../../api/shells'
import type { ShellListResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const list = ref<ShellListResponse[]>([])
const totalShells = ref(0)
const loading = ref(true)
const search = ref('')
const currentPage = ref(1)
const pageSize = ref(20)
let searchTimer: ReturnType<typeof setTimeout> | null = null

const breadcrumbItems = [{ label: '总览', path: '/' }, { label: '壳列表' }]
const pagination = computed(() => ({
  page: currentPage.value,
  pageSize: pageSize.value,
  itemCount: totalShells.value,
  showSizePicker: true,
  pageSizes: [20, 50, 100],
  prefix: (info: {
    startIndex: number
    endIndex: number
    page: number
    pageSize: number
    pageCount: number
    itemCount?: number
  }) => `共 ${info.itemCount ?? totalShells.value} 条`,
  onChange: handlePageChange,
  onUpdatePageSize: handlePageSizeChange,
}))

const columns: DataTableColumns<ShellListResponse> = [
  {
    title: '名称',
    key: 'name',
    ellipsis: { tooltip: true },
    sorter: (a, b) => a.name.localeCompare(b.name),
    render: (r) =>
      h(
        'span',
        { class: 'cursor-pointer text-blue-600 hover:underline', onClick: () => router.push(`/shells/${r.id}`) },
        r.name
      ),
  },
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
  dialog.warning({
    title: '确认注销',
    content: `确定要注销壳「${name}」吗？此操作不可恢复。`,
    positiveText: '确认注销',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteShell(id)
        .then(() => {
          message.success('已注销')
          load()
        })
        .catch(() => message.error('注销失败'))
    },
  })
}

async function load() {
  loading.value = true
  try {
    const offset = (currentPage.value - 1) * pageSize.value
    const keyword = search.value.trim()
    const response = await listShells({
      limit: pageSize.value,
      offset,
      search: keyword || undefined,
    })
    const maxPage = Math.max(1, Math.ceil(response.total / pageSize.value))
    if (currentPage.value > maxPage) {
      currentPage.value = maxPage
      await load()
      return
    }
    list.value = response.items
    totalShells.value = response.total
  } finally {
    loading.value = false
  }
}

function handlePageChange(page: number) {
  if (page === currentPage.value) return
  currentPage.value = page
  load()
}

function handlePageSizeChange(size: number) {
  if (size === pageSize.value && currentPage.value === 1) return
  pageSize.value = size
  currentPage.value = 1
  load()
}

function handleSearchInput() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    currentPage.value = 1
    load()
  }, 300)
}

onBeforeUnmount(() => {
  if (searchTimer) clearTimeout(searchTimer)
})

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
          @update:value="handleSearchInput"
        />
      </div>
      <NButton type="primary" disabled title="壳由 Soul-Agent 注册">新增（Agent 注册）</NButton>
    </div>
    <NSpin :show="loading">
      <NDataTable
        :columns="columns"
        :data="list"
        :pagination="pagination"
        remote
        :row-key="(r) => r.id"
      />
    </NSpin>
  </div>
</template>
