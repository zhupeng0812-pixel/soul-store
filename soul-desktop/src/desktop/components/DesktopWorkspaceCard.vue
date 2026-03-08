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
  if (props.workspace.workspaceType === 'local_shell') return 'Shell'
  if (props.workspace.workspaceType === 'remote_shell') return '远程'
  return '临时'
})

const typeVariant = computed(() => {
  if (props.workspace.workspaceType === 'remote_shell') return 'info'
  if (props.workspace.workspaceType === 'local_shell') return 'warning'
  return 'success'
})

const sourceLabel = computed(() => {
  if (props.workspace.localRootPath) return props.workspace.localRootPath
  return props.workspace.remoteInstanceId || '未绑定'
})

function formatDate(dateStr: string) {
  try {
    return new Date(dateStr).toLocaleDateString('zh-CN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
  } catch {
    return dateStr
  }
}
</script>

<template>
  <div class="desktop-panel-strong flex h-full w-full flex-col p-4">
    <!-- 顶部标题行 -->
    <div class="flex items-start justify-between gap-2">
      <div class="min-w-0 flex-1">
        <div class="flex items-center gap-1.5">
          <h3 class="truncate text-[14px] font-semibold tracking-[-0.02em]">{{ workspace.name }}</h3>
          <NTag size="small" :type="typeVariant" :bordered="false">{{ typeLabel }}</NTag>
          <NTag v-if="workspace.favorite" size="small" :bordered="false">固定</NTag>
        </div>
      </div>
    </div>

    <!-- 路径信息 -->
    <div class="mt-1.5 min-w-0 break-all text-[12px] leading-5 text-[var(--desktop-muted)]">
      {{ sourceLabel }}
    </div>
    <div class="mt-1 text-[11px] text-[var(--desktop-soft)]">
      {{ formatDate(workspace.lastOpenedAt) }}
    </div>

    <!-- 操作按钮 -->
    <div class="mt-3.5 flex items-center gap-1.5">
      <NButton
        size="small"
        type="primary"
        strong
        class="desktop-elevated-button flex-1"
        @click="emit('open', workspace)"
      >
        打开
      </NButton>
      <button
        type="button"
        class="desktop-chip flex h-7 items-center rounded-full px-2.5 text-[11px] transition hover:border-[var(--desktop-border-strong)] hover:text-[var(--desktop-text)]"
        @click="emit('favorite', workspace)"
      >
        {{ workspace.favorite ? '取消固定' : '固定' }}
      </button>
      <button
        type="button"
        class="flex h-7 items-center rounded-xl px-2 text-[11px] text-[var(--desktop-soft)] transition hover:bg-rose-50 hover:text-rose-600"
        @click="emit('delete', workspace)"
      >
        移除
      </button>
    </div>
  </div>
</template>
