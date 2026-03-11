<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NTag } from 'naive-ui'
import type { DesktopRemoteInstanceRequest } from '../types'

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
  if (props.request.status === 'pending_review') return '待审批'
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
  <div class="desktop-panel-muted h-full rounded-[24px] px-4 py-4">
    <div class="flex items-start justify-between gap-3">
      <div class="min-w-0">
        <div class="desktop-kicker">Remote Request</div>
        <div class="mt-1 flex flex-wrap items-center gap-2">
          <h3 class="truncate text-[16px] font-semibold tracking-[-0.03em] text-slate-900">
            {{ request.name }}
          </h3>
          <NTag size="small" type="info" :bordered="false">远程申请</NTag>
          <NTag size="small" :type="statusType" :bordered="false">
            {{ statusLabel }}
          </NTag>
        </div>
      </div>
    </div>

    <div v-if="request.reason" class="mt-3 text-[13px] leading-6 text-[var(--desktop-muted)]">
      {{ request.reason }}
    </div>

    <div class="mt-3 flex flex-wrap gap-2 text-xs text-[var(--desktop-soft)]">
      <span>审批：{{ request.approvalMode }}</span>
      <span v-if="request.instanceId">实例：{{ request.instanceId }}</span>
      <span v-if="request.modelName">模型：{{ request.modelName }}</span>
      <span v-if="request.requestedModelIds.length > 1">已选 {{ request.requestedModelIds.length }} 个模型</span>
      <span v-if="request.soulId">已绑定灵魂</span>
    </div>

    <div v-if="request.failureReason" class="mt-2 text-xs leading-6 text-rose-600">
      {{ request.failureReason }}
    </div>

    <div class="mt-3 text-xs text-[var(--desktop-soft)]">
      更新时间：{{ new Date(request.updatedAt || request.createdAt).toLocaleString() }}
    </div>

    <div v-if="canRetry || canDelete" class="mt-4 flex flex-wrap gap-2">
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
