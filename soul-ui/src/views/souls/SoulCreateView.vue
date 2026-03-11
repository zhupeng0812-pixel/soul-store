<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  NForm, NFormItem, NInput, NButton, NCard, NSelect, NSpace,
  NGrid, NGi, NTag, NEmpty, NSpin, useMessage,
} from 'naive-ui'
import { listTemplates } from '../../api/templates'
import { createSoul, listSouls } from '../../api/souls'
import type { TemplateListResponse } from '../../types'
import type { SoulCreate } from '../../types'
import { useAuthStore } from '../../stores/auth'
import { isNormalUser } from '../../utils/permission'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const auth = useAuthStore()
const templates = ref<TemplateListResponse[]>([])
const initializing = ref(true)
const loading = ref(false)
const form = ref<SoulCreate & { template_id?: string | null }>({
  name: '',
  template_id: null,
  soul: '',
  identity: '',
  user: '',
  agents: '',
  bootstrap: '',
  tools: '',
  heartbeat: '',
  memory: '',
})

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '灵魂列表', path: '/souls' },
  { label: '创建灵魂' },
]

const templateOptions = ref<Array<{ label: string; value: string }>>([])

const selectedTemplate = computed(() =>
  templates.value.find((t) => t.id === form.value.template_id),
)

const groupedTemplates = computed(() => {
  const groups: Record<string, TemplateListResponse[]> = {}
  templates.value.forEach((t) => {
    const cat = t.category || '未分类'
    if (!groups[cat]) groups[cat] = []
    groups[cat].push(t)
  })
  return groups
})

onMounted(async () => {
  try {
    if (isNormalUser(auth.user)) {
      const existingSouls = await listSouls({ limit: 2, offset: 0 })
      if (existingSouls.length > 0) {
        message.warning('普通用户暂时只能创建一个 Soul，请在个人中心继续编辑已有 Soul')
        await router.replace('/me')
        return
      }
    }

    templates.value = await listTemplates({ limit: 100 })
    templateOptions.value = [
      { label: '（空白创建）', value: '' },
      ...templates.value.map((t) => ({ label: `${t.icon || ''} ${t.name}`, value: t.id })),
    ]
  } catch {
    templateOptions.value = [{ label: '（空白创建）', value: '' }]
  } finally {
    initializing.value = false
  }
})

function selectTemplate(id: string | null) {
  form.value.template_id = id
  if (!id) return
  const tpl = templates.value.find((t) => t.id === id)
  if (!tpl) return
  if (!form.value.name) form.value.name = tpl.name
}

function onSubmit() {
  if (!form.value.name.trim()) {
    message.warning('请输入灵魂名称')
    return
  }
  loading.value = true
  const body: SoulCreate = {
    ...form.value,
    name: form.value.name,
    template_id: form.value.template_id && form.value.template_id !== '' ? form.value.template_id : undefined,
  }
  createSoul(body)
    .then((s) => {
      message.success('创建成功')
      router.push(`/souls/${s.id}`)
    })
    .catch((e) => message.error((e as Error).message || '创建失败'))
    .finally(() => (loading.value = false))
}
</script>

<template>
  <NSpin :show="initializing">
    <div class="max-w-3xl space-y-4">
      <BreadcrumbNav :items="breadcrumbItems" />

      <!-- Template Quick Select -->
      <NCard title="选择模板" size="small">
        <NEmpty v-if="templates.length === 0" size="small" description="暂无模板" />
        <template v-for="(group, category) in groupedTemplates" :key="category">
          <div class="mb-2 text-xs font-medium text-gray-400">{{ category }}</div>
          <NGrid :cols="3" :x-gap="12" :y-gap="12" class="mb-4">
            <NGi v-for="tpl in group" :key="tpl.id">
              <div
                class="cursor-pointer rounded-lg border p-3 transition hover:border-blue-400 hover:shadow-sm"
                :class="form.template_id === tpl.id ? 'border-blue-500 bg-blue-50 shadow-sm' : 'border-gray-200'"
                @click="selectTemplate(tpl.id)"
              >
                <div class="flex items-center gap-2">
                  <span v-if="tpl.icon" class="text-xl">{{ tpl.icon }}</span>
                  <span class="font-medium text-gray-800">{{ tpl.name }}</span>
                </div>
                <div v-if="tpl.description" class="mt-1 line-clamp-2 text-xs text-gray-500">
                  {{ tpl.description }}
                </div>
                <div v-if="tpl.tags?.length" class="mt-1.5 flex flex-wrap gap-1">
                  <NTag v-for="tag in tpl.tags.slice(0, 3)" :key="tag" size="tiny">{{ tag }}</NTag>
                </div>
              </div>
            </NGi>
          </NGrid>
        </template>
        <div
          class="cursor-pointer rounded-lg border border-dashed p-3 text-center text-sm text-gray-400 transition hover:border-gray-400 hover:text-gray-600"
          :class="!form.template_id ? 'border-blue-500 bg-blue-50 text-blue-600' : ''"
          @click="selectTemplate(null)"
        >
          空白创建
        </div>
      </NCard>

      <!-- Form -->
      <NCard>
        <NForm label-placement="top">
          <NFormItem label="灵魂名称" required>
            <NInput v-model:value="form.name" placeholder="请输入名称" />
          </NFormItem>
          <NFormItem v-if="selectedTemplate" label="基于模板">
            <NSpace align="center" :size="8">
              <NTag>{{ selectedTemplate.icon }} {{ selectedTemplate.name }}</NTag>
              <NButton text size="tiny" type="primary" @click="selectTemplate(null)">清除</NButton>
            </NSpace>
          </NFormItem>
          <NFormItem label="模板下拉选择（可选）">
            <NSelect
              v-model:value="form.template_id"
              :options="templateOptions"
              placeholder="选择模板或空白创建"
              clearable
            />
          </NFormItem>
          <NFormItem>
            <NSpace>
              <NButton type="primary" :loading="loading" @click="onSubmit">创建</NButton>
              <NButton @click="router.push('/me')">取消</NButton>
            </NSpace>
          </NFormItem>
        </NForm>
      </NCard>
    </div>
  </NSpin>
</template>
