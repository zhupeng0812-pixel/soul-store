<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NCard, NTabs, NTabPane, NButton, NDescriptions, NDescriptionsItem, NTag, NSpin, useMessage, useDialog } from 'naive-ui'
import { getTemplate, forkTemplate, deleteTemplate } from '../../api/templates'
import type { TemplateResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const template = ref<TemplateResponse | null>(null)
const loading = ref(true)

const templateId = computed(() => route.params.id as string)

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: '模板列表', path: '/templates' },
  { label: template.value?.name ?? '详情' },
])

const mdTabs = [
  { name: 'SOUL', key: 'soul' },
  { name: 'IDENTITY', key: 'identity' },
  { name: 'USER', key: 'user' },
  { name: 'AGENTS', key: 'agents' },
  { name: 'BOOTSTRAP', key: 'bootstrap' },
  { name: 'TOOLS', key: 'tools' },
  { name: 'HEARTBEAT', key: 'heartbeat' },
]

async function load() {
  if (!templateId.value) return
  loading.value = true
  try {
    template.value = await getTemplate(templateId.value)
  } catch {
    message.error('加载失败')
  } finally {
    loading.value = false
  }
}

function handleFork() {
  forkTemplate(templateId.value)
    .then((t) => {
      message.success('已派生为新模板')
      router.push(`/templates/${t.id}`)
    })
    .catch(() => message.error('派生失败'))
}

function handleDelete() {
  if (template.value?.is_builtin) {
    message.warning('内置模板不可删除')
    return
  }
  if (!template.value) return
  dialog.warning({
    title: '确认删除',
    content: `确定要删除模板「${template.value.name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteTemplate(templateId.value)
        .then(() => {
          message.success('已删除')
          router.replace('/templates')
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
      <template v-if="template">
        <div class="flex items-center justify-between">
          <h1 class="text-2xl font-semibold text-gray-800">{{ template.icon }} {{ template.name }}</h1>
          <div class="flex items-center gap-2">
            <NTag v-if="template.is_builtin" type="info">内置</NTag>
            <NButton type="primary" @click="router.push(`/souls/create?template=${template.id}`)">用此模板创建灵魂</NButton>
            <NButton @click="handleFork">派生</NButton>
            <NButton v-if="!template.is_builtin" type="error" @click="handleDelete">删除</NButton>
          </div>
        </div>
        <NDescriptions :column="2" class="mt-4">
          <NDescriptionsItem label="描述">{{ template.description || '—' }}</NDescriptionsItem>
          <NDescriptionsItem label="分类">{{ template.category }}</NDescriptionsItem>
          <NDescriptionsItem label="使用次数">{{ template.usage_count }}</NDescriptionsItem>
          <NDescriptionsItem label="更新时间">{{ formatDate(template.updated_at) }}</NDescriptionsItem>
        </NDescriptions>
        <NCard class="mt-4" title="模板定义">
          <NTabs type="line">
            <NTabPane v-for="tab in mdTabs" :key="tab.key" :name="tab.name">
              <pre class="whitespace-pre-wrap rounded bg-gray-50 p-4 text-sm">{{ String((template as Record<string, unknown>)[tab.key] ?? '(空)') }}</pre>
            </NTabPane>
          </NTabs>
        </NCard>
      </template>
    </NSpin>
  </div>
</template>
