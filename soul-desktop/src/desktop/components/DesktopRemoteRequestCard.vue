<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NTag } from 'naive-ui'
import type { DesktopRemoteInstanceRequest } from '../types'
import DesktopOverflowTooltip from './DesktopOverflowTooltip.vue'

const props = defineProps<{
  request: DesktopRemoteInstanceRequest
  retrying?: boolean
  deleting?: boolean
}>()

const emit = defineEmits<{
  (e: 'retry', request: DesktopRemoteInstanceRequest): void
  (e: 'delete', request: DesktopRemoteInstanceRequest): void
}>()

const statusType = computed(() => {
  if (props.request.status === 'fulfilled') return 'success'
  if (props.request.status === 'failed' || props.request.status === 'rejected' || props.request.status === 'cancelled') {
    return 'error'
  }
  if (props.request.status === 'provisioning') return 'warning'
  return 'info'
})

const statusLabel = computed(() => {
  if (props.request.status === 'pending_review') return '待审核'
  if (props.request.status === 'approved') return '已同意'
  if (props.request.status === 'provisioning') return '创建中'
  if (props.request.status === 'fulfilled') return '已完成'
  if (props.request.status === 'failed') return '失败'
  if (props.request.status === 'rejected') return '已拒绝'
  if (props.request.status === 'cancelled') return '已取消'
  return props.request.status
})

const canRetry = computed(() =>
  props.request.status === 'failed' || props.request.status === 'rejected' || props.request.status === 'cancelled',
)

const canDelete = computed(() =>
  props.request.status === 'failed' || props.request.status === 'rejected' || props.request.status === 'cancelled',
)
</script>

<template>
  <div class="desktop-panel-muted flex h-full flex-col rounded-[20px] px-4 py-4">
    <div class="min-w-0">
      <div class="desktop-kicker">Remote Request</div>
      <div class="mt-1 flex flex-wrap items-center gap-2">
        <DesktopOverflowTooltip
          tag="h3"
          class="truncate text-[15px] font-semibold tracking-[-0.03em] text-slate-900"
          :content="request.name"
        >
          {{ request.name }}
        </DesktopOverflowTooltip>
        <NTag size="small" type="info" :bordered="false">远程申请</NTag>
        <NTag size="small" :type="statusType" :bordered="false">
          {{ statusLabel }}
        </NTag>
      </div>
    </div>

    <div v-if="request.reason" class="mt-3 text-[13px] leading-6 text-[var(--desktop-muted)]">
      {{ request.reason }}
    </div>

    <div class="mt-4 grid gap-2 text-[12px] leading-5 text-[var(--desktop-muted)] sm:grid-cols-2">
      <div class="rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-chip-bg)] px-3 py-2">
        <div class="desktop-kicker !text-[9px]">Approval</div>
        <div class="mt-1 text-[12px] text-[var(--desktop-text)]">{{ request.approvalMode }}</div>
      </div>
      <div
        v-if="request.instanceId"
        class="rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-chip-bg)] px-3 py-2"
      >
        <div class="desktop-kicker !text-[9px]">Instance</div>
        <div class="mt-1 break-all text-[12px] text-[var(--desktop-text)]">{{ request.instanceId }}</div>
      </div>
      <div
        v-if="request.modelName"
        class="rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-chip-bg)] px-3 py-2"
      >
        <div class="desktop-kicker !text-[9px]">Model</div>
        <div class="mt-1 break-all text-[12px] text-[var(--desktop-text)]">{{ request.modelName }}</div>
      </div>
      <div class="rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-chip-bg)] px-3 py-2">
        <div class="desktop-kicker !text-[9px]">Updated</div>
        <div class="mt-1 text-[12px] text-[var(--desktop-text)]">
          {{ new Date(request.updatedAt || request.createdAt).toLocaleString() }}
        </div>
      </div>
    </div>

    <div class="mt-3 flex flex-wrap gap-2 text-xs text-[var(--desktop-soft)]">
      <span v-if="request.requestedModelIds.length > 1">{{ request.requestedModelIds.length }} models</span>
      <span v-if="request.soulId">已绑定 Soul</span>
    </div>

    <div v-if="request.failureReason" class="mt-3 rounded-2xl bg-rose-50 px-3 py-3 text-xs leading-6 text-rose-600">
      {{ request.failureReason }}
    </div>

    <div v-if="canRetry || canDelete" class="mt-auto flex flex-wrap gap-2 pt-4">
      <NButton
        v-if="canRetry"
        size="small"
        tertiary
        :loading="retrying"
        @click="emit('retry', request)"
      >
        重新申请
      </NButton>
      <NButton
        v-if="canDelete"
        size="small"
        tertiary
        type="error"
        :loading="deleting"
        @click="emit('delete', request)"
      >
        删除
      </NButton>
    </div>
  </div>
</template>
