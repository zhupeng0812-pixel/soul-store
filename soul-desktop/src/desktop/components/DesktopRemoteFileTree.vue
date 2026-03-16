<script setup lang="ts">
import { computed, h, onBeforeUnmount, onMounted, ref, watch } from 'vue'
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
import {
  deriveInitialExpandedKeys,
  filterTreeNodes,
  getHiddenWorkspaceRootKey,
  normalizeExpandedKeys as normalizeFileTreeExpandedKeys,
} from '../utils/file-tree.mjs'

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
const searchHydrating = ref(false)
const errorMessage = ref('')
const treeData = ref<FileTreeNode[]>([])
const expandedKeys = ref<string[]>([])
const selectedKeys = ref<string[]>([])
const loadedKeys = ref(new Set<string>())
const hiddenRootKey = ref<string | null>(null)
const treeFullyLoaded = ref(false)
const searchQuery = ref('')
const renamingKey = ref<string | null>(null)
const renameValue = ref('')
const creatingEntryMode = ref<'file' | 'directory' | null>(null)
const creatingEntryIn = ref<string | null>(null)
const newEntryName = ref('')
const uploading = ref(false)
const contextMenuVisible = ref(false)
const contextMenuX = ref(0)
const contextMenuY = ref(0)
const contextMenuNode = ref<FileTreeNode | null>(null)
const contextMenuLabel = ref('/')
const treeShellRef = ref<HTMLElement | null>(null)
const contextMenuRef = ref<HTMLElement | null>(null)

const normalizedSearchQuery = computed(() => searchQuery.value.trim())
const searchResult = computed(() => filterTreeNodes(treeData.value, normalizedSearchQuery.value))
const displayTreeData = computed(() =>
  normalizedSearchQuery.value ? searchResult.value.nodes : treeData.value,
)
const displayExpandedKeys = computed(() =>
  normalizedSearchQuery.value ? searchResult.value.expandedKeys : expandedKeys.value,
)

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

function normalizeExpandedState(keys: string[]) {
  return normalizeFileTreeExpandedKeys(keys, hiddenRootKey.value)
}

async function buildVisibleTree(entries: DesktopFileEntry[]) {
  const nodes = entriesToNodes(entries)
  const workspaceRootKey = getHiddenWorkspaceRootKey(entries)
  const rootNode = nodes[0]
  if (!workspaceRootKey || !rootNode?.isDir) {
    hiddenRootKey.value = null
    return nodes
  }

  hiddenRootKey.value = workspaceRootKey
  await loadChildren(rootNode)
  return [...(rootNode.children || [])]
}

function getParentPath(path: string) {
  if (!path.includes('/')) return ''
  return path.slice(0, path.lastIndexOf('/'))
}

function getCurrentNode() {
  const currentKey = selectedKeys.value[0]
  return currentKey ? findNode(treeData.value, currentKey) : null
}

function getActiveSelectionPath() {
  return selectedKeys.value[0] || props.selectedPath || null
}

function resolveTargetDirectory(node: FileTreeNode | null) {
  if (!node) return ''
  return node.isDir ? node.relativePath : getParentPath(node.relativePath)
}

async function selectNode(node: FileTreeNode | null) {
  if (!node) {
    selectedKeys.value = []
    emit('selected', null)
    return
  }
  selectedKeys.value = [node.key]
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

async function loadChildren(node: FileTreeNode) {
  if (props.bridgeConnected === false) return
  if (!node.isDir || loadedKeys.value.has(node.relativePath)) return
  const entries = await desktopApi.cloud.listFiles(props.instanceId, node.relativePath)
  node.children = entriesToNodes(entries)
  loadedKeys.value.add(node.relativePath)
  treeData.value = [...treeData.value]
}

async function hydrateSearchTree(nodes: FileTreeNode[]) {
  for (const node of nodes) {
    if (!node.isDir) continue
    await loadChildren(node)
    if (node.children?.length) {
      await hydrateSearchTree(node.children)
    }
  }
}

async function ensureSearchTreeReady() {
  if (!normalizedSearchQuery.value || searchHydrating.value || treeFullyLoaded.value) return
  searchHydrating.value = true
  try {
    await hydrateSearchTree(treeData.value)
    treeFullyLoaded.value = true
    treeData.value = [...treeData.value]
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '搜索远程文件失败'
  } finally {
    searchHydrating.value = false
  }
}

async function restoreSelection(targetPath: string | null) {
  if (!targetPath || targetPath === hiddenRootKey.value) {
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
      expandedKeys.value = normalizeExpandedState([...expandedKeys.value, currentPath])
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

async function loadRoot(selectionPath: string | null = props.selectedPath || null) {
  if (!props.instanceId) {
    treeData.value = []
    errorMessage.value = ''
    loadedKeys.value = new Set()
    hiddenRootKey.value = null
    treeFullyLoaded.value = false
    loading.value = false
    return
  }

  if (props.bridgeConnected === false) {
    loading.value = false
    errorMessage.value = ''
    treeData.value = []
    loadedKeys.value = new Set()
    hiddenRootKey.value = null
    treeFullyLoaded.value = false
    renamingKey.value = null
    creatingEntryMode.value = null
    creatingEntryIn.value = null
    return
  }

  loading.value = true
  treeFullyLoaded.value = false
  errorMessage.value = ''
  try {
    const entries = await desktopApi.cloud.listFiles(props.instanceId)
    loadedKeys.value = new Set([''])
    treeData.value = await buildVisibleTree(entries)
    expandedKeys.value = normalizeExpandedState(deriveInitialExpandedKeys(entries, expandedKeys.value))
    const keysToLoad = [...expandedKeys.value].sort(
      (left, right) => left.split('/').length - right.split('/').length,
    )
    for (const key of keysToLoad) {
      const node = findNode(treeData.value, key)
      if (node) {
        await loadChildren(node)
      }
    }
    await restoreSelection(selectionPath)
    await ensureSearchTreeReady()
  } catch (error) {
    treeData.value = []
    hiddenRootKey.value = null
    errorMessage.value = error instanceof Error ? error.message : '加载远程文件树失败'
  } finally {
    loading.value = false
  }
}

async function refreshDirectory(
  _dirPath = '',
  selectionPath: string | null = getActiveSelectionPath(),
) {
  loadedKeys.value = new Set()
  await loadRoot(selectionPath)
}

function focusTree() {
  treeShellRef.value?.focus()
}

function onExpand(keys: Array<string | number>) {
  if (normalizedSearchQuery.value) return
  expandedKeys.value = normalizeExpandedState(keys.map(String))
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
  await selectNode(node)
}

function closeContextMenu() {
  contextMenuVisible.value = false
  contextMenuNode.value = null
  contextMenuLabel.value = '/'
}

function showContextMenu(clientX: number, clientY: number, node: FileTreeNode | null) {
  contextMenuNode.value = node
  contextMenuLabel.value = resolveTargetDirectory(node) || '/'
  contextMenuX.value = Math.min(clientX, window.innerWidth - 220)
  contextMenuY.value = Math.min(clientY, window.innerHeight - 260)
  contextMenuVisible.value = true
}

function openBlankContextMenu(event: MouseEvent) {
  if (props.bridgeConnected === false) return
  const targetElement = event.target as HTMLElement | null
  if (targetElement?.closest('input, textarea, button')) return
  if (targetElement?.closest('.n-tree-node')) return
  event.preventDefault()
  event.stopPropagation()
  showContextMenu(event.clientX, event.clientY, null)
}

async function openNodeContextMenu(event: MouseEvent, node: FileTreeNode) {
  if (props.bridgeConnected === false) return
  event.preventDefault()
  event.stopPropagation()
  await selectNode(node)
  showContextMenu(event.clientX, event.clientY, node)
}

function startCreateFile(node: FileTreeNode | null = getCurrentNode()) {
  closeContextMenu()
  renamingKey.value = null
  creatingEntryMode.value = 'file'
  creatingEntryIn.value = resolveTargetDirectory(node)
  newEntryName.value = ''
}

function startCreateDir(node: FileTreeNode | null = getCurrentNode()) {
  closeContextMenu()
  renamingKey.value = null
  creatingEntryMode.value = 'directory'
  creatingEntryIn.value = resolveTargetDirectory(node)
  newEntryName.value = ''
}

function cancelCreateEntry() {
  creatingEntryMode.value = null
  creatingEntryIn.value = null
  newEntryName.value = ''
}

function startRename(node: FileTreeNode) {
  closeContextMenu()
  creatingEntryMode.value = null
  creatingEntryIn.value = null
  renamingKey.value = node.key
  renameValue.value = String(node.label || '')
}

function startRenameSelected() {
  const node = getCurrentNode()
  if (!node) return
  startRename(node)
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
    renamingKey.value = null
    renameValue.value = ''
    await refreshDirectory(parentPath, newPath)
    emit('changed')
    message.success('远程文件已重命名')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '重命名失败')
  }
}

async function handleDelete(node: FileTreeNode) {
  closeContextMenu()
  const parentPath = getParentPath(node.relativePath)
  const nextSelectionPath = selectedKeys.value[0] === node.key ? null : getActiveSelectionPath()
  try {
    await desktopApi.cloud.deleteFile(props.instanceId, node.relativePath)
    await refreshDirectory(parentPath, nextSelectionPath)
    emit('changed')
    message.success('远程文件已删除')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '删除失败')
  }
}

function deleteSelected() {
  const node = getCurrentNode()
  if (!node) return
  void handleDelete(node)
}

async function commitCreateEntry() {
  const nextMode = creatingEntryMode.value
  const name = newEntryName.value.trim()
  if (!name) {
    creatingEntryMode.value = null
    creatingEntryIn.value = null
    return
  }
  const targetDir = creatingEntryIn.value || ''
  const fullPath = targetDir ? `${targetDir}/${name}` : name
  try {
    if (nextMode === 'directory') {
      await desktopApi.cloud.mkdir(props.instanceId, fullPath)
    } else {
      await desktopApi.cloud.writeFile(props.instanceId, fullPath, '')
    }
    creatingEntryMode.value = null
    creatingEntryIn.value = null
    newEntryName.value = ''
    await refreshDirectory(targetDir)
    if (targetDir && !expandedKeys.value.includes(targetDir)) {
      expandedKeys.value = normalizeExpandedState([...expandedKeys.value, targetDir])
    }
    await restoreSelection(fullPath)
    emit('changed')
    message.success(nextMode === 'directory' ? '已创建远程目录' : '已创建远程文件')
  } catch (error) {
    message.error(
      error instanceof Error
        ? error.message
        : nextMode === 'directory'
          ? '创建目录失败'
          : '创建文件失败',
    )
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

async function triggerUpload(node: FileTreeNode | null = getCurrentNode()) {
  closeContextMenu()
  const localPaths = await desktopApi.app.selectFiles()
  if (!localPaths.length) return
  const targetDir = resolveTargetDirectory(node)
  const preservedSelectionPath = getActiveSelectionPath()
  uploading.value = true
  try {
    const result = await desktopApi.cloud.uploadFiles(props.instanceId, localPaths, targetDir)
    await refreshDirectory(targetDir, preservedSelectionPath)
    emit('changed')
    message.success(`已上传 ${result.uploaded.length} 个文件`)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '上传失败')
  } finally {
    uploading.value = false
  }
}

async function refreshContextTarget() {
  const targetNode = contextMenuNode.value
  closeContextMenu()
  await refreshDirectory(resolveTargetDirectory(targetNode))
}

async function requestDeleteFromMenu() {
  const node = contextMenuNode.value
  if (!node) return
  const confirmed = window.confirm(`确认删除“${node.label}”？`)
  if (!confirmed) {
    closeContextMenu()
    return
  }
  await handleDelete(node)
}

async function handleContextMenuAction(action: string) {
  switch (action) {
    case 'new-file':
      startCreateFile(contextMenuNode.value)
      return
    case 'new-folder':
      startCreateDir(contextMenuNode.value)
      return
    case 'upload':
      await triggerUpload(contextMenuNode.value)
      return
    case 'refresh':
      await refreshContextTarget()
      return
    case 'rename':
      if (contextMenuNode.value) startRename(contextMenuNode.value)
      return
    case 'download':
      if (contextMenuNode.value && !contextMenuNode.value.isDir) {
        closeContextMenu()
        await downloadFile(contextMenuNode.value)
      }
      return
    case 'delete':
      await requestDeleteFromMenu()
      return
    default:
      closeContextMenu()
  }
}

function handleWindowPointerDown(event: PointerEvent) {
  if (!contextMenuVisible.value) return
  const target = event.target as Node | null
  if (contextMenuRef.value?.contains(target)) return
  closeContextMenu()
}

function handleWindowKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    closeContextMenu()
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

  return h(
    'div',
    {
      class: 'group flex w-full items-center justify-between gap-2',
      onContextmenu: (event: MouseEvent) => {
        void openNodeContextMenu(event, node)
      },
    },
    [
      h(
        NTooltip,
        { trigger: 'hover' },
        {
          trigger: () =>
            h(
              'span',
              {
                class: 'block truncate cursor-text',
                onDblclick: (event: MouseEvent) => {
                  event.preventDefault()
                  event.stopPropagation()
                  startRename(node)
                },
              },
              String(node.label || ''),
            ),
          default: () => node.relativePath || String(node.label || ''),
        },
      ),
      h('span', { class: 'ml-2 flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100' }, [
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
    ],
  )
}

watch(normalizedSearchQuery, () => {
  ensureSearchTreeReady().catch(() => {})
})

watch(
  () => props.instanceId,
  () => {
    const preservedSelection = props.selectedPath ? [String(props.selectedPath)] : []
    treeData.value = []
    expandedKeys.value = []
    selectedKeys.value = preservedSelection
    loadedKeys.value = new Set()
    hiddenRootKey.value = null
    treeFullyLoaded.value = false
    searchQuery.value = ''
    renamingKey.value = null
    creatingEntryMode.value = null
    creatingEntryIn.value = null
    closeContextMenu()
    if (!preservedSelection.length) {
      emit('selected', null)
    }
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
      hiddenRootKey.value = null
      treeFullyLoaded.value = false
      renamingKey.value = null
      creatingEntryMode.value = null
      creatingEntryIn.value = null
      closeContextMenu()
      return
    }

    if (connected === true && previous === false) {
      loadRoot().catch(() => {})
    }
  },
)

onMounted(() => {
  window.addEventListener('pointerdown', handleWindowPointerDown, true)
  window.addEventListener('keydown', handleWindowKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('pointerdown', handleWindowPointerDown, true)
  window.removeEventListener('keydown', handleWindowKeydown)
})

defineExpose({
  refresh: loadRoot,
  focusTree,
  startCreateFile,
  startCreateDir,
  startRenameSelected,
  deleteSelected,
  triggerUpload,
})
</script>

<template>
  <div
    ref="treeShellRef"
    class="desktop-panel-strong flex h-full min-h-0 flex-col overflow-hidden"
    tabindex="0"
    @contextmenu="openBlankContextMenu($event)"
  >
    <div class="desktop-remote-file-tree-header border-b border-[var(--desktop-border)] px-3 py-2.5">
      <div class="flex items-center justify-between gap-2">
        <span class="text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--desktop-soft)]">Remote Files</span>
      </div>
      <NInput
        v-model:value="searchQuery"
        size="small"
        clearable
        class="desktop-remote-file-tree-search mt-2.5"
        placeholder="搜索文件或路径"
      />
      <div v-if="creatingEntryMode !== null" class="mt-2.5 flex items-center gap-2">
        <NInput
          v-model:value="newEntryName"
          size="small"
          :placeholder="creatingEntryMode === 'directory' ? '目录名称' : '文件名称'"
          @keyup.enter="commitCreateEntry"
          @keyup.escape="cancelCreateEntry"
        />
        <NButton size="small" type="primary" @click="commitCreateEntry">
          {{ creatingEntryMode === 'directory' ? '创建目录' : '创建文件' }}
        </NButton>
        <NButton size="small" @click="cancelCreateEntry">
          取消
        </NButton>
      </div>
    </div>
    <div class="desktop-remote-file-tree-body flex-1 overflow-auto px-2 py-2">
      <NSpin :show="loading || (searchHydrating && Boolean(normalizedSearchQuery))">
        <NAlert v-if="props.bridgeConnected === false" type="warning" :show-icon="false" class="mb-3">
          远程实例离线，文件树暂时不可用。请先点击上方“刷新远程”确认状态，必要时重启实例。
        </NAlert>
        <NAlert v-else-if="errorMessage" type="error" :show-icon="false" class="mb-3">
          {{ errorMessage }}
        </NAlert>
        <NEmpty
          v-else-if="displayTreeData.length === 0"
          :description="normalizedSearchQuery ? '没有匹配的远程文件或路径' : '当前远程工作区暂无文件'"
        />
        <NTree
          v-else
          block-line
          selectable
          :data="displayTreeData"
          :expanded-keys="displayExpandedKeys"
          :selected-keys="selectedKeys"
          :render-label="renderLabel"
          @update:expanded-keys="onExpand"
          @update:selected-keys="onSelect"
        />
      </NSpin>
    </div>

    <div
      v-if="contextMenuVisible"
      ref="contextMenuRef"
      class="remote-files-context-menu"
      :style="{ left: `${contextMenuX}px`, top: `${contextMenuY}px` }"
      @contextmenu.prevent
    >
      <div class="remote-files-context-kicker">Remote Files</div>
      <div class="remote-files-context-path">{{ contextMenuLabel }}</div>

      <button type="button" class="remote-files-context-item" @click="handleContextMenuAction('new-file')">
        新建文件
      </button>
      <button type="button" class="remote-files-context-item" @click="handleContextMenuAction('new-folder')">
        新建目录
      </button>
      <button type="button" class="remote-files-context-item" @click="handleContextMenuAction('upload')">
        上传文件
      </button>
      <button type="button" class="remote-files-context-item" @click="handleContextMenuAction('refresh')">
        刷新
      </button>

      <template v-if="contextMenuNode">
        <div class="remote-files-context-divider" />
        <button type="button" class="remote-files-context-item" @click="handleContextMenuAction('rename')">
          重命名
        </button>
        <button
          v-if="!contextMenuNode.isDir"
          type="button"
          class="remote-files-context-item"
          @click="handleContextMenuAction('download')"
        >
          下载
        </button>
        <button
          type="button"
          class="remote-files-context-item remote-files-context-item-danger"
          @click="handleContextMenuAction('delete')"
        >
          删除
        </button>
      </template>
    </div>
  </div>
</template>

<style scoped>
.desktop-remote-file-tree-header {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.42), rgba(255, 255, 255, 0.18));
}

.desktop-remote-file-tree-body {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.16), transparent 18%);
}

.desktop-remote-file-tree-search {
  --n-border-hover: color-mix(in srgb, var(--desktop-brand) 20%, var(--desktop-border));
  --n-border-focus: color-mix(in srgb, var(--desktop-brand) 28%, var(--desktop-border));
  --n-box-shadow-focus: 0 0 0 3px color-mix(in srgb, var(--desktop-brand) 10%, transparent);
}

.remote-files-context-menu {
  position: fixed;
  z-index: 80;
  min-width: 220px;
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel-strong);
  border-radius: 20px;
  padding: 12px;
  box-shadow: var(--desktop-shadow-strong);
  backdrop-filter: blur(14px);
}

.remote-files-context-kicker {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.remote-files-context-path {
  margin-top: 4px;
  margin-bottom: 10px;
  font-size: 12px;
  color: var(--desktop-muted);
  word-break: break-all;
}

.remote-files-context-item {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: flex-start;
  border: 0;
  background: transparent;
  border-radius: 12px;
  padding: 9px 10px;
  color: var(--desktop-text);
  cursor: pointer;
  transition:
    background 0.18s ease,
    color 0.18s ease;
}

.remote-files-context-item:hover {
  background: var(--desktop-highlight);
  color: var(--desktop-brand-strong);
}

.remote-files-context-item-danger:hover {
  background: rgba(244, 63, 94, 0.1);
  color: rgb(190, 24, 93);
}

.remote-files-context-divider {
  margin: 8px 0;
  border-top: 1px solid var(--desktop-border);
}

:deep(.n-tree-node-content) {
  border-radius: 14px;
  min-height: 32px;
  padding-inline: 10px;
}

:deep(.n-tree-node-content:hover) {
  background: var(--desktop-highlight);
}

:deep(.n-tree-node--selected > .n-tree-node-content) {
  background: color-mix(in srgb, var(--desktop-brand-soft) 84%, white 16%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-brand) 12%, transparent);
}
</style>
