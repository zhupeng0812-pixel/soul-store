<script setup lang="ts">
import { computed, h, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NAlert, NButton, NEmpty, NInput, NModal, NSpin, NTooltip, NTree, useMessage, type TreeOption } from 'naive-ui'
import DesktopIcon from './DesktopIcon.vue'
import DesktopSetiFileIcon from './DesktopSetiFileIcon.vue'
import type { DesktopFileAdapter } from '../files/adapters'
import type { DesktopFileEntry } from '../types'
import {
  deriveInitialExpandedKeys,
  filterDefaultWorkspaceEntries,
  filterTreeNodes,
  getHiddenWorkspaceRootKey,
  normalizeExpandedKeys as normalizeFileTreeExpandedKeys,
  resolveTreeMoveDestination,
} from '../utils/file-tree.mjs'

interface FileTreeNode extends TreeOption {
  key: string
  label: string
  relativePath: string
  isDir: boolean
  previewKind: string
  children?: FileTreeNode[]
}

const props = defineProps<{
  adapter: DesktopFileAdapter
  selectedPath?: string | null
  expandedPaths?: string[]
}>()

const emit = defineEmits<{
  (e: 'selected', entry: DesktopFileEntry | null): void
  (e: 'expanded-change', keys: string[]): void
  (e: 'quote-file', entry: DesktopFileEntry): void
}>()

const message = useMessage()
const loading = ref(false)
const errorMessage = ref('')
const treeData = ref<FileTreeNode[]>([])
const expandedKeys = ref<string[]>([])
const selectedKeys = ref<string[]>([])
const loadedKeys = ref(new Set<string>())
const hiddenRootKey = ref<string | null>(null)
const searchQuery = ref('')
const showAllEntries = ref(false)
const renamingKey = ref<string | null>(null)
const renameValue = ref('')
const moveVisible = ref(false)
const movePending = ref(false)
const moveTargetNode = ref<FileTreeNode | null>(null)
const moveTargetDirectory = ref('')
const draggingNodeKey = ref<string | null>(null)
const dragTargetNodeKey = ref<string | null>(null)
const creatingEntryMode = ref<'file' | 'directory' | null>(null)
const creatingEntryIn = ref<string | null>(null)
const newEntryName = ref('')
const contextMenuVisible = ref(false)
const contextMenuX = ref(0)
const contextMenuY = ref(0)
const contextMenuNode = ref<FileTreeNode | null>(null)
const contextMenuLabel = ref('')
const treeShellRef = ref<HTMLElement | null>(null)
const contextMenuRef = ref<HTMLElement | null>(null)

const normalizedSearchQuery = computed(() => searchQuery.value.trim())
const visibleTreeData = computed(() =>
  filterDefaultWorkspaceEntries(treeData.value, {
    showAll: showAllEntries.value,
    hiddenRootKey: hiddenRootKey.value,
  }),
)
const searchResult = computed(() => filterTreeNodes(visibleTreeData.value, normalizedSearchQuery.value))
const displayTreeData = computed(() =>
  normalizedSearchQuery.value ? searchResult.value.nodes : visibleTreeData.value,
)
const displayExpandedKeys = computed(() =>
  normalizedSearchQuery.value ? searchResult.value.expandedKeys : expandedKeys.value,
)
const createEntryTitle = computed(() =>
  creatingEntryMode.value === 'directory' ? '新建目录' : '新建文件',
)
const moveDialogTitle = computed(() =>
  moveTargetNode.value?.isDir ? '移动目录' : '移动文件',
)
const moveTargetName = computed(() => String(moveTargetNode.value?.label || ''))
const createEntryActionLabel = computed(() =>
  creatingEntryMode.value === 'directory' ? '创建目录' : '创建文件',
)
const createEntryPlaceholder = computed(() =>
  creatingEntryMode.value === 'directory' ? '输入目录名称' : '输入文件名称',
)
const createEntryTargetLabel = computed(() => creatingEntryIn.value || '工作区根目录')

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

function normalizeExpandedState(keys: string[]) {
  return normalizeFileTreeExpandedKeys(keys, hiddenRootKey.value)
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

function getFirstChildFileNode(node: FileTreeNode): FileTreeNode | null {
  if (!node.children?.length) {
    return null
  }
  return node.children.find((child) => !child.isDir) || null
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
    const firstFileNode = getFirstChildFileNode(node)
    if (firstFileNode) {
      emit('selected', buildEntryFromNode(firstFileNode))
      return
    }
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

function buildEntryFromNode(node: FileTreeNode): DesktopFileEntry {
  return {
    key: node.key,
    name: String(node.label),
    relativePath: node.relativePath,
    isDir: node.isDir,
    size: 0,
    updatedAt: '',
    previewKind: node.previewKind,
  }
}

async function loadChildren(node: FileTreeNode) {
  if (!node.isDir || loadedKeys.value.has(node.relativePath)) return
  const entries = await props.adapter.list(node.relativePath)
  node.children = entriesToNodes(entries)
  loadedKeys.value.add(node.relativePath)
  treeData.value = [...treeData.value]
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

async function restoreSelection(targetPath: string | null) {
  const emitSelection = true
  await syncSelection(targetPath, emitSelection)
}

async function syncSelection(targetPath: string | null, emitSelection = false) {
  if (!targetPath || targetPath === hiddenRootKey.value) {
    selectedKeys.value = []
    if (emitSelection) {
      emit('selected', null)
    }
    return
  }
  const parts = targetPath.split('/').filter(Boolean)
  let currentPath = ''
  for (let index = 0; index < parts.length - 1; index += 1) {
    const segment = parts[index]
    if (!segment) continue
    currentPath = currentPath ? `${currentPath}/${segment}` : segment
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
  if (!emitSelection) {
    return
  }
  if (node) {
    emit('selected', {
      key: node.key,
      name: String(node.label),
      relativePath: node.relativePath,
      isDir: node.isDir,
      size: 0,
      updatedAt: '',
      previewKind: node.previewKind,
    })
    return
  }
  emit('selected', null)
}

async function loadRoot() {
  loading.value = true
  errorMessage.value = ''
  try {
    const entries = await props.adapter.list()
    loadedKeys.value = new Set([''])
    treeData.value = await buildVisibleTree(entries)
    expandedKeys.value = normalizeExpandedState(deriveInitialExpandedKeys(entries, props.expandedPaths || []))
    if (expandedKeys.value.length) {
      emit('expanded-change', expandedKeys.value)
      for (const key of expandedKeys.value) {
        const node = findNode(treeData.value, key)
        if (node) {
          await loadChildren(node)
        }
      }
    }
    await restoreSelection(props.selectedPath || null)
  } catch (error) {
    hiddenRootKey.value = null
    errorMessage.value = error instanceof Error ? error.message : '加载文件树失败'
  } finally {
    loading.value = false
  }
}

async function refreshDirectory(
  _dirPath = '',
  selectionPath: string | null = getActiveSelectionPath(),
) {
  loadedKeys.value = new Set()
  void selectionPath
  await loadRoot()
}

function focusTree() {
  treeShellRef.value?.focus()
}

function onExpand(keys: Array<string | number>) {
  if (normalizedSearchQuery.value) return
  expandedKeys.value = normalizeExpandedState(keys.map(String))
  emit('expanded-change', expandedKeys.value)
  for (const key of expandedKeys.value) {
    const node = findNode(treeData.value, key)
    if (node) {
      loadChildren(node)
    }
  }
}

function resolveNodeProps({ option }: { option: TreeOption }) {
  const node = option as FileTreeNode
  return {
    class: {
      'desktop-file-tree-node--dragging': draggingNodeKey.value === node.key,
      'desktop-file-tree-node--drop-target': dragTargetNodeKey.value === node.key,
    },
    draggable:
      !loading.value
      && !normalizedSearchQuery.value
      && !renamingKey.value
      && !creatingEntryMode.value
      && !moveVisible.value,
    onContextmenu: (event: MouseEvent) => {
      void openNodeContextMenu(event, node)
    },
    onDragstart: (event: DragEvent) => {
      handleNodeDragStart(event, node)
    },
    onDragover: (event: DragEvent) => {
      handleNodeDragOver(event, node)
    },
    onDragleave: (event: DragEvent) => {
      handleNodeDragLeave(event, node)
    },
    onDrop: (event: DragEvent) => {
      void handleNodeDrop(event, node)
    },
    onDragend: () => {
      resetDragState()
    },
  }
}

function closeContextMenu() {
  contextMenuVisible.value = false
  contextMenuNode.value = null
  contextMenuLabel.value = ''
}

function showContextMenu(clientX: number, clientY: number, node: FileTreeNode | null) {
  contextMenuNode.value = node
  const targetDirectory = resolveTargetDirectory(node)
  contextMenuLabel.value = node ? targetDirectory || '工作区根目录' : ''
  contextMenuX.value = Math.min(clientX, window.innerWidth - 220)
  contextMenuY.value = Math.min(clientY, window.innerHeight - 260)
  contextMenuVisible.value = true
}

function openBlankContextMenu(event: MouseEvent) {
  const targetElement = event.target as HTMLElement | null
  if (targetElement?.closest('input, textarea, button')) return
  if (targetElement?.closest('.n-tree-node')) return
  event.preventDefault()
  event.stopPropagation()
  showContextMenu(event.clientX, event.clientY, null)
}

async function openNodeContextMenu(event: MouseEvent, node: FileTreeNode) {
  event.preventDefault()
  event.stopPropagation()
  await selectNode(node)
  showContextMenu(event.clientX, event.clientY, node)
}

function renderLabel({ option }: { option: TreeOption }) {
  const node = option as FileTreeNode

  if (renamingKey.value === node.key) {
    return h('div', { class: 'flex w-full items-center gap-1' }, [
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
      class: 'desktop-file-tree-node-label flex w-full items-center gap-2',
    },
    [
      h(DesktopSetiFileIcon, {
        name: String(node.label || ''),
        path: node.relativePath,
        previewKind: node.previewKind,
        isDir: node.isDir,
        size: 16,
        class: 'shrink-0',
      }),
      h(
        'span',
        {
          class: 'block flex-1 truncate cursor-default select-none',
          title: String(node.label || ''),
          onDblclick: (event: MouseEvent) => {
            event.preventDefault()
            event.stopPropagation()
            startRename(node)
          },
        },
        String(node.label || ''),
      ),
    ],
  )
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

function startCreateFile(node: FileTreeNode | null = getCurrentNode()) {
  closeContextMenu()
  renamingKey.value = null
  resetMoveDialogState()
  creatingEntryMode.value = 'file'
  creatingEntryIn.value = resolveTargetDirectory(node)
  newEntryName.value = ''
}

function startCreateDir(node: FileTreeNode | null = getCurrentNode()) {
  closeContextMenu()
  renamingKey.value = null
  resetMoveDialogState()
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
  resetMoveDialogState()
  creatingEntryMode.value = null
  creatingEntryIn.value = null
  renamingKey.value = node.key
  renameValue.value = String(node.label || '')
}

function openMoveModal(node: FileTreeNode) {
  closeContextMenu()
  renamingKey.value = null
  creatingEntryMode.value = null
  creatingEntryIn.value = null
  moveTargetNode.value = node
  moveVisible.value = true
  moveTargetDirectory.value = resolveTargetDirectory(node)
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
  const parentPath = getParentPath(node.relativePath)
  const newPath = parentPath ? `${parentPath}/${nextName}` : nextName
  try {
    await props.adapter.rename(node.relativePath, newPath)
    renamingKey.value = null
    renameValue.value = ''
    await refreshDirectory(parentPath, newPath)
    message.success('文件已重命名')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '重命名失败')
  }
}

function resetMoveDialogState() {
  moveVisible.value = false
  movePending.value = false
  moveTargetNode.value = null
  moveTargetDirectory.value = ''
}

function resetDragState() {
  draggingNodeKey.value = null
  dragTargetNodeKey.value = null
}

function getDraggingNode() {
  return draggingNodeKey.value ? findNode(treeData.value, draggingNodeKey.value) : null
}

function resolveMoveRequest(node: FileTreeNode, targetDirectory: string) {
  return resolveTreeMoveDestination(node.relativePath, node.isDir, targetDirectory)
}

async function moveNodeToDirectory(node: FileTreeNode, targetDirectory: string) {
  const move = resolveMoveRequest(node, targetDirectory)
  if (!move.ok) {
    message.warning(move.message || '移动失败')
    return false
  }
  if (!move.changed) {
    return false
  }
  await props.adapter.rename(node.relativePath, move.nextPath)
  await refreshDirectory('', move.nextPath)
  message.success(node.isDir ? '目录已移动' : '文件已移动')
  return true
}

async function commitMove() {
  const node = moveTargetNode.value
  if (!node) return
  const move = resolveMoveRequest(node, moveTargetDirectory.value)
  if (!move.ok) {
    message.warning(move.message || '移动失败')
    return
  }
  if (!move.changed) {
    resetMoveDialogState()
    return
  }
  movePending.value = true
  try {
    await moveNodeToDirectory(node, move.targetDirectory)
    resetMoveDialogState()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '移动失败')
  } finally {
    movePending.value = false
  }
}

function handleNodeDragStart(event: DragEvent, node: FileTreeNode) {
  if (normalizedSearchQuery.value || loading.value || movePending.value) {
    event.preventDefault()
    return
  }
  draggingNodeKey.value = node.key
  dragTargetNodeKey.value = null
  event.dataTransfer?.setData('text/plain', node.relativePath)
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.dropEffect = 'move'
  }
}

function handleNodeDragOver(event: DragEvent, node: FileTreeNode) {
  const draggingNode = getDraggingNode()
  if (!draggingNode || !node.isDir || draggingNode.key === node.key) return
  const move = resolveMoveRequest(draggingNode, node.relativePath)
  if (!move.ok || !move.changed) return
  event.preventDefault()
  event.stopPropagation()
  dragTargetNodeKey.value = node.key
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'move'
  }
}

function handleNodeDragLeave(event: DragEvent, node: FileTreeNode) {
  if (dragTargetNodeKey.value !== node.key) return
  const nextTarget = event.relatedTarget as Node | null
  const currentTarget = event.currentTarget as HTMLElement | null
  if (nextTarget && currentTarget?.contains(nextTarget)) return
  dragTargetNodeKey.value = null
}

async function handleNodeDrop(event: DragEvent, node: FileTreeNode) {
  const draggingNode = getDraggingNode()
  resetDragState()
  if (!draggingNode || !node.isDir || draggingNode.key === node.key) return
  const move = resolveMoveRequest(draggingNode, node.relativePath)
  if (!move.ok || !move.changed) return
  event.preventDefault()
  event.stopPropagation()
  try {
    await moveNodeToDirectory(draggingNode, move.targetDirectory)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '移动失败')
  }
}

function handleTreeBodyDragOver(event: DragEvent) {
  const target = event.target as HTMLElement | null
  if (target?.closest('.n-tree-node')) return
  const draggingNode = getDraggingNode()
  if (!draggingNode) return
  const move = resolveMoveRequest(draggingNode, '')
  if (!move.ok || !move.changed) return
  event.preventDefault()
  dragTargetNodeKey.value = null
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'move'
  }
}

async function handleTreeBodyDrop(event: DragEvent) {
  const target = event.target as HTMLElement | null
  if (target?.closest('.n-tree-node')) return
  const draggingNode = getDraggingNode()
  resetDragState()
  if (!draggingNode) return
  const move = resolveMoveRequest(draggingNode, '')
  if (!move.ok || !move.changed) return
  event.preventDefault()
  try {
    await moveNodeToDirectory(draggingNode, move.targetDirectory)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '移动失败')
  }
}

async function handleDelete(node: FileTreeNode) {
  closeContextMenu()
  const parentPath = getParentPath(node.relativePath)
  const nextSelectionPath = selectedKeys.value[0] === node.key ? null : getActiveSelectionPath()
  try {
    await props.adapter.delete(node.relativePath)
    await refreshDirectory(parentPath, nextSelectionPath)
    message.success('文件已删除')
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
  if (!nextMode) return
  const name = newEntryName.value.trim()
  if (!name) {
    message.warning(nextMode === 'directory' ? '请输入目录名称' : '请输入文件名称')
    return
  }
  const targetDir = creatingEntryIn.value || ''
  const fullPath = targetDir ? `${targetDir}/${name}` : name
  try {
    if (nextMode === 'directory') {
      await props.adapter.mkdir(fullPath)
    } else {
      await props.adapter.write(fullPath, '')
    }
    creatingEntryMode.value = null
    creatingEntryIn.value = null
    newEntryName.value = ''
    if (targetDir && !expandedKeys.value.includes(targetDir)) {
      expandedKeys.value = normalizeExpandedState([...expandedKeys.value, targetDir])
      emit('expanded-change', expandedKeys.value)
    }
    await refreshDirectory(targetDir, fullPath)
    message.success(nextMode === 'directory' ? '已创建目录' : '已创建文件')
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

function quoteContextFile() {
  const node = contextMenuNode.value
  if (!node) return
  closeContextMenu()
  emit('quote-file', buildEntryFromNode(node))
}

async function handleContextMenuAction(action: string) {
  switch (action) {
    case 'new-file':
      startCreateFile(contextMenuNode.value)
      return
    case 'new-folder':
      startCreateDir(contextMenuNode.value)
      return
    case 'refresh':
      await refreshContextTarget()
      return
    case 'rename':
      if (contextMenuNode.value) startRename(contextMenuNode.value)
      return
    case 'move':
      if (contextMenuNode.value) openMoveModal(contextMenuNode.value)
      return
    case 'quote':
      quoteContextFile()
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

watch(
  () => props.adapter.id,
  () => {
    const preservedSelection = props.selectedPath ? [String(props.selectedPath)] : []
    treeData.value = []
    expandedKeys.value = []
    selectedKeys.value = preservedSelection
    loadedKeys.value = new Set()
    hiddenRootKey.value = null
    searchQuery.value = ''
    showAllEntries.value = false
    renamingKey.value = null
    resetMoveDialogState()
    resetDragState()
    creatingEntryMode.value = null
    creatingEntryIn.value = null
    closeContextMenu()
    if (!preservedSelection.length) {
      emit('selected', null)
    }
    loadRoot().catch(() => {})
  },
)

watch(
  () => props.selectedPath,
  (targetPath) => {
    restoreSelection(targetPath || null).catch(() => {})
  },
)

onMounted(() => {
  window.addEventListener('pointerdown', handleWindowPointerDown, true)
  window.addEventListener('keydown', handleWindowKeydown)
  loadRoot().catch(() => {})
})

onBeforeUnmount(() => {
  window.removeEventListener('pointerdown', handleWindowPointerDown, true)
  window.removeEventListener('keydown', handleWindowKeydown)
})

defineExpose({
  refresh: loadRoot,
  focusTree,
  syncSelection,
  startCreateFile,
  startCreateDir,
  startRenameSelected,
  deleteSelected,
})
</script>

<template>
  <div
    ref="treeShellRef"
    class="desktop-panel-strong flex h-full min-h-0 flex-col overflow-hidden"
    tabindex="0"
    @contextmenu="openBlankContextMenu($event)"
    @drop="handleTreeBodyDrop"
    @dragover="handleTreeBodyDragOver"
  >
    <div class="desktop-file-tree-header border-b border-[var(--desktop-border)] px-2.5 py-2">
      <div class="flex items-center justify-between gap-2">
        <div class="text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--desktop-soft)]">Files</div>
      </div>
      <div class="mt-1.5 flex items-center gap-2">
        <NInput
          v-model:value="searchQuery"
          size="small"
          clearable
          class="desktop-file-tree-search flex-1"
          placeholder="搜索文件或路径"
        />
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="tiny"
              quaternary
              circle
              class="desktop-workspace-toolbar-button"
              :class="{ 'desktop-workspace-toolbar-button-active': showAllEntries }"
              @click="showAllEntries = !showAllEntries"
            >
              <DesktopIcon name="eye" :size="14" />
            </NButton>
          </template>
          {{ showAllEntries ? '恢复默认隐藏项' : '显示更多文件' }}
        </NTooltip>
      </div>
    </div>
    <div class="desktop-file-tree-body flex-1 overflow-auto px-1.5 py-1.5">
      <NSpin :show="loading">
        <NAlert v-if="errorMessage" type="error" :show-icon="false">{{ errorMessage }}</NAlert>
        <NEmpty
          v-else-if="displayTreeData.length === 0"
          :description="normalizedSearchQuery ? '没有匹配的文件或路径' : '当前工作区暂无文件'"
        />
        <NTree
          v-else
          block-line
          selectable
          :data="displayTreeData"
          :node-props="resolveNodeProps"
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
      class="file-tree-context-menu"
      :style="{ left: `${contextMenuX}px`, top: `${contextMenuY}px` }"
      @contextmenu.prevent
    >
      <div class="file-tree-context-kicker">Files</div>
      <div v-if="contextMenuLabel" class="file-tree-context-path">{{ contextMenuLabel }}</div>

      <button type="button" class="file-tree-context-item" @click="handleContextMenuAction('new-file')">
        新建文件
      </button>
      <button type="button" class="file-tree-context-item" @click="handleContextMenuAction('new-folder')">
        新建目录
      </button>
      <button type="button" class="file-tree-context-item" @click="handleContextMenuAction('refresh')">
        刷新
      </button>

      <template v-if="contextMenuNode">
        <div class="file-tree-context-divider" />
        <button type="button" class="file-tree-context-item" @click="handleContextMenuAction('quote')">
          {{ contextMenuNode.isDir ? '引用文件夹到对话' : '引用到对话' }}
        </button>
        <button type="button" class="file-tree-context-item" @click="handleContextMenuAction('rename')">
          重命名
        </button>
        <button type="button" class="file-tree-context-item" @click="handleContextMenuAction('move')">
          移动到…
        </button>
        <button
          type="button"
          class="file-tree-context-item file-tree-context-item-danger"
          @click="handleContextMenuAction('delete')"
        >
          删除
        </button>
      </template>
    </div>

    <NModal
      v-model:show="moveVisible"
      preset="card"
      :style="{ width: '420px', maxWidth: 'calc(100vw - 32px)' }"
      :title="moveDialogTitle"
      @update:show="(show) => { if (!show) resetMoveDialogState() }"
    >
      <div class="desktop-panel-muted px-3 py-2.5 text-[12px] text-[var(--desktop-muted)]">
        当前项：{{ moveTargetName || '未选择文件' }}
      </div>
      <div class="mt-3 flex flex-col gap-2">
        <div class="text-[12px] text-[var(--desktop-muted)]">目标目录留空表示移动到工作区根目录。</div>
        <NInput
          v-model:value="moveTargetDirectory"
          size="large"
          autofocus
          placeholder="输入目标目录，例如 docs/archive"
          @keyup.enter="commitMove"
          @keyup.escape="resetMoveDialogState"
        />
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="resetMoveDialogState">取消</NButton>
          <NButton type="primary" strong :disabled="movePending" @click="commitMove">
            {{ movePending ? '移动中' : '移动' }}
          </NButton>
        </div>
      </template>
    </NModal>

    <NModal
      :show="creatingEntryMode !== null"
      preset="card"
      :style="{ width: '420px', maxWidth: 'calc(100vw - 32px)' }"
      :title="createEntryTitle"
      @update:show="(show) => { if (!show) cancelCreateEntry() }"
    >
      <div class="desktop-panel-muted px-3 py-2.5 text-[12px] text-[var(--desktop-muted)]">
        创建位置：{{ createEntryTargetLabel }}
      </div>
      <div class="mt-3">
        <NInput
          v-model:value="newEntryName"
          size="large"
          autofocus
          :placeholder="createEntryPlaceholder"
          @keyup.enter="commitCreateEntry"
          @keyup.escape="cancelCreateEntry"
        />
      </div>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="cancelCreateEntry">取消</NButton>
          <NButton type="primary" strong @click="commitCreateEntry">
            {{ createEntryActionLabel }}
          </NButton>
        </div>
      </template>
    </NModal>
  </div>
</template>

<style scoped>
.desktop-file-tree-header {
  background: var(--desktop-panel);
}

.desktop-file-tree-body {
  background: color-mix(in srgb, var(--desktop-panel) 92%, transparent);
}

.desktop-file-tree-search {
  --n-border-hover: color-mix(in srgb, var(--desktop-brand) 20%, var(--desktop-border));
  --n-border-focus: color-mix(in srgb, var(--desktop-brand) 28%, var(--desktop-border));
  --n-box-shadow-focus: 0 0 0 3px color-mix(in srgb, var(--desktop-brand) 10%, transparent);
}

.file-tree-context-menu {
  position: fixed;
  z-index: 80;
  min-width: 220px;
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel-strong);
  border-radius: 12px;
  padding: 8px;
  box-shadow: var(--desktop-shadow-strong);
}

.file-tree-context-kicker {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.file-tree-context-path {
  margin-top: 4px;
  margin-bottom: 8px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--desktop-text);
  word-break: break-all;
}

.file-tree-context-divider {
  margin: 8px 0;
  border-top: 1px solid var(--desktop-border);
}

.file-tree-context-item {
  width: 100%;
  border: none;
  background: transparent;
  color: var(--desktop-text);
  border-radius: 10px;
  padding: 8px 10px;
  text-align: left;
  font-size: 13px;
  cursor: pointer;
}

.file-tree-context-item:hover {
  background: var(--desktop-highlight);
}

.file-tree-context-item-danger {
  color: var(--desktop-danger, #cf223a);
}

:deep(.n-tree-node.desktop-file-tree-node--dragging > .n-tree-node-content) {
  opacity: 0.56;
}

:deep(.n-tree-node.desktop-file-tree-node--drop-target > .n-tree-node-content) {
  background: color-mix(in srgb, var(--desktop-brand-soft) 76%, white 24%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-brand) 24%, transparent);
}

:deep(.n-tree-node-content) {
  border-radius: 10px;
  min-height: 26px;
  padding-inline: 8px;
  font-size: 12px;
}

:deep(.n-tree-node-content:hover) {
  background: var(--desktop-highlight);
}

:deep(.n-tree-node--selected > .n-tree-node-content) {
  background: color-mix(in srgb, var(--desktop-brand-soft) 84%, white 16%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-brand) 12%, transparent);
}
</style>
