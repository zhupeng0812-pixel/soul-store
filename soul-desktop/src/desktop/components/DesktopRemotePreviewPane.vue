<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Marked } from 'marked'
import { NButton, NEmpty, NSpin, NTag, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopCodeEditor from './DesktopCodeEditor.vue'
import type { DesktopFileContent, DesktopFileEntry } from '../types'

const props = defineProps<{
  instanceId: string
  entry: DesktopFileEntry | null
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
    <div class="flex items-center justify-between border-b border-[var(--desktop-border)] px-4 py-3">
      <div>
        <div class="desktop-kicker">Remote Preview</div>
        <div class="mt-1 text-sm font-semibold text-[var(--desktop-text)]">
          {{ entry?.name || '远程预览区' }}
        </div>
        <div class="text-xs text-[var(--desktop-soft)]">
          {{ entry?.relativePath || '选择一个远程文件开始预览' }}
        </div>
      </div>
      <div class="flex gap-2">
        <NTag v-if="current" size="small" :bordered="false">{{ current.kind }}</NTag>
        <NButton v-if="isTextLike" size="small" :loading="saving" @click="saveFile">保存</NButton>
        <NButton v-if="entry && !entry.isDir" size="small" tertiary @click="downloadFile">下载</NButton>
      </div>
    </div>
    <div class="flex-1 overflow-auto p-3">
      <NSpin :show="loading">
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
        <div v-else-if="isTextLike" class="grid h-full grid-cols-1 gap-3 xl:grid-cols-2">
          <DesktopCodeEditor
            :model-value="draft"
            :file-path="entry?.relativePath || ''"
            :kind="current?.kind || 'text'"
            @update:model-value="handleDraftUpdate"
          />
          <div class="desktop-panel-muted h-full overflow-auto p-4">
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
