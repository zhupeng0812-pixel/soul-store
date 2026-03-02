<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NCard, NTabs, NTabPane, NButton, NSpace, NSpin,
  NDescriptions, NDescriptionsItem, NInput, useMessage, useDialog,
} from 'naive-ui'
import { getSoul, listSoulVersions, deleteSoul, exportSoul, saveAsTemplate, patchSoul } from '../../api/souls'
import type { SoulResponse, SoulVersionResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const soul = ref<SoulResponse | null>(null)
const versions = ref<SoulVersionResponse[]>([])
const loading = ref(true)
const exporting = ref(false)

const soulId = computed(() => route.params.id as string)

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: '灵魂列表', path: '/souls' },
  { label: soul.value?.name ?? '详情' },
])

const mdTabs = [
  { name: 'SOUL', key: 'soul' },
  { name: 'IDENTITY', key: 'identity' },
  { name: 'USER', key: 'user' },
  { name: 'AGENTS', key: 'agents' },
  { name: 'BOOTSTRAP', key: 'bootstrap' },
  { name: 'TOOLS', key: 'tools' },
  { name: 'HEARTBEAT', key: 'heartbeat' },
  { name: 'MEMORY', key: 'memory' },
]

// Editing state per tab key
const editingTab = ref<string | null>(null)
const tabEditValues = ref<Record<string, string>>({})
const tabSaveLoading = ref(false)

// Name editing state
const editingName = ref(false)
const editNameValue = ref('')
const nameSaveLoading = ref(false)

async function load() {
  if (!soulId.value) return
  loading.value = true
  try {
    const [s, v] = await Promise.all([
      getSoul(soulId.value),
      listSoulVersions(soulId.value),
    ])
    soul.value = s
    versions.value = v
  } catch {
    message.error('加载失败')
  } finally {
    loading.value = false
  }
}

function startEditTab(key: string) {
  if (!soul.value) return
  editingTab.value = key
  tabEditValues.value[key] = String((soul.value as Record<string, unknown>)[key] ?? '')
}

function cancelEditTab() {
  editingTab.value = null
}

async function saveTab(key: string) {
  if (!soul.value) return
  tabSaveLoading.value = true
  try {
    const updated = await patchSoul(soulId.value, { [key]: tabEditValues.value[key] })
    soul.value = updated
    editingTab.value = null
    message.success('保存成功')
  } catch {
    message.error('保存失败')
  } finally {
    tabSaveLoading.value = false
  }
}

function startEditName() {
  if (!soul.value) return
  editingName.value = true
  editNameValue.value = soul.value.name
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
    const updated = await patchSoul(soulId.value, { name: editNameValue.value.trim() })
    soul.value = updated
    editingName.value = false
    message.success('名称已更新')
  } catch {
    message.error('保存失败')
  } finally {
    nameSaveLoading.value = false
  }
}

function handleExport() {
  if (!soulId.value) return
  exporting.value = true
  exportSoul(soulId.value)
    .then((data) => {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = `soul-${soul.value?.name ?? soulId.value}.json`
      a.click()
      URL.revokeObjectURL(a.href)
      message.success('导出成功')
    })
    .catch(() => message.error('导出失败'))
    .finally(() => (exporting.value = false))
}

function handleSaveAsTemplate() {
  if (!soulId.value) return
  saveAsTemplate(soulId.value)
    .then((t) => {
      message.success('已保存为模板')
      router.push(`/templates/${t.id}`)
    })
    .catch(() => message.error('保存失败'))
}

function handleDelete() {
  if (!soul.value) return
  dialog.warning({
    title: '确认删除',
    content: `确定要删除灵魂「${soul.value.name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteSoul(soulId.value)
        .then(() => {
          message.success('已删除')
          router.replace('/souls')
        })
        .catch(() => message.error('删除失败'))
    },
  })
}

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <template v-if="soul">
        <!-- Header: name + action buttons -->
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-3">
            <template v-if="!editingName">
              <h1 class="text-2xl font-semibold text-gray-800">{{ soul.name }}</h1>
              <NButton size="small" @click="startEditName">编辑名称</NButton>
            </template>
            <template v-else>
              <NInput
                v-model:value="editNameValue"
                placeholder="灵魂名称"
                style="width: 280px"
                @keyup.enter="saveName"
                @keyup.escape="cancelEditName"
              />
              <NButton size="small" type="primary" :loading="nameSaveLoading" @click="saveName">保存</NButton>
              <NButton size="small" @click="cancelEditName">取消</NButton>
            </template>
          </div>
          <NSpace>
            <NButton :loading="exporting" @click="handleExport">导出</NButton>
            <NButton @click="handleSaveAsTemplate">保存为模板</NButton>
            <NButton type="error" @click="handleDelete">删除</NButton>
          </NSpace>
        </div>

        <NDescriptions :column="2" class="mt-4">
          <NDescriptionsItem label="版本">{{ soul.version }}</NDescriptionsItem>
          <NDescriptionsItem label="来源模板">{{ soul.template_id ?? '—' }}</NDescriptionsItem>
          <NDescriptionsItem label="创建时间">{{ formatDate(soul.created_at) }}</NDescriptionsItem>
          <NDescriptionsItem label="更新时间">{{ formatDate(soul.updated_at) }}</NDescriptionsItem>
        </NDescriptions>

        <NCard class="mt-4" title="灵魂定义">
          <NTabs type="line">
            <NTabPane v-for="tab in mdTabs" :key="tab.key" :name="tab.name">
              <template v-if="editingTab !== tab.key">
                <pre class="whitespace-pre-wrap rounded bg-gray-50 p-4 text-sm">{{ String((soul as Record<string, unknown>)[tab.key] ?? '(空)') }}</pre>
                <div class="mt-2">
                  <NButton size="small" @click="startEditTab(tab.key)">编辑</NButton>
                </div>
              </template>
              <template v-else>
                <NInput
                  v-model:value="tabEditValues[tab.key]"
                  type="textarea"
                  :autosize="{ minRows: 10 }"
                  class="font-mono text-sm"
                />
                <div class="mt-2 flex gap-2">
                  <NButton size="small" type="primary" :loading="tabSaveLoading" @click="saveTab(tab.key)">保存</NButton>
                  <NButton size="small" @click="cancelEditTab">取消</NButton>
                </div>
              </template>
            </NTabPane>
          </NTabs>
        </NCard>

        <NCard v-if="versions.length" class="mt-4" title="版本历史">
          <ul class="space-y-2">
            <li
              v-for="v in versions"
              :key="v.id"
              class="flex justify-between rounded px-3 py-2 text-sm"
            >
              <span>v{{ v.version }} · {{ v.change_summary || '(无说明)' }}</span>
              <span class="text-gray-500">{{ formatDate(v.created_at) }}</span>
            </li>
          </ul>
        </NCard>
      </template>
    </NSpin>
  </div>
</template>
