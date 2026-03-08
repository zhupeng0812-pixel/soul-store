<script setup lang="ts">
import { onMounted, ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NEmpty, NSpin, NTag, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopAssistantPanel from '../components/DesktopAssistantPanel.vue'
import DesktopFileTree from '../components/DesktopFileTree.vue'
import DesktopPreviewPane from '../components/DesktopPreviewPane.vue'
import DesktopRemoteAssistantPanel from '../components/DesktopRemoteAssistantPanel.vue'
import DesktopRemoteFileTree from '../components/DesktopRemoteFileTree.vue'
import DesktopRemotePreviewPane from '../components/DesktopRemotePreviewPane.vue'
import type { DesktopFileEntry, DesktopWorkspace } from '../types'

const route = useRoute()
const router = useRouter()
const message = useMessage()

const workspace = ref<DesktopWorkspace | null>(null)
const selectedEntry = ref<DesktopFileEntry | null>(null)
const loading = ref(true)
const fileTreeRef = ref<InstanceType<typeof DesktopFileTree> | null>(null)
const remoteFileTreeRef = ref<InstanceType<typeof DesktopRemoteFileTree> | null>(null)

const workspaceId = computed(() => String(route.params.workspaceId || ''))
const isLocalWorkspace = computed(() => !!workspace.value?.localRootPath)
const isRemoteWorkspace = computed(() => workspace.value?.workspaceType === 'remote_shell')
const canUpgradeToLocalShell = computed(() => workspace.value?.workspaceType === 'local_temp')
const canCloneWorkspace = computed(() => workspace.value?.workspaceType === 'local_shell')

async function loadWorkspace() {
  loading.value = true
  try {
    workspace.value = await desktopApi.workspaces.get(workspaceId.value)
    if (workspace.value) {
      await desktopApi.workspaces.touch(workspace.value.workspaceId)
    }
  } finally {
    loading.value = false
  }
}

function defaultSiblingPath(filename: string) {
  if (!selectedEntry.value?.relativePath) return filename
  const parts = selectedEntry.value.relativePath.split('/')
  parts.pop()
  return [...parts, filename].filter(Boolean).join('/')
}

async function createFile() {
  if (!workspace.value) return
  const relativePath = window.prompt('输入新文件路径', defaultSiblingPath('untitled.md'))?.trim()
  if (!relativePath) return
  if (isRemoteWorkspace.value && workspace.value.remoteInstanceId) {
    await desktopApi.cloud.writeFile(workspace.value.remoteInstanceId, relativePath, '')
    await remoteFileTreeRef.value?.refresh()
  } else {
    await desktopApi.files.write(workspace.value.workspaceId, relativePath, '')
    await fileTreeRef.value?.refresh()
  }
  message.success('文件已创建')
}

async function createDirectory() {
  if (!workspace.value) return
  const relativePath = window.prompt('输入新目录路径', defaultSiblingPath('new-folder'))?.trim()
  if (!relativePath) return
  if (isRemoteWorkspace.value && workspace.value.remoteInstanceId) {
    await desktopApi.cloud.mkdir(workspace.value.remoteInstanceId, relativePath)
    await remoteFileTreeRef.value?.refresh()
  } else {
    await desktopApi.files.mkdir(workspace.value.workspaceId, relativePath)
    await fileTreeRef.value?.refresh()
  }
  message.success('目录已创建')
}

async function renameSelected() {
  if (!workspace.value || !selectedEntry.value) return
  const nextPath = window.prompt('输入新的路径', selectedEntry.value.relativePath)?.trim()
  if (!nextPath || nextPath === selectedEntry.value.relativePath) return
  if (isRemoteWorkspace.value && workspace.value.remoteInstanceId) {
    await desktopApi.cloud.renameFile(
      workspace.value.remoteInstanceId,
      selectedEntry.value.relativePath,
      nextPath,
    )
    await remoteFileTreeRef.value?.refresh()
  } else {
    await desktopApi.files.rename(workspace.value.workspaceId, selectedEntry.value.relativePath, nextPath)
    await fileTreeRef.value?.refresh()
  }
  message.success('已重命名')
  selectedEntry.value = null
}

async function deleteSelected() {
  if (!workspace.value || !selectedEntry.value) return
  if (!window.confirm(`确认删除 ${selectedEntry.value.name}？该操作会移动到工作区回收区。`)) return
  if (isRemoteWorkspace.value && workspace.value.remoteInstanceId) {
    await desktopApi.cloud.deleteFile(workspace.value.remoteInstanceId, selectedEntry.value.relativePath)
    await remoteFileTreeRef.value?.refresh()
    message.success('远程文件已删除')
  } else {
    await desktopApi.files.delete(workspace.value.workspaceId, selectedEntry.value.relativePath)
    await fileTreeRef.value?.refresh()
    message.success('已移动到回收区')
  }
  selectedEntry.value = null
}

async function openSelectedExternally() {
  if (!workspace.value || !selectedEntry.value) return
  if (isRemoteWorkspace.value) {
    const targetDir = await desktopApi.app.selectDirectory()
    if (!targetDir || !workspace.value.remoteInstanceId) return
    const result = await desktopApi.cloud.downloadFile(
      workspace.value.remoteInstanceId,
      selectedEntry.value.relativePath,
      targetDir,
    )
    await desktopApi.app.openPath(result.savedTo)
    return
  }
  const file = await desktopApi.files.read(workspace.value.workspaceId, selectedEntry.value.relativePath)
  if (file.absolutePath) {
    await desktopApi.app.openPath(file.absolutePath)
  }
}

async function revealSelected() {
  if (!workspace.value || !selectedEntry.value) return
  if (isRemoteWorkspace.value) {
    const targetDir = await desktopApi.app.selectDirectory()
    if (!targetDir || !workspace.value.remoteInstanceId) return
    const result = await desktopApi.cloud.downloadFile(
      workspace.value.remoteInstanceId,
      selectedEntry.value.relativePath,
      targetDir,
    )
    await desktopApi.app.revealPath(result.savedTo)
    return
  }
  const file = await desktopApi.files.read(workspace.value.workspaceId, selectedEntry.value.relativePath)
  if (file.absolutePath) {
    await desktopApi.app.revealPath(file.absolutePath)
  }
}

async function upgradeToLocalShell() {
  if (!workspace.value || !canUpgradeToLocalShell.value) return
  const shellName = window.prompt('输入本地 Shell 名称', `${workspace.value.name} Assistant`)?.trim()
  if (!shellName) return
  const shellDescription = window.prompt('输入本地 Shell 描述', '长期使用的有记忆工作区')?.trim() || ''
  workspace.value = await desktopApi.workspaces.upgradeToLocalShell(workspace.value.workspaceId, {
    shellName,
    shellDescription,
    memoryPolicy: 'local_persistent',
  })
  message.success('已升级为本地 Shell 工作区')
}

async function cloneWorkspace() {
  if (!workspace.value || !canCloneWorkspace.value) return
  const targetRootPath = await desktopApi.app.selectDirectory()
  if (!targetRootPath) return
  const name = window.prompt('克隆后的工作区名称', `${workspace.value.name} Copy`)?.trim()
  if (!name) return
  const clone = await desktopApi.workspaces.cloneToLocalTemp(workspace.value.workspaceId, {
    targetRootPath,
    name,
    shellName: null,
  })
  message.success('已克隆为本地临时工作区')
  await router.push(`/desktop/workspaces/${clone.workspaceId}`)
}

onMounted(loadWorkspace)
</script>

<template>
  <NSpin :show="loading">
    <div v-if="workspace" class="space-y-4">
      <div class="rounded-[2rem] border border-stone-200 bg-white px-6 py-5 shadow-sm">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div class="flex items-center gap-2">
              <div class="text-2xl font-semibold">{{ workspace.name }}</div>
              <NTag size="small" type="info">{{ workspace.workspaceType }}</NTag>
            </div>
            <div class="mt-2 text-sm text-stone-500">
              {{ workspace.localRootPath || workspace.remoteInstanceId || '未绑定路径' }}
            </div>
          </div>
          <div class="flex flex-wrap gap-2">
            <NButton type="primary" strong :disabled="!isLocalWorkspace" @click="createFile">新建文件</NButton>
            <NButton tertiary :disabled="!isLocalWorkspace" @click="createDirectory">新建目录</NButton>
            <NButton tertiary v-if="canUpgradeToLocalShell" @click="upgradeToLocalShell">注册为本地 Shell</NButton>
            <NButton tertiary v-if="canCloneWorkspace" @click="cloneWorkspace">克隆为临时工作区</NButton>
            <NButton tertiary :disabled="!selectedEntry" @click="renameSelected">重命名</NButton>
            <NButton tertiary :disabled="!selectedEntry" @click="deleteSelected">删除</NButton>
            <NButton tertiary :disabled="!selectedEntry" @click="openSelectedExternally">外部打开</NButton>
            <NButton tertiary :disabled="!selectedEntry" @click="revealSelected">显示位置</NButton>
          </div>
        </div>
      </div>

      <div v-if="isLocalWorkspace" class="grid h-[76vh] grid-cols-[280px_minmax(0,1fr)_320px] gap-4">
        <DesktopFileTree ref="fileTreeRef" :workspace-id="workspace.workspaceId" @selected="selectedEntry = $event" />
        <DesktopPreviewPane :workspace-id="workspace.workspaceId" :entry="selectedEntry" @saved="fileTreeRef?.refresh()" />
        <DesktopAssistantPanel
          :workspace="workspace"
          :current-entry="selectedEntry"
          @artifact-saved="fileTreeRef?.refresh()"
        />
      </div>

      <div v-else class="grid h-[76vh] grid-cols-[280px_minmax(0,1fr)_320px] gap-4">
        <DesktopRemoteFileTree
          ref="remoteFileTreeRef"
          :instance-id="workspace.remoteInstanceId || ''"
          @selected="selectedEntry = $event"
        />
        <DesktopRemotePreviewPane
          :instance-id="workspace.remoteInstanceId || ''"
          :entry="selectedEntry"
          @saved="remoteFileTreeRef?.refresh()"
        />
        <DesktopRemoteAssistantPanel
          :workspace="workspace"
          :current-entry="selectedEntry"
        />
      </div>
    </div>

    <NEmpty v-else description="工作区不存在或已被移除" />
  </NSpin>
</template>
