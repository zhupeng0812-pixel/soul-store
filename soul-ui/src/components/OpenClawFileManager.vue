<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import {
  NButton, NInput, NTree, NSpin, NTag, NAlert, NSpace, NDescriptions, NDescriptionsItem, NEmpty,
  useMessage, type TreeOption,
} from 'naive-ui'
import { listOpenClawFiles, getOpenClawFile, putOpenClawFile, OPENCLAW_LIST_ROOT_PATH } from '../api/openclaw'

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

const props = defineProps<{ instanceId: string }>()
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

async function loadChildrenForNode(node: FileTreeOption) {
  const nodeKey = String(node.key ?? '')
  if (loadedKeys.value.has(nodeKey)) return
  // 根节点 path 为空，列出内容用 '.'；子项 API 路径相对根目录，根下用 '' 子节点用 node.path
  const apiPath = node.path ? toApiPath(node.path) : ''
  const parentPathForChildren = node.path || ''  // 根节点下子项 path 为 name，如 foo.txt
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

async function loadRoots() {
  if (!props.instanceId) return
  loadingFiles.value = true
  agentError.value = ''
  agentOnline.value = null
  loadedKeys.value = new Set()
  try {
    await listOpenClawFiles(props.instanceId)
    const dirData = await listOpenClawFiles(props.instanceId, OPENCLAW_LIST_ROOT_PATH)
    const entries = parseEntries(dirData, '')
    treeData.value = entriesToTreeNodes(entries, '')
    agentOnline.value = true
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } }; message?: string }
    const detail = err.response?.data?.detail ?? err.message ?? '连接失败'
    agentError.value = detail
    agentOnline.value = false
    treeData.value = []
    // 若仅「根目录内容」失败，则用 roots 作为顶层级，至少能展开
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
      // 保持 treeData = [] 和 agentError
    }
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

onMounted(loadRoots)
watch(() => props.instanceId, loadRoots)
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
      <NButton size="small" :loading="loadingFiles" @click="loadRoots">刷新</NButton>
    </div>

    <NAlert v-if="agentOnline === false" type="warning" title="soul-agent 未运行">
      soul-agent 未运行，请确保实例已部署并在线。
      <div v-if="agentError" class="mt-1 text-xs text-gray-500">{{ agentError }}</div>
    </NAlert>

    <div v-if="agentOnline" class="flex gap-4" style="min-height: 420px">
      <!-- Left: file tree -->
      <div class="w-64 shrink-0 rounded-lg border border-gray-200 bg-white">
        <div class="border-b border-gray-200 px-3 py-2 text-sm font-medium text-gray-600">
          文件树
        </div>
        <NSpin :show="loadingFiles">
          <div class="max-h-[400px] overflow-auto p-2">
            <NTree
              v-if="treeData.length"
              :data="treeData"
              :expanded-keys="expandedKeys"
              :selected-keys="selectedKeys"
              block-line
              selectable
              key-field="key"
              label-field="label"
              children-field="children"
              :default-expand-all="false"
              @update:expanded-keys="onExpand"
              @update:selected-keys="onSelect"
            />
            <NEmpty v-else description="暂无文件" class="py-8" />
          </div>
        </NSpin>
      </div>

      <!-- Right: detail / content -->
      <div class="flex-1 rounded-lg border border-gray-200 bg-white flex flex-col min-h-0">
        <template v-if="!selectedNode">
          <div class="flex flex-1 items-center justify-center text-sm text-gray-400 p-6">
            在左侧选中文件或文件夹查看详情
          </div>
        </template>
        <template v-else-if="selectedNode.isDir">
          <!-- 文件夹详情 -->
          <div class="border-b border-gray-200 px-4 py-3">
            <span class="text-sm font-medium text-gray-700">文件夹信息</span>
          </div>
          <div class="p-4 overflow-auto">
            <NDescriptions :column="1" label-placement="left" class="detail-desc">
              <NDescriptionsItem label="名称">
                {{ selectedNode.label }}
              </NDescriptionsItem>
              <NDescriptionsItem label="路径">
                <span class="font-mono text-sm">{{ selectedNode.path || '/' }}</span>
              </NDescriptionsItem>
              <NDescriptionsItem label="类型">
                文件夹
              </NDescriptionsItem>
            </NDescriptions>
            <p class="mt-3 text-xs text-gray-500">
              展开左侧树节点可查看该目录下的子文件与子文件夹。
            </p>
          </div>
        </template>
        <template v-else>
          <!-- 文件内容 -->
          <div class="border-b border-gray-200 px-4 py-2 flex items-center justify-between shrink-0">
            <span class="text-sm font-medium text-gray-700 truncate" :title="selectedNode.path">
              {{ selectedNode.label }}
            </span>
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
          <div class="p-3 flex-1 min-h-0 flex flex-col">
            <NDescriptions v-if="selectedNode.size != null" :column="1" label-placement="left" class="mb-2">
              <NDescriptionsItem label="路径">
                <span class="font-mono text-xs text-gray-600">{{ selectedNode.path }}</span>
              </NDescriptionsItem>
              <NDescriptionsItem label="大小">
                {{ ((selectedNode.size ?? 0) / 1024).toFixed(2) }} KB
              </NDescriptionsItem>
            </NDescriptions>
            <NSpin :show="loadingContent" class="flex-1 min-h-0">
              <NInput
                v-model:value="fileContent"
                type="textarea"
                :autosize="{ minRows: 14 }"
                :readonly="!editingContent"
                class="font-mono text-sm flex-1 min-h-0"
                :style="editingContent ? '' : 'background: #f9fafb'"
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
</style>
