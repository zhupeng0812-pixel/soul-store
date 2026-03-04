<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted } from 'vue'
import { NButton } from 'naive-ui'
import type { ChatAttachment } from '../../types'
import { apiClient } from '../../api/client'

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

// ── Blob URL（方案 A）──────────────────────────────────────────────────────────
// <img src> 不携带 Authorization 头，直接使用 API URL 会触发 401。
// 改为在组件挂载时用 fetch + Authorization 拉取图片，转为 blob: URL 后再赋给 <img>。
const blobUrl = ref<string | null>(null)
const imageLoading = ref(false)
const imageError = ref(false)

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
    // 若后端返回的不是图片（如 JSON 错误或 HTML），直接当作加载失败处理
    if (!contentType.startsWith('image/') && contentType !== 'application/octet-stream') {
      console.warn('[ChatFileCard] unexpected content-type:', contentType, 'url:', buildFileUrl())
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
  // blob URL 已存在但图片无法渲染（blob 内容非合法图片数据）
  console.warn('[ChatFileCard] img element onerror, blobUrl:', blobUrl.value)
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
    <!-- 图片正常显示：block 防止被父级行高压扁，h-auto 保持原始比例 -->
    <img
      v-else-if="blobUrl"
      :src="blobUrl"
      :alt="attachment.name"
      class="block max-w-[240px] max-h-[180px] w-auto h-auto rounded-lg cursor-pointer"
      @error="onImgError"
      @click="downloadFile"
    />
    <div class="text-xs mt-0.5 opacity-60">{{ attachment.name }}</div>
  </div>

  <!-- 文件类型 -->
  <div
    v-else
    class="mt-1 flex items-center gap-2 rounded-lg px-3 py-2 max-w-[240px]"
    :class="role === 'user' ? 'bg-blue-400 text-white' : 'bg-white border border-gray-200 text-gray-700'"
  >
    <span class="text-xl leading-none">{{ fileIcon }}</span>
    <div class="flex-1 min-w-0">
      <div class="text-sm font-medium truncate">{{ attachment.name }}</div>
      <div class="text-xs opacity-70">{{ formattedSize }}</div>
    </div>
    <NButton
      size="tiny"
      :type="role === 'user' ? 'default' : 'primary'"
      :ghost="role === 'user'"
      @click="downloadFile"
    >
      下载
    </NButton>
  </div>
</template>
