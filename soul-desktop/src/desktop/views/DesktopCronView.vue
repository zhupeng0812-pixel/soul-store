<script setup lang="ts">
import { computed, inject, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NEmpty,
  NSelect,
  NSpin,
  NSwitch,
  NTabPane,
  NTabs,
  NTag,
  useMessage,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopOverflowTooltip from '../components/DesktopOverflowTooltip.vue'
import { useDesktopTitlebarActions } from '../titlebar'
import type {
  DesktopCloudSession,
  DesktopRemoteCronJob,
  DesktopRemoteCronRun,
  DesktopRemoteWorkspaceSummary,
} from '../types'
import { normalizeDesktopErrorMessage } from '../utils/remote-workspace.mjs'
import {
  DesktopWorkspaceContextKey,
  type DesktopWorkspaceContextValue,
} from '../workspace/context'
import {
  buildRemoteWorkspaceToolActions,
  buildWorkspaceModeActions,
} from '../workspace/titlebar-actions'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const workspaceContext = inject<DesktopWorkspaceContextValue | null>(DesktopWorkspaceContextKey, null)
const scopedWorkspace = computed(() => workspaceContext?.workspace.value || null)
const workspaceMode = computed(() => route.name === 'DesktopWorkspaceCron')

const cloudSession = ref<DesktopCloudSession | null>(null)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const jobs = ref<DesktopRemoteCronJob[]>([])
const runs = ref<DesktopRemoteCronRun[]>([])
const selectedInstanceId = ref('')
const loading = ref(false)
const loadingRuns = ref(false)
const loadingJobDetail = ref(false)
const refreshing = ref(false)
const savingJob = ref(false)
const runningJobId = ref<string | null>(null)
const deletingJob = ref<DesktopRemoteCronJob | null>(null)
const selectedJob = ref<DesktopRemoteCronJob | null>(null)
const selectedJobRuns = ref<DesktopRemoteCronRun[]>([])
const activeTab = ref<'jobs' | 'runs'>('jobs')
const jobStatusFilter = ref<'all' | 'enabled' | 'paused' | 'failed'>('all')
const runStatusFilter = ref<'all' | 'success' | 'failed' | 'running'>('all')
const errorMessage = ref('')
const shouldAutoSelectInitialJob = ref(true)

const editor = reactive({
  name: '',
  enabled: true,
  scheduleType: 'cron',
  scheduleValue: '',
  timezone: '',
})

const scheduleTypeOptions = [
  { label: 'Cron', value: 'cron' },
  { label: 'Every', value: 'every' },
  { label: 'At', value: 'at' },
]

const instanceOptions = computed(() =>
  remoteWorkspaces.value
    .filter((item) => item.workspace.remoteInstanceId)
    .map((item) => ({
      label: `${item.workspace.name} · ${item.bridgeConnected ? 'bridge 在线' : 'bridge 离线'} · ${item.deployStatus || 'unknown'}`,
      value: item.workspace.remoteInstanceId || '',
    })),
)

const selectedWorkspace = computed(
  () =>
    (workspaceMode.value && workspaceContext?.remoteWorkspaceSummary.value?.workspace.remoteInstanceId === selectedInstanceId.value
      ? workspaceContext.remoteWorkspaceSummary.value
      : null)
    || remoteWorkspaces.value.find((item) => item.workspace.remoteInstanceId === selectedInstanceId.value) ||
    null,
)

useDesktopTitlebarActions(() =>
  [
    ...buildWorkspaceModeActions(
      scopedWorkspace.value,
      route.name ? String(route.name) : null,
      String(route.query.mode || ''),
      router,
    ),
    ...buildRemoteWorkspaceToolActions(
      scopedWorkspace.value,
      route.name ? String(route.name) : null,
      router,
    ),
  ],
)

const filteredJobs = computed(() => {
  return jobs.value.filter((job) => {
    if (jobStatusFilter.value === 'enabled') return job.enabled === true
    if (jobStatusFilter.value === 'paused') return job.enabled === false
    if (jobStatusFilter.value === 'failed') return job.lastRunStatus === 'failed'
    return true
  })
})

const filteredRuns = computed(() => {
  return runs.value.filter((run) => {
    if (runStatusFilter.value === 'success') return run.status === 'success'
    if (runStatusFilter.value === 'failed') return run.status === 'failed'
    if (runStatusFilter.value === 'running') return run.status === 'running'
    return true
  })
})

const scheduleValuePlaceholder = computed(() => {
  if (editor.scheduleType === 'every') return '如 30m 或 1h'
  if (editor.scheduleType === 'at') return '如 2026-03-16T09:00:00+08:00'
  return '如 0 9 * * *'
})

const scheduleValueHint = computed(() => {
  if (editor.scheduleType === 'every') return '固定间隔执行，例如每 30 分钟或每 1 小时。'
  if (editor.scheduleType === 'at') return '只执行一次，填写一个明确的时间点。'
  return '使用标准 Cron 表达式，例如每天 9 点执行。'
})

function formatTime(value: string | null) {
  if (!value) return '—'
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return value
  return parsed.toLocaleString()
}

function formatSchedule(job: DesktopRemoteCronJob) {
  return job.scheduleLabel || [job.scheduleType, job.scheduleValue].filter(Boolean).join(' · ') || '—'
}

function formatDuration(durationMs: number | null) {
  if (durationMs == null) return '—'
  if (durationMs < 1000) return `${durationMs}ms`
  return `${(durationMs / 1000).toFixed(durationMs >= 10_000 ? 0 : 1)}s`
}

function jobStateType(job: DesktopRemoteCronJob) {
  if (job.enabled === false) return 'warning'
  if (job.lastRunStatus === 'failed') return 'error'
  if (job.enabled === true) return 'success'
  return 'default'
}

function jobStateLabel(job: DesktopRemoteCronJob) {
  if (job.enabled === false) return '已暂停'
  if (job.lastRunStatus === 'failed') return '最近失败'
  if (job.enabled === true) return '运行中'
  return '未知'
}

function runStateType(run: DesktopRemoteCronRun) {
  if (run.status === 'success') return 'success'
  if (run.status === 'failed') return 'error'
  if (run.status === 'running') return 'info'
  return 'default'
}

function applyEditor(job: DesktopRemoteCronJob) {
  editor.name = job.name
  editor.enabled = job.enabled !== false
  editor.scheduleType = job.scheduleType || 'cron'
  editor.scheduleValue = job.scheduleValue || ''
  editor.timezone = job.timezone || ''
}

async function loadInstances() {
  loading.value = true
  errorMessage.value = ''
  try {
    const [session, summaries] = await Promise.all([
      desktopApi.cloud.getSession(),
      workspaceMode.value
        ? Promise.resolve([] as DesktopRemoteWorkspaceSummary[])
        : desktopApi.cloud.listRemoteWorkspaces().catch(() => []),
    ])
    cloudSession.value = session
    remoteWorkspaces.value = summaries
    if (workspaceMode.value) {
      selectedInstanceId.value = scopedWorkspace.value?.remoteInstanceId || ''
    } else if (!selectedInstanceId.value || !remoteWorkspaces.value.some((item) => item.workspace.remoteInstanceId === selectedInstanceId.value)) {
      selectedInstanceId.value = remoteWorkspaces.value[0]?.workspace.remoteInstanceId || ''
    }
    if (selectedInstanceId.value) {
      await loadCurrentTab()
    }
  } catch (error) {
    errorMessage.value = normalizeDesktopErrorMessage(error)
  } finally {
    loading.value = false
  }
}

function mergePreservedJob(
  items: DesktopRemoteCronJob[],
  preserveJob: DesktopRemoteCronJob | null | undefined,
) {
  if (!preserveJob?.id) return items
  const existingIndex = items.findIndex((item) => item.id === preserveJob.id)
  if (existingIndex >= 0) {
    items.splice(existingIndex, 1, {
      ...items[existingIndex],
      ...preserveJob,
    })
    return items
  }
  return [preserveJob, ...items]
}

async function loadJobs(options: { selectJobId?: string | null; preserveJob?: DesktopRemoteCronJob | null } = {}) {
  if (!selectedInstanceId.value) {
    jobs.value = []
    selectedJob.value = null
    shouldAutoSelectInitialJob.value = true
    return
  }
  refreshing.value = true
  errorMessage.value = ''
  try {
    const fetchedJobs = await desktopApi.cloud.listCronJobs(selectedInstanceId.value, { refreshStatus: true })
    jobs.value = mergePreservedJob(fetchedJobs, options.preserveJob)
    const nextSelectedId =
      options.selectJobId
      ?? selectedJob.value?.id
      ?? (
        shouldAutoSelectInitialJob.value && jobs.value.length
          ? jobs.value[0]?.id || null
          : null
      )
    if (nextSelectedId) {
      const matched = jobs.value.find((item) => item.id === nextSelectedId) || null
      if (matched) {
        await selectJob(matched.id, matched)
        shouldAutoSelectInitialJob.value = false
      } else {
        selectedJob.value = null
        selectedJobRuns.value = []
      }
    } else if (!jobs.value.length) {
      shouldAutoSelectInitialJob.value = true
    }
  } catch (error) {
    errorMessage.value = normalizeDesktopErrorMessage(error)
  } finally {
    refreshing.value = false
  }
}

async function loadRuns() {
  if (!selectedInstanceId.value) {
    runs.value = []
    return
  }
  loadingRuns.value = true
  errorMessage.value = ''
  try {
    runs.value = await desktopApi.cloud.listCronRuns(selectedInstanceId.value, { limit: 50 })
  } catch (error) {
    errorMessage.value = normalizeDesktopErrorMessage(error)
  } finally {
    loadingRuns.value = false
  }
}

async function loadCurrentTab() {
  if (activeTab.value === 'jobs') {
    await loadJobs()
  } else {
    await loadRuns()
  }
}

async function selectJob(jobId: string, fallbackJob: DesktopRemoteCronJob | null = null) {
  if (!selectedInstanceId.value || !jobId) return
  loadingJobDetail.value = true
  try {
    const detail = await desktopApi.cloud.getCronJob(selectedInstanceId.value, jobId)
    selectedJob.value = detail
    applyEditor(detail)
    selectedJobRuns.value = await desktopApi.cloud.listCronRuns(selectedInstanceId.value, {
      jobId,
      limit: 10,
    })
  } catch (error) {
    if (fallbackJob?.id === jobId) {
      selectedJob.value = fallbackJob
      applyEditor(fallbackJob)
      selectedJobRuns.value = []
      try {
        selectedJobRuns.value = await desktopApi.cloud.listCronRuns(selectedInstanceId.value, {
          jobId,
          limit: 10,
        })
      } catch {
        selectedJobRuns.value = []
      }
    } else {
      message.error(normalizeDesktopErrorMessage(error))
    }
  } finally {
    loadingJobDetail.value = false
  }
}

async function saveSelectedJob() {
  if (!selectedInstanceId.value || !selectedJob.value) return
  savingJob.value = true
  try {
    const updated = await desktopApi.cloud.updateCronJob(selectedInstanceId.value, selectedJob.value.id, {
      name: editor.name.trim() || selectedJob.value.name,
      enabled: editor.enabled,
      scheduleType: editor.scheduleType,
      scheduleValue: editor.scheduleValue.trim(),
      timezone: editor.timezone.trim() || undefined,
    })
    selectedJob.value = updated
    applyEditor(updated)
    message.success('定时任务已更新')
    await loadJobs({ selectJobId: updated.id, preserveJob: updated })
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error))
  } finally {
    savingJob.value = false
  }
}

async function runJob(job: DesktopRemoteCronJob) {
  if (!selectedInstanceId.value) return
  runningJobId.value = job.id
  try {
    const result = await desktopApi.cloud.runCronJob(selectedInstanceId.value, job.id)
    message.success(result.detail || '已触发定时任务')
    await Promise.all([
      loadJobs({ selectJobId: job.id }),
      loadRuns(),
    ])
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error))
  } finally {
    runningJobId.value = null
  }
}

async function toggleJob(job: DesktopRemoteCronJob) {
  if (!selectedInstanceId.value) return
  try {
    const updated = await desktopApi.cloud.updateCronJob(selectedInstanceId.value, job.id, {
      enabled: job.enabled === false,
    })
    message.success(job.enabled === false ? '任务已启用' : '任务已暂停')
    selectedJob.value = updated
    applyEditor(updated)
    await loadJobs({ selectJobId: updated.id, preserveJob: updated })
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error))
  }
}

async function confirmDeleteJob() {
  if (!selectedInstanceId.value || !deletingJob.value) return
  try {
    await desktopApi.cloud.deleteCronJob(selectedInstanceId.value, deletingJob.value.id)
    const deletedId = deletingJob.value.id
    deletingJob.value = null
    if (selectedJob.value?.id === deletedId) {
      selectedJob.value = null
      selectedJobRuns.value = []
    }
    message.success('定时任务已删除')
    await Promise.all([loadJobs(), loadRuns()])
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error))
  }
}

watch(selectedInstanceId, async (value, previous) => {
  if (!value || value === previous) return
  shouldAutoSelectInitialJob.value = true
  selectedJob.value = null
  selectedJobRuns.value = []
  runs.value = []
  await loadCurrentTab()
})

watch(activeTab, async () => {
  if (!selectedInstanceId.value) return
  await loadCurrentTab()
})

onMounted(() => {
  loadInstances().catch(() => {})
})

watch(
  () => scopedWorkspace.value?.remoteInstanceId || '',
  (value) => {
    if (!workspaceMode.value || !value || selectedInstanceId.value === value) return
    selectedInstanceId.value = value
  },
)
</script>

<template>
  <div class="desktop-page">
    <section class="desktop-panel-strong cron-shell shrink-0 px-4 py-3">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div class="desktop-kicker">Cron</div>
          <div class=" desktop-section-title">定时任务面板</div>
          <div class="desktop-section-copy mt-1 max-w-2xl">
            查看 OpenClaw 创建的定时任务、最近运行结果，并直接执行暂停、启用、编辑、删除和立即运行。
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <NButton size="small" tertiary @click="loadInstances">
            {{ workspaceMode ? '刷新面板' : '刷新实例' }}
          </NButton>
          <NButton v-if="!cloudSession?.loggedIn" size="small" type="primary" strong @click="router.push('/desktop/settings')">
            去登录云端
          </NButton>
        </div>
      </div>
    </section>

    <NAlert v-if="!cloudSession?.loggedIn" type="warning" :show-icon="false" class="rounded-xl">
      需要先在设置页登录云端账号，才能查看远程 OpenClaw 实例的 Cron 任务。
    </NAlert>

    <NAlert v-else-if="errorMessage" type="error" :show-icon="false" class="rounded-xl">
      {{ errorMessage }}
    </NAlert>

    <section class="desktop-panel-strong shrink-0 p-3">
      <div class="cron-filter-grid">
        <div v-if="!workspaceMode">
          <div class="mb-1 text-xs font-medium text-[var(--desktop-soft)]">实例</div>
          <NSelect
            v-model:value="selectedInstanceId"
            :options="instanceOptions"
            placeholder="选择远程实例"
            :disabled="!cloudSession?.loggedIn"
          />
        </div>
        <div v-if="activeTab === 'jobs'" class="cron-filter-field cron-filter-field--compact">
          <div class="mb-1 text-xs font-medium text-[var(--desktop-soft)]">任务筛选</div>
          <NSelect
            v-model:value="jobStatusFilter"
            :options="[
              { label: '全部任务', value: 'all' },
              { label: '启用中', value: 'enabled' },
              { label: '已暂停', value: 'paused' },
              { label: '最近失败', value: 'failed' },
            ]"
          />
        </div>
        <div v-else class="cron-filter-field cron-filter-field--compact">
          <div class="mb-1 text-xs font-medium text-[var(--desktop-soft)]">运行筛选</div>
          <NSelect
            v-model:value="runStatusFilter"
            :options="[
              { label: '全部运行', value: 'all' },
              { label: '成功', value: 'success' },
              { label: '失败', value: 'failed' },
              { label: '运行中', value: 'running' },
            ]"
          />
        </div>
        <div class="flex items-end justify-end gap-2">
          <NButton size="small" tertiary :disabled="!selectedInstanceId" @click="loadCurrentTab">
            刷新当前视图
          </NButton>
        </div>
      </div>
      <div v-if="selectedWorkspace" class="mt-3 flex flex-wrap gap-2">
        <NTag size="small" :type="selectedWorkspace.bridgeConnected ? 'success' : 'warning'" :bordered="false">
          {{ selectedWorkspace.bridgeConnected ? 'bridge 在线' : 'bridge 离线' }}
        </NTag>
        <NTag size="small" :bordered="false">{{ selectedWorkspace.deployStatus || 'unknown' }}</NTag>
        <NTag v-if="selectedWorkspace.modelName" size="small" :bordered="false">{{ selectedWorkspace.modelName }}</NTag>
      </div>
    </section>

    <section class="grid min-h-0 flex-1 gap-3 xl:grid-cols-[minmax(0,1.72fr)_minmax(300px,0.88fr)]">
      <div class="desktop-panel-strong min-h-0 overflow-hidden p-0">
        <NTabs v-model:value="activeTab" type="line" animated size="small" class="h-full px-3 pt-2.5">
          <NTabPane name="jobs" tab="定时任务">
            <NSpin :show="loading || refreshing">
              <div v-if="!selectedInstanceId" class="p-4">
                <NEmpty description="先选择一个远程实例" />
              </div>
              <div v-else-if="!filteredJobs.length" class="p-4">
                <NEmpty description="当前实例还没有定时任务" />
              </div>
              <div v-else class="overflow-auto">
                <table class="cron-table min-w-full border-separate border-spacing-0 text-sm">
                  <thead>
                    <tr class="text-left text-[11px] uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                      <th class="px-2.5 py-1.5 font-medium">任务</th>
                      <th class="px-2.5 py-1.5 font-medium">Schedule</th>
                      <th class="px-2.5 py-1.5 font-medium">Next Run</th>
                      <th class="px-2.5 py-1.5 font-medium">最近结果</th>
                      <th class="px-2.5 py-1.5 font-medium">来源</th>
                      <th class="px-2.5 py-1.5 font-medium text-right">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr
                      v-for="job in filteredJobs"
                      :key="job.id"
                      class="cron-table-row"
                      :class="selectedJob?.id === job.id ? 'bg-[var(--desktop-brand-soft)]/60' : ''"
                      @click="selectJob(job.id)"
                    >
                      <td class="px-2.5 py-2 align-top">
                        <div class="font-medium text-stone-900">{{ job.name }}</div>
                        <div class="mt-0.5 text-xs text-[var(--desktop-muted)]">{{ job.description || job.id }}</div>
                        <div class="mt-1 flex flex-wrap gap-1">
                          <NTag size="small" :type="jobStateType(job)" :bordered="false">{{ jobStateLabel(job) }}</NTag>
                          <NTag v-if="job.timezone" size="small" :bordered="false">{{ job.timezone }}</NTag>
                        </div>
                      </td>
                      <td class="px-2.5 py-2 align-top text-[12px] text-[var(--desktop-muted)]">{{ formatSchedule(job) }}</td>
                      <td class="px-2.5 py-2 align-top text-[12px] text-[var(--desktop-muted)]">{{ formatTime(job.nextRunAt) }}</td>
                      <td class="px-2.5 py-2 align-top">
                        <div class="text-[13px] text-stone-900">{{ job.lastRunStatus || '—' }}</div>
                        <div class="mt-0.5 text-xs text-[var(--desktop-muted)]">{{ formatTime(job.lastRunAt) }}</div>
                        <DesktopOverflowTooltip
                          v-if="job.lastRunError"
                          class="mt-0.5 max-w-[220px] truncate text-xs text-rose-700"
                          :content="job.lastRunError"
                        >
                          {{ job.lastRunError }}
                        </DesktopOverflowTooltip>
                      </td>
                      <td class="px-2.5 py-2 align-top text-[12px] text-[var(--desktop-muted)]">
                        <div>{{ job.sourceSessionKey || job.sourceSessionId || '—' }}</div>
                        <div v-if="job.agentId" class="mt-0.5 text-xs">{{ job.agentId }}</div>
                      </td>
                      <td class="px-2.5 py-2 align-top">
                        <div class="flex justify-end gap-1.5">
                          <NButton size="tiny" tertiary @click.stop="runJob(job)" :loading="runningJobId === job.id">立即运行</NButton>
                          <NButton size="tiny" tertiary @click.stop="toggleJob(job)">{{ job.enabled === false ? '启用' : '暂停' }}</NButton>
                          <NButton size="tiny" tertiary @click.stop="deletingJob = job">删除</NButton>
                        </div>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </NSpin>
          </NTabPane>

          <NTabPane name="runs" tab="运行记录">
            <NSpin :show="loadingRuns || loading">
              <div v-if="!selectedInstanceId" class="p-4">
                <NEmpty description="先选择一个远程实例" />
              </div>
              <div v-else-if="!filteredRuns.length" class="p-4">
                <NEmpty description="当前实例还没有运行记录" />
              </div>
              <div v-else class="overflow-auto">
                <table class="cron-table min-w-full border-separate border-spacing-0 text-sm">
                  <thead>
                    <tr class="text-left text-[11px] uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                      <th class="px-2.5 py-1.5 font-medium">任务</th>
                      <th class="px-2.5 py-1.5 font-medium">触发时间</th>
                      <th class="px-2.5 py-1.5 font-medium">状态</th>
                      <th class="px-2.5 py-1.5 font-medium">耗时</th>
                      <th class="px-2.5 py-1.5 font-medium">错误</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="run in filteredRuns" :key="run.id" class="cron-table-row">
                      <td class="px-2.5 py-2 align-top">
                        <div class="font-medium text-stone-900">{{ run.jobName || run.jobId || run.id }}</div>
                        <div class="mt-0.5 text-xs text-[var(--desktop-muted)]">{{ run.jobId || '—' }}</div>
                      </td>
                      <td class="px-2.5 py-2 align-top text-[12px] text-[var(--desktop-muted)]">{{ formatTime(run.triggeredAt || run.startedAt) }}</td>
                      <td class="px-2.5 py-2 align-top"><NTag size="small" :type="runStateType(run)" :bordered="false">{{ run.status || 'unknown' }}</NTag></td>
                      <td class="px-2.5 py-2 align-top text-[12px] text-[var(--desktop-muted)]">{{ formatDuration(run.durationMs) }}</td>
                      <td class="px-2.5 py-2 align-top text-[12px] text-rose-700">{{ run.errorMessage || '—' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </NSpin>
          </NTabPane>
        </NTabs>
      </div>

      <aside class="desktop-panel-strong flex min-h-0 flex-col overflow-hidden p-3">
        <div class="flex shrink-0 items-start justify-between gap-3">
          <div>
            <div class="desktop-kicker">Detail</div>
            <div class="mt-1 text-base font-semibold tracking-[-0.02em] text-stone-900">任务详情</div>
          </div>
          <NButton v-if="selectedJob" size="tiny" tertiary @click="selectedJob = null">收起</NButton>
        </div>

        <div class="desktop-scrollbar min-h-0 flex-1 overflow-y-auto pr-1">
          <div v-if="!selectedJob" class="mt-4">
            <NEmpty description="从左侧选择一个任务查看详情" />
          </div>

          <div v-else class="mt-3 space-y-3">
            <NSpin :show="loadingJobDetail || savingJob">
              <div class="space-y-3">
                <div class="cron-detail-card">
                  <div class="flex flex-wrap items-start justify-between gap-3">
                    <div class="min-w-0">
                      <div class="text-sm font-semibold text-stone-900">{{ selectedJob.name }}</div>
                      <div class="mt-1 text-xs text-[var(--desktop-muted)]">{{ selectedJob.id }}</div>
                    </div>
                    <NTag size="small" :type="jobStateType(selectedJob)" :bordered="false">{{ jobStateLabel(selectedJob) }}</NTag>
                  </div>
                  <div class="mt-2 grid gap-2 sm:grid-cols-3">
                    <div class="cron-detail-metric">
                      <div class="text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--desktop-soft)]">调度</div>
                      <div class="mt-1 text-xs text-stone-900">{{ formatSchedule(selectedJob) }}</div>
                    </div>
                    <div class="cron-detail-metric">
                      <div class="text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--desktop-soft)]">下一次运行</div>
                      <div class="mt-1 text-xs text-stone-900">{{ formatTime(selectedJob.nextRunAt) }}</div>
                    </div>
                    <div class="cron-detail-metric">
                      <div class="text-[11px] font-medium uppercase tracking-[0.14em] text-[var(--desktop-soft)]">最近结果</div>
                      <div class="mt-1 text-xs text-stone-900">{{ selectedJob.lastRunStatus || '—' }}</div>
                      <div v-if="selectedJob.lastRunAt" class="mt-1 text-[11px] text-[var(--desktop-muted)]">{{ formatTime(selectedJob.lastRunAt) }}</div>
                    </div>
                  </div>
                </div>

                <div class="grid gap-3">
                  <label class="text-xs font-medium text-[var(--desktop-soft)]">
                    名称
                    <NInput v-model:value="editor.name" class="mt-1" />
                  </label>
                  <div v-if="selectedJob.description" class="cron-detail-card px-3 py-2">
                    <div class="text-xs font-medium text-[var(--desktop-soft)]">任务说明</div>
                    <div class="mt-1 text-sm leading-6 text-stone-700">{{ selectedJob.description }}</div>
                  </div>
                  <div class="grid gap-3 sm:grid-cols-2">
                    <label class="text-xs font-medium text-[var(--desktop-soft)]">
                      调度方式
                      <NSelect v-model:value="editor.scheduleType" :options="scheduleTypeOptions" class="mt-1" />
                    </label>
                    <label class="text-xs font-medium text-[var(--desktop-soft)]">
                      启用状态
                      <div class="mt-1 flex h-[42px] items-center justify-between rounded-2xl bg-black/[0.025] px-3">
                        <div class="text-xs text-[var(--desktop-muted)]">{{ editor.enabled ? '按计划自动运行' : '已暂停自动触发' }}</div>
                        <NSwitch v-model:value="editor.enabled" />
                      </div>
                    </label>
                  </div>
                  <label class="text-xs font-medium text-[var(--desktop-soft)]">
                    调度规则
                    <NInput v-model:value="editor.scheduleValue" class="mt-1" :placeholder="scheduleValuePlaceholder" />
                    <div class="mt-1 text-[11px] text-[var(--desktop-muted)]">{{ scheduleValueHint }}</div>
                  </label>
                  <label class="text-xs font-medium text-[var(--desktop-soft)]">
                    时区
                    <NInput v-model:value="editor.timezone" class="mt-1" placeholder="留空则跟随实例默认，例如 Asia/Shanghai" />
                  </label>
                </div>

                <div class="flex flex-wrap gap-2">
                  <NButton type="primary" strong size="small" :loading="savingJob" @click="saveSelectedJob">保存</NButton>
                  <NButton size="small" tertiary :loading="runningJobId === selectedJob.id" @click="runJob(selectedJob)">立即运行</NButton>
                  <NButton size="small" tertiary @click="toggleJob(selectedJob)">{{ selectedJob.enabled === false ? '启用任务' : '暂停任务' }}</NButton>
                </div>

                <div class="cron-detail-card">
                  <div class="text-sm font-semibold text-stone-900">最近运行</div>
                  <div v-if="!selectedJobRuns.length" class="mt-3 text-xs text-[var(--desktop-muted)]">暂无运行记录</div>
                  <div v-else class="mt-3 space-y-2">
                    <div v-for="run in selectedJobRuns" :key="run.id" class="cron-detail-metric">
                      <div class="flex items-center justify-between gap-3">
                        <div class="text-xs font-medium text-stone-900">{{ formatTime(run.triggeredAt || run.startedAt) }}</div>
                        <NTag size="small" :type="runStateType(run)" :bordered="false">{{ run.status || 'unknown' }}</NTag>
                      </div>
                      <div class="mt-1 text-xs text-[var(--desktop-muted)]">{{ formatDuration(run.durationMs) }}</div>
                      <div v-if="run.errorMessage" class="mt-1 text-xs text-rose-700">{{ run.errorMessage }}</div>
                    </div>
                  </div>
                </div>
              </div>
            </NSpin>
          </div>
        </div>
      </aside>
    </section>

    <DesktopConfirmModal
      :show="!!deletingJob"
      title="删除定时任务"
      :message="deletingJob ? `将删除任务“${deletingJob.name}”。该操作不可恢复。` : ''"
      confirm-text="确认删除"
      danger
      @update:show="(value) => { if (!value) deletingJob = null }"
      @confirm="confirmDeleteJob"
    />
  </div>
</template>

<style scoped>
.cron-shell {
  background: var(--desktop-panel);
}

.cron-filter-grid {
  display: grid;
  gap: 10px;
  grid-template-columns: minmax(280px, 1.35fr) minmax(180px, 0.72fr) auto;
}

.cron-filter-field--compact {
  width: min(100%, 260px);
  justify-self: start;
}

.cron-table th {
  position: sticky;
  top: 0;
  background: var(--desktop-panel);
  z-index: 1;
}

.cron-table-row {
  border-top: 1px solid color-mix(in srgb, var(--desktop-border) 82%, transparent);
  transition: background 0.18s ease;
}

.cron-table-row:hover {
  background: color-mix(in srgb, var(--desktop-brand-soft) 48%, transparent);
}

.cron-detail-card {
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
  padding: 10px 12px;
  background: var(--desktop-panel-muted-bg);
}

.cron-detail-metric {
  border: 1px solid var(--desktop-border);
  border-radius: 10px;
  padding: 8px 10px;
  background: var(--desktop-panel);
}

@media (max-width: 1100px) {
  .cron-filter-grid {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }
}

@media (max-width: 720px) {
  .cron-filter-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
