<script setup lang="ts">
import { computed, h, onMounted, ref, watch } from 'vue'
import { NAlert, NEmpty, NInput, NSpin, NTooltip, NTree, type TreeOption } from 'naive-ui'
import type { DesktopFileAdapter } from '../files/adapters'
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
}>()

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
const treeShellRef = ref<HTMLElement | null>(null)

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

async function loadChildren(node: FileTreeNode) {
  if (!node.isDir || loadedKeys.value.has(node.relativePath)) return
  const entries = await props.adapter.list(node.relativePath)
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
    errorMessage.value = error instanceof Error ? error.message : '搜索文件失败'
  } finally {
    searchHydrating.value = false
  }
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
  if (!targetPath || targetPath === hiddenRootKey.value) {
    selectedKeys.value = []
    emit('selected', null)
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
  treeFullyLoaded.value = false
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
    await ensureSearchTreeReady()
  } catch (error) {
    hiddenRootKey.value = null
    errorMessage.value = error instanceof Error ? error.message : '加载文件树失败'
  } finally {
    loading.value = false
  }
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

function renderLabel({ option }: { option: TreeOption }) {
  const node = option as FileTreeNode
  return h(
    NTooltip,
    { trigger: 'hover' },
    {
      trigger: () =>
        h(
          'span',
          {
            class: 'block truncate',
          },
          String(node.label || ''),
        ),
      default: () => node.relativePath || String(node.label || ''),
    },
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

watch(normalizedSearchQuery, () => {
  ensureSearchTreeReady().catch(() => {})
})

watch(
  () => props.adapter.id,
  () => {
    const preservedSelection = props.selectedPath ? [String(props.selectedPath)] : []
    treeData.value = []
    expandedKeys.value = []
    selectedKeys.value = preservedSelection
    loadedKeys.value = new Set()
    hiddenRootKey.value = null
    treeFullyLoaded.value = false
    searchQuery.value = ''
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
  loadRoot().catch(() => {})
})

defineExpose({ refresh: loadRoot, focusTree })
</script>

<template>
  <div ref="treeShellRef" class="desktop-panel-strong flex h-full min-h-0 flex-col overflow-hidden" tabindex="0">
    <div class="desktop-file-tree-header border-b border-[var(--desktop-border)] px-3 py-2.5">
      <div class="flex items-center justify-between gap-2">
        <div class="text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--desktop-soft)]">Files</div>
      </div>
      <NInput
        v-model:value="searchQuery"
        size="small"
        clearable
        class="desktop-file-tree-search mt-2.5"
        placeholder="搜索文件或路径"
      />
    </div>
    <div class="desktop-file-tree-body flex-1 overflow-auto px-2 py-2">
      <NSpin :show="loading || (searchHydrating && Boolean(normalizedSearchQuery))">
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
          :expanded-keys="displayExpandedKeys"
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
.desktop-file-tree-header {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.42), rgba(255, 255, 255, 0.18));
}

.desktop-file-tree-body {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.16), transparent 18%);
}

.desktop-file-tree-search {
  --n-border-hover: color-mix(in srgb, var(--desktop-brand) 20%, var(--desktop-border));
  --n-border-focus: color-mix(in srgb, var(--desktop-brand) 28%, var(--desktop-border));
  --n-box-shadow-focus: 0 0 0 3px color-mix(in srgb, var(--desktop-brand) 10%, transparent);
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
