<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NEmpty,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NSelect,
  NSpin,
  NTag,
  useMessage,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopAssistantPanel from '../components/DesktopAssistantPanel.vue'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopFileTree from '../components/DesktopFileTree.vue'
import DesktopPreviewPane from '../components/DesktopPreviewPane.vue'
import DesktopRemoteAssistantPanel from '../components/DesktopRemoteAssistantPanel.vue'
import DesktopRemoteFileTree from '../components/DesktopRemoteFileTree.vue'
import DesktopRemotePreviewPane from '../components/DesktopRemotePreviewPane.vue'
import { createWorkspaceFileAdapter } from '../files/adapters'
import type {
  DesktopFileEntry,
  DesktopRemoteWorkspaceSummary,
  DesktopSettings,
  DesktopWorkspace,
  DesktopWorkspaceViewState,
} from '../types'
import {
  deriveRemoteUploadDir,
  isFatalRemoteWorkspaceError,
} from '../utils/remote-workspace.mjs'

const route = useRoute()
const router = useRouter()
const message = useMessage()

const workspace = ref<DesktopWorkspace | null>(null)
const workspaceState = ref<DesktopWorkspaceViewState | null>(null)
const settings = ref<DesktopSettings | null>(null)
const selectedEntry = ref<DesktopFileEntry | null>(null)
const selectedPath = ref<string | null>(null)
const loading = ref(true)
const refreshingRemote = ref(false)
const fileTreeRef = ref<{ refresh: () => Promise<void> } | null>(null)
const remoteWorkspaceSummary = ref<DesktopRemoteWorkspaceSummary | null>(null)
const remoteFatalError = ref<string | null>(null)
const remoteWarning = ref<string | null>(null)
const restartingRemoteWorkspace = ref(false)
const deletingRemoteWorkspace = ref(false)
const deleteRemoteWorkspaceVisible = ref(false)

const renameWorkspaceVisible = ref(false)
const workspaceDeleteVisible = ref(false)
const fileDialogVisible = ref(false)
const fileDeleteVisible = ref(false)
const upgradeShellVisible = ref(false)
const cloneWorkspaceVisible = ref(false)
const fileDialogMode = ref<'create_file' | 'create_dir' | 'rename'>('create_file')
const workspaceForm = ref({
  name: '',
})
const fileForm = ref({
  relativePath: '',
})
const upgradeShellForm = ref({
  shellName: '',
  shellDescription: '',
  memoryPolicy: 'local_persistent',
})
const cloneWorkspaceForm = ref({
  name: '',
  targetRootPath: '',
})

let persistTimer: ReturnType<typeof setTimeout> | null = null

const workspaceId = computed(() => String(route.params.workspaceId || ''))
const adapter = computed(() => (workspace.value ? createWorkspaceFileAdapter(workspace.value) : null))
const isRemoteWorkspace = computed(() => workspace.value?.workspaceType === 'remote_shell')
const remoteBridgeOffline = computed(() => remoteWorkspaceSummary.value?.bridgeConnected === false)
const canManageFiles = computed(() => Boolean(workspace.value && adapter.value && !remoteFatalError.value))
const canRenameWorkspace = computed(() => workspace.value?.workspaceType !== 'remote_shell')
const activeExpandedPaths = computed(() => workspaceState.value?.expandedKeys || [])

function defaultSiblingPath(filename: string) {
  if (!selectedEntry.value?.relativePath) return filename
  const parts = selectedEntry.value.relativePath.split('/')
  if (!selectedEntry.value.isDir) {
    parts.pop()
  }
  return [...parts, filename].filter(Boolean).join('/')
}

function basename(targetPath: string) {
  return targetPath.split(/[\\/]/).filter(Boolean).pop() || '新工作区'
}

function queuePersistWorkspaceState(patch: Partial<DesktopWorkspaceViewState>) {
  if (!workspace.value) return
  workspaceState.value = {
    workspaceId: workspace.value.workspaceId,
    selectedFile: workspaceState.value?.selectedFile || null,
    expandedKeys: workspaceState.value?.expandedKeys || [],
    openTabs: workspaceState.value?.openTabs || [],
    activeTab: workspaceState.value?.activeTab || null,
    lastSessionId: workspaceState.value?.lastSessionId || null,
    updatedAt: new Date().toISOString(),
    ...workspaceState.value,
    ...patch,
  }
  if (persistTimer) {
    clearTimeout(persistTimer)
  }
  persistTimer = setTimeout(() => {
    desktopApi.workspaceView.updateState(workspace.value!.workspaceId, workspaceState.value || {}).catch(() => {})
  }, 120)
}

async function loadWorkspace() {
  loading.value = true
  try {
    const [nextWorkspace, nextSettings] = await Promise.all([
      desktopApi.workspaces.get(workspaceId.value),
      desktopApi.settings.get(),
    ])
    workspace.value = nextWorkspace
    settings.value = nextSettings
    if (!workspace.value) {
      return
    }
    remoteWorkspaceSummary.value = null
    remoteFatalError.value = null
    remoteWarning.value = null

    if (workspace.value.workspaceType === 'remote_shell' && workspace.value.remoteInstanceId) {
      const cloudSession = await desktopApi.cloud.getSession()
      if (cloudSession.loggedIn) {
        try {
          const summaries = await desktopApi.cloud.listRemoteWorkspaces()
          const matched =
            summaries.find(
              (item) => item.workspace.remoteInstanceId === workspace.value?.remoteInstanceId,
            ) || null
          if (!matched) {
            remoteFatalError.value = '远程资源不存在或当前账号不可见'
          } else {
            remoteWorkspaceSummary.value = matched
            workspace.value = matched.workspace
          }
        } catch (error) {
          const detail = error instanceof Error ? error.message : '远程工作区校验失败'
          if (isFatalRemoteWorkspaceError(detail)) {
            remoteFatalError.value = detail
          } else {
            remoteWarning.value = detail
          }
        }
      }
    }
    await desktopApi.workspaces.touch(workspace.value.workspaceId)
    workspaceState.value = await desktopApi.workspaceView.getState(workspace.value.workspaceId)
    selectedPath.value = workspaceState.value.selectedFile
    workspaceForm.value.name = workspace.value.name
  } finally {
    loading.value = false
  }
}

function openFileDialog(mode: 'create_file' | 'create_dir' | 'rename') {
  fileDialogMode.value = mode
  if (mode === 'create_file') {
    fileForm.value.relativePath = defaultSiblingPath('untitled.md')
  } else if (mode === 'create_dir') {
    fileForm.value.relativePath = defaultSiblingPath('new-folder')
  } else {
    fileForm.value.relativePath = selectedEntry.value?.relativePath || ''
  }
  fileDialogVisible.value = true
}

async function submitFileDialog() {
  if (!adapter.value || !fileForm.value.relativePath.trim()) {
    return
  }
  const targetPath = fileForm.value.relativePath.trim()
  if (fileDialogMode.value === 'create_file') {
    await adapter.value.write(targetPath, '')
    message.success('文件已创建')
  } else if (fileDialogMode.value === 'create_dir') {
    await adapter.value.mkdir(targetPath)
    message.success('目录已创建')
  } else if (selectedEntry.value) {
    await adapter.value.rename(selectedEntry.value.relativePath, targetPath)
    message.success('已重命名')
  }
  fileDialogVisible.value = false
  await fileTreeRef.value?.refresh()
  selectedPath.value = targetPath
  queuePersistWorkspaceState({ selectedFile: targetPath })
}

async function refreshRemoteWorkspace() {
  if (!workspace.value?.remoteInstanceId) return
  refreshingRemote.value = true
  try {
    const summaries = await desktopApi.cloud.listRemoteWorkspaces()
    const matched =
      summaries.find((item) => item.workspace.remoteInstanceId === workspace.value?.remoteInstanceId) ||
      null
    remoteWorkspaceSummary.value = matched
    remoteFatalError.value = matched ? null : '远程资源不存在或当前账号不可见'
    remoteWarning.value = null
    if (matched) {
      workspace.value = matched.workspace
      await fileTreeRef.value?.refresh()
    }
  } catch (error) {
    const detail = error instanceof Error ? error.message : '刷新远程工作区失败'
    if (isFatalRemoteWorkspaceError(detail)) {
      remoteFatalError.value = detail
    } else {
      remoteWarning.value = detail
    }
  } finally {
    refreshingRemote.value = false
  }
}

async function restartCurrentRemoteWorkspace() {
  if (!workspace.value?.remoteInstanceId) return
  restartingRemoteWorkspace.value = true
  try {
    const nextSummary = await desktopApi.cloud.restartRemoteWorkspace(workspace.value.remoteInstanceId)
    remoteWorkspaceSummary.value = nextSummary
    workspace.value = nextSummary.workspace
    message.success('远程实例已提交重启')
    await refreshRemoteWorkspace()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '重启远程实例失败')
  } finally {
    restartingRemoteWorkspace.value = false
  }
}

async function removeCurrentRemoteWorkspace() {
  if (!workspace.value?.remoteInstanceId) return
  deletingRemoteWorkspace.value = true
  try {
    await desktopApi.cloud.deleteRemoteWorkspace(workspace.value.remoteInstanceId)
    deleteRemoteWorkspaceVisible.value = false
    message.success('远程实例已删除')
    router.push('/desktop/workspaces')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '删除远程实例失败')
  } finally {
    deletingRemoteWorkspace.value = false
  }
}

async function uploadToRemoteWorkspace() {
  if (!workspace.value?.remoteInstanceId) return
  if (remoteBridgeOffline.value) {
    message.warning('远程实例当前离线，请先刷新远程状态或重启实例')
    return
  }
  const localPaths = await desktopApi.app.selectFiles()
  if (!localPaths.length) return
  const targetDir = deriveRemoteUploadDir(selectedEntry.value, workspace.value.remoteRootPath || '')
  const result = await desktopApi.cloud.uploadFiles(workspace.value.remoteInstanceId, localPaths, targetDir)
  message.success(`已上传 ${result.uploaded.length} 个文件到远程工作区`)
  await fileTreeRef.value?.refresh()
  if (result.uploaded[0]) {
    selectedPath.value = result.uploaded[0]
    queuePersistWorkspaceState({ selectedFile: result.uploaded[0] })
  }
}

async function deleteSelected() {
  if (!adapter.value || !selectedEntry.value) return
  await adapter.value.delete(selectedEntry.value.relativePath)
  fileDeleteVisible.value = false
  message.success(workspace.value?.workspaceType === 'remote_shell' ? '远程文件已删除' : '已移动到工作区回收区')
  selectedEntry.value = null
  selectedPath.value = null
  queuePersistWorkspaceState({ selectedFile: null })
  await fileTreeRef.value?.refresh()
}

async function renameWorkspace() {
  if (!workspace.value || !workspaceForm.value.name.trim()) return
  workspace.value = await desktopApi.workspaces.update(workspace.value.workspaceId, {
    name: workspaceForm.value.name.trim(),
  })
  renameWorkspaceVisible.value = false
  message.success('工作区名称已更新')
}

function openUpgradeShellModal() {
  if (!workspace.value) return
  upgradeShellForm.value = {
    shellName: workspace.value.shellName || `${workspace.value.name} Assistant`,
    shellDescription: workspace.value.shellDescription || '',
    memoryPolicy: workspace.value.memoryPolicy === 'none' ? 'local_persistent' : workspace.value.memoryPolicy,
  }
  upgradeShellVisible.value = true
}

async function submitUpgradeShell() {
  if (!workspace.value || !upgradeShellForm.value.shellName.trim()) return
  workspace.value = await desktopApi.workspaces.upgradeToLocalShell(workspace.value.workspaceId, {
    shellName: upgradeShellForm.value.shellName.trim(),
    shellDescription: upgradeShellForm.value.shellDescription.trim(),
    memoryPolicy: upgradeShellForm.value.memoryPolicy,
  })
  upgradeShellVisible.value = false
  message.success('已升级为本地 Shell 工作区')
}

async function pickCloneDirectory() {
  const selected = await desktopApi.app.selectDirectory()
  if (!selected) return
  cloneWorkspaceForm.value.targetRootPath = selected
  if (!cloneWorkspaceForm.value.name) {
    cloneWorkspaceForm.value.name = `${basename(selected)} 副本`
  }
}

function openCloneWorkspaceModal() {
  if (!workspace.value) return
  cloneWorkspaceForm.value = {
    name: `${workspace.value.name} 副本`,
    targetRootPath: '',
  }
  cloneWorkspaceVisible.value = true
}

async function submitCloneWorkspace() {
  if (!workspace.value || !cloneWorkspaceForm.value.name.trim() || !cloneWorkspaceForm.value.targetRootPath.trim()) {
    message.error('请填写副本名称并选择克隆目录')
    return
  }
  const cloned = await desktopApi.workspaces.cloneToLocalTemp(workspace.value.workspaceId, {
    name: cloneWorkspaceForm.value.name.trim(),
    targetRootPath: cloneWorkspaceForm.value.targetRootPath.trim(),
    shellName: null,
  })
  cloneWorkspaceVisible.value = false
  message.success('已克隆为本地临时工作区')
  router.push(`/desktop/workspaces/${cloned.workspaceId}`)
}

async function removeWorkspace() {
  if (!workspace.value) return
  await desktopApi.workspaces.delete(workspace.value.workspaceId)
  message.success('工作区已移除')
  router.push('/desktop/workspaces')
}

function handleSelected(entry: DesktopFileEntry | null) {
  selectedEntry.value = entry
  if (entry && !entry.isDir) {
    selectedPath.value = entry.relativePath
    queuePersistWorkspaceState({ selectedFile: entry.relativePath })
  }
}

function handleExpandedChange(keys: string[]) {
  queuePersistWorkspaceState({ expandedKeys: keys })
}

function handlePreviewStateChange(patch: Partial<DesktopWorkspaceViewState>) {
  queuePersistWorkspaceState(patch)
}

function handleActivePathChange(filePath: string | null) {
  selectedPath.value = filePath
  queuePersistWorkspaceState({ selectedFile: filePath })
}

async function openWorkspaceFile(relativePath: string) {
  selectedPath.value = relativePath
  queuePersistWorkspaceState({ selectedFile: relativePath })
  await fileTreeRef.value?.refresh()
}

function handleArtifactSaved() {
  fileTreeRef.value?.refresh().catch(() => {})
  if (selectedEntry.value) {
    selectedEntry.value = {
      ...selectedEntry.value,
      updatedAt: new Date().toISOString(),
    }
  }
}

function handleRemoteFilesChanged() {
  fileTreeRef.value?.refresh().catch(() => {})
}

function handleSessionChanged(sessionId: string | null) {
  queuePersistWorkspaceState({ lastSessionId: sessionId })
}

onMounted(() => {
  loadWorkspace().catch(() => {})
})
</script>

<template>
  <NSpin :show="loading" class="block h-full">
    <div v-if="workspace && adapter" class="desktop-page h-full overflow-hidden">
      <!-- 紧凑工作区工具栏 -->
      <div class="desktop-panel shrink-0 flex flex-wrap items-center gap-2 px-3.5 py-2.5">
        <!-- 工作区标题与状态标签 -->
        <div class="flex min-w-0 flex-1 items-center gap-2">
          <div class="min-w-0">
            <div class="flex items-center gap-1.5">
              <span class="truncate text-[15px] font-semibold tracking-tight">{{ workspace.name }}</span>
              <NTag size="small" :type="workspace.workspaceType === 'remote_shell' ? 'info' : 'success'" :bordered="false">
                {{ workspace.workspaceType === 'local_temp' ? '临时' : workspace.workspaceType === 'local_shell' ? 'Shell' : '远程' }}
              </NTag>
              <NTag
                v-if="isRemoteWorkspace && remoteWorkspaceSummary"
                size="small"
                :type="remoteWorkspaceSummary.bridgeConnected ? 'success' : 'warning'"
                :bordered="false"
              >
                {{ remoteWorkspaceSummary.bridgeConnected ? '已连接' : '离线' }}
              </NTag>
              <NTag
                v-if="workspace.workspaceType === 'local_shell' && workspace.shellName"
                size="small"
                type="warning"
                :bordered="false"
              >
                {{ workspace.shellName }}
              </NTag>
            </div>
            <div class="mt-0.5 flex items-center gap-2 text-[11px] text-[var(--desktop-muted)]">
              <span class="max-w-[280px] truncate">{{ workspace.localRootPath || workspace.remoteInstanceId || '未绑定' }}</span>
              <template v-if="isRemoteWorkspace && remoteWorkspaceSummary?.deployStatus">
                <span class="opacity-50">·</span>
                <span>{{ remoteWorkspaceSummary.deployStatus }}</span>
              </template>
            </div>
          </div>
        </div>

        <!-- 文件操作按钮组 -->
        <div class="flex shrink-0 flex-wrap items-center gap-1.5">
          <!-- 本地文件操作 -->
          <template v-if="canManageFiles && !isRemoteWorkspace">
            <NButton size="small" type="primary" strong class="desktop-elevated-button" @click="openFileDialog('create_file')">
              新建文件
            </NButton>
            <NButton size="small" tertiary @click="openFileDialog('create_dir')">新建目录</NButton>
            <NButton size="small" tertiary :disabled="!selectedEntry" @click="openFileDialog('rename')">重命名</NButton>
            <NButton size="small" tertiary :disabled="!selectedEntry" @click="fileDeleteVisible = true">删除</NButton>
          </template>

          <!-- 远程工作区操作 -->
          <template v-if="isRemoteWorkspace">
            <NButton size="small" tertiary :loading="refreshingRemote" @click="refreshRemoteWorkspace">刷新远程</NButton>
            <NButton size="small" tertiary :disabled="remoteBridgeOffline" @click="uploadToRemoteWorkspace">
              上传文件
            </NButton>
            <NButton size="small" tertiary :loading="restartingRemoteWorkspace" @click="restartCurrentRemoteWorkspace">
              重启实例
            </NButton>
            <NButton size="small" tertiary type="error" @click="deleteRemoteWorkspaceVisible = true">
              删除实例
            </NButton>
          </template>

          <!-- 分割线 -->
          <div class="h-5 w-px bg-[var(--desktop-border)]" />

          <!-- 工作区管理 -->
          <NButton v-if="canRenameWorkspace" size="small" tertiary @click="renameWorkspaceVisible = true">重命名</NButton>
          <NButton
            v-if="workspace.workspaceType === 'local_temp'"
            size="small"
            tertiary
            @click="openUpgradeShellModal"
          >
            注册 Shell
          </NButton>
          <NButton
            v-if="workspace.workspaceType === 'local_shell'"
            size="small"
            tertiary
            @click="openCloneWorkspaceModal"
          >
            克隆
          </NButton>
          <NButton size="small" tertiary @click="workspaceDeleteVisible = true">移除</NButton>
        </div>
      </div>

      <NAlert v-if="remoteWarning" type="warning" :show-icon="false">
        {{ remoteWarning }}
      </NAlert>

      <div
        v-if="workspace.workspaceType !== 'remote_shell'"
        class="grid min-h-0 flex-1 grid-cols-[220px_minmax(0,1.08fr)_minmax(420px,0.96fr)] gap-3"
      >
        <DesktopFileTree
          ref="fileTreeRef"
          :adapter="adapter"
          :selected-path="selectedPath"
          :expanded-paths="activeExpandedPaths"
          @selected="handleSelected"
          @expanded-change="handleExpandedChange"
        />
        <DesktopPreviewPane
          :adapter="adapter"
          :entry="selectedEntry"
          :workspace-state="workspaceState"
          :confirm-before-discarding="settings?.workspace.confirmBeforeDiscardingChanges"
          @saved="fileTreeRef?.refresh()"
          @state-change="handlePreviewStateChange"
          @active-path-change="handleActivePathChange"
        />
        <DesktopAssistantPanel
          :workspace="workspace"
          :current-entry="selectedEntry"
          :initial-session-id="workspaceState?.lastSessionId || null"
          @artifact-saved="handleArtifactSaved"
          @open-file="openWorkspaceFile"
          @session-changed="handleSessionChanged"
        />
      </div>
      <div
        v-else-if="remoteFatalError"
        class="desktop-panel-strong flex flex-1 flex-col items-start justify-center gap-4 p-6"
      >
        <div class="desktop-kicker">Remote Workspace</div>
        <div class="text-lg font-semibold tracking-[-0.03em]">当前远程工作区不可访问</div>
        <div class="max-w-xl text-sm leading-7 text-[var(--desktop-muted)]">
          {{ remoteFatalError }}
        </div>
        <div class="flex gap-2">
          <NButton tertiary @click="router.push('/desktop/workspaces')">返回工作区列表</NButton>
          <NButton
            type="primary"
            strong
            @click="router.push({ path: '/desktop/login', query: { redirect: route.fullPath } })"
          >
            去登录页
          </NButton>
        </div>
      </div>
      <div
        v-else
        class="grid min-h-0 flex-1 grid-cols-[220px_minmax(0,1.08fr)_minmax(420px,0.96fr)] gap-3"
      >
        <DesktopRemoteFileTree
          ref="fileTreeRef"
          :instance-id="workspace.remoteInstanceId || ''"
          :selected-path="selectedPath"
          :bridge-connected="remoteWorkspaceSummary?.bridgeConnected"
          @selected="handleSelected"
          @changed="handleRemoteFilesChanged"
        />
        <DesktopRemotePreviewPane
          :instance-id="workspace.remoteInstanceId || ''"
          :entry="selectedEntry"
          @saved="fileTreeRef?.refresh()"
        />
        <DesktopRemoteAssistantPanel
          :workspace="workspace"
          :current-entry="selectedEntry"
          :initial-session-id="workspaceState?.lastSessionId || null"
          @session-changed="handleSessionChanged"
          @files-changed="handleRemoteFilesChanged"
        />
      </div>
    </div>

    <NEmpty v-else description="工作区不存在或已被移除" />

    <NModal
      v-model:show="renameWorkspaceVisible"
      preset="card"
      :style="{ width: '480px', maxWidth: 'calc(100vw - 32px)' }"
      title="重命名工作区"
    >
      <NForm label-placement="top">
        <NFormItem label="工作区名称">
          <NInput v-model:value="workspaceForm.name" placeholder="输入新的工作区名称" />
        </NFormItem>
      </NForm>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="renameWorkspaceVisible = false">取消</NButton>
          <NButton type="primary" strong @click="renameWorkspace">保存</NButton>
        </div>
      </template>
    </NModal>

    <NModal
      v-model:show="fileDialogVisible"
      preset="card"
      :style="{ width: '520px', maxWidth: 'calc(100vw - 32px)' }"
      :title="fileDialogMode === 'create_file' ? '新建文件' : fileDialogMode === 'create_dir' ? '新建目录' : '重命名文件或目录'"
    >
        <NForm label-placement="top">
          <NFormItem label="相对路径">
          <NInput v-model:value="fileForm.relativePath" placeholder="例如：notes/weekly-summary.md" />
          </NFormItem>
        </NForm>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="fileDialogVisible = false">取消</NButton>
          <NButton type="primary" strong @click="submitFileDialog">确认</NButton>
        </div>
      </template>
    </NModal>

    <DesktopConfirmModal
      v-model:show="fileDeleteVisible"
      title="删除当前文件"
      message="当前删除会先移动到工作区回收区，不会直接永久删除。"
      confirm-text="移动到回收区"
      danger
      @confirm="deleteSelected"
    />
    <DesktopConfirmModal
      v-model:show="workspaceDeleteVisible"
      title="移除工作区"
      message="这只会移除桌面端索引，不会删除原始文件目录。"
      confirm-text="确认移除"
      danger
      @confirm="removeWorkspace"
    />
    <DesktopConfirmModal
      v-model:show="deleteRemoteWorkspaceVisible"
      title="删除远程实例"
      message="这会删除当前云端实例，并移除这个远程工作区。"
      confirm-text="确认删除"
      danger
      @confirm="removeCurrentRemoteWorkspace"
    />
    <NModal
      v-model:show="upgradeShellVisible"
      preset="card"
      :style="{ width: '560px', maxWidth: 'calc(100vw - 32px)' }"
      title="注册为本地 Shell"
    >
      <NForm label-placement="top">
        <NFormItem label="Shell 名称">
          <NInput v-model:value="upgradeShellForm.shellName" placeholder="例如：活动复盘助手" />
        </NFormItem>
        <NFormItem label="角色描述">
          <NInput
            v-model:value="upgradeShellForm.shellDescription"
            type="textarea"
            :autosize="{ minRows: 3, maxRows: 5 }"
            placeholder="描述这个本地 Shell 的长期职责和工作边界"
          />
        </NFormItem>
        <NFormItem label="记忆策略">
          <NSelect
            v-model:value="upgradeShellForm.memoryPolicy"
            :options="[
              { label: '本地持久记忆', value: 'local_persistent' },
              { label: '本地轻量记忆', value: 'local_lightweight' },
            ]"
          />
        </NFormItem>
      </NForm>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="upgradeShellVisible = false">取消</NButton>
          <NButton type="primary" strong @click="submitUpgradeShell">确认升级</NButton>
        </div>
      </template>
    </NModal>
    <NModal
      v-model:show="cloneWorkspaceVisible"
      preset="card"
      :style="{ width: '560px', maxWidth: 'calc(100vw - 32px)' }"
      title="克隆为临时工作区"
    >
      <NForm label-placement="top">
        <NFormItem label="新工作区名称">
          <NInput v-model:value="cloneWorkspaceForm.name" placeholder="例如：活动复盘助手 副本" />
        </NFormItem>
        <NFormItem label="目标目录">
          <div class="flex gap-2">
            <NInput v-model:value="cloneWorkspaceForm.targetRootPath" readonly placeholder="选择克隆目录" />
            <NButton tertiary @click="pickCloneDirectory">选择目录</NButton>
          </div>
        </NFormItem>
      </NForm>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="cloneWorkspaceVisible = false">取消</NButton>
          <NButton type="primary" strong @click="submitCloneWorkspace">开始克隆</NButton>
        </div>
      </template>
    </NModal>
  </NSpin>
</template>

<style scoped>
:deep(.n-spin-container) {
  height: 100%;
}

:deep(.n-spin-content) {
  height: 100%;
}
</style>
