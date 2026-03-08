<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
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

const message = useMessage()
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
      title: `新会话 ${new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}`,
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
  if (!nextSessionId) return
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

onMounted(() => {
  unsubscribeRuntime = desktopApi.runtime.onEvent(handleRuntimeEvent)
})

onBeforeUnmount(() => {
  unsubscribeRuntime?.()
})
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 overflow-hidden">
    <div class="flex w-[172px] flex-col border-r border-[var(--desktop-border)] bg-[#f4efe8]/90">
      <div class="border-b border-[var(--desktop-border)] px-3 py-3">
        <div class="desktop-kicker">Sessions</div>
        <div class="mt-2 flex gap-2">
          <NInput
            v-model:value="sessionFilter"
            size="small"
            placeholder="搜索会话"
            clearable
          />
          <NButton size="small" tertiary :loading="creatingSession" @click="createSession">新建</NButton>
        </div>
      </div>
      <NScrollbar class="flex-1">
        <div class="space-y-2 p-3">
          <button
            v-for="session in filteredSessions"
            :key="session.sessionId"
            type="button"
            class="w-full rounded-[18px] border px-3 py-2.5 text-left transition"
            :class="
              session.sessionId === currentSessionId
                ? 'border-[#1d2630] bg-[#1d2630] text-white shadow-[0_12px_24px_rgba(22,29,37,0.16)]'
                : 'border-[var(--desktop-border)] bg-white/90 text-stone-700 hover:border-[var(--desktop-border-strong)] hover:bg-white'
            "
            @click="currentSessionId = session.sessionId"
          >
            <div class="line-clamp-2 text-sm font-medium">{{ session.title }}</div>
            <div class="mt-2 flex items-center justify-between text-[11px] opacity-80">
              <span>{{ session.mode }}</span>
              <span>{{ formatTime(session.updatedAt) }}</span>
            </div>
          </button>
          <NEmpty v-if="!filteredSessions.length" description="还没有本地会话" />
        </div>
      </NScrollbar>
    </div>

    <div class="flex min-w-0 flex-1 flex-col">
      <div class="border-b border-[var(--desktop-border)] px-4 py-3">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="min-w-0">
            <div class="desktop-kicker">Local Agent</div>
            <div class="truncate text-sm font-semibold text-stone-800">
              {{ currentSession?.title || '本地智能体' }}
            </div>
            <div class="mt-1 flex flex-wrap items-center gap-2 text-xs text-[var(--desktop-muted)]">
              <NTag size="small" :bordered="false" type="info">{{ selectedMode }}</NTag>
              <NTag
                v-if="currentResolvedModel"
                size="small"
                :bordered="false"
              >
                {{ currentResolvedModel.provider.displayName }} / {{ currentResolvedModel.model.displayName }}
              </NTag>
              <span v-if="currentRun?.latestSummary" class="truncate">{{ currentRun.latestSummary }}</span>
            </div>
          </div>
          <div class="flex flex-wrap gap-2">
            <NButton size="small" tertiary :disabled="!currentSession" @click="openRenameSessionModal">重命名</NButton>
            <NButton size="small" tertiary :disabled="!currentSession" @click="deleteSessionVisible = true">删除</NButton>
          </div>
        </div>
        <div class="mt-3 grid gap-2 xl:grid-cols-[minmax(0,1fr)_122px_118px_auto]">
          <NSelect
            v-model:value="selectedModelId"
            :options="modelOptions"
            placeholder="选择模型"
          />
          <div class="flex gap-1 rounded-[16px] bg-[#f1ece5] p-1">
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
          <NButton size="small" tertiary :loading="testingModel" :disabled="!selectedModelId" @click="testModel">
            测试
          </NButton>
          <NButton size="small" tertiary :disabled="!currentEntry || currentEntry.isDir" @click="addCurrentEntry">
            加入当前文件
          </NButton>
        </div>
        <div class="mt-3 flex flex-wrap gap-2">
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
        <NAlert v-if="!modelCount" type="warning" class="mt-3">
          当前还没有可用模型。先到设置页配置 Provider 和 Models。
        </NAlert>
        <NAlert v-else-if="modelTestResult" :type="modelTestResult.ok ? 'success' : 'error'" class="mt-3">
          {{ modelTestResult.detail }}
        </NAlert>
      </div>

      <div class="flex min-h-0 flex-1 flex-col">
        <NScrollbar class="flex-1 px-4 py-3">
          <div class="mx-auto w-full max-w-[760px] space-y-4">
            <NEmpty
              v-if="!sessionMessages.length && !liveAssistantMessage && !loading"
              description="从当前工作区开始一次共创会话"
            />
            <div
              v-for="item in sessionMessages"
              :key="item.messageId"
              class="flex"
              :class="item.role === 'user' ? 'justify-end' : 'justify-start'"
            >
              <div
                class="max-w-[88%] rounded-[1.4rem] px-4 py-3 text-sm leading-7 shadow-sm"
                :class="
                  item.role === 'user'
                    ? 'bg-[#1d2630] text-white'
                    : item.role === 'system'
                      ? 'border border-[var(--desktop-border)] bg-[#f4efe8] text-stone-600'
                      : 'border border-[var(--desktop-border)] bg-white text-stone-700'
                "
              >
                <div class="whitespace-pre-wrap break-words">{{ item.content }}</div>
                <div
                  v-if="item.attachments?.length"
                  class="mt-3 flex flex-wrap gap-2 border-t border-black/10 pt-2 text-xs opacity-80"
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
                <div class="mt-2 text-[11px] opacity-70">{{ formatTime(item.createdAt) }}</div>
              </div>
            </div>

            <div v-if="liveAssistantMessage" class="flex justify-start">
              <div class="max-w-[88%] rounded-[1.4rem] border border-[var(--desktop-border)] bg-white px-4 py-3 text-sm leading-7 text-stone-700 shadow-sm">
                <div class="whitespace-pre-wrap break-words">{{ liveAssistantMessage }}</div>
                <div class="mt-2 text-[11px] text-stone-400">生成中…</div>
              </div>
            </div>
          </div>
        </NScrollbar>

        <div v-if="pendingTool" class="border-t border-[var(--desktop-border)] bg-amber-50/50 px-4 py-3">
          <div class="rounded-[20px] border border-amber-200 bg-white p-4">
            <div class="text-sm font-medium text-stone-800">待确认文件改动</div>
            <div class="mt-2 text-sm leading-7 text-stone-600">{{ pendingTool.summary }}</div>
            <div class="mt-3 grid gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
              <div>
                <div class="mb-2 text-xs font-medium uppercase tracking-[0.18em] text-stone-400">目标路径</div>
                <NInput v-model:value="pendingToolTarget" />
                <div v-if="pendingTool.overwrite" class="mt-2 text-xs text-amber-700">
                  目标文件已存在，批准后会覆盖。
                </div>
              </div>
              <div>
                <div class="mb-2 text-xs font-medium uppercase tracking-[0.18em] text-stone-400">内容预览</div>
                <pre class="max-h-48 overflow-auto rounded-[16px] bg-stone-950/90 p-3 text-xs text-stone-100">{{ pendingTool.contentPreview }}</pre>
              </div>
            </div>
            <div v-if="pendingTool.existingPreview" class="mt-3">
              <div class="mb-2 text-xs font-medium uppercase tracking-[0.18em] text-stone-400">现有内容</div>
              <pre class="max-h-40 overflow-auto rounded-[16px] bg-stone-100 p-3 text-xs text-stone-700">{{ pendingTool.existingPreview }}</pre>
            </div>
            <div class="mt-4 flex justify-end gap-2">
              <NButton tertiary :loading="respondingTool" @click="respondTool('reject')">拒绝</NButton>
              <NButton type="primary" strong :loading="respondingTool" @click="respondTool('approve')">批准写入</NButton>
            </div>
          </div>
        </div>

        <div class="border-t border-[var(--desktop-border)] px-4 py-2.5">
          <NTabs v-model:value="activityTab" type="line" size="small">
            <NTabPane name="activity" tab="运行活动">
              <div class="max-h-44 space-y-2 overflow-auto pr-1">
                <div
                  v-for="event in sortedEvents.slice(-12)"
                  :key="event.eventId"
                  class="rounded-[16px] border border-[var(--desktop-border)] bg-[#f7f3ee] px-3 py-2 text-xs leading-6 text-stone-600"
                >
                  <div class="font-medium text-stone-700">{{ formatEventLabel(event) }}</div>
                  <div class="text-stone-400">{{ formatTime(event.createdAt) }}</div>
                </div>
                <NEmpty v-if="!sortedEvents.length" description="还没有运行事件" />
              </div>
            </NTabPane>
            <NTabPane name="artifacts" tab="产物与文件">
              <div class="max-h-44 space-y-2 overflow-auto pr-1">
                <div
                  v-for="artifact in sessionArtifacts"
                  :key="artifact.artifactId"
                  class="rounded-[16px] border border-[var(--desktop-border)] bg-[#f7f3ee] px-3 py-2 text-xs leading-6 text-stone-600"
                >
                  <div class="flex items-center justify-between gap-2">
                    <div class="font-medium text-stone-700">{{ artifact.title }}</div>
                    <div class="flex gap-2">
                      <NButton
                        size="tiny"
                        tertiary
                        :disabled="artifact.storageKind !== 'local'"
                        @click="addArtifactRef(artifact)"
                      >
                        加入上下文
                      </NButton>
                      <NButton
                        size="tiny"
                        tertiary
                        :disabled="artifact.storageKind !== 'local'"
                        @click="emit('openFile', artifact.pathOrRef)"
                      >
                        打开文件
                      </NButton>
                    </div>
                  </div>
                  <div class="text-stone-400">{{ artifact.pathOrRef }}</div>
                </div>
                <NEmpty v-if="!sessionArtifacts.length" description="还没有产物" />
              </div>
            </NTabPane>
            <NTabPane name="actions" tab="审批记录">
              <div class="max-h-44 space-y-2 overflow-auto pr-1">
                <div
                  v-for="action in workspaceActions"
                  :key="action.actionId"
                  class="rounded-[16px] border border-[var(--desktop-border)] bg-[#f7f3ee] px-3 py-2 text-xs leading-6 text-stone-600"
                >
                  <div class="flex items-center gap-2">
                    <div class="font-medium text-stone-700">{{ action.summary }}</div>
                    <NTag size="small" :bordered="false">{{ action.status }}</NTag>
                  </div>
                  <div class="text-stone-400">{{ action.target || '无目标路径' }}</div>
                </div>
                <NEmpty v-if="!workspaceActions.length" description="还没有审批记录" />
              </div>
            </NTabPane>
          </NTabs>
        </div>

        <div class="border-t border-[var(--desktop-border)] px-4 py-3">
          <div class="mx-auto w-full max-w-[760px]">
            <NInput
              v-model:value="composer"
              type="textarea"
              :autosize="{ minRows: 2, maxRows: 7 }"
              :placeholder="composerPlaceholder"
              @keydown.meta.enter.prevent="submitRun"
              @keydown.ctrl.enter.prevent="submitRun"
            />
            <div class="mt-3 flex flex-wrap items-center justify-between gap-3">
              <div class="text-xs text-[var(--desktop-soft)]">
                `Cmd/Ctrl + Enter` 发送。会话会自动保留当前模型、模式和上下文文件。
              </div>
              <NSpace :size="8">
                <NButton v-if="canCancelRun" tertiary :loading="cancelling" @click="cancelRun">取消运行</NButton>
                <NButton type="primary" strong class="desktop-elevated-button" :disabled="!canSubmit" :loading="sending" @click="submitRun">
                  发送
                </NButton>
              </NSpace>
            </div>
          </div>
        </div>
      </div>
    </div>

    <NModal
      v-model:show="renameSessionVisible"
      preset="card"
      :style="{ width: '440px', maxWidth: 'calc(100vw - 32px)' }"
      title="重命名会话"
    >
      <NInput v-model:value="renameSessionTitle" placeholder="输入新的会话名称" />
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="renameSessionVisible = false">取消</NButton>
          <NButton type="primary" strong @click="submitRenameSession">保存</NButton>
        </div>
      </template>
    </NModal>

    <DesktopConfirmModal
      v-model:show="deleteSessionVisible"
      title="删除当前会话"
      message="会话消息、运行记录和产物索引都会被移除。"
      confirm-text="确认删除"
      danger
      @confirm="confirmDeleteSession"
    />
  </div>
</template>

<style scoped>
:deep(.n-tabs-nav) {
  margin-bottom: 6px;
}

:deep(.n-tabs-tab) {
  font-weight: 600;
}

:deep(.n-input textarea) {
  line-height: 1.7;
}
</style>
