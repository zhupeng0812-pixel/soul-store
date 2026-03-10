<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed, h } from 'vue'
import { useRouter } from 'vue-router'
import { NDataTable, NButton, NSpace, NInput, NTag, NSpin, useMessage, useDialog } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listEcs, deleteEcs } from '../../api/ecs'
import { getEcsStats } from '../../api/monitoring'
import type { EcsListResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import { getEcsStatusTagType, inferEcsStatusFromStats } from './ecsStatus'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const list = ref<EcsListResponse[]>([])
const loading = ref(true)
const search = ref('')
const syncingStatuses = ref(false)
let pollTimer: number | null = null

const ECS_LIST_POLL_INTERVAL_MS = 60_000

const breadcrumbItems = [{ label: '总览', path: '/' }, { label: 'ECS 资源池' }]

const filteredList = computed(() =>
  list.value.filter(
    (s) =>
      !search.value ||
      s.name.toLowerCase().includes(search.value.toLowerCase())
  )
)

const columns: DataTableColumns<EcsListResponse> = [
  {
    title: '名称',
    key: 'name',
    ellipsis: { tooltip: true },
    sorter: (a, b) => a.name.localeCompare(b.name),
    render: (r) =>
      h(
        'span',
        {
          class: 'cursor-pointer text-blue-600 hover:underline',
          onClick: () => router.push(`/ecs/${r.id}`),
        },
        r.name
      ),
  },
  { title: '云服务商', key: 'provider', width: 90 },
  { title: '地域', key: 'region', width: 120 },
  {
    title: 'IP',
    key: 'network',
    width: 130,
    render: (r) => (r.network?.public_ip as string) ?? '—',
  },
  {
    title: '状态',
    key: 'status',
    width: 90,
    render: (r) => {
      const type = getEcsStatusTagType(r.status)
      return h(NTag, { type, size: 'small' }, () => r.status)
    },
  },
  {
    title: '壳状态',
    key: 'shell_id',
    width: 100,
    render: (r) => {
      if (r.shell_id) {
        return h(
          NTag,
          { type: 'success', size: 'small' },
          () =>
            h(
              'span',
              {
                class: 'cursor-pointer hover:underline',
                onClick: (e: Event) => {
                  e.stopPropagation()
                  router.push(`/shells/${r.shell_id}`)
                },
              },
              '已注册'
            )
        )
      }
      return h(NTag, { type: 'default', size: 'small' }, () => '未注册')
    },
  },
  {
    title: '创建时间',
    key: 'created_at',
    width: 180,
    render: (r) => formatDate(r.created_at),
  },
  {
    title: '操作',
    key: 'actions',
    width: 200,
    render: (r) =>
      h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'small', onClick: () => router.push(`/ecs/${r.id}`) }, () => '详情'),
          h(NButton, { size: 'small', onClick: () => handleDelete(r.id, r.name) }, () => '删除'),
        ],
      }),
  },
]

function handleDelete(id: string, name: string) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除 ECS「${name}」吗？仅删除记录，不操作云资源。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteEcs(id)
        .then(() => {
          message.success('已删除')
          list.value = list.value.filter((x) => x.id !== id)
        })
        .catch((e: { response?: { data?: { detail?: string } } }) =>
          message.error(e.response?.data?.detail ?? '删除失败')
        )
    },
  })
}

async function loadList(showLoading = false) {
  if (showLoading) loading.value = true
  try {
    const nextList = await listEcs()
    const previousById = new Map(list.value.map((item) => [item.id, item]))
    list.value = nextList.map((item) => ({
      ...item,
      status: previousById.get(item.id)?.status ?? item.status,
    }))
  } catch {
    if (showLoading) {
      message.error('加载 ECS 列表失败')
    }
  } finally {
    if (showLoading) loading.value = false
  }
}

async function syncLiveStatuses(forceRefresh = false) {
  if (syncingStatuses.value || list.value.length === 0) return
  syncingStatuses.value = true
  try {
    const snapshot = list.value.map((item) => ({ id: item.id }))
    const results = await Promise.allSettled(
      snapshot.map((item) => getEcsStats(item.id, forceRefresh)),
    )
    const nextStatusById = new Map<string, string>()
    results.forEach((result, index) => {
      if (result.status !== 'fulfilled') return
      nextStatusById.set(
        snapshot[index]!.id,
        inferEcsStatusFromStats(result.value),
      )
    })
    if (!nextStatusById.size) return
    list.value = list.value.map((item) => {
      const nextStatus = nextStatusById.get(item.id)
      return nextStatus ? { ...item, status: nextStatus } : item
    })
  } finally {
    syncingStatuses.value = false
  }
}

async function refreshListAndStatuses(showLoading = false, forceStatusRefresh = false) {
  await loadList(showLoading)
  await syncLiveStatuses(forceStatusRefresh)
}

function stopPolling() {
  if (pollTimer !== null) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

function handleVisibilityChange() {
  if (document.visibilityState === 'visible') {
    refreshListAndStatuses(false, true).catch(() => {})
  }
}

function startPolling() {
  stopPolling()
  pollTimer = window.setInterval(() => {
    if (document.visibilityState !== 'visible') return
    refreshListAndStatuses(false, true).catch(() => {})
  }, ECS_LIST_POLL_INTERVAL_MS)
}

onMounted(async () => {
  await refreshListAndStatuses(true, true)
  startPolling()
  document.addEventListener('visibilitychange', handleVisibilityChange)
})

onUnmounted(() => {
  stopPolling()
  document.removeEventListener('visibilitychange', handleVisibilityChange)
})
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <div class="flex items-center justify-between">
      <NInput
        v-model:value="search"
        placeholder="搜索名称"
        clearable
        style="max-width: 240px"
      />
      <NButton type="primary" @click="router.push('/ecs/create')">创建 ECS</NButton>
    </div>
    <NSpin :show="loading">
      <NDataTable :columns="columns" :data="filteredList" :row-key="(r) => r.id" />
    </NSpin>
  </div>
</template>
