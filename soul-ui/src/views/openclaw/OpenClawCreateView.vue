<script setup lang="ts">
import { ref, reactive, onMounted, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NCard,
  NCheckbox,
  NCollapse,
  NCollapseItem,
  NDescriptions,
  NDescriptionsItem,
  NDivider,
  NForm,
  NFormItem,
  NInput,
  NRadio,
  NRadioGroup,
  NSelect,
  NSpace,
  NSwitch,
  NTag,
  useDialog,
  useMessage,
} from 'naive-ui'
import { createOpenClawInstance, deployOpenClawInstance } from '../../api/openclaw'
import { listOpenClawImages } from '../../api/openclawImages'
import { listEcs } from '../../api/ecs'
import { listModels, setInstanceModels } from '../../api/models'
import { listProviders } from '../../api/modelProviders'
import { listLLMModelRoutes, type LLMModelRouteResponse } from '../../api/llmGateway'
import type {
  EcsListResponse,
  InstanceModelItem,
  ModelProviderResponse,
  ModelResponse,
  OpenClawImageResponse,
  SoulListResponse,
} from '../../types'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import SoulRemoteSelector from '../../components/SoulRemoteSelector.vue'
import {
  buildOpenClawCreatePayload,
  type OpenClawCreateMode,
  getOpenClawSourceLabel,
} from './openclawLocalManual'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()

const loading = ref(false)
const expandedSections = ref<string[]>(['basic', 'models', 'runtime', 'confirm'])
const ecsList = ref<EcsListResponse[]>([])
const ecsOptions = ref<Array<{ label: string; value: string }>>([])
const imageList = ref<OpenClawImageResponse[]>([])
const catalogModels = ref<ModelResponse[]>([])
const catalogProviders = ref<ModelProviderResponse[]>([])
const gatewayRoutes = ref<LLMModelRouteResponse[]>([])
const selectedSoul = ref<SoulListResponse | null>(null)
const selectedSoulNameHint = ref('')

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: 'OpenClaw 实例', path: '/openclaw' },
  { label: '创建实例' },
]

const sourceTypeLabel = {
  registry: '仓库镜像',
  uploaded_archive: '上传归档',
  remote_archive: '远端归档',
} as const

const form = reactive({
  name: '',
  create_mode: 'platform' as OpenClawCreateMode,
  ecs_id: '' as string,
  soul_id: null as string | null,
  image_id: '' as string,
  llm_access_mode: 'gateway' as 'gateway' | 'direct',
  provider_mode: 'google' as string,
  custom_provider_id: '',
  custom_base_url: '',
  model_id: '',
  api_key: '',
  browser_enabled: true,
  kimi_web_search_enabled: false,
})

const createModeOptions = [
  { label: '平台托管', value: 'platform' },
  { label: '本地手动', value: 'local_manual' },
]

const platformMode = computed(() => form.create_mode === 'platform')
const localManualMode = computed(() => form.create_mode === 'local_manual')

const prefilledFromSoulList = computed(() => route.query.source === 'soul-list' && !!form.soul_id)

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

const enabledGatewayRoutes = computed(() =>
  gatewayRoutes.value.filter((route) => route.enabled && !!route.model_id),
)

const gatewayRouteByModelId = computed(() => {
  const map = new Map<string, LLMModelRouteResponse>()
  for (const model of catalogModels.value) {
    const matches = enabledGatewayRoutes.value.filter((route) => route.model_id === model.id)
    if (!matches.length) continue
    const preferred = matches.find((route) => route.published_name === model.full_name) || matches[0]
    if (preferred) {
      map.set(model.id, preferred)
    }
  }
  return map
})

const visibleCatalogModels = computed(() => {
  const enabledModels = catalogModels.value.filter((model) => model.enabled)
  if (!gatewayMode.value) {
    return enabledModels
  }
  return enabledModels.filter((model) => gatewayRouteByModelId.value.has(model.id))
})

const modelsByProvider = computed(() => {
  const map = new Map<string, ModelResponse[]>()
  for (const p of catalogProviders.value) {
    map.set(p.id, [])
  }
  for (const m of visibleCatalogModels.value) {
    const list = map.get(m.provider_id)
    if (list) list.push(m)
    else map.set(m.provider_id, [m])
  }
  return map
})

const visibleProviders = computed(() =>
  catalogProviders.value.filter((provider) => (modelsByProvider.value.get(provider.id) || []).length > 0),
)

interface ProviderPreset {
  id: string
  name: string
  models: { id: string; name: string }[]
  baseUrl: string
  apiKeyUrl: string
}

const providerPresets: ProviderPreset[] = [
  {
    id: 'google',
    name: 'Google Gemini',
    models: [
      { id: 'gemini-3-flash-preview', name: 'Gemini 3 Flash Preview' },
      { id: 'gemini-2.5-flash', name: 'Gemini 2.5 Flash' },
      { id: 'gemini-2.5-pro', name: 'Gemini 2.5 Pro' },
    ],
    baseUrl: 'https://generativelanguage.googleapis.com/v1beta',
    apiKeyUrl: 'https://aistudio.google.com/apikey',
  },
  {
    id: 'anthropic',
    name: 'Anthropic Claude',
    models: [
      { id: 'claude-sonnet-4-20250514', name: 'Claude Sonnet 4' },
      { id: 'claude-haiku-3-20250506', name: 'Claude Haiku 3' },
    ],
    baseUrl: 'https://api.anthropic.com',
    apiKeyUrl: 'https://console.anthropic.com/settings/keys',
  },
  {
    id: 'openai',
    name: 'OpenAI',
    models: [
      { id: 'gpt-4o', name: 'GPT-4o' },
      { id: 'gpt-4o-mini', name: 'GPT-4o Mini' },
    ],
    baseUrl: 'https://api.openai.com/v1',
    apiKeyUrl: 'https://platform.openai.com/api-keys',
  },
  {
    id: 'deepseek',
    name: 'DeepSeek',
    models: [
      { id: 'deepseek-chat', name: 'DeepSeek Chat' },
      { id: 'deepseek-reasoner', name: 'DeepSeek Reasoner' },
    ],
    baseUrl: 'https://api.deepseek.com',
    apiKeyUrl: 'https://platform.deepseek.com/api_keys',
  },
]

const showCatalogModels = computed(() => gatewayMode.value || visibleCatalogModels.value.length > 0)
const hasVisibleCatalogModels = computed(() => visibleCatalogModels.value.length > 0)
const selectedModelIds = ref<string[]>([])
const defaultModelId = ref<string>('')
const modelApiKeys = ref<Record<string, string>>({})
const showApiKeyForModel = ref<Record<string, boolean>>({})

const isCustom = computed(() => form.provider_mode === 'custom')
const activePreset = computed(() => providerPresets.find((p) => p.id === form.provider_mode))
const gatewayMode = computed(() => form.llm_access_mode === 'gateway')
const directMode = computed(() => form.llm_access_mode === 'direct')
const legacyModelOptions = computed(() => {
  if (isCustom.value) return []
  return (activePreset.value?.models || []).map((m) => ({
    label: m.name,
    value: m.id,
  }))
})
const apiKeyUrl = computed(() => activePreset.value?.apiKeyUrl || '')
const resolvedProvider = computed(() => (isCustom.value ? form.custom_provider_id : form.provider_mode))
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

const basicValid = computed(() => {
  if (localManualMode.value) {
    return form.name.trim() && form.soul_id
  }
  return form.name.trim() && form.ecs_id && form.image_id
})
const modelValid = computed(() => {
  if (localManualMode.value) {
    return true
  }
  if (showCatalogModels.value) {
    if (!hasVisibleCatalogModels.value) return false
    return selectedModelIds.value.length > 0 && !!defaultModelId.value
  }
  if (!form.model_id) return false
  if (isCustom.value && !form.custom_provider_id.trim()) return false
  if (isCustom.value && !form.custom_base_url.trim()) return false
  return true
})
const canCreate = computed(() => !!basicValid.value && !!modelValid.value)

const basicSummary = computed(() => {
  const parts = [form.name.trim() || '未命名实例', getOpenClawSourceLabel(form.create_mode)]
  if (platformMode.value) {
    parts.push(selectedEcsName(), selectedImageName())
  } else {
    parts.push(selectedSoulName())
  }
  return parts.join(' · ')
})

const modelSummary = computed(() => {
  if (localManualMode.value) {
    return '本地运行时自行管理模型配置'
  }
  if (showCatalogModels.value) {
    const defaultName = getSelectedModelLabel(defaultModelId.value) || '未选默认模型'
    return `${selectedModelIds.value.length} 个模型 · 默认 ${defaultName}`
  }
  return resolvedModelName.value || '未配置模型'
})

const confirmSummary = computed(() => {
  const soulName = selectedSoulName()
  const deployText = localManualMode.value
    ? (canCreate.value ? '创建后在本机 attach / sync' : '待补充实例名称与 Soul')
    : (canCreate.value ? '可创建' : '待补充必填配置')
  return `${soulName} · ${deployText}`
})

function selectedEcsName() {
  return ecsList.value.find((e) => e.id === form.ecs_id)?.name || form.ecs_id || '未选择 ECS'
}

function selectedSoulName() {
  return selectedSoul.value?.name || selectedSoulNameHint.value || '未绑定'
}

function selectedImageName() {
  return selectedImage.value?.name || '未选择镜像'
}

function getModelById(id: string): ModelResponse | undefined {
  return catalogModels.value.find((m) => m.id === id)
}

function getGatewayRoute(modelId: string): LLMModelRouteResponse | undefined {
  return gatewayRouteByModelId.value.get(modelId)
}

function getSelectedModelLabel(modelId: string): string {
  const model = getModelById(modelId)
  const route = getGatewayRoute(modelId)
  if (gatewayMode.value && route) {
    return route.published_name
  }
  if (!model) return modelId || '—'
  return `${model.display_name} (${model.model_id})`
}

function getSelectedModelSubtitle(modelId: string): string {
  const model = getModelById(modelId)
  if (!model) return ''
  if (gatewayMode.value) {
    return `${model.display_name} · ${model.full_name}`
  }
  return model.full_name
}

function getDefaultModelDisplayName(): string {
  if (showCatalogModels.value) {
    return getSelectedModelLabel(defaultModelId.value) || '—'
  }
  return resolvedModelName.value || '—'
}

function toggleModelSelection(modelId: string) {
  const idx = selectedModelIds.value.indexOf(modelId)
  if (idx >= 0) {
    selectedModelIds.value.splice(idx, 1)
    if (defaultModelId.value === modelId) {
      defaultModelId.value = selectedModelIds.value[0] || ''
    }
  } else {
    selectedModelIds.value.push(modelId)
    if (selectedModelIds.value.length === 1) {
      defaultModelId.value = modelId
    }
  }
}

function toggleApiKeyField(modelId: string) {
  showApiKeyForModel.value[modelId] = !showApiKeyForModel.value[modelId]
}

const fallbackIds = computed(() =>
  selectedModelIds.value.filter((id) => id !== defaultModelId.value),
)

const visibleModelIds = computed(() => visibleCatalogModels.value.map((model) => model.id))

watch(visibleModelIds, (ids) => {
  const allowed = new Set(ids)
  const nextSelected = selectedModelIds.value.filter((id) => allowed.has(id))
  if (nextSelected.length !== selectedModelIds.value.length) {
    selectedModelIds.value = nextSelected
  }
  if (defaultModelId.value && !allowed.has(defaultModelId.value)) {
    defaultModelId.value = nextSelected[0] || ''
  } else if (!defaultModelId.value && nextSelected.length > 0) {
    defaultModelId.value = nextSelected[0] || ''
  }
}, { immediate: true })

function moveSelectedModel(index: number, direction: 'up' | 'down') {
  // Operate on fallback list, then rebuild selectedModelIds keeping default first
  const list = [...fallbackIds.value]
  const targetIdx = direction === 'up' ? index - 1 : index + 1
  if (targetIdx < 0 || targetIdx >= list.length) return
  const current = list[index]
  const target = list[targetIdx]
  if (current == null || target == null) return
  list[index] = target
  list[targetIdx] = current
  selectedModelIds.value = [defaultModelId.value, ...list]
}

function handleSoulSelect(item: SoulListResponse | null) {
  selectedSoul.value = item
  selectedSoulNameHint.value = item?.name || ''
}

async function handleCreate(deploy: boolean) {
  loading.value = true
  try {
    const creatingLocalManual = localManualMode.value
    let modelProvider = ''
    let modelName = ''
    let apiKey: string | undefined

    if (!creatingLocalManual && showCatalogModels.value) {
      const defaultModel = getModelById(defaultModelId.value)
      if (defaultModel) {
        const provider = catalogProviders.value.find((p) => p.id === defaultModel.provider_id)
        const route = gatewayMode.value ? getGatewayRoute(defaultModel.id) : undefined
        modelProvider = route?.provider_name_snapshot || provider?.name || ''
        modelName = route?.published_name || defaultModel.full_name || `${provider?.name || ''}/${defaultModel.model_id}`
        apiKey = directMode.value ? (modelApiKeys.value[defaultModelId.value] || undefined) : undefined
      }
    } else {
      modelProvider = resolvedProvider.value
      modelName = resolvedModelName.value
      apiKey = directMode.value ? (form.api_key || undefined) : undefined
    }

    const created = await createOpenClawInstance(
      buildOpenClawCreatePayload({
        createMode: form.create_mode,
        name: form.name,
        soulId: form.soul_id,
        ecsId: form.ecs_id,
        imageId: form.image_id || undefined,
        browserEnabled: creatingLocalManual ? undefined : form.browser_enabled,
        kimiWebSearchEnabled: creatingLocalManual ? undefined : form.kimi_web_search_enabled,
        llmAccessMode: creatingLocalManual ? undefined : form.llm_access_mode,
        modelProvider: creatingLocalManual ? undefined : modelProvider,
        modelName: creatingLocalManual ? undefined : modelName,
        apiKey: creatingLocalManual ? undefined : apiKey,
      }),
    )

    if (!creatingLocalManual && showCatalogModels.value && selectedModelIds.value.length > 0) {
      try {
        const items: InstanceModelItem[] = selectedModelIds.value.map((mid) => ({
          model_id: mid,
          is_default: mid === defaultModelId.value,
          api_key: directMode.value ? (modelApiKeys.value[mid] || null) : null,
        }))
        await setInstanceModels(created.id, { models: items })
      } catch {
        message.warning('实例已创建，但模型绑定失败，可在详情页重新配置')
      }
    }

    if (!creatingLocalManual && deploy) {
      try {
        await deployOpenClawInstance(created.id)
        message.success('实例已创建，部署已开始')
        router.push({ path: `/openclaw/${created.id}`, query: { tab: 'deploy-logs' } })
      } catch (de: unknown) {
        const derr = de as { response?: { data?: { detail?: string } } }
        const detail = derr.response?.data?.detail || '未知错误'
        dialog.warning({
          title: '实例已创建，但部署触发失败',
          content: detail,
          positiveText: '前往详情页',
          negativeText: '留在此页',
          style: { maxWidth: '560px' },
          onPositiveClick: () => router.push({ path: `/openclaw/${created.id}`, query: { tab: 'deploy-logs' } }),
        })
      }
    } else {
      message.success(creatingLocalManual ? '本地手动实例已创建，请前往详情页完成 attach / sync' : '创建成功')
      router.push(`/openclaw/${created.id}`)
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '创建失败')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  const querySoulId = typeof route.query.soul_id === 'string' ? route.query.soul_id : null
  const querySoulName = typeof route.query.soul_name === 'string' ? route.query.soul_name : ''
  const queryMode = typeof route.query.mode === 'string' ? route.query.mode : ''
  if (querySoulId) {
    form.soul_id = querySoulId
    selectedSoulNameHint.value = querySoulName
  }
  if (queryMode === 'local_manual') {
    form.create_mode = 'local_manual'
  }

  try {
    const [ecsData, modelData, providerData, imageData, routeData] = await Promise.all([
      listEcs(),
      listModels({ enabled: true }).catch(() => [] as ModelResponse[]),
      listProviders({ enabled: true }).catch(() => [] as ModelProviderResponse[]),
      listOpenClawImages().catch(() => [] as OpenClawImageResponse[]),
      listLLMModelRoutes().catch(() => [] as LLMModelRouteResponse[]),
    ])
    ecsList.value = ecsData
    catalogModels.value = modelData
    catalogProviders.value = providerData
    imageList.value = imageData
    gatewayRoutes.value = routeData
    ecsOptions.value = ecsData.map((e) => ({ label: `${e.name} (${e.region || '—'})`, value: e.id }))
    const defaultImage = imageData.find((image) => image.is_builtin) || imageData[0]
    form.image_id = defaultImage?.id || ''

    if (!showCatalogModels.value) {
      const preset = providerPresets.find((p) => p.id === form.provider_mode)
      form.model_id = preset?.models[0]?.id || ''
    }
  } catch {
    message.error('加载数据失败')
  }
})
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <NAlert v-if="prefilledFromSoulList" type="info">
      已从灵魂列表带入绑定对象：<strong>{{ selectedSoulName() }}</strong>。你可以继续配置，也可以重新选择或清空绑定。
    </NAlert>

    <NCard>
      <NCollapse v-model:expanded-names="expandedSections">
        <NCollapseItem name="basic">
          <template #header>
            <div class="font-medium">1. 基本信息</div>
          </template>
          <template #header-extra>
            <div class="text-xs text-slate-400">{{ basicSummary }}</div>
          </template>

          <NForm label-placement="left" label-width="120" class="mt-2">
            <NFormItem label="创建方式" required>
              <NRadioGroup v-model:value="form.create_mode">
                <NSpace>
                  <NRadio
                    v-for="option in createModeOptions"
                    :key="option.value"
                    :value="option.value"
                  >
                    {{ option.label }}
                  </NRadio>
                </NSpace>
              </NRadioGroup>
            </NFormItem>

            <NFormItem label="实例名称" required>
              <NInput v-model:value="form.name" placeholder="如：agent-prod-01" />
            </NFormItem>

            <NFormItem v-if="platformMode" label="ECS 节点" required>
              <div class="flex w-full items-start gap-2">
                <NSelect
                  v-model:value="form.ecs_id"
                  :options="ecsOptions"
                  placeholder="选择 ECS"
                  filterable
                  class="flex-1"
                />
                <NButton
                  v-if="ecsOptions.length === 0"
                  text
                  type="primary"
                  class="shrink-0"
                  @click="router.push('/ecs/create')"
                >
                  去创建
                </NButton>
              </div>
            </NFormItem>

            <NFormItem label="绑定灵魂">
              <SoulRemoteSelector
                v-model="form.soul_id"
                :initial-name="selectedSoulNameHint"
                @select="handleSoulSelect"
              />
            </NFormItem>

            <NAlert v-if="localManualMode" type="info" class="mb-4">
              本地手动模式只在 Core 中创建一个待认领实例，不会触发 ECS 部署。创建后请在实例详情页复制
              `soul-agent attach`、`sync --daemon` 和 `soul-bridge-plugin` 所需信息，在你的本机完成接入。
            </NAlert>

            <NFormItem v-if="platformMode" label="OpenClaw 镜像" required>
              <div class="w-full">
                <NSelect
                  v-model:value="form.image_id"
                  :options="imageOptions"
                  placeholder="选择 OpenClaw 镜像"
                />
                <div
                  v-if="selectedImage"
                  class="mt-2 rounded border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-500"
                >
                  <div>来源：{{ sourceTypeLabel[selectedImage.source_type] }}</div>
                  <div class="truncate">{{ selectedImageRefLabel }}：{{ selectedImage.image_ref }}</div>
                  <div v-if="selectedImage.note" class="mt-1 truncate">备注：{{ selectedImage.note }}</div>
                </div>
              </div>
            </NFormItem>
          </NForm>
        </NCollapseItem>

        <NCollapseItem v-if="platformMode" name="models">
          <template #header>
            <div class="font-medium">2. 模型配置</div>
          </template>
          <template #header-extra>
            <div class="text-xs text-slate-400">{{ modelSummary }}</div>
          </template>

          <div class="mt-2">
            <NForm label-placement="left" label-width="120" class="mb-4">
              <NFormItem label="LLM 接入模式">
                <NRadioGroup v-model:value="form.llm_access_mode">
                  <NSpace>
                    <NRadio value="gateway">平台网关</NRadio>
                    <NRadio value="direct">直连 Provider</NRadio>
                  </NSpace>
                </NRadioGroup>
              </NFormItem>
            </NForm>

            <NAlert v-if="gatewayMode" type="success" class="mb-4">
              当前实例默认通过 SoulStore Gateway 调用模型，只展示“模型发布配置”中已启用的发布模型；正式 usage、配额和审计都从网关账本统一统计。
            </NAlert>
            <NAlert v-else type="warning" class="mb-4">
              直连模式只作为兼容路径保留。此模式下实例会直接持有 provider key，平台治理能力会下降。
            </NAlert>

            <template v-if="showCatalogModels">
              <p class="mb-3 text-sm text-slate-500">
                {{ gatewayMode ? '从已发布且启用的网关模型中选择实例可用模型，并指定默认模型。' : '从模型目录中选择实例可用的模型，并指定默认模型。' }}
              </p>
              <div v-if="gatewayMode && !hasVisibleCatalogModels" class="rounded border border-amber-200 bg-amber-50 px-3 py-3 text-sm text-amber-700">
                当前没有可供 OpenClaw 使用的已发布模型。请先到 `/settings/llm-gateway` 启用至少一个模型路由。
              </div>
              <NCollapse v-else :default-expanded-names="visibleProviders.map((p) => p.id)">
                <NCollapseItem
                  v-for="prov in visibleProviders"
                  :key="prov.id"
                  :name="prov.id"
                >
                  <template #header>
                    <div class="flex items-center gap-2">
                      <span class="font-medium">{{ prov.display_name }}</span>
                      <NTag size="small" :bordered="false">{{ prov.name }}</NTag>
                    </div>
                  </template>

                  <div v-if="(modelsByProvider.get(prov.id) || []).length === 0" class="py-2 text-sm text-slate-400">
                    暂无可用模型
                  </div>
                  <div v-else class="space-y-2">
                    <div
                      v-for="m in modelsByProvider.get(prov.id) || []"
                      :key="m.id"
                      class="flex items-center gap-3 rounded border px-3 py-2 transition-colors"
                      :class="selectedModelIds.includes(m.id) ? 'border-sky-300 bg-sky-50' : 'border-slate-200 hover:border-slate-300'"
                    >
                      <NCheckbox
                        :checked="selectedModelIds.includes(m.id)"
                        @update:checked="() => toggleModelSelection(m.id)"
                      />
                      <div class="min-w-0 flex-1">
                        <div class="flex items-center gap-2">
                          <span class="text-sm font-medium">
                            {{ gatewayMode ? (getGatewayRoute(m.id)?.published_name || m.display_name) : m.display_name }}
                          </span>
                          <NTag v-if="gatewayMode" size="small" type="success" :bordered="false">published</NTag>
                          <code class="rounded bg-slate-100 px-1 text-xs">{{ m.model_id }}</code>
                          <NTag v-if="m.reasoning" size="small" type="warning" :bordered="false">reasoning</NTag>
                          <NTag v-if="m.input_modalities.includes('image')" size="small" type="info" :bordered="false">vision</NTag>
                        </div>
                        <div class="truncate text-xs text-slate-400">
                          {{ gatewayMode ? `${m.display_name} · ${m.full_name}` : (m.description || m.full_name) }}
                        </div>
                      </div>
                      <div class="flex shrink-0 items-center gap-2">
                        <NRadioGroup
                          v-if="selectedModelIds.includes(m.id)"
                          :value="defaultModelId"
                          @update:value="(v: string) => { defaultModelId = v }"
                        >
                          <NRadio :value="m.id" size="small">默认</NRadio>
                        </NRadioGroup>
                        <NButton
                          v-if="directMode && selectedModelIds.includes(m.id)"
                          text
                          size="tiny"
                          @click="toggleApiKeyField(m.id)"
                        >
                          {{ showApiKeyForModel[m.id] ? '收起 Key' : 'API Key' }}
                        </NButton>
                      </div>
                    </div>

                    <div
                      v-if="directMode"
                      v-for="m in (modelsByProvider.get(prov.id) || []).filter((model) => showApiKeyForModel[model.id] && selectedModelIds.includes(model.id))"
                      :key="'key-' + m.id"
                      class="mb-1 ml-8"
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

              <div class="mt-3 text-sm text-slate-500">
                已选择 <NTag size="small">{{ selectedModelIds.length }}</NTag> 个模型
                <template v-if="defaultModelId">
                  ，默认模型：<NTag size="small" type="primary">{{ getModelById(defaultModelId)?.display_name || '—' }}</NTag>
                </template>
              </div>

              <!-- Fallback ordering -->
              <div v-if="fallbackIds.length > 0" class="mt-4 rounded border border-slate-200 bg-slate-50 p-3">
                <div class="mb-2 text-xs font-medium text-slate-600">
                  备选模型优先级（从上到下依次降低）
                </div>
                <div class="space-y-1">
                  <div
                    v-for="(fid, idx) in fallbackIds"
                    :key="fid"
                    class="flex items-center gap-2 rounded bg-white px-3 py-2 border border-slate-200"
                  >
                    <div class="flex flex-col gap-0.5 mr-1">
                      <NButton
                        text
                        size="tiny"
                        :disabled="idx === 0"
                        @click="moveSelectedModel(idx, 'up')"
                        title="上移"
                      >
                        <span style="font-size: 11px; line-height: 1">&#9650;</span>
                      </NButton>
                      <NButton
                        text
                        size="tiny"
                        :disabled="idx === fallbackIds.length - 1"
                        @click="moveSelectedModel(idx, 'down')"
                        title="下移"
                      >
                        <span style="font-size: 11px; line-height: 1">&#9660;</span>
                      </NButton>
                    </div>
                    <NTag size="small">备选 {{ idx + 1 }}</NTag>
                    <span class="text-sm">{{ getSelectedModelLabel(fid) }}</span>
                    <span class="text-xs text-slate-400">{{ getSelectedModelSubtitle(fid) }}</span>
                  </div>
                </div>
              </div>
            </template>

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

                <template v-else>
                  <NFormItem label="模型" required>
                    <NSelect
                      v-model:value="form.model_id"
                      :options="legacyModelOptions"
                      placeholder="选择模型"
                    />
                  </NFormItem>
                </template>

                <NFormItem v-if="directMode" label="API Key">
                  <div class="w-full">
                    <NInput
                      v-model:value="form.api_key"
                      type="password"
                      show-password-on="click"
                      placeholder="模型 API Key"
                    />
                    <div v-if="apiKeyUrl" class="mt-1 text-xs text-slate-400">
                      获取地址：
                      <a :href="apiKeyUrl" target="_blank" class="text-sky-600 hover:underline">
                        {{ apiKeyUrl }}
                      </a>
                    </div>
                  </div>
                </NFormItem>
              </NForm>
            </template>
          </div>
        </NCollapseItem>

        <NCollapseItem v-if="platformMode" name="runtime">
          <template #header>
            <div class="font-medium">3. 运行时设置</div>
          </template>
          <template #header-extra>
            <div class="text-xs text-slate-400">
              浏览器：{{ form.browser_enabled ? '开启' : '关闭' }} · Kimi Web Search：{{ form.kimi_web_search_enabled ? '开启' : '关闭' }}
            </div>
          </template>

          <NForm label-placement="left" label-width="120" class="mt-2">
            <NFormItem label="浏览器工具">
              <div class="flex items-center gap-3">
                <NSwitch v-model:value="form.browser_enabled" />
                <span class="text-sm text-slate-500">
                  {{ form.browser_enabled ? '已开启，Agent 可以使用浏览器访问网页' : '已关闭，Agent 无法使用浏览器' }}
                </span>
              </div>
            </NFormItem>
            <NFormItem label="Kimi Web Search">
              <div class="flex items-center gap-3">
                <NSwitch v-model:value="form.kimi_web_search_enabled" />
                <span class="text-sm text-slate-500">
                  {{ form.kimi_web_search_enabled ? '部署时为该实例写入 Kimi Web Search 配置' : '不为该实例新增 Web Search 配置' }}
                </span>
              </div>
            </NFormItem>
          </NForm>
        </NCollapseItem>

        <NCollapseItem name="confirm">
          <template #header>
            <div class="font-medium">{{ localManualMode ? '2. 确认创建' : '4. 确认创建' }}</div>
          </template>
          <template #header-extra>
            <div class="text-xs text-slate-400">{{ confirmSummary }}</div>
          </template>

          <div class="mt-2">
            <NDescriptions :column="1" label-placement="left" bordered class="mb-6">
              <NDescriptionsItem label="创建方式">
                <NTag :type="localManualMode ? 'warning' : 'success'" size="small">
                  {{ localManualMode ? '本地手动' : '平台托管' }}
                </NTag>
              </NDescriptionsItem>
              <NDescriptionsItem label="实例名称">{{ form.name || '—' }}</NDescriptionsItem>
              <NDescriptionsItem v-if="platformMode" label="ECS 节点">{{ selectedEcsName() }}</NDescriptionsItem>
              <NDescriptionsItem label="绑定灵魂">{{ selectedSoulName() }}</NDescriptionsItem>
              <NDescriptionsItem v-if="selectedSoul" label="所属用户">
                {{ selectedSoul.owner_display_name || selectedSoul.owner_username || '—' }}
              </NDescriptionsItem>
              <NDescriptionsItem v-if="selectedSoul" label="所属部门">
                {{ selectedSoul.owner_department_names?.length ? selectedSoul.owner_department_names.join(' / ') : '未分配部门' }}
              </NDescriptionsItem>
              <NDescriptionsItem v-if="platformMode" label="OpenClaw 镜像">{{ selectedImageName() }}</NDescriptionsItem>
              <NDescriptionsItem v-if="platformMode && selectedImage" :label="selectedImageRefLabel">
                {{ selectedImage.image_ref }}
              </NDescriptionsItem>
              <NDescriptionsItem v-if="platformMode" label="LLM 接入">
                <NTag :type="gatewayMode ? 'success' : 'warning'" size="small">
                  {{ gatewayMode ? '平台网关' : '直连 Provider' }}
                </NTag>
              </NDescriptionsItem>
              <template v-if="platformMode && showCatalogModels">
                <NDescriptionsItem label="默认模型">
                  <NTag size="small" type="primary">{{ getDefaultModelDisplayName() }}</NTag>
                </NDescriptionsItem>
                <NDescriptionsItem label="已选模型数">
                  {{ selectedModelIds.length }} 个
                </NDescriptionsItem>
              </template>
              <template v-else-if="platformMode">
                <NDescriptionsItem label="模型提供商">
                  <NTag size="small">{{ resolvedProvider || '—' }}</NTag>
                </NDescriptionsItem>
                <NDescriptionsItem label="模型">{{ resolvedModelName || '—' }}</NDescriptionsItem>
                <NDescriptionsItem v-if="directMode" label="API Key">
                  {{ form.api_key ? '已配置' : '未配置' }}
                </NDescriptionsItem>
              </template>
              <NDescriptionsItem v-if="platformMode" label="浏览器工具">
                <NTag :type="form.browser_enabled ? 'success' : 'default'" size="small">
                  {{ form.browser_enabled ? '开启' : '关闭' }}
                </NTag>
              </NDescriptionsItem>
              <NDescriptionsItem v-if="platformMode" label="Kimi Web Search">
                <NTag :type="form.kimi_web_search_enabled ? 'success' : 'default'" size="small">
                  {{ form.kimi_web_search_enabled ? '开启' : '关闭' }}
                </NTag>
              </NDescriptionsItem>
              <NDescriptionsItem v-if="localManualMode" label="创建后下一步">
                进入实例详情页，按指引在本机执行 `soul-agent login`、`attach`、`sync --daemon`，再让 `soul-bridge-plugin` 连上 Core。
              </NDescriptionsItem>
            </NDescriptions>

            <NAlert v-if="!canCreate" type="warning" class="mb-4">
              {{ localManualMode ? '仍有必填配置未完成：请至少补齐实例名称和 Soul 绑定。' : '仍有必填配置未完成：请至少补齐实例名称、ECS、镜像，以及模型配置。' }}
            </NAlert>

            <NAlert v-if="localManualMode" type="warning" class="mb-4">
              本地手动实例不会自动部署，也不会自动同步 Soul。只有当本机完成 attach、首次 Soul 同步并建立 bridge 连接后，聊天才会进入就绪状态。
            </NAlert>

            <NDivider />

            <NSpace justify="space-between">
              <NButton @click="router.push('/openclaw')">取消</NButton>
              <NSpace>
                <NButton :loading="loading" :disabled="!canCreate" @click="handleCreate(false)">
                  {{ localManualMode ? '创建本地实例' : '仅创建' }}
                </NButton>
                <NButton v-if="platformMode" type="primary" :loading="loading" :disabled="!canCreate" @click="handleCreate(true)">
                  创建并部署
                </NButton>
              </NSpace>
            </NSpace>
          </div>
        </NCollapseItem>
      </NCollapse>
    </NCard>
  </div>
</template>
