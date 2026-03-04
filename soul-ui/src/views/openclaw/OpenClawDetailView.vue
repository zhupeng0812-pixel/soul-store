<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NButton,
  NCard,
  NDescriptions,
  NDescriptionsItem,
  NSpace,
  NSpin,
  NTag,
  NCode,
  NSteps,
  NStep,
  NAlert,
  NTabs,
  NTabPane,
  NInput,
  NSelect,
  useMessage,
  useDialog,
} from 'naive-ui'
import {
  getOpenClawInstance,
  deployOpenClawInstance,
  stopOpenClawInstance,
  restartOpenClawInstance,
  getOpenClawInstanceLogs,
  patchOpenClawInstance,
  getDeployLogs,
} from '../../api/openclaw'
import { listSouls } from '../../api/souls'
import { deleteShell } from '../../api/shells'
import type { OpenClawInstanceResponse, SoulListResponse, DeployLogResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import OpenClawFileManager from '../../components/OpenClawFileManager.vue'
import InstanceStatsCard from '../../components/monitoring/InstanceStatsCard.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()

const instanceId = route.params.id as string
const instance = ref<OpenClawInstanceResponse | null>(null)
const loading = ref(true)
const actionLoading = ref(false)
const logs = ref('')
const logsLoading = ref(false)
const pollTimer = ref<number | null>(null)

// Name editing
const editingName = ref(false)
const editNameValue = ref('')
const nameSaveLoading = ref(false)

// Soul binding editing
const editingSoul = ref(false)
const editSoulValue = ref<string | null>(null)
const soulSaveLoading = ref(false)
const soulList = ref<SoulListResponse[]>([])
const soulOptions = computed(() =>
  [
    { label: '（不绑定）', value: '' },
    ...soulList.value.map((s) => ({ label: s.name, value: s.id })),
  ]
)

// Soul-changed redeploy prompt
const soulChangedNeedRedeploy = ref(false)

// Deploy logs
const deployLogs = ref<DeployLogResponse[]>([])
const deployLogsLoading = ref(false)
const deployLogsPollTimer = ref<number | null>(null)
const activeTab = ref('overview')

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: 'OpenClaw 实例', path: '/openclaw' },
  { label: '实例详情' },
]

function deployStatusType(s: string): 'success' | 'error' | 'warning' | 'info' | 'default' {
  if (s === 'online') return 'success'
  if (s === 'deployed' || s === 'connecting') return 'info'
  if (s === 'deploying' || s === 'configuring') return 'warning'
  if (s === 'failed') return 'error'
  return 'default'
}

const deployStatusLabel: Record<string, string> = {
  pending: '未部署',
  configuring: '配置中',
  deploying: '部署中',
  deployed: '已部署',
  connecting: '连接中',
  online: '在线',
  failed: '失败',
  stopped: '已停止',
}

const DEPLOY_STAGES = ['pending', 'configuring', 'deploying', 'deployed', 'connecting', 'online'] as const

const deployStepCurrent = computed(() => {
  const s = instance.value?.deploy_status || 'pending'
  if (s === 'failed') return -1
  if (s === 'stopped') return 0
  const idx = DEPLOY_STAGES.indexOf(s as (typeof DEPLOY_STAGES)[number])
  return idx >= 0 ? idx + 1 : 1
})

const deployStepStatus = computed<'process' | 'error' | 'finish'>(() => {
  const s = instance.value?.deploy_status || 'pending'
  if (s === 'failed') return 'error'
  if (s === 'online') return 'finish'
  return 'process'
})

const isDeploying = computed(() => {
  const s = instance.value?.deploy_status
  return s === 'configuring' || s === 'deploying' || s === 'connecting'
})

const deployError = computed(() => {
  if (instance.value?.deploy_status !== 'failed') return null
  const h = instance.value.health as Record<string, unknown> | null
  return (h?.error as string) || (h?.message as string) || null
})

async function refresh() {
  loading.value = true
  try {
    instance.value = await getOpenClawInstance(instanceId)
  } catch {
    message.error('加载失败')
  } finally {
    loading.value = false
  }
}

function startPolling() {
  stopPolling()
  pollTimer.value = window.setInterval(async () => {
    try {
      instance.value = await getOpenClawInstance(instanceId)
      if (!isDeploying.value) stopPolling()
    } catch { /* ignore */ }
  }, 3000)
}

function stopPolling() {
  if (pollTimer.value) {
    clearInterval(pollTimer.value)
    pollTimer.value = null
  }
}

async function handleDeploy() {
  actionLoading.value = true
  try {
    instance.value = await deployOpenClawInstance(instanceId)
    message.success('部署已触发')
    startPolling()
    activeTab.value = 'deploy-logs'
    await loadDeployLogs()
    startLogsPoll()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    const detail = err.response?.data?.detail || '部署失败'
    dialog.error({
      title: '部署失败',
      content: detail,
      positiveText: '我知道了',
      style: { maxWidth: '600px' },
    })
    await refresh()
  } finally {
    actionLoading.value = false
  }
}

async function handleStop() {
  actionLoading.value = true
  try {
    instance.value = await stopOpenClawInstance(instanceId)
    message.success('已停止')
    activeTab.value = 'deploy-logs'
    await loadDeployLogs()
    startLogsPoll()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    dialog.error({
      title: '停止失败',
      content: err.response?.data?.detail || '操作失败',
      positiveText: '我知道了',
      style: { maxWidth: '600px' },
    })
  } finally {
    actionLoading.value = false
  }
}

async function handleRestart() {
  actionLoading.value = true
  try {
    instance.value = await restartOpenClawInstance(instanceId)
    message.success('已重启')
    startPolling()
    activeTab.value = 'deploy-logs'
    await loadDeployLogs()
    startLogsPoll()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    dialog.error({
      title: '重启失败',
      content: err.response?.data?.detail || '操作失败',
      positiveText: '我知道了',
      style: { maxWidth: '600px' },
    })
  } finally {
    actionLoading.value = false
  }
}

async function loadDeployLogs() {
  deployLogsLoading.value = true
  try {
    deployLogs.value = await getDeployLogs(instanceId, 10)
  } catch {
    // ignore
  } finally {
    deployLogsLoading.value = false
  }
}

function stopLogsPoll() {
  if (deployLogsPollTimer.value) {
    clearInterval(deployLogsPollTimer.value)
    deployLogsPollTimer.value = null
  }
}

function startLogsPoll() {
  stopLogsPoll()
  deployLogsPollTimer.value = window.setInterval(async () => {
    await loadDeployLogs()
    if (!deployLogs.value.some((l) => l.status === 'running')) stopLogsPoll()
  }, 2000)
}

async function handleLoadLogs() {
  logsLoading.value = true
  try {
    logs.value = await getOpenClawInstanceLogs(instanceId, 200)
  } catch {
    message.error('获取日志失败')
  } finally {
    logsLoading.value = false
  }
}

function handleDelete() {
  dialog.warning({
    title: '确认删除',
    content: '确定要删除此 OpenClaw 实例吗？将同时停止运行中的容器。',
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deleteShell(instanceId)
        message.success('已删除')
        router.push('/openclaw')
      } catch (e: unknown) {
        const err = e as { response?: { data?: { detail?: string } } }
        message.error(err.response?.data?.detail ?? '删除失败')
      }
    },
  })
}

// Name editing
function startEditName() {
  if (!instance.value) return
  editNameValue.value = instance.value.name
  editingName.value = true
}

function cancelEditName() {
  editingName.value = false
}

async function saveName() {
  if (!editNameValue.value.trim()) {
    message.warning('名称不能为空')
    return
  }
  nameSaveLoading.value = true
  try {
    const updated = await patchOpenClawInstance(instanceId, { name: editNameValue.value.trim() })
    instance.value = updated
    editingName.value = false
    message.success('名称已更新')
  } catch {
    message.error('保存失败')
  } finally {
    nameSaveLoading.value = false
  }
}

// Soul binding editing
function startEditSoul() {
  if (!instance.value) return
  editSoulValue.value = instance.value.soul_id
  editingSoul.value = true
}

function cancelEditSoul() {
  editingSoul.value = false
}

async function saveSoul() {
  soulSaveLoading.value = true
  try {
    const prevSoulId = instance.value?.soul_id
    const soulId = editSoulValue.value && editSoulValue.value !== '' ? editSoulValue.value : null
    const updated = await patchOpenClawInstance(instanceId, { soul_id: soulId })
    const soulChanged = prevSoulId !== updated.soul_id
    instance.value = updated
    editingSoul.value = false
    message.success('灵魂绑定已更新')
    if (soulChanged) soulChangedNeedRedeploy.value = true
  } catch {
    message.error('保存失败')
  } finally {
    soulSaveLoading.value = false
  }
}

onMounted(async () => {
  await refresh()
  if (isDeploying.value) startPolling()
  try {
    soulList.value = await listSouls({ limit: 200 })
  } catch { /* ignore */ }
  loadDeployLogs()
})

onUnmounted(() => {
  stopPolling()
  stopLogsPoll()
})
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <template v-if="instance">
        <!-- Header -->
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-3">
            <template v-if="!editingName">
              <h2 class="text-xl font-semibold">{{ instance.name }}</h2>
              <NButton size="small" @click="startEditName">编辑名称</NButton>
            </template>
            <template v-else>
              <NInput
                v-model:value="editNameValue"
                placeholder="实例名称"
                style="width: 280px"
                @keyup.enter="saveName"
                @keyup.escape="cancelEditName"
              />
              <NButton size="small" type="primary" :loading="nameSaveLoading" @click="saveName">保存</NButton>
              <NButton size="small" @click="cancelEditName">取消</NButton>
            </template>
          </div>
          <NSpace>
            <NButton @click="router.push(`/chat/${instanceId}`)">聊天</NButton>
            <NButton type="primary" :loading="actionLoading" @click="handleDeploy">
              部署
            </NButton>
            <NButton :loading="actionLoading" @click="handleStop">停止</NButton>
            <NButton :loading="actionLoading" @click="handleRestart">重启</NButton>
            <NButton type="error" @click="handleDelete">删除</NButton>
          </NSpace>
        </div>

        <!-- Deploy Progress -->
        <NCard title="部署进度" size="small">
          <NSteps
            :current="deployStepCurrent"
            :status="deployStepStatus"
            size="small"
          >
            <NStep title="待部署" />
            <NStep title="生成配置" />
            <NStep title="部署容器" />
            <NStep title="已部署" />
            <NStep title="Bridge 连接" />
            <NStep title="在线" />
          </NSteps>
          <NAlert
            v-if="instance.deploy_status === 'failed' && deployError"
            type="error"
            class="mt-3"
            title="部署失败"
          >
            {{ deployError }}
          </NAlert>
          <NAlert
            v-else-if="instance.deploy_status === 'failed'"
            type="error"
            class="mt-3"
            title="部署失败"
          >
            部署过程出错。请查看下方容器日志获取详细信息，或点击「部署」重试。
          </NAlert>
          <NAlert
            v-if="instance.deploy_status === 'stopped'"
            type="warning"
            class="mt-3"
            title="已停止"
          >
            实例已停止运行。点击「部署」重新启动。
          </NAlert>
        </NCard>

        <!-- Soul-changed redeploy alert -->
        <NAlert
          v-if="soulChangedNeedRedeploy"
          type="warning"
          class="mt-2"
          title="Soul 绑定已更新"
          closable
          @close="soulChangedNeedRedeploy = false"
        >
          实例需重新部署才能生效。
          <NButton size="small" type="primary" :loading="actionLoading" class="ml-3" @click="handleDeploy">
            立即部署
          </NButton>
        </NAlert>

        <!-- Tabs: 概览 / 文件管理 / 容器日志 / 部署历史 -->
        <NTabs v-model:value="activeTab" type="line">
          <!-- Overview Tab -->
          <NTabPane name="overview" tab="概览">
            <!-- 实例运行状态快照（F7-16） -->
            <InstanceStatsCard :instance-id="instanceId" title="实例状态快照" class="mb-4" />

            <NCard title="基本信息">
              <NDescriptions :column="2" label-placement="left" bordered>
                <NDescriptionsItem label="ID">{{ instance.id }}</NDescriptionsItem>
                <NDescriptionsItem label="名称">{{ instance.name }}</NDescriptionsItem>
                <NDescriptionsItem label="部署状态">
                  <NTag :type="deployStatusType(instance.deploy_status)" size="small">
                    {{ deployStatusLabel[instance.deploy_status] || instance.deploy_status }}
                  </NTag>
                </NDescriptionsItem>
                <NDescriptionsItem label="Bridge 连接">
                  <NTag :type="instance.bridge_connected ? 'success' : 'default'" size="small">
                    {{ instance.bridge_connected ? '在线' : '离线' }}
                  </NTag>
                </NDescriptionsItem>
                <NDescriptionsItem label="soul-agent 状态">
                  <NTag
                    :type="instance.soul_agent_status === 'online' ? 'success' : instance.soul_agent_status ? 'warning' : 'default'"
                    size="small"
                  >
                    <span class="mr-1">{{ instance.soul_agent_status === 'online' ? '●' : '○' }}</span>
                    {{ instance.soul_agent_status === 'online' ? '在线' : instance.soul_agent_status || '未知' }}
                  </NTag>
                </NDescriptionsItem>
                <NDescriptionsItem label="soul-agent 最后同步">
                  {{ instance.soul_agent_last_sync ? formatDate(instance.soul_agent_last_sync) : '—' }}
                </NDescriptionsItem>
                <NDescriptionsItem label="ECS ID">
                  <span
                    v-if="instance.ecs_id"
                    class="cursor-pointer text-blue-600 hover:underline"
                    @click="router.push(`/ecs/${instance.ecs_id}`)"
                  >
                    {{ instance.ecs_id }}
                  </span>
                  <span v-else>—</span>
                </NDescriptionsItem>
                <NDescriptionsItem label="灵魂">
                  <div class="flex items-center gap-2">
                    <template v-if="!editingSoul">
                      <span
                        v-if="instance.soul_id"
                        class="cursor-pointer text-blue-600 hover:underline"
                        @click="router.push(`/souls/${instance.soul_id}`)"
                      >
                        {{ instance.soul_id }}
                      </span>
                      <span v-else class="text-gray-400">—</span>
                      <NButton size="tiny" @click="startEditSoul">更换</NButton>
                    </template>
                    <template v-else>
                      <NSelect
                        v-model:value="editSoulValue"
                        :options="soulOptions"
                        placeholder="选择灵魂"
                        clearable
                        filterable
                        style="width: 220px"
                      />
                      <NButton size="tiny" type="primary" :loading="soulSaveLoading" @click="saveSoul">确定</NButton>
                      <NButton size="tiny" @click="cancelEditSoul">取消</NButton>
                    </template>
                  </div>
                  <div v-if="editingSoul" class="mt-1 text-xs text-orange-500">
                    更换灵魂后需重新部署才能生效
                  </div>
                </NDescriptionsItem>
                <NDescriptionsItem label="模型提供商">
                  {{ instance.model_provider || '—' }}
                </NDescriptionsItem>
                <NDescriptionsItem label="模型名称">
                  {{ instance.model_name || '—' }}
                </NDescriptionsItem>
                <NDescriptionsItem label="部署时间">
                  {{ instance.deployed_at ? formatDate(instance.deployed_at) : '—' }}
                </NDescriptionsItem>
                <NDescriptionsItem label="创建时间">
                  {{ formatDate(instance.created_at) }}
                </NDescriptionsItem>
              </NDescriptions>
            </NCard>
          </NTabPane>

          <!-- File Manager Tab -->
          <NTabPane name="files" tab="文件管理">
            <NCard title="soul-agent 文件管理">
              <OpenClawFileManager :instance-id="instanceId" />
            </NCard>
          </NTabPane>

          <!-- Logs Tab -->
          <NTabPane name="logs" tab="容器日志">
            <NCard title="容器日志">
              <template #header-extra>
                <NButton size="small" :loading="logsLoading" @click="handleLoadLogs">
                  刷新日志
                </NButton>
              </template>
              <NCode
                v-if="logs"
                :code="logs"
                language="log"
                style="max-height: 400px; overflow: auto; white-space: pre-wrap"
              />
              <div v-else class="text-gray-400">点击「刷新日志」加载容器输出</div>
            </NCard>
          </NTabPane>

          <!-- Deploy Logs Tab -->
          <NTabPane name="deploy-logs" tab="部署历史">
            <NCard title="部署历史">
              <template #header-extra>
                <NButton size="small" :loading="deployLogsLoading" @click="loadDeployLogs">
                  刷新
                </NButton>
              </template>
              <div v-if="deployLogsLoading && !deployLogs.length" class="py-4 text-center text-gray-400">
                加载中…
              </div>
              <div v-else-if="!deployLogs.length" class="py-4 text-gray-400">暂无部署记录</div>
              <div v-else class="space-y-3">
                <div
                  v-for="log in deployLogs"
                  :key="log.id"
                  class="rounded-lg border p-3"
                >
                  <div class="flex items-center gap-3">
                    <NTag
                      :type="log.status === 'running' ? 'info' : log.status === 'success' ? 'success' : 'error'"
                      size="small"
                    >
                      <span v-if="log.status === 'running'" class="mr-1 animate-spin inline-block">⟳</span>
                      {{ log.status === 'running' ? '进行中' : log.status === 'success' ? '成功' : '失败' }}
                    </NTag>
                    <NTag size="small">{{ log.action }}</NTag>
                    <span class="text-xs text-gray-500">{{ formatDate(log.started_at) }}</span>
                    <span v-if="log.finished_at" class="text-xs text-gray-400">
                      → {{ formatDate(log.finished_at) }}
                    </span>
                  </div>
                  <NCode
                    v-if="log.log_text"
                    :code="log.log_text"
                    language="log"
                    class="mt-2"
                    style="max-height: 200px; overflow: auto; white-space: pre-wrap; font-size: 0.75rem"
                  />
                </div>
              </div>
            </NCard>
          </NTabPane>
        </NTabs>
      </template>
    </NSpin>
  </div>
</template>
