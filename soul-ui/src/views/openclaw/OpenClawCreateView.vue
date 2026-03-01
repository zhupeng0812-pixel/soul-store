<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NForm, NFormItem, NInput, NButton, NSpace, NCard, NSelect, useMessage } from 'naive-ui'
import { createOpenClawInstance } from '../../api/openclaw'
import { listEcs } from '../../api/ecs'
import { listSouls } from '../../api/souls'
import type { EcsListResponse, SoulListResponse } from '../../types'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const loading = ref(false)

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: 'OpenClaw 实例', path: '/openclaw' },
  { label: '创建实例' },
]

const ecsList = ref<EcsListResponse[]>([])
const soulList = ref<SoulListResponse[]>([])

const form = reactive({
  name: '',
  ecs_id: '' as string,
  soul_id: null as string | null,
  model_provider: 'anthropic',
  model_name: 'anthropic/claude-sonnet-4-20250514',
  api_key: '',
})

const ecsOptions = ref<Array<{ label: string; value: string }>>([])
const soulOptions = ref<Array<{ label: string; value: string }>>([])

onMounted(async () => {
  try {
    const [ecsData, soulData] = await Promise.all([listEcs(), listSouls()])
    ecsList.value = ecsData
    soulList.value = soulData
    ecsOptions.value = ecsData.map((e) => ({ label: `${e.name} (${e.region || '—'})`, value: e.id }))
    soulOptions.value = soulData.map((s) => ({ label: s.name, value: s.id }))
  } catch {
    message.error('加载 ECS / 灵魂列表失败')
  }
})

async function submit() {
  if (!form.name.trim()) {
    message.warning('请输入实例名称')
    return
  }
  if (!form.ecs_id) {
    message.warning('请选择 ECS 实例')
    return
  }

  loading.value = true
  try {
    const created = await createOpenClawInstance({
      name: form.name,
      ecs_id: form.ecs_id,
      soul_id: form.soul_id,
      model_provider: form.model_provider,
      model_name: form.model_name,
      api_key: form.api_key || undefined,
    })
    message.success('创建成功')
    router.push(`/openclaw/${created.id}`)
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
    <NCard title="创建 OpenClaw 实例">
      <NForm label-placement="left" label-width="120" class="max-w-2xl">
        <NFormItem label="实例名称" required>
          <NInput v-model:value="form.name" placeholder="如：agent-prod-01" />
        </NFormItem>
        <NFormItem label="ECS 节点" required>
          <NSelect
            v-model:value="form.ecs_id"
            :options="ecsOptions"
            placeholder="选择 ECS"
            filterable
          />
        </NFormItem>
        <NFormItem label="绑定灵魂">
          <NSelect
            v-model:value="form.soul_id"
            :options="soulOptions"
            placeholder="选择灵魂（可选）"
            clearable
            filterable
          />
        </NFormItem>
        <NFormItem label="模型提供商">
          <NInput v-model:value="form.model_provider" placeholder="anthropic" />
        </NFormItem>
        <NFormItem label="模型名称">
          <NInput v-model:value="form.model_name" placeholder="anthropic/claude-sonnet-4-20250514" />
        </NFormItem>
        <NFormItem label="API Key">
          <NInput
            v-model:value="form.api_key"
            type="password"
            show-password-on="click"
            placeholder="模型 API Key（可稍后配置）"
          />
        </NFormItem>
        <NFormItem>
          <NSpace>
            <NButton type="primary" :loading="loading" @click="submit">创建</NButton>
            <NButton @click="router.push('/openclaw')">取消</NButton>
          </NSpace>
        </NFormItem>
      </NForm>
    </NCard>
  </div>
</template>
