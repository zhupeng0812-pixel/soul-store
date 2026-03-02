<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NCard, NDescriptions, NDescriptionsItem, NButton, NTag, NSpin, NSpace,
  NInput, useMessage, useDialog,
} from 'naive-ui'
import { getShell, updateShell, deleteShell } from '../../api/shells'
import type { ShellResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const shell = ref<ShellResponse | null>(null)
const loading = ref(true)

// Name editing state
const editingName = ref(false)
const editNameValue = ref('')
const nameSaveLoading = ref(false)

const shellId = computed(() => route.params.id as string)

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: '壳列表', path: '/shells' },
  { label: shell.value?.name ?? '详情' },
])

onMounted(async () => {
  if (!shellId.value) return
  loading.value = true
  try {
    shell.value = await getShell(shellId.value)
  } catch {
    message.error('加载失败')
  } finally {
    loading.value = false
  }
})

function startEditName() {
  if (!shell.value) return
  editingName.value = true
  editNameValue.value = shell.value.name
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
    const updated = await updateShell(shellId.value, { name: editNameValue.value.trim() })
    shell.value = updated
    editingName.value = false
    message.success('名称已更新')
  } catch {
    message.error('保存失败')
  } finally {
    nameSaveLoading.value = false
  }
}

function handleDelete() {
  if (!shell.value) return
  dialog.warning({
    title: '确认注销',
    content: `确定要注销壳「${shell.value.name}」吗？此操作不可恢复。`,
    positiveText: '确认注销',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteShell(shellId.value)
        .then(() => {
          message.success('已注销')
          router.replace('/shells')
        })
        .catch(() => message.error('注销失败'))
    },
  })
}
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <template v-if="shell">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-3">
            <template v-if="!editingName">
              <h1 class="text-2xl font-semibold text-gray-800">{{ shell.name }}</h1>
              <NButton size="small" @click="startEditName">编辑名称</NButton>
            </template>
            <template v-else>
              <NInput
                v-model:value="editNameValue"
                placeholder="壳名称"
                style="width: 280px"
                @keyup.enter="saveName"
                @keyup.escape="cancelEditName"
              />
              <NButton size="small" type="primary" :loading="nameSaveLoading" @click="saveName">保存</NButton>
              <NButton size="small" @click="cancelEditName">取消</NButton>
            </template>
          </div>
          <NSpace>
            <NButton type="primary" @click="router.push(`/shells/${shell.id}/files`)">文件管理</NButton>
            <NButton type="error" @click="handleDelete">注销</NButton>
          </NSpace>
        </div>
        <NCard class="mt-4" title="基本信息">
          <NDescriptions :column="2">
            <NDescriptionsItem label="类型">{{ shell.agent_type }}</NDescriptionsItem>
            <NDescriptionsItem label="来源">{{ shell.source }}</NDescriptionsItem>
            <NDescriptionsItem label="状态">
              <NTag :type="(shell.health?.status as string) === 'online' ? 'success' : 'default'">
                {{ (shell.health?.status as string) ?? 'unknown' }}
              </NTag>
            </NDescriptionsItem>
            <NDescriptionsItem label="最后心跳">{{ shell.health?.last_heartbeat ? formatDate(String(shell.health.last_heartbeat)) : '—' }}</NDescriptionsItem>
            <NDescriptionsItem label="创建时间">{{ formatDate(shell.created_at) }}</NDescriptionsItem>
            <NDescriptionsItem label="更新时间">{{ formatDate(shell.updated_at) }}</NDescriptionsItem>
          </NDescriptions>
        </NCard>
        <NCard v-if="Object.keys(shell.endpoints || {}).length" class="mt-4" title="端点">
          <pre class="rounded bg-gray-50 p-4 text-sm">{{ JSON.stringify(shell.endpoints, null, 2) }}</pre>
        </NCard>
        <NCard v-if="Object.keys(shell.capabilities || {}).length" class="mt-4" title="能力">
          <pre class="rounded bg-gray-50 p-4 text-sm">{{ JSON.stringify(shell.capabilities, null, 2) }}</pre>
        </NCard>
      </template>
    </NSpin>
  </div>
</template>
