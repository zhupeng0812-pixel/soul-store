<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, computed, h } from 'vue'
import { useRouter } from 'vue-router'
import { NDataTable, NButton, NSpace, NInput, NTag, NSpin, useMessage, useDialog } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listOpenClawInstances } from '../../api/openclaw'
import { deleteShell } from '../../api/shells'
import { useAuthStore } from '../../stores/auth'
import type { OpenClawInstanceListResponse } from '../../types'
import { formatDate } from '../../utils/format'
import { canManageOpenClaw } from '../../utils/permission'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import {
  canChatWithOpenClawInstance,
  getOpenClawChatStatusLabel,
  getOpenClawPrimaryBlocker,
  getOpenClawSourceLabel,
} from './openclawLocalManual'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const auth = useAuthStore()
const list = ref<OpenClawInstanceListResponse[]>([])
const totalInstances = ref(0)
const loading = ref(true)
const search = ref('')
const currentPage = ref(1)
const pageSize = ref(20)
const canManageInstance = computed(() => canManageOpenClaw(auth.user))
let searchTimer: ReturnType<typeof setTimeout> | null = null

const breadcrumbItems = [{ label: '总览', path: '/' }, { label: 'OpenClaw 实例' }]
const pagination = computed(() => ({
  page: currentPage.value,
  pageSize: pageSize.value,
  itemCount: totalInstances.value,
  showSizePicker: true,
  pageSizes: [20, 50, 100],
  prefix: (info: {
    startIndex: number
    endIndex: number
    page: number
    pageSize: number
    pageCount: number
    itemCount?: number
  }) => `共 ${info.itemCount ?? totalInstances.value} 条`,
  onChange: handlePageChange,
  onUpdatePageSize: handlePageSizeChange,
}))

function deployStatusType(status: string): 'success' | 'error' | 'warning' | 'info' | 'default' {
  if (status === 'online') return 'success'
  if (status === 'needs_redeploy') return 'warning'
  if (status === 'deployed' || status === 'connecting') return 'info'
  if (status === 'deploying' || status === 'configuring') return 'warning'
  if (status === 'failed') return 'error'
  return 'default'
}

const deployStatusLabel: Record<string, string> = {
  pending: '未部署',
  configuring: '配置中',
  deploying: '部署中',
  deployed: '已部署',
  connecting: '连接中',
  online: '在线',
  needs_redeploy: '待重部署',
  failed: '失败',
  stopped: '已停止',
}

const columns: DataTableColumns<OpenClawInstanceListResponse> = [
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
          onClick: () => router.push(`/openclaw/${r.id}`),
        },
        r.name,
      ),
  },
  {
    title: '来源',
    key: 'source',
    width: 100,
    render: (r) =>
      h(
        NTag,
        { type: r.ecs_id ? 'success' : 'warning', size: 'small' },
        () => getOpenClawSourceLabel(undefined, r.ecs_id),
      ),
  },
  {
    title: '镜像',
    key: 'image_name',
    width: 180,
    ellipsis: { tooltip: true },
    render: (r) => (r.ecs_id ? (r.image_name || r.image_ref || '—') : '—'),
  },
  {
    title: '模型',
    key: 'model_name',
    width: 200,
    ellipsis: { tooltip: true },
    render: (r) => (r.ecs_id ? (r.model_name || '—') : '本机自管'),
  },
  {
    title: '部署状态',
    key: 'deploy_status',
    width: 110,
    render: (r) =>
      h(NTag, { type: deployStatusType(r.deploy_status), size: 'small' }, () => deployStatusLabel[r.deploy_status] || r.deploy_status),
  },
  {
    title: '聊天状态',
    key: 'chat_ready',
    width: 180,
    render: (r) => {
      const ready = canChatWithOpenClawInstance(r)
      const primaryBlocker = getOpenClawPrimaryBlocker(r.chat_ready_blockers)
      return h(
        NTag,
        { type: ready ? 'success' : (primaryBlocker ? 'warning' : 'default'), size: 'small' },
        () => getOpenClawChatStatusLabel(r),
      )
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
        default: () => {
          const actions = [
            h(
              NButton,
              { size: 'small', onClick: () => router.push(`/openclaw/${r.id}`) },
              () => '详情',
            ),
            h(
              NButton,
              { size: 'small', onClick: () => router.push(`/chat/${r.id}`) },
              () => '聊天',
            ),
          ]
          if (canManageInstance.value) {
            actions.push(
              h(
                NButton,
                { size: 'small', onClick: () => handleDelete(r.id, r.name) },
                () => '删除',
              ),
            )
          }
          return actions
        },
      }),
  },
]

function handleDelete(id: string, name: string) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除 OpenClaw 实例「${name}」吗？将同时停止运行中的容器。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteShell(id)
        .then(() => {
          message.success('已删除')
          load()
        })
        .catch((e: { response?: { data?: { detail?: string } } }) =>
          message.error(e.response?.data?.detail ?? '删除失败'),
        )
    },
  })
}

async function load() {
  loading.value = true
  try {
    const offset = (currentPage.value - 1) * pageSize.value
    const keyword = search.value.trim()
    const response = await listOpenClawInstances({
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
    totalInstances.value = response.total
  } catch {
    message.error('加载实例列表失败')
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
      <NInput
        v-model:value="search"
        placeholder="搜索名称"
        clearable
        style="max-width: 240px"
        @update:value="handleSearchInput"
      />
      <NButton v-if="canManageInstance" type="primary" @click="router.push('/openclaw/create')">
        创建实例
      </NButton>
    </div>
    <NSpin :show="loading">
      <NDataTable
        :columns="columns"
        :data="list"
        :pagination="pagination"
        remote
        :row-key="(r: OpenClawInstanceListResponse) => r.id"
      />
    </NSpin>
  </div>
</template>
