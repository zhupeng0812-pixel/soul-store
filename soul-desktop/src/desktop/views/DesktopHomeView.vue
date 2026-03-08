<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NEmpty, NSpin, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopRemoteWorkspaceSummary, DesktopWorkspace, DesktopWorkspaceType } from '../types'
import DesktopWorkspaceCard from '../components/DesktopWorkspaceCard.vue'

const router = useRouter()
const message = useMessage()
const loading = ref(true)
const recentWorkspaces = ref<DesktopWorkspace[]>([])
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const onboardingCompleted = ref(false)

function basename(targetPath: string) {
  return targetPath.split(/[\\/]/).filter(Boolean).pop() || '新工作区'
}

async function load() {
  loading.value = true
  try {
    const [recent, cloudSession] = await Promise.all([
      desktopApi.workspaces.listRecent(6),
      desktopApi.cloud.getSession(),
    ])
    recentWorkspaces.value = recent
    onboardingCompleted.value = (await desktopApi.settings.get()).onboardingCompleted
    remoteWorkspaces.value = cloudSession.loggedIn
      ? await desktopApi.cloud.listRemoteWorkspaces()
      : []
  } finally {
    loading.value = false
  }
}

async function completeOnboarding() {
  await desktopApi.settings.set({ onboardingCompleted: true })
  onboardingCompleted.value = true
  message.success('已完成桌面端引导')
}

async function createWorkspace(workspaceType: DesktopWorkspaceType) {
  const selected = await desktopApi.app.selectDirectory()
  if (!selected) return
  const defaultName = basename(selected)
  const name = window.prompt('工作区名称', defaultName)?.trim()
  if (!name) return
  const shellName = workspaceType === 'local_shell'
    ? window.prompt('本地 Shell 名称', `${name} Assistant`)?.trim() || `${name} Assistant`
    : null
  const workspace = await desktopApi.workspaces.create({
    name,
    workspaceType,
    shellBindingType: workspaceType === 'local_shell' ? 'local' : 'none',
    shellName,
    localRootPath: selected,
  })
  await desktopApi.settings.set({ onboardingCompleted: true })
  message.success('工作区已创建')
  router.push(`/desktop/workspaces/${workspace.workspaceId}`)
}

async function toggleFavorite(workspace: DesktopWorkspace) {
  await desktopApi.workspaces.update(workspace.workspaceId, { favorite: !workspace.favorite })
  await load()
}

async function removeWorkspace(workspace: DesktopWorkspace) {
  if (!window.confirm(`确认移除工作区「${workspace.name}」？这不会删除本地文件。`)) return
  await desktopApi.workspaces.delete(workspace.workspaceId)
  await load()
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <section class="rounded-[2rem] bg-gradient-to-br from-[#f2dcc8] via-[#f8efe7] to-[#d8e6f2] p-8 shadow-sm">
      <div class="max-w-3xl">
        <div class="text-xs uppercase tracking-[0.35em] text-stone-500">Soul Desktop</div>
        <h1 class="mt-3 text-4xl font-semibold tracking-tight text-stone-900">今天从哪个工作区开始？</h1>
        <p class="mt-4 max-w-2xl text-base leading-7 text-stone-600">
          当前版本已经支持本地工作区、ask / plan / agent 共创、远程 Shell 工作区、技能中心和交接导出。
        </p>
        <div class="mt-6 flex flex-wrap gap-3">
          <NButton type="primary" strong @click="createWorkspace('local_temp')">新建临时工作区</NButton>
          <NButton tertiary strong @click="createWorkspace('local_shell')">新建本地 Shell 工作区</NButton>
          <NButton secondary @click="router.push('/desktop/settings')">打开设置</NButton>
        </div>
      </div>
    </section>

    <section
      v-if="!onboardingCompleted"
      class="rounded-[2rem] border border-amber-300 bg-amber-50 p-6 shadow-sm"
    >
      <div class="flex items-start justify-between gap-4">
        <div>
          <div class="text-lg font-semibold text-amber-900">初次使用引导</div>
          <div class="mt-3 space-y-2 text-sm leading-7 text-amber-900">
            <div>1. 本地临时工作区：快速共创，不保留长期身份。</div>
            <div>2. 本地 Shell 工作区：有长期记忆，适合持续使用。</div>
            <div>3. 远程 Shell 工作区：复用云端实例，只展示消息流和日志摘要。</div>
          </div>
        </div>
        <NButton type="primary" strong @click="completeOnboarding">我知道了</NButton>
      </div>
    </section>

    <section class="rounded-[2rem] border border-stone-200 bg-white p-6 shadow-sm">
      <div class="mb-4 flex items-center justify-between">
        <div>
          <div class="text-lg font-semibold">远程协作入口</div>
          <div class="text-sm text-stone-500">登录云端账号后，桌面端可以直接进入你有权限的远程实例。</div>
        </div>
        <NButton tertiary @click="router.push('/desktop/workspaces')">查看远程工作区</NButton>
      </div>
      <NSpin :show="loading">
        <NEmpty v-if="remoteWorkspaces.length === 0" description="暂无远程工作区，或当前还未登录云端账号" />
        <div v-else class="grid gap-4 xl:grid-cols-2">
          <DesktopWorkspaceCard
            v-for="item in remoteWorkspaces.slice(0, 4)"
            :key="item.workspace.workspaceId"
            :workspace="item.workspace"
            @open="router.push(`/desktop/workspaces/${item.workspace.workspaceId}`)"
          />
        </div>
      </NSpin>
    </section>

    <section class="rounded-[2rem] border border-stone-200 bg-white p-6 shadow-sm">
      <div class="mb-4 flex items-center justify-between">
        <div>
          <div class="text-lg font-semibold">最近工作</div>
          <div class="text-sm text-stone-500">从最近打开的工作区继续工作</div>
        </div>
        <NButton tertiary @click="router.push('/desktop/workspaces')">查看全部</NButton>
      </div>

      <NSpin :show="loading">
        <NEmpty v-if="recentWorkspaces.length === 0" description="还没有工作区，先创建一个开始" />
        <div v-else class="grid gap-4 xl:grid-cols-2">
          <DesktopWorkspaceCard
            v-for="workspace in recentWorkspaces"
            :key="workspace.workspaceId"
            :workspace="workspace"
            @open="router.push(`/desktop/workspaces/${workspace.workspaceId}`)"
            @favorite="toggleFavorite"
            @delete="removeWorkspace"
          />
        </div>
      </NSpin>
    </section>
  </div>
</template>
