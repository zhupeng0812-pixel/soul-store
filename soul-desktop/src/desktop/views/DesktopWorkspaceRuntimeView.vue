<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NButton,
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
import { useDesktopCommands } from '../commands/command-context'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopEnvironmentConfigPanel from '../components/DesktopEnvironmentConfigPanel.vue'
import DesktopRemoteWorkspaceEditModal from '../components/DesktopRemoteWorkspaceEditModal.vue'
import { useDesktopTitlebarActions } from '../titlebar'
import type { DesktopCloudSession } from '../types'
import { useDesktopWorkspaceContext } from '../workspace/context'
import {
  buildRemoteWorkspaceToolActions,
  buildWorkspaceModeActions,
} from '../workspace/titlebar-actions'
import { buildWorkspaceDefaultRouteTarget } from '../workspace/use-workspace-switcher'

let cachedRuntimeCloudSession: DesktopCloudSession | null | undefined

const context = useDesktopWorkspaceContext()
const route = useRoute()
const router = useRouter()
const message = useMessage()
const desktopCommands = useDesktopCommands()
const cloudSession = ref<DesktopCloudSession | null>(null)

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

const deleteRemoteWorkspaceVisible = ref(false)
const upgradeShellVisible = ref(false)
const cloneWorkspaceVisible = ref(false)
const editRemoteWorkspaceVisible = ref(false)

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

  if (isRemoteWorkspace.value) {
    return [
      ...buildWorkspaceModeActions(
        workspace.value,
        route.name ? String(route.name) : null,
        String(route.query.mode || ''),
        router,
      ),
      ...buildRemoteWorkspaceToolActions(workspace.value, route.name ? String(route.name) : null, router),
    ]
  }

  return buildWorkspaceModeActions(
    workspace.value,
    route.name ? String(route.name) : null,
    String(route.query.mode || ''),
    router,
  )
})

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
  router.push(buildWorkspaceDefaultRouteTarget(cloned))
}

async function refreshRuntimeStatus() {
  if (isRemoteWorkspace.value) {
    await context.refreshRemoteWorkspace()
    return
  }
  await context.reloadWorkspace()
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
  if (cachedRuntimeCloudSession?.loggedIn) {
    cloudSession.value = cachedRuntimeCloudSession
  } else {
    desktopApi.cloud.getSession().then((session) => {
      cachedRuntimeCloudSession = session.loggedIn ? session : undefined
      cloudSession.value = session
    }).catch(() => {
      cachedRuntimeCloudSession = undefined
      cloudSession.value = null
    })
  }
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
  <div v-if="workspace" class="runtime-view flex h-full min-h-0 flex-col gap-3 overflow-hidden pr-1">
    <section class="desktop-panel-strong runtime-surface runtime-surface--header shrink-0 p-4">
      <div class="flex flex-wrap items-start justify-between gap-4">
        <div class="min-w-0">
          <div class="desktop-kicker">Runtime</div>
          <div class="mt-1.5 flex flex-wrap items-center gap-2">
            <div class="text-[18px] font-semibold tracking-[-0.03em] text-[var(--desktop-text)]">{{ runtimeTypeLabel }}</div>
            <NTag size="small" :bordered="false" type="info">{{ workspaceTypeLabel }}</NTag>
            <NTag size="small" :bordered="false" :type="bridgeStatusType">{{ bridgeStatusLabel }}</NTag>
          </div>
 
        </div>
        <div class="runtime-action-strip">
          <NButton size="small" tertiary :loading="context.refreshingRemote.value" @click="refreshRuntimeStatus">
            刷新状态
          </NButton>
          <template v-if="isRemoteWorkspace">
            <NButton size="small" tertiary @click="editRemoteWorkspaceVisible = true">修改配置</NButton>
            <NButton
              size="small"
              tertiary
              :loading="context.restartingRemoteWorkspace.value"
              @click="restartRemoteWorkspace"
            >
              重启实例
            </NButton>
            <NButton
              size="small"
              tertiary
              :loading="context.deletingRemoteWorkspace.value"
              @click="deleteRemoteWorkspaceVisible = true"
            >
              删除实例
            </NButton>
          </template>
          <template v-else-if="workspace.workspaceType === 'local_temp'">
            <NButton size="small" tertiary @click="openUpgradeShellModal">注册 Shell</NButton>
          </template>
          <template v-else-if="workspace.workspaceType === 'local_shell'">
            <NButton size="small" tertiary @click="openCloneWorkspaceModal">克隆工作区</NButton>
          </template>
        </div>
      </div>
    </section>

    <section
      v-if="isRemoteWorkspace"
      class="desktop-panel-strong runtime-surface runtime-surface--main flex min-h-0 flex-1 flex-col p-4"
    >
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div class="text-base font-semibold tracking-[-0.02em] text-[var(--desktop-text)]">环境与受控安装</div>
   
        </div>
      </div>

      <div class="mt-3 flex min-h-0 flex-1 flex-col">
        <DesktopEnvironmentConfigPanel
          v-if="cloudSession"
          class="h-full min-h-0"
          embedded
          :cloud-session="cloudSession"
          :initial-instance-id="workspace.remoteInstanceId || null"
          :workspace-summary="remoteSummary"
        />
        <div v-else class="flex h-full min-h-0 flex-1 items-center justify-center">
          <NSpin size="small" />
        </div>
      </div>
    </section>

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

<style scoped>
.runtime-view {
  --runtime-surface-gap: 12px;
}

.runtime-surface {
  border-radius: 14px;
}

.runtime-surface--main {
  overflow: hidden;
}

.runtime-action-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

</style>
