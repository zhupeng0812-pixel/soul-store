<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NIcon } from 'naive-ui'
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

const imageUrl = computed(() => {
  if (!isImage.value) return null
  const base = (apiClient.defaults.baseURL as string) || ''
  return `${base}/api/v1/openclaw/${props.instanceId}/files/${props.attachment.path}`
})

async function downloadFile() {
  const base = (apiClient.defaults.baseURL as string) || ''
  const url = `${base}/api/v1/openclaw/${props.instanceId}/files/${props.attachment.path}`
  try {
    const response = await fetch(url, {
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
    <img
      :src="imageUrl!"
      :alt="attachment.name"
      class="max-w-[240px] max-h-[180px] rounded-lg object-cover cursor-pointer"
      loading="lazy"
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
