<script setup lang="ts">
import { computed, ref } from 'vue'

import DesktopFileTree from '../components/DesktopFileTree.vue'
import DesktopPreviewPane from '../components/DesktopPreviewPane.vue'
import DesktopRemoteFileTree from '../components/DesktopRemoteFileTree.vue'
import DesktopRemotePreviewPane from '../components/DesktopRemotePreviewPane.vue'
import { createWorkspaceFileAdapter } from '../files/adapters'
import { useDesktopWorkspaceContext } from '../workspace/context'

const context = useDesktopWorkspaceContext()

const workspace = computed(() => context.workspace.value)
const adapter = computed(() =>
  workspace.value ? createWorkspaceFileAdapter(workspace.value) : null,
)
const fileTreeRef = ref<{ refresh: () => Promise<void> } | null>(null)

function handleSelected(entry: Parameters<typeof context.updateSelectedEntry>[0]) {
  context.updateSelectedEntry(entry)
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
