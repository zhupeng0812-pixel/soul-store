<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  NSteps, NStep, NForm, NFormItem, NInput, NButton, NSpace, NCard,
  NSelect, NRadio, NRadioGroup, NDescriptions, NDescriptionsItem,
  NTag, NDivider, NCollapse, NCollapseItem, NCheckbox,
  useMessage, useDialog,
} from 'naive-ui'
import { createOpenClawInstance, deployOpenClawInstance } from '../../api/openclaw'
import { listOpenClawImages } from '../../api/openclawImages'
import { listEcs } from '../../api/ecs'
import { listSouls } from '../../api/souls'
import { listModels } from '../../api/models'
import { listProviders } from '../../api/modelProviders'
import { setInstanceModels } from '../../api/models'
import type {
  EcsListResponse, SoulListResponse,
  ModelResponse, ModelProviderResponse, InstanceModelItem, OpenClawImageResponse,
} from '../../types'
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
const imageList = ref<OpenClawImageResponse[]>([])

const sourceTypeLabel = {
  registry: '仓库镜像',
  uploaded_archive: '上传归档',
  remote_archive: '远端归档',
} as const

const imageOptions = computed(() =>
  imageList.value.map((image) => ({
    label: `${image.name} · ${sourceTypeLabel[image.source_type]}`,
    value: image.id,
  })),
)

const selectedImage = computed(() =>
  imageList.value.find((image) => image.id === form.image_id) ?? null,
)
const selectedImageRefLabel = computed(() =>
  selectedImage.value?.source_type === 'registry' ? '镜像引用' : '加载后镜像名',
)

// Model catalog data
const catalogModels = ref<ModelResponse[]>([])
const catalogProviders = ref<ModelProviderResponse[]>([])

// Group models by provider
const modelsByProvider = computed(() => {
  const map = new Map<string, ModelResponse[]>()
  for (const p of catalogProviders.value) {
    map.set(p.id, [])
  }
  for (const m of catalogModels.value) {
    if (!m.enabled) continue
    const list = map.get(m.provider_id)
    if (list) list.push(m)
    else map.set(m.provider_id, [m])
  }
  return map
})

// Hardcoded presets as fallback when no catalog models exist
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

const hasCatalogModels = computed(() => catalogModels.value.some((m) => m.enabled))

const form = reactive({
  name: '',
  ecs_id: '' as string,
  soul_id: null as string | null,
  image_id: '' as string,
  // Legacy fallback fields
  provider_mode: 'google' as string,
  custom_provider_id: '',
  custom_base_url: '',
  model_id: '',
  api_key: '',
})

// Catalog-based selection
const selectedModelIds = ref<string[]>([])
const defaultModelId = ref<string>('')
const modelApiKeys = ref<Record<string, string>>({})
const showApiKeyForModel = ref<Record<string, boolean>>({})

const isCustom = computed(() => form.provider_mode === 'custom')

// Legacy fallback computed values
const activePreset = computed(() =>
  providerPresets.find((p) => p.id === form.provider_mode),
)

const legacyModelOptions = computed(() => {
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

const providerRadioOptions = computed(() => [
  ...providerPresets.map((p) => ({ label: p.name, value: p.id })),
  { label: '自定义', value: 'custom' },
])

const step1Valid = computed(() => form.name.trim() && form.ecs_id && form.image_id)
const step2Valid = computed(() => {
  if (hasCatalogModels.value) {
    return selectedModelIds.value.length > 0 && !!defaultModelId.value
  }
  // Legacy fallback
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

function selectedImageName() {
  return selectedImage.value?.name || '—'
}

function getModelById(id: string): ModelResponse | undefined {
  return catalogModels.value.find((m) => m.id === id)
}

function getDefaultModelDisplayName(): string {
  if (hasCatalogModels.value) {
    const m = getModelById(defaultModelId.value)
    return m ? `${m.display_name} (${m.model_id})` : '—'
  }
  return resolvedModelName.value
}

function toggleModelSelection(modelId: string) {
  const idx = selectedModelIds.value.indexOf(modelId)
  if (idx >= 0) {
    selectedModelIds.value.splice(idx, 1)
    // If we removed the default, pick the first remaining
    if (defaultModelId.value === modelId) {
      defaultModelId.value = selectedModelIds.value[0] || ''
    }
  } else {
    selectedModelIds.value.push(modelId)
    // If this is the first selection, make it default
    if (selectedModelIds.value.length === 1) {
      defaultModelId.value = modelId
    }
  }
}

function toggleApiKeyField(modelId: string) {
  showApiKeyForModel.value[modelId] = !showApiKeyForModel.value[modelId]
}

onMounted(async () => {
  try {
    const [ecsData, soulData, modelData, providerData, imageData] = await Promise.all([
      listEcs(),
      listSouls(),
      listModels({ enabled: true }).catch(() => [] as ModelResponse[]),
      listProviders({ enabled: true }).catch(() => [] as ModelProviderResponse[]),
      listOpenClawImages().catch(() => [] as OpenClawImageResponse[]),
    ])
    ecsList.value = ecsData
    soulList.value = soulData
    catalogModels.value = modelData
    catalogProviders.value = providerData
    imageList.value = imageData
    ecsOptions.value = ecsData.map((e) => ({ label: `${e.name} (${e.region || '—'})`, value: e.id }))
    soulOptions.value = soulData.map((s) => ({ label: s.name, value: s.id }))
    const defaultImage = imageData.find((image) => image.is_builtin) || imageData[0]
    form.image_id = defaultImage?.id || ''

    // Set legacy default
    if (!hasCatalogModels.value) {
      const preset = providerPresets.find((p) => p.id === form.provider_mode)
      form.model_id = preset?.models[0]?.id || ''
    }
  } catch {
    message.error('加载数据失败')
  }
})

async function handleCreate(deploy: boolean) {
  loading.value = true
  try {
    // Determine model_provider and model_name for backward compat
    let modelProvider = ''
    let modelName = ''
    let apiKey: string | undefined

    if (hasCatalogModels.value) {
      const defaultModel = getModelById(defaultModelId.value)
      if (defaultModel) {
        const provider = catalogProviders.value.find((p) => p.id === defaultModel.provider_id)
        modelProvider = provider?.name || ''
        modelName = defaultModel.full_name || `${provider?.name || ''}/${defaultModel.model_id}`
        apiKey = modelApiKeys.value[defaultModelId.value] || undefined
      }
    } else {
      modelProvider = resolvedProvider.value
      modelName = resolvedModelName.value
      apiKey = form.api_key || undefined
    }

    const created = await createOpenClawInstance({
      name: form.name,
      ecs_id: form.ecs_id,
      soul_id: form.soul_id,
      image_id: form.image_id || undefined,
      model_provider: modelProvider,
      model_name: modelName,
      api_key: apiKey,
    })

    // If using catalog models, set instance models
    if (hasCatalogModels.value && selectedModelIds.value.length > 0) {
      try {
        const items: InstanceModelItem[] = selectedModelIds.value.map((mid) => ({
          model_id: mid,
          is_default: mid === defaultModelId.value,
          api_key: modelApiKeys.value[mid] || null,
        }))
        await setInstanceModels(created.id, { models: items })
      } catch {
        message.warning('实例已创建，但模型绑定失败，可在详情页重新配置')
      }
    }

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

    <NCard>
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
            <NFormItem label="OpenClaw 镜像" required>
              <div class="w-full">
                <NSelect
                  v-model:value="form.image_id"
                  :options="imageOptions"
                  placeholder="选择 OpenClaw 镜像"
                />
                <div
                  v-if="selectedImage"
                  class="mt-2 rounded border border-gray-200 bg-gray-50 px-3 py-2 text-xs text-gray-500"
                >
                  <div>来源：{{ sourceTypeLabel[selectedImage.source_type] }}</div>
                  <div class="truncate">{{ selectedImageRefLabel }}：{{ selectedImage.image_ref }}</div>
                  <div v-if="selectedImage.note" class="mt-1 truncate">备注：{{ selectedImage.note }}</div>
                </div>
              </div>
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
          <!-- Catalog mode: models grouped by provider -->
          <template v-if="hasCatalogModels">
            <div class="mb-4">
              <p class="mb-2 text-sm text-gray-500">
                从模型目录中选择实例可用的模型，并指定默认模型。
              </p>
              <NCollapse :default-expanded-names="catalogProviders.map(p => p.id)">
                <NCollapseItem
                  v-for="prov in catalogProviders"
                  :key="prov.id"
                  :name="prov.id"
                >
                  <template #header>
                    <div class="flex items-center gap-2">
                      <span class="font-medium">{{ prov.display_name }}</span>
                      <NTag size="small" :bordered="false">{{ prov.name }}</NTag>
                    </div>
                  </template>

                  <div v-if="(modelsByProvider.get(prov.id) || []).length === 0" class="text-sm text-gray-400 py-2">
                    暂无可用模型
                  </div>
                  <div v-else class="space-y-2">
                    <div
                      v-for="m in modelsByProvider.get(prov.id) || []"
                      :key="m.id"
                      class="flex items-center gap-3 rounded border px-3 py-2 transition-colors"
                      :class="selectedModelIds.includes(m.id) ? 'border-blue-300 bg-blue-50' : 'border-gray-200 hover:border-gray-300'"
                    >
                      <NCheckbox
                        :checked="selectedModelIds.includes(m.id)"
                        @update:checked="() => toggleModelSelection(m.id)"
                      />
                      <div class="flex-1 min-w-0">
                        <div class="flex items-center gap-2">
                          <span class="text-sm font-medium">{{ m.display_name }}</span>
                          <code class="text-xs bg-gray-100 px-1 rounded">{{ m.model_id }}</code>
                          <NTag v-if="m.reasoning" size="small" type="warning" :bordered="false">reasoning</NTag>
                          <NTag v-if="m.input_modalities.includes('image')" size="small" type="info" :bordered="false">vision</NTag>
                        </div>
                        <div v-if="m.description" class="text-xs text-gray-400 truncate">{{ m.description }}</div>
                      </div>
                      <div class="flex items-center gap-2 shrink-0">
                        <!-- Default radio -->
                        <NRadioGroup
                          v-if="selectedModelIds.includes(m.id)"
                          :value="defaultModelId"
                          @update:value="(v: string) => { defaultModelId = v }"
                        >
                          <NRadio :value="m.id" size="small">默认</NRadio>
                        </NRadioGroup>
                        <!-- API Key toggle -->
                        <NButton
                          v-if="selectedModelIds.includes(m.id)"
                          text
                          size="tiny"
                          @click="toggleApiKeyField(m.id)"
                        >
                          {{ showApiKeyForModel[m.id] ? '收起 Key' : 'API Key' }}
                        </NButton>
                      </div>
                    </div>
                    <!-- API Key input, shown below the model row -->
                    <div
                      v-for="m in (modelsByProvider.get(prov.id) || []).filter(m => showApiKeyForModel[m.id] && selectedModelIds.includes(m.id))"
                      :key="'key-' + m.id"
                      class="ml-8 mb-1"
                    >
                      <NInput
                        v-model:value="modelApiKeys[m.id]"
                        type="password"
                        show-password-on="click"
                        size="small"
                        :placeholder="`${m.display_name} 的 API Key（可选，留空使用供应商默认）`"
                      />
                    </div>
                  </div>
                </NCollapseItem>
              </NCollapse>

              <div class="mt-3 text-sm text-gray-500">
                已选择 <NTag size="small">{{ selectedModelIds.length }}</NTag> 个模型
                <template v-if="defaultModelId">
                  ，默认模型：<NTag size="small" type="primary">{{ getModelById(defaultModelId)?.display_name || '—' }}</NTag>
                </template>
              </div>
            </div>

            <NSpace>
              <NButton @click="currentStep = 1">上一步</NButton>
              <NButton type="primary" :disabled="!step2Valid" @click="currentStep = 3">
                下一步
              </NButton>
            </NSpace>
          </template>

          <!-- Legacy fallback: hardcoded presets -->
          <template v-else>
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
                    :options="legacyModelOptions"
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
          </template>
        </div>

        <!-- Step 3: 确认 -->
        <div v-show="currentStep === 3">
          <NDescriptions :column="1" label-placement="left" bordered class="mb-6">
            <NDescriptionsItem label="实例名称">{{ form.name }}</NDescriptionsItem>
            <NDescriptionsItem label="ECS 节点">{{ selectedEcsName() }}</NDescriptionsItem>
            <NDescriptionsItem label="绑定灵魂">{{ selectedSoulName() }}</NDescriptionsItem>
            <NDescriptionsItem label="OpenClaw 镜像">{{ selectedImageName() }}</NDescriptionsItem>
            <NDescriptionsItem v-if="selectedImage" :label="selectedImageRefLabel">
              {{ selectedImage.image_ref }}
            </NDescriptionsItem>
            <template v-if="hasCatalogModels">
              <NDescriptionsItem label="默认模型">
                <NTag size="small" type="primary">{{ getDefaultModelDisplayName() }}</NTag>
              </NDescriptionsItem>
              <NDescriptionsItem label="已选模型数">
                {{ selectedModelIds.length }} 个
              </NDescriptionsItem>
            </template>
            <template v-else>
              <NDescriptionsItem label="模型提供商">
                <NTag size="small">{{ resolvedProvider }}</NTag>
              </NDescriptionsItem>
              <NDescriptionsItem label="模型">{{ resolvedModelName }}</NDescriptionsItem>
              <NDescriptionsItem label="API Key">
                {{ form.api_key ? '已配置' : '未配置' }}
              </NDescriptionsItem>
            </template>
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
