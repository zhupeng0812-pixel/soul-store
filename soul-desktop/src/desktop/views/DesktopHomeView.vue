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

    <!-- 上次退出异常提示 -->
    <section
      v-if="launchState && !launchState.previousExitWasClean && canResumeLastWorkspace"
      class="desktop-panel-strong shrink-0 border-rose-200 bg-rose-50/85 px-5 py-3.5"
    >
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="min-w-0">
          <div class="text-sm font-semibold text-rose-900">检测到上次退出可能不完整</div>
          <div class="mt-0.5 text-xs leading-6 text-rose-800">
            上次文件：<span class="font-medium">{{ launchState.lastOpenedFile || '未记录' }}</span>
          </div>
        </div>
        <NButton size="small" type="primary" strong @click="resumeLastWorkspace">恢复工作区</NButton>
      </div>
    </section>

    <!-- 初次引导 -->
    <section
      v-if="!onboardingCompleted"
      class="desktop-panel-strong shrink-0 border-amber-200 bg-amber-50/85 px-5 py-4"
    >
      <div class="flex items-start justify-between gap-4">
        <div>
          <div class="text-sm font-semibold text-amber-950">初次使用引导</div>
          <div class="mt-2 space-y-1 text-xs leading-6 text-amber-900">
            <div>· 本地临时工作区：快速共创，不保留长期身份。</div>
            <div>· 本地 Shell 工作区：有长期记忆，适合持续使用。</div>
            <div>· 远程 Shell 工作区：登录云端后可在工作区列表中打开。</div>
          </div>
        </div>
        <NButton size="small" type="primary" strong @click="completeOnboarding">知道了</NButton>
      </div>
    </section>

    <!-- Hero 区 -->
    <section class="desktop-panel shrink-0 overflow-hidden px-6 py-5">
      <div class="flex flex-wrap items-start justify-between gap-5">
        <div class="min-w-0">
          <div class="desktop-kicker">Soul Desktop</div>
          <h1 class="mt-1.5 text-[22px] font-semibold tracking-[-0.04em] text-stone-900">
            本地共创 · 远程协作
          </h1>
          <p class="mt-2 max-w-lg text-[13px] leading-6 text-[var(--desktop-muted)]">
            支持本地工作区与远程 Shell 工作区共用同一套工作骨架，文件、会话、智能体一体化。
          </p>
          <div class="mt-4 flex flex-wrap gap-2">
            <NButton
              type="primary"
              strong
              size="small"
              class="desktop-elevated-button"
              @click="openCreateModal('local_temp')"
            >
              新建临时工作区
            </NButton>
            <NButton size="small" tertiary strong @click="openCreateModal('local_shell')">
              新建 Shell 工作区
            </NButton>
            <NButton size="small" secondary @click="router.push('/desktop/workspaces')">
              全部工作区
            </NButton>
            <NButton
              v-if="canResumeLastWorkspace"
              size="small"
              secondary
              @click="resumeLastWorkspace"
            >
              继续上次工作
            </NButton>
          </div>
        </div>
        <div class="shrink-0">
          <div class="desktop-panel-muted w-[200px] px-4 py-3.5">
            <div class="desktop-kicker">快速入口</div>
            <div class="mt-2 space-y-1.5 text-xs text-[var(--desktop-muted)]">
              <button
                type="button"
                class="w-full rounded-xl px-2 py-1.5 text-left transition hover:bg-black/5"
                @click="router.push('/desktop/workspaces')"
              >
                → 工作区列表
              </button>
              <button
                type="button"
                class="w-full rounded-xl px-2 py-1.5 text-left transition hover:bg-black/5"
                @click="router.push('/desktop/skills')"
              >
                → 技能中心
              </button>
              <button
                type="button"
                class="w-full rounded-xl px-2 py-1.5 text-left transition hover:bg-black/5"
                @click="router.push('/desktop/settings')"
              >
                → 设置 / 模型配置
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 最近工作区 -->
    <section class="desktop-panel-strong flex-1 overflow-auto p-5">
      <div class="mb-3.5 flex items-center justify-between">
        <div>
          <div class="desktop-section-title">最近工作区</div>
          <div class="desktop-section-copy mt-0.5">从最近打开的工作区快速继续</div>
        </div>
        <NButton size="small" tertiary @click="router.push('/desktop/workspaces')">查看全部</NButton>
      </div>

      <NSpin :show="loading">
        <NEmpty v-if="recentWorkspaces.length === 0" description="还没有工作区，先创建一个" />
        <div
          v-else
          class="grid items-stretch gap-3 [grid-template-columns:repeat(auto-fill,minmax(220px,1fr))]"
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
