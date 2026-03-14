<script setup lang="ts">
import { ref, reactive, computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  NForm, NFormItem, NInput, NButton, NSpace, NCard, NAlert,
  NTag, NDivider, NSelect, useMessage,
} from 'naive-ui'
import { createEcs, ecsSshTest, ecsSshExec } from '../../api/ecs'
import type { EcsCreate } from '../../types'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import { formatDockerDaemonCheckDetail } from './dockerChecks'

const router = useRouter()
const message = useMessage()
const loading = ref(false)

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: 'ECS 资源池', path: '/ecs' },
  { label: '创建 ECS' },
]

const authTypeOptions = [
  { label: '密码', value: 'password' },
  { label: '密钥', value: 'key' },
]

const form = reactive<EcsCreate>({
  name: '',
  description: '',
  provider: 'aliyun',
  region: '',
  instance_id: '',
  instance_type: '',
  ssh: {
    host: '',
    port: 22,
    username: 'root',
    auth_type: 'password',
    password: '',
  },
  network: {},
  hardware: {},
  tags: [],
})

interface CheckItem {
  label: string
  status: 'idle' | 'checking' | 'pass' | 'fail'
  detail: string
}

const checks = ref<CheckItem[]>([
  { label: 'SSH 连接', status: 'idle', detail: '' },
  { label: 'Docker 已安装', status: 'idle', detail: '' },
  { label: 'Docker 服务运行中', status: 'idle', detail: '' },
  { label: '磁盘空间 > 1 GB', status: 'idle', detail: '' },
])

const showChecks = ref(false)
const checking = ref(false)
const createdEcsId = ref<string | null>(null)

const sshFormValid = computed(
  () => form.ssh.host.trim() && form.ssh.username.trim() &&
    (form.ssh.auth_type !== 'password' || !!form.ssh.password),
)

const allChecksPassed = computed(() => checks.value.every((c) => c.status === 'pass'))

async function runChecks() {
  if (!form.name.trim()) {
    message.warning('请先输入名称')
    return
  }
  if (!sshFormValid.value) {
    message.warning('请填写完整的 SSH 信息')
    return
  }

  showChecks.value = true
  checking.value = true
  checks.value.forEach((c) => { c.status = 'checking'; c.detail = '' })

  loading.value = true
  let ecsId = createdEcsId.value
  try {
    if (!ecsId) {
      const created = await createEcs(form)
      ecsId = created.id
      createdEcsId.value = ecsId
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    checks.value.forEach((c) => { c.status = 'fail'; c.detail = err.response?.data?.detail ?? '创建失败' })
    loading.value = false
    checking.value = false
    return
  }
  loading.value = false

  // 1. SSH test
  try {
    const result = await ecsSshTest(ecsId)
    checks.value[0]!.status = result.success ? 'pass' : 'fail'
    checks.value[0]!.detail = result.message
    if (!result.success) {
      checks.value.slice(1).forEach((c) => { c.status = 'fail'; c.detail = 'SSH 连接失败，无法检测' })
      checking.value = false
      return
    }
  } catch {
    checks.value[0]!.status = 'fail'
    checks.value[0]!.detail = '测试请求异常'
    checks.value.slice(1).forEach((c) => { c.status = 'fail'; c.detail = 'SSH 连接失败' })
    checking.value = false
    return
  }

  // 2. Docker installed
  try {
    const res = await ecsSshExec(ecsId, { command: 'docker --version', timeout: 10 })
    if (res.exit_code === 0) {
      checks.value[1]!.status = 'pass'
      checks.value[1]!.detail = res.stdout.trim()
    } else {
      checks.value[1]!.status = 'fail'
      checks.value[1]!.detail = 'Docker 未安装'
    }
  } catch {
    checks.value[1]!.status = 'fail'
    checks.value[1]!.detail = '检测失败'
  }

  // 3. Docker running
  try {
    const res = await ecsSshExec(ecsId, { command: 'docker info --format "{{.ServerVersion}}"', timeout: 10 })
    if (res.exit_code === 0) {
      checks.value[2]!.status = 'pass'
      checks.value[2]!.detail = `v${res.stdout.trim()}`
    } else {
      checks.value[2]!.status = 'fail'
      checks.value[2]!.detail = formatDockerDaemonCheckDetail(res.stderr, form.ssh.username)
    }
  } catch {
    checks.value[2]!.status = 'fail'
    checks.value[2]!.detail = '检测失败'
  }

  // 4. Disk space
  try {
    const res = await ecsSshExec(ecsId, { command: "df -BG / | tail -1 | awk '{print $4}'", timeout: 10 })
    if (res.exit_code === 0) {
      const gb = parseInt(res.stdout.replace('G', ''))
      checks.value[3]!.status = gb >= 1 ? 'pass' : 'fail'
      checks.value[3]!.detail = `可用 ${res.stdout.trim()}`
    } else {
      checks.value[3]!.status = 'fail'
      checks.value[3]!.detail = '检测失败'
    }
  } catch {
    checks.value[3]!.status = 'fail'
    checks.value[3]!.detail = '检测失败'
  }

  checking.value = false
}

function goToDetail() {
  if (createdEcsId.value) {
    router.push(`/ecs/${createdEcsId.value}`)
  }
}

async function submit() {
  if (!form.name.trim()) {
    message.warning('请输入名称')
    return
  }
  if (!sshFormValid.value) {
    message.warning('请填写完整的 SSH 信息')
    return
  }
  loading.value = true
  try {
    if (createdEcsId.value) {
      message.success('ECS 已创建')
      router.push(`/ecs/${createdEcsId.value}`)
      return
    }
    const created = await createEcs(form)
    message.success('创建成功')
    router.push(`/ecs/${created.id}`)
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '创建失败')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NCard>
      <NForm label-placement="left" label-width="100" class="max-w-2xl">
        <NFormItem label="名称" required>
          <NInput v-model:value="form.name" placeholder="如：开发机-杭州" />
        </NFormItem>
        <NFormItem label="描述">
          <NInput v-model:value="form.description" type="textarea" placeholder="可选" />
        </NFormItem>
        <NFormItem label="云服务商">
          <NInput v-model:value="form.provider" disabled placeholder="aliyun" />
        </NFormItem>
        <NFormItem label="地域">
          <NInput v-model:value="form.region" placeholder="如：cn-hangzhou" />
        </NFormItem>
        <NFormItem label="实例 ID">
          <NInput v-model:value="form.instance_id" placeholder="云控制台实例 ID，可选" />
        </NFormItem>
        <NFormItem label="规格">
          <NInput v-model:value="form.instance_type" placeholder="如：ecs.g7.large，可选" />
        </NFormItem>

        <NDivider>SSH 连接</NDivider>

        <NFormItem label="SSH 地址" required>
          <NInput v-model:value="form.ssh.host" placeholder="IP 或域名" />
        </NFormItem>
        <NFormItem label="SSH 端口">
          <NInput v-model:value="(form.ssh as any).port" placeholder="22" />
        </NFormItem>
        <NFormItem label="SSH 用户名" required>
          <NInput v-model:value="form.ssh.username" placeholder="如：root" />
        </NFormItem>
        <NFormItem label="认证方式">
          <NSelect
            v-model:value="form.ssh.auth_type"
            :options="authTypeOptions"
          />
        </NFormItem>
        <NFormItem v-if="form.ssh.auth_type === 'password'" label="SSH 密码" required>
          <NInput v-model:value="form.ssh.password" type="password" show-password-on="click" placeholder="密码" />
        </NFormItem>

        <NDivider>前置检查</NDivider>

        <div v-if="showChecks" class="mb-4 space-y-2">
          <div v-for="(c, i) in checks" :key="i" class="flex items-center gap-2 text-sm">
            <NTag
              :type="c.status === 'pass' ? 'success' : c.status === 'fail' ? 'error' : c.status === 'checking' ? 'warning' : 'default'"
              size="small"
              class="w-16 text-center"
            >
              {{ c.status === 'checking' ? '检测中' : c.status === 'pass' ? '通过' : c.status === 'fail' ? '失败' : '待检' }}
            </NTag>
            <span class="font-medium text-gray-700">{{ c.label }}</span>
            <span v-if="c.detail" class="text-xs text-gray-400">{{ c.detail }}</span>
          </div>

          <NAlert v-if="allChecksPassed" type="success" class="mt-2">
            所有检查通过，ECS 已创建。
          </NAlert>
          <NAlert v-else-if="!checking && checks.some(c => c.status === 'fail')" type="warning" class="mt-2">
            部分检查未通过，请修复后重试或直接创建。
          </NAlert>
        </div>

        <NFormItem>
          <NSpace>
            <NButton
              :loading="checking"
              :disabled="!form.name.trim() || !sshFormValid"
              @click="runChecks"
            >
              前置检查
            </NButton>
            <NButton
              v-if="createdEcsId"
              type="primary"
              @click="goToDetail"
            >
              查看详情
            </NButton>
            <NButton
              v-else
              type="primary"
              :loading="loading"
              @click="submit"
            >
              直接创建
            </NButton>
            <NButton @click="router.push('/ecs')">取消</NButton>
          </NSpace>
        </NFormItem>
      </NForm>
    </NCard>
  </div>
</template>
