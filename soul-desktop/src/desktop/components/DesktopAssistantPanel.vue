<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
  NEmpty,
  NInput,
  NModal,
  NScrollbar,
  NSelect,
  NSpace,
  NTabPane,
  NTabs,
  NTag,
  useMessage,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type {
  DesktopArtifact,
  DesktopFileEntry,
  DesktopMessage,
  DesktopRun,
  DesktopRuntimeEvent,
  DesktopSession,
  DesktopSessionMode,
  DesktopSensitiveAction,
  DesktopSettings,
  DesktopWorkspace,
} from '../types'
import { buildModelOptions, getFirstAvailableModelId, resolveModelConfig } from '../utils/model-catalog'
import { deriveRunState } from '../utils/runtime-state.mjs'
import { useDesktopWorkspaceContext } from '../workspace/context'
import DesktopConfirmModal from './DesktopConfirmModal.vue'

const props = defineProps<{
  workspace: DesktopWorkspace | null
  currentEntry?: DesktopFileEntry | null
  initialSessionId?: string | null
}>()

const emit = defineEmits<{
  (e: 'artifactSaved'): void
  (e: 'sessionChanged', sessionId: string | null): void
  (e: 'openFile', relativePath: string): void
}>()

const context = useDesktopWorkspaceContext()
const message = useMessage()
const DEFAULT_COLLABORATE_SIDEBAR_WIDTH = 136
const MIN_COLLABORATE_SIDEBAR_WIDTH = 112
const MIN_COLLABORATE_MAIN_WIDTH = 560
const settings = ref<DesktopSettings | null>(null)
const sessions = ref<DesktopSession[]>([])
const sessionMessages = ref<DesktopMessage[]>([])
const sessionRuns = ref<DesktopRun[]>([])
const sessionArtifacts = ref<DesktopArtifact[]>([])
const workspaceActions = ref<DesktopSensitiveAction[]>([])
const runtimeEvents = ref<DesktopRuntimeEvent[]>([])
const liveEvents = ref<DesktopRuntimeEvent[]>([])
const currentSessionId = ref('')
const selectedMode = ref<DesktopSessionMode>('ask')
const selectedModelId = ref('')
const contextRefs = ref<string[]>([])
const composer = ref('')
const loading = ref(false)
const creatingSession = ref(false)
const sending = ref(false)
const cancelling = ref(false)
const testingModel = ref(false)
const respondingTool = ref(false)
const sessionFilter = ref('')
const activityTab = ref<'activity' | 'artifacts' | 'actions'>('activity')
const modelTestResult = ref<{ ok: boolean; detail: string } | null>(null)
const renameSessionVisible = ref(false)
const renameSessionTitle = ref('')
const deleteSessionVisible = ref(false)
const liveAssistantMessage = ref('')
const composerFieldRef = ref<HTMLElement | null>(null)
const collaborateSplitRef = ref<HTMLElement | null>(null)
const collaborateSidebarWidth = ref(DEFAULT_COLLABORATE_SIDEBAR_WIDTH)
const resizingCollaborateSidebar = ref(false)
const pendingTool = ref<{
  runId: string
  toolCallId: string
  summary: string
  target: string
  overwrite: boolean
  contentPreview: string
  existingPreview?: string
} | null>(null)
const pendingToolTarget = ref('')

let unsubscribeRuntime: (() => void) | null = null

const currentSession = computed(
  () => sessions.value.find((item) => item.sessionId === currentSessionId.value) || null,
)
const currentRun = computed(() => sessionRuns.value[0] || null)
const currentRunState = computed<DesktopRun['state'] | null>(() => {
  return deriveRunState(currentRun.value, sortedEvents.value) as DesktopRun['state'] | null
})
const currentResolvedModel = computed(() => resolveModelConfig(settings.value, selectedModelId.value))
const modelCount = computed(() => settings.value?.models.length || 0)
const modelOptions = computed(() => buildModelOptions(settings.value))
const filteredSessions = computed(() => {
  if (!sessionFilter.value.trim()) return sessions.value
  const query = sessionFilter.value.trim().toLowerCase()
  return sessions.value.filter((item) => item.title.toLowerCase().includes(query))
})
const sortedEvents = computed(() => {
  const persisted = [...runtimeEvents.value]
  const pending = liveEvents.value.filter(
    (item) => !persisted.some((persistedItem) => persistedItem.eventId === item.eventId),
  )
  return [...persisted, ...pending].sort((a, b) => a.createdAt.localeCompare(b.createdAt))
})
const canCancelRun = computed(() => {
  if (!currentRunState.value) return false
  return ['created', 'planning', 'tool_pending', 'waiting_for_approval', 'running'].includes(
    currentRunState.value,
  )
})
const canSubmit = computed(
  () =>
    !!props.workspace &&
    !!selectedModelId.value &&
    !!composer.value.trim() &&
    !sending.value &&
    !canCancelRun.value,
)
const composerPlaceholder = computed(() => {
  if (selectedMode.value === 'plan') return '描述你的目标，生成可执行计划'
  if (selectedMode.value === 'agent') return '描述要共创的任务，智能体会先给出计划并提出文件改动'
  return '直接提问，或让智能体基于当前文件上下文回答'
})

function focusComposer() {
  nextTick(() => {
    const textarea = composerFieldRef.value?.querySelector('textarea') || null
    textarea?.focus()
    if (textarea) {
      const offset = textarea.value.length
      textarea.setSelectionRange(offset, offset)
    }
  })
}

function formatTime(value: string) {
  try {
    return new Date(value).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  } catch {
    return value
  }
}

function formatEventLabel(event: DesktopRuntimeEvent) {
  const title = String(event.payload.title || '')
  const detail = String(event.payload.detail || event.payload.summary || '')
  return [title || event.type, detail].filter(Boolean).join(' · ')
}

function clampCollaborateSidebarWidth(nextWidth: number) {
  const fallbackWidth = Number.isFinite(nextWidth)
    ? nextWidth
    : DEFAULT_COLLABORATE_SIDEBAR_WIDTH
  const containerWidth = collaborateSplitRef.value?.clientWidth || 0
  const maxWidth = containerWidth
    ? Math.max(MIN_COLLABORATE_SIDEBAR_WIDTH, containerWidth - MIN_COLLABORATE_MAIN_WIDTH)
    : fallbackWidth
  return Math.round(
    Math.min(Math.max(fallbackWidth, MIN_COLLABORATE_SIDEBAR_WIDTH), maxWidth),
  )
}

function syncCollaborateSidebarWidth(width: number | null | undefined) {
  const nextWidth =
    typeof width === 'number' && Number.isFinite(width)
      ? width
      : DEFAULT_COLLABORATE_SIDEBAR_WIDTH
  collaborateSidebarWidth.value = clampCollaborateSidebarWidth(nextWidth)
}

function setResizeCursor(active: boolean) {
  if (active) {
    document.body.style.userSelect = 'none'
    document.documentElement.style.cursor = 'col-resize'
    return
  }
  document.body.style.removeProperty('user-select')
  document.documentElement.style.removeProperty('cursor')
}

function persistCollaborateSidebarWidth() {
  context.persistWorkspaceState({
    collaborateSidebarWidth: collaborateSidebarWidth.value,
  })
}

function updateCollaborateSidebarWidth(clientX: number) {
  const bounds = collaborateSplitRef.value?.getBoundingClientRect()
  if (!bounds) return
  collaborateSidebarWidth.value = clampCollaborateSidebarWidth(clientX - bounds.left)
}

function startCollaborateResize(event: PointerEvent) {
  if (event.button !== 0) return
  resizingCollaborateSidebar.value = true
  updateCollaborateSidebarWidth(event.clientX)
  setResizeCursor(true)
  event.preventDefault()
}

function finishCollaborateResize() {
  if (!resizingCollaborateSidebar.value) return
  resizingCollaborateSidebar.value = false
  setResizeCursor(false)
  persistCollaborateSidebarWidth()
}

function handleCollaborateResizeMove(event: PointerEvent) {
  if (!resizingCollaborateSidebar.value) return
  updateCollaborateSidebarWidth(event.clientX)
}

function resetCollaborateSidebarWidth() {
  collaborateSidebarWidth.value = clampCollaborateSidebarWidth(
    DEFAULT_COLLABORATE_SIDEBAR_WIDTH,
  )
  persistCollaborateSidebarWidth()
}

function nudgeCollaborateSidebarWidth(offset: number) {
  collaborateSidebarWidth.value = clampCollaborateSidebarWidth(
    collaborateSidebarWidth.value + offset,
  )
  persistCollaborateSidebarWidth()
}

function handleCollaborateViewportResize() {
  if (resizingCollaborateSidebar.value) return
  collaborateSidebarWidth.value = clampCollaborateSidebarWidth(
    collaborateSidebarWidth.value,
  )
}

function patchCurrentRun(patch: Partial<DesktopRun>) {
  if (!currentRun.value) return
  sessionRuns.value = sessionRuns.value.map((item) =>
    item.runId === currentRun.value?.runId
      ? { ...item, ...patch }
      : item,
  )
}

async function loadSettings() {
  settings.value = await desktopApi.settings.get()
  if (!selectedModelId.value) {
    selectedModelId.value = getFirstAvailableModelId(settings.value)
  }
}

async function loadSessions() {
  if (!props.workspace) return
  sessions.value = await desktopApi.sessions.list(props.workspace.workspaceId)
  const preferredSessionId = currentSessionId.value || props.initialSessionId || ''
  if (preferredSessionId && sessions.value.some((item) => item.sessionId === preferredSessionId)) {
    currentSessionId.value = preferredSessionId
    return
  }
  currentSessionId.value = sessions.value[0]?.sessionId || ''
}

async function loadSessionDetail(sessionId: string) {
  sessionMessages.value = await desktopApi.sessions.listMessages(sessionId)
  sessionRuns.value = await desktopApi.sessions.listRuns(sessionId)
  sessionArtifacts.value = await desktopApi.sessions.listArtifacts(sessionId)
  workspaceActions.value = props.workspace
    ? await desktopApi.sessions.listActions(props.workspace.workspaceId, 18)
    : []
  runtimeEvents.value = sessionRuns.value[0]
    ? await desktopApi.sessions.listEvents(sessionRuns.value[0].runId)
    : []
}

async function refreshAll() {
  if (!props.workspace) return
  loading.value = true
  try {
    await loadSettings()
    await loadSessions()
    if (currentSessionId.value) {
      await loadSessionDetail(currentSessionId.value)
    } else {
      sessionMessages.value = []
      sessionRuns.value = []
      sessionArtifacts.value = []
      workspaceActions.value = await desktopApi.sessions.listActions(props.workspace.workspaceId, 18)
      runtimeEvents.value = []
    }
  } finally {
    loading.value = false
  }
}

async function createSession() {
  if (!props.workspace) return
  creatingSession.value = true
  try {
    const session = await desktopApi.sessions.create({
      workspaceId: props.workspace.workspaceId,
      title: `新任务 ${new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}`,
      mode: selectedMode.value,
      modelId: selectedModelId.value || null,
      contextRefs: contextRefs.value,
    })
    currentSessionId.value = session.sessionId
    await refreshAll()
  } finally {
    creatingSession.value = false
  }
}

function openRenameSessionModal() {
  if (!currentSession.value) return
  renameSessionTitle.value = currentSession.value.title
  renameSessionVisible.value = true
}

async function submitRenameSession() {
  if (!currentSession.value || !renameSessionTitle.value.trim()) return
  await desktopApi.sessions.update(currentSession.value.sessionId, {
    title: renameSessionTitle.value.trim(),
  })
  renameSessionVisible.value = false
  await loadSessions()
}

async function confirmDeleteSession() {
  if (!currentSession.value) return
  await desktopApi.sessions.delete(currentSession.value.sessionId)
  deleteSessionVisible.value = false
  await refreshAll()
}

function addCurrentEntry() {
  const file = props.currentEntry
  if (!file || file.isDir) return
  if (!contextRefs.value.includes(file.relativePath)) {
    contextRefs.value = [...contextRefs.value, file.relativePath]
  }
}

function addArtifactRef(artifact: DesktopArtifact) {
  if (artifact.storageKind !== 'local') return
  if (!contextRefs.value.includes(artifact.pathOrRef)) {
    contextRefs.value = [...contextRefs.value, artifact.pathOrRef]
  }
}

function removeContextRef(targetRef: string) {
  contextRefs.value = contextRefs.value.filter((item) => item !== targetRef)
}

async function testModel() {
  if (!selectedModelId.value) return
  testingModel.value = true
  modelTestResult.value = null
  try {
    const result = await desktopApi.runtime.testModel(selectedModelId.value)
    modelTestResult.value = { ok: result.ok, detail: result.detail }
    if (result.ok) {
      message.success('模型连通成功')
    } else {
      message.error(result.detail || '模型连通失败')
    }
  } finally {
    testingModel.value = false
  }
}

async function submitRun() {
  if (!props.workspace || !selectedModelId.value || !composer.value.trim()) return
  sending.value = true
  liveAssistantMessage.value = ''
  liveEvents.value = []
  pendingTool.value = null
  modelTestResult.value = null
  try {
    const { session } = await desktopApi.runtime.startRun({
      workspaceId: props.workspace.workspaceId,
      sessionId: currentSession.value?.sessionId || null,
      mode: selectedMode.value,
      message: composer.value.trim(),
      modelId: selectedModelId.value,
      contextRefs: contextRefs.value,
      workspace: props.workspace,
    })
    currentSessionId.value = session.sessionId
    composer.value = ''
    await loadSessions()
    await loadSessionDetail(session.sessionId)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '启动任务失败')
  } finally {
    sending.value = false
  }
}

async function submitCurrentMessage() {
  if (!canSubmit.value) return
  await submitRun()
}

function handleComposerKeydown(event: KeyboardEvent) {
  if (event.isComposing) return
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    void submitRun()
  }
}

async function cancelRun() {
  if (!currentRun.value) return
  cancelling.value = true
  try {
    await desktopApi.runtime.cancelRun(currentRun.value.runId)
    message.info('已请求取消当前运行')
    await loadSessionDetail(currentRun.value.sessionId)
  } finally {
    cancelling.value = false
  }
}

async function openSession(sessionId: string | null) {
  if (!sessionId) {
    currentSessionId.value = ''
    focusComposer()
    return
  }

  if (!sessions.value.some((item) => item.sessionId === sessionId)) {
    await refreshAll()
  }

  if (!sessions.value.some((item) => item.sessionId === sessionId)) {
    return
  }

  currentSessionId.value = sessionId
}

function handleRuntimeEvent(event: DesktopRuntimeEvent) {
  if (!props.workspace || event.workspaceId !== props.workspace.workspaceId) return
  liveEvents.value = [...liveEvents.value, event]

  if (currentRun.value && event.runId === currentRun.value.runId) {
    if (event.type === 'run.state_changed') {
      patchCurrentRun({
        state: String(event.payload.state || currentRun.value.state) as DesktopRun['state'],
        latestSummary: String(event.payload.summary || currentRun.value.latestSummary || ''),
      })
    }
    if (event.type === 'tool.proposed') {
      patchCurrentRun({ state: 'tool_pending' })
    }
    if (event.type === 'tool.started') {
      patchCurrentRun({ state: 'running' })
    }
    if (event.type === 'tool.rejected' || event.type === 'run.completed') {
      patchCurrentRun({ state: 'completed' })
    }
    if (event.type === 'run.failed' || event.type === 'tool.failed') {
      patchCurrentRun({ state: 'failed' })
    }
  }

  if (event.sessionId !== currentSessionId.value) {
    if (['run.completed', 'run.failed'].includes(event.type)) {
      loadSessions().catch(() => {})
    }
    return
  }

  if (event.type === 'message.delta') {
    liveAssistantMessage.value = `${liveAssistantMessage.value}${String(event.payload.delta || '')}`
  }

  if (event.type === 'message.completed') {
    liveAssistantMessage.value = ''
    loadSessionDetail(event.sessionId).catch(() => {})
  }

  if (event.type === 'tool.proposed') {
    pendingTool.value = {
      runId: event.runId,
      toolCallId: String(event.payload.toolCallId || ''),
      summary: String(event.payload.summary || '待确认动作'),
      target: String(event.payload.target || ''),
      overwrite: Boolean(event.payload.overwrite),
      contentPreview: String(event.payload.contentPreview || ''),
      existingPreview: event.payload.existingPreview
        ? String(event.payload.existingPreview)
        : undefined,
    }
    pendingToolTarget.value = pendingTool.value.target
  }

  if (['tool.completed', 'tool.rejected', 'run.completed', 'run.failed'].includes(event.type)) {
    loadSessionDetail(event.sessionId).catch(() => {})
    loadSessions().catch(() => {})
  }

  if (event.type === 'artifact.created') {
    emit('artifactSaved')
  }
}

async function respondTool(decision: 'approve' | 'reject') {
  if (!pendingTool.value) return
  respondingTool.value = true
  try {
    await desktopApi.runtime.respondTool({
      runId: pendingTool.value.runId,
      toolCallId: pendingTool.value.toolCallId,
      decision,
      targetRelativePath: decision === 'approve' ? pendingToolTarget.value.trim() : undefined,
    })
    pendingTool.value = null
    pendingToolTarget.value = ''
  } catch (error) {
    message.error(error instanceof Error ? error.message : '处理文件审批失败')
  } finally {
    respondingTool.value = false
  }
}

watch(
  () => props.workspace?.workspaceId,
  () => {
    currentSessionId.value = props.initialSessionId || ''
    liveAssistantMessage.value = ''
    liveEvents.value = []
    pendingTool.value = null
    refreshAll().catch(() => {})
  },
  { immediate: true },
)

watch(currentSessionId, async (nextSessionId) => {
  emit('sessionChanged', nextSessionId || null)
  liveAssistantMessage.value = ''
  liveEvents.value = []
  pendingTool.value = null
  if (!nextSessionId) {
    sessionMessages.value = []
    sessionRuns.value = []
    sessionArtifacts.value = []
    runtimeEvents.value = []
    return
  }
  const session = sessions.value.find((item) => item.sessionId === nextSessionId)
  if (session) {
    selectedMode.value = session.mode
    selectedModelId.value = session.modelId || session.modelProfileId || selectedModelId.value
    contextRefs.value = [...(session.contextRefs || [])]
  }
  await loadSessionDetail(nextSessionId)
})

watch(
  () => props.initialSessionId,
  (nextSessionId) => {
    if (nextSessionId && sessions.value.some((item) => item.sessionId === nextSessionId)) {
      currentSessionId.value = nextSessionId
    }
  },
)

watch(
  () => context.workspaceState.value?.collaborateSidebarWidth,
  (width) => {
    if (resizingCollaborateSidebar.value) return
    syncCollaborateSidebarWidth(width)
  },
  { immediate: true },
)

onMounted(() => {
  unsubscribeRuntime = desktopApi.runtime.onEvent(handleRuntimeEvent)
  window.addEventListener('pointermove', handleCollaborateResizeMove)
  window.addEventListener('pointerup', finishCollaborateResize)
  window.addEventListener('pointercancel', finishCollaborateResize)
  window.addEventListener('blur', finishCollaborateResize)
  window.addEventListener('resize', handleCollaborateViewportResize)
  syncCollaborateSidebarWidth(context.workspaceState.value?.collaborateSidebarWidth)
})

onBeforeUnmount(() => {
  unsubscribeRuntime?.()
  window.removeEventListener('pointermove', handleCollaborateResizeMove)
  window.removeEventListener('pointerup', finishCollaborateResize)
  window.removeEventListener('pointercancel', finishCollaborateResize)
  window.removeEventListener('blur', finishCollaborateResize)
  window.removeEventListener('resize', handleCollaborateViewportResize)
  setResizeCursor(false)
})

defineExpose({
  focusComposer,
  submitCurrentMessage,
  startNewSession: createSession,
  refresh: refreshAll,
  openSession,
})
</script>

<template>
  <div
    ref="collaborateSplitRef"
    class="desktop-panel-strong flex h-full min-h-0 overflow-hidden"
  >
    <div
      class="desktop-local-chat-sidebar flex shrink-0 flex-col"
      :style="{ width: `${collaborateSidebarWidth}px` }"
    >
      <div class="desktop-local-chat-sidebar-header border-b border-[var(--desktop-border)] px-3 py-2.5">
        <div class="flex items-center gap-1.5">
          <span class="flex-1 text-[10px] font-semibold uppercase tracking-[0.16em] text-[var(--desktop-soft)]">Tasks</span>
          <NButton size="tiny" quaternary :loading="creatingSession" @click="createSession">+</NButton>
        </div>
        <NInput
          v-model:value="sessionFilter"
          size="tiny"
          placeholder="搜索…"
          clearable
          class="mt-2"
        />
      </div>
      <NScrollbar class="flex-1">
        <div class="space-y-1.5 p-2">
          <button
            v-for="session in filteredSessions"
            :key="session.sessionId"
            type="button"
            class="desktop-local-chat-session-card w-full rounded-[16px] border px-3 py-2 text-left transition"
            :class="
              session.sessionId === currentSessionId
                ? 'desktop-local-chat-session-card-active'
                : 'desktop-local-chat-session-card-idle'
            "
            @click="currentSessionId = session.sessionId"
          >
            <div class="line-clamp-2 text-[11px] font-medium leading-[1.45]">{{ session.title }}</div>
            <div class="mt-1 flex items-center justify-between text-[10px] opacity-70">
              <span>{{ session.mode }}</span>
              <span>{{ formatTime(session.updatedAt) }}</span>
            </div>
          </button>
          <NEmpty v-if="!filteredSessions.length" description="还没有任务" />
        </div>
      </NScrollbar>
    </div>

    <div
      class="desktop-local-chat-resizer group relative w-3 shrink-0 cursor-col-resize touch-none select-none"
      :class="resizingCollaborateSidebar ? 'desktop-local-chat-resizer-active' : ''"
      role="separator"
      aria-orientation="vertical"
      tabindex="0"
      @pointerdown="startCollaborateResize"
      @dblclick="resetCollaborateSidebarWidth"
      @keydown.left.prevent="nudgeCollaborateSidebarWidth(-16)"
      @keydown.right.prevent="nudgeCollaborateSidebarWidth(16)"
    >
      <div class="desktop-local-chat-resizer-line absolute inset-y-3 left-1/2 w-px -translate-x-1/2 rounded-full transition" />
    </div>

    <div class="flex min-w-0 flex-1 flex-col">
      <div class="desktop-local-chat-toolbar border-b border-[var(--desktop-border)] px-3.5 py-2.5">
        <div class="flex items-center justify-between gap-2">
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-1.5">
              <span class="truncate text-[12px] font-semibold text-[var(--desktop-text)]">
                {{ currentSession?.title || '新任务' }}
              </span>
              <NTag size="small" :bordered="false" type="info">{{ selectedMode }}</NTag>
              <NTag v-if="currentResolvedModel" size="small" :bordered="false">
                {{ currentResolvedModel.model.displayName }}
              </NTag>
            </div>
            <div v-if="currentRun?.latestSummary" class="mt-1 truncate text-[10px] text-[var(--desktop-muted)]">
              {{ currentRun.latestSummary }}
            </div>
          </div>
          <div class="flex shrink-0 gap-1">
            <NButton size="tiny" quaternary :disabled="!currentSession" @click="openRenameSessionModal">重命名</NButton>
            <NButton size="tiny" quaternary :disabled="!currentSession" @click="deleteSessionVisible = true">删除</NButton>
          </div>
        </div>

        <div class="mt-2 flex items-center gap-2">
          <NSelect
            v-model:value="selectedModelId"
            :options="modelOptions"
            placeholder="选择模型"
            size="small"
            class="flex-1"
          />
          <div class="desktop-local-chat-mode-strip flex shrink-0 gap-1 rounded-[14px] px-1 py-1">
            <NButton
              size="small"
              quaternary
              :type="selectedMode === 'ask' ? 'primary' : 'default'"
              @click="selectedMode = 'ask'"
            >
              Ask
            </NButton>
            <NButton
              size="small"
              quaternary
              :type="selectedMode === 'plan' ? 'primary' : 'default'"
              @click="selectedMode = 'plan'"
            >
              Plan
            </NButton>
            <NButton
              size="small"
              quaternary
              :type="selectedMode === 'agent' ? 'primary' : 'default'"
              @click="selectedMode = 'agent'"
            >
              Agent
            </NButton>
          </div>
          <NButton size="small" tertiary :loading="testingModel" :disabled="!selectedModelId" @click="testModel">测试</NButton>
          <NButton size="small" tertiary :disabled="!currentEntry || currentEntry.isDir" @click="addCurrentEntry">
            + 文件
          </NButton>
        </div>

        <div v-if="contextRefs.length" class="mt-2 flex flex-wrap gap-1.5">
          <NTag
            v-for="refPath in contextRefs"
            :key="refPath"
            size="small"
            closable
            @close="removeContextRef(refPath)"
          >
            {{ refPath }}
          </NTag>
        </div>

        <NAlert v-if="!modelCount" type="warning" class="mt-2" :show-icon="false">
          当前没有可用的本地模型入口，请优先改用远程工作区任务流。
        </NAlert>
        <NAlert v-else-if="modelTestResult" :type="modelTestResult.ok ? 'success' : 'error'" class="mt-2" :show-icon="false">
          {{ modelTestResult.detail }}
        </NAlert>
      </div>

      <div class="flex min-h-0 flex-1 flex-col">
        <div class="desktop-scrollbar desktop-local-chat-messages flex-1 overflow-y-auto px-3.5 py-3.5">
          <div class="space-y-3">
            <NEmpty
              v-if="!sessionMessages.length && !liveAssistantMessage && !loading"
              :description="currentSession ? '继续当前任务' : '从当前工作区开始一个新任务'"
            />
            <div
              v-for="item in sessionMessages"
              :key="item.messageId"
              class="flex"
              :class="item.role === 'user' ? 'justify-end' : 'justify-start'"
            >
              <div
                class="desktop-local-chat-bubble max-w-[94%] rounded-[18px] px-3.5 py-2.5 text-[12px] leading-[1.6]"
                :class="
                  item.role === 'user'
                    ? 'desktop-local-chat-bubble-user'
                    : item.role === 'system'
                      ? 'desktop-local-chat-bubble-system'
                      : 'desktop-local-chat-bubble-assistant'
                "
              >
                <div class="whitespace-pre-wrap break-words">{{ item.content }}</div>
                <div
                  v-if="item.attachments?.length"
                  class="desktop-local-chat-bubble-attachments mt-2 flex flex-wrap gap-1.5 border-t pt-2 text-[11px] opacity-80"
                >
                  <NTag
                    v-for="attachment in item.attachments"
                    :key="`${item.messageId}-${attachment.path}`"
                    size="small"
                    :bordered="false"
                  >
                    {{ attachment.name }}
                  </NTag>
                </div>
                <div class="mt-1.5 text-[10px] opacity-60">{{ formatTime(item.createdAt) }}</div>
              </div>
            </div>

            <div v-if="liveAssistantMessage" class="flex justify-start">
              <div class="desktop-local-chat-bubble desktop-local-chat-bubble-stream max-w-[94%] rounded-[18px] px-3.5 py-2.5 text-[12px] leading-[1.6]">
                <div class="whitespace-pre-wrap break-words">{{ liveAssistantMessage }}</div>
                <div class="mt-1.5 text-[10px] text-[var(--desktop-soft)]">生成中…</div>
              </div>
            </div>
          </div>
        </div>

        <div v-if="pendingTool" class="desktop-local-chat-approval-strip border-t border-[var(--desktop-border)] px-3.5 py-3">
          <div class="desktop-local-chat-approval-card rounded-[18px] border p-3.5">
            <div class="text-[13px] font-medium text-[var(--desktop-text)]">待确认文件改动</div>
            <div class="mt-1 text-[12px] leading-5 text-[var(--desktop-muted)]">{{ pendingTool.summary }}</div>
            <div class="mt-3 grid gap-2.5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
              <div>
                <div class="mb-1 text-[10px] font-medium uppercase tracking-[0.16em] text-[var(--desktop-soft)]">目标路径</div>
                <NInput v-model:value="pendingToolTarget" size="small" />
                <div v-if="pendingTool.overwrite" class="mt-1 text-xs text-[var(--desktop-brand-strong)]">
                  目标文件已存在，批准后会覆盖。
                </div>
              </div>
              <div>
                <div class="mb-1 text-[10px] font-medium uppercase tracking-[0.16em] text-[var(--desktop-soft)]">内容预览</div>
                <pre class="desktop-local-chat-code-preview max-h-36 overflow-auto rounded-[14px] p-2.5 text-xs">{{ pendingTool.contentPreview }}</pre>
              </div>
            </div>
            <div v-if="pendingTool.existingPreview" class="mt-2.5">
              <div class="mb-1 text-[10px] font-medium uppercase tracking-[0.16em] text-[var(--desktop-soft)]">现有内容</div>
              <pre class="desktop-local-chat-existing-preview max-h-28 overflow-auto rounded-[14px] p-2.5 text-xs">{{ pendingTool.existingPreview }}</pre>
            </div>
            <div class="mt-3 flex justify-end gap-2">
              <NButton size="small" tertiary :loading="respondingTool" @click="respondTool('reject')">拒绝</NButton>
              <NButton size="small" type="primary" strong :loading="respondingTool" @click="respondTool('approve')">批准写入</NButton>
            </div>
          </div>
        </div>

        <div class="desktop-local-chat-activity border-t border-[var(--desktop-border)] px-3.5 py-2.5">
          <NTabs v-model:value="activityTab" type="line" size="small">
            <NTabPane name="activity" tab="活动">
              <div class="max-h-36 space-y-1.5 overflow-auto pr-1">
                <div
                  v-for="event in sortedEvents.slice(-10)"
                  :key="event.eventId"
                  class="desktop-local-chat-activity-card rounded-[14px] border px-2.5 py-2 text-[11px] leading-[1.35]"
                >
                  <div class="font-medium text-[var(--desktop-text)]">{{ formatEventLabel(event) }}</div>
                  <div class="text-[10px] text-[var(--desktop-soft)]">{{ formatTime(event.createdAt) }}</div>
                </div>
                <NEmpty v-if="!sortedEvents.length" description="还没有运行事件" />
              </div>
            </NTabPane>
            <NTabPane name="artifacts" tab="产物">
              <div class="max-h-36 space-y-1.5 overflow-auto pr-1">
                <div
                  v-for="artifact in sessionArtifacts"
                  :key="artifact.artifactId"
                  class="desktop-local-chat-activity-card rounded-[14px] border px-2.5 py-2 text-[11px] leading-[1.35]"
                >
                  <div class="flex items-center justify-between gap-2">
                    <div class="font-medium text-[var(--desktop-text)]">{{ artifact.title }}</div>
                    <div class="flex gap-1">
                      <NButton
                        size="tiny"
                        tertiary
                        :disabled="artifact.storageKind !== 'local'"
                        @click="addArtifactRef(artifact)"
                      >
                        入上下文
                      </NButton>
                      <NButton
                        size="tiny"
                        tertiary
                        :disabled="artifact.storageKind !== 'local'"
                        @click="emit('openFile', artifact.pathOrRef)"
                      >
                        打开
                      </NButton>
                    </div>
                  </div>
                  <div class="text-[10px] text-[var(--desktop-soft)]">{{ artifact.pathOrRef }}</div>
                </div>
                <NEmpty v-if="!sessionArtifacts.length" description="还没有产物" />
              </div>
            </NTabPane>
            <NTabPane name="actions" tab="审批">
              <div class="max-h-36 space-y-1.5 overflow-auto pr-1">
                <div
                  v-for="action in workspaceActions"
                  :key="action.actionId"
                  class="desktop-local-chat-activity-card rounded-[14px] border px-2.5 py-2 text-[11px] leading-[1.35]"
                >
                  <div class="flex items-center gap-1.5">
                    <div class="font-medium text-[var(--desktop-text)]">{{ action.summary }}</div>
                    <NTag size="small" :bordered="false">{{ action.status }}</NTag>
                  </div>
                  <div class="text-[10px] text-[var(--desktop-soft)]">{{ action.target || '无目标路径' }}</div>
                </div>
                <NEmpty v-if="!workspaceActions.length" description="还没有审批记录" />
              </div>
            </NTabPane>
          </NTabs>
        </div>

        <div class="desktop-local-chat-composer border-t border-[var(--desktop-border)] px-3.5 py-3">
          <div ref="composerFieldRef">
            <NInput
              v-model:value="composer"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 1 }"
              :placeholder="composerPlaceholder"
              @keydown="handleComposerKeydown"
            />
          </div>
          <div class="mt-2 flex items-center justify-between gap-2">
            <div class="text-[10px] text-[var(--desktop-soft)]">Enter 发送</div>
            <NSpace :size="6">
              <NButton v-if="canCancelRun" size="small" tertiary :loading="cancelling" @click="cancelRun">取消</NButton>
              <NButton
                size="small"
                type="primary"
                strong
                class="desktop-elevated-button"
                :disabled="!canSubmit"
                :loading="sending"
                @click="submitRun"
              >
                发送
              </NButton>
            </NSpace>
          </div>
        </div>
      </div>
    </div>

    <NModal
      v-model:show="renameSessionVisible"
      preset="card"
      :style="{ width: '440px', maxWidth: 'calc(100vw - 32px)' }"
      title="重命名任务"
    >
      <NInput v-model:value="renameSessionTitle" placeholder="输入新的任务名称" />
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="renameSessionVisible = false">取消</NButton>
          <NButton type="primary" strong @click="submitRenameSession">保存</NButton>
        </div>
      </template>
    </NModal>

    <DesktopConfirmModal
      v-model:show="deleteSessionVisible"
      title="删除当前任务"
      message="任务消息、运行记录和产物索引都会被移除。"
      confirm-text="确认删除"
      danger
      @confirm="confirmDeleteSession"
    />
  </div>
</template>

<style scoped>
.desktop-local-chat-sidebar {
  border-right: 1px solid color-mix(in srgb, var(--desktop-border) 88%, transparent);
  background: linear-gradient(180deg, rgba(249, 251, 249, 0.94), rgba(242, 246, 242, 0.84));
}

.desktop-local-chat-sidebar-header {
  background: rgba(255, 255, 255, 0.26);
}

.desktop-local-chat-session-card {
  backdrop-filter: blur(12px);
}

.desktop-local-chat-session-card-idle {
  border-color: transparent;
  background: transparent;
  color: var(--desktop-muted);
}

.desktop-local-chat-session-card-idle:hover {
  border-color: color-mix(in srgb, var(--desktop-border) 86%, transparent);
  background: rgba(255, 255, 255, 0.72);
}

.desktop-local-chat-session-card-active {
  border-color: color-mix(in srgb, var(--desktop-brand) 24%, var(--desktop-border));
  background: linear-gradient(180deg, color-mix(in srgb, var(--desktop-brand) 12%, transparent), rgba(255, 255, 255, 0.92));
  color: var(--desktop-text);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.42),
    0 12px 24px rgba(15, 23, 42, 0.06);
}

.desktop-local-chat-resizer {
  transition: background 0.18s ease;
}

.desktop-local-chat-resizer-active {
  background: color-mix(in srgb, var(--desktop-brand) 6%, transparent);
}

.desktop-local-chat-resizer-line {
  background: color-mix(in srgb, var(--desktop-border) 92%, transparent);
}

.desktop-local-chat-resizer:hover .desktop-local-chat-resizer-line,
.desktop-local-chat-resizer-active .desktop-local-chat-resizer-line {
  background: color-mix(in srgb, var(--desktop-brand) 36%, var(--desktop-border));
}

.desktop-local-chat-toolbar {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.42), rgba(255, 255, 255, 0.16));
}

.desktop-local-chat-mode-strip {
  border: 1px solid color-mix(in srgb, var(--desktop-border) 84%, transparent);
  background: rgba(255, 255, 255, 0.54);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.42);
}

.desktop-local-chat-messages {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.16), transparent 18%);
}

.desktop-local-chat-bubble {
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18);
}

.desktop-local-chat-bubble-user {
  background: linear-gradient(180deg, color-mix(in srgb, var(--desktop-brand) 94%, white 6%), var(--desktop-brand));
  color: #fff;
  box-shadow: 0 12px 24px color-mix(in srgb, var(--desktop-brand) 18%, transparent);
}

.desktop-local-chat-bubble-assistant {
  border: 1px solid color-mix(in srgb, var(--desktop-border) 84%, transparent);
  background: linear-gradient(180deg, var(--desktop-panel) 0%, var(--desktop-panel-muted-bg) 100%);
  color: var(--desktop-text);
}

.desktop-local-chat-bubble-system {
  border: 1px solid color-mix(in srgb, var(--desktop-brand) 18%, var(--desktop-border));
  background: linear-gradient(180deg, color-mix(in srgb, var(--desktop-brand) 8%, transparent), rgba(255, 255, 255, 0.74));
  color: var(--desktop-muted);
}

.desktop-local-chat-bubble-stream {
  border: 1px solid color-mix(in srgb, var(--desktop-brand) 20%, var(--desktop-border));
  background: linear-gradient(180deg, color-mix(in srgb, var(--desktop-brand) 8%, transparent), rgba(255, 255, 255, 0.88));
  color: var(--desktop-text);
}

.desktop-local-chat-bubble-attachments {
  border-top-color: color-mix(in srgb, var(--desktop-border) 72%, transparent);
}

.desktop-local-chat-approval-strip {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.18), color-mix(in srgb, var(--desktop-brand) 4%, transparent));
}

.desktop-local-chat-approval-card {
  border-color: color-mix(in srgb, var(--desktop-brand) 18%, var(--desktop-border));
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.92), rgba(246, 249, 246, 0.9));
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.4);
}

.desktop-local-chat-code-preview {
  background: rgba(15, 23, 42, 0.92);
  color: #f8fafc;
}

.desktop-local-chat-existing-preview {
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 86%, white 14%);
  color: var(--desktop-muted);
}

.desktop-local-chat-activity {
  background: rgba(255, 255, 255, 0.14);
}

.desktop-local-chat-activity-card {
  border-color: color-mix(in srgb, var(--desktop-border) 84%, transparent);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.78), rgba(246, 249, 246, 0.86));
  color: var(--desktop-muted);
}

.desktop-local-chat-composer {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.34), rgba(255, 255, 255, 0.16));
}

:deep(.n-tabs-nav) {
  margin-bottom: 8px;
}

:deep(.n-tabs-tab) {
  font-weight: 600;
}

:deep(.n-input textarea) {
  line-height: 1.65;
}
</style>
