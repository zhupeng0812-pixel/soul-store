<template>
  <div class="p-4 md:p-6 space-y-6">
    <!-- 头部 -->
    <div class="flex items-center justify-between">
      <div>
        <h1 class="text-xl font-semibold">Token 用量统计</h1>
        <p class="text-sm text-gray-500 mt-0.5">最近 {{ days }} 天的 AI 调用统计</p>
      </div>
      <NSelect
        v-model:value="days"
        :options="dayOptions"
        size="small"
        style="width: 110px"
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
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in byInstance" :key="item.instance_id">
            <td class="font-mono text-xs text-gray-600">{{ item.instance_id.substring(0, 8) }}…</td>
            <td>{{ item.call_count }}</td>
            <td>{{ formatNumber(item.total_tokens) }}</td>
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
            <td><NTag size="small">{{ r.model }}</NTag></td>
            <td>{{ r.prompt_tokens }}</td>
            <td>{{ r.completion_tokens }}</td>
            <td class="font-medium">{{ r.total_tokens }}</td>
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
  getTokenUsageSummary,
  type TokenUsageByInstance,
  type TokenUsageRecord,
  type TokenUsageSummary,
} from '../../api/monitoring'

const days = ref(7)
const dayOptions = [
  { label: '最近7天', value: 7 },
  { label: '最近14天', value: 14 },
  { label: '最近30天', value: 30 },
  { label: '最近90天', value: 90 },
]

const summary = ref<TokenUsageSummary | null>(null)
const records = ref<TokenUsageRecord[]>([])
const byInstance = ref<TokenUsageByInstance[]>([])
const loadingRecords = ref(false)
const loadingByInstance = ref(false)

const sortedDailyUsage = computed(() =>
  [...(summary.value?.daily_usage ?? [])].sort((a, b) => a.date.localeCompare(b.date))
)
const maxDailyTokens = computed(() =>
  Math.max(...(sortedDailyUsage.value.map(d => d.total_tokens) || [1]), 1)
)
const modelBreakdownSorted = computed((): [string, number][] =>
  (Object.entries(summary.value?.model_breakdown ?? {}) as [string, number][]).sort((a, b) => b[1] - a[1])
)

async function loadData() {
  summary.value = await getTokenUsageSummary(days.value)
  loadingRecords.value = true
  loadingByInstance.value = true
  try {
    records.value = await getMyTokenUsage(50, 0)
  } finally {
    loadingRecords.value = false
  }
  try {
    byInstance.value = await getTokenUsageByInstance(days.value)
  } finally {
    loadingByInstance.value = false
  }
}

const formatNumber = (n: number): string =>
  n >= 1000000 ? `${(n / 1000000).toFixed(1)}M`
  : n >= 1000 ? `${(n / 1000).toFixed(1)}K`
  : String(n)

const formatDate = (s: string): string => {
  const d = new Date(s)
  return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours().toString().padStart(2, '0')}:${d.getMinutes().toString().padStart(2, '0')}`
}

onMounted(loadData)
</script>
