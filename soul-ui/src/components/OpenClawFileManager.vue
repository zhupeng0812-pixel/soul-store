<script setup lang="ts">
import { ref, onMounted } from 'vue'
import {
  NButton, NInput, NList, NListItem, NThing, NSpin, NTag, NAlert, NSpace,
  useMessage,
} from 'naive-ui'
import { listOpenClawFiles, getOpenClawFile, putOpenClawFile } from '../api/openclaw'

interface FileEntry {
  name: string
  path: string
  is_dir: boolean
  size?: number
}

const props = defineProps<{ instanceId: string }>()
const message = useMessage()

const agentOnline = ref<boolean | null>(null)
const agentError = ref('')
const entries = ref<FileEntry[]>([])
const loadingFiles = ref(false)

const selectedFile = ref<FileEntry | null>(null)
const fileContent = ref('')
const fileContentOriginal = ref('')
const loadingContent = ref(false)
const saving = ref(false)
const editingContent = ref(false)

function parseEntries(data: unknown): FileEntry[] {
  if (!data || typeof data !== 'object') return []
  const d = data as Record<string, unknown>

  // Handle { entries: FileEntry[] }
  if (Array.isArray(d.entries)) {
    return (d.entries as FileEntry[])
  }
  // Handle { paths: string[] }
  if (Array.isArray(d.paths)) {
    return (d.paths as string[]).map((p: string) => ({
      name: p.split('/').filter(Boolean).pop() || p,
      path: p,
      is_dir: true,
    }))
  }
  // Handle bare array
  if (Array.isArray(data)) {
    return (data as FileEntry[])
  }
  return []
}

async function loadFiles() {
  if (!props.instanceId) return
  loadingFiles.value = true
  agentError.value = ''
  agentOnline.value = null
  try {
    const data = await listOpenClawFiles(props.instanceId)
    entries.value = parseEntries(data)
    agentOnline.value = true
  } catch (e: unknown) {
    agentOnline.value = false
    const err = e as { response?: { data?: { detail?: string } }; message?: string }
    agentError.value = err.response?.data?.detail || err.message || '连接失败'
    entries.value = []
  } finally {
    loadingFiles.value = false
  }
}

async function selectFile(entry: FileEntry) {
  if (entry.is_dir) return
  selectedFile.value = entry
  fileContent.value = ''
  fileContentOriginal.value = ''
  editingContent.value = false
  loadingContent.value = true
  try {
    const content = await getOpenClawFile(props.instanceId, entry.path)
    fileContent.value = content
    fileContentOriginal.value = content
  } catch {
    message.error('读取文件失败')
    fileContent.value = ''
    fileContentOriginal.value = ''
  } finally {
    loadingContent.value = false
  }
}

function cancelEdit() {
  fileContent.value = fileContentOriginal.value
  editingContent.value = false
}

async function saveFile() {
  if (!selectedFile.value) return
  saving.value = true
  try {
    await putOpenClawFile(props.instanceId, selectedFile.value.path, fileContent.value)
    fileContentOriginal.value = fileContent.value
    editingContent.value = false
    message.success('保存成功')
  } catch {
    message.error('保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(loadFiles)
</script>

<template>
  <div class="space-y-3">
    <!-- Soul-agent status bar -->
    <div class="flex items-center gap-3">
      <template v-if="agentOnline === null">
        <NSpin size="small" />
        <span class="text-sm text-gray-500">检测 soul-agent 状态...</span>
      </template>
      <template v-else-if="agentOnline">
        <NTag type="success" size="small">
          <span class="mr-1">●</span> soul-agent 在线
        </NTag>
      </template>
      <template v-else>
        <NTag type="error" size="small">
          <span class="mr-1">●</span> soul-agent 离线
        </NTag>
      </template>
      <NButton size="small" :loading="loadingFiles" @click="loadFiles">刷新</NButton>
    </div>

    <!-- Offline warning -->
    <NAlert v-if="agentOnline === false" type="warning" title="soul-agent 未运行">
      soul-agent 未运行，请确保实例已部署并在线。
      <div v-if="agentError" class="mt-1 text-xs text-gray-500">{{ agentError }}</div>
    </NAlert>

    <!-- File manager layout -->
    <div v-if="agentOnline" class="flex gap-4" style="min-height: 400px">
      <!-- Left: file list -->
      <div class="w-56 shrink-0 rounded border border-gray-200">
        <div class="border-b border-gray-200 px-3 py-2 text-sm font-medium text-gray-600">
          文件列表
        </div>
        <NSpin :show="loadingFiles">
          <NList v-if="entries.length" hoverable clickable size="small">
            <NListItem
              v-for="entry in entries"
              :key="entry.path"
              class="cursor-pointer"
              :class="selectedFile?.path === entry.path ? 'bg-blue-50' : ''"
              @click="selectFile(entry)"
            >
              <NThing>
                <template #header>
                  <span class="text-sm">
                    {{ entry.is_dir ? '[dir] ' : '' }}{{ entry.name }}
                  </span>
                </template>
                <template v-if="entry.size != null" #description>
                  <span class="text-xs text-gray-400">{{ (entry.size / 1024).toFixed(1) }} KB</span>
                </template>
              </NThing>
            </NListItem>
          </NList>
          <div v-else class="p-4 text-sm text-gray-400">暂无文件</div>
        </NSpin>
      </div>

      <!-- Right: file content -->
      <div class="flex-1 rounded border border-gray-200">
        <template v-if="!selectedFile">
          <div class="flex h-full items-center justify-center text-sm text-gray-400">
            点击左侧文件查看内容
          </div>
        </template>
        <template v-else>
          <div class="border-b border-gray-200 px-3 py-2 flex items-center justify-between">
            <span class="text-sm font-medium text-gray-700">{{ selectedFile.path }}</span>
            <NSpace size="small">
              <template v-if="!editingContent">
                <NButton size="small" @click="editingContent = true">编辑</NButton>
              </template>
              <template v-else>
                <NButton size="small" type="primary" :loading="saving" @click="saveFile">保存</NButton>
                <NButton size="small" @click="cancelEdit">取消</NButton>
              </template>
            </NSpace>
          </div>
          <div class="p-3">
            <NSpin :show="loadingContent">
              <NInput
                v-model:value="fileContent"
                type="textarea"
                :autosize="{ minRows: 16 }"
                :readonly="!editingContent"
                class="font-mono text-sm"
                :style="editingContent ? '' : 'background: #f9fafb'"
              />
            </NSpin>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>
