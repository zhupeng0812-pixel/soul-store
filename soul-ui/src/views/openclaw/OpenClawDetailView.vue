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
  useMessage,
  useDialog,
} from 'naive-ui'
import {
  getOpenClawInstance,
  deployOpenClawInstance,
  stopOpenClawInstance,
  restartOpenClawInstance,
  getOpenClawInstanceLogs,
} from '../../api/openclaw'
import { deleteShell } from '../../api/shells'
import type { OpenClawInstanceResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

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

onMounted(async () => {
  await refresh()
  if (isDeploying.value) startPolling()
})

onUnmounted(stopPolling)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <template v-if="instance">
        <div class="flex items-center justify-between">
          <h2 class="text-xl font-semibold">{{ instance.name }}</h2>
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
            <NDescriptionsItem label="灵魂 ID">
              <span
                v-if="instance.soul_id"
                class="cursor-pointer text-blue-600 hover:underline"
                @click="router.push(`/souls/${instance.soul_id}`)"
              >
                {{ instance.soul_id }}
              </span>
              <span v-else>—</span>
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
      </template>
    </NSpin>
  </div>
</template>
