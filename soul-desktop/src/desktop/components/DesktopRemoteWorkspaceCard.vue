<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NTag } from 'naive-ui'
import type { DesktopRemoteWorkspaceSummary } from '../types'

const props = defineProps<{
  summary: DesktopRemoteWorkspaceSummary
}>()

const emit = defineEmits<{
  (e: 'open', summary: DesktopRemoteWorkspaceSummary): void
  (e: 'favorite', summary: DesktopRemoteWorkspaceSummary): void
}>()

const statusLabel = computed(() =>
  props.summary.bridgeConnected ? 'bridge 已连接' : 'bridge 离线',
)

const statusType = computed(() => (props.summary.bridgeConnected ? 'success' : 'warning'))

const workspaceInitial = computed(() => {
  const value = props.summary.workspace.name?.trim()
  return value ? value.slice(0, 1).toUpperCase() : 'R'
})
</script>

<template>
  <div class="desktop-panel-strong h-full w-full p-4 transition duration-200 hover:-translate-y-0.5 hover:shadow-[var(--desktop-shadow-strong)]">
    <div class="flex items-start justify-between gap-3">
      <div class="flex min-w-0 flex-1 items-start gap-3">
        <span class="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-sky-50 text-sm font-semibold text-sky-700">
          {{ workspaceInitial }}
        </span>
        <div class="min-w-0">
          <div class="desktop-kicker">Remote Shell</div>
          <div class="mt-1 flex flex-wrap items-center gap-2">
            <h3 class="truncate text-[16px] font-semibold tracking-[-0.03em] text-slate-900">
              {{ summary.workspace.name }}
            </h3>
            <NTag size="small" type="info" :bordered="false">远程 Shell</NTag>
            <NTag size="small" :type="statusType" :bordered="false">{{ statusLabel }}</NTag>
          </div>
          <div class="mt-2 flex flex-wrap gap-2 text-xs text-[var(--desktop-soft)]">
            <span>{{ summary.workspace.remoteInstanceId }}</span>
            <span v-if="summary.modelName">模型：{{ summary.modelName }}</span>
            <span v-if="summary.deployStatus">状态：{{ summary.deployStatus }}</span>
          </div>
          <div class="mt-3 text-[13px] leading-6 text-[var(--desktop-muted)]">
            {{ summary.workspace.serverOrigin || '未记录服务地址' }}
          </div>
          <div class="mt-2 text-xs text-[var(--desktop-soft)]">
            最近更新：{{ new Date(summary.updatedAt || summary.workspace.updatedAt).toLocaleString() }}
          </div>
        </div>
      </div>
      <button
        type="button"
        class="desktop-chip rounded-full px-3 py-1 text-xs"
        @click="emit('favorite', summary)"
      >
        {{ summary.workspace.favorite ? '已固定' : '固定' }}
      </button>
    </div>

    <div class="mt-4 flex gap-2">
      <NButton type="primary" strong class="desktop-elevated-button" @click="emit('open', summary)">
        打开远程工作区
      </NButton>
    </div>
  </div>
</template>
