<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NCheckbox,
  NEmpty,
  NInput,
  NSelect,
  NSpin,
  NTable,
  NTag,
  useMessage,
} from 'naive-ui'

import {
  createLLMModelRoute,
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
const requests = ref<LLMGatewayRequestResponse[]>([])
const keyUsage = ref<TokenUsageByClientKey[]>([])
const users = ref<UserListResponse[]>([])
const selectedUserId = ref<string | null>(null)
const selectedUserKeys = ref<Array<{ id: string; name: string; key_prefix: string; status: string; last_used_at: string | null }>>([])
type RouteDraft = {
  routeId: string | null
  modelId: string
  modelName: string
  modelFullName: string
  providerLabel: string
  publishedName: string
  enabled: boolean
  originalPublishedName: string
  originalEnabled: boolean
  updatedAt: string | null
  saving: boolean
}

const routeDrafts = ref<RouteDraft[]>([])

const userOptions = computed(() =>
  users.value.map((user) => ({
    label: `${user.display_name} (${user.username})`,
    value: user.id,
  })),
)
const publishedRouteCount = computed(() => routeDrafts.value.filter((item) => item.routeId).length)
const enabledRouteCount = computed(() => routeDrafts.value.filter((item) => item.routeId && item.enabled).length)

function formatNumber(value: number | null | undefined): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '0'
  return Intl.NumberFormat('zh-CN').format(Math.floor(num))
}

function buildRouteDrafts(modelRows: ModelResponse[], routeRows: LLMModelRouteResponse[]): RouteDraft[] {
  const routeByModelId = new Map(routeRows.map((route) => [route.model_id, route]))
  return [...modelRows]
    .sort((left, right) => left.full_name.localeCompare(right.full_name))
    .map((model) => {
      const route = routeByModelId.get(model.id)
      const publishedName = route?.published_name ?? ''
      const enabled = route?.enabled ?? false
      return {
        routeId: route?.id ?? null,
        modelId: model.id,
        modelName: model.display_name || model.model_id,
        modelFullName: model.full_name,
        providerLabel: model.provider?.display_name || model.provider?.name || '—',
        publishedName,
        enabled,
        originalPublishedName: publishedName,
        originalEnabled: enabled,
        updatedAt: route?.updated_at ?? null,
        saving: false,
      }
    })
}

function isDraftDirty(draft: RouteDraft): boolean {
  return draft.publishedName.trim() !== draft.originalPublishedName.trim() || draft.enabled !== draft.originalEnabled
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
    requests.value = requestRows
    keyUsage.value = usageRows
    users.value = userRows.items
    routeDrafts.value = buildRouteDrafts(modelRows, routeRows)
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

async function handleSaveDraft(draft: RouteDraft) {
  const publishedName = draft.publishedName.trim()
  if (!publishedName) {
    message.warning('请填写 published_name；如暂不对外发布，可保留为空不保存')
    return
  }
  draft.saving = true
  const payload = {
    model_id: draft.modelId,
    published_name: publishedName,
    litellm_model: draft.modelFullName,
    notes: null,
    enabled: draft.enabled,
  }
  try {
    if (draft.routeId) {
      await updateLLMModelRoute(draft.routeId, payload)
      message.success(`已更新 ${draft.modelFullName}`)
    } else {
      await createLLMModelRoute(payload)
      message.success(`已发布 ${draft.modelFullName}`)
    }
    await loadData()
  } catch (error: any) {
    const detail = error?.response?.data?.detail
    message.error(detail ? `保存路由失败：${detail}` : '保存路由失败')
  } finally {
    draft.saving = false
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

        <NCard title="模型发布配置" size="large">
          <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div class="text-sm text-slate-500">
              基于当前已配置模型直接设置对外 `published_name`。`LiteLLM model` 自动跟随现有模型全名，不再单独配置。
            </div>
            <div class="flex gap-2">
              <NTag size="small">已发布 {{ publishedRouteCount }}</NTag>
              <NTag size="small" type="success">对外启用 {{ enabledRouteCount }}</NTag>
            </div>
          </div>
          <NTable v-if="routeDrafts.length" size="small" :single-line="false">
            <thead>
              <tr>
                <th>Provider</th>
                <th>当前模型</th>
                <th>published_name</th>
                <th>对外启用</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="draft in routeDrafts" :key="draft.modelId">
                <td class="text-sm text-slate-600">{{ draft.providerLabel }}</td>
                <td>
                  <div class="space-y-1">
                    <div class="text-sm font-medium text-slate-900">{{ draft.modelName }}</div>
                    <div class="font-mono text-xs text-slate-500">{{ draft.modelFullName }}</div>
                  </div>
                </td>
                <td class="min-w-[280px]">
                  <NInput
                    v-model:value="draft.publishedName"
                    size="small"
                    :placeholder="draft.modelFullName"
                  />
                </td>
                <td class="w-[120px]">
                  <div class="flex items-center">
                    <NCheckbox v-model:checked="draft.enabled" />
                  </div>
                </td>
                <td>
                  <div class="space-y-1">
                    <NTag
                      size="small"
                      :type="draft.routeId ? (draft.enabled ? 'success' : 'default') : 'warning'"
                    >
                      {{ draft.routeId ? (draft.enabled ? 'enabled' : 'disabled') : 'unpublished' }}
                    </NTag>
                    <div v-if="draft.updatedAt" class="text-xs text-slate-400">
                      {{ formatDate(draft.updatedAt) }}
                    </div>
                  </div>
                </td>
                <td>
                  <NButton
                    size="small"
                    type="primary"
                    ghost
                    :loading="draft.saving"
                    :disabled="!isDraftDirty(draft) && !!draft.routeId"
                    @click="handleSaveDraft(draft)"
                  >
                    {{ draft.routeId ? '保存' : '发布' }}
                  </NButton>
                </td>
              </tr>
            </tbody>
          </NTable>
          <NEmpty v-else description="暂无可配置模型" />
        </NCard>

        <div class="grid gap-6 xl:grid-cols-[minmax(0,1fr),minmax(0,1fr)]">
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
