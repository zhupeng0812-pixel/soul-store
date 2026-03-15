<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NCode,
  NEmpty,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NSpin,
  NTable,
  NTag,
  useMessage,
} from 'naive-ui'

import {
  createLLMClientKey,
  getLLMGatewayAccessInfo,
  listLLMGatewayRequests,
  listMyLLMClientKeys,
  revokeLLMClientKey,
  rotateLLMClientKey,
  type LLMClientKeyResponse,
  type LLMGatewayAccessInfoResponse,
  type LLMGatewayRequestResponse,
} from '../../api/llmGateway'
import { formatDate } from '../../utils/format'

const message = useMessage()

const loading = ref(false)
const creating = ref(false)
const keys = ref<LLMClientKeyResponse[]>([])
const accessInfo = ref<LLMGatewayAccessInfoResponse | null>(null)
const recentRequests = ref<LLMGatewayRequestResponse[]>([])

const createModalVisible = ref(false)
const secretModalVisible = ref(false)
const latestSecret = ref('')
const latestSecretLabel = ref('')
const newKeyName = ref('')

const defaultKey = computed(() => keys.value.find((item) => item.is_default) ?? null)
const latestRequest = computed(() => recentRequests.value[0] ?? null)
const curlSnippet = computed(() => {
  const baseUrl = accessInfo.value?.base_url || 'https://your-core.example/api/v1/llm-gateway/v1'
  return [
    `curl ${baseUrl}/chat/completions \\`,
    '  -H "Authorization: Bearer <SOULSTORE_LLM_KEY>" \\',
    '  -H "Content-Type: application/json" \\',
    '  -d \'{',
    '    "model": "anthropic/claude-sonnet-4-20250514",',
    '    "messages": [{"role": "user", "content": "hello"}]',
    "  }'",
  ].join('\n')
})

const pythonSnippet = computed(() => {
  const baseUrl = accessInfo.value?.base_url || 'https://your-core.example/api/v1/llm-gateway/v1'
  return [
    'from openai import OpenAI',
    '',
    `client = OpenAI(api_key="<SOULSTORE_LLM_KEY>", base_url="${baseUrl}")`,
    'resp = client.chat.completions.create(',
    '    model="anthropic/claude-sonnet-4-20250514",',
    '    messages=[{"role": "user", "content": "hello"}],',
    ')',
    'print(resp.choices[0].message.content)',
  ].join('\n')
})

function formatNumber(value: number | null | undefined): string {
  const num = Number(value ?? 0)
  if (!Number.isFinite(num)) return '0'
  return Intl.NumberFormat('zh-CN').format(Math.floor(num))
}

async function copyText(value: string, label: string) {
  try {
    await navigator.clipboard.writeText(value)
    message.success(`${label} 已复制`)
  } catch {
    message.error(`复制 ${label} 失败`)
  }
}

async function loadData() {
  loading.value = true
  try {
    const [keyRows, info, requests] = await Promise.all([
      listMyLLMClientKeys(),
      getLLMGatewayAccessInfo(),
      listLLMGatewayRequests({ limit: 20 }),
    ])
    keys.value = keyRows
    accessInfo.value = info
    recentRequests.value = requests
  } catch {
    message.error('LLM 接入数据加载失败')
  } finally {
    loading.value = false
  }
}

function openCreateModal() {
  newKeyName.value = ''
  createModalVisible.value = true
}

async function handleCreateKey() {
  if (!newKeyName.value.trim()) {
    message.warning('请输入 Key 名称')
    return
  }
  creating.value = true
  try {
    const created = await createLLMClientKey({ name: newKeyName.value.trim() })
    latestSecret.value = created.key
    latestSecretLabel.value = created.name
    secretModalVisible.value = true
    createModalVisible.value = false
    await loadData()
  } catch {
    message.error('创建 LLM Key 失败')
  } finally {
    creating.value = false
  }
}

async function handleRotate(key: LLMClientKeyResponse) {
  try {
    const rotated = await rotateLLMClientKey(key.id)
    latestSecret.value = rotated.key
    latestSecretLabel.value = `${key.name}（已轮换）`
    secretModalVisible.value = true
    await loadData()
  } catch {
    message.error('轮换失败')
  }
}

async function handleRevoke(key: LLMClientKeyResponse) {
  if (!window.confirm(`确认吊销 ${key.name}？`)) return
  try {
    await revokeLLMClientKey(key.id)
    message.success('Key 已吊销')
    await loadData()
  } catch {
    message.error('吊销失败')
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
        <div class="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
          <div class="space-y-2">
            <div class="text-2xl font-semibold text-slate-900">LLM 接入中心</div>
            <div class="text-sm text-slate-500">
              所有外部应用、SDK、托管实例统一通过 SoulStore Gateway 调用模型。
            </div>
          </div>
          <div class="flex flex-wrap gap-3">
            <NButton secondary @click="copyText(accessInfo?.base_url || '', 'Gateway URL')">复制 Gateway URL</NButton>
            <NButton type="primary" @click="openCreateModal">创建额外 Key</NButton>
          </div>
        </div>

        <div class="grid gap-6 xl:grid-cols-[minmax(0,1.15fr),minmax(0,0.85fr)]">
          <NCard title="接入概览" size="large">
            <div class="space-y-4">
              <NAlert type="info">
                默认 Key：{{ defaultKey?.key_prefix || accessInfo?.default_key_prefix || '—' }}，
                最新调用：{{ latestRequest ? formatDate(latestRequest.created_at) : '暂无' }}
              </NAlert>

              <div class="grid gap-3 md:grid-cols-2">
                <div class="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <div class="text-xs uppercase tracking-[0.18em] text-slate-400">Gateway URL</div>
                  <div class="mt-2 break-all font-mono text-sm text-slate-900">
                    {{ accessInfo?.base_url || '—' }}
                  </div>
                </div>
                <div class="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <div class="text-xs uppercase tracking-[0.18em] text-slate-400">支持端点</div>
                  <div class="mt-2 flex flex-wrap gap-2">
                    <NTag
                      v-for="endpoint in accessInfo?.supported_endpoints || []"
                      :key="endpoint"
                      size="small"
                    >
                      {{ endpoint }}
                    </NTag>
                  </div>
                </div>
              </div>

              <div class="grid gap-3 md:grid-cols-4">
                <div class="rounded-2xl border border-slate-200 p-4">
                  <div class="text-xs text-slate-400">当前预算</div>
                  <div class="mt-2 text-xl font-semibold text-slate-900">
                    {{ accessInfo?.quota_summary.is_unlimited ? '不限额' : formatNumber(accessInfo?.quota_summary.monthly_budget_tokens) }}
                  </div>
                </div>
                <div class="rounded-2xl border border-slate-200 p-4">
                  <div class="text-xs text-slate-400">已用</div>
                  <div class="mt-2 text-xl font-semibold text-slate-900">
                    {{ formatNumber(accessInfo?.quota_summary.used_tokens) }}
                  </div>
                </div>
                <div class="rounded-2xl border border-slate-200 p-4">
                  <div class="text-xs text-slate-400">剩余</div>
                  <div class="mt-2 text-xl font-semibold text-slate-900">
                    {{ accessInfo?.quota_summary.is_unlimited ? '—' : formatNumber(accessInfo?.quota_summary.remaining_tokens) }}
                  </div>
                </div>
                <div class="rounded-2xl border border-slate-200 p-4">
                  <div class="text-xs text-slate-400">最近来源</div>
                  <div class="mt-2 text-xl font-semibold text-slate-900">
                    {{ latestRequest?.source_type || '—' }}
                  </div>
                </div>
              </div>
            </div>
          </NCard>

          <NCard title="推荐模型" size="large">
            <div v-if="accessInfo?.models.length" class="space-y-3">
              <div
                v-for="model in accessInfo.models.slice(0, 8)"
                :key="model.published_name"
                class="rounded-2xl border border-slate-200 bg-white p-4"
              >
                <div class="flex items-start justify-between gap-3">
                  <div>
                    <div class="font-medium text-slate-900">{{ model.published_name }}</div>
                    <div class="mt-1 text-sm text-slate-500">
                      {{ model.display_name || model.litellm_model }}
                    </div>
                  </div>
                  <NTag size="small" :type="model.source === 'route' ? 'info' : 'default'">
                    {{ model.provider_name || 'provider' }}
                  </NTag>
                </div>
              </div>
            </div>
            <NEmpty v-else description="暂无可用模型" />
          </NCard>
        </div>

        <NCard title="我的 LLM Keys" size="large">
          <template #header-extra>
            <NButton text @click="loadData">刷新</NButton>
          </template>
          <NTable v-if="keys.length" size="small" :single-line="false">
            <thead>
              <tr>
                <th>名称</th>
                <th>前缀</th>
                <th>类型</th>
                <th>状态</th>
                <th>最近使用</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="key in keys" :key="key.id">
                <td>
                  <div class="font-medium text-slate-900">{{ key.name }}</div>
                  <div class="text-xs text-slate-400">{{ key.notes || key.source_type }}</div>
                </td>
                <td class="font-mono text-xs text-slate-600">{{ key.key_prefix }}</td>
                <td>
                  <NTag size="small" :type="key.is_default ? 'success' : 'default'">
                    {{ key.is_default ? '默认' : '额外' }}
                  </NTag>
                </td>
                <td><NTag size="small">{{ key.status }}</NTag></td>
                <td class="text-sm text-slate-500">{{ key.last_used_at ? formatDate(key.last_used_at) : '未使用' }}</td>
                <td>
                  <div class="flex flex-wrap gap-2">
                    <NButton size="small" @click="handleRotate(key)">轮换</NButton>
                    <NButton
                      v-if="!key.is_default"
                      size="small"
                      secondary
                      type="error"
                      @click="handleRevoke(key)"
                    >
                      吊销
                    </NButton>
                  </div>
                </td>
              </tr>
            </tbody>
          </NTable>
          <NEmpty v-else description="还没有可用 Key" />
        </NCard>

        <div class="grid gap-6 xl:grid-cols-2">
          <NCard title="SDK 接入说明" size="large">
            <div class="space-y-4">
              <div>
                <div class="mb-2 text-sm font-medium text-slate-700">curl</div>
                <NCode :code="curlSnippet" language="bash" word-wrap />
              </div>
              <div>
                <div class="mb-2 text-sm font-medium text-slate-700">Python</div>
                <NCode :code="pythonSnippet" language="python" word-wrap />
              </div>
            </div>
          </NCard>

          <NCard title="最近调用" size="large">
            <NTable v-if="recentRequests.length" size="small" :single-line="false">
              <thead>
                <tr>
                  <th>时间</th>
                  <th>来源</th>
                  <th>模型</th>
                  <th>状态</th>
                  <th>Total</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in recentRequests" :key="row.id">
                  <td class="text-xs text-slate-500">{{ formatDate(row.created_at) }}</td>
                  <td><NTag size="small">{{ row.source_type }}</NTag></td>
                  <td class="text-sm text-slate-700">{{ row.model_published || row.model_requested || '—' }}</td>
                  <td><NTag size="small" :type="row.record_status === 'recorded' ? 'success' : 'warning'">{{ row.record_status }}</NTag></td>
                  <td class="font-medium text-slate-900">{{ formatNumber(row.total_tokens) }}</td>
                </tr>
              </tbody>
            </NTable>
            <NEmpty v-else description="还没有网关调用记录" />
          </NCard>
        </div>
      </div>
    </NSpin>

    <NModal
      :show="createModalVisible"
      preset="card"
      title="创建额外 LLM Key"
      style="width: 440px"
      @update:show="createModalVisible = $event"
    >
      <NForm label-placement="top">
        <NFormItem label="Key 名称">
          <NInput v-model:value="newKeyName" placeholder="例如：我的本地脚本 / CI Job" />
        </NFormItem>
        <div class="flex justify-end gap-3">
          <NButton @click="createModalVisible = false">取消</NButton>
          <NButton type="primary" :loading="creating" @click="handleCreateKey">创建</NButton>
        </div>
      </NForm>
    </NModal>

    <NModal
      :show="secretModalVisible"
      preset="card"
      title="请立即保存新 Key"
      style="width: 640px"
      @update:show="secretModalVisible = $event"
    >
      <div class="space-y-4">
        <NAlert type="warning">
          {{ latestSecretLabel || '新 Key' }} 的完整 secret 只展示这一次。
        </NAlert>
        <NCode :code="latestSecret" language="text" word-wrap />
        <div class="flex justify-end gap-3">
          <NButton @click="copyText(latestSecret, 'LLM Key')">复制 Key</NButton>
          <NButton type="primary" @click="secretModalVisible = false">我已保存</NButton>
        </div>
      </div>
    </NModal>
  </div>
</template>
