<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NCard, NButton, NInput, NSpin, NList, NListItem, NThing, useMessage } from 'naive-ui'
import { listShellFiles, getShellFile, deleteShellFile } from '../../api/shellFiles'
import type { FileListEntry } from '../../api/shellFiles'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const props = defineProps<{ id: string }>()
const route = useRoute()
const message = useMessage()

const shellId = computed(() => props.id || (route.params.id as string))
const path = ref('')
const entries = ref<FileListEntry[]>([])
const loading = ref(true)
const fileContent = ref<string | null>(null)
const currentPath = ref('')

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: '壳列表', path: '/shells' },
  { label: '文件管理' },
])

async function loadDir(p: string) {
  if (!shellId.value) return
  loading.value = true
  fileContent.value = null
  try {
    if (!p) {
      const res = await listShellFiles(shellId.value)
      if (res.entries && res.entries.length) {
        entries.value = res.entries
      } else if (res.paths && res.paths.length) {
        entries.value = res.paths.map((pa) => ({
          name: pa.split('/').filter(Boolean).pop() || pa,
          path: pa,
          is_dir: true,
        }))
      } else {
        entries.value = []
      }
    } else {
      const data = await getShellFile(shellId.value, p) as { entries?: FileListEntry[]; paths?: string[] }
      if (data && typeof data === 'object') {
        if (Array.isArray((data as { entries?: FileListEntry[] }).entries)) {
          entries.value = (data as { entries: FileListEntry[] }).entries
        } else if (Array.isArray((data as { paths?: string[] }).paths)) {
          entries.value = (data as { paths: string[] }).paths.map((pa) => ({
            name: pa.split('/').filter(Boolean).pop() || pa,
            path: pa,
            is_dir: true,
          }))
        } else {
          entries.value = []
        }
      } else {
        entries.value = []
      }
    }
    currentPath.value = p
  } catch {
    message.error('加载目录失败')
    entries.value = []
  } finally {
    loading.value = false
  }
}

async function openEntry(entry: FileListEntry) {
  if (entry.is_dir) {
    path.value = entry.path
    await loadDir(entry.path)
  } else {
    loading.value = true
    try {
      const data = await getShellFile(shellId.value, entry.path) as string
      fileContent.value = typeof data === 'string' ? data : JSON.stringify(data, null, 2)
    } catch {
      message.error('读取文件失败')
    } finally {
      loading.value = false
    }
  }
}

function handleDownload(entry: FileListEntry) {
  getShellFile(shellId.value, entry.path, { download: true })
  message.success('开始下载')
}

async function handleDelete(entry: FileListEntry) {
  if (!confirm(`确定删除 ${entry.name}？`)) return
  try {
    await deleteShellFile(shellId.value, entry.path)
    message.success('已删除')
    loadDir(currentPath.value)
  } catch {
    message.error('删除失败')
  }
}

watch(
  shellId,
  (id) => {
    if (id) loadDir('')
  },
  { immediate: true }
)
watch(path, (p) => loadDir(p || ''), { immediate: false })
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-semibold text-gray-800">壳文件管理</h1>
      <NButton quaternary @click="$router.push(`/shells/${shellId}`)">返回壳详情</NButton>
    </div>
    <NCard title="目录浏览">
      <NInput v-model:value="path" placeholder="路径（留空为根）" class="mb-4" @keyup.enter="loadDir(path)" />
      <NSpin :show="loading">
        <NList v-if="entries.length">
          <NListItem v-for="e in entries" :key="e.path" class="cursor-pointer hover:bg-gray-50" @click="openEntry(e)">
            <NThing>
              <template #header>
                <span>{{ e.is_dir ? '📁' : '📄' }} {{ e.name }}</span>
              </template>
              <template #header-extra>
                <span v-if="!e.is_dir" class="text-gray-500 text-sm">{{ e.size != null ? `${(e.size / 1024).toFixed(1)} KB` : '' }}</span>
                <NButton v-if="!e.is_dir" size="tiny" class="ml-2" @click.stop="handleDownload(e)">下载</NButton>
                <NButton size="tiny" type="error" class="ml-1" @click.stop="handleDelete(e)">删除</NButton>
              </template>
            </NThing>
          </NListItem>
        </NList>
        <p v-else class="text-gray-500">暂无文件或无法访问</p>
      </NSpin>
    </NCard>
    <NCard v-if="fileContent !== null" title="文件内容">
      <pre class="max-h-96 overflow-auto whitespace-pre-wrap rounded bg-gray-50 p-4 text-sm">{{ fileContent }}</pre>
    </NCard>
  </div>
</template>
