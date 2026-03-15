<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NEmpty,
  NInput,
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
import type {
  DesktopCloudSession,
  DesktopRemoteCronJob,
  DesktopRemoteCronRun,
  DesktopRemoteWorkspaceSummary,
} from '../types'
import {
  normalizeDesktopErrorMessage,
  resolveRemoteSessionId,
} from '../utils/remote-workspace.mjs'

const router = useRouter()
const message = useMessage()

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
const searchQuery = ref('')
const jobStatusFilter = ref<'all' | 'enabled' | 'paused' | 'failed'>('all')
const runStatusFilter = ref<'all' | 'success' | 'failed' | 'running'>('all')
const errorMessage = ref('')

const editor = reactive({
  name: '',
  description: '',
  enabled: true,
  scheduleType: 'cron',
  scheduleValue: '',
  timezone: '',
  sessionTarget: 'main',
  deliveryText: '',
  rawPatchText: '{}',
})

const scheduleTypeOptions = [
  { label: 'Cron', value: 'cron' },
  { label: 'Every', value: 'every' },
  { label: 'At', value: 'at' },
]

const sessionTargetOptions = [
  { label: 'main', value: 'main' },
  { label: 'current', value: 'current' },
  { label: 'isolated', value: 'isolated' },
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
    remoteWorkspaces.value.find((item) => item.workspace.remoteInstanceId === selectedInstanceId.value) ||
    null,
)

const filteredJobs = computed(() => {
  const keyword = searchQuery.value.trim().toLowerCase()
  return jobs.value.filter((job) => {
    const matchesKeyword =
      !keyword ||
      job.name.toLowerCase().includes(keyword) ||
      (job.description || '').toLowerCase().includes(keyword) ||
      (job.scheduleValue || '').toLowerCase().includes(keyword) ||
      (job.sourceSessionKey || '').toLowerCase().includes(keyword)
    if (!matchesKeyword) return false
    if (jobStatusFilter.value === 'enabled') return job.enabled === true
    if (jobStatusFilter.value === 'paused') return job.enabled === false
    if (jobStatusFilter.value === 'failed') return job.lastRunStatus === 'failed'
    return true
  })
})

const filteredRuns = computed(() => {
  const keyword = searchQuery.value.trim().toLowerCase()
  return runs.value.filter((run) => {
    const matchesKeyword =
      !keyword ||
      (run.jobName || '').toLowerCase().includes(keyword) ||
      (run.jobId || '').toLowerCase().includes(keyword) ||
      (run.errorMessage || '').toLowerCase().includes(keyword)
    if (!matchesKeyword) return false
    if (runStatusFilter.value === 'success') return run.status === 'success'
    if (runStatusFilter.value === 'failed') return run.status === 'failed'
    if (runStatusFilter.value === 'running') return run.status === 'running'
    return true
  })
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
  editor.description = job.description || ''
  editor.enabled = job.enabled !== false
  editor.scheduleType = job.scheduleType || 'cron'
  editor.scheduleValue = job.scheduleValue || ''
  editor.timezone = job.timezone || ''
  editor.sessionTarget = job.sessionTarget || 'main'
  const rawDelivery = job.raw && typeof job.raw.delivery === 'object' ? job.raw.delivery : {}
  editor.deliveryText = JSON.stringify(rawDelivery || {}, null, 2)
  editor.rawPatchText = '{}'
}

async function loadInstances() {
  loading.value = true
  errorMessage.value = ''
  try {
    const [session, summaries] = await Promise.all([
      desktopApi.cloud.getSession(),
      desktopApi.cloud.listRemoteWorkspaces().catch(() => []),
    ])
    cloudSession.value = session
    remoteWorkspaces.value = summaries
    if (!selectedInstanceId.value || !remoteWorkspaces.value.some((item) => item.workspace.remoteInstanceId === selectedInstanceId.value)) {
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
    return
  }
  refreshing.value = true
  errorMessage.value = ''
  try {
    const fetchedJobs = await desktopApi.cloud.listCronJobs(selectedInstanceId.value, { refreshStatus: true })
    jobs.value = mergePreservedJob(fetchedJobs, options.preserveJob)
    const nextSelectedId = options.selectJobId ?? selectedJob.value?.id ?? null
    if (nextSelectedId) {
      const matched = jobs.value.find((item) => item.id === nextSelectedId) || null
      if (matched) {
        await selectJob(matched.id, matched)
      } else {
        selectedJob.value = null
        selectedJobRuns.value = []
      }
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
  let delivery: Record<string, unknown> | undefined
  let rawPatch: Record<string, unknown> | undefined
  try {
    delivery = editor.deliveryText.trim() ? JSON.parse(editor.deliveryText) : undefined
    rawPatch = editor.rawPatchText.trim() ? JSON.parse(editor.rawPatchText) : undefined
  } catch (error) {
    message.error(`JSON 解析失败：${normalizeDesktopErrorMessage(error)}`)
    return
  }
  savingJob.value = true
  try {
    const updated = await desktopApi.cloud.updateCronJob(selectedInstanceId.value, selectedJob.value.id, {
      name: editor.name.trim() || selectedJob.value.name,
      description: editor.description.trim() || undefined,
      enabled: editor.enabled,
      scheduleType: editor.scheduleType,
      scheduleValue: editor.scheduleValue.trim(),
      timezone: editor.timezone.trim() || undefined,
      sessionTarget: editor.sessionTarget.trim() || undefined,
      delivery,
      rawPatch,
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

async function openSourceContext(job: DesktopRemoteCronJob) {
  if (!selectedInstanceId.value) return
  try {
    const workspace = await desktopApi.cloud.openRemoteWorkspace(selectedInstanceId.value)
    let targetSessionId = job.sourceSessionId || null
    if (!targetSessionId && job.sourceSessionKey) {
      await desktopApi.cloud.listChatSessions(selectedInstanceId.value)
      const localSessions = await desktopApi.sessions.list(workspace.workspaceId)
      targetSessionId = resolveRemoteSessionId(job.sourceSessionKey, localSessions)
    }
    if (targetSessionId) {
      await desktopApi.workspaceView.updateState(workspace.workspaceId, {
        lastSessionId: targetSessionId,
      })
    }
    await router.push(`/desktop/workspaces/${workspace.workspaceId}`)
    if (!targetSessionId) {
      message.info('已打开远程工作区，但未解析到来源会话')
    }
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error))
  }
}

watch(selectedInstanceId, async (value, previous) => {
  if (!value || value === previous) return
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
</script>

<template>
  <div class="desktop-page">
    <section class="desktop-panel-strong shrink-0 px-5 py-4">
      <div class="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div class="desktop-kicker">Cron</div>
          <div class="mt-1 desktop-section-title">定时任务面板</div>
          <div class="desktop-section-copy mt-1.5 max-w-2xl">
            查看 OpenClaw 创建的定时任务、最近运行结果，并直接执行暂停、启用、编辑、删除和立即运行。
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <NButton size="small" tertiary @click="loadInstances">
            刷新实例
          </NButton>
          <NButton v-if="!cloudSession?.loggedIn" size="small" type="primary" strong @click="router.push('/desktop/settings')">
            去登录云端
          </NButton>
        </div>
      </div>
    </section>

    <NAlert v-if="!cloudSession?.loggedIn" type="warning" :show-icon="false" class="rounded-2xl">
      需要先在设置页登录云端账号，才能查看远程 OpenClaw 实例的 Cron 任务。
    </NAlert>

    <NAlert v-else-if="errorMessage" type="error" :show-icon="false" class="rounded-2xl">
      {{ errorMessage }}
    </NAlert>

    <section class="desktop-panel-strong shrink-0 p-4">
      <div class="grid gap-3 md:grid-cols-[minmax(280px,1.4fr)_minmax(180px,0.7fr)_minmax(180px,0.7fr)_auto]">
        <div>
          <div class="mb-1 text-xs font-medium text-[var(--desktop-soft)]">实例</div>
          <NSelect
            v-model:value="selectedInstanceId"
            :options="instanceOptions"
            placeholder="选择远程实例"
            :disabled="!cloudSession?.loggedIn"
          />
        </div>
        <div>
          <div class="mb-1 text-xs font-medium text-[var(--desktop-soft)]">搜索</div>
          <NInput v-model:value="searchQuery" placeholder="名称 / schedule / 会话" />
        </div>
        <div v-if="activeTab === 'jobs'">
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
        <div v-else>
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

    <section class="grid min-h-0 flex-1 gap-4 xl:grid-cols-[minmax(0,1.6fr)_minmax(320px,0.9fr)]">
      <div class="desktop-panel-strong min-h-0 overflow-hidden p-0">
        <NTabs v-model:value="activeTab" type="line" animated size="small" class="h-full px-4 pt-3">
          <NTabPane name="jobs" tab="定时任务">
            <NSpin :show="loading || refreshing">
              <div v-if="!selectedInstanceId" class="p-6">
                <NEmpty description="先选择一个远程实例" />
              </div>
              <div v-else-if="!filteredJobs.length" class="p-6">
                <NEmpty description="当前实例还没有定时任务" />
              </div>
              <div v-else class="overflow-auto">
                <table class="min-w-full border-separate border-spacing-0 text-sm">
                  <thead>
                    <tr class="text-left text-[11px] uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                      <th class="px-4 py-3 font-medium">任务</th>
                      <th class="px-4 py-3 font-medium">Schedule</th>
                      <th class="px-4 py-3 font-medium">Next Run</th>
                      <th class="px-4 py-3 font-medium">最近结果</th>
                      <th class="px-4 py-3 font-medium">来源</th>
                      <th class="px-4 py-3 font-medium text-right">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr
                      v-for="job in filteredJobs"
                      :key="job.id"
                      class="border-t border-black/5 transition hover:bg-black/[0.025]"
                      :class="selectedJob?.id === job.id ? 'bg-[var(--desktop-brand-soft)]/60' : ''"
                      @click="selectJob(job.id)"
                    >
                      <td class="px-4 py-3 align-top">
                        <div class="font-medium text-stone-900">{{ job.name }}</div>
                        <div class="mt-1 text-xs text-[var(--desktop-muted)]">{{ job.description || job.id }}</div>
                        <div class="mt-2 flex flex-wrap gap-2">
                          <NTag size="small" :type="jobStateType(job)" :bordered="false">{{ jobStateLabel(job) }}</NTag>
                          <NTag v-if="job.sessionTarget" size="small" :bordered="false">{{ job.sessionTarget }}</NTag>
                          <NTag v-if="job.timezone" size="small" :bordered="false">{{ job.timezone }}</NTag>
                        </div>
                      </td>
                      <td class="px-4 py-3 align-top text-[13px] text-[var(--desktop-muted)]">{{ formatSchedule(job) }}</td>
                      <td class="px-4 py-3 align-top text-[13px] text-[var(--desktop-muted)]">{{ formatTime(job.nextRunAt) }}</td>
                      <td class="px-4 py-3 align-top">
                        <div class="text-[13px] text-stone-900">{{ job.lastRunStatus || '—' }}</div>
                        <div class="mt-1 text-xs text-[var(--desktop-muted)]">{{ formatTime(job.lastRunAt) }}</div>
                        <div v-if="job.lastRunError" class="mt-1 max-w-[220px] truncate text-xs text-rose-700">{{ job.lastRunError }}</div>
                      </td>
                      <td class="px-4 py-3 align-top text-[13px] text-[var(--desktop-muted)]">
                        <div>{{ job.sourceSessionKey || job.sourceSessionId || '—' }}</div>
                        <div v-if="job.agentId" class="mt-1 text-xs">{{ job.agentId }}</div>
                      </td>
                      <td class="px-4 py-3 align-top">
                        <div class="flex justify-end gap-2">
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
              <div v-if="!selectedInstanceId" class="p-6">
                <NEmpty description="先选择一个远程实例" />
              </div>
              <div v-else-if="!filteredRuns.length" class="p-6">
                <NEmpty description="当前实例还没有运行记录" />
              </div>
              <div v-else class="overflow-auto">
                <table class="min-w-full border-separate border-spacing-0 text-sm">
                  <thead>
                    <tr class="text-left text-[11px] uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                      <th class="px-4 py-3 font-medium">任务</th>
                      <th class="px-4 py-3 font-medium">触发时间</th>
                      <th class="px-4 py-3 font-medium">状态</th>
                      <th class="px-4 py-3 font-medium">耗时</th>
                      <th class="px-4 py-3 font-medium">错误</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="run in filteredRuns" :key="run.id" class="border-t border-black/5">
                      <td class="px-4 py-3 align-top">
                        <div class="font-medium text-stone-900">{{ run.jobName || run.jobId || run.id }}</div>
                        <div class="mt-1 text-xs text-[var(--desktop-muted)]">{{ run.jobId || '—' }}</div>
                      </td>
                      <td class="px-4 py-3 align-top text-[13px] text-[var(--desktop-muted)]">{{ formatTime(run.triggeredAt || run.startedAt) }}</td>
                      <td class="px-4 py-3 align-top"><NTag size="small" :type="runStateType(run)" :bordered="false">{{ run.status || 'unknown' }}</NTag></td>
                      <td class="px-4 py-3 align-top text-[13px] text-[var(--desktop-muted)]">{{ formatDuration(run.durationMs) }}</td>
                      <td class="px-4 py-3 align-top text-[13px] text-rose-700">{{ run.errorMessage || '—' }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </NSpin>
          </NTabPane>
        </NTabs>
      </div>

      <aside class="desktop-panel-strong flex min-h-0 flex-col overflow-hidden p-4">
        <div class="flex shrink-0 items-start justify-between gap-3">
          <div>
            <div class="desktop-kicker">Detail</div>
            <div class="mt-1 text-base font-semibold tracking-[-0.02em] text-stone-900">任务详情</div>
          </div>
          <NButton v-if="selectedJob" size="tiny" tertiary @click="selectedJob = null">收起</NButton>
        </div>

        <div class="desktop-scrollbar min-h-0 flex-1 overflow-y-auto pr-1">
          <div v-if="!selectedJob" class="mt-6">
            <NEmpty description="从左侧选择一个任务查看详情" />
          </div>

          <div v-else class="mt-4 space-y-4">
            <NSpin :show="loadingJobDetail || savingJob">
              <div class="space-y-4">
                <div class="rounded-2xl bg-black/[0.025] p-3">
                  <div class="text-sm font-semibold text-stone-900">{{ selectedJob.name }}</div>
                  <div class="mt-1 text-xs text-[var(--desktop-muted)]">{{ selectedJob.id }}</div>
                  <div class="mt-3 flex flex-wrap gap-2">
                    <NTag size="small" :type="jobStateType(selectedJob)" :bordered="false">{{ jobStateLabel(selectedJob) }}</NTag>
                    <NTag v-if="selectedJob.deliveryType" size="small" :bordered="false">{{ selectedJob.deliveryType }}</NTag>
                    <NTag v-if="selectedJob.agentId" size="small" :bordered="false">{{ selectedJob.agentId }}</NTag>
                  </div>
                </div>

                <div class="grid gap-3">
                  <label class="text-xs font-medium text-[var(--desktop-soft)]">
                    名称
                    <NInput v-model:value="editor.name" class="mt-1" />
                  </label>
                  <label class="text-xs font-medium text-[var(--desktop-soft)]">
                    描述
                    <NInput v-model:value="editor.description" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" class="mt-1" />
                  </label>
                  <div class="grid gap-3 sm:grid-cols-2">
                    <label class="text-xs font-medium text-[var(--desktop-soft)]">
                      Schedule 类型
                      <NSelect v-model:value="editor.scheduleType" :options="scheduleTypeOptions" class="mt-1" />
                    </label>
                    <label class="text-xs font-medium text-[var(--desktop-soft)]">
                      Session Target
                      <NSelect v-model:value="editor.sessionTarget" :options="sessionTargetOptions" class="mt-1" />
                    </label>
                  </div>
                  <label class="text-xs font-medium text-[var(--desktop-soft)]">
                    Schedule 值
                    <NInput v-model:value="editor.scheduleValue" class="mt-1" placeholder="如 0 9 * * * 或 30m" />
                  </label>
                  <label class="text-xs font-medium text-[var(--desktop-soft)]">
                    Timezone
                    <NInput v-model:value="editor.timezone" class="mt-1" placeholder="如 Asia/Shanghai" />
                  </label>
                  <div class="flex items-center justify-between rounded-2xl bg-black/[0.025] px-3 py-2">
                    <div>
                      <div class="text-sm font-medium text-stone-900">启用状态</div>
                      <div class="text-xs text-[var(--desktop-muted)]">暂停后任务仍保留，但不会自动触发。</div>
                    </div>
                    <NSwitch v-model:value="editor.enabled" />
                  </div>
                  <label class="text-xs font-medium text-[var(--desktop-soft)]">
                    Delivery JSON
                    <NInput v-model:value="editor.deliveryText" type="textarea" :autosize="{ minRows: 3, maxRows: 6 }" class="mt-1 font-mono" />
                  </label>
                  <label class="text-xs font-medium text-[var(--desktop-soft)]">
                    Advanced Raw Patch JSON
                    <NInput v-model:value="editor.rawPatchText" type="textarea" :autosize="{ minRows: 3, maxRows: 8 }" class="mt-1 font-mono" />
                  </label>
                </div>

                <div class="flex flex-wrap gap-2">
                  <NButton type="primary" strong size="small" :loading="savingJob" @click="saveSelectedJob">保存</NButton>
                  <NButton size="small" tertiary :loading="runningJobId === selectedJob.id" @click="runJob(selectedJob)">立即运行</NButton>
                  <NButton size="small" tertiary @click="toggleJob(selectedJob)">{{ selectedJob.enabled === false ? '启用任务' : '暂停任务' }}</NButton>
                  <NButton v-if="selectedJob.sourceSessionKey || selectedJob.sourceSessionId" size="small" tertiary @click="openSourceContext(selectedJob)">打开来源会话</NButton>
                </div>

                <div class="rounded-2xl border border-black/5 p-3">
                  <div class="text-sm font-semibold text-stone-900">最近运行</div>
                  <div v-if="!selectedJobRuns.length" class="mt-3 text-xs text-[var(--desktop-muted)]">暂无运行记录</div>
                  <div v-else class="mt-3 space-y-2">
                    <div v-for="run in selectedJobRuns" :key="run.id" class="rounded-xl bg-black/[0.025] px-3 py-2">
                      <div class="flex items-center justify-between gap-3">
                        <div class="text-xs font-medium text-stone-900">{{ formatTime(run.triggeredAt || run.startedAt) }}</div>
                        <NTag size="small" :type="runStateType(run)" :bordered="false">{{ run.status || 'unknown' }}</NTag>
                      </div>
                      <div class="mt-1 text-xs text-[var(--desktop-muted)]">{{ formatDuration(run.durationMs) }}</div>
                      <div v-if="run.errorMessage" class="mt-1 text-xs text-rose-700">{{ run.errorMessage }}</div>
                    </div>
                  </div>
                </div>

                <div class="rounded-2xl border border-black/5 p-3">
                  <div class="text-sm font-semibold text-stone-900">原始数据</div>
                  <pre class="mt-3 overflow-auto rounded-xl bg-[#111827] p-3 text-[11px] leading-6 text-slate-100">{{ JSON.stringify(selectedJob.raw, null, 2) }}</pre>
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
