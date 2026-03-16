<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NButton, NEmpty, NSelect, NSpin, NTag, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { desktopFeedbackCopy, resolveDesktopFeedbackMessage } from '../copy/feedback'
import type {
  DesktopCloudSession,
  DesktopRemoteEnvironmentOverview,
  DesktopRemoteEnvironmentRecipe,
  DesktopRemoteEnvironmentTask,
  DesktopRemoteWorkspaceSummary,
} from '../types'

const props = defineProps<{
  cloudSession: DesktopCloudSession | null
  initialInstanceId?: string | null
}>()

const router = useRouter()
const message = useMessage()
const settingsFeedback = desktopFeedbackCopy.settings

const loading = ref(false)
const reloading = ref(false)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const selectedInstanceId = ref('')
const overview = ref<DesktopRemoteEnvironmentOverview | null>(null)
const recipes = ref<DesktopRemoteEnvironmentRecipe[]>([])
const tasks = ref<DesktopRemoteEnvironmentTask[]>([])
const creatingRecipeKey = ref<string | null>(null)

let tasksPollTimer: ReturnType<typeof window.setInterval> | null = null

const isLoggedIn = computed(() => Boolean(props.cloudSession?.loggedIn))
const hasSelection = computed(() => Boolean(normalizeInstanceId(selectedInstanceId.value)))
const workspaceOptions = computed(() =>
  remoteWorkspaces.value
    .filter((summary) => normalizeInstanceId(summary.workspace.remoteInstanceId))
    .map((summary) => ({
      label: summary.workspace.name,
      value: normalizeInstanceId(summary.workspace.remoteInstanceId),
    })),
)
const selectedWorkspaceSummary = computed(() =>
  remoteWorkspaces.value.find(
    (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) === normalizeInstanceId(selectedInstanceId.value),
  ) || null,
)
const runningTaskCount = computed(
  () => tasks.value.filter((task) => task.status === 'pending' || task.status === 'running').length,
)

function normalizeInstanceId(value: string | null | undefined) {
  return String(value || '')
    .trim()
    .replace(/^urn:uuid:/i, '')
    .replace(/^\$+/, '')
}

function pickDefaultInstanceId(items: DesktopRemoteWorkspaceSummary[]) {
  const requested = normalizeInstanceId(props.initialInstanceId)
  if (requested) {
    const matched = items.find(
      (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) === requested,
    )
    if (matched) return requested
  }
  const current = normalizeInstanceId(selectedInstanceId.value)
  if (current) {
    const matched = items.find(
      (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) === current,
    )
    if (matched) return current
  }
  const primary = items.find(
    (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) && summary.workspace.primary,
  )
  if (primary) return normalizeInstanceId(primary.workspace.remoteInstanceId)
  return normalizeInstanceId(items[0]?.workspace.remoteInstanceId)
}

function resetState() {
  remoteWorkspaces.value = []
  selectedInstanceId.value = normalizeInstanceId(props.initialInstanceId)
  overview.value = null
  recipes.value = []
  tasks.value = []
  creatingRecipeKey.value = null
}

function stopTasksPolling() {
  if (tasksPollTimer !== null) {
    window.clearInterval(tasksPollTimer)
    tasksPollTimer = null
  }
}

function startTasksPolling() {
  stopTasksPolling()
  const instanceId = normalizeInstanceId(selectedInstanceId.value)
  if (!instanceId || runningTaskCount.value === 0) return
  tasksPollTimer = window.setInterval(() => {
    void loadEnvironmentData(instanceId, { silent: true, preserveSpinner: true }).catch(() => {})
  }, 5000)
}

function formatDateTime(value: string | null | undefined) {
  if (!value) return '未知'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN')
}

function statusTagType(status: string) {
  if (status === 'succeeded') return 'success'
  if (status === 'failed') return 'error'
  if (status === 'running') return 'info'
  if (status === 'pending') return 'warning'
  return 'default'
}

function capabilityTagType(installed: boolean) {
  return installed ? 'success' : 'warning'
}

function buildLoginRedirect() {
  const query = new URLSearchParams({ section: 'environment' })
  const instanceId = normalizeInstanceId(selectedInstanceId.value || props.initialInstanceId)
  if (instanceId) query.set('instanceId', instanceId)
  return `/desktop/settings?${query.toString()}`
}

function isLegacyEnvironmentBridgeError(detail: string) {
  return (
    detail.includes('桌面应用桥接已更新，请完全关闭并重新打开 desktop 后再试') ||
    detail.includes('cloudManager.getRemoteEnvironmentOverview is not a function') ||
    detail.includes('cloudManager.listRemoteEnvironmentRecipes is not a function') ||
    detail.includes('cloudManager.listRemoteEnvironmentTasks is not a function') ||
    detail.includes('cloudManager.createRemoteEnvironmentTask is not a function') ||
    detail.includes('cloudManager.getRemoteEnvironmentTask is not a function')
  )
}

function showEnvironmentError(error: unknown, fallback: string) {
  const detail = resolveDesktopFeedbackMessage(error, fallback)
  if (isLegacyEnvironmentBridgeError(detail)) {
    message.error(settingsFeedback.legacyElectron)
    return
  }
  message.error(detail)
}

async function loadEnvironmentData(
  instanceId: string,
  options: { silent?: boolean; preserveSpinner?: boolean } = {},
) {
  const normalizedInstanceId = normalizeInstanceId(instanceId)
  if (!normalizedInstanceId) {
    overview.value = null
    recipes.value = []
    tasks.value = []
    return
  }
  if (!options.silent) {
    loading.value = true
  } else if (!options.preserveSpinner) {
    reloading.value = true
  }
  try {
    const [nextOverview, nextRecipes, nextTasks] = await Promise.all([
      desktopApi.cloud.getRemoteEnvironmentOverview(normalizedInstanceId),
      desktopApi.cloud.listRemoteEnvironmentRecipes(normalizedInstanceId),
      desktopApi.cloud.listRemoteEnvironmentTasks(normalizedInstanceId),
    ])
    if (normalizeInstanceId(selectedInstanceId.value) !== normalizedInstanceId) return
    overview.value = nextOverview
    recipes.value = nextRecipes
    tasks.value = nextTasks
  } finally {
    loading.value = false
    reloading.value = false
  }
}

async function load() {
  if (!isLoggedIn.value) {
    resetState()
    return
  }
  loading.value = true
  try {
    const workspaces = await desktopApi.cloud.listRemoteWorkspaces()
    remoteWorkspaces.value = workspaces
    const nextInstanceId = pickDefaultInstanceId(workspaces)
    selectedInstanceId.value = nextInstanceId
    if (nextInstanceId) {
      await loadEnvironmentData(nextInstanceId, { preserveSpinner: true })
    } else {
      overview.value = null
      recipes.value = []
      tasks.value = []
    }
  } catch (error) {
    showEnvironmentError(error, settingsFeedback.environmentLoadFailed)
  } finally {
    loading.value = false
  }
}

async function refreshCurrent() {
  const instanceId = normalizeInstanceId(selectedInstanceId.value)
  if (!instanceId) return
  reloading.value = true
  try {
    await loadEnvironmentData(instanceId, { silent: true, preserveSpinner: true })
    message.success(settingsFeedback.environmentRefreshed)
  } catch (error) {
    showEnvironmentError(error, settingsFeedback.environmentRefreshFailed)
  } finally {
    reloading.value = false
  }
}

async function installRecipe(recipe: DesktopRemoteEnvironmentRecipe) {
  const instanceId = normalizeInstanceId(selectedInstanceId.value)
  if (!instanceId) return
  creatingRecipeKey.value = recipe.recipeKey
  try {
    await desktopApi.cloud.createRemoteEnvironmentTask(instanceId, {
      recipeKey: recipe.recipeKey,
      triggerSource: 'settings_panel',
    })
    await loadEnvironmentData(instanceId, { preserveSpinner: true })
    message.success(settingsFeedback.environmentTaskCreated(recipe.label))
  } catch (error) {
    showEnvironmentError(error, settingsFeedback.environmentTaskCreateFailed)
  } finally {
    creatingRecipeKey.value = null
  }
}

watch(
  () => props.initialInstanceId,
  (value) => {
    const normalized = normalizeInstanceId(value)
    if (!normalized || normalized === normalizeInstanceId(selectedInstanceId.value)) return
    selectedInstanceId.value = normalized
    if (isLoggedIn.value) {
      void loadEnvironmentData(normalized).catch((error) => {
        showEnvironmentError(error, settingsFeedback.environmentLoadFailed)
      })
    }
  },
)

watch(selectedInstanceId, (value, oldValue) => {
  const normalized = normalizeInstanceId(value)
  if (!isLoggedIn.value || normalized === normalizeInstanceId(oldValue)) return
  if (!normalized) {
    overview.value = null
    recipes.value = []
    tasks.value = []
    return
  }
  void loadEnvironmentData(normalized).catch((error) => {
    showEnvironmentError(error, settingsFeedback.environmentLoadFailed)
  })
})

watch(
  () => props.cloudSession?.loggedIn,
  (loggedIn) => {
    if (loggedIn) {
      void load()
    } else {
      stopTasksPolling()
      resetState()
    }
  },
)

watch(runningTaskCount, () => {
  startTasksPolling()
})

onMounted(() => {
  selectedInstanceId.value = normalizeInstanceId(props.initialInstanceId)
  if (isLoggedIn.value) {
    void load()
  }
})

onBeforeUnmount(() => {
  stopTasksPolling()
})
</script>

<template>
  <section class="desktop-panel-strong environment-panel flex min-h-0 flex-col p-5">
    <div class="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div>
        <div class="desktop-section-title">环境配置</div>
        <div class="desktop-section-copy mt-0.5">
          通过 Core 代执行受控安装任务，补齐 skill 缺失的运行依赖，不向 agent 直接开放 sudo。
        </div>
      </div>
      <div class="flex flex-wrap gap-2">
        <NButton size="small" tertiary :disabled="!isLoggedIn" :loading="reloading" @click="refreshCurrent">
          刷新环境
        </NButton>
      </div>
    </div>

    <template v-if="!isLoggedIn">
      <NEmpty description="登录云端账号后，才能查看实例环境并发起受控安装。" class="mt-10">
        <template #extra>
          <NButton
            type="primary"
            strong
            @click="router.push({ path: '/desktop/login', query: { redirect: buildLoginRedirect() } })"
          >
            前往登录
          </NButton>
        </template>
      </NEmpty>
    </template>

    <template v-else>
      <div class="grid gap-3 lg:grid-cols-[minmax(0,320px)_minmax(0,1fr)]">
        <div>
          <div class="mb-1 text-xs font-medium uppercase tracking-[0.18em] text-[var(--desktop-soft)]">目标实例</div>
          <NSelect
            v-model:value="selectedInstanceId"
            :options="workspaceOptions"
            placeholder="选择一个远程实例"
            clearable
          />
        </div>
        <div class="desktop-panel-muted px-4 py-3 text-sm leading-7 text-[var(--desktop-muted)]">
          <div class="flex flex-wrap items-center gap-2">
            <span class="font-medium text-[var(--desktop-text)]">
              {{ selectedWorkspaceSummary?.workspace.name || overview?.instanceName || '未选择实例' }}
            </span>
            <NTag v-if="overview?.supportsManagedInstall" size="small" type="success" :bordered="false">可受控安装</NTag>
            <NTag v-else size="small" type="warning" :bordered="false">仅诊断</NTag>
            <NTag v-if="overview?.packageManager" size="small" :bordered="false">{{ overview.packageManager }}</NTag>
            <NTag v-if="overview?.platformOs" size="small" :bordered="false">{{ overview.platformOs }}</NTag>
          </div>
          <div class="mt-1 text-xs leading-6 text-[var(--desktop-soft)]">
            当前实现只支持白名单 recipe，并且默认针对 apt 系容器进行受控安装。
          </div>
        </div>
      </div>

      <NEmpty v-if="!hasSelection && !loading" class="mt-10" description="先选择一个远程实例，再查看环境详情。" />

      <NSpin :show="loading" class="mt-4 min-h-0 flex-1">
        <div v-if="overview" class="flex min-h-0 flex-col gap-4">
          <div class="grid gap-3 xl:grid-cols-4 md:grid-cols-2">
            <div class="environment-metric-card">
              <div class="environment-metric-label">运行时</div>
              <div class="environment-metric-value">{{ overview.runtimeType }}</div>
              <div class="environment-metric-hint">{{ overview.persistenceMode === 'runtime_only' ? '运行中容器' : overview.persistenceMode }}</div>
            </div>
            <div class="environment-metric-card">
              <div class="environment-metric-label">探测状态</div>
              <div class="environment-metric-value">{{ overview.liveProbeOk ? '实时探测成功' : '回退缓存状态' }}</div>
              <div class="environment-metric-hint">最近变更 {{ formatDateTime(overview.lastEnvironmentChangeAt) }}</div>
            </div>
            <div class="environment-metric-card">
              <div class="environment-metric-label">已识别二进制</div>
              <div class="environment-metric-value">{{ overview.availableBins.length }}</div>
              <div class="environment-metric-hint">{{ overview.availableBins.slice(0, 6).join(' · ') || '暂无' }}</div>
            </div>
            <div class="environment-metric-card">
              <div class="environment-metric-label">安装任务</div>
              <div class="environment-metric-value">{{ tasks.length }}</div>
              <div class="environment-metric-hint">运行中 {{ runningTaskCount }}</div>
            </div>
          </div>

          <div v-if="overview.notes.length" class="grid gap-2">
            <NAlert v-for="note in overview.notes" :key="note" type="warning" :show-icon="false">
              {{ note }}
            </NAlert>
          </div>

          <div class="grid gap-4 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
            <section class="desktop-panel-muted flex min-h-0 flex-col px-4 py-4">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <div class="text-sm font-semibold text-[var(--desktop-text)]">能力概览</div>
                  <div class="mt-1 text-xs leading-6 text-[var(--desktop-soft)]">
                    这些能力来自实例缓存和实时探测的合并结果。
                  </div>
                </div>
                <NTag size="small" :type="overview.supportsManagedInstall ? 'success' : 'warning'" :bordered="false">
                  {{ overview.supportsManagedInstall ? '可修复' : '仅诊断' }}
                </NTag>
              </div>
              <div class="environment-capability-grid mt-4">
                <article v-for="capability in overview.capabilities" :key="capability.key" class="environment-capability-card">
                  <div class="flex items-center justify-between gap-2">
                    <div class="text-sm font-medium text-[var(--desktop-text)]">{{ capability.label }}</div>
                    <NTag size="small" :type="capabilityTagType(capability.installed)" :bordered="false">
                      {{ capability.installed ? '已安装' : '缺失' }}
                    </NTag>
                  </div>
                  <div class="mt-2 text-xs leading-6 text-[var(--desktop-soft)]">
                    {{ capability.version || capability.source || '未发现版本信息' }}
                  </div>
                  <div class="mt-1 text-[11px] uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                    {{ capability.key }}
                  </div>
                </article>
              </div>
            </section>

            <section class="desktop-panel-muted flex min-h-0 flex-col px-4 py-4">
              <div class="flex items-center justify-between gap-2">
                <div>
                  <div class="text-sm font-semibold text-[var(--desktop-text)]">受控安装动作</div>
                  <div class="mt-1 text-xs leading-6 text-[var(--desktop-soft)]">
                    所有动作都通过 Core 在远端宿主上执行，不对 agent 暴露 root 能力。
                  </div>
                </div>
                <NTag size="small" :bordered="false">{{ recipes.length }} 个 recipe</NTag>
              </div>
              <div class="mt-4 flex min-h-0 flex-col gap-3">
                <article v-for="recipe in recipes" :key="recipe.recipeKey" class="environment-recipe-card">
                  <div class="flex flex-wrap items-start justify-between gap-3">
                    <div class="min-w-0 flex-1">
                      <div class="flex flex-wrap items-center gap-2">
                        <div class="text-sm font-semibold text-[var(--desktop-text)]">{{ recipe.label }}</div>
                        <NTag size="small" :type="recipe.supported ? 'success' : 'warning'" :bordered="false">
                          {{ recipe.supported ? '可执行' : '当前不可用' }}
                        </NTag>
                      </div>
                      <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">{{ recipe.description }}</div>
                      <div class="mt-2 flex flex-wrap gap-2 text-[11px] text-[var(--desktop-soft)]">
                        <span v-for="key in recipe.capabilityKeys" :key="key" class="environment-chip">{{ key }}</span>
                        <span class="environment-chip">{{ recipe.requiresRebuild ? '实例重建后可能失效' : '即时生效' }}</span>
                      </div>
                      <div v-if="recipe.unavailableReason" class="mt-2 rounded-2xl bg-amber-50 px-3 py-2 text-xs leading-6 text-amber-900">
                        {{ recipe.unavailableReason }}
                      </div>
                    </div>
                    <NButton
                      size="small"
                      type="primary"
                      strong
                      :disabled="!recipe.supported"
                      :loading="creatingRecipeKey === recipe.recipeKey"
                      @click="installRecipe(recipe)"
                    >
                      安装
                    </NButton>
                  </div>
                </article>
              </div>
            </section>
          </div>

          <section class="desktop-panel-muted flex min-h-0 flex-col px-4 py-4">
            <div class="flex items-center justify-between gap-2">
              <div>
                <div class="text-sm font-semibold text-[var(--desktop-text)]">安装任务</div>
                <div class="mt-1 text-xs leading-6 text-[var(--desktop-soft)]">
                  最近的环境变更任务会保留在这里，便于确认执行进度和失败日志。
                </div>
              </div>
              <NTag size="small" :type="runningTaskCount ? 'info' : 'default'" :bordered="false">
                运行中 {{ runningTaskCount }}
              </NTag>
            </div>

            <NEmpty v-if="tasks.length === 0" class="mt-8" description="当前实例还没有环境安装任务。" />

            <div v-else class="mt-4 flex flex-col gap-3">
              <article v-for="task in tasks" :key="task.id" class="environment-task-card">
                <div class="flex flex-wrap items-start justify-between gap-3">
                  <div class="min-w-0 flex-1">
                    <div class="flex flex-wrap items-center gap-2">
                      <div class="text-sm font-semibold text-[var(--desktop-text)]">{{ task.recipeLabel }}</div>
                      <NTag size="small" :type="statusTagType(task.status)" :bordered="false">{{ task.status }}</NTag>
                      <NTag v-if="task.requiresRebuild" size="small" type="warning" :bordered="false">可能需重建</NTag>
                    </div>
                    <div class="mt-1 flex flex-wrap gap-3 text-xs text-[var(--desktop-soft)]">
                      <span>创建于 {{ formatDateTime(task.createdAt) }}</span>
                      <span v-if="task.startedAt">开始于 {{ formatDateTime(task.startedAt) }}</span>
                      <span v-if="task.finishedAt">结束于 {{ formatDateTime(task.finishedAt) }}</span>
                    </div>
                    <div v-if="task.error" class="mt-2 rounded-2xl bg-rose-50 px-3 py-2 text-xs leading-6 text-rose-900">
                      {{ task.error }}
                    </div>
                    <details v-if="task.logs.length" class="mt-3 environment-task-logs">
                      <summary>查看日志（{{ task.logs.length }} 行）</summary>
                      <pre>{{ task.logs.slice(-20).join('\n') }}</pre>
                    </details>
                  </div>
                </div>
              </article>
            </div>
          </section>
        </div>
      </NSpin>
    </template>
  </section>
</template>

<style scoped>
.environment-panel {
  overflow: hidden;
}

.environment-metric-card {
  border: 1px solid var(--desktop-chip-border);
  border-radius: 22px;
  background: var(--desktop-panel-soft);
  padding: 16px 18px;
}

.environment-metric-label {
  font-size: 11px;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.environment-metric-value {
  margin-top: 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--desktop-text);
}

.environment-metric-hint {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--desktop-muted);
}

.environment-capability-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
}

.environment-capability-card,
.environment-recipe-card,
.environment-task-card {
  border: 1px solid var(--desktop-chip-border);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.72);
  padding: 14px 16px;
}

.environment-chip {
  border-radius: 999px;
  background: var(--desktop-chip-bg);
  border: 1px solid var(--desktop-chip-border);
  padding: 3px 9px;
}

.environment-task-logs summary {
  cursor: pointer;
  font-size: 12px;
  color: var(--desktop-soft);
}

.environment-task-logs pre {
  margin-top: 10px;
  overflow: auto;
  border-radius: 16px;
  background: rgba(15, 23, 42, 0.94);
  color: #e2e8f0;
  padding: 12px;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
