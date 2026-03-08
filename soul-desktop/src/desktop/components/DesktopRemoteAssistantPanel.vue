<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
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
  DesktopFileEntry,
  DesktopMessage,
  DesktopSession,
  DesktopWorkspace,
} from '../types'

const props = defineProps<{
  workspace: DesktopWorkspace
  currentEntry?: DesktopFileEntry | null
}>()

const message = useMessage()
const cloudSession = ref<Awaited<ReturnType<typeof desktopApi.cloud.getSession>> | null>(null)
const remoteSessions = ref<Array<{
  sessionKey: string
  title: string | null
  messageCount: number
  lastMessageAt: string | null
  firstMessage: string | null
}>>([])
const localSessions = ref<DesktopSession[]>([])
const currentSessionKey = ref('')
const chatMessages = ref<DesktopMessage[]>([])
const liveRemoteReply = ref('')
const streamStatus = ref('idle')
const logSummary = ref('')
const composer = ref('')
const pendingAttachments = ref<Array<{
  type: 'image' | 'file'
  name: string
  path: string
  size: number
  mimeType?: string | null
}>>([])
const loading = ref(false)
const sending = ref(false)
const streamChannelId = crypto.randomUUID()

let unsubscribeCloud: (() => void) | null = null

const sessionOptions = computed(() =>
  remoteSessions.value.map((item) => ({
    label: item.title || item.firstMessage || item.sessionKey,
    value: item.sessionKey,
  })),
)

const currentLocalSession = computed(() =>
  localSessions.value.find((item) => item.backendSessionKey === currentSessionKey.value) || null,
)

async function loadRemoteSessions() {
  remoteSessions.value = await desktopApi.cloud.listChatSessions(
    props.workspace.remoteInstanceId || '',
  )
  localSessions.value = await desktopApi.sessions.list(props.workspace.workspaceId)
  if (!currentSessionKey.value && remoteSessions.value[0]) {
    currentSessionKey.value = remoteSessions.value[0].sessionKey
  }
}

async function loadRemoteMessages() {
  if (!props.workspace.remoteInstanceId || !currentSessionKey.value) {
    chatMessages.value = []
    return
  }
  chatMessages.value = await desktopApi.cloud.listChatMessages(
    props.workspace.remoteInstanceId,
    currentSessionKey.value,
  )
  localSessions.value = await desktopApi.sessions.list(props.workspace.workspaceId)
}

async function loadRemoteLogs() {
  if (!props.workspace.remoteInstanceId) return
  const result = await desktopApi.cloud.getRemoteLogSummary(props.workspace.remoteInstanceId)
  logSummary.value = result.logs
}

async function refresh() {
  loading.value = true
  try {
    cloudSession.value = await desktopApi.cloud.getSession()
    if (cloudSession.value.loggedIn && props.workspace.remoteInstanceId) {
      await loadRemoteSessions()
      await loadRemoteLogs()
      if (currentSessionKey.value) {
        await loadRemoteMessages()
      }
    }
  } finally {
    loading.value = false
  }
}

async function startStream() {
  if (!props.workspace.remoteInstanceId || !currentSessionKey.value) return
  await desktopApi.cloud.stopChatStream(streamChannelId)
  streamStatus.value = 'connecting'
  liveRemoteReply.value = ''
  await desktopApi.cloud.startChatStream(
    props.workspace.remoteInstanceId,
    currentSessionKey.value,
    streamChannelId,
  )
}

async function sendMessage() {
  if (!props.workspace.remoteInstanceId || !composer.value.trim()) return
  sending.value = true
  try {
    const result = await desktopApi.cloud.sendChatMessage({
      instanceId: props.workspace.remoteInstanceId,
      sessionKey: currentSessionKey.value || undefined,
      message: composer.value.trim(),
      attachments: pendingAttachments.value,
    })
    composer.value = ''
    pendingAttachments.value = []
    currentSessionKey.value = result.sessionKey
    await loadRemoteSessions()
    await startStream()
    await loadRemoteMessages()
  } catch (error) {
    message.error(error instanceof Error ? error.message : '发送失败')
  } finally {
    sending.value = false
  }
}

function attachCurrentRemoteFile() {
  const entry = props.currentEntry
  if (!entry || entry.isDir) return
  if (pendingAttachments.value.some((item) => item.path === entry.relativePath)) return
  pendingAttachments.value = [
    ...pendingAttachments.value,
    {
      type: 'file',
      name: entry.name,
      path: entry.relativePath,
      size: entry.size,
    },
  ]
}

async function uploadLocalFiles() {
  if (!props.workspace.remoteInstanceId) return
  const localPaths = await desktopApi.app.selectFiles()
  if (!localPaths.length) return
  const result = await desktopApi.cloud.uploadFiles(
    props.workspace.remoteInstanceId,
    localPaths,
    props.workspace.remoteRootPath || '',
  )
  pendingAttachments.value = [
    ...pendingAttachments.value,
    ...result.uploaded.map((item) => ({
      type: 'file' as const,
      name: item.split('/').pop() || item,
      path: item,
      size: 0,
    })),
  ]
  message.success(`已上传 ${result.uploaded.length} 个文件`)
}

function removeAttachment(targetPath: string) {
  pendingAttachments.value = pendingAttachments.value.filter((item) => item.path !== targetPath)
}

async function renameSession() {
  if (!props.workspace.remoteInstanceId || !currentSessionKey.value) return
  const current = remoteSessions.value.find((item) => item.sessionKey === currentSessionKey.value)
  const title = window.prompt('输入远程会话标题', current?.title || '')?.trim()
  if (!title) return
  await desktopApi.cloud.renameChatSession(
    props.workspace.remoteInstanceId,
    currentSessionKey.value,
    title,
  )
  await loadRemoteSessions()
}

async function deleteSession() {
  if (!props.workspace.remoteInstanceId || !currentSessionKey.value) return
  if (!window.confirm('确认删除当前远程会话？')) return
  await desktopApi.cloud.deleteChatSession(
    props.workspace.remoteInstanceId,
    currentSessionKey.value,
  )
  currentSessionKey.value = ''
  chatMessages.value = []
  await loadRemoteSessions()
}

async function exportHandoff() {
  if (!currentLocalSession.value) {
    message.error('当前远程会话尚未同步到本地索引，先刷新一次消息')
    return
  }
  const summary =
    chatMessages.value
      .filter((item) => item.role === 'assistant')
      .slice(-1)[0]?.content || '远程会话交接摘要'
  const nextSteps = [
    '确认远程实例当前状态是否稳定。',
    '检查本次会话涉及的远程文件是否已保存。',
    '如需继续执行，请在同一远程会话中继续。',
  ]
  const result = await desktopApi.handoff.export({
    workspaceId: props.workspace.workspaceId,
    sessionId: currentLocalSession.value.sessionId,
    title: currentLocalSession.value.title || '远程会话交接',
    summary,
    nextSteps,
    messageIds: chatMessages.value.map((item) => item.messageId),
    artifactIds: [],
  })
  message.success(`交接包已导出到 ${result.outputDir}`)
}

function handleCloudEvent(event: Parameters<Parameters<typeof desktopApi.cloud.onEvent>[0]>[0]) {
  if (event.channelId !== streamChannelId) return
  if (event.type === 'connected') {
    streamStatus.value = 'connected'
    return
  }
  if (event.type === 'token') {
    liveRemoteReply.value += String(event.payload.delta || event.payload.content || event.payload.text || '')
    return
  }
  if (event.type === 'message') {
    liveRemoteReply.value = ''
    streamStatus.value = 'idle'
    loadRemoteMessages().catch(() => {})
    loadRemoteSessions().catch(() => {})
    return
  }
  if (event.type === 'error') {
    streamStatus.value = 'error'
    message.error(String(event.payload.message || '远程消息流异常'))
  }
}

watch(
  () => currentSessionKey.value,
  (sessionKey) => {
    if (!sessionKey) return
    loadRemoteMessages().catch(() => {})
    startStream().catch(() => {})
  },
)

watch(
  () => props.workspace.workspaceId,
  () => {
    currentSessionKey.value = ''
    pendingAttachments.value = []
    liveRemoteReply.value = ''
    refresh().catch(() => {})
  },
  { immediate: true },
)

onMounted(() => {
  unsubscribeCloud = desktopApi.cloud.onEvent(handleCloudEvent)
})

onBeforeUnmount(() => {
  unsubscribeCloud?.()
  desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
})
</script>

<template>
  <div class="flex h-full flex-col rounded-3xl border border-stone-200 bg-white">
    <div class="border-b border-stone-100 px-4 py-3">
      <div class="flex items-center justify-between gap-2">
        <div>
          <div class="text-sm font-medium text-stone-700">远程协作面板</div>
          <div class="mt-1 text-xs text-stone-400">
            远程侧只展示消息流、连接状态、附件和日志摘要，不伪造本地任务步骤。
          </div>
        </div>
        <NTag size="small">{{ streamStatus }}</NTag>
      </div>
    </div>

    <div class="border-b border-stone-100 px-4 py-3">
      <div class="grid gap-3">
        <NAlert v-if="!cloudSession?.loggedIn" type="warning">
          当前未登录云端账号，请先去设置页完成登录。
        </NAlert>
        <NSelect
          v-model:value="currentSessionKey"
          :options="sessionOptions"
          placeholder="选择远程会话"
          :disabled="!cloudSession?.loggedIn"
        />
        <div class="flex gap-2">
          <NButton size="small" tertiary :disabled="!currentSessionKey" @click="renameSession">改标题</NButton>
          <NButton size="small" tertiary :disabled="!currentSessionKey" @click="deleteSession">删除会话</NButton>
          <NButton size="small" tertiary :disabled="!currentSessionKey" @click="exportHandoff">导出交接包</NButton>
        </div>
        <div class="flex gap-2">
          <NButton size="small" tertiary :disabled="!currentEntry || currentEntry.isDir" @click="attachCurrentRemoteFile">
            附加当前远程文件
          </NButton>
          <NButton size="small" tertiary :disabled="!cloudSession?.loggedIn" @click="uploadLocalFiles">上传本地文件</NButton>
        </div>
        <div v-if="pendingAttachments.length" class="flex flex-wrap gap-2">
          <NTag
            v-for="attachment in pendingAttachments"
            :key="attachment.path"
            closable
            @close="removeAttachment(attachment.path)"
          >
            {{ attachment.name }}
          </NTag>
        </div>
      </div>
    </div>

    <div class="flex-1 overflow-hidden">
      <NScrollbar class="h-full">
        <div class="space-y-4 p-4">
          <div class="space-y-3">
            <div class="text-xs font-medium uppercase tracking-[0.22em] text-stone-500">远程消息</div>
            <NEmpty v-if="!chatMessages.length && !liveRemoteReply" description="还没有远程消息" />
            <div
              v-for="item in chatMessages"
              :key="item.messageId"
              class="rounded-2xl border px-3 py-2 text-sm"
              :class="item.role === 'user' ? 'border-stone-200 bg-stone-50' : 'border-sky-200 bg-sky-50'"
            >
              <div class="mb-1 text-xs text-stone-500">{{ item.role === 'user' ? '你' : '远程智能体' }}</div>
              <pre class="whitespace-pre-wrap break-words font-sans">{{ item.content }}</pre>
            </div>
            <div v-if="liveRemoteReply" class="rounded-2xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm">
              <div class="mb-1 text-xs text-emerald-700">远程回复中</div>
              <pre class="whitespace-pre-wrap break-words font-sans">{{ liveRemoteReply }}</pre>
            </div>
          </div>

          <div class="space-y-3">
            <div class="text-xs font-medium uppercase tracking-[0.22em] text-stone-500">日志摘要</div>
            <NEmpty v-if="!logSummary" description="暂无日志摘要" />
            <pre
              v-else
              class="max-h-56 overflow-auto whitespace-pre-wrap rounded-2xl border border-stone-200 bg-stone-50 p-3 text-xs text-stone-600"
            >{{ logSummary }}</pre>
          </div>
        </div>
      </NScrollbar>
    </div>

    <div class="border-t border-stone-100 p-4">
      <NInput
        v-model:value="composer"
        type="textarea"
        :autosize="{ minRows: 3, maxRows: 5 }"
        placeholder="向远程 Shell 工作区发送消息"
      />
      <NSpace class="mt-3" justify="space-between" align="center">
        <div class="text-xs text-stone-500">
          {{ currentEntry && !currentEntry.isDir ? `当前远程文件：${currentEntry.relativePath}` : '可附加远程文件或上传本地文件' }}
        </div>
        <NButton type="primary" strong :loading="sending || loading" :disabled="!cloudSession?.loggedIn || !composer.trim()" @click="sendMessage">
          发送到远程
        </NButton>
      </NSpace>
    </div>
  </div>
</template>
