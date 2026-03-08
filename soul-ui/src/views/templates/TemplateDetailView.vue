<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NCard,
  NTabs,
  NTabPane,
  NButton,
  NInput,
  NDescriptions,
  NDescriptionsItem,
  NTag,
  NSpin,
  useMessage,
  useDialog,
} from 'naive-ui'
import { getTemplate, forkTemplate, deleteTemplate, updateTemplate } from '../../api/templates'
import type { TemplateResponse, TemplateUpdate } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const template = ref<TemplateResponse | null>(null)
const loading = ref(true)
const editing = ref(false)
const saveLoading = ref(false)
const editForm = ref<Record<string, string>>({
  name: '',
  description: '',
  category: '',
  icon: '',
  soul: '',
  identity: '',
  user: '',
  agents: '',
  bootstrap: '',
  tools: '',
  heartbeat: '',
})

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

function syncFormFromTemplate(t: TemplateResponse) {
  editForm.value = {
    name: t.name,
    description: t.description ?? '',
    category: t.category ?? '',
    icon: t.icon ?? '',
    soul: t.soul ?? '',
    identity: t.identity ?? '',
    user: t.user ?? '',
    agents: t.agents ?? '',
    bootstrap: t.bootstrap ?? '',
    tools: t.tools ?? '',
    heartbeat: t.heartbeat ?? '',
  }
}

async function load() {
  if (!templateId.value) return
  loading.value = true
  try {
    const t = await getTemplate(templateId.value)
    template.value = t
    syncFormFromTemplate(t)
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

function handleEdit() {
  editing.value = true
  if (template.value) syncFormFromTemplate(template.value)
}

function handleCancelEdit() {
  editing.value = false
  if (template.value) syncFormFromTemplate(template.value)
}

function buildUpdatePayload(): TemplateUpdate {
  const f = editForm.value
  return {
    name: (f.name ?? '').trim() || undefined,
    description: (f.description ?? '').trim() || undefined,
    category: (f.category ?? '').trim() || undefined,
    icon: (f.icon ?? '').trim() || undefined,
    soul: f.soul ?? '',
    identity: f.identity ?? '',
    user: f.user ?? '',
    agents: f.agents ?? '',
    bootstrap: f.bootstrap ?? '',
    tools: f.tools ?? '',
    heartbeat: f.heartbeat ?? '',
  }
}

async function handleSave() {
  saveLoading.value = true
  try {
    const updated = await updateTemplate(templateId.value, buildUpdatePayload())
    template.value = updated
    syncFormFromTemplate(updated)
    editing.value = false
    message.success('已保存')
  } catch {
    message.error('保存失败')
  } finally {
    saveLoading.value = false
  }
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
watch(templateId, load)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <template v-if="template">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div v-if="editing" class="flex items-center gap-2">
            <NInput v-model:value="editForm.icon" placeholder="图标" style="width: 60px" />
            <NInput v-model:value="editForm.name" placeholder="名称" style="width: 240px" />
          </div>
          <div class="ml-auto flex items-center gap-2">
            <NTag v-if="template.is_builtin" type="info">内置</NTag>
            <template v-if="!editing">
              <NButton type="primary" @click="router.push(`/souls/create?template=${template.id}`)">用此模板创建灵魂</NButton>
              <NButton @click="handleFork">派生</NButton>
              <NButton v-if="!template.is_builtin" @click="handleEdit">编辑</NButton>
              <NButton v-if="!template.is_builtin" type="error" @click="handleDelete">删除</NButton>
            </template>
            <template v-else>
              <NButton :loading="saveLoading" type="primary" @click="handleSave">保存</NButton>
              <NButton @click="handleCancelEdit">取消</NButton>
            </template>
          </div>
        </div>
        <NDescriptions v-if="!editing" :column="2" class="mt-4">
          <NDescriptionsItem label="名称">{{ template.icon }} {{ template.name }}</NDescriptionsItem>
          <NDescriptionsItem label="描述">{{ template.description || '—' }}</NDescriptionsItem>
          <NDescriptionsItem label="分类">{{ template.category }}</NDescriptionsItem>
          <NDescriptionsItem label="使用次数">{{ template.usage_count }}</NDescriptionsItem>
          <NDescriptionsItem label="更新时间">{{ formatDate(template.updated_at) }}</NDescriptionsItem>
        </NDescriptions>
        <div v-else class="mt-4 flex flex-wrap gap-4">
          <div>
            <span class="text-sm text-gray-600">描述</span>
            <NInput v-model:value="editForm.description" type="textarea" :autosize="{ minRows: 2 }" class="mt-1" style="width: 320px" />
          </div>
          <div>
            <span class="text-sm text-gray-600">分类</span>
            <NInput v-model:value="editForm.category" class="mt-1" style="width: 160px" />
          </div>
        </div>
        <NCard class="mt-4" title="模板定义">
          <NTabs type="line">
            <NTabPane v-for="tab in mdTabs" :key="tab.key" :name="tab.name">
              <pre v-if="!editing" class="whitespace-pre-wrap rounded bg-gray-50 p-4 text-sm">{{ String((template as Record<string, unknown>)[tab.key] ?? '(空)') }}</pre>
              <NInput
                v-else
                v-model:value="editForm[tab.key]"
                type="textarea"
                :autosize="{ minRows: 8 }"
                class="font-mono text-sm"
              />
            </NTabPane>
          </NTabs>
        </NCard>
      </template>
    </NSpin>
  </div>
</template>
