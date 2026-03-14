<script setup lang="ts">
import { ref, onMounted, h, reactive, computed } from 'vue'
import {
  NDataTable, NButton, NCard, NModal, NForm, NFormItem, NInput,
  NInputNumber, NSwitch, NTag, NSpace, NPopconfirm, NSpin, NTooltip,
  NSelect, NCollapse, NCollapseItem, useMessage,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import {
  listProviders, createProvider, updateProvider, deleteProvider,
  testProvider, testProviderConnection, createModel,
} from '../../api/modelProviders'
import { listModels, updateModel, deleteModel, testModel } from '../../api/models'
import { probeProvider, probeAll } from '../../api/healthMonitor'
import type {
  ModelProviderResponse,
  ModelProviderCreate,
  ModelResponse,
  ModelCreate,
  TestResult,
} from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()
const loading = ref(true)
const providers = ref<ModelProviderResponse[]>([])
const models = ref<ModelResponse[]>([])
const expandedProviderId = ref<string | null>(null)

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '模型管理' },
]

const apiTypeOptions = [
  { label: 'Anthropic Messages', value: 'anthropic-messages' },
  { label: 'OpenAI Completions', value: 'openai-completions' },
  { label: 'OpenAI Responses', value: 'openai-responses' },
  { label: 'Google Generative AI', value: 'google-generative-ai' },
  { label: 'Ollama', value: 'ollama' },
  { label: 'Bedrock Converse Stream', value: 'bedrock-converse-stream' },
]

const modalityOptions = [
  { label: 'text', value: 'text' },
  { label: 'image', value: 'image' },
  { label: 'audio', value: 'audio' },
  { label: 'video', value: 'video' },
]

const modelsByProvider = computed(() => {
  const grouped = new Map<string, ModelResponse[]>()
  for (const provider of providers.value) {
    grouped.set(provider.id, [])
  }
  for (const model of models.value) {
    const list = grouped.get(model.provider_id)
    if (list) {
      list.push(model)
    } else {
      grouped.set(model.provider_id, [model])
    }
  }
  for (const list of grouped.values()) {
    list.sort((a, b) => {
      if (a.sort_order !== b.sort_order) return a.sort_order - b.sort_order
      return a.display_name.localeCompare(b.display_name)
    })
  }
  return grouped
})

const addModelProvider = computed(() =>
  providers.value.find((provider) => provider.id === addModelProviderId.value) ?? null,
)

function getProviderModelCount(providerId: string) {
  return modelsByProvider.value.get(providerId)?.length ?? 0
}

function getEnabledModelCount(providerId: string) {
  return modelsByProvider.value.get(providerId)?.filter((model) => model.enabled).length ?? 0
}

function getReasoningModelCount(providerId: string) {
  return modelsByProvider.value.get(providerId)?.filter((model) => model.reasoning).length ?? 0
}

function getProviderHealthType(provider: ModelProviderResponse): 'default' | 'success' | 'error' {
  if (provider.last_check_ok === null) return 'default'
  return provider.last_check_ok ? 'success' : 'error'
}

function getProviderHealthLabel(provider: ModelProviderResponse) {
  if (provider.last_check_ok === null) return '未检测'
  return provider.last_check_ok ? '● 正常' : '✕ 异常'
}

function getCapabilityLabels(model: ModelResponse) {
  const inputModalities = new Set(model.input_modalities.map((item) => item.toLowerCase()))
  const outputModalities = new Set(model.output_modalities.map((item) => item.toLowerCase()))
  const labels: string[] = []

  if (model.reasoning) labels.push('reasoning')

  for (const modality of ['text', 'image', 'audio', 'video']) {
    const hasInput = inputModalities.has(modality)
    const hasOutput = outputModalities.has(modality)
    if (!hasInput && !hasOutput) continue
    if (hasInput && hasOutput) {
      labels.push(modality)
    } else if (hasInput) {
      labels.push(`${modality}-in`)
    } else {
      labels.push(`${modality}-out`)
    }
  }

  return labels
}

function formatCost(value: number | null): string {
  if (value == null) return '-'
  return `$${value.toFixed(2)}`
}

function formatNumber(value: number | null): string {
  if (value == null) return '-'
  if (value >= 1000000) return `${(value / 1000000).toFixed(1)}M`
  if (value >= 1000) return `${(value / 1000).toFixed(0)}K`
  return String(value)
}

function getProviderInitial(provider: ModelProviderResponse): string {
  return provider.display_name.trim().slice(0, 1).toUpperCase() || 'M'
}

function truncateMiddle(value: string, head = 28, tail = 18): string {
  if (value.length <= head + tail + 3) return value
  return `${value.slice(0, head)}...${value.slice(-tail)}`
}

const providerStats = computed(() => {
  const totalProviders = providers.value.length
  const enabledProviders = providers.value.filter((provider) => provider.enabled).length
  const healthyProviders = providers.value.filter((provider) => provider.last_check_ok === true).length
  const totalModels = models.value.length
  return {
    totalProviders,
    enabledProviders,
    healthyProviders,
    totalModels,
  }
})

function handleExpandedNamesUpdate(names: string | number | Array<string | number> | null) {
  if (Array.isArray(names)) {
    expandedProviderId.value = names.length > 0 ? String(names[0]) : null
    return
  }
  expandedProviderId.value = names == null ? null : String(names)
}

const showProviderModal = ref(false)
const providerModalTitle = ref('添加供应商')
const editingProviderId = ref<string | null>(null)
const providerFormLoading = ref(false)
const providerTestLoading = ref(false)
const providerTestResult = ref<TestResult | null>(null)
const providerForm = reactive<ModelProviderCreate & { api_key: string }>({
  name: '',
  display_name: '',
  api_type: 'openai-completions',
  base_url: '',
  api_key: '',
  enabled: true,
  config: {},
})

function resetProviderForm() {
  providerForm.name = ''
  providerForm.display_name = ''
  providerForm.api_type = 'openai-completions'
  providerForm.base_url = ''
  providerForm.api_key = ''
  providerForm.enabled = true
  providerForm.config = {}
  providerTestResult.value = null
  editingProviderId.value = null
}

function openCreateProvider() {
  resetProviderForm()
  providerModalTitle.value = '添加供应商'
  showProviderModal.value = true
}

function openEditProvider(provider: ModelProviderResponse) {
  resetProviderForm()
  editingProviderId.value = provider.id
  providerModalTitle.value = '编辑供应商'
  providerForm.name = provider.name
  providerForm.display_name = provider.display_name
  providerForm.api_type = provider.api_type
  providerForm.base_url = provider.base_url
  providerForm.api_key = ''
  providerForm.enabled = provider.enabled
  providerForm.config = { ...provider.config }
  showProviderModal.value = true
}

async function handleProviderSubmit() {
  if (
    !providerForm.name.trim()
    || !providerForm.display_name.trim()
    || !providerForm.base_url.trim()
  ) {
    message.warning('请填写必填字段')
    return
  }
  providerFormLoading.value = true
  try {
    const body: Partial<ModelProviderCreate> = {
      name: providerForm.name.trim(),
      display_name: providerForm.display_name.trim(),
      api_type: providerForm.api_type,
      base_url: providerForm.base_url.trim(),
      enabled: providerForm.enabled,
      config: providerForm.config,
    }
    if (providerForm.api_key) body.api_key = providerForm.api_key
    if (editingProviderId.value) {
      await updateProvider(editingProviderId.value, body)
      message.success('更新成功')
    } else {
      await createProvider(body as ModelProviderCreate)
      message.success('创建成功')
    }
    showProviderModal.value = false
    await load()
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '操作失败')
  } finally {
    providerFormLoading.value = false
  }
}

async function handleProviderModalTest() {
  providerTestLoading.value = true
  providerTestResult.value = null
  try {
    if (editingProviderId.value && !providerForm.api_key) {
      providerTestResult.value = await testProvider(editingProviderId.value)
    } else {
      providerTestResult.value = await testProviderConnection({
        api_type: providerForm.api_type,
        base_url: providerForm.base_url,
        api_key: providerForm.api_key,
      })
    }
    if (providerTestResult.value.success) {
      message.success('连接成功')
    } else {
      message.warning(providerTestResult.value.message || '连接失败')
    }
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '测试连接失败')
  } finally {
    providerTestLoading.value = false
  }
}

async function handleDeleteProvider(id: string) {
  try {
    await deleteProvider(id)
    message.success('已删除')
    await load()
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '删除失败')
  }
}

const probingId = ref<string | null>(null)
const probingAll = ref(false)

async function handleProbe(provider: ModelProviderResponse) {
  probingId.value = provider.id
  try {
    const log = await probeProvider(provider.id)
    provider.last_check_ok = log.success
    provider.last_check_at = log.checked_at
    message.success(log.success ? `连接正常 (${log.latency_ms}ms)` : `连接失败: ${log.error || '未知'}`)
  } catch {
    message.error('探测失败')
  } finally {
    probingId.value = null
  }
}

async function handleProbeAll() {
  probingAll.value = true
  try {
    const result = await probeAll()
    message.success(`已探测 ${result.probed} 个供应商：${result.ok} 正常 / ${result.fail} 异常`)
    await load()
  } catch {
    message.error('批量探测失败')
  } finally {
    probingAll.value = false
  }
}

async function handleToggleProviderEnabled(provider: ModelProviderResponse, enabled: boolean) {
  const previous = provider.enabled
  provider.enabled = enabled
  try {
    await updateProvider(provider.id, { enabled })
  } catch {
    provider.enabled = previous
    message.error('更新失败')
  }
}

const showAddModelModal = ref(false)
const addModelProviderId = ref<string>('')
const modelFormLoading = ref(false)
const addForm = reactive<ModelCreate>({
  model_id: '',
  display_name: '',
  description: '',
  reasoning: false,
  input_modalities: ['text'],
  output_modalities: ['text'],
  context_window: undefined as number | undefined,
  max_tokens: undefined as number | undefined,
  cost_input: undefined as number | undefined,
  cost_output: undefined as number | undefined,
  cost_cache_read: undefined as number | undefined,
  cost_cache_write: undefined as number | undefined,
  enabled: true,
  sort_order: 0,
  config: {},
})

function resetAddModelForm() {
  addForm.model_id = ''
  addForm.display_name = ''
  addForm.description = ''
  addForm.reasoning = false
  addForm.input_modalities = ['text']
  addForm.output_modalities = ['text']
  addForm.context_window = undefined
  addForm.max_tokens = undefined
  addForm.cost_input = undefined
  addForm.cost_output = undefined
  addForm.cost_cache_read = undefined
  addForm.cost_cache_write = undefined
  addForm.enabled = true
  addForm.sort_order = 0
  addForm.config = {}
}

function openAddModel(providerId: string) {
  resetAddModelForm()
  addModelProviderId.value = providerId
  showAddModelModal.value = true
}

async function handleAddModel() {
  if (!addForm.model_id.trim() || !addForm.display_name.trim()) {
    message.warning('请填写模型 ID 和显示名称')
    return
  }
  modelFormLoading.value = true
  try {
    await createModel(addModelProviderId.value, {
      ...addForm,
      model_id: addForm.model_id.trim(),
      display_name: addForm.display_name.trim(),
      description: addForm.description || undefined,
    })
    message.success('模型添加成功')
    showAddModelModal.value = false
    await load()
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '添加失败')
  } finally {
    modelFormLoading.value = false
  }
}

const showEditModelModal = ref(false)
const editingModel = ref<ModelResponse | null>(null)
const editModelTestResult = ref<TestResult | null>(null)
const testingModelId = ref<string | null>(null)
const editForm = reactive<Partial<ModelCreate>>({
  display_name: '',
  description: '',
  reasoning: false,
  input_modalities: ['text'],
  output_modalities: ['text'],
  context_window: undefined,
  max_tokens: undefined,
  cost_input: undefined,
  cost_output: undefined,
  cost_cache_read: undefined,
  cost_cache_write: undefined,
  enabled: true,
  sort_order: 0,
})

function resetEditModelForm() {
  editingModel.value = null
  editForm.display_name = ''
  editForm.description = ''
  editForm.reasoning = false
  editForm.input_modalities = ['text']
  editForm.output_modalities = ['text']
  editForm.context_window = undefined
  editForm.max_tokens = undefined
  editForm.cost_input = undefined
  editForm.cost_output = undefined
  editForm.cost_cache_read = undefined
  editForm.cost_cache_write = undefined
  editForm.enabled = true
  editForm.sort_order = 0
  editModelTestResult.value = null
}

function openEditModel(model: ModelResponse) {
  resetEditModelForm()
  editingModel.value = model
  editForm.display_name = model.display_name
  editForm.description = model.description || ''
  editForm.reasoning = model.reasoning
  editForm.input_modalities = [...model.input_modalities]
  editForm.output_modalities = [...model.output_modalities]
  editForm.context_window = model.context_window ?? undefined
  editForm.max_tokens = model.max_tokens ?? undefined
  editForm.cost_input = model.cost_input ?? undefined
  editForm.cost_output = model.cost_output ?? undefined
  editForm.cost_cache_read = model.cost_cache_read ?? undefined
  editForm.cost_cache_write = model.cost_cache_write ?? undefined
  editForm.enabled = model.enabled
  editForm.sort_order = model.sort_order
  showEditModelModal.value = true
}

async function handleEditModel() {
  if (!editingModel.value) return
  modelFormLoading.value = true
  try {
    await updateModel(editingModel.value.id, editForm)
    message.success('保存成功')
    showEditModelModal.value = false
    await load()
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '保存失败')
  } finally {
    modelFormLoading.value = false
  }
}

async function handleDeleteModel(id: string) {
  try {
    await deleteModel(id)
    message.success('已删除')
    await load()
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '删除失败')
  }
}

async function handleTestModel(id: string) {
  testingModelId.value = id
  if (editingModel.value?.id === id) {
    editModelTestResult.value = null
  }
  try {
    const result = await testModel(id)
    if (editingModel.value?.id === id) {
      editModelTestResult.value = result
    }
    if (result.success) {
      message.success(`测试成功 (${result.latency_ms}ms)`)
    } else {
      message.warning(result.message || '测试失败')
    }
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '测试失败')
  } finally {
    testingModelId.value = null
  }
}

async function handleToggleModelEnabled(model: ModelResponse, enabled: boolean) {
  const previous = model.enabled
  model.enabled = enabled
  try {
    await updateModel(model.id, { enabled })
  } catch {
    model.enabled = previous
    message.error('更新失败')
  }
}

const modelColumns: DataTableColumns<ModelResponse> = [
  {
    title: '显示名称',
    key: 'display_name',
    width: 160,
    sorter: (a, b) => a.display_name.localeCompare(b.display_name),
  },
  {
    title: '模型 ID',
    key: 'model_id',
    width: 220,
    render: (row) => h('code', { class: 'rounded bg-gray-100 px-1 py-0.5 text-xs' }, row.model_id),
  },
  {
    title: '能力',
    key: 'capabilities',
    width: 220,
    render: (row) => {
      const labels = getCapabilityLabels(row)
      if (!labels.length) return '-'
      const summary = labels.join(' / ')
      return h(
        'div',
        { class: 'truncate text-xs text-gray-600', title: summary },
        summary,
      )
    },
  },
  {
    title: '上下文窗口',
    key: 'context_window',
    width: 100,
    render: (row) => formatNumber(row.context_window),
    sorter: (a, b) => (a.context_window ?? 0) - (b.context_window ?? 0),
  },
  {
    title: '最大输出',
    key: 'max_tokens',
    width: 100,
    render: (row) => formatNumber(row.max_tokens),
  },
  {
    title: '成本 (in/out)',
    key: 'cost',
    width: 140,
    render: (row) => `${formatCost(row.cost_input)} / ${formatCost(row.cost_output)}`,
  },
  {
    title: '启用',
    key: 'enabled',
    width: 70,
    render: (row) =>
      h(NSwitch, {
        value: row.enabled,
        'onUpdate:value': (value: boolean) => handleToggleModelEnabled(row, value),
      }),
  },
  {
    title: '操作',
    key: 'actions',
    width: 180,
    render: (row) =>
      h(NSpace, { size: 'small' }, () => [
        h(NButton, { size: 'small', onClick: () => openEditModel(row) }, () => '编辑'),
        h(
          NButton,
          {
            size: 'small',
            loading: testingModelId.value === row.id,
            onClick: () => handleTestModel(row.id),
          },
          () => '测试',
        ),
        h(
          NPopconfirm,
          { onPositiveClick: () => handleDeleteModel(row.id) },
          {
            trigger: () => h(NButton, { size: 'small', type: 'error' }, () => '删除'),
            default: () => '确认删除此模型？',
          },
        ),
      ]),
  },
]

async function load() {
  loading.value = true
  try {
    const [providerList, modelList] = await Promise.all([listProviders(), listModels()])
    const previousExpanded = expandedProviderId.value
    providers.value = providerList
    models.value = modelList
    if (providerList.length === 0) {
      expandedProviderId.value = null
    } else if (previousExpanded && providerList.some((provider) => provider.id === previousExpanded)) {
      expandedProviderId.value = previousExpanded
    } else {
      expandedProviderId.value = providerList[0]?.id ?? null
    }
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div class="flex flex-col gap-3 xl:flex-row xl:items-end xl:justify-between">
      <div class="space-y-1">
        <div>
          <h1 class="text-xl font-semibold text-gray-900">模型供应商与模型目录</h1>
          <p class="mt-1 text-sm leading-6 text-gray-500">
            供应商负责连接与鉴权，模型负责能力、成本与排序。页面按单开手风琴组织，一次聚焦一个 Provider。
          </p>
        </div>
      </div>
      <NSpace>
        <NButton :loading="probingAll" @click="handleProbeAll">批量健康检测</NButton>
        <NButton type="primary" @click="openCreateProvider">添加供应商</NButton>
      </NSpace>
    </div>

    <div
      v-if="providers.length > 0"
      class="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"
    >
      <div class="border border-gray-200 bg-white px-4 py-3 shadow-sm">
        <div class="text-xs uppercase tracking-wide text-gray-400">Providers</div>
        <div class="mt-1 text-2xl font-semibold text-gray-900">{{ providerStats.totalProviders }}</div>
        <div class="mt-0.5 text-sm text-gray-500">当前已配置的模型供应商</div>
      </div>
      <div class="border border-gray-200 bg-white px-4 py-3 shadow-sm">
        <div class="text-xs uppercase tracking-wide text-gray-400">Enabled</div>
        <div class="mt-1 text-2xl font-semibold text-emerald-600">{{ providerStats.enabledProviders }}</div>
        <div class="mt-0.5 text-sm text-gray-500">处于启用状态的供应商</div>
      </div>
      <div class="border border-gray-200 bg-white px-4 py-3 shadow-sm">
        <div class="text-xs uppercase tracking-wide text-gray-400">Healthy</div>
        <div class="mt-1 text-2xl font-semibold text-sky-600">{{ providerStats.healthyProviders }}</div>
        <div class="mt-0.5 text-sm text-gray-500">最近健康检测通过</div>
      </div>
      <div class="border border-gray-200 bg-white px-4 py-3 shadow-sm">
        <div class="text-xs uppercase tracking-wide text-gray-400">Models</div>
        <div class="mt-1 text-2xl font-semibold text-violet-600">{{ providerStats.totalModels }}</div>
        <div class="mt-0.5 text-sm text-gray-500">所有 Provider 下的模型总数</div>
      </div>
    </div>

    <NSpin :show="loading">
      <NCard v-if="providers.length === 0 && !loading">
        <div class="space-y-3">
          <p class="text-sm text-gray-500">暂无模型供应商，请先添加供应商。</p>
          <NButton type="primary" @click="openCreateProvider">添加供应商</NButton>
        </div>
      </NCard>

      <NCollapse
        v-else
        accordion
        class="provider-collapse"
        :expanded-names="expandedProviderId"
        @update:expanded-names="handleExpandedNamesUpdate"
      >
        <NCollapseItem
          v-for="provider in providers"
          :key="provider.id"
          :name="provider.id"
        >
          <template #header>
            <div class="flex min-w-0 flex-1 items-start gap-3 overflow-hidden">
              <div class="flex h-10 w-10 shrink-0 items-center justify-center border border-slate-200 bg-slate-100 text-sm font-semibold text-slate-700">
                {{ getProviderInitial(provider) }}
              </div>
              <div class="min-w-0 flex-1 space-y-1">
                <div class="flex min-w-0 flex-wrap items-center gap-2">
                  <span class="truncate text-sm font-semibold text-gray-900">{{ provider.display_name }}</span>
                  <NTag size="small" :bordered="false">{{ provider.name }}</NTag>
                  <NTag size="small" type="info" :bordered="false">{{ provider.api_type }}</NTag>
                  <NTooltip v-if="provider.last_check_at" trigger="hover">
                    <template #trigger>
                      <NTag size="small" :type="getProviderHealthType(provider)" :bordered="false">
                        {{ getProviderHealthLabel(provider) }}
                      </NTag>
                    </template>
                    上次检测：{{ formatDate(provider.last_check_at) }}
                  </NTooltip>
                  <NTag v-else size="small" :bordered="false">未检测</NTag>
                  <NTag v-if="provider.is_builtin" size="small" type="success" :bordered="false">
                    内置
                  </NTag>
                  <NTag v-if="!provider.enabled" size="small" type="warning" :bordered="false">
                    已禁用
                  </NTag>
                </div>
                <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-gray-500">
                  <span class="max-w-full truncate">Base URL: {{ truncateMiddle(provider.base_url) }}</span>
                  <span>{{ getProviderModelCount(provider.id) }} 个模型</span>
                  <span>{{ getEnabledModelCount(provider.id) }} 个启用</span>
                  <span>{{ getReasoningModelCount(provider.id) }} 个 reasoning</span>
                  <span>更新于 {{ formatDate(provider.updated_at) }}</span>
                </div>
              </div>
            </div>
          </template>
          <template #header-extra>
            <div class="hidden text-right sm:block">
              <div class="text-xs font-medium text-gray-700">{{ getProviderModelCount(provider.id) }} 个模型</div>
              <div class="mt-1 text-[11px] text-gray-400">{{ getEnabledModelCount(provider.id) }} 个启用中</div>
            </div>
          </template>

          <div class="space-y-3">
            <div class="grid gap-3 xl:grid-cols-[minmax(0,2fr)_minmax(280px,1fr)]">
              <div class="border border-gray-200 bg-slate-50/80 p-3">
                <div class="flex items-center justify-between gap-3">
                  <h3 class="text-sm font-semibold text-gray-800">连接与基础信息</h3>
                  <NTag size="small" :type="getProviderHealthType(provider)" :bordered="false">
                    {{ getProviderHealthLabel(provider) }}
                  </NTag>
                </div>
                <div class="mt-3 border border-white bg-white px-3 py-2.5">
                  <div class="text-[11px] uppercase tracking-wide text-gray-400">Base URL</div>
                  <code class="mt-1.5 block break-all text-xs leading-5 text-gray-700">{{ provider.base_url }}</code>
                </div>
                <div class="mt-3 grid gap-x-4 gap-y-2 sm:grid-cols-2 xl:grid-cols-3">
                  <div class="border-t border-white pt-2">
                    <div class="text-[11px] uppercase tracking-wide text-gray-400">API Type</div>
                    <div class="mt-1 text-sm font-medium text-gray-800">{{ provider.api_type }}</div>
                  </div>
                  <div class="border-t border-white pt-2">
                    <div class="text-[11px] uppercase tracking-wide text-gray-400">Created</div>
                    <div class="mt-1 text-sm font-medium text-gray-800">{{ formatDate(provider.created_at) }}</div>
                  </div>
                  <div class="border-t border-white pt-2">
                    <div class="text-[11px] uppercase tracking-wide text-gray-400">Updated</div>
                    <div class="mt-1 text-sm font-medium text-gray-800">{{ formatDate(provider.updated_at) }}</div>
                  </div>
                  <div class="border-t border-white pt-2">
                    <div class="text-[11px] uppercase tracking-wide text-gray-400">Models</div>
                    <div class="mt-1 text-sm font-medium text-gray-800">{{ getProviderModelCount(provider.id) }}</div>
                  </div>
                  <div class="border-t border-white pt-2">
                    <div class="text-[11px] uppercase tracking-wide text-gray-400">Enabled Models</div>
                    <div class="mt-1 text-sm font-medium text-gray-800">{{ getEnabledModelCount(provider.id) }}</div>
                  </div>
                  <div class="border-t border-white pt-2">
                    <div class="text-[11px] uppercase tracking-wide text-gray-400">Last Probe</div>
                    <div class="mt-1 text-sm font-medium text-gray-800">
                      {{ provider.last_check_at ? formatDate(provider.last_check_at) : '未检测' }}
                    </div>
                  </div>
                </div>
              </div>

              <div class="border border-gray-200 bg-white p-3">
                <div class="flex items-center justify-between gap-3">
                  <h3 class="text-sm font-semibold text-gray-800">操作面板</h3>
                  <NSwitch
                    :value="provider.enabled"
                    @update:value="(value: boolean) => handleToggleProviderEnabled(provider, value)"
                  />
                </div>
                <div class="mt-3 grid gap-2 sm:grid-cols-2">
                  <NButton size="small" :loading="probingId === provider.id" @click="handleProbe(provider)">
                    探测连接
                  </NButton>
                  <NButton size="small" @click="openEditProvider(provider)">编辑供应商</NButton>
                  <NButton size="small" type="primary" @click="openAddModel(provider.id)">
                    添加模型
                  </NButton>
                  <NButton v-if="provider.is_builtin" size="small" disabled>内置 Provider</NButton>
                  <NPopconfirm v-else @positive-click="handleDeleteProvider(provider.id)">
                    <template #trigger>
                      <NButton size="small" type="error">删除供应商</NButton>
                    </template>
                    确认删除此供应商？关联的模型也将被删除。
                  </NPopconfirm>
                </div>
                <div class="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-xs text-gray-500">
                  <span>Provider：{{ provider.name }}</span>
                  <span>状态：{{ provider.enabled ? '已启用' : '已禁用' }}</span>
                  <span>健康：{{ getProviderHealthLabel(provider) }}</span>
                </div>
              </div>
            </div>

            <div class="overflow-hidden border border-gray-200 bg-white">
              <div class="flex flex-col gap-2 border-b border-gray-100 bg-slate-50 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
                <h3 class="text-sm font-semibold text-gray-800">模型列表</h3>
                <div class="flex flex-wrap gap-2">
                  <NTag size="small" :bordered="false">共 {{ getProviderModelCount(provider.id) }} 个</NTag>
                  <NTag size="small" type="success" :bordered="false">启用 {{ getEnabledModelCount(provider.id) }}</NTag>
                  <NTag size="small" type="warning" :bordered="false">reasoning {{ getReasoningModelCount(provider.id) }}</NTag>
                </div>
              </div>

              <NDataTable
                v-if="getProviderModelCount(provider.id) > 0"
                :columns="modelColumns"
                :data="modelsByProvider.get(provider.id) || []"
                :row-key="(row: ModelResponse) => row.id"
                :bordered="false"
                size="small"
                :scroll-x="1150"
              />
              <div
                v-else
                class="px-4 py-8 text-center text-sm text-gray-500"
              >
                暂无模型，点击“添加模型”开始配置。
              </div>
            </div>
          </div>
        </NCollapseItem>
      </NCollapse>
    </NSpin>

    <NModal
      :show="showProviderModal"
      :title="providerModalTitle"
      preset="card"
      style="width: 560px"
      :mask-closable="false"
      @update:show="(value: boolean) => { showProviderModal = value; if (!value) resetProviderForm() }"
    >
      <NForm label-placement="top">
        <NFormItem label="名称（唯一标识）" required>
          <NInput
            v-model:value="providerForm.name"
            placeholder="如：anthropic、openai-custom"
            :disabled="!!editingProviderId"
          />
        </NFormItem>
        <NFormItem label="显示名称" required>
          <NInput v-model:value="providerForm.display_name" placeholder="如：Anthropic Claude" />
        </NFormItem>
        <NFormItem label="API 类型" required>
          <NSelect
            v-model:value="providerForm.api_type"
            :options="apiTypeOptions"
            placeholder="选择 API 类型"
          />
        </NFormItem>
        <NFormItem label="Base URL" required>
          <NInput v-model:value="providerForm.base_url" placeholder="如：https://api.anthropic.com" />
        </NFormItem>
        <NFormItem label="API Key">
          <NInput
            v-model:value="providerForm.api_key"
            type="password"
            show-password-on="click"
            :placeholder="editingProviderId ? '留空表示不修改' : '输入 API Key'"
          />
        </NFormItem>
        <NFormItem label="启用">
          <NSwitch v-model:value="providerForm.enabled" />
        </NFormItem>

        <NFormItem v-if="providerTestResult" label="测试结果">
          <div style="display:flex; flex-direction:column; gap:4px; width:100%">
            <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap">
              <NTag :type="providerTestResult.success ? 'success' : 'error'" size="medium">
                {{ providerTestResult.success ? '连接成功' : '连接失败' }}
                <template v-if="providerTestResult.latency_ms">
                  ({{ providerTestResult.latency_ms }}ms)
                </template>
              </NTag>
              <span
                v-if="providerTestResult.message"
                :style="{ color: providerTestResult.success ? '#18a058' : '#d03050', fontSize: '13px' }"
              >
                {{ providerTestResult.message }}
              </span>
            </div>
            <div
              v-if="!providerTestResult.success && providerTestResult.error"
              style="background:#fff1f2; border:1px solid #ffd6d6; border-radius:4px; padding:6px 10px; font-size:12px; color:#d03050; word-break:break-all; white-space:pre-wrap; max-height:120px; overflow-y:auto"
            >{{ JSON.stringify(providerTestResult.error, null, 2) }}</div>
            <div
              v-if="providerTestResult.success && providerTestResult.response_preview"
              style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:4px; padding:6px 10px; font-size:12px; color:#166534;"
            >{{ providerTestResult.response_preview }}</div>
          </div>
        </NFormItem>

        <NFormItem>
          <NSpace>
            <NButton
              :loading="providerTestLoading"
              :disabled="!providerForm.base_url || (!providerForm.api_key && !editingProviderId)"
              @click="handleProviderModalTest"
            >
              测试连接
            </NButton>
            <NButton type="primary" :loading="providerFormLoading" @click="handleProviderSubmit">
              {{ editingProviderId ? '保存' : '创建' }}
            </NButton>
          </NSpace>
        </NFormItem>
      </NForm>
    </NModal>

    <NModal
      :show="showAddModelModal"
      :title="addModelProvider ? `添加模型 · ${addModelProvider.display_name}` : '添加模型'"
      preset="card"
      style="width: 600px"
      :mask-closable="false"
      @update:show="(value: boolean) => { showAddModelModal = value; if (!value) resetAddModelForm() }"
    >
      <NForm label-placement="top">
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="模型 ID" required>
            <NInput v-model:value="addForm.model_id" placeholder="如：claude-sonnet-4-20250514" />
          </NFormItem>
          <NFormItem label="显示名称" required>
            <NInput v-model:value="addForm.display_name" placeholder="如：Claude Sonnet 4" />
          </NFormItem>
        </div>
        <NFormItem label="描述">
          <NInput v-model:value="addForm.description" type="textarea" :rows="2" placeholder="模型描述（可选）" />
        </NFormItem>
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="上下文窗口">
            <NInputNumber v-model:value="addForm.context_window" :min="0" placeholder="如 200000" class="w-full" />
          </NFormItem>
          <NFormItem label="最大输出 Token">
            <NInputNumber v-model:value="addForm.max_tokens" :min="0" placeholder="如 8192" class="w-full" />
          </NFormItem>
        </div>
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="输入模态">
            <NSelect
              v-model:value="addForm.input_modalities"
              :options="modalityOptions"
              multiple
              placeholder="选择输入模态"
            />
          </NFormItem>
          <NFormItem label="输出模态">
            <NSelect
              v-model:value="addForm.output_modalities"
              :options="modalityOptions"
              multiple
              placeholder="选择输出模态"
            />
          </NFormItem>
        </div>
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="输入成本 ($/M tokens)">
            <NInputNumber v-model:value="addForm.cost_input" :min="0" :precision="4" class="w-full" />
          </NFormItem>
          <NFormItem label="输出成本 ($/M tokens)">
            <NInputNumber v-model:value="addForm.cost_output" :min="0" :precision="4" class="w-full" />
          </NFormItem>
        </div>
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="缓存读取成本">
            <NInputNumber v-model:value="addForm.cost_cache_read" :min="0" :precision="4" class="w-full" />
          </NFormItem>
          <NFormItem label="缓存写入成本">
            <NInputNumber v-model:value="addForm.cost_cache_write" :min="0" :precision="4" class="w-full" />
          </NFormItem>
        </div>
        <div class="grid grid-cols-3 gap-x-4">
          <NFormItem label="推理模型">
            <NSwitch v-model:value="addForm.reasoning" />
          </NFormItem>
          <NFormItem label="启用">
            <NSwitch v-model:value="addForm.enabled" />
          </NFormItem>
          <NFormItem label="排序">
            <NInputNumber v-model:value="addForm.sort_order" :min="0" class="w-full" />
          </NFormItem>
        </div>
        <NFormItem>
          <NButton type="primary" :loading="modelFormLoading" @click="handleAddModel">添加</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <NModal
      :show="showEditModelModal"
      title="编辑模型"
      preset="card"
      style="width: 600px"
      :mask-closable="false"
      @update:show="(value: boolean) => { showEditModelModal = value; if (!value) resetEditModelForm() }"
    >
      <NForm label-placement="top">
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="模型 ID">
            <NInput :value="editingModel?.model_id" disabled />
          </NFormItem>
          <NFormItem label="显示名称" required>
            <NInput v-model:value="editForm.display_name" />
          </NFormItem>
        </div>
        <NFormItem label="描述">
          <NInput v-model:value="editForm.description" type="textarea" :rows="2" />
        </NFormItem>
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="上下文窗口">
            <NInputNumber v-model:value="editForm.context_window" :min="0" class="w-full" />
          </NFormItem>
          <NFormItem label="最大输出 Token">
            <NInputNumber v-model:value="editForm.max_tokens" :min="0" class="w-full" />
          </NFormItem>
        </div>
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="输入模态">
            <NSelect v-model:value="editForm.input_modalities" :options="modalityOptions" multiple />
          </NFormItem>
          <NFormItem label="输出模态">
            <NSelect v-model:value="editForm.output_modalities" :options="modalityOptions" multiple />
          </NFormItem>
        </div>
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="输入成本 ($/M tokens)">
            <NInputNumber v-model:value="editForm.cost_input" :min="0" :precision="4" class="w-full" />
          </NFormItem>
          <NFormItem label="输出成本 ($/M tokens)">
            <NInputNumber v-model:value="editForm.cost_output" :min="0" :precision="4" class="w-full" />
          </NFormItem>
        </div>
        <div class="grid grid-cols-2 gap-x-4">
          <NFormItem label="缓存读取成本">
            <NInputNumber v-model:value="editForm.cost_cache_read" :min="0" :precision="4" class="w-full" />
          </NFormItem>
          <NFormItem label="缓存写入成本">
            <NInputNumber v-model:value="editForm.cost_cache_write" :min="0" :precision="4" class="w-full" />
          </NFormItem>
        </div>
        <div class="grid grid-cols-3 gap-x-4">
          <NFormItem label="推理模型">
            <NSwitch v-model:value="editForm.reasoning" />
          </NFormItem>
          <NFormItem label="启用">
            <NSwitch v-model:value="editForm.enabled" />
          </NFormItem>
          <NFormItem label="排序">
            <NInputNumber v-model:value="editForm.sort_order" :min="0" class="w-full" />
          </NFormItem>
        </div>

        <NFormItem v-if="editModelTestResult" label="测试结果">
          <NTag :type="editModelTestResult.success ? 'success' : 'error'" size="medium">
            {{ editModelTestResult.success ? '测试通过' : '测试失败' }}
            <template v-if="editModelTestResult.latency_ms">
              ({{ editModelTestResult.latency_ms }}ms)
            </template>
          </NTag>
          <span v-if="editModelTestResult.response_preview" class="ml-2 max-w-xs truncate text-xs text-gray-500">
            {{ editModelTestResult.response_preview }}
          </span>
        </NFormItem>

        <NFormItem>
          <NSpace>
            <NButton
              :loading="testingModelId === editingModel?.id"
              :disabled="!editingModel"
              @click="handleTestModel(editingModel!.id)"
            >
              测试模型
            </NButton>
            <NButton type="primary" :loading="modelFormLoading" @click="handleEditModel">保存</NButton>
          </NSpace>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>

<style scoped>
.provider-collapse {
  padding-top: 8px;
}

.provider-collapse :deep(.n-collapse-item) {
  border: 1px solid #e5e7eb;
  border-radius: 0;
  background: #ffffff;
  overflow: hidden;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}

.provider-collapse :deep(.n-collapse-item + .n-collapse-item) {
  margin-top: 10px;
}

.provider-collapse :deep(.n-collapse-item:first-child) {
  margin-top: 0 !important;
}

.provider-collapse :deep(.n-collapse-item:first-child .n-collapse-item__header) {
  padding-top: 16px;
}

.provider-collapse :deep(.n-collapse-item__header) {
  padding: 14px 16px;
  align-items: flex-start;
}

.provider-collapse :deep(.n-collapse-item__header-main) {
  min-width: 0;
}

.provider-collapse :deep(.n-collapse-item__content-wrapper) {
  border-top: 1px solid #eef2f7;
}

.provider-collapse :deep(.n-collapse-item__content-inner) {
  padding: 14px 16px 16px;
}
</style>
