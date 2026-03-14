<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  NCard,
  NTabs,
  NTabPane,
  NButton,
  NInput,
  NSelect,
  useMessage,
} from 'naive-ui'
import { listSouls, getSoul } from '../../api/souls'
import { createTemplate } from '../../api/templates'
import type { SoulListResponse, TemplateCreate } from '../../types'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const soulList = ref<SoulListResponse[]>([])
const soulListLoading = ref(false)
const submitLoading = ref(false)
const baseSoulId = ref<string | null>(null)

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '模板列表', path: '/templates' },
  { label: '创建模板' },
]

const mdTabs = [
  { name: 'SOUL', key: 'soul' },
  { name: 'IDENTITY', key: 'identity' },
  { name: 'USER', key: 'user' },
  { name: 'AGENTS', key: 'agents' },
  { name: 'BOOTSTRAP', key: 'bootstrap' },
  { name: 'TOOLS', key: 'tools' },
  { name: 'HEARTBEAT', key: 'heartbeat' },
]

const form = reactive<Record<string, string>>({
  name: '',
  description: '',
  category: '',
  icon: '📄',
  soul: '',
  identity: '',
  user: '',
  agents: '',
  bootstrap: '',
  tools: '',
  heartbeat: '',
})

const soulOptions = computed(() =>
  soulList.value.map((s) => ({ label: s.name, value: s.id }))
)

async function loadSoulList() {
  soulListLoading.value = true
  try {
    soulList.value = (await listSouls({ limit: 200, offset: 0 })).items
  } finally {
    soulListLoading.value = false
  }
}

async function onSelectBaseSoul(id: string | null) {
  baseSoulId.value = id
  if (!id) return
  try {
    const soul = await getSoul(id)
    form.name = soul.name ?? form.name ?? ''
    form.soul = soul.soul ?? ''
    form.identity = soul.identity ?? ''
    form.user = soul.user ?? ''
    form.agents = soul.agents ?? ''
    form.bootstrap = soul.bootstrap ?? ''
    form.tools = soul.tools ?? ''
    form.heartbeat = soul.heartbeat ?? ''
    message.success('已从灵魂加载内容，可继续编辑')
  } catch {
    message.error('加载灵魂详情失败')
  }
}

function buildPayload(): TemplateCreate {
  return {
    name: (form.name ?? '').trim() || '未命名模板',
    description: (form.description ?? '').trim() || undefined,
    category: (form.category ?? '').trim() || undefined,
    icon: (form.icon ?? '').trim() || undefined,
    soul: form.soul ?? '',
    identity: form.identity ?? '',
    user: form.user ?? '',
    agents: form.agents ?? '',
    bootstrap: form.bootstrap ?? '',
    tools: form.tools ?? '',
    heartbeat: form.heartbeat ?? '',
  }
}

async function handleSubmit() {
  const payload = buildPayload()
  if (!payload.name) {
    message.warning('请填写模板名称')
    return
  }
  submitLoading.value = true
  try {
    const t = await createTemplate(payload)
    message.success('创建成功')
    router.push(`/templates/${t.id}`)
  } catch {
    message.error('创建失败')
  } finally {
    submitLoading.value = false
  }
}

onMounted(loadSoulList)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NCard class="mb-4">
      <div class="space-y-4">
        <div class="flex flex-wrap items-end gap-4">
          <div class="flex flex-col gap-1">
            <span class="text-sm text-gray-500">从灵魂选择作为基础（可选）</span>
            <NSelect
              v-model:value="baseSoulId"
              :options="soulOptions"
              placeholder="选择一条灵魂作为模板基础内容"
              clearable
              filterable
              style="width: 280px"
              :loading="soulListLoading"
              @update:value="onSelectBaseSoul"
            />
          </div>
        </div>
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <span class="text-sm text-gray-600">名称 *</span>
            <NInput v-model:value="form.name" placeholder="模板名称" class="mt-1" />
          </div>
          <div>
            <span class="text-sm text-gray-600">分类</span>
            <NInput v-model:value="form.category" placeholder="如：通用、客服" class="mt-1" />
          </div>
          <div class="sm:col-span-2">
            <span class="text-sm text-gray-600">描述</span>
            <NInput
              v-model:value="form.description"
              type="textarea"
              placeholder="模板描述"
              :autosize="{ minRows: 2 }"
              class="mt-1"
            />
          </div>
          <div>
            <span class="text-sm text-gray-600">图标</span>
            <NInput v-model:value="form.icon" placeholder="📄" class="mt-1" style="width: 80px" />
          </div>
        </div>
      </div>
    </NCard>
    <NCard title="模板定义">
      <NTabs type="line">
        <NTabPane v-for="tab in mdTabs" :key="tab.key" :name="tab.name">
          <NInput
            v-model:value="form[tab.key]"
            type="textarea"
            :placeholder="`${tab.name} 内容（Markdown）`"
            :autosize="{ minRows: 8 }"
            class="font-mono text-sm"
          />
        </NTabPane>
      </NTabs>
      <div class="mt-4 flex justify-end gap-2">
        <NButton @click="router.push('/templates')">取消</NButton>
        <NButton type="primary" :loading="submitLoading" @click="handleSubmit">创建</NButton>
      </div>
    </NCard>
  </div>
</template>
