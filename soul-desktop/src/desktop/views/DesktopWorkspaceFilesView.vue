<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useMessage } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import DesktopFileTree from '../components/DesktopFileTree.vue'
import DesktopPreviewPane from '../components/DesktopPreviewPane.vue'
import DesktopRemoteFileTree from '../components/DesktopRemoteFileTree.vue'
import DesktopRemotePreviewPane from '../components/DesktopRemotePreviewPane.vue'
import { createWorkspaceFileAdapter } from '../files/adapters'
import { useDesktopTitlebarActions } from '../titlebar'
import { useDesktopWorkspaceContext } from '../workspace/context'

const context = useDesktopWorkspaceContext()
const router = useRouter()
const message = useMessage()

const workspace = computed(() => context.workspace.value)
const adapter = computed(() =>
  workspace.value ? createWorkspaceFileAdapter(workspace.value) : null,
)
const fileTreeRef = ref<{
  refresh: () => Promise<void>
  startCreateDir: () => void
  triggerUpload: () => Promise<void>
} | null>(null)
const officeSyncStateByPath = ref<Record<string, {
  phase: string
  localPath?: string
  syncedAt?: string | null
  error?: string
}>>({})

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
      onClick: () => {
        if (workspace.value) {
          router.push(`/desktop/workspaces/${workspace.value.workspaceId}`)
        }
      },
    },
    {
      id: 'workspace-tab-files',
      label: '文件',
      emphasis: 'primary',
      onClick: () => {
        if (workspace.value) {
          router.push(`/desktop/workspaces/${workspace.value.workspaceId}/files`)
        }
      },
    },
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

function createRemoteDirectory() {
  fileTreeRef.value?.startCreateDir()
}

function uploadRemoteFiles() {
  fileTreeRef.value?.triggerUpload().catch(() => {})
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
})

onBeforeUnmount(() => {
  unsubscribeCloud?.()
  unsubscribeCloud = null
})
</script>

<template>
  <div v-if="workspace" class="flex h-full min-h-0 flex-col overflow-hidden">
    <div
      v-if="context.isRemoteWorkspace.value"
      class="grid min-h-0 flex-1 grid-cols-[260px_minmax(0,1fr)] gap-3"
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
      class="grid min-h-0 flex-1 grid-cols-[260px_minmax(0,1fr)] gap-3"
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
