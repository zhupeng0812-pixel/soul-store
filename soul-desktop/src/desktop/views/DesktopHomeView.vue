<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NEmpty, NSpin, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { desktopFeedbackCopy, resolveDesktopFeedbackMessage } from '../copy/feedback'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopRemoteWorkspaceCard from '../components/DesktopRemoteWorkspaceCard.vue'
import { filterRemoteWorkspacesForSession, normalizeRemoteInstanceId } from '../utils/remote-workspace.mjs'
import type { DesktopCloudSession, DesktopLaunchState, DesktopRemoteWorkspaceSummary, DesktopWorkspace } from '../types'

const router = useRouter()
const message = useMessage()
const loading = ref(true)
const allWorkspaces = ref<DesktopWorkspace[]>([])
const cloudSession = ref<DesktopCloudSession | null>(null)
const remoteWorkspaceSessionScope = ref({ serverOrigin: '', accountId: '' })
const onboardingCompleted = ref(false)
const remoteWorkspaceSummaries = ref<DesktopRemoteWorkspaceSummary[]>([])
const deletingRemoteWorkspace = ref<DesktopRemoteWorkspaceSummary | null>(null)
const restartingRemoteWorkspaceId = ref<string | null>(null)
const deletingRemoteWorkspaceId = ref<string | null>(null)
const launchState = ref<DesktopLaunchState | null>(null)
const resumeDismissed = ref(false)
const resumeDismissedStorageKey = 'desktop-home-resume-dismissed'

const scopedRemoteWorkspaces = computed(() =>
  filterRemoteWorkspacesForSession(allWorkspaces.value, remoteWorkspaceSessionScope.value),
)

const recentWorkspaces = computed(() => scopedRemoteWorkspaces.value.slice(0, 6))

const primaryWorkspace = computed(
  () => scopedRemoteWorkspaces.value.find((item) => item.primary && item.workspaceType === 'remote_shell') || null,
)

const canResumeLastWorkspace = computed(
  () =>
    !!launchState.value?.lastOpenedWorkspaceId &&
    scopedRemoteWorkspaces.value.some(
      (item) =>
        item.workspaceId === launchState.value?.lastOpenedWorkspaceId &&
        item.workspaceType === 'remote_shell',
    ),
)

const resumeRecoveryKey = computed(() => {
  if (!launchState.value?.lastOpenedWorkspaceId) return ''
  return [
    launchState.value.lastOpenedWorkspaceId,
    launchState.value.lastLaunchAt || '',
    launchState.value.lastExitAt || '',
    launchState.value.previousExitWasClean ? 'clean' : 'dirty',
  ].join(':')
})

const showResumeActions = computed(() => canResumeLastWorkspace.value && !resumeDismissed.value)

function buildFallbackRemoteWorkspaceSummary(workspace: DesktopWorkspace): DesktopRemoteWorkspaceSummary {
  return {
    workspace,
    bridgeConnected: false,
    deployStatus: '',
    modelName: null,
    soulId: null,
    ownerId: null,
    orgId: null,
    updatedAt: workspace.updatedAt,
  }
}

const recentRemoteWorkspaceSummaries = computed<DesktopRemoteWorkspaceSummary[]>(() => {
  const summariesByWorkspaceId = new Map(
    remoteWorkspaceSummaries.value.map((summary) => [summary.workspace.workspaceId, summary]),
  )
  const summariesByInstanceId = new Map(
    remoteWorkspaceSummaries.value.map((summary) => [
      normalizeRemoteInstanceId(summary.workspace.remoteInstanceId),
      summary,
    ]),
  )

  return recentWorkspaces.value.map((workspace) => {
    const normalizedInstanceId = normalizeRemoteInstanceId(workspace.remoteInstanceId)
    return (
      summariesByWorkspaceId.get(workspace.workspaceId) ||
      summariesByInstanceId.get(normalizedInstanceId) ||
      buildFallbackRemoteWorkspaceSummary(workspace)
    )
  })
})

function readDismissedRecoveryKey() {
  try {
    return window.localStorage.getItem(resumeDismissedStorageKey) || ''
  } catch {
    return ''
  }
}

function writeDismissedRecoveryKey(value: string) {
  try {
    window.localStorage.setItem(resumeDismissedStorageKey, value)
  } catch {
    // Ignore localStorage failures; the UI can still hide for the current session.
  }
}

function syncResumeDismissedState() {
  resumeDismissed.value = Boolean(
    resumeRecoveryKey.value && readDismissedRecoveryKey() === resumeRecoveryKey.value,
  )
}

async function load() {
  loading.value = true
  try {
    const [all, settings, nextLaunchState, nextRemoteWorkspaceSummaries, nextCloudSession] = await Promise.all([
      desktopApi.workspaces.list(),
      desktopApi.settings.get(),
      desktopApi.app.getLaunchState(),
      desktopApi.cloud.listRemoteWorkspaces().catch(() => []),
      desktopApi.cloud.getSession().catch(() => ({ loggedIn: false, serverUrl: '', status: 'disconnected' as const, user: null })),
    ])
    allWorkspaces.value = all
    cloudSession.value = nextCloudSession
    remoteWorkspaceSessionScope.value = {
      serverOrigin: (nextCloudSession.loggedIn ? nextCloudSession.serverUrl : settings.account?.serverUrl) || '',
      accountId: nextCloudSession.loggedIn ? nextCloudSession.user?.id || '' : '',
    }
    remoteWorkspaceSummaries.value = nextRemoteWorkspaceSummaries
    onboardingCompleted.value = settings.onboardingCompleted
    launchState.value = nextLaunchState
    syncResumeDismissedState()
    const nextScopedRemoteWorkspaces = filterRemoteWorkspacesForSession(all, remoteWorkspaceSessionScope.value)
    const nextPrimaryWorkspace = nextScopedRemoteWorkspaces.find(
      (item) => item.primary && item.workspaceType === 'remote_shell',
    ) || null
    const canResume = Boolean(
      nextLaunchState.lastOpenedWorkspaceId &&
      nextScopedRemoteWorkspaces.some(
        (item) =>
          item.workspaceId === nextLaunchState.lastOpenedWorkspaceId &&
          item.workspaceType === 'remote_shell',
      ),
    )
    if (
      nextPrimaryWorkspace &&
      router.currentRoute.value.name === 'DesktopHome' &&
      (nextLaunchState.previousExitWasClean || !canResume)
    ) {
      router.replace(`/desktop/workspaces/${nextPrimaryWorkspace.workspaceId}`)
    }
  } finally {
    loading.value = false
  }
}

async function completeOnboarding() {
  await desktopApi.settings.set({ onboardingCompleted: true })
  onboardingCompleted.value = true
  message.success(desktopFeedbackCopy.home.onboardingCompleted)
}

async function openRemoteWorkspace(summary: DesktopRemoteWorkspaceSummary) {
  if (!summary.workspace.remoteInstanceId) {
    router.push(`/desktop/workspaces/${summary.workspace.workspaceId}`)
    return
  }
  const workspace = await desktopApi.cloud.openRemoteWorkspace(summary.workspace.remoteInstanceId)
  router.push(`/desktop/workspaces/${workspace.workspaceId}`)
}

async function restartRemoteWorkspace(summary: DesktopRemoteWorkspaceSummary) {
  const instanceId = summary.workspace.remoteInstanceId || ''
  if (!instanceId) return
  const normalizedInstanceId = normalizeRemoteInstanceId(instanceId)
  restartingRemoteWorkspaceId.value = instanceId
  try {
    const nextSummary = await desktopApi.cloud.restartRemoteWorkspace(instanceId)
    remoteWorkspaceSummaries.value = remoteWorkspaceSummaries.value.map((item) =>
      normalizeRemoteInstanceId(item.workspace.remoteInstanceId) === normalizedInstanceId ? nextSummary : item,
    )
    message.success(desktopFeedbackCopy.home.remoteRestarted)
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, desktopFeedbackCopy.home.remoteRestartFailed))
  } finally {
    restartingRemoteWorkspaceId.value = null
  }
}

async function removeRemoteWorkspace() {
  if (!deletingRemoteWorkspace.value?.workspace.remoteInstanceId) return
  const instanceId = deletingRemoteWorkspace.value.workspace.remoteInstanceId
  deletingRemoteWorkspaceId.value = instanceId
  try {
    await desktopApi.cloud.deleteRemoteWorkspace(instanceId)
    deletingRemoteWorkspace.value = null
    message.success(desktopFeedbackCopy.home.remoteDeleted)
    await load()
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, desktopFeedbackCopy.home.remoteDeleteFailed))
  } finally {
    deletingRemoteWorkspaceId.value = null
  }
}

function resumeLastWorkspace() {
  if (!launchState.value?.lastOpenedWorkspaceId) return
  resumeDismissed.value = true
  if (resumeRecoveryKey.value) {
    writeDismissedRecoveryKey(resumeRecoveryKey.value)
  }
  router.push(`/desktop/workspaces/${launchState.value.lastOpenedWorkspaceId}`)
}

function openPrimaryWorkspace() {
  if (!primaryWorkspace.value) return
  router.push(`/desktop/workspaces/${primaryWorkspace.value.workspaceId}`)
}

onMounted(() => {
  load().catch(() => {})
})
</script>

<template>
  <div class="desktop-page">
    <section
      v-if="launchState && false"
      class="desktop-panel-strong shrink-0 border-rose-200 bg-rose-50/90 px-5 py-3.5"
    >
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="min-w-0">
          <div class="text-sm font-semibold text-rose-900">检测到上次退出可能不完整</div>
          <div class="mt-0.5 text-xs leading-6 text-rose-800">
            上次文件：<span class="font-medium">{{ launchState?.lastOpenedFile || '未记录' }}</span>
          </div>
        </div>
        <NButton size="small" type="primary" strong @click="resumeLastWorkspace">恢复工作区</NButton>
      </div>
    </section>

    <section
      v-if="!onboardingCompleted"
      class="desktop-panel-strong shrink-0 border-amber-200 bg-amber-50/90 px-5 py-4"
    >
      <div class="flex items-start justify-between gap-4">
        <div>
          <div class="text-sm font-semibold text-amber-950">首次使用引导</div>
          <div class="mt-2 space-y-1 text-xs leading-6 text-amber-900">
            <div>• 远程工作区：在云端实例里统一管理任务、文件和模型。</div>
            <div>• 工作区列表：查看远程申请进度、打开远程实例、执行远程运维。</div>
            <div>• 设置页：继续配置模型、账户和桌面端行为。</div>
          </div>
        </div>
        <NButton size="small" type="primary" strong @click="completeOnboarding">知道了</NButton>
      </div>
    </section>

    <section class="desktop-panel-strong shrink-0 overflow-hidden">
      <div class="grid gap-5 px-5 py-5 xl:grid-cols-[minmax(0,1.3fr)_minmax(320px,0.9fr)] xl:items-start">
        <div class="min-w-0 flex-1">
          <div class="inline-flex rounded-full bg-[var(--desktop-brand-soft)] px-3 py-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-brand-strong)]">
            Soul Desktop
          </div>
          <h1 class="mt-4 max-w-[16ch] text-[30px] font-semibold tracking-[-0.045em] text-slate-900">
            让远程工作区成为桌面端的唯一主入口
          </h1>
          <p class="mt-3 max-w-xl text-[13px] leading-7 text-[var(--desktop-muted)]">
            在桌面端里统一管理远程实例、任务、文件和模型入口。本地工作区入口已隐藏，首页和列表都只保留远程协作流。
          </p>
          <div class="mt-5 flex flex-wrap gap-2">
            <NButton size="small" type="primary" strong class="desktop-elevated-button" @click="router.push('/desktop/workspaces')">
              打开远程工作区
            </NButton>
            <NButton
              v-if="primaryWorkspace"
              size="small"
              secondary
              @click="openPrimaryWorkspace"
            >
              进入主工作区
            </NButton>
            <NButton
              v-if="showResumeActions"
              size="small"
              secondary
              @click="resumeLastWorkspace"
            >
              继续上次工作
            </NButton>
          </div>
        </div>

        <div
          class="grid w-full auto-rows-fr gap-3 xl:max-w-[420px]"
          :class="showResumeActions ? 'sm:grid-cols-2' : 'sm:grid-cols-1'"
        >
          <div class="desktop-panel-muted flex h-full flex-col px-4 py-4">
            <div class="desktop-kicker">快速入口</div>
            <div class="mt-3 space-y-2 text-sm text-[var(--desktop-muted)]">
              <button
                type="button"
                class="home-quick-link"
                @click="router.push('/desktop/workspaces')"
              >
                工作区列表
              </button>
              <button
                type="button"
                class="home-quick-link"
                @click="router.push('/desktop/settings')"
              >
                设置
              </button>
            </div>
          </div>

          <div v-if="showResumeActions" class="desktop-panel-muted flex h-full flex-col px-4 py-4">
            <div class="desktop-kicker">最近一次</div>
            <div class="mt-2 text-sm font-semibold text-slate-900">
              返回最近打开的工作区
            </div>
            <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">
              直接恢复到上次离开的上下文，不需要重新从列表里查找。
            </div>
            <NButton class="mt-4 w-full" size="small" secondary @click="resumeLastWorkspace">
              继续工作
            </NButton>
          </div>
        </div>
      </div>
    </section>

    <section class="desktop-panel flex-1 overflow-auto p-4">
      <div class="desktop-page-header mb-4">
        <div>
          <div class="desktop-section-title">最近远程工作区</div>
          <div class="desktop-section-copy mt-0.5">从最近打开的远程工作区里快速继续</div>
        </div>
        <NButton size="small" tertiary @click="router.push('/desktop/workspaces')">查看全部</NButton>
      </div>

      <NSpin :show="loading">
        <NEmpty
          v-if="recentWorkspaces.length === 0"
          :description="desktopFeedbackCopy.home.recentWorkspacesEmpty"
        />
        <div
          v-else
          class="grid items-stretch gap-3 [grid-template-columns:repeat(auto-fill,minmax(300px,1fr))]"
        >
          <DesktopRemoteWorkspaceCard
            v-for="summary in recentRemoteWorkspaceSummaries"
            :key="summary.workspace.workspaceId"
            :summary="summary"
            :restarting="restartingRemoteWorkspaceId === summary.workspace.remoteInstanceId"
            :deleting="deletingRemoteWorkspaceId === summary.workspace.remoteInstanceId"
            @open="openRemoteWorkspace"
            @restart="restartRemoteWorkspace"
            @delete="deletingRemoteWorkspace = $event"
          />
        </div>
      </NSpin>
    </section>
    <DesktopConfirmModal
      :show="!!deletingRemoteWorkspace"
      title="删除远程实例"
      :message="desktopFeedbackCopy.home.remoteDeleteMessage"
      confirm-text="确认删除"
      danger
      @update:show="(value) => { if (!value) deletingRemoteWorkspace = null }"
      @confirm="removeRemoteWorkspace"
    />
  </div>
</template>

<style scoped>
.home-quick-link {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  border: 1px solid var(--desktop-border);
  border-radius: 14px;
  padding: 10px 12px;
  background: rgba(255, 255, 255, 0.3);
  color: var(--desktop-muted);
  transition:
    border-color 0.18s ease,
    background 0.18s ease,
    color 0.18s ease,
    transform 0.18s ease;
}

.home-quick-link:hover {
  border-color: var(--desktop-chip-hover-border);
  background: var(--desktop-chip-hover-bg);
  color: var(--desktop-brand-strong);
  transform: translateY(-1px);
}
</style>
