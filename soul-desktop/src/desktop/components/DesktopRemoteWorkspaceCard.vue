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
  <div class="desktop-panel-muted h-full w-full rounded-[24px] px-4 py-4">
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center gap-2">
          <h3 class="truncate text-[16px] font-semibold tracking-[-0.03em] text-slate-900">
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
      <NButton tertiary @click="emit('edit', summary)">
        修改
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
