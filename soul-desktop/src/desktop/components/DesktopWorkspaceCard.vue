<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NTag } from 'naive-ui'
import type { DesktopWorkspace } from '../types'
import DesktopOverflowTooltip from './DesktopOverflowTooltip.vue'

const props = defineProps<{
  workspace: DesktopWorkspace
}>()

const emit = defineEmits<{
  (e: 'open', workspace: DesktopWorkspace): void
  (e: 'primary', workspace: DesktopWorkspace): void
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

const cardAccentClass = computed(() => {
  if (props.workspace.workspaceType === 'remote_shell') return 'bg-sky-50 text-sky-700'
  if (props.workspace.workspaceType === 'local_shell') return 'bg-amber-50 text-amber-700'
  return 'bg-emerald-50 text-emerald-700'
})

const workspaceInitial = computed(() => {
  const value = props.workspace.name?.trim()
  return value ? value.slice(0, 1).toUpperCase() : 'W'
})

const sourceLabel = computed(() => {
  if (props.workspace.localRootPath) return props.workspace.localRootPath
  return props.workspace.remoteInstanceId || '未绑定'
})

function formatDate(dateStr: string) {
  try {
    return new Date(dateStr).toLocaleDateString('zh-CN', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return dateStr
  }
}
</script>

<template>
  <div class="desktop-panel-strong flex h-full w-full flex-col p-4 transition duration-200 hover:-translate-y-0.5 hover:shadow-[var(--desktop-shadow-strong)]">
    <div class="flex items-start justify-between gap-3">
      <div class="flex min-w-0 flex-1 items-start gap-3">
        <span
          class="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl text-sm font-semibold"
          :class="cardAccentClass"
        >
          {{ workspaceInitial }}
        </span>
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-1.5">
            <DesktopOverflowTooltip
              tag="h3"
              class="truncate text-[14px] font-semibold tracking-[-0.02em] text-slate-900"
              :content="workspace.name"
            >
              {{ workspace.name }}
            </DesktopOverflowTooltip>
            <NTag size="small" :type="typeVariant" :bordered="false">{{ typeLabel }}</NTag>
            <NTag v-if="workspace.primary" size="small" type="primary" :bordered="false">主工作区</NTag>
            <NTag v-if="workspace.favorite" size="small" :bordered="false">固定</NTag>
          </div>
          <div class="mt-1.5 min-w-0 break-all text-[12px] leading-5 text-[var(--desktop-muted)]">
            {{ sourceLabel }}
          </div>
          <div class="mt-1 text-[11px] text-[var(--desktop-soft)]">
            {{ formatDate(workspace.lastOpenedAt) }}
          </div>
        </div>
      </div>
    </div>

    <div class="mt-4 flex items-center gap-1.5">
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
        class="desktop-chip flex h-8 items-center rounded-full px-3 text-[11px]"
        @click="emit('primary', workspace)"
      >
        {{ workspace.primary ? '取消主工作区' : '设为主工作区' }}
      </button>
      <button
        type="button"
        class="desktop-chip flex h-8 items-center rounded-full px-3 text-[11px]"
        @click="emit('favorite', workspace)"
      >
        {{ workspace.favorite ? '取消固定' : '固定' }}
      </button>
      <button
        type="button"
        class="flex h-8 items-center rounded-xl px-2.5 text-[11px] text-[var(--desktop-soft)] transition hover:bg-rose-50 hover:text-rose-600"
        @click="emit('delete', workspace)"
      >
        移除
      </button>
    </div>
  </div>
</template>
