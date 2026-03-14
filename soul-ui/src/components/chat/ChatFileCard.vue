<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { NButton } from 'naive-ui'
import type { ChatAttachment } from '../../types'
import { apiClient } from '../../api/client'
import ImageLightbox from './ImageLightbox.vue'

interface Props {
  attachment: ChatAttachment
  instanceId: string
  role?: 'user' | 'assistant'
}

const props = defineProps<Props>()

const isImage = computed(() => props.attachment.type === 'image')

const fileIcon = computed(() => {
  const name = props.attachment.name.toLowerCase()
  if (name.endsWith('.pdf')) return '📄'
  if (name.endsWith('.csv') || name.endsWith('.xlsx') || name.endsWith('.xls')) return '📊'
  if (name.endsWith('.json')) return '📋'
  if (name.endsWith('.txt') || name.endsWith('.md')) return '📝'
  if (name.endsWith('.zip') || name.endsWith('.tar') || name.endsWith('.gz')) return '🗜️'
  if (name.endsWith('.py')) return '🐍'
  if (name.endsWith('.js') || name.endsWith('.ts')) return '⚡'
  return '📎'
})

const formattedSize = computed(() => {
  const size = props.attachment.size
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
})

// ── Blob URL ──
const blobUrl = ref<string | null>(null)
const imageLoading = ref(false)
const imageError = ref(false)
const showLightbox = ref(false)

function buildFileUrl(): string {
  const base = (apiClient.defaults.baseURL as string) || ''
  return `${base}/api/v1/openclaw/${props.instanceId}/files/${props.attachment.path}`
}

async function fetchBlobUrl() {
  if (!isImage.value) return
  imageLoading.value = true
  imageError.value = false
  try {
    const response = await fetch(buildFileUrl(), {
      headers: {
        Authorization: apiClient.defaults.headers.common['Authorization'] as string || '',
      },
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)

    const contentType = response.headers.get('content-type') || ''
    if (!contentType.startsWith('image/') && contentType !== 'application/octet-stream') {
      throw new Error(`Non-image content-type: ${contentType}`)
    }

    const blob = await response.blob()
    if (blob.size === 0) throw new Error('Empty blob')

    if (blobUrl.value) URL.revokeObjectURL(blobUrl.value)
    blobUrl.value = URL.createObjectURL(blob)
  } catch (e) {
    console.error('[ChatFileCard] fetchBlobUrl failed:', e)
    imageError.value = true
  } finally {
    imageLoading.value = false
  }
}

function onImgError() {
  imageError.value = true
  if (blobUrl.value) {
    URL.revokeObjectURL(blobUrl.value)
    blobUrl.value = null
  }
}

onMounted(() => {
  if (isImage.value) fetchBlobUrl()
})

onUnmounted(() => {
  if (blobUrl.value) {
    URL.revokeObjectURL(blobUrl.value)
    blobUrl.value = null
  }
})

async function downloadFile() {
  try {
    const response = await fetch(buildFileUrl(), {
      headers: {
        Authorization: apiClient.defaults.headers.common['Authorization'] as string || '',
      },
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const blob = await response.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = props.attachment.name
    a.click()
    URL.revokeObjectURL(a.href)
  } catch {
    // ignore download errors
  }
}
</script>

<template>
  <!-- 图片类型 -->
  <div v-if="isImage" class="mt-1">
    <!-- 加载中占位 -->
    <div
      v-if="imageLoading"
      class="flex h-[120px] w-[200px] items-center justify-center rounded-lg bg-white/20 text-xs opacity-60"
    >
      加载中…
    </div>
    <!-- 加载失败占位 -->
    <div
      v-else-if="imageError"
      class="flex h-[60px] w-[200px] items-center justify-center rounded-lg bg-white/20 text-xs opacity-60 cursor-pointer"
      title="点击重试"
      @click="fetchBlobUrl"
    >
      🖼️ 图片加载失败，点击重试
    </div>
    <!-- 图片正常显示 -->
    <template v-else-if="blobUrl">
      <img
        :src="blobUrl"
        :alt="attachment.name"
        class="block max-w-[240px] max-h-[180px] w-auto h-auto rounded-lg cursor-pointer hover:opacity-90 transition-opacity"
        title="点击放大查看"
        @error="onImgError"
        @click="showLightbox = true"
      />
      <div class="flex items-center gap-2 mt-0.5">
        <span class="text-xs opacity-60">{{ attachment.name }}</span>
        <button
          class="text-xs opacity-50 hover:opacity-100 underline transition-opacity"
          @click="downloadFile"
        >
          下载
        </button>
      </div>
    </template>

    <!-- Lightbox 放大预览 -->
    <ImageLightbox
      v-if="showLightbox && blobUrl"
      :src="blobUrl"
      :alt="attachment.name"
      @close="showLightbox = false"
      @download="downloadFile(); showLightbox = false"
    />
  </div>

  <!-- 文件类型 -->
  <div
    v-else
    class="mt-1 flex items-center gap-2 rounded-lg px-3 py-2 max-w-[240px]"
    :class="role === 'user' ? 'bg-white/20 border border-white/30 text-white' : 'bg-white border border-gray-200 text-gray-700'"
  >
    <span class="text-xl leading-none">{{ fileIcon }}</span>
    <div class="flex-1 min-w-0">
      <div class="text-sm font-medium truncate">{{ attachment.name }}</div>
      <div class="text-xs opacity-70">{{ formattedSize }}</div>
    </div>
    <button
      v-if="role === 'user'"
      class="shrink-0 rounded px-1.5 py-0.5 text-xs border border-white/50 text-white/90 hover:bg-white/20 transition-colors"
      @click="downloadFile"
    >
      下载
    </button>
    <NButton
      v-else
      size="tiny"
      type="primary"
      @click="downloadFile"
    >
      下载
    </NButton>
  </div>
</template>
