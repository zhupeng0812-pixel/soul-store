<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NEmpty, NForm, NFormItem, NInput, NModal, NSpin, NTag, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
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
const fileDialogMode = ref<'create_file' | 'create_dir' | 'rename'>('create_file')
const workspaceForm = ref({
  name: '',
})
const fileForm = ref({
  relativePath: '',
})

let persistTimer: ReturnType<typeof setTimeout> | null = null

const workspaceId = computed(() => String(route.params.workspaceId || ''))
const adapter = computed(() => (workspace.value ? createWorkspaceFileAdapter(workspace.value) : null))
const canEditWorkspace = computed(() => workspace.value?.workspaceType !== 'remote_shell')
const activeExpandedPaths = computed(() => workspaceState.value?.expandedKeys || [])
const panelTitle = computed(() => {
  if (workspace.value?.workspaceType === 'remote_shell') {
    return '远程协作将在 Sprint C 补强'
  }
  return '本地会话与任务面板将在 Sprint B 补强'
})
const panelDescription = computed(() => {
  if (workspace.value?.workspaceType === 'remote_shell') {
    return '本轮只冻结远程工作区对象模型和文件适配接口，不在 Sprint A 交付远程消息流与协作面板。'
  }
  return '本轮先把工作区、文件系统、编辑器、恢复和设置做实，不提前把 Runtime 原型当成功能完成。'
})

function defaultSiblingPath(filename: string) {
  if (!selectedEntry.value?.relativePath) return filename
  const parts = selectedEntry.value.relativePath.split('/')
  if (!selectedEntry.value.isDir) {
    parts.pop()
  }
  return [...parts, filename].filter(Boolean).join('/')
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

onMounted(() => {
  loadWorkspace().catch(() => {})
})
</script>

<template>
  <NSpin :show="loading">
    <div v-if="workspace && adapter" class="space-y-4">
      <div class="rounded-[2rem] border border-stone-200 bg-white px-5 py-4 shadow-sm">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div class="flex items-center gap-2">
              <div class="text-xl font-semibold">{{ workspace.name }}</div>
              <NTag size="small" :type="workspace.workspaceType === 'remote_shell' ? 'info' : 'success'">
                {{ workspace.workspaceType }}
              </NTag>
            </div>
            <div class="mt-2 text-sm text-stone-500">
              {{ workspace.localRootPath || workspace.remoteInstanceId || '未绑定路径' }}
            </div>
            <div class="mt-1 text-xs text-stone-400">
              最近打开：{{ new Date(workspace.lastOpenedAt).toLocaleString() }}
            </div>
          </div>
          <div class="flex flex-wrap gap-2">
            <NButton v-if="canEditWorkspace" type="primary" strong @click="openFileDialog('create_file')">新建文件</NButton>
            <NButton v-if="canEditWorkspace" tertiary @click="openFileDialog('create_dir')">新建目录</NButton>
            <NButton v-if="canEditWorkspace" tertiary @click="renameWorkspaceVisible = true">重命名工作区</NButton>
            <NButton v-if="canEditWorkspace" tertiary :disabled="!selectedEntry" @click="openFileDialog('rename')">重命名</NButton>
            <NButton v-if="canEditWorkspace" tertiary :disabled="!selectedEntry" @click="fileDeleteVisible = true">删除</NButton>
            <NButton tertiary @click="workspaceDeleteVisible = true">移除工作区</NButton>
          </div>
        </div>
      </div>

      <div
        v-if="workspace.workspaceType !== 'remote_shell'"
        class="grid h-[calc(100vh-13.5rem)] min-h-[520px] grid-cols-[280px_minmax(0,1fr)_320px] gap-4"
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
        <div class="flex h-full flex-col rounded-3xl border border-stone-200 bg-white p-5">
          <div class="text-sm font-medium text-stone-700">{{ panelTitle }}</div>
          <div class="mt-3 text-sm leading-7 text-stone-500">{{ panelDescription }}</div>
          <div class="mt-6 rounded-2xl border border-dashed border-stone-200 bg-stone-50 p-4 text-sm leading-7 text-stone-600">
            <div>当前 Sprint A 已交付重点：</div>
            <div>1. 工作区对象模型与本地状态恢复</div>
            <div>2. 文件树、编辑器、脏状态与页签恢复</div>
            <div>3. 正式文件操作交互与回收区删除</div>
            <div>4. 本地设置、诊断和版本信息基础</div>
          </div>
        </div>
      </div>
      <div v-else class="grid gap-4 md:grid-cols-2">
        <div class="rounded-[2rem] border border-stone-200 bg-white p-6 shadow-sm">
          <div class="text-sm font-medium uppercase tracking-[0.25em] text-stone-500">Sprint A Freeze</div>
          <div class="mt-3 text-lg font-semibold">远程工作区对象模型已冻结</div>
          <div class="mt-3 text-sm leading-7 text-stone-600">
            当前版本只保留远程工作区在桌面端的信息架构位置，不交付真实远程文件操作、消息流和协作会话。
          </div>
        </div>
        <div class="rounded-[2rem] border border-stone-200 bg-white p-6 shadow-sm">
          <div class="text-sm font-medium uppercase tracking-[0.25em] text-stone-500">Sprint C</div>
          <div class="mt-3 text-lg font-semibold">后续补强项</div>
          <div class="mt-3 space-y-2 text-sm leading-7 text-stone-600">
            <div>1. 云端登录、权限校验与实例绑定</div>
            <div>2. 远程文件树、文本编辑、上传下载</div>
            <div>3. 远程消息流、本地索引和最近结果入口</div>
            <div>4. 远程错误上下文和恢复链路</div>
          </div>
        </div>
      </div>
    </div>

    <NEmpty v-else description="工作区不存在或已被移除" />

    <NModal v-model:show="renameWorkspaceVisible" preset="card" class="w-[480px]" title="重命名工作区">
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
      class="w-[520px]"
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
  </NSpin>
</template>
