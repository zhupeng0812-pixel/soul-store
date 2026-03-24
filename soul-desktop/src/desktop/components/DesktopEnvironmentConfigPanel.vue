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

interface CachedEnvironmentSnapshot {
  overview: DesktopRemoteEnvironmentOverview | null
  recipes: DesktopRemoteEnvironmentRecipe[]
  tasks: DesktopRemoteEnvironmentTask[]
}

let cachedEnvironmentWorkspaceSummaries: DesktopRemoteWorkspaceSummary[] | null = null
const cachedEnvironmentByInstanceId = new Map<string, CachedEnvironmentSnapshot>()

const props = defineProps<{
  cloudSession: DesktopCloudSession | null
  initialInstanceId?: string | null
  embedded?: boolean
  workspaceSummary?: DesktopRemoteWorkspaceSummary | null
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
const embeddedMode = computed(() => props.embedded === true)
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
  (
    embeddedMode.value
    && props.workspaceSummary
    && normalizeInstanceId(props.workspaceSummary.workspace.remoteInstanceId) === normalizeInstanceId(selectedInstanceId.value)
      ? props.workspaceSummary
      : null
  )
  || remoteWorkspaces.value.find(
    (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) === normalizeInstanceId(selectedInstanceId.value),
  ) || null,
)
const runningTaskCount = computed(
  () => tasks.value.filter((task) => task.status === 'pending' || task.status === 'running').length,
)
const capabilityCards = computed(() => {
  const capabilities = overview.value?.capabilities ?? []
  return capabilities.map((capability) => ({
    capability,
    recipes: recipes.value.filter((recipe) => recipe.capabilityKeys.includes(capability.key)),
  }))
})
const actionableCapabilityCards = computed(() =>
  capabilityCards.value
    .filter((card) => !isCapabilityReady(card.capability))
    .sort((left, right) => compareCapabilityCards(left, right)),
)
const readyCapabilityCards = computed(() =>
  capabilityCards.value
    .filter((card) => isCapabilityReady(card.capability))
    .sort((left, right) => left.capability.label.localeCompare(right.capability.label, 'zh-CN')),
)
const extraRecipes = computed(() => {
  const capabilityKeys = new Set((overview.value?.capabilities ?? []).map((capability) => capability.key))
  return recipes.value.filter((recipe) => !recipe.capabilityKeys.some((key) => capabilityKeys.has(key)))
})
const latestTaskByRecipeKey = computed(() => {
  const map = new Map<string, DesktopRemoteEnvironmentTask>()
  const orderedTasks = [...tasks.value].sort((left, right) => compareEnvironmentTasks(right, left))
  for (const task of orderedTasks) {
    if (!map.has(task.recipeKey)) {
      map.set(task.recipeKey, task)
    }
  }
  return map
})
const latestTaskByCapabilityKey = computed(() => {
  const map = new Map<string, DesktopRemoteEnvironmentTask>()
  const orderedTasks = [...tasks.value].sort((left, right) => compareEnvironmentTasks(right, left))
  for (const task of orderedTasks) {
    for (const key of task.capabilityKeys) {
      if (!map.has(key)) {
        map.set(key, task)
      }
    }
  }
  return map
})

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

function cloneEnvironmentOverview(value: DesktopRemoteEnvironmentOverview | null) {
  if (!value) return null
  return {
    ...value,
    availableBins: [...value.availableBins],
    availableEnv: [...value.availableEnv],
    capabilities: value.capabilities.map((item) => ({ ...item })),
    notes: [...value.notes],
  }
}

function cloneEnvironmentRecipes(items: DesktopRemoteEnvironmentRecipe[]) {
  return items.map((item) => ({
    ...item,
    capabilityKeys: [...item.capabilityKeys],
  }))
}

function cloneEnvironmentTasks(items: DesktopRemoteEnvironmentTask[]) {
  return items.map((item) => ({
    ...item,
    capabilityKeys: [...item.capabilityKeys],
    logs: [...item.logs],
  }))
}

function cloneRemoteWorkspaceSummaries(items: DesktopRemoteWorkspaceSummary[]) {
  return items.map((item) => ({
    ...item,
    workspace: { ...item.workspace },
  }))
}

function applyEnvironmentSnapshot(snapshot: CachedEnvironmentSnapshot | null) {
  overview.value = cloneEnvironmentOverview(snapshot?.overview || null)
  recipes.value = cloneEnvironmentRecipes(snapshot?.recipes || [])
  tasks.value = cloneEnvironmentTasks(snapshot?.tasks || [])
}

function persistEnvironmentSnapshot(instanceId: string) {
  cachedEnvironmentByInstanceId.set(instanceId, {
    overview: cloneEnvironmentOverview(overview.value),
    recipes: cloneEnvironmentRecipes(recipes.value),
    tasks: cloneEnvironmentTasks(tasks.value),
  })
}

function getCachedEnvironmentSnapshot(instanceId: string) {
  const cached = cachedEnvironmentByInstanceId.get(instanceId)
  if (!cached) return null
  return {
    overview: cloneEnvironmentOverview(cached.overview),
    recipes: cloneEnvironmentRecipes(cached.recipes),
    tasks: cloneEnvironmentTasks(cached.tasks),
  }
}

function stopTasksPolling() {
  if (tasksPollTimer !== null) {
    window.clearInterval(tasksPollTimer)
    tasksPollTimer = null
  }
}

function startTasksPolling() {
  stopTasksPolling()
}

function formatDateTime(value: string | null | undefined) {
  if (!value) return '未知'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN')
}

function environmentTaskTimestamp(task: DesktopRemoteEnvironmentTask) {
  return task.finishedAt || task.startedAt || task.createdAt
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

function normalizeCapabilityHealth(health: string | null | undefined) {
  return String(health || '').trim().toLowerCase()
}

function isCapabilityReady(capability: { installed: boolean; health: string }) {
  return capability.installed && normalizeCapabilityHealth(capability.health) === 'ready'
}

function capabilityHealthTagType(health: string | null | undefined) {
  const normalized = normalizeCapabilityHealth(health)
  if (normalized === 'ready') return 'success'
  if (normalized === 'missing') return 'warning'
  return 'default'
}

function capabilityHealthLabel(health: string | null | undefined) {
  const normalized = normalizeCapabilityHealth(health)
  if (!normalized || normalized === 'ready' || normalized === 'missing') return ''
  if (normalized === 'live_probe') return '实时探测'
  return normalized
}

function compareCapabilityCards(
  left: { capability: { label: string; health: string; installed: boolean }; recipes: DesktopRemoteEnvironmentRecipe[] },
  right: { capability: { label: string; health: string; installed: boolean }; recipes: DesktopRemoteEnvironmentRecipe[] },
) {
  const leftSupported = left.recipes.some((recipe) => recipe.supported)
  const rightSupported = right.recipes.some((recipe) => recipe.supported)
  if (leftSupported !== rightSupported) {
    return leftSupported ? -1 : 1
  }
  const leftHealth = normalizeCapabilityHealth(left.capability.health)
  const rightHealth = normalizeCapabilityHealth(right.capability.health)
  if (leftHealth !== rightHealth) {
    if (leftHealth === 'missing') return -1
    if (rightHealth === 'missing') return 1
  }
  return left.capability.label.localeCompare(right.capability.label, 'zh-CN')
}

function compareEnvironmentTasks(left: DesktopRemoteEnvironmentTask, right: DesktopRemoteEnvironmentTask) {
  const leftTime = new Date(environmentTaskTimestamp(left) || 0).getTime()
  const rightTime = new Date(environmentTaskTimestamp(right) || 0).getTime()
  return leftTime - rightTime
}

function latestRecipeTask(recipeKey: string) {
  return latestTaskByRecipeKey.value.get(recipeKey) ?? null
}

function latestCapabilityTask(capabilityKey: string) {
  return latestTaskByCapabilityKey.value.get(capabilityKey) ?? null
}

function shouldShowInstallButton(recipe: DesktopRemoteEnvironmentRecipe) {
  if (creatingRecipeKey.value === recipe.recipeKey) return false
  const task = latestRecipeTask(recipe.recipeKey)
  return !task || task.status === 'failed'
}

function taskStatusLabel(task: DesktopRemoteEnvironmentTask | null) {
  if (!task) return ''
  if (task.status === 'pending') return '已提交'
  if (task.status === 'running') return '运行中'
  if (task.status === 'failed') return '失败'
  if (task.status === 'succeeded') return '已完成'
  return task.status
}

function taskStatusCopy(task: DesktopRemoteEnvironmentTask | null) {
  if (!task) return ''
  if (task.status === 'pending') return `等待执行 · ${formatDateTime(environmentTaskTimestamp(task))}`
  if (task.status === 'running') return `正在执行 ${task.recipeLabel}`
  if (task.status === 'failed') return `最近失败 · ${formatDateTime(environmentTaskTimestamp(task))}`
  if (task.status === 'succeeded') return `最近完成 · ${formatDateTime(environmentTaskTimestamp(task))}`
  return formatDateTime(environmentTaskTimestamp(task))
}

function buildLoginRedirect() {
  if (embeddedMode.value && props.workspaceSummary?.workspace.workspaceId) {
    return `/desktop/workspaces/${props.workspaceSummary.workspace.workspaceId}/runtime`
  }
  return '/desktop/settings?section=runtime'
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
  options: { silent?: boolean; preserveSpinner?: boolean; force?: boolean } = {},
) {
  const normalizedInstanceId = normalizeInstanceId(instanceId)
  if (!normalizedInstanceId) {
    overview.value = null
    recipes.value = []
    tasks.value = []
    return
  }
  const cached = !options.force ? getCachedEnvironmentSnapshot(normalizedInstanceId) : null
  if (cached) {
    applyEnvironmentSnapshot(cached)
    loading.value = false
    reloading.value = false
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
    persistEnvironmentSnapshot(normalizedInstanceId)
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
  if (embeddedMode.value) {
    const nextInstanceId = normalizeInstanceId(props.initialInstanceId)
    remoteWorkspaces.value = props.workspaceSummary ? cloneRemoteWorkspaceSummaries([props.workspaceSummary]) : []
    selectedInstanceId.value = nextInstanceId
    if (nextInstanceId) {
      await loadEnvironmentData(nextInstanceId, { preserveSpinner: true })
    } else {
      overview.value = null
      recipes.value = []
      tasks.value = []
    }
    return
  }
  loading.value = true
  try {
    const workspaces = cachedEnvironmentWorkspaceSummaries
      ? cloneRemoteWorkspaceSummaries(cachedEnvironmentWorkspaceSummaries)
      : await desktopApi.cloud.listRemoteWorkspaces()
    cachedEnvironmentWorkspaceSummaries = cloneRemoteWorkspaceSummaries(workspaces)
    remoteWorkspaces.value = cloneRemoteWorkspaceSummaries(workspaces)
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
    await loadEnvironmentData(instanceId, { silent: true, preserveSpinner: true, force: true })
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
    const createdTask = await desktopApi.cloud.createRemoteEnvironmentTask(instanceId, {
      recipeKey: recipe.recipeKey,
      triggerSource: 'settings_panel',
    })
    tasks.value = [createdTask, ...tasks.value.filter((task) => task.id !== createdTask.id)]
    persistEnvironmentSnapshot(instanceId)
    await loadEnvironmentData(instanceId, { preserveSpinner: true, force: true })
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
  <section
    class="environment-panel flex h-full min-h-0 flex-col"
    :class="embeddedMode ? 'environment-panel--embedded' : 'desktop-panel-strong p-4'"
  >
    <div v-if="!embeddedMode" class="mb-3 flex flex-wrap items-start justify-between gap-3">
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
      <div v-if="!embeddedMode" class="grid gap-2.5 lg:grid-cols-[minmax(0,300px)_minmax(0,1fr)]">
        <div>
          <div class="mb-1 text-xs font-medium uppercase tracking-[0.18em] text-[var(--desktop-soft)]">目标实例</div>
          <NSelect
            v-model:value="selectedInstanceId"
            :options="workspaceOptions"
            placeholder="选择一个远程实例"
            clearable
          />
        </div>
        <div class="desktop-panel-muted px-3 py-2.5 text-sm leading-7 text-[var(--desktop-muted)]">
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

      <NSpin :show="loading" :class="embeddedMode ? 'flex h-full min-h-0 flex-1 flex-col' : 'mt-3 flex min-h-0 flex-1 flex-col'">
        <div v-if="overview" class="flex min-h-0 flex-1 flex-col gap-3">
          <div class="grid gap-2 xl:grid-cols-4 md:grid-cols-2">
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

          <div v-if="overview.notes.length" class="grid gap-1.5">
            <NAlert v-for="note in overview.notes" :key="note" type="warning" :show-icon="false">
              {{ note }}
            </NAlert>
          </div>

          <section class="desktop-panel-muted flex min-h-0 flex-col px-3 py-3">
            <div class="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div class="text-sm font-semibold text-[var(--desktop-text)]">能力与安装</div>
                <div class="mt-1 text-xs leading-6 text-[var(--desktop-soft)]">
                  超出的能力卡片会在模块内部滚动，避免运行时面板内容被截断。
                </div>
              </div>
              <div class="flex flex-wrap gap-2">
                <NTag size="small" :type="overview.supportsManagedInstall ? 'success' : 'warning'" :bordered="false">
                  {{ overview.supportsManagedInstall ? '可修复' : '仅诊断' }}
                </NTag>
                <NTag size="small" :bordered="false">{{ recipes.length }} 个动作</NTag>
              </div>
            </div>

            <div
              v-if="actionableCapabilityCards.length || readyCapabilityCards.length || extraRecipes.length"
              class="environment-capability-scroll mt-3 flex flex-col gap-4"
            >
              <div v-if="actionableCapabilityCards.length" class="environment-capability-group">
                <div class="environment-capability-group-header">
                  <div class="environment-capability-group-title">待处理能力</div>
                  <NTag size="small" type="warning" :bordered="false">{{ actionableCapabilityCards.length }}</NTag>
                </div>
                <div class="environment-capability-grid environment-capability-grid--actionable">
                  <article
                    v-for="card in actionableCapabilityCards"
                    :key="card.capability.key"
                    class="environment-capability-card environment-capability-card--action"
                  >
                    <div class="flex items-start justify-between gap-2">
                      <div class="min-w-0 flex-1">
                        <div class="text-sm font-medium text-[var(--desktop-text)]">{{ card.capability.label }}</div>
                        <div class="mt-2 flex flex-wrap items-center gap-2">
                          <NTag size="small" :type="capabilityTagType(card.capability.installed)" :bordered="false">
                            {{ card.capability.installed ? '已安装' : '缺失' }}
                          </NTag>
                          <NTag
                            v-if="capabilityHealthLabel(card.capability.health)"
                            size="small"
                            :type="capabilityHealthTagType(card.capability.health)"
                            :bordered="false"
                          >
                            {{ capabilityHealthLabel(card.capability.health) }}
                          </NTag>
                        </div>
                      </div>
                    </div>
                    <div class="mt-2 text-xs leading-6 text-[var(--desktop-text)]">
                      {{ card.capability.version || card.capability.source || '未发现版本信息' }}
                    </div>
                    <div class="environment-capability-meta mt-1">
                      <span class="environment-chip">{{ card.capability.key }}</span>
                      <span v-if="card.capability.source">{{ card.capability.source }}</span>
                    </div>

                    <div v-if="card.recipes.length" class="mt-3 flex flex-col gap-2">
                      <article v-for="recipe in card.recipes" :key="recipe.recipeKey" class="environment-inline-recipe">
                        <div class="flex flex-wrap items-start justify-between gap-3">
                          <div class="min-w-0 flex-1">
                            <div class="flex flex-wrap items-center gap-2">
                              <div class="text-xs font-semibold text-[var(--desktop-text)]">{{ recipe.label }}</div>
                              <NTag size="small" :type="recipe.supported ? 'success' : 'warning'" :bordered="false">
                                {{ recipe.supported ? '可执行' : '当前不可用' }}
                              </NTag>
                            </div>
                            <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">{{ recipe.description }}</div>
                            <div class="mt-2 flex flex-wrap gap-2 text-[11px] text-[var(--desktop-soft)]">
                              <span
                                v-for="key in recipe.capabilityKeys.filter((key) => key !== card.capability.key)"
                                :key="`${recipe.recipeKey}-${key}`"
                                class="environment-chip"
                              >
                                {{ key }}
                              </span>
                              <span v-if="recipe.requiresRestart" class="environment-chip">执行后需重启</span>
                              <span v-if="recipe.requiresRebuild" class="environment-chip">实例重建后可能失效</span>
                              <span v-if="!recipe.requiresRestart && !recipe.requiresRebuild" class="environment-chip">即时生效</span>
                            </div>
                            <div
                              v-if="recipe.unavailableReason"
                              class="environment-inline-note environment-inline-note--warning mt-2"
                            >
                              {{ recipe.unavailableReason }}
                            </div>
                            <div
                              v-if="creatingRecipeKey === recipe.recipeKey || latestRecipeTask(recipe.recipeKey)"
                              class="environment-task-inline mt-2"
                            >
                              <div class="flex flex-wrap items-center gap-2">
                                <NTag
                                  size="small"
                                  :type="creatingRecipeKey === recipe.recipeKey ? 'info' : statusTagType(latestRecipeTask(recipe.recipeKey)?.status || '')"
                                  :bordered="false"
                                >
                                  {{ creatingRecipeKey === recipe.recipeKey ? '提交中' : taskStatusLabel(latestRecipeTask(recipe.recipeKey)) }}
                                </NTag>
                                <span class="text-xs text-[var(--desktop-muted)]">
                                  {{
                                    creatingRecipeKey === recipe.recipeKey
                                      ? '正在创建安装任务'
                                      : taskStatusCopy(latestRecipeTask(recipe.recipeKey))
                                  }}
                                </span>
                              </div>
                              <div
                                v-if="latestRecipeTask(recipe.recipeKey)?.error"
                                class="environment-inline-note environment-inline-note--error mt-2"
                              >
                                {{ latestRecipeTask(recipe.recipeKey)?.error }}
                              </div>
                              <details
                                v-if="latestRecipeTask(recipe.recipeKey)?.status === 'failed' && latestRecipeTask(recipe.recipeKey)?.logs.length"
                                class="mt-2 environment-task-logs"
                              >
                                <summary>查看日志（{{ latestRecipeTask(recipe.recipeKey)?.logs.length }} 行）</summary>
                                <pre>{{ latestRecipeTask(recipe.recipeKey)?.logs.slice(-20).join('\n') }}</pre>
                              </details>
                            </div>
                          </div>
                          <NButton
                            v-if="shouldShowInstallButton(recipe)"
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
                    <div v-else class="mt-3 text-xs leading-6 text-[var(--desktop-soft)]">
                      当前没有可用的受控安装动作。
                    </div>
                  </article>
                </div>
              </div>

              <div v-if="readyCapabilityCards.length" class="environment-capability-group">
                <div class="environment-capability-group-header">
                  <div class="environment-capability-group-title">已就绪能力</div>
                  <NTag size="small" type="success" :bordered="false">{{ readyCapabilityCards.length }}</NTag>
                </div>
                <div class="environment-capability-grid environment-capability-grid--ready">
                  <article
                    v-for="card in readyCapabilityCards"
                    :key="card.capability.key"
                    class="environment-capability-card environment-capability-card--compact"
                  >
                    <div class="flex items-start justify-between gap-2">
                      <div class="min-w-0 flex-1">
                        <div class="text-sm font-medium text-[var(--desktop-text)]">{{ card.capability.label }}</div>
                        <div class="mt-2 flex flex-wrap items-center gap-2">
                          <NTag size="small" type="success" :bordered="false">已就绪</NTag>
                        </div>
                      </div>
                    </div>
                    <div class="mt-2 text-xs leading-6 text-[var(--desktop-text)]">
                      {{ card.capability.version || card.capability.source || '已安装' }}
                    </div>
                    <div class="environment-capability-meta mt-1">
                      <span class="environment-chip">{{ card.capability.key }}</span>
                      <span v-if="card.capability.source">{{ card.capability.source }}</span>
                    </div>
                    <div
                      v-if="latestCapabilityTask(card.capability.key)?.status === 'succeeded'"
                      class="environment-task-inline mt-2"
                    >
                      <div class="flex flex-wrap items-center gap-2">
                        <NTag size="small" type="success" :bordered="false">最近完成</NTag>
                        <span class="text-xs text-[var(--desktop-muted)]">
                          {{ taskStatusCopy(latestCapabilityTask(card.capability.key)) }}
                        </span>
                      </div>
                    </div>
                  </article>
                </div>
              </div>

              <div v-if="extraRecipes.length" class="environment-capability-group">
                <div class="environment-capability-group-header">
                  <div class="environment-capability-group-title">组合动作</div>
                  <NTag size="small" :bordered="false">{{ extraRecipes.length }}</NTag>
                </div>
                <div class="environment-capability-grid environment-capability-grid--recipes">
                  <article
                    v-for="recipe in extraRecipes"
                    :key="recipe.recipeKey"
                    class="environment-capability-card environment-capability-card--action"
                  >
                    <div class="flex items-center justify-between gap-2">
                      <div class="text-sm font-medium text-[var(--desktop-text)]">{{ recipe.label }}</div>
                      <NTag size="small" :type="recipe.supported ? 'success' : 'warning'" :bordered="false">
                        {{ recipe.supported ? '可执行' : '当前不可用' }}
                      </NTag>
                    </div>
                    <div class="mt-2 text-xs leading-6 text-[var(--desktop-muted)]">{{ recipe.description }}</div>
                    <div class="mt-2 flex flex-wrap gap-2 text-[11px] text-[var(--desktop-soft)]">
                      <span v-for="key in recipe.capabilityKeys" :key="`${recipe.recipeKey}-${key}`" class="environment-chip">{{ key }}</span>
                      <span v-if="recipe.requiresRestart" class="environment-chip">执行后需重启</span>
                      <span v-if="recipe.requiresRebuild" class="environment-chip">实例重建后可能失效</span>
                      <span v-if="!recipe.requiresRestart && !recipe.requiresRebuild" class="environment-chip">即时生效</span>
                    </div>
                    <div
                      v-if="recipe.unavailableReason"
                      class="environment-inline-note environment-inline-note--warning mt-2"
                    >
                      {{ recipe.unavailableReason }}
                    </div>
                    <div
                      v-if="creatingRecipeKey === recipe.recipeKey || latestRecipeTask(recipe.recipeKey)"
                      class="environment-task-inline mt-2"
                    >
                      <div class="flex flex-wrap items-center gap-2">
                        <NTag
                          size="small"
                          :type="creatingRecipeKey === recipe.recipeKey ? 'info' : statusTagType(latestRecipeTask(recipe.recipeKey)?.status || '')"
                          :bordered="false"
                        >
                          {{ creatingRecipeKey === recipe.recipeKey ? '提交中' : taskStatusLabel(latestRecipeTask(recipe.recipeKey)) }}
                        </NTag>
                        <span class="text-xs text-[var(--desktop-muted)]">
                          {{
                            creatingRecipeKey === recipe.recipeKey
                              ? '正在创建安装任务'
                              : taskStatusCopy(latestRecipeTask(recipe.recipeKey))
                          }}
                        </span>
                      </div>
                      <div
                        v-if="latestRecipeTask(recipe.recipeKey)?.error"
                        class="environment-inline-note environment-inline-note--error mt-2"
                      >
                        {{ latestRecipeTask(recipe.recipeKey)?.error }}
                      </div>
                      <details
                        v-if="latestRecipeTask(recipe.recipeKey)?.status === 'failed' && latestRecipeTask(recipe.recipeKey)?.logs.length"
                        class="mt-2 environment-task-logs"
                      >
                        <summary>查看日志（{{ latestRecipeTask(recipe.recipeKey)?.logs.length }} 行）</summary>
                        <pre>{{ latestRecipeTask(recipe.recipeKey)?.logs.slice(-20).join('\n') }}</pre>
                      </details>
                    </div>
                    <div v-if="shouldShowInstallButton(recipe)" class="mt-3 flex justify-end">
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
              </div>
            </div>

            <NEmpty
              v-else
              class="mt-6"
              description="当前实例还没有可展示的环境能力或受控安装动作。"
            />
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

.environment-panel--embedded {
  height: 100%;
  overflow: hidden;
}

.environment-panel--embedded .desktop-panel-muted {
  border: 0 !important;
  background: transparent !important;
  padding: 0 !important;
}

.environment-panel--embedded .environment-metric-card,
.environment-panel--embedded .environment-capability-card,
.environment-panel--embedded .environment-task-card {
  border-color: color-mix(in srgb, var(--desktop-border-strong) 72%, transparent);
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 84%, var(--desktop-border-strong) 16%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-border-strong) 78%, transparent);
}

.environment-panel--embedded .environment-chip {
  border-color: color-mix(in srgb, var(--desktop-border-strong) 66%, transparent);
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 78%, var(--desktop-border-strong) 22%);
}

.environment-metric-card {
  border: 1px solid var(--desktop-chip-border);
  border-radius: 12px;
  background: var(--desktop-panel);
  padding: 10px 12px;
}

.environment-metric-label {
  font-size: 11px;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.environment-metric-value {
  margin-top: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--desktop-text);
}

.environment-metric-hint {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--desktop-muted);
}

.environment-capability-group {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.environment-capability-scroll {
  flex: 1 1 auto;
  min-height: 0;
  max-height: min(56vh, 560px);
  overflow: auto;
  padding-right: 4px;
}

.environment-panel--embedded .environment-capability-scroll {
  max-height: none;
}

:deep(.n-spin-container) {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow: hidden;
  flex-direction: column;
}

:deep(.n-spin-content) {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow: hidden;
  flex-direction: column;
}

.environment-capability-scroll::-webkit-scrollbar {
  width: 8px;
}

.environment-capability-scroll::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: color-mix(in srgb, var(--desktop-soft) 24%, transparent 76%);
}

.environment-capability-scroll::-webkit-scrollbar-track {
  background: transparent;
}

.environment-capability-group-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.environment-capability-group-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--desktop-text);
}

.environment-capability-grid {
  display: grid;
  gap: 8px;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
}

.environment-capability-grid--ready {
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
}

.environment-capability-grid--recipes {
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
}

.environment-capability-card {
  border: 1px solid var(--desktop-chip-border);
  border-radius: 12px;
  background: var(--desktop-panel);
  padding: 10px 12px;
}

.environment-capability-card--action {
  display: flex;
  min-height: 0;
  flex-direction: column;
}

.environment-capability-card--compact {
  min-height: 0;
}

.environment-capability-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--desktop-soft);
}

.environment-inline-recipe {
  border-radius: 10px;
  border: 1px solid color-mix(in srgb, var(--desktop-border-strong) 72%, transparent);
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 78%, var(--desktop-border-strong) 22%);
  padding: 10px;
}

.environment-task-inline {
  font-size: 12px;
  line-height: 1.6;
}

.environment-inline-note {
  border-radius: 10px;
  border: 1px solid transparent;
  padding: 8px 12px;
  font-size: 12px;
  line-height: 1.6;
}

.environment-inline-note--warning {
  border-color: color-mix(in srgb, #f59e0b 34%, var(--desktop-border-strong));
  background: color-mix(in srgb, #f59e0b 12%, var(--desktop-panel-muted-bg));
  color: color-mix(in srgb, #fde68a 72%, var(--desktop-text) 28%);
}

.environment-inline-note--error {
  border-color: color-mix(in srgb, #ef4444 34%, var(--desktop-border-strong));
  background: color-mix(in srgb, #ef4444 12%, var(--desktop-panel-muted-bg));
  color: color-mix(in srgb, #fecaca 72%, var(--desktop-text) 28%);
}

.environment-chip {
  border-radius: 999px;
  background: var(--desktop-chip-bg);
  border: 1px solid var(--desktop-chip-border);
  padding: 2px 8px;
  font-size: 11px;
}

.environment-task-logs summary {
  cursor: pointer;
  font-size: 12px;
  color: var(--desktop-soft);
}

.environment-task-logs pre {
  margin-top: 8px;
  overflow: auto;
  border-radius: 10px;
  background: rgba(15, 23, 42, 0.94);
  color: #e2e8f0;
  padding: 10px;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
