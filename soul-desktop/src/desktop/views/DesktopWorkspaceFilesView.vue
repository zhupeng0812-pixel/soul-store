<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useMessage } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import DesktopFileTree from '../components/DesktopFileTree.vue'
import DesktopPreviewPane from '../components/DesktopPreviewPane.vue'
import DesktopRemoteFileTree from '../components/DesktopRemoteFileTree.vue'
import DesktopRemotePreviewPane from '../components/DesktopRemotePreviewPane.vue'
import { createWorkspaceFileAdapter } from '../files/adapters'
import { useDesktopTitlebarActions } from '../titlebar'
import { useDesktopWorkspaceContext } from '../workspace/context'
import { buildRemoteWorkspaceToolActions } from '../workspace/titlebar-actions'

const context = useDesktopWorkspaceContext()
const route = useRoute()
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
  startCreateFile?: () => void
  startCreateDir?: () => void
  startRenameSelected?: () => void
  deleteSelected?: () => void
  triggerUpload?: () => Promise<void>
} | null>(null)
const officeSyncStateByPath = ref<Record<string, {
  phase: string
  localPath?: string
  syncedAt?: string | null
  error?: string
}>>({})
let unregisterCommands: (() => void) | null = null

function isOfficeDocumentPath(targetPath: string | null | undefined) {
  return /\.(doc|docx)$/i.test(String(targetPath || ''))
}

const selectedOfficeSyncState = computed(() => {
  const relativePath = context.selectedEntry.value?.relativePath || ''
  return officeSyncStateByPath.value[relativePath] || null
})

useDesktopTitlebarActions(() => {
  if (!workspace.value) return []
  return [
    {
      id: 'workspace-tab-collaborate',
      label: '协作',
      icon: 'layout-split',
      onClick: () => {
        if (workspace.value) {
          router.push(`/desktop/workspaces/${workspace.value.workspaceId}`)
        }
      },
    },
    {
      id: 'workspace-tab-files',
      label: '文件',
      icon: 'layout-browser',
      emphasis: 'primary',
      onClick: () => {
        if (workspace.value) {
          router.push(`/desktop/workspaces/${workspace.value.workspaceId}/files`)
        }
      },
    },
    ...buildRemoteWorkspaceToolActions(workspace.value, route.name ? String(route.name) : null, router),
  ]
})

async function handleSelected(entry: Parameters<typeof context.updateSelectedEntry>[0]) {
  context.updateSelectedEntry(entry)
  if (
    !context.isRemoteWorkspace.value ||
    !workspace.value?.remoteInstanceId ||
    !entry ||
    entry.isDir ||
    !isOfficeDocumentPath(entry.relativePath)
  ) {
    return
  }
  try {
    const session = await desktopApi.cloud.openOfficeDocument(
      workspace.value.remoteInstanceId,
      entry.relativePath,
    )
    officeSyncStateByPath.value = {
      ...officeSyncStateByPath.value,
      [entry.relativePath]: {
        phase: 'opened',
        localPath: session.localPath,
      },
    }
  } catch (error) {
    message.error(error instanceof Error ? error.message : '打开 ONLYOFFICE 失败')
  }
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

function refreshRemoteFiles() {
  fileTreeRef.value?.refresh().catch(() => {})
}

function focusFileTree() {
  fileTreeRef.value?.focusTree?.()
}

function createRemoteFile() {
  fileTreeRef.value?.startCreateFile?.()
}

function createRemoteDirectory() {
  fileTreeRef.value?.startCreateDir?.()
}

function renameSelectedEntry() {
  fileTreeRef.value?.startRenameSelected?.()
}

function deleteSelectedEntry() {
  fileTreeRef.value?.deleteSelected?.()
}

function uploadRemoteFiles() {
  const uploadTask = fileTreeRef.value?.triggerUpload?.()
  uploadTask?.catch(() => {})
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
        await fileTreeRef.value?.refresh()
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
  unsubscribeCloud?.()
  unsubscribeCloud = null
  unregisterCommands?.()
  unregisterCommands = null
})
</script>

<template>
  <div v-if="workspace" class="flex h-full min-h-0 flex-col overflow-hidden">
    <div
      v-if="context.isRemoteWorkspace.value"
      class="grid min-h-0 flex-1 grid-cols-[224px_minmax(0,1fr)] gap-1.5"
    >
      <DesktopRemoteFileTree
        ref="fileTreeRef"
        :instance-id="workspace.remoteInstanceId || ''"
        :selected-path="context.selectedPath.value"
        :bridge-connected="context.remoteWorkspaceSummary.value?.bridgeConnected"
        @selected="handleSelected"
      />
      <DesktopRemotePreviewPane
        :instance-id="workspace.remoteInstanceId || ''"
        :entry="context.selectedEntry.value"
        :bridge-connected="context.remoteWorkspaceSummary.value?.bridgeConnected"
        :office-sync-state="selectedOfficeSyncState"
        :on-open-office-document="
          () => {
            const entry = context.selectedEntry.value
            if (entry) {
              handleSelected(entry)
            }
          }
        "
        :on-refresh-files="refreshRemoteFiles"
        :on-create-directory="createRemoteDirectory"
        :on-upload-files="uploadRemoteFiles"
        @saved="handlePreviewSaved"
      />
    </div>

    <div
      v-else-if="adapter"
      class="grid min-h-0 flex-1 grid-cols-[224px_minmax(0,1fr)] gap-1.5"
    >
      <DesktopFileTree
        ref="fileTreeRef"
        :adapter="adapter"
        :selected-path="context.selectedPath.value"
        :expanded-paths="context.activeExpandedPaths.value"
        @selected="handleSelected"
        @expanded-change="context.updateExpandedKeys"
      />
      <DesktopPreviewPane
        :adapter="adapter"
        :entry="context.selectedEntry.value"
        :workspace-state="context.workspaceState.value"
        :confirm-before-discarding="context.settings.value?.workspace.confirmBeforeDiscardingChanges"
        @saved="handlePreviewSaved"
        @state-change="context.updatePreviewState"
        @active-path-change="context.updateSelectedFile"
      />
    </div>
  </div>
</template>
