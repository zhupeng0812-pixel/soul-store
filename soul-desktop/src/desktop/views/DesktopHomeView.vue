<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NEmpty, NSpin, NTag, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopOverflowTooltip from '../components/DesktopOverflowTooltip.vue'
import { desktopFeedbackCopy, resolveDesktopFeedbackMessage } from '../copy/feedback'
import { filterRemoteWorkspacesForSession, normalizeRemoteInstanceId } from '../utils/remote-workspace.mjs'
import type { DesktopCloudSession, DesktopLaunchState, DesktopRemoteWorkspaceSummary, DesktopWorkspace } from '../types'

interface DesktopHomeSnapshot {
  allWorkspaces: DesktopWorkspace[]
  cloudSession: DesktopCloudSession | null
  remoteWorkspaceSessionScope: {
    serverOrigin: string
    accountId: string
  }
  onboardingCompleted: boolean
  remoteWorkspaceSummaries: DesktopRemoteWorkspaceSummary[]
  launchState: DesktopLaunchState | null
}

let cachedDesktopHomeSnapshot: DesktopHomeSnapshot | null = null

const router = useRouter()
const message = useMessage()
const loading = ref(true)
const allWorkspaces = ref<DesktopWorkspace[]>([])
const cloudSession = ref<DesktopCloudSession | null>(null)
const remoteWorkspaceSessionScope = ref({ serverOrigin: '', accountId: '' })
const onboardingCompleted = ref(false)
const remoteWorkspaceSummaries = ref<DesktopRemoteWorkspaceSummary[]>([])
const restartingRemoteWorkspaceId = ref<string | null>(null)
const launchState = ref<DesktopLaunchState | null>(null)
const resumeDismissed = ref(false)
const resumeDismissedStorageKey = 'desktop-home-resume-dismissed'

const scopedRemoteWorkspaces = computed(() =>
  filterRemoteWorkspacesForSession(allWorkspaces.value, remoteWorkspaceSessionScope.value),
)

const recentWorkspaces = computed(() => scopedRemoteWorkspaces.value.slice(0, 14))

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

function shouldShowRemoteRestart(summary: DesktopRemoteWorkspaceSummary) {
  if (!summary.workspace.remoteInstanceId) return false
  if (!summary.bridgeConnected) return true
  const normalizedStatus = String(summary.deployStatus || '').trim().toLowerCase()
  if (!normalizedStatus) return false
  return [
    'fail',
    'error',
    'offline',
    'down',
    'stop',
    'crash',
    'exit',
    'dead',
    'unhealthy',
    'timeout',
  ].some((keyword) => normalizedStatus.includes(keyword))
}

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

function cloneWorkspaceList(items: DesktopWorkspace[]) {
  return items.map((item) => ({ ...item }))
}

function cloneRemoteWorkspaceSummaryList(items: DesktopRemoteWorkspaceSummary[]) {
  return items.map((summary) => ({
    ...summary,
    workspace: { ...summary.workspace },
  }))
}

function cloneCloudSession(session: DesktopCloudSession | null) {
  if (!session) return null
  return {
    ...session,
    user: session.user ? { ...session.user } : null,
  }
}

function cloneLaunchState(state: DesktopLaunchState | null) {
  return state ? { ...state } : null
}

function buildHomeSnapshot(): DesktopHomeSnapshot {
  return {
    allWorkspaces: cloneWorkspaceList(allWorkspaces.value),
    cloudSession: cloneCloudSession(cloudSession.value),
    remoteWorkspaceSessionScope: { ...remoteWorkspaceSessionScope.value },
    onboardingCompleted: onboardingCompleted.value,
    remoteWorkspaceSummaries: cloneRemoteWorkspaceSummaryList(remoteWorkspaceSummaries.value),
    launchState: cloneLaunchState(launchState.value),
  }
}

function applyHomeSnapshot(snapshot: DesktopHomeSnapshot) {
  allWorkspaces.value = cloneWorkspaceList(snapshot.allWorkspaces)
  cloudSession.value = cloneCloudSession(snapshot.cloudSession)
  remoteWorkspaceSessionScope.value = { ...snapshot.remoteWorkspaceSessionScope }
  onboardingCompleted.value = snapshot.onboardingCompleted
  remoteWorkspaceSummaries.value = cloneRemoteWorkspaceSummaryList(snapshot.remoteWorkspaceSummaries)
  launchState.value = cloneLaunchState(snapshot.launchState)
}

function persistHomeSnapshot() {
  cachedDesktopHomeSnapshot = buildHomeSnapshot()
}

function maybeRedirectToPrimaryWorkspace(items: DesktopWorkspace[], nextLaunchState: DesktopLaunchState | null) {
  const nextPrimaryWorkspace = items.find(
    (item) => item.primary && item.workspaceType === 'remote_shell',
  ) || null
  const canResume = Boolean(
    nextLaunchState?.lastOpenedWorkspaceId &&
    items.some(
      (item) =>
        item.workspaceId === nextLaunchState.lastOpenedWorkspaceId &&
        item.workspaceType === 'remote_shell',
    ),
  )
  if (
    nextPrimaryWorkspace &&
    router.currentRoute.value.name === 'DesktopHome' &&
    (nextLaunchState?.previousExitWasClean || !canResume)
  ) {
    router.replace(`/desktop/workspaces/${nextPrimaryWorkspace.workspaceId}`)
  }
}

async function load() {
  if (cachedDesktopHomeSnapshot) {
    applyHomeSnapshot(cachedDesktopHomeSnapshot)
    syncResumeDismissedState()
    const cachedScopedRemoteWorkspaces = filterRemoteWorkspacesForSession(
      allWorkspaces.value,
      remoteWorkspaceSessionScope.value,
    )
    maybeRedirectToPrimaryWorkspace(cachedScopedRemoteWorkspaces, launchState.value)
    loading.value = false
    return
  }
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
    persistHomeSnapshot()
    syncResumeDismissedState()
    const nextScopedRemoteWorkspaces = filterRemoteWorkspacesForSession(all, remoteWorkspaceSessionScope.value)
    maybeRedirectToPrimaryWorkspace(nextScopedRemoteWorkspaces, nextLaunchState)
  } finally {
    loading.value = false
  }
}

async function completeOnboarding() {
  await desktopApi.settings.set({ onboardingCompleted: true })
  onboardingCompleted.value = true
  persistHomeSnapshot()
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
    persistHomeSnapshot()
    message.success(desktopFeedbackCopy.home.remoteRestarted)
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, desktopFeedbackCopy.home.remoteRestartFailed))
  } finally {
    restartingRemoteWorkspaceId.value = null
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

function formatSummaryUpdatedAt(summary: DesktopRemoteWorkspaceSummary) {
  return new Date(summary.updatedAt || summary.workspace.updatedAt).toLocaleString()
}

onMounted(() => {
  load().catch(() => {})
})
</script>

<template>
  <div class="desktop-page">
    <section
      v-if="!onboardingCompleted"
      class="desktop-panel-strong shrink-0 border-amber-200 bg-amber-50/90 px-4 py-3"
    >
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="min-w-0 flex-1">
          <div class="text-sm font-semibold text-amber-950">首次使用引导</div>
          <div class="mt-1 text-xs leading-6 text-amber-900">
            远程工作区、工作区列表和设置页已经是桌面端的三条主链路，完成这一步后首页会退回成最近工作入口。
          </div>
        </div>
        <NButton size="small" type="primary" strong @click="completeOnboarding">知道了</NButton>
      </div>
    </section>

    <section class="desktop-panel-strong shrink-0 overflow-hidden">
      <div class="home-hero-layout px-4 py-4">
        <div class="min-w-0 flex-1">
          <div class="inline-flex rounded-full bg-[var(--desktop-brand-soft)] px-2.5 py-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-brand-strong)]">
            Soul Desktop
          </div>
          <h1 class="home-hero-title mt-3 max-w-[18ch] text-[24px] font-semibold tracking-[-0.04em] text-slate-900">
            让远程工作区成为桌面端的唯一主入口
          </h1>
          <p class="home-hero-copy mt-2 max-w-2xl text-[12px] leading-6 text-[var(--desktop-muted)]">
            首页只保留恢复、跳转和最近工作区摘要，不再占用大面积介绍区。常用入口、最近状态和主工作区统一收进这一屏。
          </p>
          <div class="home-hero-actions mt-3 flex flex-wrap gap-2">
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
          <div class="home-summary-grid mt-3">
            <div class="home-summary-stat">
              <div class="home-summary-label">Recent</div>
              <div class="home-summary-value">{{ recentRemoteWorkspaceSummaries.length }}</div>
            </div>
            <div class="home-summary-stat">
              <div class="home-summary-label">Primary</div>
              <div class="home-summary-value">{{ primaryWorkspace ? 1 : 0 }}</div>
            </div>
            <div class="home-summary-stat">
              <div class="home-summary-label">Cloud</div>
              <div class="home-summary-value">{{ cloudSession?.loggedIn ? 'ON' : 'OFF' }}</div>
            </div>
          </div>
        </div>

        <div class="home-side-stack grid w-full auto-rows-fr gap-2">
          <div class="desktop-panel-muted flex h-full flex-col px-3 py-3">
            <div class="desktop-kicker">快速入口</div>
            <div class="mt-2 space-y-1.5 text-sm text-[var(--desktop-muted)]">
              <button
                type="button"
                class="home-quick-link"
                @click="router.push('/desktop/workspaces')"
              >
                工作区
              </button>
              <button
                v-if="primaryWorkspace"
                type="button"
                class="home-quick-link"
                @click="openPrimaryWorkspace"
              >
                主工作区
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

          <div v-if="showResumeActions" class="desktop-panel-muted flex h-full flex-col px-3 py-3">
            <div class="desktop-kicker">最近一次</div>
            <div class="mt-1.5 text-sm font-semibold text-slate-900">
              返回最近打开的工作区
            </div>
            <div class="mt-1 mb-5 text-xs leading-6 text-[var(--desktop-muted)]">
              直接恢复到上次离开的上下文，不需要重新从列表里查找。
            </div>
            <NButton class="mt-3 w-full" size="small" secondary @click="resumeLastWorkspace">
              继续工作
            </NButton>
          </div>
        </div>
      </div>
    </section>

    <section class="desktop-panel-strong flex-1 overflow-auto p-3">
      <div class="desktop-page-header mb-3">
        <div>
          <div class="desktop-section-title">最近远程工作区</div>
          <div class="desktop-section-copy mt-0.5">从最近打开的远程工作区里快速继续</div>
        </div>
        <NButton size="small" tertiary @click="router.push('/desktop/workspaces')">进入工作区</NButton>
      </div>

      <NSpin :show="loading" style="height: calc(100% - 60px); overflow: auto;padding-right: 10px;margin-right: -10px;">
        <NEmpty
          v-if="recentWorkspaces.length === 0"
          :description="desktopFeedbackCopy.home.recentWorkspacesEmpty"
        />
        <div v-else class="home-recent-list">
          <article
            v-for="summary in recentRemoteWorkspaceSummaries"
            :key="summary.workspace.workspaceId"
            class="home-recent-row"
          >
            <div class="min-w-0">
              <div class="flex min-w-0 flex-wrap items-center gap-2">
                <DesktopOverflowTooltip
                  class="truncate text-[13px] font-semibold text-[var(--desktop-text)]"
                  :content="summary.workspace.name"
                >
                  {{ summary.workspace.name }}
                </DesktopOverflowTooltip>
                <NTag v-if="summary.workspace.primary" size="small" :bordered="false" type="primary">主工作区</NTag>
                <NTag
                  size="small"
                  :bordered="false"
                  :type="summary.bridgeConnected ? 'success' : 'warning'"
                >
                  {{ summary.bridgeConnected ? 'bridge 在线' : 'bridge 离线' }}
                </NTag>
                <NTag v-if="summary.modelName" size="small" :bordered="false">{{ summary.modelName }}</NTag>
              </div>
              <div class="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-[var(--desktop-soft)]">
                <span>{{ summary.workspace.remoteInstanceId || '未记录实例 ID' }}</span>
                <span>{{ summary.deployStatus || 'unknown' }}</span>
                <span>{{ formatSummaryUpdatedAt(summary) }}</span>
              </div>
            </div>
            <div class="flex flex-wrap justify-end gap-1.5">
              <NButton
                v-if="shouldShowRemoteRestart(summary)"
                size="small"
                tertiary
                :loading="restartingRemoteWorkspaceId === summary.workspace.remoteInstanceId"
                @click="restartRemoteWorkspace(summary)"
              >
                重启
              </NButton>
              <NButton size="small" type="primary" strong @click="openRemoteWorkspace(summary)">
                打开
              </NButton>
            </div>
          </article>
        </div>
      </NSpin>
    </section>
  </div>
</template>

<style scoped>
.home-hero-layout {
  display: grid;
  width: 100%;
  gap: 12px;
  align-items: start;
  grid-template-columns: minmax(0, 1.45fr) minmax(240px, 360px);
}

.home-side-stack {
  max-width: 360px;
  justify-self: end;
}

.home-summary-grid {
  display: grid;
  gap: 8px;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  max-width: 520px;
}

.home-summary-stat {
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
  padding: 8px 10px;
  background: var(--desktop-panel-muted-bg);
}

.home-summary-label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.home-summary-value {
  margin-top: 4px;
  font-size: 13px;
  font-weight: 650;
  color: var(--desktop-text);
}

.home-quick-link {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  border: 1px solid var(--desktop-border);
  border-radius: 10px;
  padding: 8px 10px;
  background: var(--desktop-panel);
  color: var(--desktop-muted);
  transition:
    border-color 0.18s ease,
    background 0.18s ease,
    color 0.18s ease;
}

.home-quick-link:hover {
  border-color: var(--desktop-chip-hover-border);
  background: var(--desktop-chip-hover-bg);
  color: var(--desktop-brand-strong);
}

.home-recent-list {
  display: grid;
  gap: 8px;
}

.home-recent-row {
  display: grid;
  gap: 10px;
  align-items: center;
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
  padding: 10px 12px;
  background: var(--desktop-panel);
}

@media (min-width: 960px) {
  .home-recent-list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .home-recent-row {
    grid-template-columns: minmax(0, 1fr) auto;
  }
}

@media (max-width: 720px) {
  .home-summary-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 900px) {
  .home-hero-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .home-side-stack {
    max-width: none;
    justify-self: stretch;
  }

  .home-hero-title {
    max-width: none;
  }
}

@media (max-width: 560px) {
  .home-hero-title {
    font-size: 20px;
    line-height: 1.3;
  }

  .home-hero-copy {
    max-width: none;
    line-height: 1.55;
  }

  .home-hero-actions {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
