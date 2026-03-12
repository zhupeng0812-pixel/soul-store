<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NCard,
  NDescriptions,
  NDescriptionsItem,
  NButton,
  NTag,
  NSpin,
  NSpace,
  NInput,
  NCode,
  useMessage,
  useDialog,
} from 'naive-ui'
import { getEcs, deleteEcs, ecsSshTest, ecsSshExec, batchUpdateSoulAgents } from '../../api/ecs'
import type { EcsResourceStats } from '../../api/monitoring'
import type { EcsResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import EcsStatsCard from '../../components/monitoring/EcsStatsCard.vue'
import { getEcsStatusTagType, inferEcsStatusFromStats } from './ecsStatus'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const ecs = ref<EcsResponse | null>(null)
const loading = ref(true)
const testingSsh = ref(false)
const execCommand = ref('')
const execOutput = ref<{ stdout: string; stderr: string; exitCode: number; duration: number } | null>(null)
const execLoading = ref(false)
const liveStatus = ref<string | null>(null)

const batchUpdateLoading = ref(false)
const batchUpdateResult = ref<{ updated: number; failed: number; log?: string; details?: string[] } | null>(null)

const ecsId = computed(() => route.params.id as string)

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: 'ECS 资源池', path: '/ecs' },
  { label: ecs.value?.name ?? '详情' },
])

const displayStatus = computed(() => liveStatus.value ?? ecs.value?.status ?? 'unknown')
const statusTagType = computed(() => getEcsStatusTagType(displayStatus.value))

onMounted(async () => {
  if (!ecsId.value) return
  loading.value = true
  try {
    ecs.value = await getEcs(ecsId.value)
    liveStatus.value = ecs.value.status
  } catch {
    message.error('加载失败')
  } finally {
    loading.value = false
  }
})

function handleStatsUpdated(stats: EcsResourceStats) {
  liveStatus.value = inferEcsStatusFromStats(stats)
}

function handleStatsRefreshError() {
  liveStatus.value = 'unknown'
}

async function handleTestSsh() {
  if (!ecsId.value) return
  testingSsh.value = true
  try {
    const result = await ecsSshTest(ecsId.value)
    if (result.success) {
      message.success(result.message)
      if (result.server_info) {
        message.info(
          `主机名: ${result.server_info.hostname || '—'} | 系统: ${result.server_info.os || '—'}`
        )
      }
    } else {
      message.error(result.message)
    }
  } catch {
    message.error('测试连接失败')
  } finally {
    testingSsh.value = false
  }
}

async function handleExec() {
  if (!ecsId.value || !execCommand.value.trim()) return
  execLoading.value = true
  execOutput.value = null
  try {
    const result = await ecsSshExec(ecsId.value, {
      command: execCommand.value.trim(),
      timeout: 30,
    })
    execOutput.value = {
      stdout: result.stdout,
      stderr: result.stderr,
      exitCode: result.exit_code,
      duration: result.duration_ms,
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '执行失败')
  } finally {
    execLoading.value = false
  }
}

function handleBatchUpdate() {
  dialog.warning({
    title: '批量更新 soul-agent',
    content: '将重新拉取最新镜像并重启该 ECS 上所有 soul-agent sidecar，请确认。',
    positiveText: '确认执行',
    negativeText: '取消',
    onPositiveClick: async () => {
      batchUpdateLoading.value = true
      batchUpdateResult.value = null
      try {
        batchUpdateResult.value = await batchUpdateSoulAgents(ecsId.value)
        const r = batchUpdateResult.value
        message.success(`已完成：${r?.updated ?? 0} 成功，${r?.failed ?? 0} 失败`)
      } catch (e: unknown) {
        const err = e as { response?: { data?: { detail?: string } } }
        message.error(err.response?.data?.detail ?? '批量更新失败')
      } finally {
        batchUpdateLoading.value = false
      }
    },
  })
}

function handleDelete() {
  if (!ecs.value) return
  dialog.warning({
    title: '确认删除',
    content: `确定要删除 ECS「${ecs.value.name}」吗？仅删除记录，不操作云资源。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteEcs(ecsId.value)
        .then(() => {
          message.success('已删除')
          router.replace('/ecs')
        })
        .catch(() => message.error('删除失败'))
    },
  })
}
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <template v-if="ecs">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <NSpace class="ml-auto">
            <NButton @click="router.push(`/ecs/${ecs.id}/edit`)">编辑</NButton>
            <NButton :loading="testingSsh" @click="handleTestSsh">测试连接</NButton>
            <NButton type="error" @click="handleDelete">删除</NButton>
          </NSpace>
        </div>

        <NCard class="mt-4" title="基本信息">
          <NDescriptions :column="2">
            <NDescriptionsItem label="名称">{{ ecs.name }}</NDescriptionsItem>
            <NDescriptionsItem label="云服务商">{{ ecs.provider }}</NDescriptionsItem>
            <NDescriptionsItem label="地域">{{ ecs.region ?? '—' }}</NDescriptionsItem>
            <NDescriptionsItem label="实例 ID">{{ ecs.instance_id ?? '—' }}</NDescriptionsItem>
            <NDescriptionsItem label="规格">{{ ecs.instance_type ?? '—' }}</NDescriptionsItem>
            <NDescriptionsItem label="状态">
              <NTag :type="statusTagType">{{ displayStatus }}</NTag>
            </NDescriptionsItem>
            <NDescriptionsItem label="壳注册">
              <template v-if="ecs.shell_id">
                <NTag type="success">已注册</NTag>
                <NButton text type="primary" size="tiny" @click="router.push(`/shells/${ecs.shell_id}`)">
                  查看壳
                </NButton>
              </template>
              <template v-else>
                <NTag type="default">未注册</NTag>
              </template>
            </NDescriptionsItem>
            <NDescriptionsItem label="创建时间">{{ formatDate(ecs.created_at) }}</NDescriptionsItem>
            <NDescriptionsItem label="更新时间">{{ formatDate(ecs.updated_at) }}</NDescriptionsItem>
          </NDescriptions>
        </NCard>

        <NCard v-if="ecs.network && Object.keys(ecs.network).length" class="mt-4" title="网络">
          <NDescriptions :column="2">
            <NDescriptionsItem label="公网 IP">{{ (ecs.network as Record<string, unknown>)?.public_ip ?? '—' }}</NDescriptionsItem>
            <NDescriptionsItem label="内网 IP">{{ (ecs.network as Record<string, unknown>)?.private_ip ?? '—' }}</NDescriptionsItem>
          </NDescriptions>
        </NCard>

        <NCard class="mt-4" title="SSH 连接">
          <NDescriptions :column="2">
            <NDescriptionsItem label="地址">{{ ecs.ssh.host }}:{{ ecs.ssh.port }}</NDescriptionsItem>
            <NDescriptionsItem label="用户名">{{ ecs.ssh.username }}</NDescriptionsItem>
            <NDescriptionsItem label="认证方式">{{ ecs.ssh.auth_type }}</NDescriptionsItem>
          </NDescriptions>
        </NCard>

        <!-- 资源监控（F7-16） -->
        <EcsStatsCard
          :ecs-id="ecsId"
          title="资源监控"
          class="mt-4"
          :auto-refresh-ms="30000"
          :force-refresh-on-mount="true"
          :force-refresh-on-interval="true"
          @updated="handleStatsUpdated"
          @refresh-error="handleStatsRefreshError"
        />

        <NCard class="mt-4" title="远程终端">
          <div class="space-y-2">
            <NSpace>
              <NInput
                v-model:value="execCommand"
                placeholder="输入命令，如 soul-agent status"
                clearable
                style="min-width: 320px"
                @keyup.enter="handleExec"
              />
              <NButton type="primary" :loading="execLoading" @click="handleExec">执行</NButton>
            </NSpace>
            <div
              v-if="execOutput"
              class="rounded bg-gray-50 p-3 font-mono text-sm whitespace-pre-wrap"
            >
              <div v-if="execOutput.stdout" class="text-gray-800">{{ execOutput.stdout }}</div>
              <div v-if="execOutput.stderr" class="text-red-600">{{ execOutput.stderr }}</div>
              <div class="mt-2 text-gray-500">
                退出码: {{ execOutput.exitCode }} | 耗时: {{ execOutput.duration }}ms
              </div>
            </div>
          </div>
        </NCard>

        <NCard v-if="ecs.tags?.length" class="mt-4" title="标签">
          <NSpace>
            <NTag v-for="t in ecs.tags" :key="t" size="small">{{ t }}</NTag>
          </NSpace>
        </NCard>

        <NCard class="mt-4" title="Soul Agent 管理">
          <NButton :loading="batchUpdateLoading" @click="handleBatchUpdate">
            批量更新所有 soul-agent
          </NButton>
          <div v-if="batchUpdateResult" class="mt-3 space-y-2">
            <div class="text-sm text-gray-700">
              成功: <span class="font-medium text-green-600">{{ batchUpdateResult.updated }}</span>，
              失败: <span class="font-medium text-red-500">{{ batchUpdateResult.failed }}</span>
            </div>
            <NCode
              v-if="batchUpdateResult.log"
              :code="batchUpdateResult.log"
              language="log"
              style="max-height: 200px; overflow: auto; white-space: pre-wrap"
            />
          </div>
        </NCard>
      </template>
    </NSpin>
  </div>
</template>
