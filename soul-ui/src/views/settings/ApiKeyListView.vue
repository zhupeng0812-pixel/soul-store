<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { NCard, NButton, NInput, NModal, NForm, NFormItem, NSpin, useMessage } from 'naive-ui'
import { listApiKeys, createApiKey, deleteApiKey } from '../../api/apikeys'
import type { ApiKeyListResponse, ApiKeyCreateResponse } from '../../types'
import { formatDate } from '../../utils/format'

const message = useMessage()
const list = ref<ApiKeyListResponse[]>([])
const loading = ref(true)
const showCreate = ref(false)
const createName = ref('')
const createLoading = ref(false)
const createdKey = ref<ApiKeyCreateResponse | null>(null)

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
  createApiKey({ name: createName.value.trim() })
    .then((res) => {
      createdKey.value = res
      message.success('创建成功，请妥善保存 Key（仅显示一次）')
      load()
    })
    .catch(() => message.error('创建失败'))
    .finally(() => {
      createLoading.value = false
      showCreate.value = false
      createName.value = ''
    })
}

function handleCloseCreate() {
  showCreate.value = false
  createdKey.value = null
  createName.value = ''
}

function handleDelete(id: string) {
  if (!confirm('确定吊销该 API Key？')) return
  deleteApiKey(id)
    .then(() => {
      message.success('已吊销')
      load()
    })
    .catch(() => message.error('吊销失败'))
}

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <div class="flex items-center justify-between">
      <h1 class="text-2xl font-semibold text-gray-800">API Key</h1>
      <NButton type="primary" @click="showCreate = true">创建 API Key</NButton>
    </div>
    <NSpin :show="loading">
      <NCard v-if="list.length">
        <ul class="space-y-2">
          <li
            v-for="k in list"
            :key="k.id"
            class="flex items-center justify-between rounded px-3 py-2 hover:bg-gray-50"
          >
            <span>{{ k.name }} · {{ k.prefix }}*** · {{ formatDate(k.created_at) }}</span>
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
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreate">创建</NButton>
        </NFormItem>
      </NForm>
      <div v-else>
        <p class="text-red-600 font-medium">请复制并妥善保存，此 Key 仅显示一次：</p>
        <pre class="mt-2 rounded bg-gray-100 p-4 text-sm break-all">{{ createdKey.key }}</pre>
        <NButton class="mt-4" @click="handleCloseCreate">关闭</NButton>
      </div>
    </NModal>
  </div>
</template>
