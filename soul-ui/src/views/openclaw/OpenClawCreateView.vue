<script setup lang="ts">
import { ref, reactive, onMounted, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NSteps, NStep, NForm, NFormItem, NInput, NButton, NSpace, NCard,
  NSelect, NRadioGroup, NRadio, NDescriptions, NDescriptionsItem,
  NTag, NDivider, useMessage, useDialog,
} from 'naive-ui'
import { createOpenClawInstance, deployOpenClawInstance } from '../../api/openclaw'
import { listEcs } from '../../api/ecs'
import { listSouls } from '../../api/souls'
import type { EcsListResponse, SoulListResponse } from '../../types'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const loading = ref(false)
const currentStep = ref(1)

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: 'OpenClaw 实例', path: '/openclaw' },
  { label: '创建实例' },
]

const ecsList = ref<EcsListResponse[]>([])
const soulList = ref<SoulListResponse[]>([])
const ecsOptions = ref<Array<{ label: string; value: string }>>([])
const soulOptions = ref<Array<{ label: string; value: string }>>([])

interface ProviderPreset {
  id: string
  name: string
  models: { id: string; name: string }[]
  baseUrl: string
  apiKeyUrl: string
}

const providerPresets: ProviderPreset[] = [
  {
    id: 'google', name: 'Google Gemini',
    models: [
      { id: 'gemini-3-flash-preview', name: 'Gemini 3 Flash Preview' },
      { id: 'gemini-2.5-flash', name: 'Gemini 2.5 Flash' },
      { id: 'gemini-2.5-pro', name: 'Gemini 2.5 Pro' },
    ],
    baseUrl: 'https://generativelanguage.googleapis.com/v1beta',
    apiKeyUrl: 'https://aistudio.google.com/apikey',
  },
  {
    id: 'anthropic', name: 'Anthropic Claude',
    models: [
      { id: 'claude-sonnet-4-20250514', name: 'Claude Sonnet 4' },
      { id: 'claude-haiku-3-20250506', name: 'Claude Haiku 3' },
    ],
    baseUrl: 'https://api.anthropic.com',
    apiKeyUrl: 'https://console.anthropic.com/settings/keys',
  },
  {
    id: 'openai', name: 'OpenAI',
    models: [
      { id: 'gpt-4o', name: 'GPT-4o' },
      { id: 'gpt-4o-mini', name: 'GPT-4o Mini' },
    ],
    baseUrl: 'https://api.openai.com/v1',
    apiKeyUrl: 'https://platform.openai.com/api-keys',
  },
  {
    id: 'deepseek', name: 'DeepSeek',
    models: [
      { id: 'deepseek-chat', name: 'DeepSeek Chat' },
      { id: 'deepseek-reasoner', name: 'DeepSeek Reasoner' },
    ],
    baseUrl: 'https://api.deepseek.com',
    apiKeyUrl: 'https://platform.deepseek.com/api_keys',
  },
]

const form = reactive({
  name: '',
  ecs_id: '' as string,
  soul_id: null as string | null,
  provider_mode: 'google' as string,
  custom_provider_id: '',
  custom_base_url: '',
  model_id: '',
  api_key: '',
})

const isCustom = computed(() => form.provider_mode === 'custom')

const activePreset = computed(() =>
  providerPresets.find((p) => p.id === form.provider_mode),
)

const modelOptions = computed(() => {
  if (isCustom.value) return []
  return (activePreset.value?.models || []).map((m) => ({
    label: m.name,
    value: m.id,
  }))
})

const apiKeyUrl = computed(() => activePreset.value?.apiKeyUrl || '')

const resolvedProvider = computed(() =>
  isCustom.value ? form.custom_provider_id : form.provider_mode,
)

const resolvedModelName = computed(() => {
  const mid = form.model_id
  if (!mid) return ''
  const prov = resolvedProvider.value
  return prov ? `${prov}/${mid}` : mid
})

watch(() => form.provider_mode, (newVal) => {
  if (newVal !== 'custom') {
    const preset = providerPresets.find((p) => p.id === newVal)
    form.model_id = preset?.models[0]?.id || ''
    form.custom_provider_id = ''
    form.custom_base_url = ''
  } else {
    form.model_id = ''
  }
}, { immediate: true })

const providerRadioOptions = computed(() => [
  ...providerPresets.map((p) => ({ label: p.name, value: p.id })),
  { label: '自定义', value: 'custom' },
])

const step1Valid = computed(() => form.name.trim() && form.ecs_id)
const step2Valid = computed(() => {
  if (!form.model_id) return false
  if (isCustom.value && !form.custom_provider_id.trim()) return false
  if (isCustom.value && !form.custom_base_url.trim()) return false
  return true
})

function selectedEcsName() {
  return ecsList.value.find((e) => e.id === form.ecs_id)?.name || form.ecs_id
}
function selectedSoulName() {
  if (!form.soul_id) return '未绑定'
  return soulList.value.find((s) => s.id === form.soul_id)?.name || form.soul_id
}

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

async function handleCreate(deploy: boolean) {
  loading.value = true
  try {
    const created = await createOpenClawInstance({
      name: form.name,
      ecs_id: form.ecs_id,
      soul_id: form.soul_id,
      model_provider: resolvedProvider.value,
      model_name: resolvedModelName.value,
      api_key: form.api_key || undefined,
      ...(isCustom.value && form.custom_base_url ? { model_base_url: form.custom_base_url } : {}),
    })
    if (deploy) {
      try {
        await deployOpenClawInstance(created.id)
        message.success('创建并部署成功')
        router.push(`/openclaw/${created.id}`)
      } catch (de: unknown) {
        const derr = de as { response?: { data?: { detail?: string } } }
        const detail = derr.response?.data?.detail || '未知错误'
        dialog.warning({
          title: '实例已创建，但部署失败',
          content: detail,
          positiveText: '前往详情页',
          negativeText: '留在此页',
          style: { maxWidth: '560px' },
          onPositiveClick: () => router.push(`/openclaw/${created.id}`),
        })
      }
    } else {
      message.success('创建成功')
      router.push(`/openclaw/${created.id}`)
    }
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
      <NSteps :current="currentStep" class="mb-6">
        <NStep title="基本信息" />
        <NStep title="模型配置" />
        <NStep title="确认创建" />
      </NSteps>

      <div class="mx-auto max-w-2xl">
        <!-- Step 1: 基本信息 -->
        <div v-show="currentStep === 1">
          <NForm label-placement="left" label-width="120">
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
              <NButton
                v-if="ecsOptions.length === 0"
                text
                type="primary"
                class="ml-2 shrink-0"
                @click="router.push('/ecs/create')"
              >
                去创建
              </NButton>
            </NFormItem>
            <NFormItem label="绑定灵魂">
              <NSelect
                v-model:value="form.soul_id"
                :options="soulOptions"
                placeholder="选择灵魂（可选）"
                clearable
                filterable
              />
              <NButton
                v-if="soulOptions.length === 0"
                text
                type="primary"
                class="ml-2 shrink-0"
                @click="router.push('/souls/create')"
              >
                去创建
              </NButton>
            </NFormItem>
            <NFormItem>
              <NSpace>
                <NButton @click="router.push('/openclaw')">取消</NButton>
                <NButton type="primary" :disabled="!step1Valid" @click="currentStep = 2">
                  下一步
                </NButton>
              </NSpace>
            </NFormItem>
          </NForm>
        </div>

        <!-- Step 2: 模型配置 -->
        <div v-show="currentStep === 2">
          <NForm label-placement="left" label-width="120">
            <NFormItem label="模型提供商" required>
              <NRadioGroup v-model:value="form.provider_mode">
                <NSpace>
                  <NRadio
                    v-for="opt in providerRadioOptions"
                    :key="opt.value"
                    :value="opt.value"
                  >
                    {{ opt.label }}
                  </NRadio>
                </NSpace>
              </NRadioGroup>
            </NFormItem>

            <!-- Custom provider fields -->
            <template v-if="isCustom">
              <NFormItem label="Provider ID" required>
                <NInput v-model:value="form.custom_provider_id" placeholder="如：moonshot、qwen、ollama" />
              </NFormItem>
              <NFormItem label="Base URL" required>
                <NInput v-model:value="form.custom_base_url" placeholder="如：https://api.moonshot.cn/v1" />
              </NFormItem>
              <NFormItem label="Model ID" required>
                <NInput v-model:value="form.model_id" placeholder="如：moonshot-v1-8k" />
              </NFormItem>
            </template>

            <!-- Preset provider fields -->
            <template v-else>
              <NFormItem label="模型" required>
                <NSelect
                  v-model:value="form.model_id"
                  :options="modelOptions"
                  placeholder="选择模型"
                />
              </NFormItem>
            </template>

            <NFormItem label="API Key">
              <div class="w-full">
                <NInput
                  v-model:value="form.api_key"
                  type="password"
                  show-password-on="click"
                  placeholder="模型 API Key"
                />
                <div v-if="apiKeyUrl" class="mt-1 text-xs text-gray-400">
                  获取地址：
                  <a :href="apiKeyUrl" target="_blank" class="text-blue-500 hover:underline">
                    {{ apiKeyUrl }}
                  </a>
                </div>
              </div>
            </NFormItem>
            <NFormItem>
              <NSpace>
                <NButton @click="currentStep = 1">上一步</NButton>
                <NButton type="primary" :disabled="!step2Valid" @click="currentStep = 3">
                  下一步
                </NButton>
              </NSpace>
            </NFormItem>
          </NForm>
        </div>

        <!-- Step 3: 确认 -->
        <div v-show="currentStep === 3">
          <NDescriptions :column="1" label-placement="left" bordered class="mb-6">
            <NDescriptionsItem label="实例名称">{{ form.name }}</NDescriptionsItem>
            <NDescriptionsItem label="ECS 节点">{{ selectedEcsName() }}</NDescriptionsItem>
            <NDescriptionsItem label="绑定灵魂">{{ selectedSoulName() }}</NDescriptionsItem>
            <NDescriptionsItem label="模型提供商">
              <NTag size="small">{{ resolvedProvider }}</NTag>
            </NDescriptionsItem>
            <NDescriptionsItem label="模型">{{ resolvedModelName }}</NDescriptionsItem>
            <NDescriptionsItem label="API Key">
              {{ form.api_key ? '已配置' : '未配置' }}
            </NDescriptionsItem>
          </NDescriptions>

          <NDivider />

          <NSpace>
            <NButton @click="currentStep = 2">上一步</NButton>
            <NButton :loading="loading" @click="handleCreate(false)">仅创建</NButton>
            <NButton type="primary" :loading="loading" @click="handleCreate(true)">
              创建并部署
            </NButton>
          </NSpace>
        </div>
      </div>
    </NCard>
  </div>
</template>
