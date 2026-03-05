<script setup lang="ts">
import { ref, onMounted, h, reactive } from 'vue'
import {
  NDataTable, NButton, NCard, NModal, NForm, NFormItem, NInput,
  NSelect, NSwitch, NTag, NSpace, NPopconfirm, NSpin, NTooltip,
  useMessage,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import {
  listProviders, createProvider, updateProvider, deleteProvider,
  testProvider, testProviderConnection,
} from '../../api/modelProviders'
import { probeProvider, probeAll } from '../../api/healthMonitor'
import type { ModelProviderResponse, ModelProviderCreate, TestResult } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()
const loading = ref(true)
const providers = ref<ModelProviderResponse[]>([])

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '模型供应商' },
]

// Modal
const showModal = ref(false)
const modalTitle = ref('添加供应商')
const editingId = ref<string | null>(null)
const formLoading = ref(false)
const form = reactive<ModelProviderCreate & { api_key: string }>({
  name: '',
  display_name: '',
  api_type: 'openai-completions',
  base_url: '',
  api_key: '',
  enabled: true,
  config: {},
})

// Test result
const testLoading = ref(false)
const testResult = ref<TestResult | null>(null)

const apiTypeOptions = [
  { label: 'Anthropic Messages', value: 'anthropic-messages' },
  { label: 'OpenAI Completions', value: 'openai-completions' },
  { label: 'OpenAI Responses', value: 'openai-responses' },
  { label: 'Google Generative AI', value: 'google-generative-ai' },
  { label: 'Ollama', value: 'ollama' },
  { label: 'Bedrock Converse Stream', value: 'bedrock-converse-stream' },
]

function resetForm() {
  form.name = ''
  form.display_name = ''
  form.api_type = 'openai-completions'
  form.base_url = ''
  form.api_key = ''
  form.enabled = true
  form.config = {}
  testResult.value = null
  editingId.value = null
}

function openCreate() {
  resetForm()
  modalTitle.value = '添加供应商'
  showModal.value = true
}

function openEdit(row: ModelProviderResponse) {
  resetForm()
  editingId.value = row.id
  modalTitle.value = '编辑供应商'
  form.name = row.name
  form.display_name = row.display_name
  form.api_type = row.api_type
  form.base_url = row.base_url
  form.api_key = ''
  form.enabled = row.enabled
  form.config = { ...row.config }
  showModal.value = true
}

async function handleSubmit() {
  if (!form.name.trim() || !form.display_name.trim() || !form.base_url.trim()) {
    message.warning('请填写必填字段')
    return
  }
  formLoading.value = true
  try {
    const body: Partial<ModelProviderCreate> = {
      name: form.name.trim(),
      display_name: form.display_name.trim(),
      api_type: form.api_type,
      base_url: form.base_url.trim(),
      enabled: form.enabled,
      config: form.config,
    }
    if (form.api_key) body.api_key = form.api_key
    if (editingId.value) {
      await updateProvider(editingId.value, body)
      message.success('更新成功')
    } else {
      await createProvider(body as ModelProviderCreate)
      message.success('创建成功')
    }
    showModal.value = false
    await load()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '操作失败')
  } finally {
    formLoading.value = false
  }
}

async function handleTest() {
  testLoading.value = true
  testResult.value = null
  try {
    if (editingId.value && !form.api_key) {
      // Editing existing provider without new key — test via provider endpoint
      testResult.value = await testProvider(editingId.value)
    } else {
      // New or with key change — test connection
      testResult.value = await testProviderConnection({
        api_type: form.api_type,
        base_url: form.base_url,
        api_key: form.api_key,
      })
    }
    if (testResult.value.success) {
      message.success('连接成功')
    } else {
      message.warning(testResult.value.message || '连接失败')
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '测试连接失败')
  } finally {
    testLoading.value = false
  }
}

async function handleDelete(id: string) {
  try {
    await deleteProvider(id)
    message.success('已删除')
    await load()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '删除失败')
  }
}

const probingId = ref<string | null>(null)
const probingAll = ref(false)

async function handleProbe(row: ModelProviderResponse) {
  probingId.value = row.id
  try {
    const log = await probeProvider(row.id)
    row.last_check_ok = log.success
    row.last_check_at = log.checked_at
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
    const r = await probeAll()
    message.success(`已探测 ${r.probed} 个供应商：${r.ok} 正常 / ${r.fail} 异常`)
    await load()
  } catch {
    message.error('批量探测失败')
  } finally {
    probingAll.value = false
  }
}

async function handleToggleEnabled(row: ModelProviderResponse, enabled: boolean) {
  try {
    await updateProvider(row.id, { enabled })
    row.enabled = enabled
  } catch {
    message.error('更新失败')
  }
}

const columns: DataTableColumns<ModelProviderResponse> = [
  {
    title: '显示名称',
    key: 'display_name',
    width: 160,
    sorter: (a, b) => a.display_name.localeCompare(b.display_name),
  },
  {
    title: '名称',
    key: 'name',
    width: 120,
    render: (row) => h(NTag, { size: 'small', bordered: false }, () => row.name),
  },
  {
    title: 'API 类型',
    key: 'api_type',
    width: 160,
    render: (row) => h(NTag, { size: 'small', type: 'info', bordered: false }, () => row.api_type),
  },
  {
    title: 'Base URL',
    key: 'base_url',
    width: 200,
    ellipsis: { tooltip: true },
  },
  {
    title: '模型数',
    key: 'model_count',
    width: 80,
    sorter: (a, b) => a.model_count - b.model_count,
  },
  {
    title: '启用',
    key: 'enabled',
    width: 80,
    render: (row) =>
      h(NSwitch, {
        value: row.enabled,
        'onUpdate:value': (v: boolean) => handleToggleEnabled(row, v),
      }),
  },
  {
    title: '健康',
    key: 'health',
    width: 90,
    render: (row) => {
      if (row.last_check_ok === null) {
        return h(NTag, { size: 'small', type: 'default' }, () => '未检测')
      }
      const tooltip = row.last_check_at ? `上次检测: ${formatDate(row.last_check_at)}` : ''
      return h(
        NTooltip,
        { trigger: 'hover' },
        {
          trigger: () => h(
            NTag,
            { size: 'small', type: row.last_check_ok ? 'success' : 'error' },
            () => row.last_check_ok ? '● 正常' : '✕ 异常',
          ),
          default: () => tooltip,
        },
      )
    },
  },
  {
    title: '操作',
    key: 'actions',
    width: 200,
    render: (row) =>
      h(NSpace, { size: 'small' }, () => [
        h(NButton, {
          size: 'small',
          loading: probingId.value === row.id,
          onClick: () => handleProbe(row),
        }, () => '探测'),
        h(NButton, { size: 'small', onClick: () => openEdit(row) }, () => '编辑'),
        row.is_builtin
          ? h(NButton, { size: 'small', disabled: true }, () => '内置')
          : h(
              NPopconfirm,
              { onPositiveClick: () => handleDelete(row.id) },
              {
                trigger: () => h(NButton, { size: 'small', type: 'error' }, () => '删除'),
                default: () => '确认删除此供应商？关联的模型也将被删除。',
              },
            ),
      ]),
  },
]

async function load() {
  loading.value = true
  try {
    providers.value = await listProviders()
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
      <h2 class="text-lg font-semibold text-gray-800">模型供应商</h2>
      <NSpace>
        <NButton :loading="probingAll" @click="handleProbeAll">批量健康检测</NButton>
        <NButton type="primary" @click="openCreate">添加供应商</NButton>
      </NSpace>
    </div>

    <NSpin :show="loading">
      <NCard>
        <NDataTable
          :columns="columns"
          :data="providers"
          :row-key="(r: ModelProviderResponse) => r.id"
          :bordered="false"
        />
      </NCard>
    </NSpin>

    <!-- Add / Edit Modal -->
    <NModal
      :show="showModal"
      :title="modalTitle"
      preset="card"
      style="width: 560px"
      :mask-closable="false"
      @update:show="(v: boolean) => { showModal = v; if (!v) resetForm() }"
    >
      <NForm label-placement="top">
        <NFormItem label="名称（唯一标识）" required>
          <NInput
            v-model:value="form.name"
            placeholder="如：anthropic、openai-custom"
            :disabled="!!editingId"
          />
        </NFormItem>
        <NFormItem label="显示名称" required>
          <NInput v-model:value="form.display_name" placeholder="如：Anthropic Claude" />
        </NFormItem>
        <NFormItem label="API 类型" required>
          <NSelect
            v-model:value="form.api_type"
            :options="apiTypeOptions"
            placeholder="选择 API 类型"
          />
        </NFormItem>
        <NFormItem label="Base URL" required>
          <NInput v-model:value="form.base_url" placeholder="如：https://api.anthropic.com" />
        </NFormItem>
        <NFormItem label="API Key">
          <NInput
            v-model:value="form.api_key"
            type="password"
            show-password-on="click"
            :placeholder="editingId ? '留空表示不修改' : '输入 API Key'"
          />
        </NFormItem>
        <NFormItem label="启用">
          <NSwitch v-model:value="form.enabled" />
        </NFormItem>

        <!-- Test result -->
        <NFormItem v-if="testResult" label="测试结果">
          <div style="display:flex; flex-direction:column; gap:4px; width:100%">
            <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap">
              <NTag :type="testResult.success ? 'success' : 'error'" size="medium">
                {{ testResult.success ? '连接成功' : '连接失败' }}
                <template v-if="testResult.latency_ms"> ({{ testResult.latency_ms }}ms)</template>
              </NTag>
              <span v-if="testResult.message" :style="{ color: testResult.success ? '#18a058' : '#d03050', fontSize: '13px' }">
                {{ testResult.message }}
              </span>
            </div>
            <!-- 失败时展示详细错误体 -->
            <div
              v-if="!testResult.success && testResult.error"
              style="background:#fff1f2; border:1px solid #ffd6d6; border-radius:4px; padding:6px 10px; font-size:12px; color:#d03050; word-break:break-all; white-space:pre-wrap; max-height:120px; overflow-y:auto"
            >{{ JSON.stringify(testResult.error, null, 2) }}</div>
            <!-- 成功时展示响应预览 -->
            <div
              v-if="testResult.success && testResult.response_preview"
              style="background:#f0fdf4; border:1px solid #bbf7d0; border-radius:4px; padding:6px 10px; font-size:12px; color:#166534;"
            >{{ testResult.response_preview }}</div>
          </div>
        </NFormItem>

        <NFormItem>
          <NSpace>
            <NButton
              :loading="testLoading"
              @click="handleTest"
              :disabled="!form.base_url || (!form.api_key && !editingId)"
            >
              测试连接
            </NButton>
            <NButton type="primary" :loading="formLoading" @click="handleSubmit">
              {{ editingId ? '保存' : '创建' }}
            </NButton>
          </NSpace>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>
