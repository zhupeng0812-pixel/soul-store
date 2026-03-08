<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NEmpty, NSpin } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopRemoteWorkspaceSummary, DesktopWorkspace, DesktopWorkspaceType } from '../types'
import DesktopWorkspaceCard from '../components/DesktopWorkspaceCard.vue'

const router = useRouter()
const loading = ref(true)
const workspaces = ref<DesktopWorkspace[]>([])
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const cloudLoggedIn = ref(false)

const grouped = computed(() => ({
  local_temp: workspaces.value.filter((item) => item.workspaceType === 'local_temp'),
  local_shell: workspaces.value.filter((item) => item.workspaceType === 'local_shell'),
  remote_shell: remoteWorkspaces.value.map((item) => item.workspace),
}))

function basename(targetPath: string) {
  return targetPath.split(/[\\/]/).filter(Boolean).pop() || '新工作区'
}

async function load() {
  loading.value = true
  try {
    const [allWorkspaces, cloudSession] = await Promise.all([
      desktopApi.workspaces.list(),
      desktopApi.cloud.getSession(),
    ])
    workspaces.value = allWorkspaces.filter((item) => item.workspaceType !== 'remote_shell')
    cloudLoggedIn.value = cloudSession.loggedIn
    remoteWorkspaces.value = cloudSession.loggedIn
      ? await desktopApi.cloud.listRemoteWorkspaces()
      : []
  } finally {
    loading.value = false
  }
}

async function createWorkspace(workspaceType: DesktopWorkspaceType) {
  const selected = await desktopApi.app.selectDirectory()
  if (!selected) return
  const name = window.prompt('工作区名称', basename(selected))?.trim()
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
  router.push(`/desktop/workspaces/${workspace.workspaceId}`)
}

async function toggleFavorite(workspace: DesktopWorkspace) {
  await desktopApi.workspaces.update(workspace.workspaceId, { favorite: !workspace.favorite })
  await load()
}

async function removeWorkspace(workspace: DesktopWorkspace) {
  if (!window.confirm(`确认移除工作区「${workspace.name}」？`)) return
  await desktopApi.workspaces.delete(workspace.workspaceId)
  await load()
}

onMounted(load)
</script>

<template>
  <div class="space-y-6">
    <div class="flex flex-wrap items-center justify-between gap-3 rounded-[2rem] border border-stone-200 bg-white p-6 shadow-sm">
      <div>
        <div class="text-lg font-semibold">工作区总览</div>
        <div class="text-sm text-stone-500">工作区是桌面端的一级对象，每个工作区绑定一个智能体容器。</div>
      </div>
      <div class="flex flex-wrap gap-2">
        <NButton type="primary" strong @click="createWorkspace('local_temp')">新建临时工作区</NButton>
        <NButton tertiary strong @click="createWorkspace('local_shell')">新建本地 Shell 工作区</NButton>
      </div>
    </div>

    <NSpin :show="loading">
      <template v-if="workspaces.length">
        <section class="space-y-4">
          <div class="text-sm font-medium uppercase tracking-[0.25em] text-stone-500">本地临时工作区</div>
          <div v-if="grouped.local_temp.length" class="grid gap-4 xl:grid-cols-2">
            <DesktopWorkspaceCard
              v-for="workspace in grouped.local_temp"
              :key="workspace.workspaceId"
              :workspace="workspace"
              @open="router.push(`/desktop/workspaces/${workspace.workspaceId}`)"
              @favorite="toggleFavorite"
              @delete="removeWorkspace"
            />
          </div>
          <NEmpty v-else description="暂无本地临时工作区" />
        </section>

        <section class="space-y-4">
          <div class="text-sm font-medium uppercase tracking-[0.25em] text-stone-500">本地 Shell 工作区</div>
          <div v-if="grouped.local_shell.length" class="grid gap-4 xl:grid-cols-2">
            <DesktopWorkspaceCard
              v-for="workspace in grouped.local_shell"
              :key="workspace.workspaceId"
              :workspace="workspace"
              @open="router.push(`/desktop/workspaces/${workspace.workspaceId}`)"
              @favorite="toggleFavorite"
              @delete="removeWorkspace"
            />
          </div>
          <NEmpty v-else description="暂无本地 Shell 工作区" />
        </section>

        <section class="space-y-4">
          <div class="text-sm font-medium uppercase tracking-[0.25em] text-stone-500">远程 Shell 工作区</div>
          <div v-if="grouped.remote_shell.length" class="grid gap-4 xl:grid-cols-2">
            <DesktopWorkspaceCard
              v-for="workspace in grouped.remote_shell"
              :key="workspace.workspaceId"
              :workspace="workspace"
              @open="router.push(`/desktop/workspaces/${workspace.workspaceId}`)"
            />
          </div>
          <NEmpty
            v-else
            :description="cloudLoggedIn ? '当前账号没有可见的远程实例' : '先去设置页登录云端账号，再加载远程工作区'"
          />
        </section>
      </template>
      <NEmpty v-else description="还没有工作区，先创建一个开始" />
    </NSpin>
  </div>
</template>
