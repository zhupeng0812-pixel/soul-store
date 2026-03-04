<template>
  <div class="p-4 md:p-6 space-y-6">
    <!-- 头部 -->
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div>
        <h1 class="text-xl font-semibold">Token 用量统计</h1>
        <p class="text-sm text-gray-500 mt-0.5">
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
            <th>模型</th>
            <th>Prompt</th>
            <th>Completion</th>
            <th>Total</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in records" :key="r.id">
            <td class="text-xs text-gray-500 whitespace-nowrap">{{ formatDate(r.created_at) }}</td>
            <td><NTag size="small">{{ r.model ?? '—' }}</NTag></td>
            <td>{{ formatNumber(r.prompt_tokens) }}</td>
            <td>{{ formatNumber(r.completion_tokens) }}</td>
            <td class="font-medium">{{ formatNumber(r.total_tokens) }}</td>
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
  getTokenUsageByUser,
  getTokenUsageSummary,
  type TokenUsageByInstance,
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
const loadingRecords = ref(false)
const loadingByInstance = ref(false)
const loadingByUser = ref(false)

const sortedDailyUsage = computed(() =>
  [...(summary.value?.daily_usage ?? [])].sort((a, b) => a.date.localeCompare(b.date))
)
const maxDailyTokens = computed(() =>
  Math.max(...(sortedDailyUsage.value.map(d => d.total_tokens)), 1)
)
const modelBreakdownSorted = computed((): [string, number][] =>
  (Object.entries(summary.value?.model_breakdown ?? {}) as [string, number][]).sort((a, b) => b[1] - a[1])
)

async function loadData() {
  summary.value = null
  summary.value = await getTokenUsageSummary(days.value)

  loadingRecords.value = true
  loadingByInstance.value = true
  loadingByUser.value = true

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

onMounted(loadData)
</script>
