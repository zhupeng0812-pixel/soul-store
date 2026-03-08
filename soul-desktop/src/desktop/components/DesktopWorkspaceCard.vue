<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NTag } from 'naive-ui'
import type { DesktopWorkspace } from '../types'

const props = defineProps<{
  workspace: DesktopWorkspace
}>()

const emit = defineEmits<{
  (e: 'open', workspace: DesktopWorkspace): void
  (e: 'favorite', workspace: DesktopWorkspace): void
  (e: 'delete', workspace: DesktopWorkspace): void
}>()

const typeLabel = computed(() => {
  if (props.workspace.workspaceType === 'local_shell') return '本地 Shell'
  if (props.workspace.workspaceType === 'remote_shell') return '远程 Shell'
  return '本地临时'
})

const sourceLabel = computed(() => {
  if (props.workspace.localRootPath) return props.workspace.localRootPath
  return props.workspace.remoteInstanceId || '未绑定'
})
</script>

<template>
  <div class="w-full max-w-[360px] rounded-3xl border border-stone-200 bg-white p-4 shadow-sm">
    <div class="flex items-start justify-between gap-4">
      <div class="min-w-0">
        <div class="flex items-center gap-2">
          <h3 class="truncate text-lg font-semibold">{{ workspace.name }}</h3>
          <NTag size="small" :type="workspace.workspaceType === 'remote_shell' ? 'info' : 'success'">
            {{ typeLabel }}
          </NTag>
        </div>
        <div class="mt-1 break-all text-sm text-stone-500">{{ sourceLabel }}</div>
        <div class="mt-2 text-xs text-stone-400">
          最近打开：{{ new Date(workspace.lastOpenedAt).toLocaleString() }}
        </div>
      </div>
      <button
        type="button"
        class="rounded-full border border-stone-200 px-3 py-1 text-xs text-stone-500"
        @click="emit('favorite', workspace)"
      >
        {{ workspace.favorite ? '已固定' : '固定' }}
      </button>
    </div>

    <div class="mt-4 flex gap-2">
      <NButton type="primary" strong @click="emit('open', workspace)">打开</NButton>
      <NButton tertiary @click="emit('delete', workspace)">移除</NButton>
    </div>
  </div>
</template>
