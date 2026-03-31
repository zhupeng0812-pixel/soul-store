<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, h, computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  NButton,
  NDataTable,
  NInput,
  NModal,
  NRadio,
  NRadioGroup,
  NSpace,
  NSpin,
  useDialog,
  useMessage,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listSouls, deleteSoul } from '../../api/souls'
import { extractApiErrorMessage } from '../../api/client'
import { useAuthStore } from '../../stores/auth'
import type { SoulListResponse } from '../../types'
import { formatDate } from '../../utils/format'
import { canManageOpenClaw, isNormalUser } from '../../utils/permission'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const auth = useAuthStore()
const list = ref<SoulListResponse[]>([])
const totalSouls = ref(0)
const loading = ref(true)
const search = ref('')
const currentPage = ref(1)
const pageSize = ref(20)
const showDeployModal = ref(false)
const deploySoul = ref<SoulListResponse | null>(null)
const deployShellType = ref<'openclaw'>('openclaw')
const canDeployShell = computed(() => canManageOpenClaw(auth.user))
const canCreateSoul = computed(() => !isNormalUser(auth.user) || totalSouls.value === 0)
let searchTimer: ReturnType<typeof setTimeout> | null = null

const breadcrumbItems = [{ label: '总览', path: '/' }, { label: '灵魂列表' }]
const pagination = computed(() => ({
  page: currentPage.value,
  pageSize: pageSize.value,
  itemCount: totalSouls.value,
  showSizePicker: true,
  pageSizes: [20, 50, 100],
  prefix: (info: {
    startIndex: number
    endIndex: number
    page: number
    pageSize: number
    pageCount: number
    itemCount?: number
  }) => `共 ${info.itemCount ?? totalSouls.value} 条`,
  onChange: handlePageChange,
  onUpdatePageSize: handlePageSizeChange,
}))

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
    width: 320,
    render: (r) =>
      h(NSpace, null, {
        default: () => {
          const actions = [
            h(NButton, { size: 'small', onClick: () => router.push(`/souls/${r.id}`) }, () => '查看'),
          ]
          if (canDeployShell.value) {
            actions.push(
              h(NButton, { size: 'small', type: 'primary', ghost: true, onClick: () => openDeployModal(r) }, () => '部署 Shell'),
            )
          }
          actions.push(h(NButton, { size: 'small', onClick: () => handleDelete(r.id, r.name) }, () => '删除'))
          return actions
        },
      }),
  },
]

async function load() {
  loading.value = true
  try {
    const offset = (currentPage.value - 1) * pageSize.value
    const keyword = search.value.trim()
    const response = await listSouls({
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
    totalSouls.value = response.total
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

function openDeployModal(soul: SoulListResponse) {
  if (!canDeployShell.value) return
  deploySoul.value = soul
  deployShellType.value = 'openclaw'
  showDeployModal.value = true
}

function confirmDeployShell() {
  if (!deploySoul.value) return
  if (deployShellType.value === 'openclaw') {
    router.push({
      path: '/openclaw/create',
      query: {
        soul_id: deploySoul.value.id,
        soul_name: deploySoul.value.name,
        source: 'soul-list',
      },
    })
  }
  showDeployModal.value = false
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
        .catch((error) => message.error(extractApiErrorMessage(error, '删除失败')))
    },
  })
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
      <NButton v-if="canCreateSoul" type="primary" @click="router.push('/souls/create')">新增</NButton>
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

    <NModal v-if="canDeployShell" v-model:show="showDeployModal" preset="card" title="部署 Shell" style="width: 520px">
      <div class="space-y-4">
        <div class="text-sm text-gray-600">
          为灵魂
          <strong>{{ deploySoul?.name }}</strong>
          选择一个目标 Shell 类型。首版默认支持 OpenClaw，确认后会自动跳转到创建页并预填灵魂字段。
        </div>
        <NRadioGroup v-model:value="deployShellType">
          <NSpace vertical>
            <NRadio value="openclaw">OpenClaw 实例</NRadio>
          </NSpace>
        </NRadioGroup>
      </div>
      <template #footer>
        <NSpace justify="end">
          <NButton @click="showDeployModal = false">取消</NButton>
          <NButton type="primary" @click="confirmDeployShell">继续配置</NButton>
        </NSpace>
      </template>
    </NModal>
  </div>
</template>
