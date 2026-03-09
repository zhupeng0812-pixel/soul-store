<script setup lang="ts">
import { h, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
  NEmpty,
  NInput,
  NPopconfirm,
  NSpin,
  NTree,
  NTooltip,
  useMessage,
  type TreeOption,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopFileEntry } from '../types'

interface FileTreeNode extends TreeOption {
  key: string
  label: string
  relativePath: string
  isDir: boolean
  previewKind: string
  size: number
  children?: FileTreeNode[]
}

const props = defineProps<{
  instanceId: string
  selectedPath?: string | null
  bridgeConnected?: boolean
}>()

const emit = defineEmits<{
  (e: 'selected', entry: DesktopFileEntry | null): void
  (e: 'changed'): void
}>()

const message = useMessage()
const loading = ref(false)
const errorMessage = ref('')
const treeData = ref<FileTreeNode[]>([])
const expandedKeys = ref<string[]>([])
const selectedKeys = ref<string[]>([])
const loadedKeys = ref(new Set<string>())
const renamingKey = ref<string | null>(null)
const renameValue = ref('')
const creatingDirIn = ref<string | null>(null)
const newDirName = ref('')
const uploading = ref(false)

function entriesToNodes(entries: DesktopFileEntry[]): FileTreeNode[] {
  return entries.map((entry) => ({
    key: entry.key,
    label: entry.name,
    relativePath: entry.relativePath,
    isDir: entry.isDir,
    previewKind: entry.previewKind,
    size: entry.size,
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

function removeNode(nodes: FileTreeNode[], key: string): boolean {
  for (let index = 0; index < nodes.length; index += 1) {
    const node = nodes[index]
    if (!node) continue
    if (node.key === key) {
      nodes.splice(index, 1)
      return true
    }
    if (node.children?.length && removeNode(node.children as FileTreeNode[], key)) {
      return true
    }
  }
  return false
}

async function loadChildren(node: FileTreeNode) {
  if (props.bridgeConnected === false) return
  if (!node.isDir || loadedKeys.value.has(node.relativePath)) return
  const entries = await desktopApi.cloud.listFiles(props.instanceId, node.relativePath)
  node.children = entriesToNodes(entries)
  loadedKeys.value.add(node.relativePath)
  treeData.value = [...treeData.value]
}

async function restoreSelection(targetPath: string | null) {
  if (!targetPath) {
    selectedKeys.value = []
    emit('selected', null)
    return
  }
  const parts = targetPath.split('/').filter(Boolean)
  let currentPath = ''
  for (let index = 0; index < parts.length - 1; index += 1) {
    currentPath = currentPath ? `${currentPath}/${parts[index]}` : parts[index] || ''
    if (!currentPath) continue
    if (!expandedKeys.value.includes(currentPath)) {
      expandedKeys.value = [...expandedKeys.value, currentPath]
    }
    const node = findNode(treeData.value, currentPath)
    if (node) {
      await loadChildren(node)
    }
  }
  selectedKeys.value = [targetPath]
  const node = findNode(treeData.value, targetPath)
  if (node) {
    emit('selected', {
      key: node.key,
      name: String(node.label),
      relativePath: node.relativePath,
      isDir: node.isDir,
      size: node.size,
      updatedAt: '',
      previewKind: node.previewKind,
    })
  }
}

async function loadRoot() {
  if (!props.instanceId) {
    treeData.value = []
    errorMessage.value = ''
    loadedKeys.value = new Set()
    loading.value = false
    return
  }

  if (props.bridgeConnected === false) {
    loading.value = false
    errorMessage.value = ''
    treeData.value = []
    loadedKeys.value = new Set()
    renamingKey.value = null
    creatingDirIn.value = null
    return
  }

  loading.value = true
  errorMessage.value = ''
  try {
    const entries = await desktopApi.cloud.listFiles(props.instanceId)
    treeData.value = entriesToNodes(entries)
    loadedKeys.value = new Set([''])
    await restoreSelection(props.selectedPath || null)
  } catch (error) {
    treeData.value = []
    errorMessage.value = error instanceof Error ? error.message : '加载远程文件树失败'
  } finally {
    loading.value = false
  }
}

async function refreshDirectory(dirPath = '') {
  if (!dirPath) {
    loadedKeys.value = new Set()
    await loadRoot()
    return
  }
  const node = findNode(treeData.value, dirPath)
  if (node) {
    loadedKeys.value.delete(dirPath)
    node.children = []
    treeData.value = [...treeData.value]
    await loadChildren(node)
  }
}

function onExpand(keys: Array<string | number>) {
  expandedKeys.value = keys.map(String)
  for (const key of expandedKeys.value) {
    const node = findNode(treeData.value, key)
    if (node) {
      loadChildren(node).catch((error) => {
        message.error(error instanceof Error ? error.message : '加载目录失败')
      })
    }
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
    size: node.size,
    updatedAt: '',
    previewKind: node.previewKind,
  })
}

function startRename(node: FileTreeNode) {
  renamingKey.value = node.key
  renameValue.value = String(node.label || '')
}

async function commitRename(node: FileTreeNode) {
  const nextName = renameValue.value.trim()
  if (!nextName || nextName === node.label) {
    renamingKey.value = null
    return
  }
  const parentPath = node.relativePath.includes('/')
    ? node.relativePath.slice(0, node.relativePath.lastIndexOf('/'))
    : ''
  const newPath = parentPath ? `${parentPath}/${nextName}` : nextName
  try {
    await desktopApi.cloud.renameFile(props.instanceId, node.relativePath, newPath)
    node.label = nextName
    node.key = newPath
    node.relativePath = newPath
    renamingKey.value = null
    treeData.value = [...treeData.value]
    emit('changed')
    message.success('远程文件已重命名')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '重命名失败')
  }
}

async function handleDelete(node: FileTreeNode) {
  try {
    await desktopApi.cloud.deleteFile(props.instanceId, node.relativePath)
    removeNode(treeData.value, node.key)
    treeData.value = [...treeData.value]
    if (selectedKeys.value[0] === node.key) {
      selectedKeys.value = []
      emit('selected', null)
    }
    emit('changed')
    message.success('远程文件已删除')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '删除失败')
  }
}

function startCreateDir() {
  const selected = selectedKeys.value[0] ? findNode(treeData.value, selectedKeys.value[0]) : null
  creatingDirIn.value = selected?.isDir ? selected.relativePath : ''
  newDirName.value = ''
}

async function commitCreateDir() {
  const name = newDirName.value.trim()
  if (!name) {
    creatingDirIn.value = null
    return
  }
  const targetDir = creatingDirIn.value || ''
  const fullPath = targetDir ? `${targetDir}/${name}` : name
  try {
    await desktopApi.cloud.mkdir(props.instanceId, fullPath)
    creatingDirIn.value = null
    newDirName.value = ''
    await refreshDirectory(targetDir)
    if (targetDir && !expandedKeys.value.includes(targetDir)) {
      expandedKeys.value = [...expandedKeys.value, targetDir]
    }
    emit('changed')
    message.success('远程目录已创建')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '创建目录失败')
  }
}

async function downloadFile(node: FileTreeNode) {
  try {
    const targetDir = await desktopApi.app.selectDirectory()
    if (!targetDir) return
    const result = await desktopApi.cloud.downloadFile(props.instanceId, node.relativePath, targetDir)
    message.success(`已下载到 ${result.savedTo}`)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '下载失败')
  }
}

async function triggerUpload() {
  const localPaths = await desktopApi.app.selectFiles()
  if (!localPaths.length) return
  const selected = selectedKeys.value[0] ? findNode(treeData.value, selectedKeys.value[0]) : null
  const targetDir = selected?.isDir
    ? selected.relativePath
    : selected?.relativePath.includes('/')
      ? selected.relativePath.slice(0, selected.relativePath.lastIndexOf('/'))
      : ''
  uploading.value = true
  try {
    const result = await desktopApi.cloud.uploadFiles(props.instanceId, localPaths, targetDir)
    await refreshDirectory(targetDir)
    emit('changed')
    message.success(`已上传 ${result.uploaded.length} 个文件`)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '上传失败')
  } finally {
    uploading.value = false
  }
}

function renderLabel({ option }: { option: TreeOption }) {
  const node = option as FileTreeNode
  const isRenaming = renamingKey.value === node.key

  if (isRenaming) {
    return h('div', { class: 'flex items-center gap-1 w-full' }, [
      h(NInput, {
        value: renameValue.value,
        size: 'tiny',
        style: 'width: 140px',
        autofocus: true,
        onUpdateValue: (value: string) => {
          renameValue.value = value
        },
        onKeydown: (event: KeyboardEvent) => {
          if (event.key === 'Enter') {
            event.stopPropagation()
            commitRename(node)
          }
          if (event.key === 'Escape') {
            event.stopPropagation()
            renamingKey.value = null
          }
        },
        onClick: (event: MouseEvent) => event.stopPropagation(),
      }),
      h(
        NButton,
        {
          size: 'tiny',
          type: 'primary',
          onClick: (event: MouseEvent) => {
            event.stopPropagation()
            commitRename(node)
          },
        },
        { default: () => '✓' },
      ),
      h(
        NButton,
        {
          size: 'tiny',
          onClick: (event: MouseEvent) => {
            event.stopPropagation()
            renamingKey.value = null
          },
        },
        { default: () => '✕' },
      ),
    ])
  }

  return h('div', { class: 'group flex w-full items-center justify-between gap-2' }, [
    h('span', { class: 'truncate' }, String(node.label || '')),
    h('span', { class: 'ml-2 flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100' }, [
      h(
        NTooltip,
        { trigger: 'hover' },
        {
          trigger: () =>
            h(
              NButton,
              {
                size: 'tiny',
                quaternary: true,
                onClick: (event: MouseEvent) => {
                  event.stopPropagation()
                  startRename(node)
                },
              },
              { default: () => '✏' },
            ),
          default: () => '重命名',
        },
      ),
      !node.isDir
        ? h(
            NTooltip,
            { trigger: 'hover' },
            {
              trigger: () =>
                h(
                  NButton,
                  {
                    size: 'tiny',
                    quaternary: true,
                    onClick: (event: MouseEvent) => {
                      event.stopPropagation()
                      downloadFile(node)
                    },
                  },
                  { default: () => '⬇' },
                ),
              default: () => '下载',
            },
          )
        : null,
      h(
        NPopconfirm,
        {
          onPositiveClick: () => handleDelete(node),
        },
        {
          trigger: () =>
            h(
              NButton,
              {
                size: 'tiny',
                quaternary: true,
                type: 'error',
                onClick: (event: MouseEvent) => event.stopPropagation(),
              },
              { default: () => '✕' },
            ),
          default: () => `确认删除「${node.label}」？`,
        },
      ),
    ]),
  ])
}

watch(
  () => props.instanceId,
  () => {
    treeData.value = []
    expandedKeys.value = []
    selectedKeys.value = []
    loadedKeys.value = new Set()
    renamingKey.value = null
    creatingDirIn.value = null
    emit('selected', null)
    loadRoot().catch(() => {})
  },
  { immediate: true },
)

watch(
  () => props.selectedPath,
  (targetPath) => {
    restoreSelection(targetPath || null).catch(() => {})
  },
)

watch(
  () => props.bridgeConnected,
  (connected, previous) => {
    if (connected === false) {
      loading.value = false
      errorMessage.value = ''
      treeData.value = []
      loadedKeys.value = new Set()
      renamingKey.value = null
      creatingDirIn.value = null
      return
    }

    if (connected === true && previous === false) {
      loadRoot().catch(() => {})
    }
  },
)

defineExpose({ refresh: loadRoot })
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col">
    <div class="border-b border-[var(--desktop-border)] px-3 py-2">
      <div class="flex items-center justify-between gap-2">
        <span class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">Remote Files</span>
        <div class="flex gap-1">
          <NButton size="small" tertiary :loading="loading" :disabled="props.bridgeConnected === false" @click="loadRoot">
            刷新
          </NButton>
          <NButton size="small" tertiary :disabled="!props.bridgeConnected" @click="startCreateDir">
            新建目录
          </NButton>
          <NButton size="small" tertiary :loading="uploading" :disabled="!props.bridgeConnected" @click="triggerUpload">
            上传
          </NButton>
        </div>
      </div>
      <div v-if="creatingDirIn !== null" class="mt-3 flex items-center gap-2">
        <NInput
          v-model:value="newDirName"
          size="small"
          placeholder="目录名称"
          @keyup.enter="commitCreateDir"
          @keyup.escape="creatingDirIn = null"
        />
        <NButton size="small" type="primary" @click="commitCreateDir">创建</NButton>
        <NButton size="small" @click="creatingDirIn = null">取消</NButton>
      </div>
    </div>
    <div class="flex-1 overflow-auto px-2 py-3">
      <NSpin :show="loading">
        <NAlert v-if="props.bridgeConnected === false" type="warning" :show-icon="false" class="mb-3">
          远程实例离线，文件树暂时不可用。请先点击上方“刷新远程”确认状态，必要时重启实例。
        </NAlert>
        <NAlert v-else-if="errorMessage" type="error" :show-icon="false" class="mb-3">
          {{ errorMessage }}
        </NAlert>
        <NEmpty v-else-if="treeData.length === 0" description="当前远程工作区暂无文件" />
        <NTree
          v-else
          block-line
          selectable
          :data="treeData"
          :expanded-keys="expandedKeys"
          :selected-keys="selectedKeys"
          :render-label="renderLabel"
          @update:expanded-keys="onExpand"
          @update:selected-keys="onSelect"
        />
      </NSpin>
    </div>
  </div>
</template>

<style scoped>
:deep(.n-tree-node-content) {
  border-radius: 14px;
  min-height: 34px;
  padding-inline: 8px;
}

:deep(.n-tree-node-content:hover) {
  background: rgba(36, 31, 28, 0.05);
}

:deep(.n-tree-node--selected > .n-tree-node-content) {
  background: rgba(29, 38, 48, 0.1);
}
</style>
