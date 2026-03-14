<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  NButton,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NSelect,
  NTag,
  useMessage,
} from 'naive-ui'

import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopRemoteWorkspaceEditModal from '../components/DesktopRemoteWorkspaceEditModal.vue'
import { useDesktopTitlebarActions } from '../titlebar'
import { useDesktopWorkspaceContext } from '../workspace/context'

const context = useDesktopWorkspaceContext()
const router = useRouter()
const message = useMessage()
const desktopCommands = useDesktopCommands()

const workspace = computed(() => context.workspace.value)
const remoteSummary = computed(() => context.remoteWorkspaceSummary.value)
const isRemoteWorkspace = computed(() => context.isRemoteWorkspace.value)
const runtimeTypeLabel = computed(() =>
  isRemoteWorkspace.value ? '远程运行时' : '本地运行时',
)
const workspaceTypeLabel = computed(() => {
  if (workspace.value?.workspaceType === 'local_shell') return 'Shell 工作区'
  if (workspace.value?.workspaceType === 'remote_shell') return '远程工作区'
  return '临时工作区'
})
const bridgeStatusLabel = computed(() => {
  if (!isRemoteWorkspace.value) return '本地直连'
  return remoteSummary.value?.bridgeConnected ? 'bridge 已连接' : 'bridge 离线'
})
const bridgeStatusType = computed(() => {
  if (!isRemoteWorkspace.value) return 'success'
  return remoteSummary.value?.bridgeConnected ? 'success' : 'warning'
})
const runtimeItems = computed(() => {
  if (!workspace.value) return []
  if (isRemoteWorkspace.value) {
    return [
      { label: '实例 ID', value: workspace.value.remoteInstanceId || '未绑定' },
      { label: '服务地址', value: workspace.value.serverOrigin || '未记录' },
      { label: '部署状态', value: remoteSummary.value?.deployStatus || '未知' },
      { label: '最近更新', value: new Date(remoteSummary.value?.updatedAt || workspace.value.updatedAt).toLocaleString() },
    ]
  }
  return [
    { label: '工作目录', value: workspace.value.localRootPath || '未绑定' },
    { label: 'Shell 名称', value: workspace.value.shellName || '未注册' },
    { label: '记忆策略', value: workspace.value.memoryPolicy || '未设置' },
    { label: '最近更新', value: new Date(workspace.value.updatedAt).toLocaleString() },
  ]
})

const renameWorkspaceVisible = ref(false)
const workspaceDeleteVisible = ref(false)
const deleteRemoteWorkspaceVisible = ref(false)
const upgradeShellVisible = ref(false)
const cloneWorkspaceVisible = ref(false)
const editRemoteWorkspaceVisible = ref(false)

const workspaceName = ref('')
const upgradeShellForm = ref({
  shellName: '',
  shellDescription: '',
  memoryPolicy: 'local_persistent',
})
const cloneWorkspaceForm = ref({
  name: '',
  targetRootPath: '',
})
let unregisterCommands: (() => void) | null = null

useDesktopTitlebarActions(() => {
  if (!workspace.value) return []

  const actions = [
    {
      id: 'rename-workspace',
      label: '重命名',
      onClick: openRenameWorkspaceModal,
    },
    {
      id: 'refresh-runtime',
      label: '刷新状态',
      loading: context.refreshingRemote.value,
      onClick: () => refreshRuntimeStatus(),
    },
    {
      id: 'remove-workspace',
      label: '从列表移除',
      onClick: () => {
        workspaceDeleteVisible.value = true
      },
    },
  ]

  if (isRemoteWorkspace.value) {
    return [
      ...actions,
      {
        id: 'edit-runtime-config',
        label: '修改配置',
        onClick: () => {
          editRemoteWorkspaceVisible.value = true
        },
      },
      {
        id: 'restart-runtime',
        label: '重启实例',
        loading: context.restartingRemoteWorkspace.value,
        onClick: () => restartRemoteWorkspace(),
      },
      {
        id: 'delete-remote-runtime',
        label: '删除实例',
        emphasis: 'danger' as const,
        loading: context.deletingRemoteWorkspace.value,
        onClick: () => {
          deleteRemoteWorkspaceVisible.value = true
        },
      },
    ]
  }

  if (workspace.value.workspaceType === 'local_temp') {
    return [
      ...actions,
      {
        id: 'upgrade-shell',
        label: '注册 Shell',
        onClick: openUpgradeShellModal,
      },
    ]
  }

  if (workspace.value.workspaceType === 'local_shell') {
    return [
      ...actions,
      {
        id: 'clone-workspace',
        label: '克隆工作区',
        onClick: openCloneWorkspaceModal,
      },
    ]
  }

  return actions
})

function openRenameWorkspaceModal() {
  if (!workspace.value) return
  workspaceName.value = workspace.value.name
  renameWorkspaceVisible.value = true
}

async function submitRenameWorkspace() {
  if (!workspace.value || !workspaceName.value.trim()) return
  context.workspace.value = await desktopApi.workspaces.update(workspace.value.workspaceId, {
    name: workspaceName.value.trim(),
  })
  renameWorkspaceVisible.value = false
  message.success('工作区名称已更新')
}

function openUpgradeShellModal() {
  if (!workspace.value) return
  upgradeShellForm.value = {
    shellName: workspace.value.shellName || `${workspace.value.name} Assistant`,
    shellDescription: workspace.value.shellDescription || '',
    memoryPolicy:
      workspace.value.memoryPolicy === 'none' ? 'local_persistent' : workspace.value.memoryPolicy,
  }
  upgradeShellVisible.value = true
}

async function submitUpgradeShell() {
  if (!workspace.value || !upgradeShellForm.value.shellName.trim()) return
  context.workspace.value = await desktopApi.workspaces.upgradeToLocalShell(workspace.value.workspaceId, {
    shellName: upgradeShellForm.value.shellName.trim(),
    shellDescription: upgradeShellForm.value.shellDescription.trim(),
    memoryPolicy: upgradeShellForm.value.memoryPolicy,
  })
  upgradeShellVisible.value = false
  message.success('已升级为本地 Shell 工作区')
}

function openCloneWorkspaceModal() {
  if (!workspace.value) return
  cloneWorkspaceForm.value = {
    name: `${workspace.value.name} 副本`,
    targetRootPath: '',
  }
  cloneWorkspaceVisible.value = true
}

async function pickCloneDirectory() {
  const selected = await desktopApi.app.selectDirectory()
  if (!selected) return
  cloneWorkspaceForm.value.targetRootPath = selected
}

async function submitCloneWorkspace() {
  if (
    !workspace.value ||
    !cloneWorkspaceForm.value.name.trim() ||
    !cloneWorkspaceForm.value.targetRootPath.trim()
  ) {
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

async function refreshRuntimeStatus() {
  if (isRemoteWorkspace.value) {
    await context.refreshRemoteWorkspace()
    return
  }
  await context.reloadWorkspace()
}

async function removeWorkspace() {
  if (!workspace.value) return
  await desktopApi.workspaces.delete(workspace.value.workspaceId)
  workspaceDeleteVisible.value = false
  message.success('工作区已移除')
  router.push('/desktop/workspaces')
}

async function deleteRemoteWorkspace() {
  if (!workspace.value?.remoteInstanceId) return
  context.deletingRemoteWorkspace.value = true
  try {
    await desktopApi.cloud.deleteRemoteWorkspace(workspace.value.remoteInstanceId)
    deleteRemoteWorkspaceVisible.value = false
    message.success('远程实例已删除')
    router.push('/desktop/workspaces')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '删除远程实例失败')
  } finally {
    context.deletingRemoteWorkspace.value = false
  }
}

async function restartRemoteWorkspace() {
  if (!workspace.value?.remoteInstanceId) return
  context.restartingRemoteWorkspace.value = true
  try {
    const summary = await desktopApi.cloud.restartRemoteWorkspace(workspace.value.remoteInstanceId)
    context.applyRemoteSummary(summary)
    message.success('远程实例已提交重启')
    await context.refreshRemoteWorkspace()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '重启远程实例失败')
  } finally {
    context.restartingRemoteWorkspace.value = false
  }
}

function handleRemoteWorkspaceUpdated(summary: Parameters<typeof context.applyRemoteSummary>[0]) {
  context.applyRemoteSummary(summary)
  context.refreshRemoteWorkspace().catch(() => {})
}

function handleRemoteWorkspaceRefreshed(summary: Parameters<typeof context.applyRemoteSummary>[0]) {
  context.applyRemoteSummary(summary)
  context.refreshRemoteWorkspace().catch(() => {})
}

onMounted(() => {
  unregisterCommands = desktopCommands.registerCommands([
    {
      id: 'workspace.refresh-runtime-view',
      title: '刷新运行时状态',
      description: '刷新当前工作区运行时和远程实例状态',
      scope: 'workspace',
      defaultShortcut: 'F5',
      when: ({ routeName, isTextInput }) =>
        routeName === 'DesktopWorkspaceRuntime' && !isTextInput && Boolean(workspace.value),
      run: async () => {
        await refreshRuntimeStatus()
      },
    },
    {
      id: 'workspace.rename-workspace',
      title: '重命名工作区',
      description: '修改当前工作区名称',
      scope: 'workspace',
      when: ({ routeName }) => routeName === 'DesktopWorkspaceRuntime' && Boolean(workspace.value),
      run: () => {
        openRenameWorkspaceModal()
      },
    },
    {
      id: 'workspace.remove-workspace',
      title: '移除工作区',
      description: '从桌面端移除当前工作区索引',
      scope: 'workspace',
      when: ({ routeName }) => routeName === 'DesktopWorkspaceRuntime' && Boolean(workspace.value),
      run: () => {
        workspaceDeleteVisible.value = true
      },
    },
    {
      id: 'workspace.edit-runtime-config',
      title: '修改远程配置',
      description: '编辑当前远程工作区实例配置',
      scope: 'workspace',
      when: ({ routeName }) =>
        routeName === 'DesktopWorkspaceRuntime' && Boolean(isRemoteWorkspace.value),
      run: () => {
        editRemoteWorkspaceVisible.value = true
      },
    },
    {
      id: 'workspace.restart-runtime',
      title: '重启远程实例',
      description: '重启当前远程工作区实例',
      scope: 'workspace',
      when: ({ routeName }) =>
        routeName === 'DesktopWorkspaceRuntime' && Boolean(isRemoteWorkspace.value),
      run: async () => {
        await restartRemoteWorkspace()
      },
    },
    {
      id: 'workspace.delete-remote-runtime',
      title: '删除远程实例',
      description: '删除当前远程工作区实例',
      scope: 'workspace',
      when: ({ routeName }) =>
        routeName === 'DesktopWorkspaceRuntime' && Boolean(isRemoteWorkspace.value),
      run: () => {
        deleteRemoteWorkspaceVisible.value = true
      },
    },
    {
      id: 'workspace.upgrade-shell',
      title: '注册为本地 Shell',
      description: '将临时工作区升级为本地 Shell 工作区',
      scope: 'workspace',
      when: ({ routeName }) =>
        routeName === 'DesktopWorkspaceRuntime' && workspace.value?.workspaceType === 'local_temp',
      run: () => {
        openUpgradeShellModal()
      },
    },
    {
      id: 'workspace.clone-workspace',
      title: '克隆工作区',
      description: '把当前本地 Shell 工作区克隆到新目录',
      scope: 'workspace',
      when: ({ routeName }) =>
        routeName === 'DesktopWorkspaceRuntime' && workspace.value?.workspaceType === 'local_shell',
      run: () => {
        openCloneWorkspaceModal()
      },
    },
  ])
})

onBeforeUnmount(() => {
  unregisterCommands?.()
  unregisterCommands = null
})
</script>

<template>
  <div v-if="workspace" class="flex h-full min-h-0 flex-col gap-2 overflow-auto pr-1">
    <div class="grid gap-2 xl:grid-cols-[minmax(0,1.1fr)_minmax(300px,0.9fr)]">
      <section class="desktop-panel-strong p-4">
        <div class="desktop-kicker">Runtime Overview</div>
        <div class="mt-3 flex flex-wrap items-center gap-2">
          <div class="text-lg font-semibold tracking-[-0.03em] text-slate-900">{{ runtimeTypeLabel }}</div>
          <NTag size="small" :bordered="false" type="info">{{ workspaceTypeLabel }}</NTag>
          <NTag size="small" :bordered="false" :type="bridgeStatusType">{{ bridgeStatusLabel }}</NTag>
        </div>
        <div class="mt-4 grid gap-3 text-sm leading-6 text-[var(--desktop-muted)]">
          <div v-for="item in runtimeItems" :key="item.label" class="desktop-panel-muted rounded-[18px] px-4 py-3">
            <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">{{ item.label }}</div>
            <div class="mt-1 break-all text-[13px] text-[var(--desktop-text)]">{{ item.value }}</div>
          </div>
        </div>
      </section>

      <section class="desktop-panel-strong p-4">
        <div class="desktop-kicker">Runtime Configuration</div>
        <div class="mt-3 space-y-3 text-sm leading-6 text-[var(--desktop-muted)]">
          <div class="desktop-panel-muted rounded-[18px] px-4 py-3">
            <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">工作区名称</div>
            <div class="mt-1 text-[13px] text-[var(--desktop-text)]">{{ workspace.name }}</div>
          </div>
          <div class="desktop-panel-muted rounded-[18px] px-4 py-3">
            <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
              {{ isRemoteWorkspace ? '模型配置' : 'Shell 配置' }}
            </div>
            <div class="mt-1 text-[13px] text-[var(--desktop-text)]">
              <template v-if="isRemoteWorkspace">
                {{ remoteSummary?.modelName || '尚未绑定模型' }}
              </template>
              <template v-else>
                {{ workspace.shellName || '尚未注册 Shell' }}
              </template>
            </div>
          </div>
          <div class="desktop-panel-muted rounded-[18px] px-4 py-3">
            <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
              {{ isRemoteWorkspace ? '灵魂绑定' : '描述' }}
            </div>
            <div class="mt-1 text-[13px] text-[var(--desktop-text)]">
              <template v-if="isRemoteWorkspace">
                {{ remoteSummary?.soulId || '未绑定灵魂' }}
              </template>
              <template v-else>
                {{ workspace.shellDescription || '暂无描述' }}
              </template>
            </div>
          </div>
        </div>
        <div class="mt-4 flex flex-wrap gap-2">
          <div class="text-xs text-[var(--desktop-soft)]">标题栏功能区已承载当前模块的主要操作。</div>
        </div>
      </section>

      <section class="desktop-panel-strong p-4 xl:col-span-2">
        <div class="desktop-kicker">Runtime Actions</div>
        <div class="mt-3 text-sm leading-6 text-[var(--desktop-muted)]">
          运行时操作已移动到标题栏功能区，方便在不同模块间保持统一入口。
        </div>
      </section>
    </div>

    <NModal
      v-model:show="renameWorkspaceVisible"
      preset="card"
      :style="{ width: '480px', maxWidth: 'calc(100vw - 32px)' }"
      title="重命名工作区"
    >
      <NForm label-placement="top">
        <NFormItem label="工作区名称">
          <NInput v-model:value="workspaceName" placeholder="输入新的工作区名称" />
        </NFormItem>
      </NForm>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="renameWorkspaceVisible = false">取消</NButton>
          <NButton type="primary" strong @click="submitRenameWorkspace">保存</NButton>
        </div>
      </template>
    </NModal>

    <NModal
      v-model:show="upgradeShellVisible"
      preset="card"
      :style="{ width: '540px', maxWidth: 'calc(100vw - 32px)' }"
      title="注册为本地 Shell 工作区"
    >
      <NForm label-placement="top">
        <NFormItem label="Shell 名称">
          <NInput v-model:value="upgradeShellForm.shellName" placeholder="例如：活动复盘助手" />
        </NFormItem>
        <NFormItem label="描述">
          <NInput
            v-model:value="upgradeShellForm.shellDescription"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 4 }"
            placeholder="补充这个 Shell 工作区的用途"
          />
        </NFormItem>
        <NFormItem label="记忆策略">
          <NSelect
            v-model:value="upgradeShellForm.memoryPolicy"
            :options="[
              { label: '本地持久记忆', value: 'local_persistent' },
              { label: '本地临时记忆', value: 'local_ephemeral' },
            ]"
          />
        </NFormItem>
      </NForm>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="upgradeShellVisible = false">取消</NButton>
          <NButton type="primary" strong @click="submitUpgradeShell">保存</NButton>
        </div>
      </template>
    </NModal>

    <NModal
      v-model:show="cloneWorkspaceVisible"
      preset="card"
      :style="{ width: '560px', maxWidth: 'calc(100vw - 32px)' }"
      title="克隆工作区"
    >
      <NForm label-placement="top">
        <NFormItem label="副本名称">
          <NInput v-model:value="cloneWorkspaceForm.name" placeholder="例如：设计稿副本" />
        </NFormItem>
        <NFormItem label="目标目录">
          <div class="flex gap-2">
            <NInput
              v-model:value="cloneWorkspaceForm.targetRootPath"
              readonly
              placeholder="选择克隆目录"
            />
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

    <DesktopConfirmModal
      v-model:show="workspaceDeleteVisible"
      title="移除工作区"
      message="移除后会从桌面端列表中删除这个工作区入口，但不会删除原始文件目录。"
      confirm-text="确认移除"
      danger
      @confirm="removeWorkspace"
    />

    <DesktopConfirmModal
      v-model:show="deleteRemoteWorkspaceVisible"
      title="删除远程实例"
      message="删除后会停止并移除这台远程实例，相关运行时状态无法恢复。"
      confirm-text="确认删除"
      danger
      @confirm="deleteRemoteWorkspace"
    />

    <DesktopRemoteWorkspaceEditModal
      v-model:show="editRemoteWorkspaceVisible"
      :summary="remoteSummary"
      @updated="handleRemoteWorkspaceUpdated"
      @refreshed="handleRemoteWorkspaceRefreshed"
    />
  </div>
</template>
