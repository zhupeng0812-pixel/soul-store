<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { NForm, NFormItem, NInput, NButton, NSpace, useMessage } from 'naive-ui'
import { createEcs } from '../../api/ecs'
import type { EcsCreate } from '../../types'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const loading = ref(false)

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: 'ECS 资源池', path: '/ecs' },
  { label: '创建 ECS' },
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

async function submit() {
  if (!form.name.trim()) {
    message.warning('请输入名称')
    return
  }
  if (!form.ssh.host.trim()) {
    message.warning('请输入 SSH 地址')
    return
  }
  if (!form.ssh.username.trim()) {
    message.warning('请输入 SSH 用户名')
    return
  }
  if (form.ssh.auth_type === 'password' && !form.ssh.password) {
    message.warning('请输入 SSH 密码')
    return
  }
  loading.value = true
  try {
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
    <NCard title="创建 ECS 实例">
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
        <NFormItem label="SSH 地址" required>
          <NInput v-model:value="form.ssh.host" placeholder="IP 或域名" />
        </NFormItem>
        <NFormItem label="SSH 端口">
          <NInput v-model:value="form.ssh.port" type="number" placeholder="22" />
        </NFormItem>
        <NFormItem label="SSH 用户名" required>
          <NInput v-model:value="form.ssh.username" placeholder="如：root" />
        </NFormItem>
        <NFormItem label="认证方式">
          <NInput v-model:value="form.ssh.auth_type" placeholder="password 或 key" />
        </NFormItem>
        <NFormItem v-if="form.ssh.auth_type === 'password'" label="SSH 密码" required>
          <NInput v-model:value="form.ssh.password" type="password" show-password-on="click" placeholder="密码" />
        </NFormItem>
        <NFormItem>
          <NSpace>
            <NButton type="primary" :loading="loading" @click="submit">创建</NButton>
            <NButton @click="router.push('/ecs')">取消</NButton>
          </NSpace>
        </NFormItem>
      </NForm>
    </NCard>
  </div>
</template>
