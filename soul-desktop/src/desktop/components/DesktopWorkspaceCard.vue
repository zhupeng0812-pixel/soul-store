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
  <div class="desktop-panel-strong h-full w-full p-4">
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0">
        <div class="desktop-kicker">Workspace</div>
        <div class="mt-1 flex items-center gap-2">
          <h3 class="truncate text-[17px] font-semibold tracking-[-0.03em]">{{ workspace.name }}</h3>
          <NTag size="small" :type="workspace.workspaceType === 'remote_shell' ? 'info' : 'success'" :bordered="false">
            {{ typeLabel }}
          </NTag>
        </div>
        <div class="mt-2 break-all text-[13px] leading-6 text-[var(--desktop-muted)]">{{ sourceLabel }}</div>
        <div class="mt-2 text-xs text-[var(--desktop-soft)]">
          最近打开：{{ new Date(workspace.lastOpenedAt).toLocaleString() }}
        </div>
      </div>
      <button
        type="button"
        class="desktop-chip rounded-full px-3 py-1 text-xs transition hover:border-[var(--desktop-border-strong)] hover:text-[var(--desktop-text)]"
        @click="emit('favorite', workspace)"
      >
        {{ workspace.favorite ? '已固定' : '固定' }}
      </button>
    </div>

    <div class="mt-4 flex gap-2">
      <NButton type="primary" strong class="desktop-elevated-button" @click="emit('open', workspace)">打开</NButton>
      <NButton tertiary @click="emit('delete', workspace)">移除</NButton>
    </div>
  </div>
</template>
