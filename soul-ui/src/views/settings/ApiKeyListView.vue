<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { NCard, NButton, NInput, NModal, NForm, NFormItem, NSpin, NSelect, useMessage, useDialog } from 'naive-ui'
import { listApiKeys, createApiKey, deleteApiKey } from '../../api/apikeys'
import type { ApiKeyListResponse, ApiKeyCreateResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()
const dialog = useDialog()
const list = ref<ApiKeyListResponse[]>([])
const loading = ref(true)
const showCreate = ref(false)
const createName = ref('')
const createPermissions = ref<string[]>([])
const createLoading = ref(false)
const createdKey = ref<ApiKeyCreateResponse | null>(null)
const search = ref('')

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: 'API Key' },
]

const filteredList = computed(() => {
  const base = list.value.filter((k) => !search.value || k.name.toLowerCase().includes(search.value.toLowerCase()))
  return [...base].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
})

const permissionOptions = [
  'user:read',
  'user:create',
  'user:update',
  'user:delete',
  'role:read',
  'role:create',
  'role:update',
  'role:delete',
  'soul:read',
  'soul:create',
  'soul:update',
  'soul:delete',
  'template:read',
  'template:create',
  'template:update',
  'template:delete',
  'shell:read',
  'shell:create',
  'shell:update',
  'shell:delete',
  'shell:deploy',
  'shell:stop',
  'shell:restart',
  'shell:logs',
  'ecs:read',
  'ecs:create',
  'ecs:update',
  'ecs:delete',
  'ecs:exec',
  'model:read',
  'model:write',
  'monitor:read',
  'audit:read',
  'quota:read',
  'quota:update',
  'alert:read',
].map((value) => ({ label: value, value }))

async function load() {
  loading.value = true
  try {
    list.value = await listApiKeys()
  } finally {
    loading.value = false
  }
}

function handleCreate() {
  if (!createName.value.trim()) {
    message.warning('请输入名称')
    return
  }
  createLoading.value = true
  createApiKey({
    name: createName.value.trim(),
    permissions: createPermissions.value.length ? [...createPermissions.value] : undefined,
  })
    .then((res) => {
      createdKey.value = res
      message.success('创建成功，请妥善保存 Key（仅显示一次）')
      createName.value = ''
      createPermissions.value = []
      load()
    })
    .catch(() => message.error('创建失败'))
    .finally(() => {
      createLoading.value = false
    })
}

function handleCloseCreate() {
  showCreate.value = false
  createdKey.value = null
  createName.value = ''
  createPermissions.value = []
}

function handleDelete(id: string) {
  dialog.warning({
    title: '确认吊销',
    content: '确定要吊销该 API Key？吊销后将无法恢复。',
    positiveText: '确认吊销',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteApiKey(id)
        .then(() => {
          message.success('已吊销')
          load()
        })
        .catch(() => message.error('吊销失败'))
    },
  })
}

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <div class="flex items-center justify-between">
      <NButton type="primary" @click="showCreate = true">新增</NButton>
    </div>
    <div class="flex gap-4">
      <NInput
        v-model:value="search"
        placeholder="搜索名称"
        clearable
        style="max-width: 240px"
      />
    </div>
    <NSpin :show="loading">
      <NCard v-if="filteredList.length">
        <ul class="space-y-2">
          <li
            v-for="k in filteredList"
            :key="k.id"
            class="flex items-center justify-between rounded px-3 py-2 hover:bg-gray-50"
          >
            <span>{{ k.name }} · {{ k.key_prefix }}*** · {{ formatDate(k.created_at) }}</span>
            <NButton size="small" type="error" @click="handleDelete(k.id)">吊销</NButton>
          </li>
        </ul>
      </NCard>
      <p v-else class="text-gray-500">暂无 API Key</p>
    </NSpin>

    <NModal :show="showCreate" title="创建 API Key" @update:show="(v: boolean) => !v && handleCloseCreate()">
      <NForm v-if="!createdKey" label-placement="top">
        <NFormItem label="名称">
          <NInput v-model:value="createName" placeholder="例如：Soul-Agent" />
        </NFormItem>
        <NFormItem label="权限子集">
          <NSelect
            v-model:value="createPermissions"
            multiple
            filterable
            clearable
            :options="permissionOptions"
            placeholder="留空表示继承当前账号权限"
          />
        </NFormItem>
        <p class="mb-3 text-xs text-gray-500">
          只允许选择当前账号已有权限；普通用户表单不涉及资源归属字段。
        </p>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreate">创建</NButton>
        </NFormItem>
      </NForm>
      <div v-else>
        <p class="text-red-600 font-medium">请复制并妥善保存，此 Key 仅显示一次：</p>
        <pre class="mt-2 rounded bg-gray-100 p-4 text-sm break-all">{{ createdKey.key }}</pre>
        <p class="mt-2 text-xs text-gray-500">
          权限：{{ createdKey.permissions?.length ? createdKey.permissions.join(', ') : '继承当前账号权限' }}
        </p>
        <NButton class="mt-4" @click="handleCloseCreate">关闭</NButton>
      </div>
    </NModal>
  </div>
</template>
