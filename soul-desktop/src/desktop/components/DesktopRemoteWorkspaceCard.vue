<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NTag, NTooltip } from 'naive-ui'
import DesktopIcon from './DesktopIcon.vue'
import type { DesktopRemoteWorkspaceSummary, DesktopWorkspace } from '../types'

const props = defineProps<{
  summary: DesktopRemoteWorkspaceSummary
  showRefresh?: boolean
  refreshing?: boolean
  restarting?: boolean
  deleting?: boolean
}>()

const emit = defineEmits<{
  (e: 'open', summary: DesktopRemoteWorkspaceSummary): void
  (e: 'primary', workspace: DesktopWorkspace): void
  (e: 'edit', summary: DesktopRemoteWorkspaceSummary): void
  (e: 'refresh', summary: DesktopRemoteWorkspaceSummary): void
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
  <div class="desktop-panel-muted flex h-full w-full flex-col rounded-[20px] px-4 py-4">
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0 flex-1">
        <div class="desktop-kicker">Remote Workspace</div>
        <div class="mt-1 flex flex-wrap items-center gap-2">
          <h3 class="truncate text-[15px] font-semibold tracking-[-0.03em] text-slate-900">
            {{ summary.workspace.name }}
          </h3>
          <NTag v-if="summary.workspace.primary" size="small" type="primary" :bordered="false">
            主工作区
          </NTag>
          <NTag size="small" :type="statusType" :bordered="false">{{ statusLabel }}</NTag>
        </div>
      </div>

      <div class="flex items-center gap-1">
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              quaternary
              circle
              size="small"
              :type="summary.workspace.primary ? 'primary' : 'default'"
              :aria-label="summary.workspace.primary ? '取消主工作区' : '设为主工作区'"
              @click="emit('primary', summary.workspace)"
            >
              <template #icon>
                <DesktopIcon name="primary" :size="14" />
              </template>
            </NButton>
          </template>
          {{ summary.workspace.primary ? '取消主工作区' : '设为主工作区' }}
        </NTooltip>

        <NTooltip v-if="showRefresh" trigger="hover">
          <template #trigger>
            <NButton
              quaternary
              circle
              size="small"
              :loading="refreshing"
              aria-label="刷新远程"
              @click="emit('refresh', summary)"
            >
              <template #icon>
                <DesktopIcon name="refresh" :size="14" />
              </template>
            </NButton>
          </template>
          刷新远程
        </NTooltip>
      </div>
    </div>

    <div class="mt-4 grid gap-2 text-[12px] leading-5 text-[var(--desktop-muted)] sm:grid-cols-2">
      <div
        v-if="summary.workspace.remoteInstanceId"
        class="rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-chip-bg)] px-3 py-2"
      >
        <div class="desktop-kicker !text-[9px]">Instance</div>
        <div class="mt-1 min-w-0 break-all text-[12px] text-[var(--desktop-text)]">
          {{ summary.workspace.remoteInstanceId }}
        </div>
      </div>
      <div
        v-if="summary.modelName"
        class="rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-chip-bg)] px-3 py-2"
      >
        <div class="desktop-kicker !text-[9px]">Model</div>
        <div class="mt-1 min-w-0 break-all text-[12px] text-[var(--desktop-text)]">
          {{ summary.modelName }}
        </div>
      </div>
      <div
        v-if="summary.deployStatus"
        class="rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-chip-bg)] px-3 py-2"
      >
        <div class="desktop-kicker !text-[9px]">Status</div>
        <div class="mt-1 min-w-0 break-all text-[12px] text-[var(--desktop-text)]">
          {{ summary.deployStatus }}
        </div>
      </div>
      <div class="rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-chip-bg)] px-3 py-2">
        <div class="desktop-kicker !text-[9px]">Updated</div>
        <div class="mt-1 min-w-0 break-all text-[12px] text-[var(--desktop-text)]">
          {{ updatedAtLabel }}
        </div>
      </div>
    </div>

    <div class="mt-3 rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-chip-bg)] px-3 py-2 text-[12px] leading-5 text-[var(--desktop-muted)]">
      <span class="desktop-kicker !text-[9px]">Origin</span>
      <div class="mt-1 break-all text-[12px] text-[var(--desktop-text)]">
        {{ summary.workspace.serverOrigin || '未记录服务地址' }}
      </div>
    </div>

    <div class="mt-auto flex flex-wrap items-center justify-between gap-2 pt-4">
      <NButton type="primary" strong size="small" class="desktop-elevated-button" @click="emit('open', summary)">
        打开
      </NButton>
      <div class="flex flex-wrap gap-2">
        <NButton size="small" tertiary @click="emit('edit', summary)">
          编辑
        </NButton>
        <NButton size="small" tertiary :loading="restarting" @click="emit('restart', summary)">
          重启
        </NButton>
        <NButton size="small" tertiary type="error" :loading="deleting" @click="emit('delete', summary)">
          删除
        </NButton>
      </div>
    </div>
  </div>
</template>
