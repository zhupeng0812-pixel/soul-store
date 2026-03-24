<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NDescriptions,
  NDescriptionsItem,
  NSpin,
  NTag,
} from 'naive-ui'

import {
  getDatabaseRuntimeHealth,
  type DatabaseRuntimeHealth,
} from '../../api/monitoring'

const snapshot = ref<DatabaseRuntimeHealth | null>(null)
const loading = ref(false)
const loadError = ref('')

const statusType = computed(() => {
  if (!snapshot.value) return 'default'
  return snapshot.value.status === 'ok' ? 'success' : 'warning'
})

function formatTimestamp(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toLocaleString()
}

function formatSeconds(value: number | null | undefined): string {
  if (value == null || Number.isNaN(Number(value))) return '—'
  return `${Number(value).toFixed(1)}s`
}

async function loadData() {
  loading.value = true
  loadError.value = ''
  try {
    snapshot.value = await getDatabaseRuntimeHealth()
  } catch (error) {
    snapshot.value = null
    loadError.value = error instanceof Error ? error.message : '加载运行态失败'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadData()
})
</script>

<template>
  <div class="p-4 md:p-6 space-y-6">
    <div class="flex items-center justify-between gap-3 flex-wrap">
      <div>
        <h2 class="text-xl font-semibold text-gray-900">数据库运行态</h2>
        <p class="text-sm text-gray-500 mt-1">
          实时查看连接池占用、闲置事务和 PostgreSQL 超时保护阀。
        </p>
      </div>
      <div class="flex items-center gap-2">
        <NTag :type="statusType" size="small">
          {{ snapshot?.status ?? 'unknown' }}
        </NTag>
        <NButton size="small" @click="loadData" :disabled="loading">
          立即刷新
        </NButton>
      </div>
    </div>

    <NAlert v-if="loadError" type="error" :show-icon="true">
      {{ loadError }}
    </NAlert>

    <div v-if="loading" class="py-12 text-center">
      <NSpin :size="24" />
    </div>

    <template v-else-if="snapshot">
      <div class="grid grid-cols-1 gap-4 md:grid-cols-3">
        <NCard size="small">
          <div class="text-xs uppercase tracking-wide text-gray-400">Idle In Transaction</div>
          <div class="mt-2 text-3xl font-semibold text-amber-600">
            {{ snapshot.transactions.idle_in_transaction }}
          </div>
          <div class="mt-2 text-xs text-gray-500">
            最老事务：{{ formatSeconds(snapshot.transactions.oldest_idle_in_transaction_seconds) }}
          </div>
        </NCard>

        <NCard size="small">
          <div class="text-xs uppercase tracking-wide text-gray-400">Checked Out</div>
          <div class="mt-2 text-3xl font-semibold text-sky-600">
            {{ snapshot.pool.checked_out }}
          </div>
          <div class="mt-2 text-xs text-gray-500">
            Pool Size：{{ snapshot.pool.size }} / Overflow：{{ snapshot.pool.overflow }}
          </div>
        </NCard>

        <NCard size="small">
          <div class="text-xs uppercase tracking-wide text-gray-400">Timeout Guard</div>
          <div class="mt-2 text-3xl font-semibold text-emerald-600">
            {{ snapshot.transactions.idle_in_transaction_session_timeout }}
          </div>
          <div class="mt-2 text-xs text-gray-500">
            检查时间：{{ formatTimestamp(snapshot.checked_at) }}
          </div>
        </NCard>
      </div>

      <NCard title="诊断结论" size="small">
        <div v-if="snapshot.issues.length === 0" class="text-sm text-gray-500">
          当前未发现超阈值风险。
        </div>
        <div v-else class="space-y-2">
          <div
            v-for="issue in snapshot.issues"
            :key="issue"
            class="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800"
          >
            {{ issue }}
          </div>
        </div>
      </NCard>

      <div class="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <NCard title="连接池快照" size="small">
          <NDescriptions label-placement="top" bordered :column="2">
            <NDescriptionsItem label="实现">
              {{ snapshot.pool.implementation }}
            </NDescriptionsItem>
            <NDescriptionsItem label="Raw Status">
              <span class="font-mono text-xs break-all">{{ snapshot.pool.raw_status }}</span>
            </NDescriptionsItem>
            <NDescriptionsItem label="Pool Size">
              {{ snapshot.pool.size }}
            </NDescriptionsItem>
            <NDescriptionsItem label="Checked In">
              {{ snapshot.pool.checked_in }}
            </NDescriptionsItem>
            <NDescriptionsItem label="Checked Out">
              {{ snapshot.pool.checked_out }}
            </NDescriptionsItem>
            <NDescriptionsItem label="Overflow">
              {{ snapshot.pool.overflow }}
            </NDescriptionsItem>
          </NDescriptions>
        </NCard>

        <NCard title="事务快照" size="small">
          <NDescriptions label-placement="top" bordered :column="2">
            <NDescriptionsItem label="Idle In Transaction">
              {{ snapshot.transactions.idle_in_transaction }}
            </NDescriptionsItem>
            <NDescriptionsItem label="Oldest Idle Transaction">
              {{ formatSeconds(snapshot.transactions.oldest_idle_in_transaction_seconds) }}
            </NDescriptionsItem>
            <NDescriptionsItem label="Timeout">
              {{ snapshot.transactions.idle_in_transaction_session_timeout }}
            </NDescriptionsItem>
            <NDescriptionsItem label="Checked At">
              {{ formatTimestamp(snapshot.checked_at) }}
            </NDescriptionsItem>
          </NDescriptions>
        </NCard>
      </div>
    </template>
  </div>
</template>
