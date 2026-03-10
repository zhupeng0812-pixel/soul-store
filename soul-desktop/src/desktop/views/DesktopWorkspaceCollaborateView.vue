<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import DesktopAssistantPanel from '../components/DesktopAssistantPanel.vue'
import DesktopRemoteAssistantPanel from '../components/DesktopRemoteAssistantPanel.vue'
import { useDesktopWorkspaceContext } from '../workspace/context'

const context = useDesktopWorkspaceContext()
const router = useRouter()

const workspace = computed(() => context.workspace.value)

function openFileFromCollaborate(relativePath: string) {
  if (!workspace.value) return
  context.updateSelectedFile(relativePath)
  router.push(`/desktop/workspaces/${workspace.value.workspaceId}/files`)
}

function updateRemoteModel(modelFullName: string | null) {
  context.persistWorkspaceState({ preferredRemoteModel: modelFullName })
}
</script>

<template>
  <div v-if="workspace" class="flex h-full min-h-0 flex-col overflow-hidden">
    <DesktopRemoteAssistantPanel
      v-if="context.isRemoteWorkspace.value"
      class="min-h-0 flex-1"
      :workspace="workspace"
      :current-entry="context.selectedEntry.value"
      :initial-session-id="context.workspaceState.value?.lastSessionId || null"
      :initial-model-full-name="context.workspaceState.value?.preferredRemoteModel || null"
      @model-changed="updateRemoteModel"
      @session-changed="context.setLastSessionId"
    />

    <DesktopAssistantPanel
      v-else
      class="min-h-0 flex-1"
      :workspace="workspace"
      :current-entry="context.selectedEntry.value"
      :initial-session-id="context.workspaceState.value?.lastSessionId || null"
      @open-file="openFileFromCollaborate"
      @session-changed="context.setLastSessionId"
    />
  </div>
</template>
