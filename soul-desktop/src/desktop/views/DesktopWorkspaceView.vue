<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NAlert, NButton, NEmpty, NSpin } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import DesktopRemoteWorkspaceTree from '../components/DesktopRemoteWorkspaceTree.vue'
import { desktopFeedbackCopy } from '../copy/feedback'
import { useDesktopLayoutChrome } from '../layout/context'
import type {
  DesktopFileEntry,
  DesktopWorkbenchMode,
  DesktopRemoteWorkspaceSummary,
  DesktopSettings,
  DesktopWorkspace,
  DesktopWorkspaceViewState,
} from '../types'
import {
  isFatalRemoteWorkspaceError,
  normalizeDesktopErrorMessage,
} from '../utils/remote-workspace.mjs'
import {
  DesktopWorkspaceContextKey,
  type DesktopWorkspaceContextValue,
} from '../workspace/context'
import {
  buildWorkspaceChatRouteTarget,
  buildWorkspaceDefaultRouteTarget,
  rememberOpenedWorkspace,
} from '../workspace/use-workspace-switcher'

const route = useRoute()
const router = useRouter()
const desktopCommands = useDesktopCommands()
const layoutChrome = useDesktopLayoutChrome()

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
let pendingPersistWorkspaceId: string | null = null
let pendingPersistState: DesktopWorkspaceViewState | null = null
let loadWorkspaceToken = 0
let unregisterCommands: (() => void) | null = null

const workspaceId = computed(() => String(route.params.workspaceId || ''))
const isRemoteWorkspace = computed(() => workspace.value?.workspaceType === 'remote_shell')
const remoteBridgeOffline = computed(() => remoteWorkspaceSummary.value?.bridgeConnected === false)
const activeExpandedPaths = computed(() => workspaceState.value?.expandedKeys || [])
const showRemoteWorkspaceTree = computed(() => !layoutChrome.sidebarCollapsed.value)
const remoteWorkspaceLayoutClass = computed(() =>
  showRemoteWorkspaceTree.value
    ? 'grid-cols-[auto_minmax(0,1fr)]'
    : 'grid-cols-[minmax(0,1fr)]',
)

function normalizeWorkbenchMode(value: unknown): DesktopWorkbenchMode | null {
  return value === 'chat' || value === 'split' || value === 'file' ? value : null
}

function resolveExplicitWorkbenchModeFromRoute(): DesktopWorkbenchMode | null {
  if (route.name === 'DesktopWorkspaceFiles') {
    return 'file'
  }
  if (route.name !== 'DesktopWorkspace') {
    return null
  }
  return normalizeWorkbenchMode(route.query.mode)
}

function ensureCompatibleWorkspaceRoute() {
  if (
    (route.name === 'DesktopWorkspaceCron' || route.name === 'DesktopWorkspaceSkills')
    && workspace.value?.workspaceType !== 'remote_shell'
  ) {
    void router.replace(buildWorkspaceDefaultRouteTarget(workspaceId.value))
    return
  }

  if (route.name === 'DesktopWorkspace' && !route.query.mode) {
    const preferredMode = normalizeWorkbenchMode(workspaceState.value?.lastWorkbenchMode) || 'split'
    if (preferredMode === 'file') {
      void router.replace(`/desktop/workspaces/${workspaceId.value}/files`)
      return
    }
    if (preferredMode === 'split') {
      void router.replace({
        path: `/desktop/workspaces/${workspaceId.value}`,
        query: { mode: 'split' },
      })
    }
  }
}

function syncWorkbenchModePreferenceFromRoute() {
  const nextMode = resolveExplicitWorkbenchModeFromRoute()
  if (!nextMode || workspaceState.value?.lastWorkbenchMode === nextMode) {
    return
  }
  persistWorkspaceState({ lastWorkbenchMode: nextMode })
}

async function flushPendingWorkspaceState() {
  if (!pendingPersistWorkspaceId || !pendingPersistState) return
  const workspaceIdToPersist = pendingPersistWorkspaceId
  const stateToPersist = pendingPersistState
  pendingPersistWorkspaceId = null
  pendingPersistState = null
  if (persistTimer) {
    clearTimeout(persistTimer)
    persistTimer = null
  }
  await desktopApi.workspaceView.updateState(workspaceIdToPersist, stateToPersist).catch(() => {})
}

function persistWorkspaceState(patch: Partial<DesktopWorkspaceViewState>) {
  if (!workspace.value) return
  const nextState: DesktopWorkspaceViewState = {
    workspaceId: workspace.value.workspaceId,
    selectedFile: workspaceState.value?.selectedFile || null,
    expandedKeys: workspaceState.value?.expandedKeys || [],
    openTabs: workspaceState.value?.openTabs || [],
    activeTab: workspaceState.value?.activeTab || null,
    lastSessionId: workspaceState.value?.lastSessionId || null,
    preferredRemoteModel: workspaceState.value?.preferredRemoteModel || null,
    lastWorkbenchMode: workspaceState.value?.lastWorkbenchMode || null,
    updatedAt: new Date().toISOString(),
    ...workspaceState.value,
    ...patch,
  }
  workspaceState.value = nextState
  pendingPersistWorkspaceId = nextState.workspaceId
  pendingPersistState = nextState
  if (persistTimer) {
    clearTimeout(persistTimer)
  }
  persistTimer = setTimeout(() => {
    void flushPendingWorkspaceState()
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
    return
  }
  updateSelectedFile(null)
}

async function hydrateRemoteWorkspaceSummary(
  targetWorkspace: DesktopWorkspace,
  requestToken = loadWorkspaceToken,
) {
  if (targetWorkspace.workspaceType !== 'remote_shell' || !targetWorkspace.remoteInstanceId) {
    return
  }
  try {
    const cloudSession = await desktopApi.cloud.getSession()
    if (!cloudSession.loggedIn) return
    const summaries = await desktopApi.cloud.listRemoteWorkspaces()
    if (requestToken !== loadWorkspaceToken) return
    if (workspace.value?.workspaceId !== targetWorkspace.workspaceId) return
    const matched =
      summaries.find(
        (item) => item.workspace.remoteInstanceId === targetWorkspace.remoteInstanceId,
      ) || null
    if (!matched) {
      remoteFatalError.value = '远程资源不存在或当前账号不可见'
    } else {
      applyRemoteSummary(matched)
      remoteWarning.value = null
    }
  } catch (error) {
    if (requestToken !== loadWorkspaceToken) return
    if (workspace.value?.workspaceId !== targetWorkspace.workspaceId) return
    const detail =
      normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspace.remoteValidateFailed
    if (isFatalRemoteWorkspaceError(detail)) {
      remoteFatalError.value = detail
    } else {
      remoteWarning.value = detail
    }
  }
}

async function loadWorkspace() {
  const requestToken = ++loadWorkspaceToken
  loading.value = true
  remoteWorkspaceSummary.value = null
  remoteFatalError.value = null
  remoteWarning.value = null
  try {
    void flushPendingWorkspaceState()
    const [nextWorkspace, nextSettings, nextWorkspaceState] = await Promise.all([
      desktopApi.workspaces.get(workspaceId.value),
      desktopApi.settings.get(),
      desktopApi.workspaceView.getState(workspaceId.value),
    ])
    if (requestToken !== loadWorkspaceToken) return
    workspace.value = nextWorkspace
    settings.value = nextSettings
    workspaceState.value = nextWorkspace && nextWorkspaceState ? nextWorkspaceState : null
    selectedPath.value = nextWorkspaceState?.selectedFile || null
    selectedEntry.value = null
    ensureCompatibleWorkspaceRoute()
    syncWorkbenchModePreferenceFromRoute()
    if (!workspace.value) {
      return
    }
    loading.value = false
    void desktopApi.workspaces.touch(workspace.value.workspaceId).catch(() => {})
    void hydrateRemoteWorkspaceSummary(workspace.value, requestToken)
  } finally {
    if (requestToken === loadWorkspaceToken) {
      loading.value = false
    }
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
    const detail =
      normalizeDesktopErrorMessage(error) || desktopFeedbackCopy.workspace.remoteRefreshFailed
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

watch(
  () => [
    route.name,
    String(route.query.mode || ''),
    workspace.value?.workspaceType,
    workspaceId.value,
    workspaceState.value?.lastWorkbenchMode,
  ],
  () => {
    ensureCompatibleWorkspaceRoute()
    syncWorkbenchModePreferenceFromRoute()
  },
)

watch(
  () => [workspace.value?.workspaceId, workspace.value?.name, workspace.value?.workspaceType] as const,
  () => {
    if (!workspace.value) return
    rememberOpenedWorkspace(workspace.value)
  },
  { immediate: true },
)

onMounted(() => {
  loadWorkspace().catch(() => {})
  unregisterCommands = desktopCommands.registerCommands([
    {
      id: 'workspace.open-chat',
      title: '切换到对话模式',
      description: '打开当前工作区对话视图',
      scope: 'workspace',
      defaultShortcut: 'Mod+1',
      when: ({ workspaceId: activeWorkspaceId }) => Boolean(activeWorkspaceId),
      run: async () => {
        if (!workspaceId.value) return
        await router.push(buildWorkspaceChatRouteTarget(workspaceId.value))
      },
    },
    {
      id: 'workspace.open-split',
      title: '切换到协作模式',
      description: '打开当前工作区协作分栏视图',
      scope: 'workspace',
      defaultShortcut: 'Mod+2',
      when: ({ workspaceId: activeWorkspaceId }) => Boolean(activeWorkspaceId),
      run: async () => {
        if (!workspaceId.value) return
        await router.push({
          path: `/desktop/workspaces/${workspaceId.value}`,
          query: { mode: 'split' },
        })
      },
    },
    {
      id: 'workspace.open-files',
      title: '切换到文件模式',
      description: '打开当前工作区文件视图',
      scope: 'workspace',
      defaultShortcut: 'Mod+3',
      when: ({ workspaceId: activeWorkspaceId }) => Boolean(activeWorkspaceId),
      run: async () => {
        if (!workspaceId.value) return
        await router.push(`/desktop/workspaces/${workspaceId.value}/files`)
      },
    },
    {
      id: 'workspace.open-runtime',
      title: '切换到运行时面板',
      description: '打开当前工作区运行时视图',
      scope: 'workspace',
      defaultShortcut: 'Mod+4',
      when: ({ workspaceId: activeWorkspaceId }) => Boolean(activeWorkspaceId),
      run: async () => {
        if (!workspaceId.value) return
        await router.push(`/desktop/workspaces/${workspaceId.value}/runtime`)
      },
    },
  ])
})

onBeforeUnmount(() => {
  void flushPendingWorkspaceState()
  unregisterCommands?.()
  unregisterCommands = null
})
</script>

<template>
  <div
    v-if="loading && !workspace"
    class="flex h-full min-h-0 items-center justify-center"
  >
    <NSpin size="large" :description="desktopFeedbackCopy.workspace.loading" />
  </div>

  <div v-else-if="workspace" class="flex h-full min-h-0 flex-col overflow-hidden">
    <NAlert v-if="remoteWarning" type="warning" :show-icon="false" class="mx-4 mb-2 shrink-0">
      {{ remoteWarning }}
    </NAlert>

    <div
      v-if="remoteFatalError"
      class="desktop-panel-strong mx-4 mb-4 flex min-h-0 flex-1 flex-col items-start justify-center gap-4 p-6"
    >
      <div class="desktop-kicker">Runtime Access</div>
      <div class="text-lg font-semibold tracking-[-0.03em]">
        {{ desktopFeedbackCopy.workspace.remoteAccessUnavailable }}
      </div>
      <div class="max-w-xl text-sm leading-7 text-[var(--desktop-muted)]">
        {{ remoteFatalError }}
      </div>
      <div class="flex gap-2">
        <NButton tertiary @click="router.push('/desktop/workspaces')">
          {{ desktopFeedbackCopy.workspace.backToList }}
        </NButton>
        <NButton
          type="primary"
          strong
          @click="router.push({ path: '/desktop/login', query: { redirect: route.fullPath } })"
        >
          {{ desktopFeedbackCopy.workspace.goToLogin }}
        </NButton>
      </div>
    </div>

    <div v-else class="min-h-0 flex-1 overflow-hidden">
      <div
        v-if="isRemoteWorkspace"
        class="grid h-full min-h-0 min-w-0 gap-1.5 overflow-hidden"
        :class="remoteWorkspaceLayoutClass"
      >
        <DesktopRemoteWorkspaceTree
          v-if="showRemoteWorkspaceTree"
          :current-workspace-id="workspace.workspaceId"
          :current-session-id="workspaceState?.lastSessionId || null"
          :collapsed="layoutChrome.sidebarCollapsed.value"
        />
        <div class="min-h-0 min-w-0 flex-1 overflow-hidden">
          <router-view />
        </div>
      </div>

      <router-view v-else />
    </div>
  </div>

  <div v-else class="flex h-full min-h-0 items-center justify-center">
    <NEmpty :description="desktopFeedbackCopy.workspace.missing" />
  </div>
</template>
