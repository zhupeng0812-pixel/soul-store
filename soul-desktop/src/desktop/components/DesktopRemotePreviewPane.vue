<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Marked } from 'marked'
import { NButton, NEmpty, NSpin, NTag, NTooltip, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopIcon from './DesktopIcon.vue'
import DesktopCodeEditor from './DesktopCodeEditor.vue'
import type { DesktopFileContent, DesktopFileEntry } from '../types'

const props = defineProps<{
  instanceId: string
  entry: DesktopFileEntry | null
  bridgeConnected?: boolean
  refreshingFiles?: boolean
  uploadingFiles?: boolean
  onRefreshFiles?: () => void
  onCreateDirectory?: () => void
  onUploadFiles?: () => void
}>()

const emit = defineEmits<{
  (e: 'saved'): void
}>()

const message = useMessage()
const loading = ref(false)
const current = ref<DesktopFileContent | null>(null)
const draft = ref('')
const saving = ref(false)
const marked = new Marked()

const isTextLike = computed(() => {
  const kind = current.value?.kind
  return ['text', 'markdown', 'json', 'csv'].includes(kind || '')
})

const markdownHtml = computed(() => {
  if (current.value?.kind !== 'markdown') return ''
  return marked.parse(draft.value) as string
})

function handleDraftUpdate(value: string) {
  draft.value = value
}

async function loadFile() {
  if (!props.entry || props.entry.isDir) {
    current.value = null
    draft.value = ''
    return
  }
  loading.value = true
  try {
    current.value = await desktopApi.cloud.readFile(props.instanceId, props.entry.relativePath)
    draft.value = current.value.content || ''
  } catch (error) {
    current.value = null
    draft.value = ''
    message.error(error instanceof Error ? error.message : '读取远程文件失败')
  } finally {
    loading.value = false
  }
}

async function saveFile() {
  if (!props.entry || !isTextLike.value) return
  saving.value = true
  try {
    await desktopApi.cloud.writeFile(props.instanceId, props.entry.relativePath, draft.value)
    message.success('远程文件已保存')
    emit('saved')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '保存失败')
  } finally {
    saving.value = false
  }
}

async function downloadFile() {
  if (!props.entry || props.entry.isDir) return
  const targetDir = await desktopApi.app.selectDirectory()
  if (!targetDir) return
  const result = await desktopApi.cloud.downloadFile(props.instanceId, props.entry.relativePath, targetDir)
  message.success(`文件已下载到 ${result.savedTo}`)
}

watch(() => [props.instanceId, props.entry?.relativePath].join('::'), loadFile, { immediate: true })
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col">
    <div class="flex items-center border-b border-[var(--desktop-border)] px-3 py-2">
      <div class="flex min-w-0 flex-1 items-center gap-2">
        <span class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">Remote Preview</span>
        <span class="truncate text-[12px] font-medium text-[var(--desktop-text)]">{{ entry?.name || '' }}</span>
        <NTag v-if="current" size="small" :bordered="false">{{ current.kind }}</NTag>
      </div>
      <div class="flex shrink-0 gap-1">
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :disabled="bridgeConnected === false"
              :loading="refreshingFiles"
              title="刷新文件"
              @click="onRefreshFiles?.()"
            >
              <template #icon>
                <DesktopIcon name="refresh" :size="14" />
              </template>
            </NButton>
          </template>
          刷新文件
        </NTooltip>
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :disabled="!bridgeConnected"
              title="新建目录"
              @click="onCreateDirectory?.()"
            >
              <template #icon>
                <DesktopIcon name="plus" :size="14" />
              </template>
            </NButton>
          </template>
          新建目录
        </NTooltip>
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :loading="uploadingFiles"
              :disabled="!bridgeConnected"
              title="上传文件"
              @click="onUploadFiles?.()"
            >
              <template #icon>
                <DesktopIcon name="upload" :size="14" />
              </template>
            </NButton>
          </template>
          上传文件
        </NTooltip>
        <NButton v-if="isTextLike" size="small" :loading="saving" @click="saveFile">保存</NButton>
        <NButton v-if="entry && !entry.isDir" size="small" tertiary @click="downloadFile">下载</NButton>
      </div>
    </div>
    <div class="flex-1 min-h-0 overflow-hidden px-3 pt-3 pb-2">
      <NSpin :show="loading" class="h-full">
        <NEmpty v-if="!entry || entry.isDir" description="选择一个文件开始预览或编辑" />
        <div v-else-if="current?.kind === 'image'" class="flex h-full items-center justify-center">
          <img
            :src="current.dataUrl"
            class="max-h-[70vh] rounded-2xl border border-[var(--desktop-border)] object-contain"
          />
        </div>
        <div
          v-else-if="current?.kind === 'pdf'"
          class="h-[72vh] overflow-hidden rounded-2xl border border-[var(--desktop-border)]"
        >
          <iframe :src="current.dataUrl" class="h-full w-full" />
        </div>
        <div v-else-if="isTextLike" class="grid h-full min-h-0 grid-cols-1 gap-3 xl:grid-cols-2">
          <div class="min-h-0">
            <DesktopCodeEditor
              fill-height
              :model-value="draft"
              :file-path="entry?.relativePath || ''"
              :kind="current?.kind || 'text'"
              @update:model-value="handleDraftUpdate"
            />
          </div>
          <div class="desktop-panel-muted h-full min-h-0 overflow-auto p-4">
            <div v-if="current?.kind === 'markdown'" class="prose max-w-none" v-html="markdownHtml" />
            <pre v-else class="whitespace-pre-wrap break-all text-sm text-stone-700">{{ draft }}</pre>
          </div>
        </div>
        <div
          v-else
          class="desktop-panel-muted flex h-full flex-col items-center justify-center gap-3 border-dashed"
        >
          <div class="text-sm text-[var(--desktop-muted)]">该文件类型暂不支持应用内编辑</div>
          <NButton @click="downloadFile">下载后用系统程序打开</NButton>
        </div>
      </NSpin>
    </div>
  </div>
</template>

<style scoped>
:deep(.n-spin-container) {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;
  overflow: hidden;
}

:deep(.n-spin-content) {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow: hidden;
  flex-direction: column;
}
</style>
