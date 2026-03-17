<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { useDesktopCommands } from '../commands/command-context'
import {
  DESKTOP_WORKSPACE_SESSION_REQUEST,
  type DesktopWorkspaceSessionRequestDetail,
} from '../commands/command-events'
import DesktopAssistantPanel from '../components/DesktopAssistantPanel.vue'
import DesktopRemoteAssistantPanel from '../components/DesktopRemoteAssistantPanel.vue'
import type { DesktopFileEntry } from '../types'
import { useDesktopTitlebarActions } from '../titlebar'
import { useDesktopWorkspaceContext } from '../workspace/context'

const context = useDesktopWorkspaceContext()
const router = useRouter()
const desktopCommands = useDesktopCommands()

const workspace = computed(() => context.workspace.value)
const assistantPanelRef = ref<{
  focusComposer: () => void
  submitCurrentMessage: () => Promise<void> | void
  startNewSession: () => Promise<void> | void
  refresh: () => Promise<void>
  openSession: (sessionId: string | null) => Promise<void> | void
} | null>(null)
let unregisterCommands: (() => void) | null = null

useDesktopTitlebarActions(() => {
  if (!workspace.value) return []
  return [
    {
      id: 'workspace-tab-collaborate',
      label: '协作',
      icon: 'layout-split',
      emphasis: 'primary',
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
      onClick: () => {
        if (workspace.value) {
          router.push(`/desktop/workspaces/${workspace.value.workspaceId}/files`)
        }
      },
    },
  ]
})

function openFileFromCollaborate(relativePath: string) {
  if (!workspace.value) return
  const normalizedPath = String(relativePath || '').replace(/^\/+/, '')
  if (!normalizedPath) return
  const name = normalizedPath.split('/').filter(Boolean).pop() || normalizedPath
  const existingTabs = context.workspaceState.value?.openTabs || []
  const nextOpenTabs = existingTabs.includes(normalizedPath)
    ? existingTabs
    : [...existingTabs, normalizedPath]
  const nextEntry: DesktopFileEntry = {
    key: normalizedPath,
    name,
    relativePath: normalizedPath,
    isDir: false,
    size: 0,
    updatedAt: '',
    previewKind: inferPreviewKind(name),
  }
  context.persistWorkspaceState({
    selectedFile: normalizedPath,
    activeTab: normalizedPath,
    openTabs: nextOpenTabs,
  })
  context.updateSelectedEntry(nextEntry)
  router.push(`/desktop/workspaces/${workspace.value.workspaceId}/files`)
}

function updateRemoteModel(modelFullName: string | null) {
  context.persistWorkspaceState({ preferredRemoteModel: modelFullName })
}

function handleWorkspaceSessionRequest(event: Event) {
  const detail = (event as CustomEvent<DesktopWorkspaceSessionRequestDetail>).detail
  if (!workspace.value || detail?.workspaceId !== workspace.value.workspaceId) return
  void assistantPanelRef.value?.openSession(detail.sessionId)
}

function inferPreviewKind(name: string) {
  const lower = String(name || '').toLowerCase()
  if (lower.endsWith('.md') || lower.endsWith('.markdown')) return 'markdown'
  if (lower.endsWith('.json')) return 'json'
  if (lower.endsWith('.csv') || lower.endsWith('.tsv')) return 'csv'
  if (lower.endsWith('.pdf')) return 'pdf'
  if (/\.(png|jpg|jpeg|webp|gif|svg)$/i.test(lower)) return 'image'
  if (/\.(txt|txet|js|ts|tsx|jsx|py|java|go|rs|css|html|xml|ini|toml|sql|sh|bat|yaml|yml)$/i.test(lower)) {
    return 'text'
  }
  return 'binary'
}

onMounted(() => {
  unregisterCommands = desktopCommands.registerCommands([
    {
      id: 'workspace.focus-composer',
      title: '聚焦协作输入框',
      description: '将焦点切到当前工作区协作输入区',
      scope: 'workspace',
      defaultShortcut: 'Mod+Shift+L',
      when: ({ routeName }) => routeName === 'DesktopWorkspace' && Boolean(assistantPanelRef.value),
      run: () => {
        assistantPanelRef.value?.focusComposer()
      },
    },
    {
      id: 'workspace.send-message',
      title: '发送当前消息',
      description: '发送当前协作区输入内容',
      scope: 'workspace',
      defaultShortcut: 'Mod+Enter',
      when: ({ routeName }) => routeName === 'DesktopWorkspace' && Boolean(assistantPanelRef.value),
      run: async () => {
        await assistantPanelRef.value?.submitCurrentMessage()
      },
    },
    {
      id: 'workspace.start-session',
      title: '开始新任务',
      description: '创建或切换到新的任务',
      scope: 'workspace',
      when: ({ routeName }) => routeName === 'DesktopWorkspace' && Boolean(assistantPanelRef.value),
      run: async () => {
        await assistantPanelRef.value?.startNewSession()
      },
    },
    {
      id: 'workspace.refresh-collaborate-view',
      title: '刷新协作区',
      description: '刷新当前协作区任务和消息状态',
      scope: 'workspace',
      defaultShortcut: 'F5',
      when: ({ routeName, isTextInput }) =>
        routeName === 'DesktopWorkspace' && !isTextInput && Boolean(assistantPanelRef.value),
      run: async () => {
        await assistantPanelRef.value?.refresh()
      },
    },
  ])
  window.addEventListener(DESKTOP_WORKSPACE_SESSION_REQUEST, handleWorkspaceSessionRequest)
})

onBeforeUnmount(() => {
  unregisterCommands?.()
  unregisterCommands = null
  window.removeEventListener(DESKTOP_WORKSPACE_SESSION_REQUEST, handleWorkspaceSessionRequest)
})
</script>

<template>
  <div v-if="workspace" class="flex h-full min-h-0 flex-col overflow-hidden">
    <DesktopRemoteAssistantPanel
      v-if="context.isRemoteWorkspace.value"
      ref="assistantPanelRef"
      class="min-h-0 flex-1"
      :workspace="workspace"
      :current-entry="context.selectedEntry.value"
      :initial-session-id="context.workspaceState.value?.lastSessionId || null"
      :initial-model-full-name="context.workspaceState.value?.preferredRemoteModel || null"
      @open-file="openFileFromCollaborate"
      @model-changed="updateRemoteModel"
      @session-changed="context.setLastSessionId"
    />

    <DesktopAssistantPanel
      v-else
      ref="assistantPanelRef"
      class="min-h-0 flex-1"
      :workspace="workspace"
      :current-entry="context.selectedEntry.value"
      :initial-session-id="context.workspaceState.value?.lastSessionId || null"
      @open-file="openFileFromCollaborate"
      @session-changed="context.setLastSessionId"
    />
  </div>
</template>
