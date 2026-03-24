<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import {
  DESKTOP_WORKSPACE_BROWSER_CONTINUATION_REQUEST,
  DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST,
  dispatchDesktopCommandEvent,
} from '../commands/command-events'
import DesktopFileTree from '../components/DesktopFileTree.vue'
import DesktopPreviewPane from '../components/DesktopPreviewPane.vue'
import DesktopRemoteFileTree from '../components/DesktopRemoteFileTree.vue'
import DesktopRemotePreviewPane from '../components/DesktopRemotePreviewPane.vue'
import { createWorkspaceFileAdapter } from '../files/adapters'
import type {
  DesktopFileEntry,
  DesktopWorkspaceBrowserQuoteRequest,
  DesktopWorkspaceFileQuoteRequest,
} from '../types'
import { useDesktopWorkspaceContext } from '../workspace/context'
import { createWorkspaceFileReferenceRequest } from '../utils/workspace-file-quote'
import { guessPreviewKindFromPath } from '../../../shared/file-language.mjs'

const context = useDesktopWorkspaceContext()
const router = useRouter()
const message = useMessage()
const desktopCommands = useDesktopCommands()

const workspace = computed(() => context.workspace.value)
const adapter = computed(() =>
  workspace.value ? createWorkspaceFileAdapter(workspace.value) : null,
)
const fileTreeRef = ref<{
  refresh: () => Promise<void>
  focusTree?: () => void
  syncSelection?: (targetPath: string | null) => Promise<void>
  startCreateFile?: () => void
  startCreateDir?: () => void
  startRenameSelected?: () => void
  deleteSelected?: () => void
  triggerUpload?: () => Promise<void>
} | null>(null)
const previewPaneRef = ref<{
  refresh: () => Promise<void>
  save: (options?: { silent?: boolean }) => Promise<boolean>
} | null>(null)
const filesLayoutRef = ref<HTMLElement | null>(null)
const officeSyncStateByPath = ref<Record<string, {
  phase: string
  localPath?: string
  syncedAt?: string | null
  error?: string
}>>({})
let unregisterCommands: (() => void) | null = null
let filesLayoutResizeObserver: ResizeObserver | null = null
const remoteFileTreeCollapsed = ref(false)
const fileSidebarWidth = ref(224)
const resizingFileSidebar = ref(false)
const FILE_SIDEBAR_DEFAULT_WIDTH = 224
const FILE_SIDEBAR_MIN_WIDTH = 180
const FILE_SIDEBAR_MAX_WIDTH = 420
const FILE_SIDEBAR_MIN_CONTENT_WIDTH = 320
const FILE_SIDEBAR_DIVIDER_WIDTH = 8

const selectedOfficeSyncState = computed(() => {
  const relativePath = context.selectedEntry.value?.relativePath || ''
  return officeSyncStateByPath.value[relativePath] || null
})
const remoteFilesGridStyle = computed(() => ({
  gridTemplateColumns: remoteFileTreeCollapsed.value
    ? 'minmax(0,1fr)'
    : `${fileSidebarWidth.value}px ${FILE_SIDEBAR_DIVIDER_WIDTH}px minmax(0,1fr)`,
  gap: '0px',
}))
const localFilesGridStyle = computed(() => ({
  gridTemplateColumns: `${fileSidebarWidth.value}px ${FILE_SIDEBAR_DIVIDER_WIDTH}px minmax(0,1fr)`,
  gap: '0px',
}))

function getFileSidebarMaxWidth() {
  const bounds = filesLayoutRef.value?.getBoundingClientRect()
  if (!bounds) return FILE_SIDEBAR_MAX_WIDTH
  return Math.max(
    FILE_SIDEBAR_MIN_WIDTH,
    Math.min(
      FILE_SIDEBAR_MAX_WIDTH,
      bounds.width - FILE_SIDEBAR_MIN_CONTENT_WIDTH - FILE_SIDEBAR_DIVIDER_WIDTH,
    ),
  )
}

function clampFileSidebarWidth(nextWidth: number) {
  if (!Number.isFinite(nextWidth)) return FILE_SIDEBAR_DEFAULT_WIDTH
  return Math.min(
    getFileSidebarMaxWidth(),
    Math.max(FILE_SIDEBAR_MIN_WIDTH, Math.round(nextWidth)),
  )
}

function syncFileSidebarWidth(value: number | null | undefined) {
  fileSidebarWidth.value = clampFileSidebarWidth(
    typeof value === 'number' && Number.isFinite(value)
      ? value
      : FILE_SIDEBAR_DEFAULT_WIDTH,
  )
}

function updateFileSidebarWidthFromClientX(clientX: number) {
  const bounds = filesLayoutRef.value?.getBoundingClientRect()
  if (!bounds) return
  const nextWidth = clientX - bounds.left - FILE_SIDEBAR_DIVIDER_WIDTH / 2
  fileSidebarWidth.value = clampFileSidebarWidth(nextWidth)
}

function stopFileSidebarResize() {
  if (!resizingFileSidebar.value) return
  resizingFileSidebar.value = false
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
  window.removeEventListener('mousemove', handleFileSidebarResizeMove)
  window.removeEventListener('mouseup', stopFileSidebarResize)
}

function handleFileSidebarResizeMove(event: MouseEvent) {
  if (!resizingFileSidebar.value) return
  event.preventDefault()
  updateFileSidebarWidthFromClientX(event.clientX)
}

function startFileSidebarResize(event: MouseEvent) {
  if (remoteFileTreeCollapsed.value) return
  event.preventDefault()
  resizingFileSidebar.value = true
  updateFileSidebarWidthFromClientX(event.clientX)
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
  window.addEventListener('mousemove', handleFileSidebarResizeMove)
  window.addEventListener('mouseup', stopFileSidebarResize)
}

async function handleSelected(entry: Parameters<typeof context.updateSelectedEntry>[0]) {
  const previousSelectionPath = context.selectedEntry.value?.relativePath || null
  const saved = await previewPaneRef.value?.save?.({ silent: true })
  if (saved === false) {
    await fileTreeRef.value?.syncSelection?.(previousSelectionPath)
    return
  }
  context.updateSelectedEntry(entry)
}

async function openRelativePathFromPreview(relativePath: string) {
  const saved = await previewPaneRef.value?.save?.({ silent: true })
  if (saved === false) return
  const normalizedPath = String(relativePath || '').replace(/^\/+/, '')
  if (!normalizedPath) return
  const name = normalizedPath.split('/').filter(Boolean).pop() || normalizedPath
  const nextEntry: DesktopFileEntry = {
    key: normalizedPath,
    name,
    relativePath: normalizedPath,
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: guessPreviewKindFromPath(name),
  }
  context.updateSelectedEntry(nextEntry)
}

async function dispatchQuoteToWorkbench(
  request: DesktopWorkspaceFileQuoteRequest | DesktopWorkspaceBrowserQuoteRequest,
  eventName = DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST,
) {
  if (!workspace.value) return
  await router.push({
    path: `/desktop/workspaces/${workspace.value.workspaceId}`,
    query: { mode: 'split' },
  })
  window.setTimeout(() => {
    dispatchDesktopCommandEvent(eventName, request)
  }, 0)
}

async function dispatchBrowserContinuationToWorkbench(request: DesktopWorkspaceBrowserQuoteRequest) {
  await dispatchQuoteToWorkbench(request, DESKTOP_WORKSPACE_BROWSER_CONTINUATION_REQUEST)
}

function handleFileReferenceQuote(entry: DesktopFileEntry) {
  if (!workspace.value) return
  void dispatchQuoteToWorkbench(
    createWorkspaceFileReferenceRequest(
      workspace.value.workspaceId,
      entry.relativePath,
      entry.isDir ? 'directory' : entry.previewKind || guessPreviewKindFromPath(entry.name),
    ),
  )
}

function handlePreviewSaved() {
  fileTreeRef.value?.refresh().catch(() => {})
  if (context.selectedEntry.value) {
    context.selectedEntry.value = {
      ...context.selectedEntry.value,
      updatedAt: new Date().toISOString(),
    }
  }
}

function handlePreviewFilesChanged() {
  fileTreeRef.value?.refresh().catch(() => {})
}

function handleRemotePreviewRenamed(entry: DesktopFileEntry) {
  const previousPath = context.selectedEntry.value?.relativePath || null
  const existingOpenTabs = context.workspaceState.value?.openTabs || []
  const nextOpenTabs = previousPath
    ? Array.from(new Set(existingOpenTabs.map((item) => (item === previousPath ? entry.relativePath : item))))
    : existingOpenTabs
  const nextActiveTab = context.workspaceState.value?.activeTab === previousPath
    ? entry.relativePath
    : (context.workspaceState.value?.activeTab || null)

  context.updateSelectedEntry(entry)
  context.persistWorkspaceState({
    activeTab: nextActiveTab,
    openTabs: nextOpenTabs,
  })
  void nextTick(() => {
    fileTreeRef.value?.refresh().catch(() => {})
  })
}

async function refreshWorkspaceFilesArea() {
  await Promise.allSettled([
    fileTreeRef.value?.refresh() ?? Promise.resolve(),
    previewPaneRef.value?.refresh() ?? Promise.resolve(),
  ])
}

async function saveWorkspaceFilesArea() {
  await previewPaneRef.value?.save?.()
}

function refreshRemoteFiles() {
  refreshWorkspaceFilesArea().catch(() => {})
}

function toggleRemoteFileTree() {
  remoteFileTreeCollapsed.value = !remoteFileTreeCollapsed.value
}

async function runWithVisibleRemoteFileTree(task: () => void | Promise<void>) {
  if (context.isRemoteWorkspace.value && remoteFileTreeCollapsed.value) {
    remoteFileTreeCollapsed.value = false
    await nextTick()
  }
  await task()
}

function focusFileTree() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.focusTree?.()
  })
}

function createRemoteFile() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.startCreateFile?.()
  })
}

function createRemoteDirectory() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.startCreateDir?.()
  })
}

function renameSelectedEntry() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.startRenameSelected?.()
  })
}

function deleteSelectedEntry() {
  void runWithVisibleRemoteFileTree(() => {
    fileTreeRef.value?.deleteSelected?.()
  })
}

function uploadRemoteFiles() {
  runWithVisibleRemoteFileTree(async () => {
    await fileTreeRef.value?.triggerUpload?.()
  }).catch(() => {})
}

function handleCloudEvent(event: Parameters<Parameters<typeof desktopApi.cloud.onEvent>[0]>[0]) {
  if (event.type !== 'status' || event.payload.topic !== 'office-sync') return
  if (workspace.value?.remoteInstanceId && event.instanceId !== workspace.value.remoteInstanceId) return

  const relativePath = String(event.payload.relativePath || '')
  if (!relativePath) return

  officeSyncStateByPath.value = {
    ...officeSyncStateByPath.value,
    [relativePath]: {
      phase: String(event.payload.phase || 'status'),
      localPath: event.payload.localPath ? String(event.payload.localPath) : undefined,
      syncedAt: event.payload.syncedAt ? String(event.payload.syncedAt) : null,
      error: event.payload.error ? String(event.payload.error) : undefined,
    },
  }

  if (event.payload.phase === 'error' && context.selectedEntry.value?.relativePath === relativePath) {
    message.error(String(event.payload.error || 'ONLYOFFICE 自动回传失败'))
  }
}

let unsubscribeCloud = null as null | (() => void)

onMounted(() => {
  if (filesLayoutRef.value && 'ResizeObserver' in window) {
    filesLayoutResizeObserver = new window.ResizeObserver(() => {
      if (!resizingFileSidebar.value) {
        fileSidebarWidth.value = clampFileSidebarWidth(fileSidebarWidth.value)
      }
    })
    filesLayoutResizeObserver.observe(filesLayoutRef.value)
  }
  unsubscribeCloud = desktopApi.cloud.onEvent(handleCloudEvent)
  unregisterCommands = desktopCommands.registerCommands([
    {
      id: 'workspace.focus-file-tree',
      title: '聚焦文件树',
      description: '将焦点切到当前工作区文件树',
      scope: 'workspace',
      defaultShortcut: 'Mod+Shift+E',
      when: ({ routeName }) => routeName === 'DesktopWorkspaceFiles' && Boolean(fileTreeRef.value?.focusTree),
      run: () => {
        focusFileTree()
      },
    },
    {
      id: 'workspace.refresh-files-view',
      title: '刷新文件视图',
      description: '刷新当前工作区文件树和预览状态',
      scope: 'workspace',
      defaultShortcut: 'F5',
      when: ({ routeName, isTextInput }) => routeName === 'DesktopWorkspaceFiles' && !isTextInput,
      run: async () => {
        await refreshWorkspaceFilesArea()
      },
    },
    {
      id: 'workspace.save-file',
      title: '保存文件',
      description: '保存当前文件区的编辑内容',
      scope: 'workspace',
      defaultShortcut: 'Mod+S',
      when: ({ routeName }) =>
        routeName === 'DesktopWorkspaceFiles' && Boolean(previewPaneRef.value?.save),
      run: async () => {
        await saveWorkspaceFilesArea()
      },
    },
    {
      id: 'workspace.new-file',
      title: '新建文件',
      description: '在当前远程目录下创建文件',
      scope: 'workspace',
      defaultShortcut: 'Mod+Alt+N',
      when: ({ routeName, isTextInput }) =>
        routeName === 'DesktopWorkspaceFiles'
        && !isTextInput
        && context.isRemoteWorkspace.value
        && typeof fileTreeRef.value?.startCreateFile === 'function',
      run: () => {
        createRemoteFile()
      },
    },
    {
      id: 'workspace.new-folder',
      title: '新建目录',
      description: '在当前远程目录下创建目录',
      scope: 'workspace',
      defaultShortcut: 'Mod+Alt+Shift+N',
      when: ({ routeName, isTextInput }) =>
        routeName === 'DesktopWorkspaceFiles'
        && !isTextInput
        && context.isRemoteWorkspace.value
        && typeof fileTreeRef.value?.startCreateDir === 'function',
      run: () => {
        createRemoteDirectory()
      },
    },
    {
      id: 'workspace.rename-selection',
      title: '重命名选中项',
      description: '重命名当前远程文件树选中项',
      scope: 'workspace',
      defaultShortcut: 'F2',
      when: ({ routeName, isTextInput }) =>
        routeName === 'DesktopWorkspaceFiles'
        && !isTextInput
        && context.isRemoteWorkspace.value
        && Boolean(context.selectedEntry.value)
        && typeof fileTreeRef.value?.startRenameSelected === 'function',
      run: () => {
        renameSelectedEntry()
      },
    },
    {
      id: 'workspace.delete-selection',
      title: '删除选中项',
      description: '删除当前远程文件树选中项',
      scope: 'workspace',
      defaultShortcut: 'Delete',
      when: ({ routeName, isTextInput }) =>
        routeName === 'DesktopWorkspaceFiles'
        && !isTextInput
        && context.isRemoteWorkspace.value
        && Boolean(context.selectedEntry.value)
        && typeof fileTreeRef.value?.deleteSelected === 'function',
      run: () => {
        deleteSelectedEntry()
      },
    },
  ])
})

onBeforeUnmount(() => {
  stopFileSidebarResize()
  filesLayoutResizeObserver?.disconnect()
  filesLayoutResizeObserver = null
  unsubscribeCloud?.()
  unsubscribeCloud = null
  unregisterCommands?.()
  unregisterCommands = null
})

watch(
  () => context.settings.value?.workspace.fileSidebarWidth,
  (value) => {
    if (resizingFileSidebar.value) return
    syncFileSidebarWidth(value)
  },
  { immediate: true },
)

watch(fileSidebarWidth, (value) => {
  const storedWidth = context.settings.value?.workspace.fileSidebarWidth
  if (typeof storedWidth === 'number' && Math.abs(storedWidth - value) < 1) {
    return
  }
  context.persistWorkspaceLayout({ fileSidebarWidth: value })
})
</script>

<template>
  <div v-if="workspace" class="flex h-full min-h-0 flex-col overflow-hidden">
    <div
      v-if="context.isRemoteWorkspace.value"
      ref="filesLayoutRef"
      class="grid min-h-0 flex-1"
      :style="remoteFilesGridStyle"
    >
      <DesktopRemoteFileTree
        v-if="!remoteFileTreeCollapsed"
        ref="fileTreeRef"
        :instance-id="workspace.remoteInstanceId || ''"
        :selected-path="context.selectedPath.value"
        :bridge-connected="context.remoteWorkspaceSummary.value?.bridgeConnected"
        @selected="handleSelected"
        @quote-file="handleFileReferenceQuote"
      />
      <button
        v-if="!remoteFileTreeCollapsed"
        type="button"
        class="desktop-file-sidebar-divider"
        :class="{ 'is-dragging': resizingFileSidebar }"
        aria-label="调整文件树宽度"
        @mousedown="startFileSidebarResize"
      />
      <DesktopRemotePreviewPane
        ref="previewPaneRef"
        :workspace-id="workspace.workspaceId"
        :instance-id="workspace.remoteInstanceId || ''"
        :entry="context.selectedEntry.value"
        :workspace-state="context.workspaceState.value"
        :selected-path="context.selectedPath.value"
        :bridge-connected="context.remoteWorkspaceSummary.value?.bridgeConnected"
        :sidebar-collapsed="remoteFileTreeCollapsed"
        :office-sync-state="selectedOfficeSyncState"
        :on-select-entry="handleSelected"
        :on-toggle-sidebar="toggleRemoteFileTree"
        :on-open-office-document="
          () => {
            const entry = context.selectedEntry.value
            if (entry) {
              handleSelected(entry)
            }
          }
        "
        :on-refresh-files="refreshRemoteFiles"
        :on-upload-files="uploadRemoteFiles"
        @continue-browser="dispatchBrowserContinuationToWorkbench"
        @open-file="openRelativePathFromPreview"
        @quote-browser="dispatchQuoteToWorkbench"
        @quote-selection="dispatchQuoteToWorkbench"
        @files-changed="handlePreviewFilesChanged"
        @renamed="handleRemotePreviewRenamed"
        @saved="handlePreviewSaved"
        @state-change="context.updatePreviewState"
      />
    </div>

    <div
      v-else-if="adapter"
      ref="filesLayoutRef"
      class="grid min-h-0 flex-1"
      :style="localFilesGridStyle"
    >
      <DesktopFileTree
        ref="fileTreeRef"
        :adapter="adapter"
        :selected-path="context.selectedPath.value"
        :expanded-paths="context.activeExpandedPaths.value"
        @selected="handleSelected"
        @quote-file="handleFileReferenceQuote"
        @expanded-change="context.updateExpandedKeys"
      />
      <button
        type="button"
        class="desktop-file-sidebar-divider"
        :class="{ 'is-dragging': resizingFileSidebar }"
        aria-label="调整文件树宽度"
        @mousedown="startFileSidebarResize"
      />
      <DesktopPreviewPane
        ref="previewPaneRef"
        :adapter="adapter"
        :workspace-id="workspace.workspaceId"
        :entry="context.selectedEntry.value"
        :workspace-state="context.workspaceState.value"
        :confirm-before-discarding="context.settings.value?.workspace.confirmBeforeDiscardingChanges"
        @quote-selection="dispatchQuoteToWorkbench"
        @files-changed="handlePreviewFilesChanged"
        @saved="handlePreviewSaved"
        @state-change="context.updatePreviewState"
        @active-path-change="context.updateSelectedFile"
      />
    </div>
  </div>
</template>

<style scoped>
.desktop-file-sidebar-divider {
  position: relative;
  min-width: 8px;
  cursor: col-resize;
  background: transparent;
}

.desktop-file-sidebar-divider::before {
  content: '';
  position: absolute;
  top: 10px;
  bottom: 10px;
  left: 50%;
  width: 1px;
  transform: translateX(-50%);
  border-radius: 999px;
  background: transparent;
}

.desktop-file-sidebar-divider::after {
  content: '';
  position: absolute;
  top: 10px;
  bottom: 10px;
  left: 50%;
  width: 4px;
  transform: translateX(-50%);
  border-radius: 999px;
  background: transparent;
  transition: background 160ms ease;
}

.desktop-file-sidebar-divider:hover::after,
.desktop-file-sidebar-divider.is-dragging::after {
  background: var(--desktop-highlight);
}
</style>
