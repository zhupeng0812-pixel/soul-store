<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { NAlert, NEmpty, NSpin, NTree, type TreeOption } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopFileEntry } from '../types'

interface FileTreeNode extends TreeOption {
  key: string
  label: string
  relativePath: string
  isDir: boolean
  previewKind: string
  children?: FileTreeNode[]
}

const props = defineProps<{
  instanceId: string
}>()

const emit = defineEmits<{
  (e: 'selected', entry: DesktopFileEntry | null): void
}>()

const loading = ref(false)
const errorMessage = ref('')
const treeData = ref<FileTreeNode[]>([])
const expandedKeys = ref<string[]>([])
const selectedKeys = ref<string[]>([])
const loadedKeys = ref(new Set<string>())

function entriesToNodes(entries: DesktopFileEntry[]): FileTreeNode[] {
  return entries.map((entry) => ({
    key: entry.key,
    label: entry.name,
    relativePath: entry.relativePath,
    isDir: entry.isDir,
    previewKind: entry.previewKind,
    isLeaf: !entry.isDir,
    children: entry.isDir ? [] : undefined,
  }))
}

function findNode(nodes: FileTreeNode[], key: string): FileTreeNode | null {
  for (const node of nodes) {
    if (node.key === key) return node
    if (node.children?.length) {
      const found = findNode(node.children as FileTreeNode[], key)
      if (found) return found
    }
  }
  return null
}

async function loadRoot() {
  loading.value = true
  errorMessage.value = ''
  try {
    const entries = await desktopApi.cloud.listFiles(props.instanceId)
    treeData.value = entriesToNodes(entries)
    loadedKeys.value = new Set([''])
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '加载远程文件树失败'
  } finally {
    loading.value = false
  }
}

async function loadChildren(node: FileTreeNode) {
  if (!node.isDir || loadedKeys.value.has(node.relativePath)) return
  const entries = await desktopApi.cloud.listFiles(props.instanceId, node.relativePath)
  node.children = entriesToNodes(entries)
  loadedKeys.value.add(node.relativePath)
  treeData.value = [...treeData.value]
}

function onExpand(keys: Array<string | number>) {
  expandedKeys.value = keys.map(String)
  for (const key of expandedKeys.value) {
    const node = findNode(treeData.value, key)
    if (node) loadChildren(node)
  }
}

async function onSelect(keys: Array<string | number>) {
  selectedKeys.value = keys.map(String)
  const currentKey = selectedKeys.value[0]
  if (!currentKey) {
    emit('selected', null)
    return
  }
  const node = findNode(treeData.value, currentKey)
  if (!node) {
    emit('selected', null)
    return
  }
  if (node.isDir) {
    await loadChildren(node)
  }
  emit('selected', {
    key: node.key,
    name: String(node.label),
    relativePath: node.relativePath,
    isDir: node.isDir,
    size: 0,
    updatedAt: '',
    previewKind: node.previewKind,
  })
}

watch(
  () => props.instanceId,
  () => {
    treeData.value = []
    expandedKeys.value = []
    selectedKeys.value = []
    loadedKeys.value = new Set()
    emit('selected', null)
    loadRoot()
  },
)

onMounted(loadRoot)

defineExpose({ refresh: loadRoot })
</script>

<template>
  <div class="flex h-full flex-col rounded-3xl border border-stone-200 bg-white">
    <div class="border-b border-stone-100 px-4 py-3 text-sm font-medium text-stone-700">远程文件树</div>
    <div class="flex-1 overflow-auto p-3">
      <NSpin :show="loading">
        <NAlert v-if="errorMessage" type="error" :show-icon="false">{{ errorMessage }}</NAlert>
        <NEmpty v-else-if="treeData.length === 0" description="当前远程工作区暂无文件" />
        <NTree
          v-else
          block-line
          selectable
          :data="treeData"
          :expanded-keys="expandedKeys"
          :selected-keys="selectedKeys"
          @update:expanded-keys="onExpand"
          @update:selected-keys="onSelect"
        />
      </NSpin>
    </div>
  </div>
</template>
