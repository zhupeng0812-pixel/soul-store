<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NEmpty, NForm, NFormItem, NInput, NModal, NSelect, NSpin, NTag, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopAssistantPanel from '../components/DesktopAssistantPanel.vue'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopFileTree from '../components/DesktopFileTree.vue'
import DesktopPreviewPane from '../components/DesktopPreviewPane.vue'
import { createWorkspaceFileAdapter } from '../files/adapters'
import type { DesktopFileEntry, DesktopSettings, DesktopWorkspace, DesktopWorkspaceViewState } from '../types'

const route = useRoute()
const router = useRouter()
const message = useMessage()

const workspace = ref<DesktopWorkspace | null>(null)
const workspaceState = ref<DesktopWorkspaceViewState | null>(null)
const settings = ref<DesktopSettings | null>(null)
const selectedEntry = ref<DesktopFileEntry | null>(null)
const selectedPath = ref<string | null>(null)
const loading = ref(true)
const fileTreeRef = ref<InstanceType<typeof DesktopFileTree> | null>(null)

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
const canEditWorkspace = computed(() => workspace.value?.workspaceType !== 'remote_shell')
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
      <div class="desktop-panel px-4 py-3">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <div class="truncate text-[18px] font-semibold tracking-[-0.03em]">{{ workspace.name }}</div>
              <NTag size="small" :type="workspace.workspaceType === 'remote_shell' ? 'info' : 'success'" :bordered="false">
                {{ workspace.workspaceType }}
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
            <div class="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-[var(--desktop-muted)]">
              <span class="truncate">{{ workspace.localRootPath || workspace.remoteInstanceId || '未绑定路径' }}</span>
              <span class="hidden sm:inline">•</span>
              最近打开：{{ new Date(workspace.lastOpenedAt).toLocaleString() }}
            </div>
          </div>
          <div class="flex flex-wrap gap-2">
            <NButton v-if="canEditWorkspace" type="primary" strong class="desktop-elevated-button" @click="openFileDialog('create_file')">新建文件</NButton>
            <NButton v-if="canEditWorkspace" tertiary @click="openFileDialog('create_dir')">新建目录</NButton>
            <NButton
              v-if="workspace.workspaceType === 'local_temp'"
              tertiary
              @click="openUpgradeShellModal"
            >
              注册为本地 Shell
            </NButton>
            <NButton
              v-if="workspace.workspaceType === 'local_shell'"
              tertiary
              @click="openCloneWorkspaceModal"
            >
              克隆为临时工作区
            </NButton>
            <NButton v-if="canEditWorkspace" tertiary @click="renameWorkspaceVisible = true">重命名工作区</NButton>
            <NButton v-if="canEditWorkspace" tertiary :disabled="!selectedEntry" @click="openFileDialog('rename')">重命名</NButton>
            <NButton v-if="canEditWorkspace" tertiary :disabled="!selectedEntry" @click="fileDeleteVisible = true">删除</NButton>
            <NButton tertiary @click="workspaceDeleteVisible = true">移除工作区</NButton>
          </div>
        </div>
      </div>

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
      <div v-else class="grid gap-4 md:grid-cols-2">
        <div class="desktop-panel-strong p-6">
          <div class="desktop-kicker">Sprint A Freeze</div>
          <div class="mt-3 text-lg font-semibold tracking-[-0.03em]">远程工作区对象模型已冻结</div>
          <div class="mt-3 text-sm leading-7 text-[var(--desktop-muted)]">
            当前版本只保留远程工作区在桌面端的信息架构位置，不交付真实远程文件操作、消息流和协作会话。
          </div>
        </div>
        <div class="desktop-panel-strong p-6">
          <div class="desktop-kicker">Sprint C</div>
          <div class="mt-3 text-lg font-semibold tracking-[-0.03em]">后续补强项</div>
          <div class="mt-3 space-y-2 text-sm leading-7 text-[var(--desktop-muted)]">
            <div>1. 云端登录、权限校验与实例绑定</div>
            <div>2. 远程文件树、文本编辑、上传下载</div>
            <div>3. 远程消息流、本地索引和最近结果入口</div>
            <div>4. 远程错误上下文和恢复链路</div>
          </div>
        </div>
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
