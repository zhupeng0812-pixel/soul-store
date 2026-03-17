<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NEmpty,
  NInput,
  NPagination,
  NSpin,
  NTag,
  useMessage,
} from 'naive-ui'

import { desktopApi } from '../api/desktop'
import { desktopFeedbackCopy } from '../copy/feedback'
import { useDesktopCommands } from '../commands/command-context'
import { DESKTOP_OPEN_REMOTE_WORKSPACE_REQUEST } from '../commands/command-events'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopRemoteInstanceRequestModal from '../components/DesktopRemoteInstanceRequestModal.vue'
import DesktopRemoteWorkspaceEditModal from '../components/DesktopRemoteWorkspaceEditModal.vue'
import { useDesktopTitlebarActions } from '../titlebar'
import {
  isRecoverableRemoteRequestListError,
  normalizeDesktopErrorMessage,
  normalizeRemoteInstanceId,
  shouldDisplayRemoteRequest,
} from '../utils/remote-workspace.mjs'
import type {
  DesktopCloudSession,
  DesktopRemoteInstanceRequest,
  DesktopRemoteWorkspaceSummary,
  DesktopWorkspace,
} from '../types'

const router = useRouter()
const message = useMessage()
const desktopCommands = useDesktopCommands()

const REMOTE_WORKSPACE_PAGE_SIZE = 10
const REMOTE_WORKSPACE_SEARCH_DEBOUNCE_MS = 240

const loading = ref(true)
const remoteLoading = ref(false)
const cloudSession = ref<DesktopCloudSession | null>(null)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const remoteWorkspaceTotal = ref(0)
const remoteWorkspaceOverallTotal = ref(0)
const remoteWorkspacePage = ref(1)
const remoteWorkspaceSearch = ref('')
const appliedRemoteWorkspaceSearch = ref('')
const remoteRequests = ref<DesktopRemoteInstanceRequest[]>([])
const remoteErrorMessage = ref('')
const remoteRequestErrorMessage = ref('')
const deletingRemoteRequest = ref<DesktopRemoteInstanceRequest | null>(null)
const deletingRemoteWorkspace = ref<DesktopRemoteWorkspaceSummary | null>(null)
const editingRemoteWorkspace = ref<DesktopRemoteWorkspaceSummary | null>(null)
const retryingRemoteRequestId = ref<string | null>(null)
const deletingRemoteRequestId = ref<string | null>(null)
const restartingRemoteWorkspaceId = ref<string | null>(null)
const deletingRemoteWorkspaceId = ref<string | null>(null)
const requestRemoteWorkspaceVisible = ref(false)

let remoteRequestPollTimer: ReturnType<typeof setTimeout> | null = null
let remoteWorkspaceSearchTimer: ReturnType<typeof setTimeout> | null = null
let remoteWorkspaceLoadToken = 0
let unregisterCommands: (() => void) | null = null

const pendingRemoteWorkspaceRequestStorageKey = 'soul-desktop.workspaces.open-request'

function toTimestamp(value: string | null | undefined) {
  const next = value ? Date.parse(value) : Number.NaN
  return Number.isNaN(next) ? 0 : next
}

const visibleRemoteRequests = computed(() =>
  remoteRequests.value
    .filter((item) => shouldDisplayRemoteRequest(item.status))
    .slice()
    .sort(
      (left, right) =>
        toTimestamp(right.updatedAt || right.createdAt) - toTimestamp(left.updatedAt || left.createdAt),
    ),
)

const hasPendingSearchInput = computed(() => Boolean(String(remoteWorkspaceSearch.value || '').trim()))
const hasAppliedSearch = computed(() => Boolean(appliedRemoteWorkspaceSearch.value))
const remoteWorkspacePageOffset = computed(() =>
  Math.max(0, (remoteWorkspacePage.value - 1) * REMOTE_WORKSPACE_PAGE_SIZE),
)
const remoteWorkspacePageCount = computed(() =>
  Math.max(1, Math.ceil(remoteWorkspaceTotal.value / REMOTE_WORKSPACE_PAGE_SIZE)),
)
const remoteWorkspaceRangeStart = computed(() =>
  remoteWorkspaceTotal.value ? remoteWorkspacePageOffset.value + 1 : 0,
)
const remoteWorkspaceRangeEnd = computed(() =>
  remoteWorkspaceTotal.value
    ? Math.min(remoteWorkspaceTotal.value, remoteWorkspacePageOffset.value + remoteWorkspaces.value.length)
    : 0,
)
const remoteWorkspaceResultsCopy = computed(() => {
  if (hasAppliedSearch.value) {
    if (!remoteWorkspaceTotal.value) {
      return `没有匹配“${appliedRemoteWorkspaceSearch.value}”的远程工作区`
    }
    return `匹配 ${remoteWorkspaceTotal.value} 个结果，显示 ${remoteWorkspaceRangeStart.value}-${remoteWorkspaceRangeEnd.value}`
  }
  if (!remoteWorkspaceOverallTotal.value) {
    return '当前没有远程工作区'
  }
  return `显示 ${remoteWorkspaceRangeStart.value}-${remoteWorkspaceRangeEnd.value} / ${remoteWorkspaceOverallTotal.value}`
})
const remoteWorkspaceEmptyDescription = computed(() =>
  hasAppliedSearch.value
    ? `没有匹配“${appliedRemoteWorkspaceSearch.value}”的远程工作区`
    : '当前账号下还没有远程工作区。先申请一个实例，或稍后再来查看。',
)
const hasRemoteContent = computed(
  () => visibleRemoteRequests.value.length > 0 || remoteWorkspaceTotal.value > 0 || hasPendingSearchInput.value,
)

useDesktopTitlebarActions(() => {
  if (!cloudSession.value?.loggedIn) {
    return [
      {
        id: 'cloud-login',
        label: '云端登录',
        onClick: () => router.push({ path: '/desktop/login', query: { redirect: '/desktop/workspaces' } }),
      },
    ]
  }

  return []
})

function requestStatusType(request: DesktopRemoteInstanceRequest) {
  if (request.status === 'fulfilled') return 'success'
  if (request.status === 'failed' || request.status === 'rejected' || request.status === 'cancelled') {
    return 'error'
  }
  if (request.status === 'provisioning') return 'warning'
  return 'info'
}

function requestStatusLabel(request: DesktopRemoteInstanceRequest) {
  if (request.status === 'pending_review') return '待审核'
  if (request.status === 'approved') return '已同意'
  if (request.status === 'provisioning') return '创建中'
  if (request.status === 'fulfilled') return '已完成'
  if (request.status === 'failed') return '失败'
  if (request.status === 'rejected') return '已拒绝'
  if (request.status === 'cancelled') return '已取消'
  return request.status
}

function canRetryRequest(request: DesktopRemoteInstanceRequest) {
  return request.status === 'failed' || request.status === 'rejected' || request.status === 'cancelled'
}

function canDeleteRequest(request: DesktopRemoteInstanceRequest) {
  return canRetryRequest(request)
}

function formatRemoteUpdatedAt(value: string | null | undefined) {
  return new Date(value || '').toLocaleString()
}

function clearRemoteRequestPolling() {
  if (!remoteRequestPollTimer) return
  clearTimeout(remoteRequestPollTimer)
  remoteRequestPollTimer = null
}

function isRequestActive(status: DesktopRemoteInstanceRequest['status']) {
  return status === 'pending_review' || status === 'approved' || status === 'provisioning'
}

function scheduleRemoteRequestPolling() {
  clearRemoteRequestPolling()
  if (!cloudSession.value?.loggedIn) return
  if (!remoteRequests.value.some((item) => isRequestActive(item.status))) return
  remoteRequestPollTimer = setTimeout(() => {
    refreshRemoteSection().catch(() => {})
  }, 2500)
}

async function load() {
  loading.value = true
  try {
    const nextCloudSession = await desktopApi.cloud.getSession()
    cloudSession.value = nextCloudSession
    if (nextCloudSession.loggedIn) {
      await refreshRemoteSection()
    } else {
      remoteWorkspaces.value = []
      remoteWorkspaceTotal.value = 0
      remoteWorkspaceOverallTotal.value = 0
      remoteErrorMessage.value = ''
      remoteRequests.value = []
      remoteRequestErrorMessage.value = ''
      clearRemoteRequestPolling()
    }
  } finally {
    loading.value = false
  }
}

async function loadRemoteWorkspacesPage() {
  remoteLoading.value = true
  remoteErrorMessage.value = ''
  const currentLoadToken = ++remoteWorkspaceLoadToken
  try {
    const search = appliedRemoteWorkspaceSearch.value
    const [pageResult, overallResult] = await Promise.all([
      desktopApi.cloud.listRemoteWorkspacesPage({
        search,
        limit: REMOTE_WORKSPACE_PAGE_SIZE,
        offset: remoteWorkspacePageOffset.value,
      }),
      search
        ? desktopApi.cloud.listRemoteWorkspacesPage({
            limit: 1,
            offset: 0,
          }).catch(() => null)
        : Promise.resolve(null),
    ])

    if (currentLoadToken !== remoteWorkspaceLoadToken) return

    remoteWorkspaces.value = pageResult.items
    remoteWorkspaceTotal.value = pageResult.total
    remoteWorkspaceOverallTotal.value = overallResult?.total ?? pageResult.total

    const nextPageCount = Math.max(1, Math.ceil(pageResult.total / REMOTE_WORKSPACE_PAGE_SIZE))
    if (pageResult.total === 0) {
      if (remoteWorkspacePage.value !== 1) {
        remoteWorkspacePage.value = 1
      }
      return
    }

    if (!pageResult.items.length && remoteWorkspacePage.value > nextPageCount) {
      remoteWorkspacePage.value = nextPageCount
      await loadRemoteWorkspacesPage()
    }
  } catch (error) {
    if (currentLoadToken !== remoteWorkspaceLoadToken) return
    remoteWorkspaces.value = []
    remoteWorkspaceTotal.value = 0
    remoteWorkspaceOverallTotal.value = 0
    remoteErrorMessage.value =
      normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspaces.remoteListLoadFailed
  } finally {
    if (currentLoadToken === remoteWorkspaceLoadToken) {
      remoteLoading.value = false
    }
  }
}

async function loadRemoteRequests() {
  remoteRequestErrorMessage.value = ''
  const previousStatuses = new Map(
    remoteRequests.value.map((item) => [item.id, item.status]),
  )
  try {
    const nextRequests = await desktopApi.cloud.listRemoteInstanceRequests(8)
    remoteRequests.value = nextRequests
    const fulfilled = nextRequests.filter(
      (item) =>
        item.status === 'fulfilled'
        && previousStatuses.has(item.id)
        && previousStatuses.get(item.id) === 'provisioning',
    )
    const failed = nextRequests.filter(
      (item) =>
        item.status === 'failed'
        && previousStatuses.has(item.id)
        && isRequestActive(previousStatuses.get(item.id) || 'pending_review'),
    )
    const latestFulfilled = fulfilled[0]
    if (latestFulfilled) {
      message.success(desktopFeedbackCopy.workspaces.requestCreatedDone(latestFulfilled.name))
    }
    const latestFailed = failed[0]
    if (latestFailed) {
      message.error(
        latestFailed.failureReason
          || desktopFeedbackCopy.workspaces.requestCreatedFailed(latestFailed.name),
      )
    }
  } catch (error) {
    remoteRequests.value = []
    const detail = normalizeDesktopErrorMessage(error)
    remoteRequestErrorMessage.value = isRecoverableRemoteRequestListError(detail)
      ? ''
      : detail || desktopFeedbackCopy.workspaces.remoteRequestListLoadFailed
  } finally {
    scheduleRemoteRequestPolling()
  }
}

async function refreshRemoteSection() {
  await Promise.all([loadRemoteWorkspacesPage(), loadRemoteRequests()])
}

function applyRemoteWorkspaceSearch() {
  const nextSearch = String(remoteWorkspaceSearch.value || '').trim()
  if (appliedRemoteWorkspaceSearch.value === nextSearch) return
  appliedRemoteWorkspaceSearch.value = nextSearch
  remoteWorkspacePage.value = 1
  void loadRemoteWorkspacesPage()
}

function handleRemoteWorkspacePageChange(page: number) {
  const nextPage = Math.min(remoteWorkspacePageCount.value, Math.max(1, Number(page) || 1))
  if (nextPage === remoteWorkspacePage.value) return
  remoteWorkspacePage.value = nextPage
  void loadRemoteWorkspacesPage()
}

function openRemoteWorkspaceRequestModal() {
  if (!cloudSession.value?.loggedIn) {
    void router.push({ path: '/desktop/login', query: { redirect: '/desktop/workspaces' } })
    return
  }
  requestRemoteWorkspaceVisible.value = true
}

function handleRemoteWorkspaceRequestEvent() {
  if (loading.value && !cloudSession.value) {
    try {
      window.sessionStorage.setItem(pendingRemoteWorkspaceRequestStorageKey, '1')
    } catch {
      // Ignore sessionStorage failures.
    }
    return
  }
  openRemoteWorkspaceRequestModal()
}

function consumePendingRemoteWorkspaceRequest() {
  try {
    if (window.sessionStorage.getItem(pendingRemoteWorkspaceRequestStorageKey) !== '1') {
      return false
    }
    window.sessionStorage.removeItem(pendingRemoteWorkspaceRequestStorageKey)
    return true
  } catch {
    return false
  }
}

function handleRemoteRequestCreated(request: DesktopRemoteInstanceRequest) {
  requestRemoteWorkspaceVisible.value = false
  remoteRequests.value = [request, ...remoteRequests.value.filter((item) => item.id !== request.id)].slice(0, 8)
  message.success(desktopFeedbackCopy.workspaces.requestCreated)
  void refreshRemoteSection()
}

async function togglePrimaryWorkspace(workspace: DesktopWorkspace) {
  await desktopApi.workspaces.update(workspace.workspaceId, { primary: !workspace.primary })
  await loadRemoteWorkspacesPage()
}

async function openRemoteWorkspace(summary: DesktopRemoteWorkspaceSummary) {
  const workspace = await desktopApi.cloud.openRemoteWorkspace(summary.workspace.remoteInstanceId || '')
  router.push(`/desktop/workspaces/${workspace.workspaceId}`)
}

async function handleRemoteWorkspaceUpdated(_summary: DesktopRemoteWorkspaceSummary) {
  editingRemoteWorkspace.value = null
  await loadRemoteWorkspacesPage()
}

function handleRemoteWorkspaceRefreshed(summary: DesktopRemoteWorkspaceSummary) {
  if (
    editingRemoteWorkspace.value
    && normalizeRemoteInstanceId(editingRemoteWorkspace.value.workspace.remoteInstanceId)
      === normalizeRemoteInstanceId(summary.workspace.remoteInstanceId)
  ) {
    editingRemoteWorkspace.value = summary
  }
  void loadRemoteWorkspacesPage()
}

async function restartRemoteWorkspace(summary: DesktopRemoteWorkspaceSummary) {
  const instanceId = summary.workspace.remoteInstanceId || ''
  restartingRemoteWorkspaceId.value = instanceId
  try {
    await desktopApi.cloud.restartRemoteWorkspace(instanceId)
    message.success(desktopFeedbackCopy.workspaces.remoteRestarted)
    await loadRemoteWorkspacesPage()
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspaces.remoteRestartFailed)
  } finally {
    restartingRemoteWorkspaceId.value = null
  }
}

async function removeRemoteWorkspace() {
  if (!deletingRemoteWorkspace.value?.workspace.remoteInstanceId) return
  const instanceId = deletingRemoteWorkspace.value.workspace.remoteInstanceId
  const normalizedInstanceId = normalizeRemoteInstanceId(instanceId)
  deletingRemoteWorkspaceId.value = instanceId
  try {
    await desktopApi.cloud.deleteRemoteWorkspace(instanceId)
    remoteWorkspaces.value = remoteWorkspaces.value.filter(
      (item) => normalizeRemoteInstanceId(item.workspace.remoteInstanceId) !== normalizedInstanceId,
    )
    message.success(desktopFeedbackCopy.workspaces.remoteDeleted)
    deletingRemoteWorkspace.value = null
    await loadRemoteWorkspacesPage()
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspaces.remoteDeleteFailed)
  } finally {
    deletingRemoteWorkspaceId.value = null
  }
}

async function retryRemoteRequest(request: DesktopRemoteInstanceRequest) {
  retryingRemoteRequestId.value = request.id
  try {
    const nextRequest = await desktopApi.cloud.retryRemoteInstanceRequest(request.id)
    remoteRequests.value = [nextRequest, ...remoteRequests.value.filter((item) => item.id !== request.id)].slice(0, 8)
    message.info(desktopFeedbackCopy.workspaces.requestRetried)
    await refreshRemoteSection()
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspaces.requestRetryFailed)
  } finally {
    retryingRemoteRequestId.value = null
  }
}

async function removeRemoteRequest() {
  if (!deletingRemoteRequest.value) return
  deletingRemoteRequestId.value = deletingRemoteRequest.value.id
  try {
    await desktopApi.cloud.deleteRemoteInstanceRequest(deletingRemoteRequest.value.id)
    remoteRequests.value = remoteRequests.value.filter((item) => item.id !== deletingRemoteRequest.value?.id)
    if (deletingRemoteRequest.value.instanceId) {
      const normalizedInstanceId = normalizeRemoteInstanceId(deletingRemoteRequest.value.instanceId)
      remoteWorkspaces.value = remoteWorkspaces.value.filter(
        (item) => normalizeRemoteInstanceId(item.workspace.remoteInstanceId) !== normalizedInstanceId,
      )
    }
    message.success(desktopFeedbackCopy.workspaces.requestDeleted)
    deletingRemoteRequest.value = null
    await refreshRemoteSection()
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspaces.requestDeleteFailed)
  } finally {
    deletingRemoteRequestId.value = null
  }
}

watch(remoteWorkspaceSearch, () => {
  if (remoteWorkspaceSearchTimer) {
    clearTimeout(remoteWorkspaceSearchTimer)
  }
  remoteWorkspaceSearchTimer = setTimeout(() => {
    applyRemoteWorkspaceSearch()
  }, REMOTE_WORKSPACE_SEARCH_DEBOUNCE_MS)
})

onMounted(() => {
  load()
    .then(() => {
      if (consumePendingRemoteWorkspaceRequest()) {
        openRemoteWorkspaceRequestModal()
      }
    })
    .catch(() => {})

  unregisterCommands = desktopCommands.registerCommands([
    {
      id: 'workspaces.refresh-view',
      title: '刷新工作区列表',
      description: '刷新远程实例申请和工作区状态',
      scope: 'route',
      defaultShortcut: 'F5',
      when: ({ routeName }) => routeName === 'DesktopWorkspaces' && Boolean(cloudSession.value?.loggedIn),
      run: async () => {
        await refreshRemoteSection()
      },
    },
  ])

  window.addEventListener(DESKTOP_OPEN_REMOTE_WORKSPACE_REQUEST, handleRemoteWorkspaceRequestEvent)
})

onBeforeUnmount(() => {
  clearRemoteRequestPolling()
  if (remoteWorkspaceSearchTimer) {
    clearTimeout(remoteWorkspaceSearchTimer)
    remoteWorkspaceSearchTimer = null
  }
  unregisterCommands?.()
  unregisterCommands = null
  window.removeEventListener(DESKTOP_OPEN_REMOTE_WORKSPACE_REQUEST, handleRemoteWorkspaceRequestEvent)
})
</script>

<template>
  <div class="desktop-page">
    <NSpin :show="loading" class="min-h-0 flex flex-1 flex-col">
      <section class="workspaces-shell desktop-panel-strong flex min-h-0 flex-1 flex-col gap-3 p-3.5">
        <div class="workspaces-header shrink-0">
          <div class="desktop-page-header workspaces-page-header min-w-0" style="display: block;">
            <div class="desktop-kicker">Workspaces</div>
            <div class="desktop-section-title">远程工作区</div>
          </div>

          <div v-if="cloudSession?.loggedIn" class="workspaces-header-controls shrink-0">
            <NInput
              v-model:value="remoteWorkspaceSearch"
              clearable
              class="workspaces-search-input"
              placeholder="搜索名称、实例 ID、服务地址、模型"
              @keydown.enter.prevent="applyRemoteWorkspaceSearch"
            />
            <div class="workspaces-stats flex shrink-0 flex-wrap gap-1.5">
              <div class="density-stat">
                <span class="density-stat-label">Workspaces</span>
                <span class="density-stat-value">{{ remoteWorkspaceOverallTotal }}</span>
              </div>
            </div>
          </div>
        </div>

        <NAlert v-if="remoteErrorMessage" type="error" :show-icon="false" class="workspaces-alert shrink-0 rounded-xl">
          {{ remoteErrorMessage }}
        </NAlert>
        <NAlert
          v-if="remoteRequestErrorMessage"
          type="error"
          :show-icon="false"
          class="workspaces-alert shrink-0 rounded-xl"
        >
          {{ remoteRequestErrorMessage }}
        </NAlert>

        <div v-if="!cloudSession?.loggedIn" class="flex min-h-0 flex-1 items-center justify-center">
          <NEmpty :description="desktopFeedbackCopy.workspaces.loggedOutEmpty" />
        </div>

        <NSpin v-else :show="remoteLoading" class="min-h-0 flex flex-1 flex-col">
          <div v-if="hasRemoteContent" class="min-h-0 flex flex-1 flex-col overflow-hidden">
            <div class="remote-sections">
              <section v-if="visibleRemoteRequests.length" class="remote-section">
                <div class="remote-section-heading">
                  <div class="desktop-kicker">Requests</div>
                  <div class="remote-section-copy">最近的远程实例申请记录</div>
                </div>

                <div class="remote-entry-list">
                  <article v-for="request in visibleRemoteRequests" :key="`request-${request.id}`" class="remote-entry-row">
                    <div class="remote-entry-main">
                      <div class="flex min-w-0 flex-wrap items-center gap-2">
                        <div class="truncate text-[13px] font-semibold text-[var(--desktop-text)]">
                          {{ request.name }}
                        </div>
                        <NTag size="small" :bordered="false" type="info">申请</NTag>
                        <NTag size="small" :bordered="false" :type="requestStatusType(request)">
                          {{ requestStatusLabel(request) }}
                        </NTag>
                        <NTag v-if="request.modelName" size="small" :bordered="false">
                          {{ request.modelName }}
                        </NTag>
                      </div>
                      <div class="remote-entry-copy">
                        {{ request.reason || request.failureReason || '等待平台处理实例申请。' }}
                      </div>
                      <div class="remote-entry-meta">
                        <span>{{ request.approvalMode }}</span>
                        <span v-if="request.instanceId">{{ request.instanceId }}</span>
                        <span>{{ formatRemoteUpdatedAt(request.updatedAt || request.createdAt) }}</span>
                      </div>
                    </div>
                    <div class="remote-entry-actions">
                      <NButton
                        v-if="canRetryRequest(request)"
                        size="small"
                        tertiary
                        :loading="retryingRemoteRequestId === request.id"
                        @click="retryRemoteRequest(request)"
                      >
                        重试
                      </NButton>
                      <NButton
                        v-if="canDeleteRequest(request)"
                        size="small"
                        tertiary
                        type="error"
                        :loading="deletingRemoteRequestId === request.id"
                        @click="deletingRemoteRequest = request"
                      >
                        删除
                      </NButton>
                    </div>
                  </article>
                </div>
              </section>

              <section class="remote-section remote-workspaces-section">
                <div class="remote-section-heading">
                  <div class="desktop-kicker">Workspaces</div>
                  <div class="remote-section-copy">
                    {{ hasAppliedSearch ? `筛选结果 ${remoteWorkspaceTotal} 个` : `当前共 ${remoteWorkspaceOverallTotal} 个远程工作区` }}
                  </div>
                </div>

                <div class="desktop-scrollbar remote-workspaces-scroller">
                  <div v-if="remoteWorkspaces.length" class="remote-entry-list">
                    <article v-for="summary in remoteWorkspaces" :key="`workspace-${summary.workspace.workspaceId}`" class="remote-entry-row">
                      <div class="remote-entry-main">
                        <div class="flex min-w-0 flex-wrap items-center gap-2">
                          <div class="truncate text-[13px] font-semibold text-[var(--desktop-text)]">
                            {{ summary.workspace.name }}
                          </div>
                          <NTag v-if="summary.workspace.primary" size="small" :bordered="false" type="primary">
                            主工作区
                          </NTag>
                          <NTag size="small" :bordered="false" :type="summary.bridgeConnected ? 'success' : 'warning'">
                            {{ summary.bridgeConnected ? 'bridge 在线' : 'bridge 离线' }}
                          </NTag>
                          <NTag v-if="summary.deployStatus" size="small" :bordered="false">
                            {{ summary.deployStatus }}
                          </NTag>
                          <NTag v-if="summary.modelName" size="small" :bordered="false">
                            {{ summary.modelName }}
                          </NTag>
                        </div>
                        <div class="remote-entry-copy">
                          {{ summary.workspace.remoteInstanceId || '未记录实例 ID' }}
                        </div>
                        <div class="remote-entry-meta">
                          <span>{{ summary.workspace.serverOrigin || '未记录服务地址' }}</span>
                          <span>{{ formatRemoteUpdatedAt(summary.updatedAt || summary.workspace.updatedAt) }}</span>
                        </div>
                      </div>
                      <div class="remote-entry-actions">
                        <NButton size="small" tertiary @click="togglePrimaryWorkspace(summary.workspace)">
                          {{ summary.workspace.primary ? '取消主工作区' : '设为主工作区' }}
                        </NButton>
                        <NButton size="small" tertiary @click="editingRemoteWorkspace = summary">
                          编辑
                        </NButton>
                        <NButton size="small" tertiary :loading="remoteLoading" @click="refreshRemoteSection">
                          刷新
                        </NButton>
                        <NButton
                          size="small"
                          tertiary
                          :loading="restartingRemoteWorkspaceId === summary.workspace.remoteInstanceId"
                          @click="restartRemoteWorkspace(summary)"
                        >
                          重启
                        </NButton>
                        <NButton
                          size="small"
                          tertiary
                          type="error"
                          :loading="deletingRemoteWorkspaceId === summary.workspace.remoteInstanceId"
                          @click="deletingRemoteWorkspace = summary"
                        >
                          删除
                        </NButton>
                        <NButton size="small" type="primary" strong @click="openRemoteWorkspace(summary)">
                          打开
                        </NButton>
                      </div>
                    </article>
                  </div>
                  <div v-else class="remote-workspaces-empty">
                    <NEmpty :description="remoteWorkspaceEmptyDescription" />
                  </div>

                  <div v-if="remoteWorkspaceTotal > REMOTE_WORKSPACE_PAGE_SIZE" class="workspaces-pagination">
                    <div class="workspaces-pagination-copy">{{ remoteWorkspaceResultsCopy }}</div>
                    <NPagination
                      :page="remoteWorkspacePage"
                      :page-size="REMOTE_WORKSPACE_PAGE_SIZE"
                      :item-count="remoteWorkspaceTotal"
                      :page-slot="7"
                      @update:page="handleRemoteWorkspacePageChange"
                    />
                  </div>
                </div>
              </section>
            </div>
          </div>
          <div v-else class="flex min-h-0 flex-1 items-center justify-center">
            <NEmpty :description="desktopFeedbackCopy.workspaces.noEntriesEmpty" />
          </div>
        </NSpin>
      </section>
    </NSpin>

    <DesktopRemoteWorkspaceEditModal
      :show="!!editingRemoteWorkspace"
      :summary="editingRemoteWorkspace"
      @update:show="(value) => { if (!value) editingRemoteWorkspace = null }"
      @updated="handleRemoteWorkspaceUpdated"
      @refreshed="handleRemoteWorkspaceRefreshed"
    />
    <DesktopRemoteInstanceRequestModal
      :show="requestRemoteWorkspaceVisible"
      @update:show="(value) => { requestRemoteWorkspaceVisible = value }"
      @created="handleRemoteRequestCreated"
    />
    <DesktopConfirmModal
      :show="!!deletingRemoteRequest"
      title="删除远程申请"
      :message="desktopFeedbackCopy.workspaces.requestDeleteMessage"
      confirm-text="确认删除"
      danger
      @update:show="(value) => { if (!value) deletingRemoteRequest = null }"
      @confirm="removeRemoteRequest"
    />
    <DesktopConfirmModal
      :show="!!deletingRemoteWorkspace"
      title="删除远程实例"
      :message="desktopFeedbackCopy.workspaces.remoteDeleteMessage"
      confirm-text="确认删除"
      danger
      @update:show="(value) => { if (!value) deletingRemoteWorkspace = null }"
      @confirm="removeRemoteWorkspace"
    />
  </div>
</template>

<style scoped>
.workspaces-shell {
  min-height: 0;
  height: 100%;
}

.workspaces-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding-bottom: 2px;
}

.workspaces-page-header {
  align-items: flex-end;
  justify-content: flex-start;
  gap: 10px;
}

.workspaces-page-copy {
  max-width: min(100%, 36rem);
  padding-bottom: 1px;
}

.workspaces-header-controls {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  min-width: 0;
}

.workspaces-search-input {
  min-width: 0;
  width: clamp(240px, 28vw, 360px);
}

.workspaces-stats {
  align-items: center;
  justify-content: flex-end;
}

.density-stat {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  min-height: 28px;
  padding: 0 10px;
  border-radius: 999px;
  background: var(--desktop-panel);
  color: var(--desktop-muted);
}

.density-stat-label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.density-stat-value {
  font-size: 13px;
  font-weight: 650;
  color: var(--desktop-text);
}

.workspaces-alert {
  --n-padding: 10px 14px;
}

.remote-sections {
  display: flex;
  flex: 1;
  min-height: 0;
  flex-direction: column;
  gap: 14px;
}

.remote-section {
  display: grid;
  gap: 8px;
  align-content: start;
}

.remote-workspaces-section {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.remote-workspaces-scroller {
  min-height: 0;
  flex: 1;
  overflow-y: auto;
  padding-right: 4px;
}

.remote-section-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
}

.remote-section-copy {
  font-size: 12px;
  line-height: 1.45;
  color: var(--desktop-muted);
}

.remote-entry-list {
  display: grid;
  gap: 8px;
  align-content: start;
}

.remote-entry-row {
  display: grid;
  gap: 10px;
  align-items: center;
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
  padding: 10px 12px;
  background: var(--desktop-panel);
}

.remote-entry-main {
  min-width: 0;
}

.remote-entry-copy {
  margin-top: 4px;
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.55;
}

.remote-entry-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 12px;
  margin-top: 6px;
  color: var(--desktop-soft);
  font-size: 11px;
}

.remote-entry-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 6px;
}

.remote-workspaces-empty {
  display: flex;
  min-height: 220px;
  align-items: center;
  justify-content: center;
  border: 1px dashed var(--desktop-border);
  border-radius: 12px;
  background: color-mix(in srgb, var(--desktop-panel) 86%, white 14%);
}

.workspaces-pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-top: 6px;
}

.workspaces-pagination-copy {
  font-size: 12px;
  line-height: 1.45;
  color: var(--desktop-muted);
}

@media (min-width: 960px) {
  .remote-entry-row {
    grid-template-columns: minmax(0, 1fr) auto;
  }
}

@media (max-width: 960px) {
  .workspaces-header {
    flex-direction: column;
    align-items: stretch;
  }

  .workspaces-header-controls {
    justify-content: flex-start;
  }

  .workspaces-stats {
    justify-content: flex-start;
  }

  .workspaces-search-input {
    width: min(100%, 360px);
  }

  .remote-section-heading {
    flex-direction: column;
    align-items: flex-start;
    gap: 4px;
  }

  .workspaces-pagination {
    flex-direction: column;
    align-items: flex-start;
  }
}

@media (max-width: 720px) {
  .workspaces-page-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
  }

  .workspaces-page-copy {
    padding-bottom: 0;
  }

  .workspaces-header-controls {
    flex-direction: column;
    align-items: stretch;
  }

  .workspaces-search-input {
    width: 100%;
  }
}
</style>
