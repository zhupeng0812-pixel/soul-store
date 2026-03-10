<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NAlert, NButton, NEmpty, NSpin } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import type {
  DesktopFileEntry,
  DesktopRemoteWorkspaceSummary,
  DesktopSettings,
  DesktopWorkspace,
  DesktopWorkspaceViewState,
} from '../types'
import { isFatalRemoteWorkspaceError } from '../utils/remote-workspace.mjs'
import {
  DesktopWorkspaceContextKey,
  type DesktopWorkspaceContextValue,
} from '../workspace/context'

const route = useRoute()
const router = useRouter()

const workspace = ref<DesktopWorkspace | null>(null)
const workspaceState = ref<DesktopWorkspaceViewState | null>(null)
const settings = ref<DesktopSettings | null>(null)
const selectedEntry = ref<DesktopFileEntry | null>(null)
const selectedPath = ref<string | null>(null)
const loading = ref(true)
const refreshingRemote = ref(false)
const remoteWorkspaceSummary = ref<DesktopRemoteWorkspaceSummary | null>(null)
const remoteFatalError = ref<string | null>(null)
const remoteWarning = ref<string | null>(null)
const restartingRemoteWorkspace = ref(false)
const deletingRemoteWorkspace = ref(false)

let persistTimer: ReturnType<typeof setTimeout> | null = null

const workspaceId = computed(() => String(route.params.workspaceId || ''))
const isRemoteWorkspace = computed(() => workspace.value?.workspaceType === 'remote_shell')
const remoteBridgeOffline = computed(() => remoteWorkspaceSummary.value?.bridgeConnected === false)
const activeExpandedPaths = computed(() => workspaceState.value?.expandedKeys || [])
const sectionTabs = computed(() => {
  if (!workspace.value) return []
  return [
    {
      key: 'collaborate',
      label: '协作',
      to: `/desktop/workspaces/${workspace.value.workspaceId}`,
      active: route.name === 'DesktopWorkspace',
    },
    {
      key: 'files',
      label: '文件',
      to: `/desktop/workspaces/${workspace.value.workspaceId}/files`,
      active: route.name === 'DesktopWorkspaceFiles',
    },
    {
      key: 'runtime',
      label: '运行时',
      to: `/desktop/workspaces/${workspace.value.workspaceId}/runtime`,
      active: route.name === 'DesktopWorkspaceRuntime',
    },
  ]
})

function persistWorkspaceState(patch: Partial<DesktopWorkspaceViewState>) {
  if (!workspace.value) return
  workspaceState.value = {
    workspaceId: workspace.value.workspaceId,
    selectedFile: workspaceState.value?.selectedFile || null,
    expandedKeys: workspaceState.value?.expandedKeys || [],
    openTabs: workspaceState.value?.openTabs || [],
    activeTab: workspaceState.value?.activeTab || null,
    lastSessionId: workspaceState.value?.lastSessionId || null,
    preferredRemoteModel: workspaceState.value?.preferredRemoteModel || null,
    updatedAt: new Date().toISOString(),
    ...workspaceState.value,
    ...patch,
  }
  if (persistTimer) {
    clearTimeout(persistTimer)
  }
  persistTimer = setTimeout(() => {
    desktopApi.workspaceView
      .updateState(workspace.value!.workspaceId, workspaceState.value || {})
      .catch(() => {})
  }, 120)
}

function applyRemoteSummary(summary: DesktopRemoteWorkspaceSummary | null) {
  remoteWorkspaceSummary.value = summary
  if (summary) {
    workspace.value = summary.workspace
    remoteFatalError.value = null
  }
}

function updateSelectedFile(filePath: string | null) {
  selectedPath.value = filePath
  persistWorkspaceState({ selectedFile: filePath })
}

function updateSelectedEntry(entry: DesktopFileEntry | null) {
  selectedEntry.value = entry
  if (entry && !entry.isDir) {
    updateSelectedFile(entry.relativePath)
  }
}

async function loadWorkspace() {
  loading.value = true
  try {
    const [nextWorkspace, nextSettings] = await Promise.all([
      desktopApi.workspaces.get(workspaceId.value),
      desktopApi.settings.get(),
    ])
    workspace.value = nextWorkspace
    settings.value = nextSettings
    selectedEntry.value = null
    if (!workspace.value) {
      return
    }

    remoteWorkspaceSummary.value = null
    remoteFatalError.value = null
    remoteWarning.value = null

    if (workspace.value.workspaceType === 'remote_shell' && workspace.value.remoteInstanceId) {
      const cloudSession = await desktopApi.cloud.getSession()
      if (cloudSession.loggedIn) {
        try {
          const summaries = await desktopApi.cloud.listRemoteWorkspaces()
          const matched =
            summaries.find(
              (item) => item.workspace.remoteInstanceId === workspace.value?.remoteInstanceId,
            ) || null
          if (!matched) {
            remoteFatalError.value = '远程资源不存在或当前账号不可见'
          } else {
            applyRemoteSummary(matched)
          }
        } catch (error) {
          const detail = error instanceof Error ? error.message : '远程工作区校验失败'
          if (isFatalRemoteWorkspaceError(detail)) {
            remoteFatalError.value = detail
          } else {
            remoteWarning.value = detail
          }
        }
      }
    }

    await desktopApi.workspaces.touch(workspace.value.workspaceId)
    workspaceState.value = await desktopApi.workspaceView.getState(workspace.value.workspaceId)
    selectedPath.value = workspaceState.value?.selectedFile || null
  } finally {
    loading.value = false
  }
}

async function refreshRemoteWorkspace() {
  if (!workspace.value?.remoteInstanceId) return
  refreshingRemote.value = true
  try {
    const summaries = await desktopApi.cloud.listRemoteWorkspaces()
    const matched =
      summaries.find((item) => item.workspace.remoteInstanceId === workspace.value?.remoteInstanceId) ||
      null
    applyRemoteSummary(matched)
    remoteFatalError.value = matched ? null : '远程资源不存在或当前账号不可见'
    remoteWarning.value = null
  } catch (error) {
    const detail = error instanceof Error ? error.message : '刷新远程工作区失败'
    if (isFatalRemoteWorkspaceError(detail)) {
      remoteFatalError.value = detail
    } else {
      remoteWarning.value = detail
    }
  } finally {
    refreshingRemote.value = false
  }
}

const context: DesktopWorkspaceContextValue = {
  workspace,
  workspaceState,
  settings,
  selectedEntry,
  selectedPath,
  activeExpandedPaths,
  isRemoteWorkspace,
  remoteWorkspaceSummary,
  remoteBridgeOffline,
  remoteFatalError,
  remoteWarning,
  loading,
  refreshingRemote,
  restartingRemoteWorkspace,
  deletingRemoteWorkspace,
  reloadWorkspace: loadWorkspace,
  refreshRemoteWorkspace,
  applyRemoteSummary,
  persistWorkspaceState,
  updateSelectedEntry,
  updateSelectedFile,
  updateExpandedKeys: (keys) => persistWorkspaceState({ expandedKeys: keys }),
  updatePreviewState: (patch) => persistWorkspaceState(patch),
  setLastSessionId: (sessionId) => persistWorkspaceState({ lastSessionId: sessionId }),
}

provide(DesktopWorkspaceContextKey, context)

watch(
  () => workspaceId.value,
  () => {
    loadWorkspace().catch(() => {})
  },
)

onMounted(() => {
  loadWorkspace().catch(() => {})
})

onBeforeUnmount(() => {
  if (persistTimer) {
    clearTimeout(persistTimer)
  }
})
</script>

<template>
  <div
    v-if="loading && !workspace"
    class="flex h-full min-h-0 items-center justify-center"
  >
    <NSpin size="large" />
  </div>

  <div v-else-if="workspace" class="flex h-full min-h-0 flex-col overflow-hidden">
    <div class="flex shrink-0 flex-wrap items-center gap-2 px-4 pb-2 pt-0">
      <button
        v-for="tab in sectionTabs"
        :key="tab.key"
        type="button"
        class="rounded-full px-4 py-2 text-[12px] font-medium transition"
        :class="
          tab.active
            ? 'bg-[var(--desktop-brand)] text-white shadow-[0_12px_28px_rgba(40,56,74,0.18)]'
            : 'bg-[var(--desktop-panel-muted)] text-[var(--desktop-muted)] hover:bg-black/5 hover:text-slate-900'
        "
        @click="router.push(tab.to)"
      >
        {{ tab.label }}
      </button>
    </div>

    <NAlert v-if="remoteWarning" type="warning" :show-icon="false" class="mx-4 mb-2 shrink-0">
      {{ remoteWarning }}
    </NAlert>

    <div
      v-if="remoteFatalError"
      class="desktop-panel-strong mx-4 mb-4 flex min-h-0 flex-1 flex-col items-start justify-center gap-4 p-6"
    >
      <div class="desktop-kicker">Runtime Access</div>
      <div class="text-lg font-semibold tracking-[-0.03em]">当前工作区运行时不可访问</div>
      <div class="max-w-xl text-sm leading-7 text-[var(--desktop-muted)]">
        {{ remoteFatalError }}
      </div>
      <div class="flex gap-2">
        <NButton tertiary @click="router.push('/desktop/workspaces')">返回工作区列表</NButton>
        <NButton
          type="primary"
          strong
          @click="router.push({ path: '/desktop/login', query: { redirect: route.fullPath } })"
        >
          去登录页
        </NButton>
      </div>
    </div>

    <div v-else class="min-h-0 flex-1 overflow-hidden px-4 pb-4">
      <router-view />
    </div>
  </div>

  <div v-else class="flex h-full min-h-0 items-center justify-center">
    <NEmpty description="工作区不存在或已被移除" />
  </div>
</template>
