<template>
  <div class="p-4 md:p-6 space-y-6">
    <!-- 头部 -->
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div>
        <p class="text-sm text-gray-500">
          最近 {{ days }} 天的 AI 调用统计
          <span v-if="summary" class="ml-2 text-gray-400">
            {{ formatDate(summary.period_start) }} — {{ formatDate(summary.period_end) }}
          </span>
        </p>
      </div>
      <NSelect
        v-model:value="days"
        :options="dayOptions"
        size="small"
        style="width: 120px"
        @update:value="loadData"
      />
    </div>

    <!-- 汇总卡片 -->
    <div class="grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-4">
      <NCard size="small" class="text-center">
        <div class="text-2xl font-bold text-primary">
          {{ formatNumber(summary?.total_tokens ?? 0) }}
        </div>
        <div class="text-xs text-gray-500 mt-1">总 Token 消耗</div>
      </NCard>
      <NCard size="small" class="text-center">
        <div class="text-2xl font-bold">{{ summary?.call_count ?? 0 }}</div>
        <div class="text-xs text-gray-500 mt-1">调用次数</div>
      </NCard>
      <NCard size="small" class="text-center">
        <div class="text-2xl font-bold text-blue-500">
          {{ formatNumber(summary?.total_prompt_tokens ?? 0) }}
        </div>
        <div class="text-xs text-gray-500 mt-1">Prompt Tokens</div>
      </NCard>
      <NCard size="small" class="text-center">
        <div class="text-2xl font-bold text-green-500">
          {{ formatNumber(summary?.total_completion_tokens ?? 0) }}
        </div>
        <div class="text-xs text-gray-500 mt-1">Completion Tokens</div>
      </NCard>
    </div>

    <!-- 每日趋势 + 模型分布 -->
    <div class="grid grid-cols-1 gap-4 md:grid-cols-2">
      <!-- 每日趋势 -->
      <NCard title="每日消耗趋势" size="small">
        <div v-if="!summary || summary.daily_usage.length === 0" class="text-center text-gray-400 py-8">
          暂无数据
        </div>
        <div v-else class="space-y-2">
          <div
            v-for="item in sortedDailyUsage"
            :key="item.date"
            class="flex items-center gap-2"
          >
            <span class="text-xs text-gray-500 w-20 shrink-0">{{ item.date }}</span>
            <NProgress
              type="line"
              :percentage="Math.round((item.total_tokens / maxDailyTokens) * 100)"
              :show-indicator="false"
              class="flex-1"
            />
            <span class="text-xs text-gray-600 w-16 text-right shrink-0">
              {{ formatNumber(item.total_tokens) }}
            </span>
          </div>
        </div>
      </NCard>

      <!-- 模型分布 -->
      <NCard title="模型分布" size="small">
        <div v-if="!summary || Object.keys(summary.model_breakdown).length === 0" class="text-center text-gray-400 py-8">
          暂无数据
        </div>
        <div v-else class="space-y-2">
          <div
            v-for="[model, tokens] in modelBreakdownSorted"
            :key="model"
            class="flex items-center gap-2"
          >
            <NTag size="small" class="shrink-0">{{ model }}</NTag>
            <NProgress
              type="line"
              :percentage="Math.round((tokens / (summary?.total_tokens || 1)) * 100)"
              :show-indicator="false"
              class="flex-1"
            />
            <span class="text-xs text-gray-600 w-16 text-right shrink-0">
              {{ formatNumber(tokens) }}
            </span>
          </div>
        </div>
      </NCard>
    </div>

    <!-- Provider / Source / Status -->
    <div class="grid grid-cols-1 gap-4 md:grid-cols-3">
      <NCard title="Provider 排行" size="small">
        <div v-if="loadingByProvider" class="py-6 text-center">
          <NSpin :size="20" />
        </div>
        <div v-else-if="byProvider.length === 0" class="text-center text-gray-400 py-8">
          暂无数据
        </div>
        <div v-else class="space-y-2">
          <div
            v-for="item in byProvider"
            :key="item.provider"
            class="flex items-center gap-2"
          >
            <NTag size="small" class="shrink-0">{{ item.provider }}</NTag>
            <NProgress
              type="line"
              :percentage="Math.round((item.total_tokens / (summary?.total_tokens || 1)) * 100)"
              :show-indicator="false"
              class="flex-1"
            />
            <span class="text-xs text-gray-600 w-16 text-right shrink-0">
              {{ formatNumber(item.total_tokens) }}
            </span>
          </div>
        </div>
      </NCard>

      <NCard title="来源分桶" size="small">
        <div v-if="!summary || Object.keys(summary.source_breakdown).length === 0" class="text-center text-gray-400 py-8">
          暂无数据
        </div>
        <div v-else class="space-y-2">
          <div
            v-for="[source, tokens] in sourceBreakdownSorted"
            :key="source"
            class="flex items-center justify-between gap-2"
          >
            <NTag size="small">{{ source }}</NTag>
            <span class="text-xs text-gray-600">{{ formatNumber(tokens) }}</span>
          </div>
        </div>
      </NCard>

      <NCard title="状态分桶" size="small">
        <div v-if="!summary || Object.keys(summary.status_breakdown).length === 0" class="text-center text-gray-400 py-8">
          暂无数据
        </div>
        <div v-else class="space-y-2">
          <div
            v-for="[status, tokens] in statusBreakdownSorted"
            :key="status"
            class="flex items-center justify-between gap-2"
          >
            <NTag size="small" :type="statusTagType(status)">{{ status }}</NTag>
            <span class="text-xs text-gray-600">{{ formatNumber(tokens) }}</span>
          </div>
        </div>
      </NCard>
    </div>

    <!-- 实例消耗排行 -->
    <NCard title="实例消耗排行" size="small">
      <NSpin v-if="loadingByInstance" :size="20" />
      <div v-else-if="byInstance.length === 0" class="text-center text-gray-400 py-6">
        暂无实例数据
      </div>
      <NTable v-else size="small" :single-line="false">
        <thead>
          <tr>
            <th>实例 ID</th>
            <th>调用次数</th>
            <th>Token 消耗</th>
            <th>占比</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in byInstance" :key="item.instance_id">
            <td class="font-mono text-xs text-gray-600">{{ item.instance_id.substring(0, 8) }}…</td>
            <td>{{ item.call_count }}</td>
            <td>{{ formatNumber(item.total_tokens) }}</td>
            <td>
              <NProgress
                type="line"
                :percentage="Math.round((item.total_tokens / (summary?.total_tokens || 1)) * 100)"
                :show-indicator="false"
                style="width: 80px"
              />
            </td>
          </tr>
        </tbody>
      </NTable>
    </NCard>

    <!-- 用户消耗排行（仅管理员可见） -->
    <NCard v-if="byUser.length > 0 || loadingByUser" title="用户消耗排行（管理员视图）" size="small">
      <NSpin v-if="loadingByUser" :size="20" />
      <NTable v-else size="small" :single-line="false">
        <thead>
          <tr>
            <th>用户 ID</th>
            <th>调用次数</th>
            <th>Prompt</th>
            <th>Completion</th>
            <th>Total</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in byUser" :key="item.user_id ?? 'null'">
            <td class="font-mono text-xs text-gray-600">
              {{ item.user_id ? item.user_id.substring(0, 8) + '…' : '（未知用户）' }}
            </td>
            <td>{{ item.call_count }}</td>
            <td>{{ formatNumber(item.prompt_tokens) }}</td>
            <td>{{ formatNumber(item.completion_tokens) }}</td>
            <td class="font-medium">{{ formatNumber(item.total_tokens) }}</td>
          </tr>
        </tbody>
      </NTable>
    </NCard>

    <NCard v-if="reconciliation.length > 0 || loadingReconciliation" title="OpenClaw 对账偏差" size="small">
      <NSpin v-if="loadingReconciliation" :size="20" />
      <NTable v-else size="small" :single-line="false">
        <thead>
          <tr>
            <th>实例</th>
            <th>会话</th>
            <th>Provider / Model</th>
            <th>Gateway</th>
            <th>Ledger</th>
            <th>Diff</th>
            <th>状态</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in reconciliation" :key="`${item.instance_id}:${item.session_key}`">
            <td class="font-mono text-xs text-gray-600">{{ item.instance_id.slice(0, 8) }}…</td>
            <td class="font-mono text-xs text-gray-600">{{ item.session_key.slice(0, 12) }}</td>
            <td class="text-xs text-gray-600">{{ item.provider || '—' }} / {{ item.model || '—' }}</td>
            <td>{{ formatNumber(item.snapshot_total_tokens) }}</td>
            <td>{{ formatNumber(item.ledger_total_tokens) }}</td>
            <td :class="item.diff_tokens > 0 ? 'text-amber-600' : 'text-red-600'">{{ formatNumber(item.diff_tokens) }}</td>
            <td><NTag size="small" :type="statusTagType(item.status)">{{ item.status }}</NTag></td>
          </tr>
        </tbody>
      </NTable>
    </NCard>

    <!-- 最近明细 -->
    <NCard title="最近调用明细" size="small">
      <NSpin v-if="loadingRecords" :size="20" />
      <div v-else-if="records.length === 0" class="text-center text-gray-400 py-6">
        暂无记录
      </div>
      <NTable v-else size="small" :single-line="false">
        <thead>
          <tr>
            <th>时间</th>
            <th>来源</th>
            <th>Provider</th>
            <th>模型</th>
            <th>状态</th>
            <th>Prompt</th>
            <th>Completion</th>
            <th>Total</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in records" :key="r.id">
            <td class="text-xs text-gray-500 whitespace-nowrap">{{ formatDate(r.created_at) }}</td>
            <td><NTag size="small">{{ r.source_type || '—' }}</NTag></td>
            <td><NTag size="small" type="info">{{ r.provider || 'unknown' }}</NTag></td>
            <td><NTag size="small">{{ r.model ?? '—' }}</NTag></td>
            <td><NTag size="small" :type="statusTagType(r.record_status)">{{ r.record_status }}</NTag></td>
            <td>{{ formatNumber(r.prompt_tokens) }}</td>
            <td>{{ formatNumber(r.completion_tokens) }}</td>
            <td class="font-medium">{{ formatNumber(r.charged_tokens ?? r.total_tokens) }}</td>
          </tr>
        </tbody>
      </NTable>
    </NCard>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { NCard, NProgress, NSelect, NSpin, NTable, NTag } from 'naive-ui'
import {
  getMyTokenUsage,
  getTokenUsageByInstance,
  getTokenUsageByProvider,
  getTokenUsageByUser,
  getTokenUsageSummary,
  reconcileTokenUsage,
  type ReconciliationResult,
  type TokenUsageByInstance,
  type TokenUsageByProvider,
  type TokenUsageByUser,
  type TokenUsageRecord,
  type TokenUsageSummary,
} from '../../api/monitoring'

const days = ref(7)
const dayOptions = [
  { label: '最近 7 天', value: 7 },
  { label: '最近 14 天', value: 14 },
  { label: '最近 30 天', value: 30 },
  { label: '最近 90 天', value: 90 },
]

const summary = ref<TokenUsageSummary | null>(null)
const records = ref<TokenUsageRecord[]>([])
const byInstance = ref<TokenUsageByInstance[]>([])
const byUser = ref<TokenUsageByUser[]>([])
const byProvider = ref<TokenUsageByProvider[]>([])
const reconciliation = ref<ReconciliationResult[]>([])
const loadingRecords = ref(false)
const loadingByInstance = ref(false)
const loadingByUser = ref(false)
const loadingByProvider = ref(false)
const loadingReconciliation = ref(false)

const sortedDailyUsage = computed(() =>
  [...(summary.value?.daily_usage ?? [])].sort((a, b) => a.date.localeCompare(b.date))
)
const maxDailyTokens = computed(() =>
  Math.max(...(sortedDailyUsage.value.map(d => d.total_tokens)), 1)
)
const modelBreakdownSorted = computed((): [string, number][] =>
  (Object.entries(summary.value?.model_breakdown ?? {}) as [string, number][]).sort((a, b) => b[1] - a[1])
)
const sourceBreakdownSorted = computed((): [string, number][] =>
  (Object.entries(summary.value?.source_breakdown ?? {}) as [string, number][]).sort((a, b) => b[1] - a[1])
)
const statusBreakdownSorted = computed((): [string, number][] =>
  (Object.entries(summary.value?.status_breakdown ?? {}) as [string, number][]).sort((a, b) => b[1] - a[1])
)

async function loadData() {
  summary.value = null
  summary.value = await getTokenUsageSummary(days.value)

  loadingRecords.value = true
  loadingByInstance.value = true
  loadingByUser.value = true
  loadingByProvider.value = true
  loadingReconciliation.value = true

  getMyTokenUsage(50, 0)
    .then(r => { records.value = r })
    .catch(() => {})
    .finally(() => { loadingRecords.value = false })

  getTokenUsageByInstance(days.value)
    .then(r => { byInstance.value = r })
    .catch(() => {})
    .finally(() => { loadingByInstance.value = false })

  getTokenUsageByUser(days.value)
    .then(r => { byUser.value = r })
    .catch(() => { byUser.value = [] })
    .finally(() => { loadingByUser.value = false })

  getTokenUsageByProvider(days.value)
    .then(r => { byProvider.value = r })
    .catch(() => { byProvider.value = [] })
    .finally(() => { loadingByProvider.value = false })

  reconcileTokenUsage({ limit: 20, only_mismatched: true })
    .then(r => { reconciliation.value = r })
    .catch(() => { reconciliation.value = [] })
    .finally(() => { loadingReconciliation.value = false })
}

const formatNumber = (n: number): string => {
  const val = Number(n)
  if (!Number.isFinite(val) || val < 0) return '0'
  if (val >= 1_000_000) return `${(val / 1_000_000).toFixed(1)}M`
  if (val >= 1_000) return `${(val / 1_000).toFixed(1)}K`
  return String(Math.floor(val))
}

const formatDate = (s: string | null | undefined): string => {
  if (!s) return '—'
  const d = new Date(s)
  if (Number.isNaN(d.getTime())) return '—'
  const mm = (d.getMonth() + 1).toString().padStart(2, '0')
  const dd = d.getDate().toString().padStart(2, '0')
  const hh = d.getHours().toString().padStart(2, '0')
  const mi = d.getMinutes().toString().padStart(2, '0')
  return `${mm}/${dd} ${hh}:${mi}`
}

const statusTagType = (status: string) => {
  if (status === 'recorded' || status === 'balanced') return 'success'
  if (status === 'replaced' || status === 'under_recorded') return 'warning'
  if (status === 'released' || status === 'expired' || status === 'over_recorded') return 'error'
  return 'default'
}

onMounted(loadData)
</script>
