<script setup lang="ts">
import { ref, onMounted, computed, h } from 'vue'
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

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const auth = useAuthStore()
const list = ref<OpenClawInstanceListResponse[]>([])
const loading = ref(true)
const search = ref('')
const canManageInstance = computed(() => canManageOpenClaw(auth.user))

const breadcrumbItems = [{ label: '总览', path: '/' }, { label: 'OpenClaw 实例' }]

const filteredList = computed(() =>
  list.value.filter(
    (s) =>
      !search.value ||
      s.name.toLowerCase().includes(search.value.toLowerCase()),
  ),
)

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
    title: '镜像',
    key: 'image_name',
    width: 180,
    ellipsis: { tooltip: true },
    render: (r) => r.image_name || r.image_ref || '—',
  },
  {
    title: '模型',
    key: 'model_name',
    width: 200,
    ellipsis: { tooltip: true },
    render: (r) => r.model_name || '—',
  },
  {
    title: '部署状态',
    key: 'deploy_status',
    width: 110,
    render: (r) =>
      h(NTag, { type: deployStatusType(r.deploy_status), size: 'small' }, () => deployStatusLabel[r.deploy_status] || r.deploy_status),
  },
  {
    title: 'Bridge',
    key: 'bridge_connected',
    width: 90,
    render: (r) =>
      h(
        NTag,
        { type: r.bridge_connected ? 'success' : 'default', size: 'small' },
        () => (r.bridge_connected ? '在线' : '离线'),
      ),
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
          list.value = list.value.filter((x) => x.id !== id)
        })
        .catch((e: { response?: { data?: { detail?: string } } }) =>
          message.error(e.response?.data?.detail ?? '删除失败'),
        )
    },
  })
}

onMounted(async () => {
  loading.value = true
  try {
    list.value = await listOpenClawInstances()
  } catch {
    message.error('加载实例列表失败')
  } finally {
    loading.value = false
  }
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
      <NButton v-if="canManageInstance" type="primary" @click="router.push('/openclaw/create')">
        创建实例
      </NButton>
    </div>
    <NSpin :show="loading">
      <NDataTable :columns="columns" :data="filteredList" :row-key="(r: OpenClawInstanceListResponse) => r.id" />
    </NSpin>
  </div>
</template>
