<script setup lang="ts">
import { computed, h, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
  NEmpty,
  NInput,
  NModal,
  NSpin,
  NTree,
  NTooltip,
  useMessage,
  type TreeOption,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopIcon from './DesktopIcon.vue'
import DesktopInlineUploadBar from './DesktopInlineUploadBar.vue'
import DesktopSetiFileIcon from './DesktopSetiFileIcon.vue'
import type { DesktopFileEntry } from '../types'
import { isDesktopUploadAbortError, useDesktopInlineUploadBar } from '../composables/useDesktopInlineUploadBar'
import {
  deriveInitialExpandedKeys,
  filterDefaultWorkspaceEntries,
  filterTreeNodes,
  getHiddenWorkspaceRootKey,
  normalizeExpandedKeys as normalizeFileTreeExpandedKeys,
  resolveTreeMoveDestination,
} from '../utils/file-tree.mjs'
import { resolveViewportContextMenuPosition } from '../utils/context-menu-position.mjs'
import { buildRemoteDirectoryCatalogFingerprint } from '../utils/remote-directory-cache.mjs'

interface FileTreeNode extends TreeOption {
  key: string
  label: string
  relativePath: string
  isDir: boolean
  previewKind: string
  size: number
  children?: FileTreeNode[]
}

interface RemoteFileMoveRequest {
  sourcePath: string
  sourceIsDir: boolean
  targetDirectory: string
  trigger: 'drag' | 'menu'
}

interface RemoteFileMoveResult {
  ok: boolean
  nextPath?: string
  message?: string
}

const props = defineProps<{
  workspaceId: string
  instanceId: string
  selectedPath?: string | null
  bridgeConnected?: boolean
}>()

const emit = defineEmits<{
  (e: 'selected', entry: DesktopFileEntry | null): void
  (e: 'changed'): void
  (e: 'quote-file', entry: DesktopFileEntry): void
  (e: 'request-move', request: RemoteFileMoveRequest, respond: (result: RemoteFileMoveResult) => void): void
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
const renameVisible = ref(false)
const renamePending = ref(false)
const renameTargetNode = ref<FileTreeNode | null>(null)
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
const uploadBar = useDesktopInlineUploadBar()
const uploading = computed(() => uploadBar.state.value.active)
const contextMenuVisible = ref(false)
const contextMenuX = ref(0)
const contextMenuY = ref(0)
const contextMenuAnchorX = ref(0)
const contextMenuAnchorY = ref(0)
const contextMenuNode = ref<FileTreeNode | null>(null)
const contextMenuLabel = ref('')
const treeShellRef = ref<HTMLElement | null>(null)
const treeBodyRef = ref<HTMLElement | null>(null)
const contextMenuRef = ref<HTMLElement | null>(null)
const ROOT_DROP_TARGET_KEY = '__workspace_root__'
const DRAG_SCROLL_EDGE_PX = 36
const DRAG_SCROLL_STEP_PX = 14

let dragScrollTimer: ReturnType<typeof window.setInterval> | null = null
let dragScrollDirection = 0
let transparentDragImageEl: HTMLDivElement | null = null
let rootLoadSequence = 0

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
const renameDialogTitle = computed(() =>
  renameTargetNode.value?.isDir ? '重命名目录' : '重命名文件',
)
const renamePlaceholder = computed(() =>
  renameTargetNode.value?.isDir ? '输入目录名称' : '输入文件名称',
)
const moveDialogTitle = computed(() =>
  moveTargetNode.value?.isDir ? '移动目录' : '移动文件',
)
const movePlaceholder = computed(() => '输入目标目录，例如 docs/archive')
const moveTargetName = computed(() => String(moveTargetNode.value?.label || ''))
const createEntryActionLabel = computed(() =>
  creatingEntryMode.value === 'directory' ? '创建目录' : '创建文件',
)
const createEntryPlaceholder = computed(() =>
  creatingEntryMode.value === 'directory' ? '输入目录名称' : '输入文件名称',
)
const createEntryTargetLabel = computed(() => creatingEntryIn.value || '工作区根目录')

function getContextMenuActionShortcut(action: string) {
  switch (action) {
    case 'new-file':
      return 'Ctrl+Alt+N'
    case 'new-folder':
      return 'Ctrl+Alt+Shift+N'
    case 'rename':
      return 'F2'
    case 'delete':
      return 'Delete'
    default:
      return ''
  }
}

function isContextMenuActionDisabled(action: string) {
  switch (action) {
    case 'new-file':
    case 'new-folder':
    case 'upload':
    case 'refresh':
      return props.bridgeConnected === false || loading.value || uploading.value
    case 'quote':
      return !contextMenuNode.value
    case 'rename':
      return !contextMenuNode.value
    case 'move':
      return !contextMenuNode.value
    case 'download':
      return !contextMenuNode.value || contextMenuNode.value.isDir
    case 'delete':
      return !contextMenuNode.value
    default:
      return false
  }
}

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

function buildNodeChildrenFingerprint(children: FileTreeNode[] | undefined) {
  return buildRemoteDirectoryCatalogFingerprint(
    (children || []).map((item) => ({
      relativePath: item.relativePath,
      isDir: item.isDir,
      size: item.size,
      previewKind: item.previewKind,
    })),
  )
}

function applyChildEntries(node: FileTreeNode, entries: DesktopFileEntry[]) {
  node.children = entriesToNodes(entries)
  loadedKeys.value.add(node.relativePath)
  treeData.value = [...treeData.value]
}

async function hydrateDirectoryChildrenFromLocalCache(node: FileTreeNode) {
  if (!props.workspaceId || !props.instanceId || !node.isDir) {
    return false
  }
  const cached = await desktopApi.cache
    .getRemoteDirectoryCatalog(props.workspaceId, props.instanceId, node.relativePath)
    .catch(() => null)
  if (!cached) {
    return false
  }
  applyChildEntries(node, cached.items || [])
  return true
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

async function buildVisibleTreeFromLocalCache(entries: DesktopFileEntry[]) {
  const nodes = entriesToNodes(entries)
  const workspaceRootKey = getHiddenWorkspaceRootKey(entries)
  const rootNode = nodes[0]
  if (!workspaceRootKey || !rootNode?.isDir) {
    hiddenRootKey.value = null
    return nodes
  }

  hiddenRootKey.value = workspaceRootKey
  const hydrated = await hydrateDirectoryChildrenFromLocalCache(rootNode)
  if (!hydrated) {
    rootNode.children = []
  }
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

function getFirstChildFileNode(node: FileTreeNode): FileTreeNode | null {
  if (!node.children?.length) {
    return null
  }
  return node.children.find((child) => !child.isDir) || null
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
    size: node.size,
    updatedAt: '',
    previewKind: node.previewKind,
  })
}

async function loadChildren(node: FileTreeNode, options: { revalidate?: boolean } = {}) {
  if (props.bridgeConnected === false) return
  if (!node.isDir) return
  const alreadyLoaded = loadedKeys.value.has(node.relativePath)
  let currentFingerprint = buildNodeChildrenFingerprint(node.children as FileTreeNode[] | undefined)
  let hydratedFromLocal = false
  if (!alreadyLoaded) {
    hydratedFromLocal = await hydrateDirectoryChildrenFromLocalCache(node)
    currentFingerprint = buildNodeChildrenFingerprint(node.children as FileTreeNode[] | undefined)
  } else if (!options.revalidate) {
    return
  }

  try {
    const entries = await desktopApi.cloud.listFiles(props.instanceId, node.relativePath)
    const nextFingerprint = buildRemoteDirectoryCatalogFingerprint(entries)
    if (nextFingerprint !== currentFingerprint) {
      applyChildEntries(node, entries)
    } else {
      loadedKeys.value.add(node.relativePath)
    }
  } catch (error) {
    if (!hydratedFromLocal && !alreadyLoaded) {
      throw error
    }
  }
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
  if (!emitSelection) {
    return
  }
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
  const loadId = rootLoadSequence + 1
  rootLoadSequence = loadId
  if (!props.instanceId) {
    treeData.value = []
    errorMessage.value = ''
    loadedKeys.value = new Set()
    hiddenRootKey.value = null
    loading.value = false
    return
  }

  if (props.bridgeConnected === false) {
    loading.value = false
    errorMessage.value = ''
    treeData.value = []
    loadedKeys.value = new Set()
    hiddenRootKey.value = null
    resetRenameDialogState()
    creatingEntryMode.value = null
    creatingEntryIn.value = null
    return
  }

  let loadingShown = false
  let hydratedFromLocal = false
  let currentRootFingerprint = ''
  try {
    const cached = await desktopApi.cache
      .getRemoteDirectoryCatalog(props.workspaceId, props.instanceId, '')
      .catch(() => null)
    if (loadId !== rootLoadSequence) {
      return
    }
    if (cached) {
      currentRootFingerprint = cached.fingerprint || buildRemoteDirectoryCatalogFingerprint(cached.items || [])
      loadedKeys.value = new Set([''])
      treeData.value = await buildVisibleTreeFromLocalCache(cached.items || [])
      expandedKeys.value = normalizeExpandedState(
        deriveInitialExpandedKeys(cached.items || [], expandedKeys.value),
      )
      const keysToHydrate = [...expandedKeys.value].sort(
        (left, right) => left.split('/').length - right.split('/').length,
      )
      for (const key of keysToHydrate) {
        const node = findNode(treeData.value, key)
        if (node) {
          await loadChildren(node)
        }
      }
      await restoreSelection(selectionPath)
      hydratedFromLocal = true
    }

    if (!hydratedFromLocal) {
      loading.value = true
      loadingShown = true
      errorMessage.value = ''
    } else {
      loading.value = false
    }

    const entries = await desktopApi.cloud.listFiles(props.instanceId)
    if (loadId !== rootLoadSequence) {
      return
    }
    const nextFingerprint = buildRemoteDirectoryCatalogFingerprint(entries)
    if (!hydratedFromLocal || nextFingerprint !== currentRootFingerprint) {
      loadedKeys.value = new Set([''])
      treeData.value = await buildVisibleTree(entries)
      expandedKeys.value = normalizeExpandedState(deriveInitialExpandedKeys(entries, expandedKeys.value))
    }
    const keysToLoad = [...expandedKeys.value].sort(
      (left, right) => left.split('/').length - right.split('/').length,
    )
    for (const key of keysToLoad) {
      const node = findNode(treeData.value, key)
      if (node) {
        await loadChildren(node, { revalidate: hydratedFromLocal })
      }
    }
    await restoreSelection(selectionPath)
  } catch (error) {
    if (loadId !== rootLoadSequence) {
      return
    }
    if (!hydratedFromLocal) {
      treeData.value = []
      hiddenRootKey.value = null
      errorMessage.value = error instanceof Error ? error.message : '加载远程文件树失败'
    }
  } finally {
    if (loadId === rootLoadSequence && (loadingShown || !hydratedFromLocal)) {
      loading.value = false
    }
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

function resolveNodeProps({ option }: { option: TreeOption }) {
  const node = option as FileTreeNode
  return {
    class: {
      'desktop-remote-file-tree-node--dragging': draggingNodeKey.value === node.key,
      'desktop-remote-file-tree-node--drop-target': dragTargetNodeKey.value === node.key,
    },
    'data-tree-node-key': node.key,
    'data-tree-node-path': node.relativePath,
    'data-tree-node-dir': node.isDir ? 'true' : 'false',
    onContextmenu: (event: MouseEvent) => {
      void openNodeContextMenu(event, node)
    },
  }
}

function buildEntryFromNode(node: FileTreeNode): DesktopFileEntry {
  return {
    key: node.key,
    name: String(node.label),
    relativePath: node.relativePath,
    isDir: node.isDir,
    size: node.size,
    updatedAt: '',
    previewKind: node.previewKind,
  }
}

function closeContextMenu() {
  contextMenuVisible.value = false
  contextMenuNode.value = null
  contextMenuLabel.value = ''
}

async function positionContextMenu(anchorX: number, anchorY: number) {
  await nextTick()
  if (!contextMenuVisible.value) return
  const menuRect = contextMenuRef.value?.getBoundingClientRect()
  if (!menuRect) return
  const position = resolveViewportContextMenuPosition({
    anchorX,
    anchorY,
    menuWidth: menuRect.width,
    menuHeight: menuRect.height,
    viewportWidth: window.innerWidth,
    viewportHeight: window.innerHeight,
  })
  contextMenuX.value = position.left
  contextMenuY.value = position.top
}

async function showContextMenu(clientX: number, clientY: number, node: FileTreeNode | null) {
  contextMenuNode.value = node
  const targetDirectory = resolveTargetDirectory(node)
  contextMenuLabel.value = node ? targetDirectory || '工作区根目录' : ''
  contextMenuAnchorX.value = clientX
  contextMenuAnchorY.value = clientY
  contextMenuX.value = clientX
  contextMenuY.value = clientY
  contextMenuVisible.value = true
  await positionContextMenu(clientX, clientY)
}

function openBlankContextMenu(event: MouseEvent) {
  if (props.bridgeConnected === false) return
  const targetElement = event.target as HTMLElement | null
  if (targetElement?.closest('input, textarea, button')) return
  if (targetElement?.closest('.n-tree-node')) return
  event.preventDefault()
  event.stopPropagation()
  void showContextMenu(event.clientX, event.clientY, null)
}

async function openNodeContextMenu(event: MouseEvent, node: FileTreeNode) {
  if (props.bridgeConnected === false) return
  event.preventDefault()
  event.stopPropagation()
  await selectNode(node)
  await showContextMenu(event.clientX, event.clientY, node)
}

function startCreateFile(node: FileTreeNode | null = getCurrentNode()) {
  closeContextMenu()
  resetRenameDialogState()
  creatingEntryMode.value = 'file'
  creatingEntryIn.value = resolveTargetDirectory(node)
  newEntryName.value = ''
}

function startCreateDir(node: FileTreeNode | null = getCurrentNode()) {
  closeContextMenu()
  resetRenameDialogState()
  creatingEntryMode.value = 'directory'
  creatingEntryIn.value = resolveTargetDirectory(node)
  newEntryName.value = ''
}

function cancelCreateEntry() {
  creatingEntryMode.value = null
  creatingEntryIn.value = null
  newEntryName.value = ''
}

function openRenameModal(node: FileTreeNode) {
  closeContextMenu()
  resetMoveDialogState()
  creatingEntryMode.value = null
  creatingEntryIn.value = null
  renameTargetNode.value = node
  renameVisible.value = true
  renameValue.value = String(node.label || '')
}

function openMoveModal(node: FileTreeNode) {
  closeContextMenu()
  resetRenameDialogState()
  creatingEntryMode.value = null
  creatingEntryIn.value = null
  moveTargetNode.value = node
  moveVisible.value = true
  moveTargetDirectory.value = resolveTargetDirectory(node)
}

function startRenameSelected() {
  const node = getCurrentNode()
  if (!node) return
  openRenameModal(node)
}

function resetRenameDialogState() {
  renameVisible.value = false
  renamePending.value = false
  renameTargetNode.value = null
  renameValue.value = ''
}

function resetMoveDialogState() {
  moveVisible.value = false
  movePending.value = false
  moveTargetNode.value = null
  moveTargetDirectory.value = ''
}

function resetDragState() {
  stopDragAutoScroll()
  draggingNodeKey.value = null
  dragTargetNodeKey.value = null
}

function getDraggingNode() {
  return draggingNodeKey.value ? findNode(treeData.value, draggingNodeKey.value) : null
}

function stopDragAutoScroll() {
  if (dragScrollTimer) {
    window.clearInterval(dragScrollTimer)
    dragScrollTimer = null
  }
  dragScrollDirection = 0
}

function getTransparentDragImage() {
  if (typeof document === 'undefined') return null
  if (transparentDragImageEl) return transparentDragImageEl
  const element = document.createElement('div')
  element.setAttribute('aria-hidden', 'true')
  element.style.position = 'fixed'
  element.style.top = '-9999px'
  element.style.left = '-9999px'
  element.style.width = '1px'
  element.style.height = '1px'
  element.style.opacity = '0'
  element.style.pointerEvents = 'none'
  element.style.background = 'transparent'
  element.style.border = '0'
  document.body.appendChild(element)
  transparentDragImageEl = element
  return transparentDragImageEl
}

function updateDragAutoScroll(clientY: number) {
  const body = treeBodyRef.value
  if (!body || !draggingNodeKey.value) {
    stopDragAutoScroll()
    return
  }
  const rect = body.getBoundingClientRect()
  let nextDirection = 0
  if (clientY <= rect.top + DRAG_SCROLL_EDGE_PX) {
    nextDirection = -1
  } else if (clientY >= rect.bottom - DRAG_SCROLL_EDGE_PX) {
    nextDirection = 1
  }

  if (nextDirection === 0) {
    stopDragAutoScroll()
    return
  }
  if (dragScrollTimer && dragScrollDirection === nextDirection) {
    return
  }
  stopDragAutoScroll()
  dragScrollDirection = nextDirection
  dragScrollTimer = window.setInterval(() => {
    const activeBody = treeBodyRef.value
    if (!activeBody || !draggingNodeKey.value) {
      stopDragAutoScroll()
      return
    }
    activeBody.scrollTop += dragScrollDirection * DRAG_SCROLL_STEP_PX
  }, 16)
}

function resolveMoveRequest(node: FileTreeNode, targetDirectory: string) {
  return resolveTreeMoveDestination(node.relativePath, node.isDir, targetDirectory)
}

async function requestNodeMove(node: FileTreeNode, targetDirectory: string, trigger: 'drag' | 'menu') {
  const move = resolveMoveRequest(node, targetDirectory)
  if (!move.ok) {
    message.warning(move.message || '移动失败')
    return { ok: false, message: move.message || '移动失败' }
  }
  if (!move.changed) {
    return { ok: false, nextPath: move.nextPath }
  }
  return await new Promise<RemoteFileMoveResult>((resolve) => {
    emit(
      'request-move',
      {
        sourcePath: node.relativePath,
        sourceIsDir: node.isDir,
        targetDirectory: move.targetDirectory,
        trigger,
      },
      (result) => {
        resolve(result)
      },
    )
  })
}

async function commitRename() {
  const node = renameTargetNode.value
  if (!node) return
  const nextName = renameValue.value.trim()
  if (!nextName || nextName === node.label) {
    resetRenameDialogState()
    return
  }
  const parentPath = node.relativePath.includes('/')
    ? node.relativePath.slice(0, node.relativePath.lastIndexOf('/'))
    : ''
  const newPath = parentPath ? `${parentPath}/${nextName}` : nextName
  renamePending.value = true
  try {
    await desktopApi.cloud.renameFile(props.instanceId, node.relativePath, newPath)
    await refreshDirectory(parentPath, newPath)
    emit('changed')
    message.success('远程文件已重命名')
    resetRenameDialogState()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '重命名失败')
  } finally {
    renamePending.value = false
  }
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
    const result = await requestNodeMove(node, move.targetDirectory, 'menu')
    if (result.ok) {
      resetMoveDialogState()
      return
    }
    if (result.message) {
      message.error(result.message)
    }
  } finally {
    movePending.value = false
  }
}

function canStartDrag() {
  return !(
    props.bridgeConnected === false
    || normalizedSearchQuery.value
    || loading.value
    || uploading.value
    || movePending.value
    || renameVisible.value
    || moveVisible.value
    || Boolean(creatingEntryMode.value)
  )
}

function resolveDropDirectoryFromNode(
  node: FileTreeNode | null,
  dropPosition: 'before' | 'inside' | 'after' = 'inside',
) {
  if (!node) return ''
  if (node.isDir) {
    return node.relativePath
  }
  return getParentPath(node.relativePath)
}

function resolveDirectoryDropNodeFromTarget(target: EventTarget | null) {
  if (!(target instanceof HTMLElement)) return null
  let wrapper = target.closest('.n-tree-node-wrapper')
  while (wrapper instanceof HTMLElement) {
    const treeNodeElement = wrapper.querySelector(':scope > .n-tree-node[data-tree-node-key]') as HTMLElement | null
    const relativePath = treeNodeElement?.dataset.treeNodePath || ''
    const isDir = treeNodeElement?.dataset.treeNodeDir === 'true'
    if (relativePath && isDir) {
      return findNode(treeData.value, relativePath)
    }
    wrapper = wrapper.parentElement?.closest('.n-tree-node-wrapper') || null
  }
  return null
}

function allowTreeDrop({
  node,
  dropPosition,
}: {
  node: TreeOption
  dropPosition: 'before' | 'inside' | 'after'
  phase: 'drag' | 'drop'
}) {
  const targetNode = node as FileTreeNode
  const draggingNode = getDraggingNode()
  const targetDirectory = resolveDropDirectoryFromNode(targetNode, dropPosition)
  if (!draggingNode || draggingNode.key === targetNode.key) return false
  const move = resolveMoveRequest(draggingNode, targetDirectory)
  return move.ok && move.changed
}

function handleTreeDragStart({ event, node }: { event: DragEvent; node: TreeOption }) {
  if (!canStartDrag()) {
    event.preventDefault()
    return
  }
  const sourceNode = node as FileTreeNode
  draggingNodeKey.value = sourceNode.key
  dragTargetNodeKey.value = null
  if (event.dataTransfer) {
    event.dataTransfer.setData('text/plain', sourceNode.relativePath)
    const dragImage = getTransparentDragImage()
    if (dragImage) {
      event.dataTransfer.setDragImage(dragImage, 0, 0)
    }
    event.dataTransfer.effectAllowed = 'move'
    event.dataTransfer.dropEffect = 'move'
  }
}

function handleTreeDragOver({ event, node }: { event: DragEvent; node: TreeOption }) {
  const targetNode = node as FileTreeNode
  const draggingNode = getDraggingNode()
  const targetDirectory = resolveDropDirectoryFromNode(targetNode)
  if (!draggingNode || draggingNode.key === targetNode.key) {
    if (dragTargetNodeKey.value !== ROOT_DROP_TARGET_KEY) {
      dragTargetNodeKey.value = null
    }
    stopDragAutoScroll()
    return
  }
  const move = resolveMoveRequest(draggingNode, targetDirectory)
  if (!move.ok || !move.changed) {
    if (dragTargetNodeKey.value !== ROOT_DROP_TARGET_KEY) {
      dragTargetNodeKey.value = null
    }
    stopDragAutoScroll()
    return
  }
  dragTargetNodeKey.value = targetDirectory || ROOT_DROP_TARGET_KEY
  updateDragAutoScroll(event.clientY)
}

function handleTreeDragLeave({ event, node }: { event: DragEvent; node: TreeOption }) {
  const targetNode = node as FileTreeNode
  const targetDirectory = resolveDropDirectoryFromNode(targetNode)
  const targetKey = targetDirectory || ROOT_DROP_TARGET_KEY
  if (dragTargetNodeKey.value !== targetKey) return
  const nextTarget = event.relatedTarget as Node | null
  const currentTarget = event.currentTarget as HTMLElement | null
  if (nextTarget && currentTarget?.contains(nextTarget)) return
  dragTargetNodeKey.value = null
}

async function handleTreeDrop({
  event,
  node,
  dropPosition,
}: {
  event: DragEvent
  node: TreeOption
  dragNode: TreeOption
  dropPosition: 'before' | 'inside' | 'after'
}) {
  const targetNode = node as FileTreeNode
  const draggingNode = getDraggingNode()
  resetDragState()
  const targetDirectory = resolveDropDirectoryFromNode(targetNode, dropPosition)
  if (!draggingNode || draggingNode.key === targetNode.key) return
  const move = resolveMoveRequest(draggingNode, targetDirectory)
  if (!move.ok || !move.changed) return
  const result = await requestNodeMove(draggingNode, move.targetDirectory, 'drag')
  if (!result.ok && result.message) {
    message.error(result.message)
  }
}

function handleTreeBodyDragOver(event: DragEvent) {
  const draggingNode = getDraggingNode()
  if (!draggingNode) return
  const directoryNode = resolveDirectoryDropNodeFromTarget(event.target)
  const targetDirectory = directoryNode?.relativePath || ''
  const move = resolveMoveRequest(draggingNode, targetDirectory)
  if (!move.ok || !move.changed) return
  event.preventDefault()
  dragTargetNodeKey.value = directoryNode?.key || ROOT_DROP_TARGET_KEY
  updateDragAutoScroll(event.clientY)
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'move'
  }
}

function handleTreeBodyDragLeave(event: DragEvent) {
  const currentTarget = event.currentTarget as HTMLElement | null
  const nextTarget = event.relatedTarget as Node | null
  if (nextTarget && currentTarget?.contains(nextTarget)) return
  if (dragTargetNodeKey.value === ROOT_DROP_TARGET_KEY) {
    dragTargetNodeKey.value = null
  }
  stopDragAutoScroll()
}

async function handleTreeBodyDrop(event: DragEvent) {
  const draggingNode = getDraggingNode()
  resetDragState()
  if (!draggingNode) return
  const directoryNode = resolveDirectoryDropNodeFromTarget(event.target)
  const targetDirectory = directoryNode?.relativePath || ''
  const move = resolveMoveRequest(draggingNode, targetDirectory)
  if (!move.ok || !move.changed) return
  event.preventDefault()
  const result = await requestNodeMove(draggingNode, move.targetDirectory, 'drag')
  if (!result.ok && result.message) {
    message.error(result.message)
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
  try {
    const result = await uploadBar.runUpload(() =>
      desktopApi.cloud.startUploadFiles(props.instanceId, localPaths, targetDir),
    )
    await refreshDirectory(targetDir, preservedSelectionPath)
    emit('changed')
    message.success(`已上传 ${result.uploaded.length} 个文件`)
  } catch (error) {
    if (isDesktopUploadAbortError(error)) return
    message.error(error instanceof Error ? error.message : '上传失败')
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
  if (isContextMenuActionDisabled(action)) return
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
      if (contextMenuNode.value) openRenameModal(contextMenuNode.value)
      return
    case 'move':
      if (contextMenuNode.value) openMoveModal(contextMenuNode.value)
      return
    case 'download':
      if (contextMenuNode.value && !contextMenuNode.value.isDir) {
        closeContextMenu()
        await downloadFile(contextMenuNode.value)
      }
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

function handleWindowPointerUp() {
  if (draggingNodeKey.value) return
  resetDragState()
}

function handleWindowKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    closeContextMenu()
  }
}

function handleWindowResize() {
  if (!contextMenuVisible.value) return
  void positionContextMenu(contextMenuAnchorX.value, contextMenuAnchorY.value)
}

function renderLabel({ option }: { option: TreeOption }) {
  const node = option as FileTreeNode

  return h(
    'div',
    {
      class: 'desktop-remote-file-tree-node-label flex w-full items-center gap-2',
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
            openRenameModal(node)
          },
        },
        String(node.label || ''),
      ),
    ],
  )
}

watch(
  () => props.instanceId,
  () => {
    const preservedSelection = props.selectedPath ? [String(props.selectedPath)] : []
    expandedKeys.value = []
    selectedKeys.value = preservedSelection
    loadedKeys.value = new Set()
    hiddenRootKey.value = null
    searchQuery.value = ''
    showAllEntries.value = false
    resetRenameDialogState()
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
      resetRenameDialogState()
      resetMoveDialogState()
      resetDragState()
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
  window.addEventListener('pointerup', handleWindowPointerUp, true)
  window.addEventListener('keydown', handleWindowKeydown)
  window.addEventListener('resize', handleWindowResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('pointerdown', handleWindowPointerDown, true)
  window.removeEventListener('pointerup', handleWindowPointerUp, true)
  window.removeEventListener('keydown', handleWindowKeydown)
  window.removeEventListener('resize', handleWindowResize)
  transparentDragImageEl?.remove()
  transparentDragImageEl = null
})

defineExpose({
  refresh: loadRoot,
  focusTree,
  syncSelection,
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
    class="desktop-panel-strong desktop-remote-file-tree-shell flex h-full min-h-0 flex-col overflow-hidden"
    :class="{ 'desktop-remote-file-tree-shell--root-drop-target': dragTargetNodeKey === ROOT_DROP_TARGET_KEY }"
    tabindex="0"
    @contextmenu="openBlankContextMenu($event)"
    @drop="handleTreeBodyDrop"
    @dragover="handleTreeBodyDragOver"
  >
    <div class="desktop-remote-file-tree-header border-b border-[var(--desktop-border)] px-2.5 py-2">

      <div class="mt-1.5 flex items-center gap-2">
        <NInput
          v-model:value="searchQuery"
          size="small"
          clearable
          class="desktop-remote-file-tree-search flex-1"
          placeholder="搜索文件或路径"
        />
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="tiny"
              quaternary
              circle
              class="desktop-workspace-toolbar-button"
              :disabled="props.bridgeConnected === false"
              :loading="loading"
              aria-label="刷新文件树"
              @click="void loadRoot()"
            >
              <DesktopIcon name="refresh" :size="14" />
            </NButton>
          </template>
          刷新文件树
        </NTooltip>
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
    <div v-if="uploadBar.state.value.visible" class="flex justify-end px-2.5 pb-2 pt-2">
      <DesktopInlineUploadBar
        :visible="uploadBar.state.value.visible"
        :progress="uploadBar.state.value.progress"
        :finalizing="uploadBar.state.value.finalizing"
        @cancel="void uploadBar.cancel()"
      />
    </div>
    <div
      ref="treeBodyRef"
      class="desktop-remote-file-tree-body flex-1 overflow-auto px-1.5 py-1.5"
      @dragleave="handleTreeBodyDragLeave"
    >
      <NSpin :show="loading">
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
          :draggable="canStartDrag()"
          :allow-drop="allowTreeDrop"
          :data="displayTreeData"
          :node-props="resolveNodeProps"
          :expanded-keys="displayExpandedKeys"
          :selected-keys="selectedKeys"
          :render-label="renderLabel"
          @dragstart="handleTreeDragStart"
          @dragover="handleTreeDragOver"
          @dragleave="handleTreeDragLeave"
          @dragend="resetDragState"
          @drop="handleTreeDrop"
          @update:expanded-keys="onExpand"
          @update:selected-keys="onSelect"
        />
      </NSpin>
    </div>

    <Teleport to="body">
      <div
        v-if="contextMenuVisible"
        ref="contextMenuRef"
        class="remote-files-context-menu"
        :style="{ left: `${contextMenuX}px`, top: `${contextMenuY}px` }"
        @contextmenu.prevent
      >
        <div class="remote-files-context-kicker">Remote Files</div>
        <div v-if="contextMenuLabel" class="remote-files-context-path">{{ contextMenuLabel }}</div>

        <button
          type="button"
          class="remote-files-context-item"
          :disabled="isContextMenuActionDisabled('new-file')"
          @click="handleContextMenuAction('new-file')"
        >
          <span class="remote-files-context-item__label">新建文件</span>
          <span v-if="getContextMenuActionShortcut('new-file')" class="remote-files-context-item__shortcut">
            {{ getContextMenuActionShortcut('new-file') }}
          </span>
        </button>
        <button
          type="button"
          class="remote-files-context-item"
          :disabled="isContextMenuActionDisabled('new-folder')"
          @click="handleContextMenuAction('new-folder')"
        >
          <span class="remote-files-context-item__label">新建目录</span>
          <span v-if="getContextMenuActionShortcut('new-folder')" class="remote-files-context-item__shortcut">
            {{ getContextMenuActionShortcut('new-folder') }}
          </span>
        </button>
        <button
          type="button"
          class="remote-files-context-item"
          :disabled="isContextMenuActionDisabled('upload')"
          @click="handleContextMenuAction('upload')"
        >
          <span class="remote-files-context-item__label">上传文件</span>
        </button>
        <button
          type="button"
          class="remote-files-context-item"
          :disabled="isContextMenuActionDisabled('refresh')"
          @click="handleContextMenuAction('refresh')"
        >
          <span class="remote-files-context-item__label">刷新</span>
        </button>

        <template v-if="contextMenuNode">
          <div class="remote-files-context-divider" />
          <button
            type="button"
            class="remote-files-context-item"
            :disabled="isContextMenuActionDisabled('quote')"
            @click="handleContextMenuAction('quote')"
          >
            <span class="remote-files-context-item__label">
              {{ contextMenuNode.isDir ? '引用文件夹到对话' : '引用到对话' }}
            </span>
          </button>
          <button
            type="button"
            class="remote-files-context-item"
            :disabled="isContextMenuActionDisabled('rename')"
            @click="handleContextMenuAction('rename')"
          >
            <span class="remote-files-context-item__label">重命名</span>
            <span v-if="getContextMenuActionShortcut('rename')" class="remote-files-context-item__shortcut">
              {{ getContextMenuActionShortcut('rename') }}
            </span>
          </button>
          <button
            type="button"
            class="remote-files-context-item"
            :disabled="isContextMenuActionDisabled('move')"
            @click="handleContextMenuAction('move')"
          >
            <span class="remote-files-context-item__label">移动到…</span>
          </button>
          <button
            v-if="!contextMenuNode.isDir"
            type="button"
            class="remote-files-context-item"
            :disabled="isContextMenuActionDisabled('download')"
            @click="handleContextMenuAction('download')"
          >
            <span class="remote-files-context-item__label">下载</span>
          </button>
          <button
            type="button"
            class="remote-files-context-item remote-files-context-item-danger"
            :disabled="isContextMenuActionDisabled('delete')"
            @click="handleContextMenuAction('delete')"
          >
            <span class="remote-files-context-item__label">删除</span>
            <span v-if="getContextMenuActionShortcut('delete')" class="remote-files-context-item__shortcut">
              {{ getContextMenuActionShortcut('delete') }}
            </span>
          </button>
        </template>
      </div>
    </Teleport>

    <NModal
      v-model:show="renameVisible"
      preset="card"
      :title="renameDialogTitle"
      class="max-w-md"
      :mask-closable="false"
      @update:show="(show) => { if (!show) resetRenameDialogState() }"
    >
      <NInput
        v-model:value="renameValue"
        size="large"
        autofocus
        :placeholder="renamePlaceholder"
        @keydown.enter.prevent="commitRename"
        @keydown.escape.prevent="resetRenameDialogState"
      />
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="resetRenameDialogState">取消</NButton>
          <NButton type="primary" strong :disabled="renamePending" @click="commitRename">
            {{ renamePending ? '保存中' : '保存' }}
          </NButton>
        </div>
      </template>
    </NModal>

    <NModal
      v-model:show="moveVisible"
      preset="card"
      :title="moveDialogTitle"
      class="max-w-md"
      :mask-closable="false"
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
          :placeholder="movePlaceholder"
          @keydown.enter.prevent="commitMove"
          @keydown.escape.prevent="resetMoveDialogState"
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
.desktop-remote-file-tree-header {
  background: var(--desktop-panel);
}

.desktop-remote-file-tree-body {
  position: relative;
  background: color-mix(in srgb, var(--desktop-panel) 92%, transparent);
}

.desktop-remote-file-tree-shell--root-drop-target .desktop-remote-file-tree-body {
  background: color-mix(in srgb, var(--desktop-brand-soft) 16%, var(--desktop-panel) 84%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-brand) 16%, transparent);
}

.desktop-remote-file-tree-search {
  --n-border-hover: color-mix(in srgb, var(--desktop-brand) 20%, var(--desktop-border));
  --n-border-focus: color-mix(in srgb, var(--desktop-brand) 28%, var(--desktop-border));
  --n-box-shadow-focus: 0 0 0 3px color-mix(in srgb, var(--desktop-brand) 10%, transparent);
}

.remote-files-context-menu {
  position: fixed;
  z-index: 400;
  min-width: 220px;
  max-width: min(360px, calc(100vw - 24px));
  max-height: calc(100vh - 24px);
  overflow-y: auto;
  box-sizing: border-box;
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel-strong);
  border-radius: 12px;
  padding: 8px;
  box-shadow: var(--desktop-shadow-strong);
  scrollbar-gutter: stable;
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
  margin-bottom: 8px;
  font-size: 12px;
  color: var(--desktop-muted);
  white-space: normal;
  overflow-wrap: anywhere;
}

.remote-files-context-item {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border: 0;
  background: transparent;
  border-radius: 10px;
  padding: 8px 10px;
  text-align: left;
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

.remote-files-context-item:disabled {
  opacity: 0.46;
  cursor: not-allowed;
}

.remote-files-context-item__label {
  min-width: 0;
  flex: 1 1 auto;
  text-align: left;
}

.remote-files-context-item__shortcut {
  flex: 0 0 auto;
  font-size: 11px;
  color: var(--desktop-soft);
  letter-spacing: 0.02em;
}

.remote-files-context-item-danger:hover {
  background: rgba(244, 63, 94, 0.1);
  color: rgb(190, 24, 93);
}

.remote-files-context-divider {
  margin: 8px 0;
  border-top: 1px solid var(--desktop-border);
}

:deep(.n-tree-node.desktop-remote-file-tree-node--dragging > .n-tree-node-content) {
  opacity: 0.56;
}

:deep(.n-tree-node.desktop-remote-file-tree-node--drop-target > .n-tree-node-content) {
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
