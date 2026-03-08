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
    <div class="desktop-panel-strong flex flex-wrap items-center justify-between gap-3 p-5">
      <div>
        <div class="desktop-section-title">工作区总览</div>
        <div class="desktop-section-copy">
          Sprint A 只交付本地工作区闭环。远程 Shell 工作区将在 Sprint C 补强。
        </div>
      </div>
      <div class="flex flex-wrap gap-2">
        <NButton type="primary" strong class="desktop-elevated-button" @click="openCreateModal('local_temp')">新建临时工作区</NButton>
        <NButton tertiary strong @click="openCreateModal('local_shell')">新建本地 Shell 工作区</NButton>
      </div>
    </div>

    <NSpin :show="loading">
      <template v-if="workspaces.length">
        <section class="space-y-4">
          <div class="desktop-kicker">本地临时工作区</div>
          <div
            v-if="grouped.local_temp.length"
            class="grid items-stretch gap-4 [grid-template-columns:repeat(auto-fit,minmax(240px,1fr))]"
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

        <section class="space-y-4">
          <div class="desktop-kicker">本地 Shell 工作区</div>
          <div
            v-if="grouped.local_shell.length"
            class="grid items-stretch gap-4 [grid-template-columns:repeat(auto-fit,minmax(240px,1fr))]"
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

        <section class="space-y-4">
          <div class="desktop-kicker">远程 Shell 工作区</div>
          <div class="desktop-panel-muted p-5">
            <div class="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div class="text-sm font-medium text-[var(--desktop-text)]">云端实例工作区</div>
                <div class="mt-2 text-sm leading-7 text-[var(--desktop-muted)]">
                  只展示当前账号有权限访问的远程 Shell 实例。远程工作区统一复用桌面端工作区骨架。
                </div>
              </div>
              <div class="flex flex-wrap gap-2">
                <NButton v-if="!cloudSession?.loggedIn" tertiary @click="router.push('/desktop/settings')">
                  去登录云端
                </NButton>
                <NButton v-else tertiary :loading="remoteLoading" @click="loadRemoteWorkspaces">
                  刷新远程列表
                </NButton>
              </div>
            </div>
          </div>

          <NAlert v-if="remoteErrorMessage" type="error">
            {{ remoteErrorMessage }}
          </NAlert>
          <NEmpty
            v-else-if="!cloudSession?.loggedIn"
            description="当前未登录云端账号，登录后可浏览远程 Shell 工作区。"
          />
          <NSpin v-else :show="remoteLoading">
            <div
              v-if="remoteWorkspaces.length"
              class="grid items-stretch gap-4 [grid-template-columns:repeat(auto-fit,minmax(260px,1fr))]"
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
      </template>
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
