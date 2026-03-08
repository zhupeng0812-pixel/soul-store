<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
  NDivider,
  NEmpty,
  NInput,
  NScrollbar,
  NSelect,
  NSpace,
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

const props = defineProps<{
  workspace: DesktopWorkspace | null
  currentEntry?: DesktopFileEntry | null
}>()

const emit = defineEmits<{
  (e: 'artifactSaved'): void
}>()

const message = useMessage()
const settings = ref<DesktopSettings | null>(null)
const sessions = ref<DesktopSession[]>([])
const currentSessionId = ref<string>('')
const currentSession = computed(() =>
  sessions.value.find((item) => item.sessionId === currentSessionId.value) || null,
)
const sessionMessages = ref<DesktopMessage[]>([])
const sessionRuns = ref<DesktopRun[]>([])
const sessionArtifacts = ref<DesktopArtifact[]>([])
const workspaceActions = ref<DesktopSensitiveAction[]>([])
const runtimeEvents = ref<DesktopRuntimeEvent[]>([])
const liveEvents = ref<DesktopRuntimeEvent[]>([])
const loading = ref(false)
const creatingSession = ref(false)
const sending = ref(false)
const testingModel = ref(false)
const composer = ref('')
const selectedMode = ref<DesktopSessionMode>('ask')
const selectedModelProfileId = ref('')
const contextRefs = ref<string[]>([])
const pendingTool = ref<{
  runId: string
  toolCallId: string
  summary: string
  target: string
  overwrite: boolean
  contentPreview: string
} | null>(null)
const liveAssistantMessage = ref('')

let unsubscribeRuntime: (() => void) | null = null

const modelOptions = computed(() =>
  (settings.value?.modelProfiles || []).map((item) => ({
    label: `${item.name} · ${item.modelName}`,
    value: item.profileId,
  })),
)

const sortedEvents = computed(() => {
  const persisted = [...runtimeEvents.value]
  const live = liveEvents.value.filter(
    (item) => !persisted.some((persistedItem) => persistedItem.eventId === item.eventId),
  )
  return [...persisted, ...live].sort((a, b) => a.createdAt.localeCompare(b.createdAt))
})

const canSubmit = computed(
  () =>
    !!props.workspace &&
    !!selectedModelProfileId.value &&
    !!composer.value.trim() &&
    !sending.value,
)

async function loadSettings() {
  settings.value = await desktopApi.settings.get()
  if (!selectedModelProfileId.value) {
    selectedModelProfileId.value = settings.value.modelProfiles[0]?.profileId || ''
  }
}

async function loadSessions() {
  if (!props.workspace) return
  sessions.value = await desktopApi.sessions.list(props.workspace.workspaceId)
  if (!currentSessionId.value && sessions.value[0]) {
    currentSessionId.value = sessions.value[0].sessionId
  }
}

async function loadSessionDetail(sessionId: string) {
  sessionMessages.value = await desktopApi.sessions.listMessages(sessionId)
  sessionRuns.value = await desktopApi.sessions.listRuns(sessionId)
  sessionArtifacts.value = await desktopApi.sessions.listArtifacts(sessionId)
  workspaceActions.value = props.workspace
    ? await desktopApi.sessions.listActions(props.workspace.workspaceId, 12)
    : []
  const latestRun = sessionRuns.value[0]
  runtimeEvents.value = latestRun ? await desktopApi.sessions.listEvents(latestRun.runId) : []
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
      runtimeEvents.value = []
      workspaceActions.value = await desktopApi.sessions.listActions(props.workspace.workspaceId, 12)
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
      modelProfileId: selectedModelProfileId.value || null,
      contextRefs: contextRefs.value,
    })
    currentSessionId.value = session.sessionId
    await refreshAll()
  } finally {
    creatingSession.value = false
  }
}

async function renameCurrentSession() {
  if (!currentSession.value) return
  const title = window.prompt('输入会话标题', currentSession.value.title)?.trim()
  if (!title) return
  await desktopApi.sessions.update(currentSession.value.sessionId, { title })
  await loadSessions()
}

function addCurrentEntry() {
  const file = props.currentEntry
  if (!file || file.isDir) return
  if (!contextRefs.value.includes(file.relativePath)) {
    contextRefs.value = [...contextRefs.value, file.relativePath]
  }
}

function removeContextRef(targetRef: string) {
  contextRefs.value = contextRefs.value.filter((item) => item !== targetRef)
}

async function testModel() {
  if (!selectedModelProfileId.value) return
  testingModel.value = true
  try {
    const result = await desktopApi.runtime.testModel(selectedModelProfileId.value)
    if (result.ok) {
      message.success(`模型连通成功：${result.detail}`)
    } else {
      message.error(result.detail)
    }
  } finally {
    testingModel.value = false
  }
}

async function submitRun() {
  if (!props.workspace || !selectedModelProfileId.value || !composer.value.trim()) return
  sending.value = true
  liveAssistantMessage.value = ''
  liveEvents.value = []
  pendingTool.value = null
  try {
    const { session } = await desktopApi.runtime.startRun({
      workspaceId: props.workspace.workspaceId,
      sessionId: currentSession.value?.sessionId || null,
      mode: selectedMode.value,
      message: composer.value.trim(),
      modelProfileId: selectedModelProfileId.value,
      contextRefs: contextRefs.value,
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

async function approvePendingTool(saveAs = false) {
  if (!pendingTool.value) return
  let targetRelativePath: string | undefined
  if (saveAs) {
    targetRelativePath = window.prompt('另存为路径', pendingTool.value.target)?.trim() || undefined
  }
  await desktopApi.runtime.respondTool({
    runId: pendingTool.value.runId,
    toolCallId: pendingTool.value.toolCallId,
    decision: 'approve',
    targetRelativePath,
  })
}

async function rejectPendingTool() {
  if (!pendingTool.value) return
  await desktopApi.runtime.respondTool({
    runId: pendingTool.value.runId,
    toolCallId: pendingTool.value.toolCallId,
    decision: 'reject',
  })
}

async function openArtifact(artifact: DesktopArtifact) {
  if (!props.workspace) return
  if (artifact.storageKind !== 'local') return
  const file = await desktopApi.files.read(props.workspace.workspaceId, artifact.pathOrRef)
  if (file.absolutePath) {
    await desktopApi.app.openPath(file.absolutePath)
  }
}

async function exportHandoff() {
  if (!props.workspace || !currentSession.value) return
  const latestAssistant =
    [...sessionMessages.value].reverse().find((item) => item.role === 'assistant')?.content || ''
  const latestRun = sessionRuns.value[0]
  const result = await desktopApi.handoff.export({
    workspaceId: props.workspace.workspaceId,
    sessionId: currentSession.value.sessionId,
    title: currentSession.value.title || `${props.workspace.name} 交接`,
    summary: latestRun?.latestSummary || latestAssistant || '本次会话暂无摘要',
    nextSteps: [
      '确认输出文件是否已经保存到工作区。',
      '如需继续修改，优先复用当前会话和上下文文件。',
      '将交接包发送给下一位协作者时，说明当前模式与模型配置。',
    ],
    messageIds: sessionMessages.value.map((item) => item.messageId),
    artifactIds: sessionArtifacts.value.map((item) => item.artifactId),
  })
  message.success(`交接包已导出到 ${result.outputDir}`)
}

function handleRuntimeEvent(event: DesktopRuntimeEvent) {
  if (!props.workspace || event.workspaceId !== props.workspace.workspaceId) return
  liveEvents.value = [...liveEvents.value, event]
  if (event.type === 'message.delta') {
    liveAssistantMessage.value += String(event.payload.delta || '')
  }
  if (event.type === 'message.completed') {
    liveAssistantMessage.value = ''
    if (currentSessionId.value === event.sessionId) {
      loadSessionDetail(event.sessionId).catch(() => {})
    }
  }
  if (event.type === 'tool.proposed') {
    pendingTool.value = {
      runId: event.runId,
      toolCallId: String(event.payload.toolCallId || ''),
      summary: String(event.payload.summary || ''),
      target: String(event.payload.target || ''),
      overwrite: Boolean(event.payload.overwrite),
      contentPreview: String(event.payload.contentPreview || ''),
    }
  }
  if (event.type === 'tool.completed' || event.type === 'artifact.created') {
    pendingTool.value = null
    emit('artifactSaved')
    if (currentSessionId.value === event.sessionId) {
      loadSessionDetail(event.sessionId).catch(() => {})
    }
  }
  if (event.type === 'tool.rejected') {
    pendingTool.value = null
  }
  if (event.type === 'run.completed' || event.type === 'run.failed') {
    if (currentSessionId.value === event.sessionId) {
      loadSessionDetail(event.sessionId).catch(() => {})
      loadSessions().catch(() => {})
    }
  }
}

watch(
  () => props.workspace?.workspaceId,
  () => {
    currentSessionId.value = ''
    contextRefs.value = []
    pendingTool.value = null
    liveEvents.value = []
    liveAssistantMessage.value = ''
    if (props.workspace) {
      refreshAll().catch(() => {})
    }
  },
  { immediate: true },
)

watch(currentSessionId, (sessionId) => {
  if (!sessionId) return
  loadSessionDetail(sessionId).catch(() => {})
})

onMounted(() => {
  unsubscribeRuntime = desktopApi.runtime.onEvent(handleRuntimeEvent)
})

onBeforeUnmount(() => {
  unsubscribeRuntime?.()
})
</script>

<template>
  <div class="flex h-full flex-col rounded-3xl border border-stone-200 bg-white">
    <div class="border-b border-stone-100 px-4 py-3">
      <div class="flex items-center justify-between gap-2">
        <div>
          <div class="text-sm font-medium text-stone-700">智能体面板</div>
          <div class="mt-1 text-xs text-stone-400">
            ask / plan / agent 共用一条 Runtime 事件流，敏感写入动作必须审批。
          </div>
        </div>
        <NButton size="small" tertiary :loading="creatingSession" @click="createSession">新会话</NButton>
      </div>
    </div>

    <div class="border-b border-stone-100 px-4 py-3">
      <div class="grid gap-3">
        <NSelect
          v-model:value="currentSessionId"
          :options="sessions.map((item) => ({ label: item.title, value: item.sessionId }))"
          placeholder="选择会话"
        />
        <div class="flex gap-2">
          <NButton
            v-for="mode in ['ask', 'plan', 'agent']"
            :key="mode"
            size="small"
            :type="selectedMode === mode ? 'primary' : 'default'"
            @click="selectedMode = mode as DesktopSessionMode"
          >
            {{ mode }}
          </NButton>
          <NButton size="small" tertiary :disabled="!currentSession" @click="renameCurrentSession">改标题</NButton>
          <NButton size="small" tertiary :disabled="!currentSession" @click="exportHandoff">导出交接包</NButton>
        </div>
        <NSelect
          v-model:value="selectedModelProfileId"
          :options="modelOptions"
          placeholder="选择模型配置"
        />
        <div class="flex gap-2">
          <NButton size="small" tertiary :loading="testingModel" :disabled="!selectedModelProfileId" @click="testModel">
            测试模型
          </NButton>
          <NButton size="small" tertiary :disabled="!currentEntry || currentEntry.isDir" @click="addCurrentEntry">
            添加当前文件
          </NButton>
        </div>
        <div v-if="contextRefs.length" class="flex flex-wrap gap-2">
          <NTag
            v-for="refPath in contextRefs"
            :key="refPath"
            closable
            @close="removeContextRef(refPath)"
          >
            {{ refPath }}
          </NTag>
        </div>
      </div>
    </div>

    <div class="flex-1 overflow-hidden">
      <NScrollbar class="h-full">
        <div class="space-y-4 p-4">
          <NAlert v-if="!settings?.modelProfiles?.length" type="warning">
            还没有模型配置。先去设置页新增本地模型或 OpenAI 兼容接口。
          </NAlert>

          <div class="space-y-3">
            <div class="text-xs font-medium uppercase tracking-[0.22em] text-stone-500">会话消息</div>
            <NEmpty v-if="!sessionMessages.length && !liveAssistantMessage" description="还没有消息，输入任务开始共创" />
            <div
              v-for="item in sessionMessages"
              :key="item.messageId"
              class="rounded-2xl border px-3 py-2 text-sm"
              :class="item.role === 'user' ? 'border-stone-200 bg-stone-50' : 'border-amber-200 bg-amber-50'"
            >
              <div class="mb-1 flex items-center justify-between text-xs text-stone-500">
                <span>{{ item.role === 'user' ? '你' : '智能体' }}</span>
                <span>{{ item.status }}</span>
              </div>
              <pre class="whitespace-pre-wrap break-words font-sans">{{ item.content }}</pre>
            </div>
            <div
              v-if="liveAssistantMessage"
              class="rounded-2xl border border-sky-200 bg-sky-50 px-3 py-2 text-sm"
            >
              <div class="mb-1 text-xs text-sky-600">智能体生成中</div>
              <pre class="whitespace-pre-wrap break-words font-sans">{{ liveAssistantMessage }}</pre>
            </div>
          </div>

          <NDivider />

          <div class="space-y-3">
            <div class="text-xs font-medium uppercase tracking-[0.22em] text-stone-500">任务事件</div>
            <NEmpty v-if="!sortedEvents.length" description="等待任务开始" />
            <div
              v-for="event in sortedEvents.slice(-12)"
              :key="event.eventId"
              class="rounded-2xl border border-stone-200 bg-white px-3 py-2 text-xs text-stone-600"
            >
              <div class="font-medium text-stone-800">{{ event.type }}</div>
              <div class="mt-1 whitespace-pre-wrap break-words">{{ JSON.stringify(event.payload) }}</div>
            </div>
          </div>

          <div v-if="pendingTool" class="space-y-3 rounded-2xl border border-amber-300 bg-amber-50 p-3">
            <div class="text-sm font-medium text-amber-900">待审批动作</div>
            <div class="text-xs leading-6 text-amber-900">
              <div>{{ pendingTool.summary }}</div>
              <div>目标文件：{{ pendingTool.target }}</div>
              <div v-if="pendingTool.overwrite">该动作可能覆盖已有文件。</div>
            </div>
            <pre class="max-h-40 overflow-auto whitespace-pre-wrap rounded-xl bg-white p-2 text-xs text-stone-700">{{ pendingTool.contentPreview }}</pre>
            <div class="flex gap-2">
              <NButton size="small" type="primary" @click="approvePendingTool(false)">批准写入</NButton>
              <NButton size="small" tertiary @click="approvePendingTool(true)">另存为</NButton>
              <NButton size="small" tertiary @click="rejectPendingTool">拒绝</NButton>
            </div>
          </div>

          <div class="space-y-3">
            <div class="text-xs font-medium uppercase tracking-[0.22em] text-stone-500">结果产物</div>
            <NEmpty v-if="!sessionArtifacts.length" description="当前会话还没有产物" />
            <div
              v-for="artifact in sessionArtifacts"
              :key="artifact.artifactId"
              class="flex items-center justify-between rounded-2xl border border-stone-200 bg-stone-50 px-3 py-2"
            >
              <div class="min-w-0">
                <div class="truncate text-sm font-medium text-stone-800">{{ artifact.title }}</div>
                <div class="truncate text-xs text-stone-500">{{ artifact.pathOrRef }}</div>
              </div>
              <NButton size="small" tertiary @click="openArtifact(artifact)">打开</NButton>
            </div>
          </div>

          <div class="space-y-3">
            <div class="text-xs font-medium uppercase tracking-[0.22em] text-stone-500">敏感动作记录</div>
            <NEmpty v-if="!workspaceActions.length" description="暂无敏感动作" />
            <div
              v-for="action in workspaceActions.slice(0, 6)"
              :key="action.actionId"
              class="rounded-2xl border border-stone-200 bg-white px-3 py-2 text-xs text-stone-600"
            >
              <div class="flex items-center justify-between">
                <span class="font-medium text-stone-800">{{ action.summary }}</span>
                <NTag size="small">{{ action.status }}</NTag>
              </div>
              <div class="mt-1 break-all">{{ action.target }}</div>
            </div>
          </div>
        </div>
      </NScrollbar>
    </div>

    <div class="border-t border-stone-100 p-4">
      <NInput
        v-model:value="composer"
        type="textarea"
        :autosize="{ minRows: 3, maxRows: 6 }"
        placeholder="描述你要和智能体一起完成的任务"
      />
      <NSpace class="mt-3" justify="space-between" align="center">
        <div class="text-xs text-stone-500">
          {{ currentEntry && !currentEntry.isDir ? `当前文件：${currentEntry.relativePath}` : '可从文件树添加上下文文件' }}
        </div>
        <NButton type="primary" strong :disabled="!canSubmit" :loading="sending || loading" @click="submitRun">
          执行 {{ selectedMode }}
        </NButton>
      </NSpace>
    </div>
  </div>
</template>
