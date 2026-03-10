<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NButton, NEmpty, NSpin, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopRemoteInstanceRequestModal from '../components/DesktopRemoteInstanceRequestModal.vue'
import DesktopRemoteRequestCard from '../components/DesktopRemoteRequestCard.vue'
import DesktopRemoteWorkspaceEditModal from '../components/DesktopRemoteWorkspaceEditModal.vue'
import DesktopRemoteWorkspaceCard from '../components/DesktopRemoteWorkspaceCard.vue'
import DesktopWorkspaceCard from '../components/DesktopWorkspaceCard.vue'
import DesktopWorkspaceCreateModal from '../components/DesktopWorkspaceCreateModal.vue'
import {
  normalizeRemoteInstanceId,
  shouldDisplayRemoteRequest,
} from '../utils/remote-workspace.mjs'
import type {
  DesktopCloudSession,
  DesktopRemoteInstanceRequest,
  DesktopRemoteWorkspaceSummary,
  DesktopWorkspace,
  DesktopWorkspaceType,
} from '../types'

const router = useRouter()
const message = useMessage()
const loading = ref(true)
const remoteLoading = ref(false)
const workspaces = ref<DesktopWorkspace[]>([])
const cloudSession = ref<DesktopCloudSession | null>(null)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const remoteRequests = ref<DesktopRemoteInstanceRequest[]>([])
const remoteErrorMessage = ref('')
const remoteRequestErrorMessage = ref('')
const createModalVisible = ref(false)
const requestModalVisible = ref(false)
const createModalType = ref<DesktopWorkspaceType>('local_temp')
const deletingWorkspace = ref<DesktopWorkspace | null>(null)
const deletingRemoteRequest = ref<DesktopRemoteInstanceRequest | null>(null)
const deletingRemoteWorkspace = ref<DesktopRemoteWorkspaceSummary | null>(null)
const editingRemoteWorkspace = ref<DesktopRemoteWorkspaceSummary | null>(null)
const retryingRemoteRequestId = ref<string | null>(null)
const deletingRemoteRequestId = ref<string | null>(null)
const restartingRemoteWorkspaceId = ref<string | null>(null)
const deletingRemoteWorkspaceId = ref<string | null>(null)
let remoteRequestPollTimer: ReturnType<typeof setTimeout> | null = null

const grouped = computed(() => ({
  local_temp: workspaces.value.filter((item) => item.workspaceType === 'local_temp'),
  local_shell: workspaces.value.filter((item) => item.workspaceType === 'local_shell'),
}))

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
    const [allWorkspaces, nextCloudSession] = await Promise.all([
      desktopApi.workspaces.list(),
      desktopApi.cloud.getSession(),
    ])
    workspaces.value = allWorkspaces.filter((item) => item.workspaceType !== 'remote_shell')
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
    remoteErrorMessage.value = error instanceof Error ? error.message : '加载远程工作区失败'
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
        item.status === 'fulfilled' &&
        previousStatuses.has(item.id) &&
        previousStatuses.get(item.id) === 'provisioning',
    )
    const failed = nextRequests.filter(
      (item) =>
        item.status === 'failed' &&
        previousStatuses.has(item.id) &&
        isRequestActive(previousStatuses.get(item.id) || 'pending_review'),
    )
    const latestFulfilled = fulfilled[0]
    if (latestFulfilled) {
      message.success(`远程实例已创建完成：${latestFulfilled.name}`)
    }
    const latestFailed = failed[0]
    if (latestFailed) {
      message.error(latestFailed.failureReason || `远程实例创建失败：${latestFailed.name}`)
    }
  } catch (error) {
    remoteRequestErrorMessage.value = error instanceof Error ? error.message : '加载远程申请记录失败'
  } finally {
    scheduleRemoteRequestPolling()
  }
}

async function refreshRemoteSection() {
  await Promise.all([loadRemoteWorkspaces(), loadRemoteRequests()])
}

function openCreateModal(workspaceType: DesktopWorkspaceType) {
  createModalType.value = workspaceType
  createModalVisible.value = true
}

function handleWorkspaceCreated(workspace: DesktopWorkspace) {
  router.push(`/desktop/workspaces/${workspace.workspaceId}`)
}

async function toggleFavorite(workspace: DesktopWorkspace) {
  await desktopApi.workspaces.update(workspace.workspaceId, { favorite: !workspace.favorite })
  await load()
}

async function togglePrimaryWorkspace(workspace: DesktopWorkspace) {
  await desktopApi.workspaces.update(workspace.workspaceId, { primary: !workspace.primary })
  await load()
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
    message.success('远程实例已提交重启')
    await refreshRemoteSection()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '重启远程实例失败')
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
    message.success('远程实例已删除')
    deletingRemoteWorkspace.value = null
    await refreshRemoteSection()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '删除远程实例失败')
  } finally {
    deletingRemoteWorkspaceId.value = null
  }
}

function handleRemoteInstanceRequestCreated(request: DesktopRemoteInstanceRequest) {
  remoteRequests.value = [request, ...remoteRequests.value.filter((item) => item.id !== request.id)].slice(0, 8)
  if (request.status === 'failed') {
    message.error(request.failureReason || '远程实例申请失败')
  } else {
    message.info('申请已提交，正在为你创建远程实例')
  }
  scheduleRemoteRequestPolling()
  refreshRemoteSection().catch(() => {})
}

async function retryRemoteRequest(request: DesktopRemoteInstanceRequest) {
  retryingRemoteRequestId.value = request.id
  try {
    const nextRequest = await desktopApi.cloud.retryRemoteInstanceRequest(request.id)
    remoteRequests.value = [nextRequest, ...remoteRequests.value.filter((item) => item.id !== request.id)].slice(0, 8)
    message.info('已重新提交远程实例申请')
    await refreshRemoteSection()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '重新申请远程实例失败')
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
    message.success('已删除远程实例申请')
    deletingRemoteRequest.value = null
    await refreshRemoteSection()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '删除远程实例申请失败')
  } finally {
    deletingRemoteRequestId.value = null
  }
}

async function removeWorkspace() {
  if (!deletingWorkspace.value) return
  await desktopApi.workspaces.delete(deletingWorkspace.value.workspaceId)
  deletingWorkspace.value = null
  await load()
}

onMounted(() => {
  load().catch(() => {})
})

onBeforeUnmount(() => {
  clearRemoteRequestPolling()
})
</script>

<template>
  <div class="desktop-page">
    <section class="desktop-panel-strong shrink-0 flex flex-wrap items-center justify-between gap-3 px-6 py-5">
      <div>
        <div class="desktop-section-title">工作区</div>
        <div class="desktop-section-copy mt-0.5">本地临时、本地 Shell 与远程 Shell 使用同一套列表视图</div>
      </div>
      <div class="flex flex-wrap gap-2">
        <NButton size="small" type="primary" strong class="desktop-elevated-button" @click="openCreateModal('local_temp')">
          新建临时工作区
        </NButton>
        <NButton size="small" tertiary strong @click="openCreateModal('local_shell')">
          新建 Shell 工作区
        </NButton>
      </div>
    </section>

    <NSpin :show="loading" class="min-h-0 flex-1">
      <div class="space-y-5">
        <section class="desktop-panel-strong space-y-3 p-4">
          <div class="flex items-center justify-between gap-3">
            <div>
              <div class="desktop-kicker">Local Temp</div>
              <div class="mt-1 text-sm font-semibold text-slate-900">本地临时工作区</div>
            </div>
            <span class="text-xs text-[var(--desktop-soft)]">{{ grouped.local_temp.length }} 个</span>
          </div>
          <div
            v-if="grouped.local_temp.length"
            class="grid items-stretch gap-3 [grid-template-columns:repeat(auto-fill,minmax(240px,1fr))]"
          >
            <DesktopWorkspaceCard
              v-for="workspace in grouped.local_temp"
              :key="workspace.workspaceId"
              :workspace="workspace"
              @open="router.push(`/desktop/workspaces/${workspace.workspaceId}`)"
              @primary="togglePrimaryWorkspace"
              @favorite="toggleFavorite"
              @delete="deletingWorkspace = workspace"
            />
          </div>
          <NEmpty v-else description="暂无本地临时工作区" />
        </section>

        <section class="desktop-panel-strong space-y-3 p-4">
          <div class="flex items-center justify-between gap-3">
            <div>
              <div class="desktop-kicker">Local Shell</div>
              <div class="mt-1 text-sm font-semibold text-slate-900">本地 Shell 工作区</div>
            </div>
            <span class="text-xs text-[var(--desktop-soft)]">{{ grouped.local_shell.length }} 个</span>
          </div>
          <div
            v-if="grouped.local_shell.length"
            class="grid items-stretch gap-3 [grid-template-columns:repeat(auto-fill,minmax(240px,1fr))]"
          >
            <DesktopWorkspaceCard
              v-for="workspace in grouped.local_shell"
              :key="workspace.workspaceId"
              :workspace="workspace"
              @open="router.push(`/desktop/workspaces/${workspace.workspaceId}`)"
              @primary="togglePrimaryWorkspace"
              @favorite="toggleFavorite"
              @delete="deletingWorkspace = workspace"
            />
          </div>
          <NEmpty v-else description="暂无本地 Shell 工作区" />
        </section>

        <section class="desktop-panel-strong space-y-3 p-4">
          <div class="flex items-center justify-between gap-3">
            <div>
              <div class="desktop-kicker">Remote Workspace</div>
              <div class="mt-1 text-sm font-semibold text-slate-900">远程工作区</div>
              <div class="mt-1 text-xs text-[var(--desktop-soft)]">远程申请和远程 Shell 统一展示在这一个列表里</div>
            </div>
            <div class="flex items-center gap-2">
              <NButton
                v-if="!cloudSession?.loggedIn"
                size="small"
                tertiary
                @click="router.push({ path: '/desktop/login', query: { redirect: '/desktop/workspaces' } })"
              >
                前往云端登录
              </NButton>
              <NButton
                v-else
                size="small"
                type="primary"
                strong
                class="desktop-elevated-button"
                @click="requestModalVisible = true"
              >
                申请远程 Claw 实例
              </NButton>
              <NButton
                v-if="cloudSession?.loggedIn"
                size="small"
                tertiary
                :loading="remoteLoading"
                @click="refreshRemoteSection"
              >
                刷新
              </NButton>
            </div>
          </div>

          <NAlert v-if="remoteErrorMessage" type="error" :show-icon="false" class="rounded-2xl">
            {{ remoteErrorMessage }}
          </NAlert>
          <NAlert v-if="remoteRequestErrorMessage" type="error" :show-icon="false" class="rounded-2xl">
            {{ remoteRequestErrorMessage }}
          </NAlert>
          <NEmpty
            v-else-if="!cloudSession?.loggedIn"
            description="登录云端账号后，这里会展示远程申请进度和可用的远程工作区。"
          />
          <NSpin v-else :show="remoteLoading">
            <div
              v-if="remoteEntries.length"
              class="grid items-stretch gap-3 [grid-template-columns:repeat(auto-fill,minmax(260px,1fr))]"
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
                  :restarting="restartingRemoteWorkspaceId === getRemoteWorkspace(entry).workspace.remoteInstanceId"
                  :deleting="deletingRemoteWorkspaceId === getRemoteWorkspace(entry).workspace.remoteInstanceId"
                  @open="openRemoteWorkspace"
                  @primary="togglePrimaryWorkspace"
                  @edit="editingRemoteWorkspace = $event"
                  @restart="restartRemoteWorkspace"
                  @delete="deletingRemoteWorkspace = $event"
                />
              </template>
            </div>
            <NEmpty v-else description="当前账号还没有远程申请或可用的远程工作区。" />
          </NSpin>
        </section>
      </div>
    </NSpin>

    <DesktopWorkspaceCreateModal
      v-model:show="createModalVisible"
      :workspace-type="createModalType"
      @created="handleWorkspaceCreated"
    />
    <DesktopRemoteInstanceRequestModal
      v-model:show="requestModalVisible"
      @created="handleRemoteInstanceRequestCreated"
    />
    <DesktopRemoteWorkspaceEditModal
      :show="!!editingRemoteWorkspace"
      :summary="editingRemoteWorkspace"
      @update:show="(value) => { if (!value) editingRemoteWorkspace = null }"
      @updated="handleRemoteWorkspaceUpdated"
    />
    <DesktopConfirmModal
      :show="!!deletingWorkspace"
      title="移除工作区"
      message="这只会移除桌面端索引，不会删除原始文件目录。"
      confirm-text="确认移除"
      danger
      @update:show="(value) => { if (!value) deletingWorkspace = null }"
      @confirm="removeWorkspace"
    />
    <DesktopConfirmModal
      :show="!!deletingRemoteRequest"
      title="删除远程申请"
      message="删除后会清理这次失败/取消的申请记录，并尝试移除它关联的半成品远程实例。"
      confirm-text="确认删除"
      danger
      @update:show="(value) => { if (!value) deletingRemoteRequest = null }"
      @confirm="removeRemoteRequest"
    />
    <DesktopConfirmModal
      :show="!!deletingRemoteWorkspace"
      title="删除远程实例"
      message="这会删除云端远程实例，并移除桌面端保存的远程工作区索引。"
      confirm-text="确认删除"
      danger
      @update:show="(value) => { if (!value) deletingRemoteWorkspace = null }"
      @confirm="removeRemoteWorkspace"
    />
  </div>
</template>
