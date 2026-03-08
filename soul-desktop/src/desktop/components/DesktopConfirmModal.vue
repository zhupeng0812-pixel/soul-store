<script setup lang="ts">
import { NButton, NModal } from 'naive-ui'

defineProps<{
  show: boolean
  title: string
  message: string
  confirmText?: string
  danger?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
  (e: 'confirm'): void
}>()
</script>

<template>
  <NModal
    :show="show"
    preset="card"
    :style="{ width: '420px', maxWidth: 'calc(100vw - 32px)' }"
    :title="title"
    @update:show="emit('update:show', $event)"
  >
    <div class="text-sm leading-7 text-[var(--desktop-muted)]">{{ message }}</div>
    <template #footer>
      <div class="flex justify-end gap-2">
        <NButton @click="emit('update:show', false)">取消</NButton>
        <NButton :type="danger ? 'error' : 'primary'" strong @click="emit('confirm')">
          {{ confirmText || '确认' }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>
