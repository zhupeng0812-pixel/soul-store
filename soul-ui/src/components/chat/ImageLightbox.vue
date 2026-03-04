<script setup lang="ts">
import { NButton } from 'naive-ui'

interface Props {
  src: string
  alt?: string
}

defineProps<Props>()
const emit = defineEmits<{
  close: []
  download: []
}>()

function handleOverlayClick(e: MouseEvent) {
  if (e.target === e.currentTarget) {
    emit('close')
  }
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') emit('close')
}
</script>

<template>
  <Teleport to="body">
    <div
      class="lightbox-overlay"
      tabindex="0"
      @click="handleOverlayClick"
      @keydown="handleKeydown"
    >
      <div class="lightbox-toolbar">
        <NButton size="small" ghost type="primary" @click="emit('download')">
          下载
        </NButton>
        <NButton size="small" ghost @click="emit('close')">
          关闭
        </NButton>
      </div>
      <img
        :src="src"
        :alt="alt || ''"
        class="lightbox-image"
      />
    </div>
  </Teleport>
</template>

<style scoped>
.lightbox-overlay {
  position: fixed;
  inset: 0;
  z-index: 9999;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.75);
  backdrop-filter: blur(4px);
  outline: none;
}

.lightbox-toolbar {
  position: absolute;
  top: 16px;
  right: 16px;
  display: flex;
  gap: 8px;
  z-index: 10000;
}

.lightbox-image {
  max-width: 90vw;
  max-height: 90vh;
  object-fit: contain;
  border-radius: 8px;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
}
</style>
