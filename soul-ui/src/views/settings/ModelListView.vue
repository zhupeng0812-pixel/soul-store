<script setup lang="ts">
import { ref, onMounted, h, reactive, computed } from 'vue'
import {
  NDataTable, NButton, NCard, NModal, NForm, NFormItem, NInput,
  NInputNumber, NSwitch, NTag, NSpace, NPopconfirm, NSpin,
  NCollapse, NCollapseItem, NSelect,
  useMessage, NTooltip,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listProviders, createModel } from '../../api/modelProviders'
import { listModels, updateModel, deleteModel, testModel } from '../../api/models'
import type { ModelProviderResponse, ModelResponse, ModelCreate, TestResult } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()
const loading = ref(true)
const providers = ref<ModelProviderResponse[]>([])
const models = ref<ModelResponse[]>([])

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '模型管理' },
]

// Filters
const filterReasoning = ref<boolean | null>(null)
const filterModality = ref<string | null>(null)
const filterProvider = ref<string | null>(null)
const filterSearch = ref('')

const reasoningOptions = [
  { label: '全部', value: null },
  { label: '推理模型', value: true },
  { label: '非推理模型', value: false },
]

const modalityFilterOptions = computed(() => [
  { label: '全部', value: null },
  { label: 'text', value: 'text' },
  { label: 'image', value: 'image' },
  { label: 'audio', value: 'audio' },
  { label: 'video', value: 'video' },
])

const providerOptions = computed(() => [
  { label: '全部供应商', value: null },
  ...providers.value.map(p => ({ label: p.display_name, value: p.id })),
])

const filteredModels = computed(() => {
  return models.value.filter((m) => {
    if (filterReasoning.value !== null && m.reasoning !== filterReasoning.value) return false
    if (filterModality.value && !m.input_modalities.includes(filterModality.value)) return false
    if (filterProvider.value && m.provider_id !== filterProvider.value) return false
    if (filterSearch.value.trim()) {
      const q = filterSearch.value.toLowerCase()
      if (!m.display_name.toLowerCase().includes(q) && !m.model_id.toLowerCase().includes(q)) return false
    }
    return true
  })
})

// Group models by provider (uses filtered models)
const modelsByProvider = computed(() => {
  const map = new Map<string, ModelResponse[]>()
  for (const p of providers.value) {
    map.set(p.id, [])
  }
  for (const m of filteredModels.value) {
    const list = map.get(m.provider_id)
    if (list) list.push(m)
    else map.set(m.provider_id, [m])
  }
  // Only return providers that have models after filtering
  const result = new Map<string, ModelResponse[]>()
  for (const [k, v] of map.entries()) {
    if (v.length > 0) result.set(k, v)
  }
  return result
})

// Add model modal
const showAddModal = ref(false)
const addProviderId = ref<string>('')
const formLoading = ref(false)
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

// Edit model modal
const showEditModal = ref(false)
const editingModel = ref<ModelResponse | null>(null)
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

// Test
const testLoading = ref(false)
const testResult = ref<TestResult | null>(null)

const modalityOptions = [
  { label: 'text', value: 'text' },
  { label: 'image', value: 'image' },
  { label: 'audio', value: 'audio' },
  { label: 'video', value: 'video' },
]

function resetAddForm() {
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
  testResult.value = null
}

function openAddModel(providerId: string) {
  resetAddForm()
  addProviderId.value = providerId
  showAddModal.value = true
}

function openEditModel(m: ModelResponse) {
  editingModel.value = m
  editForm.display_name = m.display_name
  editForm.description = m.description || ''
  editForm.reasoning = m.reasoning
  editForm.input_modalities = [...m.input_modalities]
  editForm.output_modalities = [...m.output_modalities]
  editForm.context_window = m.context_window ?? undefined
  editForm.max_tokens = m.max_tokens ?? undefined
  editForm.cost_input = m.cost_input ?? undefined
  editForm.cost_output = m.cost_output ?? undefined
  editForm.cost_cache_read = m.cost_cache_read ?? undefined
  editForm.cost_cache_write = m.cost_cache_write ?? undefined
  editForm.enabled = m.enabled
  editForm.sort_order = m.sort_order
  testResult.value = null
  showEditModal.value = true
}

async function handleAddModel() {
  if (!addForm.model_id.trim() || !addForm.display_name.trim()) {
    message.warning('请填写模型 ID 和显示名称')
    return
  }
  formLoading.value = true
  try {
    await createModel(addProviderId.value, {
      ...addForm,
      model_id: addForm.model_id.trim(),
      display_name: addForm.display_name.trim(),
      description: addForm.description || undefined,
    })
    message.success('模型添加成功')
    showAddModal.value = false
    await load()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '添加失败')
  } finally {
    formLoading.value = false
  }
}

async function handleEditModel() {
  if (!editingModel.value) return
  formLoading.value = true
  try {
    await updateModel(editingModel.value.id, editForm)
    message.success('保存成功')
    showEditModal.value = false
    await load()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '保存失败')
  } finally {
    formLoading.value = false
  }
}

async function handleDeleteModel(id: string) {
  try {
    await deleteModel(id)
    message.success('已删除')
    await load()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '删除失败')
  }
}

async function handleTestModel(id: string) {
  testLoading.value = true
  testResult.value = null
  try {
    testResult.value = await testModel(id)
    if (testResult.value.success) {
      message.success(`测试成功 (${testResult.value.latency_ms}ms)`)
    } else {
      message.warning(testResult.value.message || '测试失败')
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '测试失败')
  } finally {
    testLoading.value = false
  }
}

async function handleToggleEnabled(m: ModelResponse, enabled: boolean) {
  try {
    await updateModel(m.id, { enabled })
    m.enabled = enabled
  } catch {
    message.error('更新失败')
  }
}

function getCapabilityTags(m: ModelResponse) {
  const tags: { label: string; type: 'info' | 'success' | 'warning' }[] = []
  if (m.reasoning) tags.push({ label: 'reasoning', type: 'warning' })
  if (m.input_modalities.includes('image')) tags.push({ label: 'vision', type: 'info' })
  if (m.input_modalities.includes('audio') || m.output_modalities.includes('audio'))
    tags.push({ label: 'audio', type: 'success' })
  return tags
}

function formatCost(v: number | null): string {
  if (v == null) return '-'
  return `$${v.toFixed(2)}`
}

function formatNumber(v: number | null): string {
  if (v == null) return '-'
  if (v >= 1000000) return `${(v / 1000000).toFixed(1)}M`
  if (v >= 1000) return `${(v / 1000).toFixed(0)}K`
  return String(v)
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
    width: 200,
    render: (row) => h('code', { class: 'text-xs bg-gray-100 px-1 py-0.5 rounded' }, row.model_id),
  },
  {
    title: '能力',
    key: 'capabilities',
    width: 180,
    render: (row) => {
      const tags = getCapabilityTags(row)
      if (!tags.length) return '-'
      return h(NSpace, { size: 4 }, () =>
        tags.map((t) => h(NTag, { size: 'small', type: t.type, bordered: false, key: t.label }, () => t.label)),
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
        'onUpdate:value': (v: boolean) => handleToggleEnabled(row, v),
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
          { size: 'small', loading: testLoading.value, onClick: () => handleTestModel(row.id) },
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
    providers.value = providerList
    models.value = modelList
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div class="flex items-center justify-between">
      <h2 class="text-lg font-semibold text-gray-800">模型管理</h2>
    </div>

    <!-- Filter Bar -->
    <NCard size="small">
      <div class="flex flex-wrap items-center gap-3">
        <NInput
          v-model:value="filterSearch"
          placeholder="搜索模型名称/ID"
          clearable
          style="width: 200px"
        />
        <NSelect
          v-model:value="filterProvider"
          :options="providerOptions"
          placeholder="供应商"
          clearable
          style="width: 160px"
        />
        <NSelect
          v-model:value="filterReasoning"
          :options="reasoningOptions"
          placeholder="推理"
          style="width: 130px"
        />
        <NSelect
          v-model:value="filterModality"
          :options="modalityFilterOptions"
          placeholder="输入模态"
          clearable
          style="width: 120px"
        />
        <span class="text-sm text-gray-500">共 {{ filteredModels.length }} 个模型</span>
      </div>
    </NCard>

    <NSpin :show="loading">
      <NCard v-if="providers.length === 0 && !loading">
        <p class="text-gray-500">暂无模型供应商，请先在「模型供应商」页面添加。</p>
      </NCard>

      <NCollapse v-else :default-expanded-names="providers.map(p => p.id)">
        <NCollapseItem
          v-for="prov in providers.filter(p => modelsByProvider.has(p.id))"
          :key="prov.id"
          :name="prov.id"
        >
          <template #header>
            <div class="flex items-center gap-2">
              <span class="font-medium">{{ prov.display_name }}</span>
              <NTag size="small" :bordered="false">{{ prov.name }}</NTag>
              <NTag size="small" type="info" :bordered="false">{{ prov.api_type }}</NTag>
              <NTag v-if="!prov.enabled" size="small" type="warning" :bordered="false">已禁用</NTag>
            </div>
          </template>
          <template #header-extra>
            <NButton size="small" type="primary" @click.stop="openAddModel(prov.id)">
              添加模型
            </NButton>
          </template>

          <NDataTable
            :columns="modelColumns"
            :data="modelsByProvider.get(prov.id) || []"
            :row-key="(r: ModelResponse) => r.id"
            :bordered="false"
            size="small"
          />
        </NCollapseItem>
      </NCollapse>
    </NSpin>

    <!-- Add Model Modal -->
    <NModal
      :show="showAddModal"
      title="添加模型"
      preset="card"
      style="width: 600px"
      :mask-closable="false"
      @update:show="(v: boolean) => { showAddModal = v }"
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
            <NSelect v-model:value="addForm.input_modalities" :options="modalityOptions" multiple placeholder="选择输入模态" />
          </NFormItem>
          <NFormItem label="输出模态">
            <NSelect v-model:value="addForm.output_modalities" :options="modalityOptions" multiple placeholder="选择输出模态" />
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
          <NButton type="primary" :loading="formLoading" @click="handleAddModel">添加</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <!-- Edit Model Modal -->
    <NModal
      :show="showEditModal"
      title="编辑模型"
      preset="card"
      style="width: 600px"
      :mask-closable="false"
      @update:show="(v: boolean) => { showEditModal = v }"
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

        <!-- Test result inline -->
        <NFormItem v-if="testResult" label="测试结果">
          <NTag :type="testResult.success ? 'success' : 'error'" size="medium">
            {{ testResult.success ? '测试通过' : '测试失败' }}
            <template v-if="testResult.latency_ms"> ({{ testResult.latency_ms }}ms)</template>
          </NTag>
          <span v-if="testResult.response_preview" class="ml-2 text-xs text-gray-500 truncate max-w-xs">
            {{ testResult.response_preview }}
          </span>
        </NFormItem>

        <NFormItem>
          <NSpace>
            <NButton
              :loading="testLoading"
              @click="handleTestModel(editingModel!.id)"
              :disabled="!editingModel"
            >
              测试模型
            </NButton>
            <NButton type="primary" :loading="formLoading" @click="handleEditModel">保存</NButton>
          </NSpace>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>
