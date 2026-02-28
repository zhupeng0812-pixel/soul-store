<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NForm, NFormItem, NInput, NButton, NCard, NSelect, NSpace, useMessage } from 'naive-ui'
import { listTemplates } from '../../api/templates'
import { createSoul } from '../../api/souls'
import type { TemplateListResponse } from '../../types'
import type { SoulCreate } from '../../types'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const templates = ref<TemplateListResponse[]>([])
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

onMounted(async () => {
  try {
    templates.value = await listTemplates({ limit: 100 })
    templateOptions.value = [
      { label: '（空白创建）', value: '' },
      ...templates.value.map((t) => ({ label: `${t.icon || ''} ${t.name}`, value: t.id })),
    ]
  } catch {
    templateOptions.value = [{ label: '（空白创建）', value: '' }]
  }
})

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
  <div class="max-w-2xl space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <h1 class="text-2xl font-semibold text-gray-800">创建灵魂</h1>
    <NCard>
      <NForm label-placement="top">
        <NFormItem label="灵魂名称" required>
          <NInput v-model:value="form.name" placeholder="请输入名称" />
        </NFormItem>
        <NFormItem label="从模板创建（可选）">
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
            <NButton @click="router.push('/souls')">取消</NButton>
          </NSpace>
        </NFormItem>
      </NForm>
    </NCard>
  </div>
</template>
