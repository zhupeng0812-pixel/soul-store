<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NCheckbox,
  NEmpty,
  NForm,
  NFormItem,
  NInput,
  NSelect,
  NSpin,
  NTable,
  NTag,
  useMessage,
} from 'naive-ui'

import {
  createLLMModelRoute,
  deleteLLMModelRoute,
  listLLMGatewayRequests,
  listLLMModelRoutes,
  listUserLLMClientKeys,
  updateLLMModelRoute,
  type LLMGatewayRequestResponse,
  type LLMModelRouteResponse,
} from '../../api/llmGateway'
import { getTokenUsageByClientKey, type TokenUsageByClientKey } from '../../api/monitoring'
import { listModels } from '../../api/models'
import { listUsers } from '../../api/users'
import type { ModelResponse, UserListResponse } from '../../types'
import { formatDate } from '../../utils/format'

const message = useMessage()

const loading = ref(false)
const saving = ref(false)
const routes = ref<LLMModelRouteResponse[]>([])
const requests = ref<LLMGatewayRequestResponse[]>([])
const keyUsage = ref<TokenUsageByClientKey[]>([])
const users = ref<UserListResponse[]>([])
const models = ref<ModelResponse[]>([])
const selectedUserId = ref<string | null>(null)
const selectedUserKeys = ref<Array<{ id: string; name: string; key_prefix: string; status: string; last_used_at: string | null }>>([])

const editingRouteId = ref<string | null>(null)
const formModelId = ref<string | null>(null)
const formPublishedName = ref('')
const formLitellmModel = ref('')
const formNotes = ref('')
const formEnabled = ref(true)

const userOptions = computed(() =>
  users.value.map((user) => ({
    label: `${user.display_name} (${user.username})`,
    value: user.id,
  })),
)
const modelOptions = computed(() =>
  models.value.map((model) => ({
    label: `${model.full_name} · ${model.display_name}`,
    value: model.id,
  })),
)

function formatNumber(value: number | null | undefined): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '0'
  return Intl.NumberFormat('zh-CN').format(Math.floor(num))
}

function resetForm() {
  editingRouteId.value = null
  formModelId.value = null
  formPublishedName.value = ''
  formLitellmModel.value = ''
  formNotes.value = ''
  formEnabled.value = true
}

async function loadData() {
  loading.value = true
  try {
    const [routeRows, requestRows, usageRows, userRows, modelRows] = await Promise.all([
      listLLMModelRoutes(),
      listLLMGatewayRequests({ limit: 30 }),
      getTokenUsageByClientKey(30),
      listUsers({ limit: 100 }),
      listModels({ enabled: true }),
    ])
    routes.value = routeRows
    requests.value = requestRows
    keyUsage.value = usageRows
    users.value = userRows.items
    models.value = modelRows
    const firstUser = userRows.items[0]
    if (!selectedUserId.value && firstUser) {
      selectedUserId.value = firstUser.id
    }
  } catch {
    message.error('LLM Gateway 治理台加载失败')
  } finally {
    loading.value = false
  }
}

async function loadSelectedUserKeys() {
  if (!selectedUserId.value) {
    selectedUserKeys.value = []
    return
  }
  try {
    selectedUserKeys.value = await listUserLLMClientKeys(selectedUserId.value)
  } catch {
    selectedUserKeys.value = []
    message.error('读取用户 Key 失败')
  }
}

watch(selectedUserId, () => {
  void loadSelectedUserKeys()
})

watch(formModelId, (value) => {
  const model = models.value.find((item) => item.id === value)
  if (!model) return
  if (!formPublishedName.value.trim()) formPublishedName.value = model.full_name
  if (!formLitellmModel.value.trim()) formLitellmModel.value = model.full_name
})

function startEdit(route: LLMModelRouteResponse) {
  editingRouteId.value = route.id
  formModelId.value = route.model_id
  formPublishedName.value = route.published_name
  formLitellmModel.value = route.litellm_model
  formNotes.value = route.notes || ''
  formEnabled.value = route.enabled
}

async function handleSave() {
  if (!formPublishedName.value.trim() || !formLitellmModel.value.trim()) {
    message.warning('请填写 published_name 和 litellm_model')
    return
  }
  saving.value = true
  const payload = {
    model_id: formModelId.value,
    published_name: formPublishedName.value.trim(),
    litellm_model: formLitellmModel.value.trim(),
    notes: formNotes.value.trim() || null,
    enabled: formEnabled.value,
  }
  try {
    if (editingRouteId.value) {
      await updateLLMModelRoute(editingRouteId.value, payload)
      message.success('路由已更新')
    } else {
      await createLLMModelRoute(payload)
      message.success('路由已创建')
    }
    resetForm()
    await loadData()
  } catch {
    message.error('保存路由失败')
  } finally {
    saving.value = false
  }
}

async function handleDelete(route: LLMModelRouteResponse) {
  if (!window.confirm(`确认删除路由 ${route.published_name}？`)) return
  try {
    await deleteLLMModelRoute(route.id)
    message.success('路由已删除')
    if (editingRouteId.value === route.id) resetForm()
    await loadData()
  } catch {
    message.error('删除失败')
  }
}

onMounted(() => {
  void loadData()
})
</script>

<template>
  <div class="space-y-6">
    <NSpin :show="loading">
      <div class="space-y-6">
        <div class="space-y-2">
          <div class="text-2xl font-semibold text-slate-900">LLM Gateway 治理台</div>
          <div class="text-sm text-slate-500">
            管理模型发布名、查看 key 用量分布，并检查网关数据面是否按预期归集。
          </div>
        </div>

        <NAlert type="info">
          当前正式口径只认 LLM Gateway 账本。旧 `sec-008` diagnostics / ingest / reconcile 已退出正式链路。
        </NAlert>

        <div class="grid gap-6 xl:grid-cols-[minmax(0,1fr),minmax(0,1fr)]">
          <NCard title="发布模型路由" size="large">
            <NForm label-placement="top">
              <div class="grid gap-4 md:grid-cols-2">
                <NFormItem label="绑定现有模型">
                  <NSelect
                    v-model:value="formModelId"
                    :options="modelOptions"
                    clearable
                    filterable
                    placeholder="可选，用于自动补齐"
                  />
                </NFormItem>
                <NFormItem label="published_name">
                  <NInput v-model:value="formPublishedName" placeholder="对外发布名，例如 anthropic/claude-sonnet-4-20250514" />
                </NFormItem>
              </div>
              <div class="grid gap-4 md:grid-cols-2">
                <NFormItem label="litellm_model">
                  <NInput v-model:value="formLitellmModel" placeholder="LiteLLM 实际模型标识" />
                </NFormItem>
                <NFormItem label="启用">
                  <div class="flex h-10 items-center">
                    <NCheckbox v-model:checked="formEnabled">该路由可对外提供</NCheckbox>
                  </div>
                </NFormItem>
              </div>
              <NFormItem label="备注">
                <NInput v-model:value="formNotes" type="textarea" placeholder="说明用途、迁移窗口或特定租户策略" />
              </NFormItem>
              <div class="flex gap-3">
                <NButton type="primary" :loading="saving" @click="handleSave">
                  {{ editingRouteId ? '更新路由' : '创建路由' }}
                </NButton>
                <NButton v-if="editingRouteId" @click="resetForm">取消编辑</NButton>
              </div>
            </NForm>
          </NCard>

          <NCard title="最近网关请求" size="large">
            <NTable v-if="requests.length" size="small" :single-line="false">
              <thead>
                <tr>
                  <th>时间</th>
                  <th>来源</th>
                  <th>模型</th>
                  <th>状态</th>
                  <th>Latency</th>
                  <th>Total</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in requests.slice(0, 12)" :key="row.id">
                  <td class="text-xs text-slate-500">{{ formatDate(row.created_at) }}</td>
                  <td><NTag size="small">{{ row.source_type }}</NTag></td>
                  <td class="text-sm text-slate-700">{{ row.model_published || row.model_requested || '—' }}</td>
                  <td><NTag size="small" :type="row.record_status === 'recorded' ? 'success' : 'warning'">{{ row.record_status }}</NTag></td>
                  <td class="text-sm text-slate-500">{{ row.latency_ms ?? 0 }} ms</td>
                  <td class="font-medium text-slate-900">{{ formatNumber(row.total_tokens) }}</td>
                </tr>
              </tbody>
            </NTable>
            <NEmpty v-else description="暂无网关请求" />
          </NCard>
        </div>

        <NCard title="已发布路由列表" size="large">
          <NTable v-if="routes.length" size="small" :single-line="false">
            <thead>
              <tr>
                <th>published_name</th>
                <th>litellm_model</th>
                <th>来源模型</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="route in routes" :key="route.id">
                <td class="font-mono text-xs text-slate-700">{{ route.published_name }}</td>
                <td class="font-mono text-xs text-slate-500">{{ route.litellm_model }}</td>
                <td class="text-sm text-slate-600">{{ route.model_name_snapshot || '—' }}</td>
                <td>
                  <NTag size="small" :type="route.enabled ? 'success' : 'default'">
                    {{ route.enabled ? 'enabled' : 'disabled' }}
                  </NTag>
                </td>
                <td>
                  <div class="flex gap-2">
                    <NButton size="small" @click="startEdit(route)">编辑</NButton>
                    <NButton size="small" secondary type="error" @click="handleDelete(route)">删除</NButton>
                  </div>
                </td>
              </tr>
            </tbody>
          </NTable>
          <NEmpty v-else description="还没有发布模型路由" />
        </NCard>

        <div class="grid gap-6 xl:grid-cols-[minmax(0,0.9fr),minmax(0,1.1fr)]">
          <NCard title="用户 Key 检视" size="large">
            <div class="space-y-4">
              <NSelect
                v-model:value="selectedUserId"
                :options="userOptions"
                filterable
                placeholder="选择用户查看其 LLM Keys"
              />
              <NTable v-if="selectedUserKeys.length" size="small" :single-line="false">
                <thead>
                  <tr>
                    <th>名称</th>
                    <th>前缀</th>
                    <th>状态</th>
                    <th>最近使用</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="key in selectedUserKeys" :key="key.id">
                    <td>{{ key.name }}</td>
                    <td class="font-mono text-xs text-slate-500">{{ key.key_prefix }}</td>
                    <td><NTag size="small">{{ key.status }}</NTag></td>
                    <td class="text-sm text-slate-500">{{ key.last_used_at ? formatDate(key.last_used_at) : '未使用' }}</td>
                  </tr>
                </tbody>
              </NTable>
              <NEmpty v-else description="该用户还没有可见 LLM Key" />
            </div>
          </NCard>

          <NCard title="Client Key 用量排行" size="large">
            <NTable v-if="keyUsage.length" size="small" :single-line="false">
              <thead>
                <tr>
                  <th>Client Key</th>
                  <th>调用次数</th>
                  <th>Prompt</th>
                  <th>Completion</th>
                  <th>Total</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in keyUsage" :key="row.client_key_id">
                  <td class="font-mono text-xs text-slate-600">{{ row.client_key_id.slice(0, 8) }}…</td>
                  <td>{{ row.call_count }}</td>
                  <td>{{ formatNumber(row.prompt_tokens) }}</td>
                  <td>{{ formatNumber(row.completion_tokens) }}</td>
                  <td class="font-medium text-slate-900">{{ formatNumber(row.total_tokens) }}</td>
                </tr>
              </tbody>
            </NTable>
            <NEmpty v-else description="暂无 client key 用量数据" />
          </NCard>
        </div>
      </div>
    </NSpin>
  </div>
</template>
