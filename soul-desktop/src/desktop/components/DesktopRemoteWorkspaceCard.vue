<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NTag } from 'naive-ui'
import type { DesktopRemoteWorkspaceSummary } from '../types'

const props = defineProps<{
  summary: DesktopRemoteWorkspaceSummary
  restarting?: boolean
  deleting?: boolean
}>()

const emit = defineEmits<{
  (e: 'open', summary: DesktopRemoteWorkspaceSummary): void
  (e: 'favorite', summary: DesktopRemoteWorkspaceSummary): void
  (e: 'restart', summary: DesktopRemoteWorkspaceSummary): void
  (e: 'delete', summary: DesktopRemoteWorkspaceSummary): void
}>()

const statusLabel = computed(() =>
  props.summary.bridgeConnected ? 'bridge 已连接' : 'bridge 离线',
)

const statusType = computed(() => (props.summary.bridgeConnected ? 'success' : 'warning'))

const updatedAtLabel = computed(() =>
  new Date(props.summary.updatedAt || props.summary.workspace.updatedAt).toLocaleString(),
)
</script>

<template>
  <div class="desktop-panel-muted h-full w-full rounded-[24px] px-4 py-4">
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0">
          <div class="desktop-kicker">Remote Workspace</div>
          <div class="mt-1 flex flex-wrap items-center gap-2">
            <h3 class="truncate text-[16px] font-semibold tracking-[-0.03em] text-slate-900">
              {{ summary.workspace.name }}
            </h3>
            <NTag size="small" type="info" :bordered="false">远程工作区</NTag>
            <NTag size="small" :type="statusType" :bordered="false">{{ statusLabel }}</NTag>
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

    <div class="mt-4 grid gap-y-2 text-[13px] leading-6 text-[var(--desktop-muted)]">
      <div v-if="summary.workspace.remoteInstanceId" class="min-w-0 break-all">
        <span class="text-[var(--desktop-soft)]">实例：</span>{{ summary.workspace.remoteInstanceId }}
      </div>
      <div v-if="summary.modelName" class="min-w-0 break-all">
        <span class="text-[var(--desktop-soft)]">模型：</span>{{ summary.modelName }}
      </div>
      <div v-if="summary.deployStatus" class="min-w-0 break-all">
        <span class="text-[var(--desktop-soft)]">状态：</span>{{ summary.deployStatus }}
      </div>
      <div class="min-w-0 break-all">
        <span class="text-[var(--desktop-soft)]">地址：</span>{{ summary.workspace.serverOrigin || '未记录服务地址' }}
      </div>
      <div class="min-w-0 break-all">
        <span class="text-[var(--desktop-soft)]">更新：</span>{{ updatedAtLabel }}
      </div>
    </div>

    <div class="mt-4 flex flex-wrap gap-2">
      <NButton type="primary" strong class="desktop-elevated-button" @click="emit('open', summary)">
        打开
      </NButton>
      <NButton tertiary :loading="restarting" @click="emit('restart', summary)">
        重启
      </NButton>
      <NButton tertiary type="error" :loading="deleting" @click="emit('delete', summary)">
        删除
      </NButton>
    </div>
  </div>
</template>
