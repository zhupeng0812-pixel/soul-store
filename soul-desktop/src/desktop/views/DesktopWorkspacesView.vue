<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NButton, NEmpty, NSpin } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopRemoteWorkspaceCard from '../components/DesktopRemoteWorkspaceCard.vue'
import DesktopWorkspaceCard from '../components/DesktopWorkspaceCard.vue'
import DesktopWorkspaceCreateModal from '../components/DesktopWorkspaceCreateModal.vue'
import type {
  DesktopCloudSession,
  DesktopRemoteWorkspaceSummary,
  DesktopWorkspace,
  DesktopWorkspaceType,
} from '../types'

const router = useRouter()
const loading = ref(true)
const remoteLoading = ref(false)
const workspaces = ref<DesktopWorkspace[]>([])
const cloudSession = ref<DesktopCloudSession | null>(null)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const remoteErrorMessage = ref('')
const createModalVisible = ref(false)
const createModalType = ref<DesktopWorkspaceType>('local_temp')
const deletingWorkspace = ref<DesktopWorkspace | null>(null)

const grouped = computed(() => ({
  local_temp: workspaces.value.filter((item) => item.workspaceType === 'local_temp'),
  local_shell: workspaces.value.filter((item) => item.workspaceType === 'local_shell'),
}))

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
      await loadRemoteWorkspaces()
    } else {
      remoteWorkspaces.value = []
      remoteErrorMessage.value = ''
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

async function toggleRemoteFavorite(summary: DesktopRemoteWorkspaceSummary) {
  await desktopApi.workspaces.update(summary.workspace.workspaceId, {
    favorite: !summary.workspace.favorite,
  })
  await loadRemoteWorkspaces()
}

async function openRemoteWorkspace(summary: DesktopRemoteWorkspaceSummary) {
  const workspace = await desktopApi.cloud.openRemoteWorkspace(summary.workspace.remoteInstanceId || '')
  router.push(`/desktop/workspaces/${workspace.workspaceId}`)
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
</script>

<template>
  <div class="desktop-page">
    <!-- 页头 -->
    <div class="desktop-panel-strong shrink-0 flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
      <div>
        <div class="desktop-section-title">工作区</div>
        <div class="desktop-section-copy mt-0.5">本地临时 · 本地 Shell · 远程 Shell</div>
      </div>
      <div class="flex flex-wrap gap-2">
        <NButton size="small" type="primary" strong class="desktop-elevated-button" @click="openCreateModal('local_temp')">
          新建临时工作区
        </NButton>
        <NButton size="small" tertiary strong @click="openCreateModal('local_shell')">
          新建 Shell 工作区
        </NButton>
      </div>
    </div>

    <NSpin :show="loading" class="min-h-0 flex-1">
      <div v-if="workspaces.length" class="space-y-5">

        <!-- 本地临时工作区 -->
        <section class="space-y-3">
          <div class="flex items-center justify-between">
            <div class="desktop-kicker">本地临时工作区</div>
            <span class="text-xs text-[var(--desktop-soft)]">{{ grouped.local_temp.length }} 个</span>
          </div>
          <div
            v-if="grouped.local_temp.length"
            class="grid items-stretch gap-3 [grid-template-columns:repeat(auto-fill,minmax(220px,1fr))]"
          >
            <DesktopWorkspaceCard
              v-for="workspace in grouped.local_temp"
              :key="workspace.workspaceId"
              :workspace="workspace"
              @open="router.push(`/desktop/workspaces/${workspace.workspaceId}`)"
              @favorite="toggleFavorite"
              @delete="deletingWorkspace = workspace"
            />
          </div>
          <NEmpty v-else description="暂无本地临时工作区" />
        </section>

        <!-- 本地 Shell 工作区 -->
        <section class="space-y-3">
          <div class="flex items-center justify-between">
            <div class="desktop-kicker">本地 Shell 工作区</div>
            <span class="text-xs text-[var(--desktop-soft)]">{{ grouped.local_shell.length }} 个</span>
          </div>
          <div
            v-if="grouped.local_shell.length"
            class="grid items-stretch gap-3 [grid-template-columns:repeat(auto-fill,minmax(220px,1fr))]"
          >
            <DesktopWorkspaceCard
              v-for="workspace in grouped.local_shell"
              :key="workspace.workspaceId"
              :workspace="workspace"
              @open="router.push(`/desktop/workspaces/${workspace.workspaceId}`)"
              @favorite="toggleFavorite"
              @delete="deletingWorkspace = workspace"
            />
          </div>
          <NEmpty v-else description="暂无本地 Shell 工作区" />
        </section>

        <!-- 远程 Shell 工作区 -->
        <section class="space-y-3">
          <div class="flex items-center justify-between">
            <div class="desktop-kicker">远程 Shell 工作区</div>
            <div class="flex items-center gap-2">
              <NButton
                v-if="!cloudSession?.loggedIn"
                size="small"
                tertiary
                @click="router.push('/desktop/settings')"
              >
                去登录云端
              </NButton>
              <NButton
                v-else
                size="small"
                tertiary
                :loading="remoteLoading"
                @click="loadRemoteWorkspaces"
              >
                刷新
              </NButton>
            </div>
          </div>

          <NAlert v-if="remoteErrorMessage" type="error" :show-icon="false" class="rounded-2xl">
            {{ remoteErrorMessage }}
          </NAlert>
          <NEmpty
            v-else-if="!cloudSession?.loggedIn"
            description="未登录云端账号，登录后可浏览远程 Shell 工作区"
          />
          <NSpin v-else :show="remoteLoading">
            <div
              v-if="remoteWorkspaces.length"
              class="grid items-stretch gap-3 [grid-template-columns:repeat(auto-fill,minmax(240px,1fr))]"
            >
              <DesktopRemoteWorkspaceCard
                v-for="summary in remoteWorkspaces"
                :key="summary.workspace.workspaceId"
                :summary="summary"
                @open="openRemoteWorkspace"
                @favorite="toggleRemoteFavorite"
              />
            </div>
            <NEmpty v-else description="当前账号还没有可用的远程 Shell 工作区" />
          </NSpin>
        </section>
      </div>
      <NEmpty v-else description="还没有工作区，先创建一个开始" />
    </NSpin>

    <DesktopWorkspaceCreateModal
      v-model:show="createModalVisible"
      :workspace-type="createModalType"
      @created="handleWorkspaceCreated"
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
  </div>
</template>
