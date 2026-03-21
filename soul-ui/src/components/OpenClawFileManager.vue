<script setup lang="ts">
import { ref, h, computed, onMounted, onUnmounted, watch, nextTick, defineAsyncComponent } from 'vue'
import {
  NButton, NInput, NTree, NSpin, NTag, NAlert, NEmpty,
  NPopconfirm, NTooltip, NProgress, NPopover,
  useMessage, type TreeOption,
} from 'naive-ui'
import CodeMirrorEditor from './CodeMirrorEditor.vue'
import FileTreeToggleIcon from './FileTreeToggleIcon.vue'
import {
  listOpenClawFiles,
  getOpenClawFile,
  getOpenClawFileBlob,
  putOpenClawFile,
  createOpenClawDir,
  renameOpenClawFile,
  deleteOpenClawFile,
  uploadOpenClawFile,
  OPENCLAW_LIST_ROOT_PATH,
} from '../api/openclaw'

interface FileEntry {
  name: string
  path: string
  is_dir: boolean
  size?: number
}

/** 树节点：path 为请求 API 用的相对路径（无前导斜杠） */
interface FileTreeOption extends TreeOption {
  path: string
  isDir: boolean
  size?: number
  children?: FileTreeOption[]
}

const props = withDefaults(defineProps<{
  instanceId: string
  showToolbar?: boolean
  initialFileTreeCollapsed?: boolean
}>(), {
  initialFileTreeCollapsed: true,
})
const showToolbar = computed(() => props.showToolbar !== false)
const message = useMessage()
const BlockSuiteMarkdownEditor = defineAsyncComponent({
  loader: () => import('./BlockSuiteMarkdownEditor.vue'),
  suspensible: false,
})
const ROOT_DIRECTORY_KEY = '__root__'
const ROOT_DIRECTORY_LABEL = '根目录'

const agentOnline = ref<boolean | null>(null)
const agentError = ref('')
const treeData = ref<FileTreeOption[]>([])
const loadingFiles = ref(false)
const expandedKeys = ref<string[]>([])
const selectedKeys = ref<string[]>([ROOT_DIRECTORY_KEY])
const fileTreeCollapsed = ref(props.initialFileTreeCollapsed)
const fileTreeWidth = ref(220)
const lastExpandedFileTreeWidth = ref(220)
const resizingFileTree = ref(false)
const fileTreeResizeStartX = ref(0)
const fileTreeResizeStartWidth = ref(220)
const quickFileTreeVisible = ref(false)

/** 当前选中的节点（文件或文件夹） */
const selectedNode = ref<FileTreeOption>({
  key: ROOT_DIRECTORY_KEY,
  label: ROOT_DIRECTORY_LABEL,
  path: '',
  isDir: true,
  isLeaf: false,
  children: [],
})
const fileContent = ref('')
const fileContentOriginal = ref('')
const loadingContent = ref(false)
const saving = ref(false)
const editingContent = ref(false)
const hasUnsavedChanges = ref(false)

// ── 文件预览增强 ────────────────────────────────────────────
type FileViewType = 'text' | 'image' | 'pdf' | 'binary'
const fileViewType = ref<FileViewType>('text')
const fileBlobUrl = ref<string | null>(null)
const downloadProgress = ref(0)
/** 大文本文件：尺寸超过阈值时，需要用户主动点击才加载 */
const largeFileConfirmed = ref(false)

const TEXT_EXTS = new Set([
  'txt', 'md', 'mdx', 'rst', 'log', 'csv',
  'json', 'yaml', 'yml', 'toml', 'xml', 'html', 'htm',
  'css', 'scss', 'less', 'js', 'ts', 'jsx', 'tsx', 'vue',
  'py', 'sh', 'bash', 'zsh', 'fish', 'rb', 'go', 'rs',
  'java', 'kt', 'swift', 'c', 'cpp', 'h', 'hpp', 'cs', 'php',
  'sql', 'env', 'cfg', 'conf', 'ini', 'dockerfile', 'gitignore',
])
const IMAGE_EXTS = new Set(['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp', 'ico'])
const PDF_EXTS = new Set(['pdf'])
const MARKDOWN_EXTS = new Set(['md', 'mdx', 'markdown'])

/** 大文本自动加载上限：2 MB；超过此值需用户确认 */
const TEXT_AUTO_LOAD_LIMIT = 2 * 1024 * 1024
/**
 * 文本展示截断阈值：10 MB
 * CodeMirror 6 自带虚拟滚动，无需再为普通大文件截断。
 * 此阈值仅作极端情况（> 10MB 文本）的最后保障。
 */
const DISPLAY_TRUNCATION_LIMIT = 10 * 1024 * 1024

/** 展示截断状态 */
const fileContentTruncated = ref(false)
/** 完整原始内容（截断时缓存，供"显示全部"使用） */
const fileFullContent = ref('')
/** 是否正在将完整内容渲染到 textarea */
const loadingFullContent = ref(false)

/** 自动换行（对 log / 长行文本有用） */
const wordWrap = ref(false)

// ── CodeMirror Editor ref ──────────────────────────────────
interface TextEditorHandle {
  getContent: () => string | Promise<string>
  setContent: (content: string) => void | Promise<void>
}

const cmEditorRef = ref<TextEditorHandle | null>(null)
const markdownEditorRef = ref<TextEditorHandle | null>(null)
/** 每次文本内容加载完成后递增，触发 CM6 组件 remount */
const contentLoadKey = ref(0)

const isMarkdownFile = computed(() =>
  MARKDOWN_EXTS.has((String(selectedNode.value?.label ?? '').split('.').pop() ?? '').toLowerCase()),
)

const usesBlockSuiteEditor = computed(() =>
  fileViewType.value === 'text' && isMarkdownFile.value && !fileContentTruncated.value,
)

const fileTreeToggleLabel = computed(() =>
  fileTreeCollapsed.value ? '展开文件树' : '收起文件树',
)

const fileTreePaneStyle = computed(() => ({
  width: `${fileTreeWidth.value}px`,
}))

const MIN_FILE_TREE_WIDTH = 180
const MAX_FILE_TREE_WIDTH = 520

function clampFileTreeWidth(width: number) {
  return Math.min(MAX_FILE_TREE_WIDTH, Math.max(MIN_FILE_TREE_WIDTH, Math.round(width)))
}

function toggleFileTree() {
  if (fileTreeCollapsed.value) {
    fileTreeCollapsed.value = false
    fileTreeWidth.value = clampFileTreeWidth(lastExpandedFileTreeWidth.value)
    quickFileTreeVisible.value = false
    return
  }

  lastExpandedFileTreeWidth.value = clampFileTreeWidth(fileTreeWidth.value)
  fileTreeCollapsed.value = true
}

function handleFileTreeResizeMove(event: MouseEvent) {
  if (!resizingFileTree.value) return

  const nextWidth = clampFileTreeWidth(
    fileTreeResizeStartWidth.value + (event.clientX - fileTreeResizeStartX.value),
  )
  fileTreeWidth.value = nextWidth
  lastExpandedFileTreeWidth.value = nextWidth
}

function stopFileTreeResize() {
  if (!resizingFileTree.value) return

  resizingFileTree.value = false
  window.removeEventListener('mousemove', handleFileTreeResizeMove)
  window.removeEventListener('mouseup', stopFileTreeResize)
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
}

function startFileTreeResize(event: MouseEvent) {
  if (fileTreeCollapsed.value) return

  resizingFileTree.value = true
  fileTreeResizeStartX.value = event.clientX
  fileTreeResizeStartWidth.value = fileTreeWidth.value
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
  window.addEventListener('mousemove', handleFileTreeResizeMove)
  window.addEventListener('mouseup', stopFileTreeResize)
  event.preventDefault()
}

function isMarkdownFilename(filename: string): boolean {
  return MARKDOWN_EXTS.has((filename.split('.').pop() ?? '').toLowerCase())
}

function syncEditingModeForFile(filename: string, truncated: boolean) {
  editingContent.value = isMarkdownFilename(filename) && !truncated
}

function resetDirtyState() {
  hasUnsavedChanges.value = false
}

function handleEditorChange(content: string) {
  fileContent.value = content
  hasUnsavedChanges.value = content !== fileContentOriginal.value
}

function handleMarkdownDirty() {
  hasUnsavedChanges.value = true
}

// ── 预览缓存（同一 instanceId 内复用，切换 instance 时清空） ──
const CACHE_MAX_ENTRIES = 30
const previewCache = new Map<string, string>()

function getCached(path: string): string | null {
  return previewCache.get(path) ?? null
}

function setCache(path: string, content: string) {
  if (previewCache.size >= CACHE_MAX_ENTRIES) {
    const firstKey = previewCache.keys().next().value as string
    previewCache.delete(firstKey)
  }
  previewCache.set(path, content)
}

function clearPreviewCache() {
  previewCache.clear()
}

// ── JSON 格式化 Web Worker ─────────────────────────────────
let jsonWorker: Worker | null = null
const formattingJson = ref(false)
/** 仅对 .json 文件显示格式化按钮 */
const isJsonFile = computed(() =>
  (String(selectedNode.value?.label ?? '').split('.').pop()?.toLowerCase()) === 'json'
)

function getJsonWorker(): Worker {
  if (!jsonWorker) {
    jsonWorker = new Worker(
      new URL('../workers/json-format.worker.ts', import.meta.url),
      { type: 'module' },
    )
  }
  return jsonWorker
}

async function formatJson() {
  const content = await Promise.resolve(cmEditorRef.value?.getContent() ?? fileContent.value)
  if (!content) return
  formattingJson.value = true
  try {
    const worker = getJsonWorker()
    await new Promise<void>((resolve, reject) => {
      worker.onmessage = (e: MessageEvent<{ ok: boolean; result?: string; error?: string }>) => {
        if (e.data.ok && e.data.result != null) {
          cmEditorRef.value?.setContent(e.data.result)
          fileContent.value = e.data.result
          resolve()
        } else {
          reject(new Error(e.data.error ?? '格式化失败'))
        }
      }
      worker.onerror = (err) => reject(err)
      worker.postMessage({ content })
    })
    message.success('JSON 已格式化')
  } catch (e: unknown) {
    const err = e as { message?: string }
    message.error(`JSON 格式不正确：${err.message ?? '解析失败'}`)
  } finally {
    formattingJson.value = false
  }
}

async function copySelectedText() {
  const text = fileContentTruncated.value
    ? fileFullContent.value
    : await Promise.resolve(
      usesBlockSuiteEditor.value
        ? (markdownEditorRef.value?.getContent() ?? fileContent.value)
        : (cmEditorRef.value?.getContent() ?? fileContent.value),
    )
  try {
    await window.navigator.clipboard.writeText(text)
    message.success('已复制到剪贴板')
  } catch {
    message.error('复制失败')
  }
}

function detectViewType(filename: string): FileViewType {
  const ext = (filename.split('.').pop() ?? '').toLowerCase()
  if (IMAGE_EXTS.has(ext)) return 'image'
  if (PDF_EXTS.has(ext)) return 'pdf'
  if (TEXT_EXTS.has(ext) || ext === '') return 'text'
  return 'binary'
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function revokeBlobUrl() {
  if (fileBlobUrl.value) {
    URL.revokeObjectURL(fileBlobUrl.value)
    fileBlobUrl.value = null
  }
}

/** 已加载过子节点的 key 集合，避免重复请求 */
const loadedKeys = ref<Set<string>>(new Set())

// Rename state
const renamingKey = ref<string | null>(null)
const renameValue = ref('')

// Create dir state
const creatingDirIn = ref<string | null>(null)  // parent path ('' = root)
const newDirName = ref('')

// Upload
const uploadInputRef = ref<HTMLInputElement | null>(null)
const uploadDirPath = ref('')

function parseEntries(data: unknown, _parentPath: string): FileEntry[] {
  if (!data || typeof data !== 'object') return []
  const d = data as Record<string, unknown>

  if (Array.isArray(d.entries)) {
    const list = d.entries as Array<{ name?: string; path?: string; type?: string; is_dir?: boolean; size?: number }>
    return list
      .filter((e) => e && (e.name != null || e.path != null))
      .map((e) => ({
        name: e.name ?? (typeof e.path === 'string' ? e.path.split('/').filter(Boolean).pop() || e.path : ''),
        path: e.path ?? e.name ?? '',
        is_dir: e.type === 'dir' || e.is_dir === true,
        size: e.size,
      }))
  }
  if (Array.isArray(d.paths)) {
    return (d.paths as unknown[]).map((p: unknown) => {
      if (typeof p === 'string') {
        return { name: p.split('/').filter(Boolean).pop() || p, path: p, is_dir: true }
      }
      const o = p as { path?: string; name?: string }
      const pathStr = typeof o?.path === 'string' ? o.path : (typeof o?.name === 'string' ? o.name : '')
      return {
        name: typeof o?.name === 'string' ? o.name : (pathStr.split('/').filter(Boolean).pop() || pathStr),
        path: pathStr,
        is_dir: true,
      }
    })
  }
  if (Array.isArray(data)) {
    return (data as FileEntry[])
  }
  return []
}

/** 将 API 返回的 path 转为请求子目录用的相对路径（无前导斜杠） */
function toApiPath(path: string): string {
  return path.replace(/^\/+/, '').replace(/\\/g, '/')
}

function entriesToTreeNodes(entries: FileEntry[], parentPath: string): FileTreeOption[] {
  return entries.map((e) => {
    const apiPath = parentPath ? `${parentPath}/${e.name}` : toApiPath(e.path || e.name)
    const key = apiPath || e.name || `node-${Math.random()}`
    return {
      key,
      label: e.name,
      path: apiPath,
      isDir: e.is_dir,
      size: e.size,
      isLeaf: !e.is_dir,
      children: e.is_dir ? [] : undefined,
    } as FileTreeOption
  })
}

async function loadTopLevelEntries(instanceId: string): Promise<FileEntry[]> {
  try {
    const rootData = await listOpenClawFiles(instanceId, OPENCLAW_LIST_ROOT_PATH)
    return parseEntries(rootData, '')
  } catch {
    return parseEntries(await listOpenClawFiles(instanceId), '')
  }
}

function buildRootTreeNode(entries: FileEntry[]): FileTreeOption {
  return {
    key: ROOT_DIRECTORY_KEY,
    label: ROOT_DIRECTORY_LABEL,
    path: '',
    isDir: true,
    isLeaf: false,
    children: entriesToTreeNodes(entries, ''),
  }
}

function getRootSelectionNode(): FileTreeOption {
  return (
    treeData.value[0] ??
    {
      key: ROOT_DIRECTORY_KEY,
      label: ROOT_DIRECTORY_LABEL,
      path: '',
      isDir: true,
      isLeaf: false,
      children: [],
    }
  )
}

const selectedPathLabel = computed(() => selectedNode.value?.path || '/')

const isRootSelected = computed(() => selectedNode.value?.key === ROOT_DIRECTORY_KEY)

function findNode(nodes: FileTreeOption[], key: string): FileTreeOption | null {
  for (const n of nodes) {
    if (n.key === key) return n
    if (n.children?.length) {
      const found = findNode(n.children as FileTreeOption[], key)
      if (found) return found
    }
  }
  return null
}

function removeNodeFromTree(nodes: FileTreeOption[], key: string): boolean {
  for (let i = 0; i < nodes.length; i++) {
    const node = nodes[i]
    if (!node) continue
    if (node.key === key) {
      nodes.splice(i, 1)
      return true
    }
    if (node.children?.length) {
      if (removeNodeFromTree(node.children as FileTreeOption[], key)) return true
    }
  }
  return false
}

async function loadChildrenForNode(node: FileTreeOption) {
  const nodeKey = String(node.key ?? '')
  if (loadedKeys.value.has(nodeKey)) return
  const apiPath = node.path ? toApiPath(node.path) : ''
  const parentPathForChildren = node.path || ''
  try {
    const data = node.path
      ? await listOpenClawFiles(props.instanceId, apiPath)
      : await listOpenClawFiles(props.instanceId, OPENCLAW_LIST_ROOT_PATH)
    const entries = parseEntries(data, parentPathForChildren)
    const children = entriesToTreeNodes(entries, parentPathForChildren)
    node.children = children
    loadedKeys.value = new Set([...loadedKeys.value, nodeKey])
    treeData.value = [...treeData.value]
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } }; message?: string }
    const detail = err.response?.data?.detail ?? err.message ?? '未知错误'
    message.error(`加载目录失败: ${node.label} — ${detail}`)
    node.children = []
    treeData.value = [...treeData.value]
  }
}

async function refreshDirectory(dirPath: string) {
  // Force reload children for a dir node (or root)
  if (!dirPath) {
    // root
    loadedKeys.value = new Set()
    const entries = await loadTopLevelEntries(props.instanceId)
    treeData.value = [buildRootTreeNode(entries)]
    return
  }
  const node = findNode(treeData.value, dirPath)
  if (node) {
    loadedKeys.value.delete(dirPath)
    node.children = []
    treeData.value = [...treeData.value]
    await loadChildrenForNode(node)
  }
}

/** 加载根目录，并在首次加载时展示根目录内容 */
function ensureWorkspaceExpanded(nextExpanded: string[] = []): string[] {
  const root = treeData.value[0]
  const normalizePath = (value: string) => value.replace(/^\/+/, '').replace(/\/+$/, '')
  const workspaceNode = root?.children?.find(
    (node) => {
      const normalizedPath = normalizePath(String(node.path ?? ''))
      const normalizedLabel = String(node.label ?? '').trim().toLowerCase()
      return (
        node.key === 'workspace'
        || normalizedPath === 'workspace'
        || normalizedLabel === 'workspace'
      )
    },
  )
  const keys = new Set<string>([ROOT_DIRECTORY_KEY, ...nextExpanded])
  if (workspaceNode) {
    keys.add(String(workspaceNode.key))
  }
  return [...keys]
}

async function preloadExpandedNodes(expanded: string[]) {
  const keysToLoad = [...new Set(expanded)]
    .filter((key) => key && key !== ROOT_DIRECTORY_KEY)
    .sort((a, b) => a.split('/').length - b.split('/').length)

  for (const key of keysToLoad) {
    const node = findNode(treeData.value, key)
    if (!node || !node.isDir || !node.children) continue
    if (node.children.length > 0 && loadedKeys.value.has(key)) continue
    await loadChildrenForNode(node)
  }
}

async function loadRoots() {
  if (!props.instanceId) return
  loadingFiles.value = true
  agentError.value = ''
  agentOnline.value = null
  loadedKeys.value = new Set()
  renamingKey.value = null
  creatingDirIn.value = null
  try {
    await listOpenClawFiles(props.instanceId)
    const entries = await loadTopLevelEntries(props.instanceId)
    treeData.value = [buildRootTreeNode(entries)]
    expandedKeys.value = ensureWorkspaceExpanded()
    await preloadExpandedNodes(expandedKeys.value)
    agentOnline.value = true
    selectedKeys.value = [ROOT_DIRECTORY_KEY]
    selectedNode.value = getRootSelectionNode()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } }; message?: string }
    const detail = err.response?.data?.detail ?? err.message ?? '连接失败'
    agentError.value = detail
    agentOnline.value = false
    treeData.value = []
    try {
      const rootsEntries = await loadTopLevelEntries(props.instanceId)
      if (rootsEntries.length) {
        treeData.value = [buildRootTreeNode(rootsEntries)]
        expandedKeys.value = ensureWorkspaceExpanded()
        await preloadExpandedNodes(expandedKeys.value)
        agentOnline.value = true
        agentError.value = `根目录列表加载失败: ${detail}，已显示根节点可手动展开`
        selectedKeys.value = [ROOT_DIRECTORY_KEY]
        selectedNode.value = getRootSelectionNode()
      }
    } catch {
      // keep agentError
    }
  } finally {
    loadingFiles.value = false
  }
}

/**
 * 增量刷新：重新拉取所有已展开目录的内容，保留展开状态和已打开文件。
 * 用于刷新按钮，避免重置整个文件树导致打开的文件被关闭。
 */
async function refresh() {
  if (!props.instanceId) return
  loadingFiles.value = true
  agentError.value = ''

  // 记录当前状态
  const prevExpandedKeys = [...expandedKeys.value]
  const prevSelectedKey = selectedKeys.value[0] ?? null
  const shouldForceSelectedFileReload = Boolean(
    prevSelectedKey && selectedNode.value && !selectedNode.value.isDir && largeFileConfirmed.value,
  )

  // 清空目录和预览缓存，确保显式刷新后内容与容器内文件一致。
  loadedKeys.value = new Set()
  clearPreviewCache()

  try {
    const entries = await loadTopLevelEntries(props.instanceId)
    treeData.value = [buildRootTreeNode(entries)]
    agentOnline.value = true

    // 按顺序重新加载所有已展开的目录（浅层优先）
    const sortedKeys = [...prevExpandedKeys].sort((a, b) => a.split('/').length - b.split('/').length)
    for (const key of sortedKeys) {
      const node = findNode(treeData.value, key)
      if (node && node.isDir) {
        await loadChildrenForNode(node)
      }
    }

    // 恢复展开状态
    expandedKeys.value = ensureWorkspaceExpanded(
      prevExpandedKeys.filter((k) => !!findNode(treeData.value, k)),
    )

    // 恢复已选文件/目录
      if (prevSelectedKey) {
        const node = findNode(treeData.value, prevSelectedKey)
        if (node) {
          selectedKeys.value = [prevSelectedKey]
          selectedNode.value = node
          if (!node.isDir) {
            await loadFileContent(node, shouldForceSelectedFileReload)
          }
        } else {
          selectedKeys.value = [ROOT_DIRECTORY_KEY]
          selectedNode.value = getRootSelectionNode()
        }
      }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } }; message?: string }
    agentError.value = err.response?.data?.detail ?? err.message ?? '刷新失败'
    agentOnline.value = false
  } finally {
    loadingFiles.value = false
  }
}

function onExpand(keys: (string | number)[]) {
  const nextExpandedKeys = keys.map((k) => String(k))
  expandedKeys.value = nextExpandedKeys
  const nodesToExpand = nextExpandedKeys
    .map((key) => findNode(treeData.value, key))
    .filter((node): node is FileTreeOption => {
      return !!node && !!node.isDir && !!node.children && !loadedKeys.value.has(String(node.key))
    })
  void Promise.all(nodesToExpand.map((node) => loadChildrenForNode(node)))
}

function normalizeTreeKey(key: string): string {
  return String(key)
    .replace(/^\/+/, '')
    .replace(/\\/g, '/')
}

function keySegmentsForPath(key: string): string[] {
  const normalized = normalizeTreeKey(key)
  if (!normalized || normalized === ROOT_DIRECTORY_KEY) return []
  return normalized.split('/').filter(Boolean)
}

async function resolveNodeByKey(rawKey: string): Promise<FileTreeOption | null> {
  const normalized = normalizeTreeKey(rawKey)
  if (!normalized || normalized === ROOT_DIRECTORY_KEY) {
    return getRootSelectionNode()
  }
  const root = treeData.value[0]
  if (!root) return null
  const segments = keySegmentsForPath(normalized)
  if (segments.length === 0) return root
  let parentNode: FileTreeOption | null = root

  for (let idx = 1; idx <= segments.length; idx++) {
    const targetPath = segments.slice(0, idx).join('/')
    let node = findNode(treeData.value, targetPath)
    if (!node) {
      if (!parentNode || !parentNode.isDir) return null
      await loadChildrenForNode(parentNode)
      node = findNode(treeData.value, targetPath)
    }
    if (!node) return null
    parentNode = node
  }

  return findNode(treeData.value, normalized)
}

async function onSelect(keys: (string | number)[]) {
  selectedKeys.value = keys as string[]
  quickFileTreeVisible.value = false
  if (keys.length === 0) {
    selectedNode.value = getRootSelectionNode()
    selectedKeys.value = [ROOT_DIRECTORY_KEY]
    resetDirtyState()
    return
  }
  const key = String(keys[0])
  const node = await resolveNodeByKey(key)
  if (!node) {
    selectedKeys.value = [ROOT_DIRECTORY_KEY]
    selectedNode.value = getRootSelectionNode()
    resetDirtyState()
    return
  }
  selectedNode.value = node
  if (node.isDir) {
    revokeBlobUrl()
    fileContent.value = ''
    fileContentOriginal.value = ''
    fileFullContent.value = ''
    fileContentTruncated.value = false
    editingContent.value = false
    resetDirtyState()
    largeFileConfirmed.value = false
    return
  }
  quickFileTreeVisible.value = false
  loadFileContent(node)
}

function setFileTreeCollapsed(value: boolean) {
  fileTreeCollapsed.value = value
}

async function loadFileContent(node: FileTreeOption, force = false) {
  revokeBlobUrl()
  fileContent.value = ''
  fileContentOriginal.value = ''
  fileFullContent.value = ''
  fileContentTruncated.value = false
  editingContent.value = false
  resetDirtyState()
  downloadProgress.value = 0

  const vtype = detectViewType(String(node.label ?? ''))
  fileViewType.value = vtype

  // binary 文件不加载内容，直接显示说明卡片
  if (vtype === 'binary') return

  // 大文本文件：未经用户确认时不自动加载
  if (vtype === 'text' && !force) {
    const sz = node.size ?? 0
    if (sz > TEXT_AUTO_LOAD_LIMIT) {
      largeFileConfirmed.value = false
      return
    }
  }
  largeFileConfirmed.value = true

  // ── 预览缓存命中 ─────────────────────────────────────────
  if (vtype === 'text') {
    const cached = getCached(node.path)
    if (cached) {
      fileFullContent.value = cached
      fileContentOriginal.value = cached
      if (cached.length > DISPLAY_TRUNCATION_LIMIT) {
        fileContent.value = cached.slice(0, DISPLAY_TRUNCATION_LIMIT)
        fileContentTruncated.value = true
      } else {
        fileContent.value = cached
        fileContentTruncated.value = false
      }
      syncEditingModeForFile(String(node.label ?? ''), fileContentTruncated.value)
      resetDirtyState()
      contentLoadKey.value++
      return
    }
  }

  loadingContent.value = true
  try {
    if (vtype === 'pdf' || vtype === 'image') {
      const blob = await getOpenClawFileBlob(props.instanceId, node.path, (p) => {
        downloadProgress.value = p
      })
      fileBlobUrl.value = URL.createObjectURL(blob)
    } else {
      const content = await getOpenClawFile(props.instanceId, node.path, (p) => {
        downloadProgress.value = p
      })

      // 缓存完整内容
      setCache(node.path, content)

      fileFullContent.value = content
      fileContentOriginal.value = content

      if (content.length > DISPLAY_TRUNCATION_LIMIT) {
        fileContent.value = content.slice(0, DISPLAY_TRUNCATION_LIMIT)
        fileContentTruncated.value = true
      } else {
        fileContent.value = content
        fileContentTruncated.value = false
      }
      syncEditingModeForFile(String(node.label ?? ''), fileContentTruncated.value)
      resetDirtyState()

      // 递增 key → CM6 以新内容重新挂载
      contentLoadKey.value++
      // 等 CM6 DOM 渲染完成后再隐藏 spinner（分帧渲染）
      await nextTick()
    }
  } catch {
    message.error('读取文件失败')
  } finally {
    loadingContent.value = false
    downloadProgress.value = 100
  }
}

/** 将完整内容推入 CM6 编辑器（用户手动触发） */
async function loadFullContent() {
  if (!fileFullContent.value) return
  loadingFullContent.value = true
  try {
    const full = fileFullContent.value
    fileContent.value = full
    fileContentOriginal.value = full
    fileContentTruncated.value = false
    syncEditingModeForFile(String(selectedNode.value?.label ?? ''), false)
    resetDirtyState()
    contentLoadKey.value++
    await nextTick()
  } finally {
    loadingFullContent.value = false
  }
}

async function cancelEdit() {
  fileContent.value = fileContentOriginal.value
  if (usesBlockSuiteEditor.value) {
    await markdownEditorRef.value?.setContent(fileContentOriginal.value)
  } else {
    cmEditorRef.value?.setContent(fileContentOriginal.value)
  }
  resetDirtyState()
  editingContent.value = usesBlockSuiteEditor.value
}

async function saveFile() {
  const node = selectedNode.value
  if (!node || node.isDir) return
  const contentToSave = await Promise.resolve(
    usesBlockSuiteEditor.value
      ? (markdownEditorRef.value?.getContent() ?? fileContent.value)
      : (cmEditorRef.value?.getContent() ?? fileContent.value),
  )
  saving.value = true
  try {
    await putOpenClawFile(props.instanceId, node.path, contentToSave)
    fileContent.value = contentToSave
    fileContentOriginal.value = contentToSave
    fileFullContent.value = contentToSave
    // 更新缓存
    setCache(node.path, contentToSave)
    resetDirtyState()
    editingContent.value = usesBlockSuiteEditor.value
    message.success('保存成功')
  } catch {
    message.error('保存失败')
  } finally {
    saving.value = false
  }
}

// --- Download ---
async function downloadFile(node: FileTreeOption) {
  try {
    const vtype = detectViewType(String(node.label ?? ''))
    let blob: Blob
    if (vtype === 'text') {
      const content = await getOpenClawFile(props.instanceId, node.path)
      blob = new Blob([content], { type: 'text/plain' })
    } else {
      blob = await getOpenClawFileBlob(props.instanceId, node.path)
    }
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = String(node.label ?? node.path)
    a.click()
    URL.revokeObjectURL(url)
  } catch {
    message.error('下载失败')
  }
}

// --- Rename ---
function startRename(node: FileTreeOption) {
  renamingKey.value = String(node.key)
  renameValue.value = String(node.label)
}

async function commitRename(node: FileTreeOption) {
  const newName = renameValue.value.trim()
  if (!newName || newName === node.label) {
    renamingKey.value = null
    return
  }
  const parentPath = node.path.includes('/')
    ? node.path.slice(0, node.path.lastIndexOf('/'))
    : ''
  const newPath = parentPath ? `${parentPath}/${newName}` : newName
  try {
    await renameOpenClawFile(props.instanceId, node.path, newPath)
    node.label = newName
    ;(node as FileTreeOption & { key: string }).key = newPath
    node.path = newPath
    treeData.value = [...treeData.value]
    message.success('已重命名')
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '重命名失败')
  } finally {
    renamingKey.value = null
  }
}

// --- Delete ---
async function handleDelete(node: FileTreeOption) {
  try {
    await deleteOpenClawFile(props.instanceId, node.path)
    removeNodeFromTree(treeData.value, String(node.key))
    treeData.value = [...treeData.value]
    if (selectedNode.value?.key === node.key) selectedNode.value = getRootSelectionNode()
    selectedKeys.value = [ROOT_DIRECTORY_KEY]
    message.success('已删除')
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '删除失败')
  }
}

// --- Create directory ---
function startCreateDir() {
  const parentPath = selectedNode.value?.isDir ? selectedNode.value.path : ''
  creatingDirIn.value = parentPath
  newDirName.value = ''
}

async function commitCreateDir() {
  const name = newDirName.value.trim()
  if (!name) {
    creatingDirIn.value = null
    return
  }
  const dirPath = creatingDirIn.value
  const fullPath = dirPath ? `${dirPath}/${name}` : name
  try {
    await createOpenClawDir(props.instanceId, fullPath)
    await refreshDirectory(dirPath ?? '')
    message.success('目录已创建')
    // expand parent
    if (dirPath && !expandedKeys.value.includes(dirPath)) {
      expandedKeys.value = [...expandedKeys.value, dirPath]
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '创建目录失败')
  } finally {
    creatingDirIn.value = null
    newDirName.value = ''
  }
}

// --- Upload ---
function triggerUpload() {
  uploadDirPath.value = selectedNode.value?.isDir ? selectedNode.value.path : ''
  uploadInputRef.value?.click()
}

async function handleUploadChange(e: Event) {
  const input = e.target as HTMLInputElement
  const files = input.files
  if (!files?.length) return
  const dirPath = uploadDirPath.value
  let successCount = 0
  let failCount = 0
  for (const file of Array.from(files)) {
    const path = dirPath ? `${dirPath}/${file.name}` : file.name
    try {
      await uploadOpenClawFile(props.instanceId, path, file)
      successCount++
    } catch {
      failCount++
    }
  }
  input.value = ''
  if (successCount) {
    message.success(`上传完成：${successCount} 个文件`)
    await refreshDirectory(dirPath)
    if (dirPath && !expandedKeys.value.includes(dirPath)) {
      expandedKeys.value = [...expandedKeys.value, dirPath]
    }
  }
  if (failCount) {
    message.error(`${failCount} 个文件上传失败`)
  }
}

// --- Render label with action icons ---
function renderLabel({ option }: { option: TreeOption }) {
  const node = option as FileTreeOption
  const nodeKey = String(node.key ?? '')
  const isRenaming = renamingKey.value === nodeKey

  if (isRenaming) {
    return h('div', { class: 'flex items-center gap-1 w-full' }, [
      h(NInput, {
        value: renameValue.value,
        size: 'tiny',
        style: 'width: 140px',
        autofocus: true,
        onUpdateValue: (v: string) => { renameValue.value = v },
        onKeydown: (e: KeyboardEvent) => {
          if (e.key === 'Enter') { e.stopPropagation(); commitRename(node) }
          if (e.key === 'Escape') { e.stopPropagation(); renamingKey.value = null }
        },
        onClick: (e: MouseEvent) => e.stopPropagation(),
      }),
      h(NButton, {
        size: 'tiny',
        type: 'primary',
        onClick: (e: MouseEvent) => { e.stopPropagation(); commitRename(node) },
      }, { default: () => '✓' }),
      h(NButton, {
        size: 'tiny',
        onClick: (e: MouseEvent) => { e.stopPropagation(); renamingKey.value = null },
      }, { default: () => '×' }),
    ])
  }

  const label = String(node.label ?? '')
  return h('div', { class: 'relative flex items-center w-full overflow-hidden group' }, [
    h(NTooltip, { trigger: 'hover', delay: 600, placement: 'top-start' }, {
      trigger: () => h('span', { class: 'truncate block w-full' }, label),
      default: () => label,
    }),
    h('span', {
      class: 'absolute right-0 inset-y-0 flex items-center gap-0.5 pl-4 opacity-0 group-hover:opacity-100 transition-opacity',
      style: 'background: linear-gradient(to right, transparent, white 35%)',
    }, [
      h(NTooltip, { trigger: 'hover' }, {
        trigger: () => h(NButton, {
          size: 'tiny',
          quaternary: true,
          onClick: (e: MouseEvent) => { e.stopPropagation(); startRename(node) },
        }, { default: () => '✎' }),
        default: () => '重命名',
      }),
      !node.isDir
        ? h(NTooltip, { trigger: 'hover' }, {
            trigger: () => h(NButton, {
              size: 'tiny',
              quaternary: true,
              onClick: (e: MouseEvent) => { e.stopPropagation(); downloadFile(node) },
            }, { default: () => '⬇' }),
            default: () => '下载',
          })
        : null,
      h(NPopconfirm, {
        onPositiveClick: () => handleDelete(node),
      }, {
        trigger: () => h(NButton, {
          size: 'tiny',
          quaternary: true,
          type: 'error',
          onClick: (e: MouseEvent) => e.stopPropagation(),
        }, { default: () => '✕' }),
        default: () => `确认删除「${node.label}」？`,
      }),
    ]),
  ])
}

onMounted(loadRoots)
onUnmounted(() => {
  stopFileTreeResize()
  revokeBlobUrl()
  jsonWorker?.terminate()
  jsonWorker = null
  clearPreviewCache()
})
watch(() => props.instanceId, () => {
  quickFileTreeVisible.value = false
  clearPreviewCache()
  loadRoots()
})

defineExpose({
  agentOnline,
  loadingFiles,
  loadRoots,
  refresh,
  startCreateDir,
  triggerUpload,
  toggleFileTree,
  fileTreeCollapsed,
  setFileTreeCollapsed,
})
</script>

<template>
  <div class="flex flex-col h-full">
    <!-- Soul-agent status bar -->
    <div v-if="showToolbar" class="flex shrink-0 items-center gap-3 pb-3">
      <template v-if="agentOnline === null">
        <NSpin size="small" />
        <span class="text-sm text-gray-500">检测 soul-agent 状态...</span>
      </template>
      <template v-else-if="agentOnline">
        <NTag type="success" size="small">
          soul-agent 在线
        </NTag>
      </template>
      <template v-else>
        <NTag type="error" size="small">
          soul-agent 离线
        </NTag>
      </template>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" data-tree-toggle @click="toggleFileTree">
            <FileTreeToggleIcon :collapsed="fileTreeCollapsed" />
            <span class="sr-only">{{ fileTreeToggleLabel }}</span>
          </NButton>
        </template>
        {{ fileTreeToggleLabel }}
      </NTooltip>
      <NButton size="small" :loading="loadingFiles" @click="loadRoots">刷新</NButton>
      <NButton size="small" :disabled="!agentOnline" @click="startCreateDir">新建目录</NButton>
      <NButton size="small" :disabled="!agentOnline" @click="triggerUpload">上传文件</NButton>
    </div>
    <input
      ref="uploadInputRef"
      type="file"
      multiple
      class="hidden"
      style="display: none"
      tabindex="-1"
      aria-hidden="true"
      @change="handleUploadChange"
    />

    <!-- Create dir inline input -->
    <div v-if="creatingDirIn !== null" class="flex shrink-0 items-center gap-2 pb-3">
      <span class="text-sm text-gray-500">
        新目录路径：{{ creatingDirIn ? creatingDirIn + '/' : '根目录/' }}
      </span>
      <NInput
        v-model:value="newDirName"
        size="small"
        placeholder="目录名称"
        style="width: 200px"
        autofocus
        @keyup.enter="commitCreateDir"
        @keyup.escape="creatingDirIn = null"
      />
      <NButton size="small" type="primary" @click="commitCreateDir">创建</NButton>
      <NButton size="small" @click="creatingDirIn = null">取消</NButton>
    </div>

    <NAlert v-if="agentOnline === false" class="shrink-0" type="warning" title="soul-agent 未运行">
      soul-agent 未运行，请确保实例已部署并在线。
      <div v-if="agentError" class="mt-1 text-xs text-gray-500">{{ agentError }}</div>
    </NAlert>

    <div v-if="agentOnline" class="flex flex-1 min-h-0 min-w-0 overflow-hidden">
      <!-- Left: file tree -->
      <div
        v-if="!fileTreeCollapsed"
        data-tree-pane
        class="flex shrink-0 flex-col"
        :style="fileTreePaneStyle"
      >
        <div class="shrink-0 border-b border-gray-200 px-2 py-1.5 text-xs font-medium text-gray-500">
          文件树
        </div>
        <NSpin :show="loadingFiles" class="flex-1 min-h-0">
          <div class="h-full overflow-auto p-1.5">
            <NTree
              v-if="treeData.length"
              :data="treeData"
              :expanded-keys="expandedKeys"
              :selected-keys="selectedKeys"
              block-line
              selectable
              :indent="12"
              key-field="key"
              label-field="label"
              children-field="children"
              :default-expand-all="false"
              :render-label="renderLabel"
              @update:expanded-keys="onExpand"
              @update:selected-keys="onSelect"
            />
            <NEmpty v-else description="暂无文件" class="py-8" />
          </div>
        </NSpin>
      </div>
      <div
        v-if="!fileTreeCollapsed"
        data-tree-resizer
        class="file-tree-resizer shrink-0"
        role="separator"
        aria-orientation="vertical"
        aria-label="调整文件树宽度"
        @mousedown="startFileTreeResize"
      />

      <!-- Right: detail / content -->
      <div class="flex flex-1 flex-col min-h-0 min-w-0 overflow-hidden">
        <!-- 标题栏：文件名 / 目录路径 + 快捷树跳转 -->
        <div class="shrink-0 border-b border-gray-200 px-3 py-2 flex min-w-0 items-center justify-between gap-2">
          <NPopover
            v-model:show="quickFileTreeVisible"
            trigger="click"
            placement="bottom-start"
            :show-arrow="false"
          >
            <template #trigger>
              <button
                type="button"
                class="file-path-trigger min-w-0 flex flex-1 items-center gap-1"
                :title="selectedPathLabel"
              >
                <span class="truncate">{{ selectedPathLabel }}</span>
                <span class="shrink-0 text-xs text-gray-400" aria-hidden="true">
                  {{ quickFileTreeVisible ? '▴' : '▾' }}
                </span>
              </button>
            </template>
            <div data-quick-file-tree-popover class="quick-file-tree-popover">
              <NSpin :show="loadingFiles" class="quick-file-tree-popover__body">
                <div data-quick-file-tree-scroller class="quick-file-tree-scroller py-1">
                  <NTree
                    v-if="treeData.length"
                    :data="treeData"
                    :expanded-keys="expandedKeys"
                    :selected-keys="selectedKeys"
                    block-line
                    selectable
                    :indent="12"
                    key-field="key"
                    label-field="label"
                    children-field="children"
                    :default-expand-all="false"
                    :render-label="renderLabel"
                    @update:expanded-keys="onExpand"
                    @update:selected-keys="onSelect"
                  />
                  <NEmpty v-else description="暂无文件" class="py-8" />
                </div>
              </NSpin>
            </div>
          </NPopover>
          <!-- 文件信息 & 工具栏 -->
          <div class="shrink-0 flex items-center gap-1">
            <!-- 行数 / 字节（文本已加载时） -->
            <template v-if="!selectedNode.isDir && fileViewType === 'text' && (fileContent || fileContentTruncated)">
              <span class="text-xs text-gray-400 mr-1 select-none">
                <template v-if="fileContentTruncated">
                  {{ fileFullContent.split('\n').length.toLocaleString() }} 行 ·
                  {{ formatBytes(fileFullContent.length) }}
                </template>
                <template v-else-if="fileContent">
                  {{ fileContent.split('\n').length.toLocaleString() }} 行 ·
                  {{ formatBytes(fileContent.length) }}
                </template>
              </span>

              <!-- 自动换行切换 -->
              <NTooltip v-if="!usesBlockSuiteEditor" trigger="hover">
                <template #trigger>
                  <NButton
                    size="small"
                    :type="wordWrap ? 'primary' : 'default'"
                    @click="wordWrap = !wordWrap"
                  >↵</NButton>
                </template>
                {{ wordWrap ? '关闭自动换行' : '开启自动换行' }}
              </NTooltip>

              <!-- JSON 格式化（仅 .json 文件 & 编辑模式下显示） -->
              <NTooltip v-if="isJsonFile && editingContent" trigger="hover">
                <template #trigger>
                  <NButton
                    size="small"
                    :loading="formattingJson"
                    @click="formatJson"
                  >{ }</NButton>
                </template>
                格式化 JSON（Web Worker）
              </NTooltip>

              <!-- 复制到剪贴板 -->
              <NTooltip trigger="hover">
                <template #trigger>
                  <NButton
                    size="small"
                    @click="copySelectedText"
                  >⎘</NButton>
                </template>
                复制全部内容
              </NTooltip>
            </template>

            <!-- 下载 -->
            <NTooltip v-if="!selectedNode.isDir" trigger="hover">
              <template #trigger>
                <NButton size="small" @click="downloadFile(selectedNode)">⬇</NButton>
              </template>
              下载
            </NTooltip>

            <!-- 编辑 / 保存按钮：markdown 默认编辑，源码模式手动切换 -->
            <template v-if="!selectedNode.isDir && fileViewType === 'text' && !loadingContent && !fileContentTruncated">
              <template v-if="usesBlockSuiteEditor">
                <NTooltip trigger="hover">
                  <template #trigger>
                    <NButton
                      size="small"
                      type="primary"
                      :disabled="!hasUnsavedChanges || saving"
                      :loading="saving"
                      @click="saveFile"
                    >✓</NButton>
                  </template>
                  保存
                </NTooltip>
              </template>
              <template v-else-if="!editingContent">
                <NTooltip trigger="hover">
                  <template #trigger>
                    <NButton size="small" @click="editingContent = true">✎</NButton>
                  </template>
                  编辑
                </NTooltip>
              </template>
              <template v-else>
                <NTooltip trigger="hover">
                  <template #trigger>
                    <NButton
                      size="small"
                      type="primary"
                      :disabled="!hasUnsavedChanges || saving"
                      :loading="saving"
                      @click="saveFile"
                    >✓</NButton>
                  </template>
                  保存
                </NTooltip>
                <NTooltip trigger="hover">
                  <template #trigger>
                    <NButton size="small" @click="cancelEdit">✕</NButton>
                  </template>
                  取消
                </NTooltip>
              </template>
            </template>

            <span v-if="selectedNode.isDir" class="text-xs text-gray-400">
              {{ isRootSelected ? '根目录' : '文件夹' }}
            </span>
          </div>
        </div>

        <template v-if="selectedNode.isDir">
          <div class="p-3 overflow-auto text-xs text-gray-500">
            <template v-if="isRootSelected">根目录下展示文件与文件夹，支持点击左侧树或下方下拉快速切换。</template>
            <template v-else>展开左侧树节点可查看该目录下的子文件与子文件夹。</template>
          </div>
        </template>
        <template v-else>
          <!-- 截断提示条（阶段二） -->
          <div
            v-if="fileContentTruncated"
            class="shrink-0 flex items-center justify-between gap-3 border-b border-amber-200 bg-amber-50 px-3 py-1.5"
          >
            <span class="text-xs text-amber-700">
              仅显示前 100 KB，完整文件 {{ formatBytes(fileFullContent.length) }}，编辑前请先加载全部内容
            </span>
            <div class="flex shrink-0 items-center gap-2">
              <NButton
                size="tiny"
                type="warning"
                :loading="loadingFullContent"
                @click="loadFullContent"
              >
                显示全部
              </NButton>
              <NButton size="tiny" @click="downloadFile(selectedNode!)">⬇ 下载</NButton>
            </div>
          </div>

          <!-- 下载进度条 -->
          <div
            v-if="loadingContent && downloadProgress > 0 && downloadProgress < 100"
            class="shrink-0 px-3 py-1"
          >
            <NProgress
              type="line"
              :percentage="downloadProgress"
              :height="4"
              :border-radius="2"
              :fill-border-radius="2"
              :show-indicator="false"
            />
            <div class="mt-0.5 text-right text-xs text-gray-400">{{ downloadProgress }}%</div>
          </div>

          <!-- 内容区域：根据文件类型分支渲染 -->
          <div class="flex-1 min-h-0 min-w-0 overflow-hidden flex flex-col file-content-area">

            <!-- ① PDF 预览 -->
            <template v-if="fileViewType === 'pdf'">
              <NSpin v-if="loadingContent" class="flex-1 flex items-center justify-center" :show="true">
                <div class="py-12 text-sm text-gray-400">正在加载 PDF...</div>
              </NSpin>
              <iframe
                v-else-if="fileBlobUrl"
                :src="fileBlobUrl"
                class="flex-1 w-full border-0"
                style="min-height: 0"
              />
              <div v-else class="flex flex-1 flex-col items-center justify-center gap-3 text-gray-400">
                <span class="text-3xl">📄</span>
                <span class="text-sm">PDF 加载失败</span>
              </div>
            </template>

            <!-- ② 图片预览 -->
            <template v-else-if="fileViewType === 'image'">
              <NSpin v-if="loadingContent" class="flex-1 flex items-center justify-center" :show="true">
                <div class="py-12 text-sm text-gray-400">正在加载图片...</div>
              </NSpin>
              <div v-else-if="fileBlobUrl" class="flex-1 overflow-auto p-3 flex items-start justify-center">
                <img :src="fileBlobUrl" class="max-w-full object-contain" alt="preview" />
              </div>
              <div v-else class="flex flex-1 flex-col items-center justify-center gap-3 text-gray-400">
                <span class="text-3xl">🖼️</span>
                <span class="text-sm">图片加载失败</span>
              </div>
            </template>

            <!-- ③ Binary 文件：不支持预览 -->
            <template v-else-if="fileViewType === 'binary'">
              <div class="flex flex-1 flex-col items-center justify-center gap-4 p-6 text-center">
                <span class="text-4xl">📦</span>
                <div class="text-sm font-medium text-gray-600">二进制文件，不支持在线预览</div>
                <div v-if="selectedNode.size != null" class="text-xs text-gray-400">
                  文件大小：{{ formatBytes(selectedNode.size ?? 0) }}
                </div>
                <NButton size="small" @click="downloadFile(selectedNode)">⬇ 下载文件</NButton>
              </div>
            </template>

            <!-- ④ 大文本文件：等待用户确认 -->
            <template v-else-if="fileViewType === 'text' && !largeFileConfirmed && !loadingContent && !fileContent">
              <div class="flex flex-1 flex-col items-center justify-center gap-4 p-6 text-center">
                <span class="text-4xl">📃</span>
                <div class="text-sm font-medium text-gray-600">
                  文件较大（{{ formatBytes(selectedNode.size ?? 0) }}），直接加载可能导致页面卡顿
                </div>
                <div class="flex gap-2">
                  <NButton size="small" type="primary" @click="loadFileContent(selectedNode, true)">
                    加载预览
                  </NButton>
                  <NButton size="small" @click="downloadFile(selectedNode)">⬇ 下载</NButton>
                </div>
              </div>
            </template>

            <!-- ⑤ 文本内容：CodeMirror 6（虚拟滚动 + 语法高亮） -->
            <template v-else>
              <!-- min-w-0 overflow-hidden：阻止 CM6 内容撑破外层 flex 容器 -->
              <NSpin :show="loadingContent || loadingFullContent" class="flex-1 min-h-0 min-w-0 overflow-hidden">
                <BlockSuiteMarkdownEditor
                  v-if="usesBlockSuiteEditor && (fileContent || !loadingContent)"
                  :key="String(selectedNode?.path) + '-blocksuite-' + contentLoadKey"
                  ref="markdownEditorRef"
                  :content="fileContent"
                  :filename="String(selectedNode?.label ?? '')"
                  :readonly="!editingContent"
                  @dirty="handleMarkdownDirty"
                  class="flex-1 min-h-0 min-w-0"
                  style="height: 100%"
                />
                <CodeMirrorEditor
                  v-else-if="fileContent || !loadingContent"
                  :key="String(selectedNode?.path) + '-cm-' + contentLoadKey"
                  ref="cmEditorRef"
                  :content="fileContent"
                  :filename="String(selectedNode?.label ?? '')"
                  :readonly="!editingContent"
                  :word-wrap="wordWrap"
                  @change="handleEditorChange"
                  class="flex-1 min-h-0 min-w-0"
                  style="height: 100%"
                />
              </NSpin>
            </template>

          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.detail-desc :deep(.n-descriptions-item-label) {
  width: 5rem;
  color: #6b7280;
}

/* 文件内容区：让 NSpin → n-spin-content 充满高度，并约束宽度不溢出 */
.file-content-area :deep(.n-spin-container) {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;       /* 阻止 flex 子元素撑破父容器 */
  overflow: hidden;
}
.file-content-area :deep(.n-spin-content) {
  flex: 1;
  min-height: 0;
  min-width: 0;       /* 同上 */
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.file-tree-resizer {
  width: 8px;
  cursor: col-resize;
  position: relative;
  background: transparent;
}

.file-tree-resizer::before {
  content: '';
  position: absolute;
  inset: 0;
  margin: 0 auto;
  width: 1px;
  background: #e5e7eb;
  transition: background-color 0.15s ease;
}

.file-tree-resizer:hover::before {
  background: #9ca3af;
}

.file-path-trigger {
  appearance: none;
  border: 0;
  background: transparent;
  padding: 0;
  color: #374151;
  font-size: 0.875rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace;
  text-align: left;
}

.file-path-trigger:hover {
  color: #111827;
}

.quick-file-tree-popover {
  width: min(24rem, calc(100vw - 2rem));
  max-height: min(28rem, calc(100vh - 8rem));
  overflow: auto;
  overscroll-behavior: contain;
}

.quick-file-tree-popover__body {
  display: block;
}

.quick-file-tree-popover__body :deep(.n-spin-container),
.quick-file-tree-popover__body :deep(.n-spin-content) {
  display: block;
}

.quick-file-tree-scroller {
  min-height: min-content;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
</style>
