<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NEmpty, NSpin, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { desktopFeedbackCopy } from '../copy/feedback'
import { useDesktopCommands } from '../commands/command-context'
import { DESKTOP_OPEN_REMOTE_WORKSPACE_REQUEST } from '../commands/command-events'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopRemoteInstanceRequestModal from '../components/DesktopRemoteInstanceRequestModal.vue'
import DesktopRemoteRequestCard from '../components/DesktopRemoteRequestCard.vue'
import DesktopRemoteWorkspaceEditModal from '../components/DesktopRemoteWorkspaceEditModal.vue'
import DesktopRemoteWorkspaceCard from '../components/DesktopRemoteWorkspaceCard.vue'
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
const loading = ref(true)
const remoteLoading = ref(false)
const cloudSession = ref<DesktopCloudSession | null>(null)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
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
let unregisterCommands: (() => void) | null = null
const pendingRemoteWorkspaceRequestStorageKey = 'soul-desktop.workspaces.open-request'

type DesktopRemoteListEntry =
  | {
      kind: 'request'
      key: string
      updatedAt: number
      request: DesktopRemoteInstanceRequest
    }
  | {
      kind: 'workspace'
      key: string
      updatedAt: number
      summary: DesktopRemoteWorkspaceSummary
    }

function toTimestamp(value: string | null | undefined) {
  const next = value ? Date.parse(value) : Number.NaN
  return Number.isNaN(next) ? 0 : next
}

const remoteEntries = computed<DesktopRemoteListEntry[]>(() => {
  const requestEntries: DesktopRemoteListEntry[] = remoteRequests.value
    .filter((item) => shouldDisplayRemoteRequest(item.status))
    .map((request) => ({
      kind: 'request',
      key: `request-${request.id}`,
      updatedAt: toTimestamp(request.updatedAt || request.createdAt),
      request,
    }))

  const workspaceEntries: DesktopRemoteListEntry[] = remoteWorkspaces.value.map((summary) => ({
    kind: 'workspace',
    key: `workspace-${summary.workspace.workspaceId}`,
    updatedAt: toTimestamp(summary.updatedAt || summary.workspace.updatedAt),
    summary,
  }))

  return [...requestEntries, ...workspaceEntries].sort((left, right) => right.updatedAt - left.updatedAt)
})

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

  return [
    
  ]
})

function getRemoteRequest(entry: DesktopRemoteListEntry) {
  return (entry as Extract<DesktopRemoteListEntry, { kind: 'request' }>).request
}

function getRemoteWorkspace(entry: DesktopRemoteListEntry) {
  return (entry as Extract<DesktopRemoteListEntry, { kind: 'workspace' }>).summary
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
    const [nextCloudSession] = await Promise.all([
      desktopApi.cloud.getSession(),
    ])
    cloudSession.value = nextCloudSession
    if (nextCloudSession.loggedIn) {
      await refreshRemoteSection()
    } else {
      remoteWorkspaces.value = []
      remoteErrorMessage.value = ''
      remoteRequests.value = []
      remoteRequestErrorMessage.value = ''
      clearRemoteRequestPolling()
    }
  } finally {
    loading.value = false
  }
}

async function loadRemoteWorkspaces() {
  remoteLoading.value = true
  remoteErrorMessage.value = ''
  try {
    remoteWorkspaces.value = await desktopApi.cloud.listRemoteWorkspaces()
  } catch (error) {
    remoteWorkspaces.value = []
    remoteErrorMessage.value =
      normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspaces.remoteListLoadFailed
  } finally {
    remoteLoading.value = false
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
  await Promise.all([loadRemoteWorkspaces(), loadRemoteRequests()])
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
  await refreshRemoteSection()
}

async function openRemoteWorkspace(summary: DesktopRemoteWorkspaceSummary) {
  const workspace = await desktopApi.cloud.openRemoteWorkspace(summary.workspace.remoteInstanceId || '')
  router.push(`/desktop/workspaces/${workspace.workspaceId}`)
}

async function handleRemoteWorkspaceUpdated(summary: DesktopRemoteWorkspaceSummary) {
  const normalizedInstanceId = normalizeRemoteInstanceId(summary.workspace.remoteInstanceId)
  remoteWorkspaces.value = remoteWorkspaces.value.map((item) =>
    normalizeRemoteInstanceId(item.workspace.remoteInstanceId) === normalizedInstanceId
      ? summary
      : item,
  )
  editingRemoteWorkspace.value = null
  await refreshRemoteSection()
}

function handleRemoteWorkspaceRefreshed(summary: DesktopRemoteWorkspaceSummary) {
  const normalizedInstanceId = normalizeRemoteInstanceId(summary.workspace.remoteInstanceId)
  remoteWorkspaces.value = remoteWorkspaces.value.map((item) =>
    normalizeRemoteInstanceId(item.workspace.remoteInstanceId) === normalizedInstanceId
      ? summary
      : item,
  )
  if (
    editingRemoteWorkspace.value
    && normalizeRemoteInstanceId(editingRemoteWorkspace.value.workspace.remoteInstanceId) === normalizedInstanceId
  ) {
    editingRemoteWorkspace.value = summary
  }
  void refreshRemoteSection()
}

async function restartRemoteWorkspace(summary: DesktopRemoteWorkspaceSummary) {
  const instanceId = summary.workspace.remoteInstanceId || ''
  const normalizedInstanceId = normalizeRemoteInstanceId(instanceId)
  restartingRemoteWorkspaceId.value = instanceId
  try {
    const nextSummary = await desktopApi.cloud.restartRemoteWorkspace(instanceId)
    remoteWorkspaces.value = remoteWorkspaces.value.map((item) =>
      normalizeRemoteInstanceId(item.workspace.remoteInstanceId) === normalizedInstanceId
        ? nextSummary
        : item,
    )
    message.success(desktopFeedbackCopy.workspaces.remoteRestarted)
    await refreshRemoteSection()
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
    await refreshRemoteSection()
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
          <div class="desktop-page-header min-w-0">
            <div class="desktop-section-title">远程工作区</div>
            <div class="desktop-section-copy mt-0.5">远程申请和远程实例统一展示在这一个列表里</div>
          </div>

          <div v-if="cloudSession?.loggedIn" class="workspaces-stats flex shrink-0 flex-wrap gap-1.5">
            <div class="density-stat">
              <span class="density-stat-label">Entries</span>
              <span class="density-stat-value">{{ remoteEntries.length }}</span>
            </div>
            <div class="density-stat">
              <span class="density-stat-label">Requests</span>
              <span class="density-stat-value">{{ remoteRequests.length }}</span>
            </div>
            <div class="density-stat">
              <span class="density-stat-label">Instances</span>
              <span class="density-stat-value">{{ remoteWorkspaces.length }}</span>
            </div>
          </div>
        </div>

        <NAlert v-if="remoteErrorMessage" type="error" :show-icon="false" class="workspaces-alert shrink-0 rounded-2xl">
          {{ remoteErrorMessage }}
        </NAlert>
        <NAlert
          v-if="remoteRequestErrorMessage"
          type="error"
          :show-icon="false"
          class="workspaces-alert shrink-0 rounded-2xl"
        >
          {{ remoteRequestErrorMessage }}
        </NAlert>

        <div v-if="!cloudSession?.loggedIn" class="flex min-h-0 flex-1 items-center justify-center">
          <NEmpty :description="desktopFeedbackCopy.workspaces.loggedOutEmpty" />
        </div>

        <NSpin v-else :show="remoteLoading" class="min-h-0 flex flex-1 flex-col">
          <div v-if="remoteEntries.length" class="desktop-scrollbar min-h-0 flex-1 overflow-y-auto pr-1">
            <div
              class="remote-entry-grid grid auto-rows-[minmax(214px,1fr)] items-stretch gap-2.5 [grid-template-columns:repeat(auto-fill,minmax(286px,1fr))]"
            >
              <template v-for="entry in remoteEntries" :key="entry.key">
                <DesktopRemoteRequestCard
                  v-if="entry.kind === 'request'"
                  :request="getRemoteRequest(entry)"
                  :retrying="retryingRemoteRequestId === getRemoteRequest(entry).id"
                  :deleting="deletingRemoteRequestId === getRemoteRequest(entry).id"
                  @retry="retryRemoteRequest"
                  @delete="deletingRemoteRequest = $event"
                />
                <DesktopRemoteWorkspaceCard
                  v-else
                  :summary="getRemoteWorkspace(entry)"
                  show-refresh
                  :refreshing="remoteLoading"
                  :restarting="restartingRemoteWorkspaceId === getRemoteWorkspace(entry).workspace.remoteInstanceId"
                  :deleting="deletingRemoteWorkspaceId === getRemoteWorkspace(entry).workspace.remoteInstanceId"
                  @open="openRemoteWorkspace"
                  @primary="togglePrimaryWorkspace"
                  @edit="editingRemoteWorkspace = $event"
                  @refresh="refreshRemoteSection"
                  @restart="restartRemoteWorkspace"
                  @delete="deletingRemoteWorkspace = $event"
                />
              </template>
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
  backdrop-filter: blur(20px);
}

.workspaces-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding-bottom: 2px;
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
  background: rgba(255, 255, 255, 0.44);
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

.remote-entry-grid {
  align-content: start;
}

@media (max-width: 960px) {
  .workspaces-header {
    flex-direction: column;
    align-items: stretch;
  }

  .workspaces-stats {
    justify-content: flex-start;
  }
}
</style>
