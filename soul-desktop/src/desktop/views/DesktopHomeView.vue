<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NEmpty, NSpin, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopWorkspaceCard from '../components/DesktopWorkspaceCard.vue'
import DesktopWorkspaceCreateModal from '../components/DesktopWorkspaceCreateModal.vue'
import type { DesktopLaunchState, DesktopWorkspace, DesktopWorkspaceType } from '../types'

const router = useRouter()
const message = useMessage()
const loading = ref(true)
const recentWorkspaces = ref<DesktopWorkspace[]>([])
const onboardingCompleted = ref(false)
const createModalVisible = ref(false)
const createModalType = ref<DesktopWorkspaceType>('local_temp')
const deletingWorkspace = ref<DesktopWorkspace | null>(null)
const launchState = ref<DesktopLaunchState | null>(null)

const canResumeLastWorkspace = computed(
  () => !!launchState.value?.lastOpenedWorkspaceId && recentWorkspaces.value.some(
    (item) => item.workspaceId === launchState.value?.lastOpenedWorkspaceId,
  ),
)

async function load() {
  loading.value = true
  try {
    const [recent, settings, nextLaunchState] = await Promise.all([
      desktopApi.workspaces.listRecent(6),
      desktopApi.settings.get(),
      desktopApi.app.getLaunchState(),
    ])
    recentWorkspaces.value = recent.filter((item) => item.workspaceType !== 'remote_shell')
    onboardingCompleted.value = settings.onboardingCompleted
    launchState.value = nextLaunchState
  } finally {
    loading.value = false
  }
}

async function completeOnboarding() {
  await desktopApi.settings.set({ onboardingCompleted: true })
  onboardingCompleted.value = true
  message.success('已完成桌面端引导')
}

function openCreateModal(workspaceType: DesktopWorkspaceType) {
  createModalType.value = workspaceType
  createModalVisible.value = true
}

async function handleWorkspaceCreated(workspace: DesktopWorkspace) {
  await desktopApi.settings.set({ onboardingCompleted: true })
  message.success('工作区已创建')
  router.push(`/desktop/workspaces/${workspace.workspaceId}`)
}

async function toggleFavorite(workspace: DesktopWorkspace) {
  await desktopApi.workspaces.update(workspace.workspaceId, { favorite: !workspace.favorite })
  await load()
}

async function removeWorkspace() {
  if (!deletingWorkspace.value) return
  await desktopApi.workspaces.delete(deletingWorkspace.value.workspaceId)
  deletingWorkspace.value = null
  await load()
}

function resumeLastWorkspace() {
  if (!launchState.value?.lastOpenedWorkspaceId) return
  router.push(`/desktop/workspaces/${launchState.value.lastOpenedWorkspaceId}`)
}

onMounted(() => {
  load().catch(() => {})
})
</script>

<template>
  <div class="desktop-page">
    <section class="desktop-panel overflow-hidden p-6 md:p-7">
      <div class="grid gap-6 md:grid-cols-[minmax(0,1.2fr)_280px]">
        <div class="max-w-2xl">
          <div class="desktop-kicker">Soul Desktop Sprint C</div>
          <h1 class="mt-3 text-3xl font-semibold tracking-[-0.05em] text-stone-900 md:text-[2.1rem]">让本地共创和远程 Shell 工作区进入同一套桌面工作流</h1>
          <p class="mt-3 max-w-xl text-sm leading-7 text-[var(--desktop-muted)] md:text-[15px]">
            当前版本已经支持本地工作区与远程 Shell 工作区共用同一套工作区骨架，远程侧重点交付登录、文件、消息流和恢复入口。
          </p>
          <div class="mt-5 flex flex-wrap gap-3">
            <NButton type="primary" strong class="desktop-elevated-button" @click="openCreateModal('local_temp')">新建临时工作区</NButton>
            <NButton tertiary strong @click="openCreateModal('local_shell')">新建本地 Shell 工作区</NButton>
            <NButton secondary @click="router.push('/desktop/workspaces')">打开工作区</NButton>
            <NButton secondary @click="router.push('/desktop/settings')">打开设置</NButton>
            <NButton v-if="canResumeLastWorkspace" secondary @click="resumeLastWorkspace">继续上次工作</NButton>
          </div>
        </div>
        <div class="desktop-panel-muted p-5">
          <div class="desktop-kicker">当前焦点</div>
          <div class="mt-2 text-lg font-semibold tracking-[-0.03em]">本地共创 + 远程协作共用一套工作区骨架</div>
          <div class="mt-3 space-y-2 text-sm leading-7 text-[var(--desktop-muted)]">
            <div>本地和远程都围绕工作区、文件、会话三栏展开，不再拆成两套产品入口。</div>
            <div>远程侧先交付消息流、连接状态、日志摘要和文件协作，后续再补技能与产品化收口。</div>
          </div>
        </div>
      </div>
    </section>

    <section
      v-if="!onboardingCompleted"
      class="desktop-panel-strong border-amber-200 bg-amber-50/85 p-5"
    >
      <div class="flex items-start justify-between gap-4">
        <div>
          <div class="desktop-section-title text-amber-950">初次使用引导</div>
          <div class="mt-3 space-y-2 text-sm leading-7 text-amber-900">
            <div>1. 本地临时工作区：快速共创，不保留长期身份。</div>
            <div>2. 本地 Shell 工作区：有长期记忆，适合持续使用。</div>
            <div>3. 远程 Shell 工作区：登录云端后可在工作区列表中打开。</div>
          </div>
        </div>
        <NButton type="primary" strong @click="completeOnboarding">我知道了</NButton>
      </div>
    </section>

    <section
      v-if="launchState && !launchState.previousExitWasClean && canResumeLastWorkspace"
      class="desktop-panel-strong border-rose-200 bg-rose-50/90 p-5"
    >
      <div class="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div class="desktop-section-title text-rose-900">检测到上次退出可能不完整</div>
          <div class="mt-2 text-sm leading-7 text-rose-900">
            可以从最近的工作区继续恢复。上次文件入口：
            <span class="font-medium">{{ launchState.lastOpenedFile || '未记录具体文件' }}</span>
          </div>
        </div>
        <NButton type="primary" strong @click="resumeLastWorkspace">恢复上次工作区</NButton>
      </div>
    </section>

    <section class="desktop-panel-strong p-5">
      <div class="mb-4 flex items-center justify-between">
        <div>
          <div class="desktop-section-title">最近工作</div>
          <div class="desktop-section-copy">从最近打开的工作区继续工作</div>
        </div>
        <NButton tertiary @click="router.push('/desktop/workspaces')">查看全部</NButton>
      </div>

      <NSpin :show="loading">
        <NEmpty v-if="recentWorkspaces.length === 0" description="还没有工作区，先创建一个开始" />
        <div
          v-else
          class="grid items-stretch gap-4 [grid-template-columns:repeat(auto-fit,minmax(240px,1fr))]"
        >
          <DesktopWorkspaceCard
            v-for="workspace in recentWorkspaces"
            :key="workspace.workspaceId"
            :workspace="workspace"
            @open="router.push(`/desktop/workspaces/${workspace.workspaceId}`)"
            @favorite="toggleFavorite"
            @delete="deletingWorkspace = workspace"
          />
        </div>
      </NSpin>
    </section>

    <section class="desktop-panel-strong p-5">
      <div class="desktop-section-title">后续 Sprint 入口</div>
      <div class="mt-3 space-y-2 text-sm leading-7 text-[var(--desktop-muted)]">
        <div>Sprint B：本地 Runtime、ask / plan / agent 和任务步骤流。</div>
        <div>Sprint C：远程 Shell 工作区、远程消息流与云端协作。</div>
        <div>Sprint D：技能中心、交接导出、打包发布与诊断收口。</div>
      </div>
    </section>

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
