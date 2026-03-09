<script setup lang="ts">
import { ref, h, computed, onMounted, watch } from 'vue'
import {
  NButton, NInput, NTree, NSpin, NTag, NAlert, NSpace, NDescriptions, NDescriptionsItem, NEmpty,
  NPopconfirm, NTooltip,
  useMessage, type TreeOption,
} from 'naive-ui'
import {
  listOpenClawFiles,
  getOpenClawFile,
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

const props = defineProps<{ instanceId: string; showToolbar?: boolean }>()
const showToolbar = computed(() => props.showToolbar !== false)
const message = useMessage()

const agentOnline = ref<boolean | null>(null)
const agentError = ref('')
const treeData = ref<FileTreeOption[]>([])
const loadingFiles = ref(false)
const expandedKeys = ref<string[]>([])
const selectedKeys = ref<string[]>([])

/** 当前选中的节点（文件或文件夹） */
const selectedNode = ref<FileTreeOption | null>(null)
const fileContent = ref('')
const fileContentOriginal = ref('')
const loadingContent = ref(false)
const saving = ref(false)
const editingContent = ref(false)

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
    const dirData = await listOpenClawFiles(props.instanceId, OPENCLAW_LIST_ROOT_PATH)
    const entries = parseEntries(dirData, '')
    treeData.value = entriesToTreeNodes(entries, '')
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

/** 加载根目录，并在首次加载时自动展开 workspace 第一层 */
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
    const dirData = await listOpenClawFiles(props.instanceId, OPENCLAW_LIST_ROOT_PATH)
    const entries = parseEntries(dirData, '')
    treeData.value = entriesToTreeNodes(entries, '')
    agentOnline.value = true
    // 首次加载时自动展开 workspace 第一层
    if (expandedKeys.value.length === 0) {
      const wsNode = treeData.value.find((n) => n.label === 'workspace')
      if (wsNode) {
        const wsKey = String(wsNode.key)
        expandedKeys.value = [wsKey]
        await loadChildrenForNode(wsNode)
      }
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } }; message?: string }
    const detail = err.response?.data?.detail ?? err.message ?? '连接失败'
    agentError.value = detail
    agentOnline.value = false
    treeData.value = []
    try {
      const rootsData = await listOpenClawFiles(props.instanceId)
      const rootsEntries = parseEntries(rootsData, '')
      if (rootsEntries.length) {
        treeData.value = rootsEntries.map((e) => ({
          key: `root:${e.name}`,
          label: e.name,
          path: '',
          isDir: true,
          isLeaf: false,
          children: [],
        })) as FileTreeOption[]
        agentOnline.value = true
        agentError.value = `根目录列表加载失败: ${detail}，已显示根节点可手动展开`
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

  // 清空已加载缓存，强制重新拉取
  loadedKeys.value = new Set()

  try {
    const dirData = await listOpenClawFiles(props.instanceId, OPENCLAW_LIST_ROOT_PATH)
    const entries = parseEntries(dirData, '')
    treeData.value = entriesToTreeNodes(entries, '')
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
    expandedKeys.value = prevExpandedKeys.filter((k) => !!findNode(treeData.value, k))

    // 恢复已选文件/目录
    if (prevSelectedKey) {
      const node = findNode(treeData.value, prevSelectedKey)
      if (node) {
        selectedKeys.value = [prevSelectedKey]
        selectedNode.value = node
        if (!node.isDir) {
          await loadFileContent(node)
        }
      } else {
        selectedKeys.value = []
        selectedNode.value = null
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
  expandedKeys.value = keys as string[]
  keys.forEach((k) => {
    const keyStr = String(k)
    const node = findNode(treeData.value, keyStr)
    if (node && node.isDir && node.children && node.children.length === 0 && !loadedKeys.value.has(keyStr)) {
      loadChildrenForNode(node)
    }
  })
}

function onSelect(keys: (string | number)[]) {
  selectedKeys.value = keys as string[]
  if (keys.length === 0) {
    selectedNode.value = null
    return
  }
  const node = findNode(treeData.value, String(keys[0]))
  selectedNode.value = node ?? null
  if (!node) return
  if (node.isDir) {
    fileContent.value = ''
    fileContentOriginal.value = ''
    editingContent.value = false
    return
  }
  loadFileContent(node)
}

async function loadFileContent(node: FileTreeOption) {
  fileContent.value = ''
  fileContentOriginal.value = ''
  editingContent.value = false
  loadingContent.value = true
  try {
    const content = await getOpenClawFile(props.instanceId, node.path)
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
  const node = selectedNode.value
  if (!node || node.isDir) return
  saving.value = true
  try {
    await putOpenClawFile(props.instanceId, node.path, fileContent.value)
    fileContentOriginal.value = fileContent.value
    editingContent.value = false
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
    const content = await getOpenClawFile(props.instanceId, node.path)
    const blob = new Blob([content], { type: 'text/plain' })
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
    if (selectedNode.value?.key === node.key) selectedNode.value = null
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
watch(() => props.instanceId, loadRoots)

defineExpose({ agentOnline, loadingFiles, loadRoots, refresh, startCreateDir, triggerUpload })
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
          <span class="mr-1">●</span> soul-agent 在线
        </NTag>
      </template>
      <template v-else>
        <NTag type="error" size="small">
          <span class="mr-1">●</span> soul-agent 离线
        </NTag>
      </template>
      <NButton size="small" :loading="loadingFiles" @click="loadRoots">刷新</NButton>
      <NButton size="small" :disabled="!agentOnline" @click="startCreateDir">新建目录</NButton>
      <NButton size="small" :disabled="!agentOnline" @click="triggerUpload">上传文件</NButton>
    </div>
    <input
      ref="uploadInputRef"
      type="file"
      multiple
      class="hidden"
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

    <div v-if="agentOnline" class="flex flex-1 min-h-0 gap-2">
      <!-- Left: file tree -->
      <div class="flex w-44 shrink-0 flex-col border-r border-gray-200">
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

      <!-- Right: detail / content -->
      <div class="flex flex-1 flex-col min-h-0">
        <template v-if="!selectedNode">
          <div class="flex flex-1 items-center justify-center text-sm text-gray-400">
            在左侧选中文件或文件夹查看详情
          </div>
        </template>
        <template v-else-if="selectedNode.isDir">
          <div class="shrink-0 border-b border-gray-200 px-3 py-2">
            <span class="text-sm font-medium text-gray-700 font-mono">{{ selectedNode.path || '/' }}</span>
            <span class="ml-2 text-xs text-gray-400">文件夹</span>
          </div>
          <div class="p-3 overflow-auto text-xs text-gray-500">
            展开左侧树节点可查看该目录下的子文件与子文件夹。
          </div>
        </template>
        <template v-else>
          <!-- 文件内容 -->
          <div class="shrink-0 border-b border-gray-200 px-3 py-2 flex items-center justify-between">
            <span class="text-sm font-mono text-gray-700 truncate" :title="selectedNode.path">
              {{ selectedNode.path }}
              <span v-if="selectedNode.size != null" class="ml-1 font-sans text-xs font-normal text-gray-400">
                ({{ ((selectedNode.size ?? 0) / 1024).toFixed(1) }} KB)
              </span>
            </span>
            <div class="shrink-0 ml-2 flex items-center gap-1">
              <NTooltip trigger="hover">
                <template #trigger>
                  <NButton size="small" @click="downloadFile(selectedNode)">⬇</NButton>
                </template>
                下载
              </NTooltip>
              <template v-if="!editingContent">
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
                    <NButton size="small" type="primary" :loading="saving" @click="saveFile">✓</NButton>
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
            </div>
          </div>
          <div class="flex-1 min-h-0 flex flex-col file-content-area">
            <NSpin :show="loadingContent" class="flex-1 min-h-0">
              <NInput
                v-model:value="fileContent"
                type="textarea"
                :readonly="!editingContent"
                class="font-mono text-sm"
                :style="editingContent ? 'height:100%' : 'height:100%; background:#f9fafb'"
              />
            </NSpin>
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

/* 文件内容区：让 NSpin → n-spin-content → NInput → textarea 逐级撑满高度 */
.file-content-area :deep(.n-spin-container) {
  display: flex;
  flex-direction: column;
  height: 100%;
}
.file-content-area :deep(.n-spin-content) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.file-content-area :deep(.n-input) {
  flex: 1;
  min-height: 0;
}
.file-content-area :deep(.n-input-wrapper) {
  flex: 1;
  min-height: 0;
}
.file-content-area :deep(.n-input__textarea-el) {
  height: 100% !important;
  resize: none;
  overflow-y: auto;
}
</style>
