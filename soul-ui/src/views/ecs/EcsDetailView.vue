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
  useMessage,
  useDialog,
} from 'naive-ui'
import { getEcs, deleteEcs, ecsSshTest, ecsSshExec } from '../../api/ecs'
import type { EcsResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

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

const ecsId = computed(() => route.params.id as string)

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: 'ECS 资源池', path: '/ecs' },
  { label: ecs.value?.name ?? '详情' },
])

function publicIp() {
  const n = ecs.value?.network
  return (n && typeof n === 'object' && (n as Record<string, unknown>).public_ip) as string | undefined
}

onMounted(async () => {
  if (!ecsId.value) return
  loading.value = true
  try {
    ecs.value = await getEcs(ecsId.value)
  } catch {
    message.error('加载失败')
  } finally {
    loading.value = false
  }
})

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
        <div class="flex items-center justify-between">
          <h1 class="text-2xl font-semibold text-gray-800">{{ ecs.name }}</h1>
          <NSpace>
            <NButton @click="router.push(`/ecs/${ecs.id}/edit`)">编辑</NButton>
            <NButton :loading="testingSsh" @click="handleTestSsh">测试连接</NButton>
            <NButton type="error" @click="handleDelete">删除</NButton>
          </NSpace>
        </div>

        <NCard class="mt-4" title="基本信息">
          <NDescriptions :column="2">
            <NDescriptionsItem label="云服务商">{{ ecs.provider }}</NDescriptionsItem>
            <NDescriptionsItem label="地域">{{ ecs.region ?? '—' }}</NDescriptionsItem>
            <NDescriptionsItem label="实例 ID">{{ ecs.instance_id ?? '—' }}</NDescriptionsItem>
            <NDescriptionsItem label="规格">{{ ecs.instance_type ?? '—' }}</NDescriptionsItem>
            <NDescriptionsItem label="状态">
              <NTag :type="ecs.status === 'running' ? 'success' : 'default'">{{ ecs.status }}</NTag>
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
      </template>
    </NSpin>
  </div>
</template>
