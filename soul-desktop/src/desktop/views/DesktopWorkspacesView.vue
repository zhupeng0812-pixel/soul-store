<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NButton, NEmpty, NSpin } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopWorkspaceCard from '../components/DesktopWorkspaceCard.vue'
import DesktopWorkspaceCreateModal from '../components/DesktopWorkspaceCreateModal.vue'
import type { DesktopWorkspace, DesktopWorkspaceType } from '../types'

const router = useRouter()
const loading = ref(true)
const workspaces = ref<DesktopWorkspace[]>([])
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
    const allWorkspaces = await desktopApi.workspaces.list()
    workspaces.value = allWorkspaces.filter((item) => item.workspaceType !== 'remote_shell')
  } finally {
    loading.value = false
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
  <div class="space-y-5">
    <div class="flex flex-wrap items-center justify-between gap-3 rounded-[2rem] border border-stone-200 bg-white p-5 shadow-sm">
      <div>
        <div class="text-lg font-semibold">工作区总览</div>
        <div class="text-sm text-stone-500">
          Sprint A 只交付本地工作区闭环。远程 Shell 工作区将在 Sprint C 补强。
        </div>
      </div>
      <div class="flex flex-wrap gap-2">
        <NButton type="primary" strong @click="openCreateModal('local_temp')">新建临时工作区</NButton>
        <NButton tertiary strong @click="openCreateModal('local_shell')">新建本地 Shell 工作区</NButton>
      </div>
    </div>

    <NSpin :show="loading">
      <template v-if="workspaces.length">
        <section class="space-y-4">
          <div class="text-sm font-medium uppercase tracking-[0.25em] text-stone-500">本地临时工作区</div>
          <div
            v-if="grouped.local_temp.length"
            class="grid justify-start gap-4 [grid-template-columns:repeat(auto-fit,minmax(280px,360px))]"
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
          <div class="text-sm font-medium uppercase tracking-[0.25em] text-stone-500">本地 Shell 工作区</div>
          <div
            v-if="grouped.local_shell.length"
            class="grid justify-start gap-4 [grid-template-columns:repeat(auto-fit,minmax(280px,360px))]"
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
          <div class="text-sm font-medium uppercase tracking-[0.25em] text-stone-500">远程 Shell 工作区</div>
          <div class="rounded-[1.5rem] border border-dashed border-stone-200 bg-stone-50 p-5 text-sm leading-7 text-stone-600">
            远程工作区列表、实例绑定和云端协作将放到 Sprint C 交付。本轮只冻结对象模型和入口位置，不做真实联通验收。
          </div>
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
