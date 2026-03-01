<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NForm, NFormItem, NInput, NButton, NSpace, useMessage } from 'naive-ui'
import { getEcs, updateEcs } from '../../api/ecs'
import type { EcsUpdate } from '../../types'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const loading = ref(false)
const fetchLoading = ref(true)

const ecsId = computed(() => route.params.id as string)

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: 'ECS 资源池', path: '/ecs' },
  { label: '编辑' },
])

const form = reactive<EcsUpdate>({
  name: '',
  description: '',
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
  tags: [],
  status: '',
})

onMounted(async () => {
  if (!ecsId.value) return
  fetchLoading.value = true
  try {
    const ecs = await getEcs(ecsId.value)
    form.name = ecs.name
    form.description = ecs.description ?? ''
    form.region = ecs.region ?? ''
    form.instance_id = ecs.instance_id ?? ''
    form.instance_type = ecs.instance_type ?? ''
    form.status = ecs.status
    form.tags = ecs.tags ?? []
    form.ssh = {
      host: ecs.ssh.host,
      port: ecs.ssh.port,
      username: ecs.ssh.username,
      auth_type: ecs.ssh.auth_type as 'password' | 'key',
      password: '',
    }
  } catch {
    message.error('加载失败')
  } finally {
    fetchLoading.value = false
  }
})

async function submit() {
  if (!form.name?.trim()) {
    message.warning('请输入名称')
    return
  }
  loading.value = true
  try {
    await updateEcs(ecsId.value, {
      name: form.name,
      description: form.description || undefined,
      region: form.region || undefined,
      instance_id: form.instance_id || undefined,
      instance_type: form.instance_type || undefined,
      tags: form.tags?.length ? form.tags : undefined,
      status: form.status || undefined,
      ssh:
        form.ssh?.host && form.ssh?.username
          ? {
              host: form.ssh.host,
              port: form.ssh.port ?? 22,
              username: form.ssh.username,
              auth_type: form.ssh.auth_type ?? 'password',
              password: form.ssh.password || undefined,
            }
          : undefined,
    })
    message.success('保存成功')
    router.push(`/ecs/${ecsId.value}`)
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '保存失败')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NCard v-if="!fetchLoading" title="编辑 ECS">
      <NForm label-placement="left" label-width="100" class="max-w-2xl">
        <NFormItem label="名称" required>
          <NInput v-model:value="form.name" placeholder="名称" />
        </NFormItem>
        <NFormItem label="描述">
          <NInput v-model:value="form.description" type="textarea" />
        </NFormItem>
        <NFormItem label="地域">
          <NInput v-model:value="form.region" placeholder="cn-hangzhou" />
        </NFormItem>
        <NFormItem label="实例 ID">
          <NInput v-model:value="form.instance_id" placeholder="可选" />
        </NFormItem>
        <NFormItem label="规格">
          <NInput v-model:value="form.instance_type" placeholder="可选" />
        </NFormItem>
        <NFormItem label="SSH 地址" required>
          <NInput v-model:value="form.ssh!.host" placeholder="IP 或域名" />
        </NFormItem>
        <NFormItem label="SSH 端口">
          <NInput v-model:value="form.ssh!.port" type="number" />
        </NFormItem>
        <NFormItem label="SSH 用户名" required>
          <NInput v-model:value="form.ssh!.username" placeholder="root" />
        </NFormItem>
        <NFormItem label="认证方式">
          <NInput v-model:value="form.ssh!.auth_type" placeholder="password 或 key" />
        </NFormItem>
        <NFormItem label="新密码（不修改请留空）">
          <NInput v-model:value="form.ssh!.password" type="password" show-password-on="click" placeholder="留空则不修改" />
        </NFormItem>
        <NFormItem label="状态">
          <NInput v-model:value="form.status" placeholder="running / stopped / unknown" />
        </NFormItem>
        <NFormItem>
          <NSpace>
            <NButton type="primary" :loading="loading" @click="submit">保存</NButton>
            <NButton @click="router.push(`/ecs/${ecsId}`)">取消</NButton>
          </NSpace>
        </NFormItem>
      </NForm>
    </NCard>
    <NCard v-else title="加载中…">加载 ECS 信息…</NCard>
  </div>
</template>
