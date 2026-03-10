<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NEmpty,
  NInput,
  NModal,
  NScrollbar,
  NSelect,
  NSpin,
  NTag,
  useMessage,
} from 'naive-ui'
import { Marked } from 'marked'
import { desktopApi } from '../api/desktop'
import type {
  DesktopFileEntry,
  DesktopRemoteInstanceModelBinding,
  DesktopMessage,
  DesktopSession,
  DesktopWorkspace,
} from '../types'
import DesktopConfirmModal from './DesktopConfirmModal.vue'
import {
  deriveRemoteUploadDir,
  resolveRemoteSessionId,
  resolveRemoteSessionKey,
} from '../utils/remote-workspace.mjs'

const props = defineProps<{
  workspace: DesktopWorkspace
  currentEntry?: DesktopFileEntry | null
  initialSessionId?: string | null
}>()

const emit = defineEmits<{
  (e: 'session-changed', sessionId: string | null): void
  (e: 'files-changed'): void
}>()

const router = useRouter()
const message = useMessage()
const marked = new Marked()
const cloudSession = ref<Awaited<ReturnType<typeof desktopApi.cloud.getSession>> | null>(null)
const remoteSessions = ref<Array<{
  sessionKey: string
  title: string | null
  messageCount: number
  lastMessageAt: string | null
  firstMessage: string | null
}>>([])
const remoteInstanceModels = ref<DesktopRemoteInstanceModelBinding[]>([])
const localSessions = ref<DesktopSession[]>([])
const currentSessionKey = ref('')
const currentModelFullName = ref<string | null>(null)
const chatMessages = ref<DesktopMessage[]>([])
const logSummary = ref('')
const liveRemoteReply = ref('')
const loading = ref(false)
const loadingModels = ref(false)
const sending = ref(false)
const uploading = ref(false)
const streamStatus = ref<'idle' | 'connecting' | 'connected' | 'error'>('idle')
const awaitingRemoteReply = ref(false)
const slowRemoteReply = ref(false)
const pendingReplyMessageId = ref<string | null>(null)
const pendingReplySessionKey = ref<string | null>(null)
const composer = ref('')
const renameSessionVisible = ref(false)
const deleteSessionVisible = ref(false)
const renamingSession = ref(false)
const deletingSession = ref(false)
const renameSessionTitle = ref('')
const scrollbarRef = ref<InstanceType<typeof NScrollbar> | null>(null)
const messageEndRef = ref<HTMLElement | null>(null)
const remoteModelError = ref('')
const pendingAttachments = ref<
  Array<{
    type: 'image' | 'file'
    name: string
    path: string
    size: number
    mimeType?: string | null
  }>
>([])
const streamChannelId = crypto.randomUUID()

let unsubscribeCloud: (() => void) | null = null
let slowReplyTimer: number | null = null
let replyPollTimer: number | null = null

const currentLocalSession = computed(
  () =>
    localSessions.value.find((item) => item.backendSessionKey === currentSessionKey.value) || null,
)

const currentRemoteSession = computed(
  () => remoteSessions.value.find((item) => item.sessionKey === currentSessionKey.value) || null,
)

const modelOptions = computed(() =>
  remoteInstanceModels.value.map((item) => ({
    label: item.providerDisplayName
      ? `${item.displayName} · ${item.providerDisplayName}`
      : item.displayName,
    value: item.fullName,
  })),
)

const currentModelBinding = computed(
  () =>
    remoteInstanceModels.value.find((item) => item.fullName === currentModelFullName.value) || null,
)

const composerStatusText = computed(() => {
  const parts = []
  if (awaitingRemoteReply.value) {
    parts.push(
      slowRemoteReply.value
        ? '远程模型回复较慢，仍在等待结果'
        : '远程模型正在处理这条消息',
    )
  }
  if (currentModelBinding.value) {
    parts.push(`当前聊天模型：${currentModelBinding.value.displayName}`)
  }
  if (props.currentEntry && !props.currentEntry.isDir) {
    parts.push(`当前远程文件：${props.currentEntry.relativePath}`)
  }
  return parts.join(' · ') || '未附加当前文件'
})

const pendingReplyNotice = computed(() => {
  if (!awaitingRemoteReply.value) return ''
  return slowRemoteReply.value
    ? '远程实例已经收到消息，Gemini 这次响应较慢，我会继续自动刷新结果。'
    : '远程实例已经收到消息，正在等待模型回复。'
})

function syncSelectedSession() {
  emit('session-changed', resolveRemoteSessionId(currentSessionKey.value, localSessions.value))
}

function formatTime(iso: string | null) {
  if (!iso) return ''
  return new Date(iso).toLocaleString()
}

function renderMarkdown(content: string) {
  try {
    return marked.parse(content || '') as string
  } catch {
    return content
  }
}

function scrollToBottom(force = false) {
  nextTick(() => {
    messageEndRef.value?.scrollIntoView({ block: 'end', behavior: force ? 'auto' : 'smooth' })
    scrollbarRef.value?.scrollTo({
      top: Number.MAX_SAFE_INTEGER,
      behavior: force ? 'auto' : 'smooth',
    })
  })
}

async function loadRemoteSessions() {
  remoteSessions.value = await desktopApi.cloud.listChatSessions(
    props.workspace.remoteInstanceId || '',
  )
  localSessions.value = await desktopApi.sessions.list(props.workspace.workspaceId)

  const restoredKey = resolveRemoteSessionKey(props.initialSessionId || null, localSessions.value)
  const currentExists = remoteSessions.value.some((item) => item.sessionKey === currentSessionKey.value)
  if (!currentExists) {
    currentSessionKey.value =
      (restoredKey && remoteSessions.value.some((item) => item.sessionKey === restoredKey)
        ? restoredKey
        : remoteSessions.value[0]?.sessionKey) || ''
  }
  syncSelectedSession()
}

async function loadRemoteInstanceModels() {
  if (!props.workspace.remoteInstanceId) {
    remoteInstanceModels.value = []
    currentModelFullName.value = null
    remoteModelError.value = ''
    return
  }
  loadingModels.value = true
  remoteModelError.value = ''
  try {
    const bindings = await desktopApi.cloud.listRemoteInstanceModels(
      props.workspace.remoteInstanceId,
    )
    remoteInstanceModels.value = bindings.filter((item) => item.fullName)
    const fallbackModel =
      remoteInstanceModels.value.find((item) => item.isDefault)?.fullName ||
      remoteInstanceModels.value[0]?.fullName ||
      null
    if (
      !currentModelFullName.value ||
      !remoteInstanceModels.value.some((item) => item.fullName === currentModelFullName.value)
    ) {
      currentModelFullName.value = fallbackModel
    }
  } catch (error) {
    remoteInstanceModels.value = []
    currentModelFullName.value = null
    remoteModelError.value =
      error instanceof Error ? error.message : '加载远程实例模型失败'
  } finally {
    loadingModels.value = false
  }
}

async function loadRemoteMessages() {
  if (!props.workspace.remoteInstanceId || !currentSessionKey.value) {
    chatMessages.value = []
    syncSelectedSession()
    return
  }
  chatMessages.value = await desktopApi.cloud.listChatMessages(
    props.workspace.remoteInstanceId,
    currentSessionKey.value,
  )
  localSessions.value = await desktopApi.sessions.list(props.workspace.workspaceId)
  syncSelectedSession()
  scrollToBottom(true)
}

function clearReplyTimers() {
  if (slowReplyTimer != null) {
    window.clearTimeout(slowReplyTimer)
    slowReplyTimer = null
  }
  if (replyPollTimer != null) {
    window.clearInterval(replyPollTimer)
    replyPollTimer = null
  }
}

function hasReplyAfterPending(messages = chatMessages.value) {
  if (!pendingReplyMessageId.value || !pendingReplySessionKey.value) return false
  if (currentSessionKey.value !== pendingReplySessionKey.value) return false
  const pendingIndex = messages.findIndex((item) => item.messageId === pendingReplyMessageId.value)
  if (pendingIndex < 0) return false
  return messages.slice(pendingIndex + 1).some((item) => item.role === 'assistant')
}

function finishReplyWait() {
  clearReplyTimers()
  awaitingRemoteReply.value = false
  slowRemoteReply.value = false
  pendingReplyMessageId.value = null
  pendingReplySessionKey.value = null
}

function beginReplyWait(messageId: string) {
  clearReplyTimers()
  pendingReplyMessageId.value = messageId
  pendingReplySessionKey.value = currentSessionKey.value
  awaitingRemoteReply.value = true
  slowRemoteReply.value = false
  slowReplyTimer = window.setTimeout(() => {
    slowRemoteReply.value = true
  }, 15000)
  replyPollTimer = window.setInterval(async () => {
    if (!props.workspace.remoteInstanceId || !currentSessionKey.value) return
    try {
      await loadRemoteMessages()
      if (hasReplyAfterPending()) {
        finishReplyWait()
        await loadRemoteSessions()
      }
    } catch {
      // Keep polling until the remote reply lands or the workspace changes.
    }
  }, 4000)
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
      await Promise.all([
        loadRemoteSessions(),
        loadRemoteLogs(),
        loadRemoteInstanceModels(),
      ])
      if (currentSessionKey.value) {
        await loadRemoteMessages()
      } else {
        chatMessages.value = []
      }
    } else {
      remoteSessions.value = []
      localSessions.value = []
      chatMessages.value = []
      remoteInstanceModels.value = []
      currentSessionKey.value = ''
      currentModelFullName.value = null
      logSummary.value = ''
      remoteModelError.value = ''
      syncSelectedSession()
    }
  } finally {
    loading.value = false
  }
}

async function startStream(sessionKey = currentSessionKey.value) {
  if (!props.workspace.remoteInstanceId || !sessionKey) return
  await desktopApi.cloud.stopChatStream(streamChannelId)
  streamStatus.value = 'connecting'
  liveRemoteReply.value = ''
  await desktopApi.cloud.startChatStream(
    props.workspace.remoteInstanceId,
    sessionKey,
    streamChannelId,
  )
}

async function sendMessage() {
  if (!props.workspace.remoteInstanceId) return
  if (awaitingRemoteReply.value) {
    message.warning('上一条远程消息还在处理中，请等待当前回复返回')
    return
  }
  const content = composer.value.trim()
  if (!content && pendingAttachments.value.length === 0) return
  sending.value = true
  try {
    const sessionKey = currentSessionKey.value || `session-${crypto.randomUUID().slice(0, 12)}`
    if (!currentSessionKey.value) {
      currentSessionKey.value = sessionKey
    }
    await startStream(sessionKey)
    const result = await desktopApi.cloud.sendChatMessage({
      instanceId: props.workspace.remoteInstanceId,
      sessionKey,
      message: content || '（发送了附件）',
      model: currentModelFullName.value,
      attachments: pendingAttachments.value,
    })
    composer.value = ''
    pendingAttachments.value = []
    currentSessionKey.value = result.sessionKey
    beginReplyWait(result.messageId)
    await loadRemoteSessions()
    await loadRemoteMessages()
    if (hasReplyAfterPending()) {
      finishReplyWait()
    }
  } catch (error) {
    finishReplyWait()
    message.error(error instanceof Error ? error.message : '发送失败')
  } finally {
    sending.value = false
  }
}

function startNewSession() {
  finishReplyWait()
  currentSessionKey.value = ''
  chatMessages.value = []
  liveRemoteReply.value = ''
  streamStatus.value = 'idle'
  syncSelectedSession()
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
  uploading.value = true
  try {
    const targetDir = deriveRemoteUploadDir(props.currentEntry || null, props.workspace.remoteRootPath || '')
    const result = await desktopApi.cloud.uploadFiles(
      props.workspace.remoteInstanceId,
      localPaths,
      targetDir,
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
    emit('files-changed')
    message.success(`已上传 ${result.uploaded.length} 个文件`)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '上传失败')
  } finally {
    uploading.value = false
  }
}

async function downloadAttachment(attachment: {
  path: string
  name: string
}) {
  if (!props.workspace.remoteInstanceId) return
  const targetDir = await desktopApi.app.selectDirectory()
  if (!targetDir) return
  const result = await desktopApi.cloud.downloadFile(
    props.workspace.remoteInstanceId,
    attachment.path,
    targetDir,
  )
  message.success(`已下载到 ${result.savedTo}`)
}

function removeAttachment(targetPath: string) {
  pendingAttachments.value = pendingAttachments.value.filter((item) => item.path !== targetPath)
}

function openRenameSession() {
  if (!currentRemoteSession.value) return
  renameSessionTitle.value = currentRemoteSession.value.title || currentRemoteSession.value.firstMessage || ''
  renameSessionVisible.value = true
}

async function submitRenameSession() {
  if (!props.workspace.remoteInstanceId || !currentSessionKey.value || !renameSessionTitle.value.trim()) return
  renamingSession.value = true
  try {
    await desktopApi.cloud.renameChatSession(
      props.workspace.remoteInstanceId,
      currentSessionKey.value,
      renameSessionTitle.value.trim(),
    )
    renameSessionVisible.value = false
    await loadRemoteSessions()
    message.success('远程会话标题已更新')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '更新远程会话标题失败')
  } finally {
    renamingSession.value = false
  }
}

async function confirmDeleteSession() {
  if (!props.workspace.remoteInstanceId || !currentSessionKey.value) return
  deletingSession.value = true
  try {
    await desktopApi.cloud.deleteChatSession(
      props.workspace.remoteInstanceId,
      currentSessionKey.value,
    )
    deleteSessionVisible.value = false
    startNewSession()
    await loadRemoteSessions()
    message.success('远程会话已删除')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '删除远程会话失败')
  } finally {
    deletingSession.value = false
  }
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
  const result = await desktopApi.handoff.export({
    workspaceId: props.workspace.workspaceId,
    sessionId: currentLocalSession.value.sessionId,
    title: currentLocalSession.value.title || '远程会话交接',
    summary,
    nextSteps: [
      '确认远程实例当前状态是否稳定。',
      '检查本次会话涉及的远程文件是否已保存。',
      '如需继续执行，请在同一远程会话中继续。',
    ],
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
    liveRemoteReply.value += String(
      event.payload.delta || event.payload.content || event.payload.text || '',
    )
    scrollToBottom()
    return
  }
  if (event.type === 'message') {
    liveRemoteReply.value = ''
    streamStatus.value = 'idle'
    loadRemoteMessages()
      .then(() => {
        if (hasReplyAfterPending()) {
          finishReplyWait()
        }
      })
      .catch(() => {})
    loadRemoteSessions().catch(() => {})
    return
  }
  if (event.type === 'error') {
    streamStatus.value = 'error'
    finishReplyWait()
    message.error(String(event.payload.message || '远程消息流异常'))
  }
}

watch(
  () => currentSessionKey.value,
  (sessionKey) => {
    syncSelectedSession()
    if (pendingReplySessionKey.value && sessionKey !== pendingReplySessionKey.value) {
      finishReplyWait()
    }
    if (!sessionKey) {
      finishReplyWait()
      chatMessages.value = []
      liveRemoteReply.value = ''
      streamStatus.value = 'idle'
      desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
      return
    }
    loadRemoteMessages().catch(() => {})
    startStream().catch(() => {})
  },
)

watch(
  () => props.workspace.workspaceId,
  () => {
    currentSessionKey.value = ''
    currentModelFullName.value = null
    remoteInstanceModels.value = []
    remoteModelError.value = ''
    pendingAttachments.value = []
    liveRemoteReply.value = ''
    finishReplyWait()
    refresh().catch(() => {})
  },
  { immediate: true },
)

onMounted(() => {
  unsubscribeCloud = desktopApi.cloud.onEvent(handleCloudEvent)
})

onBeforeUnmount(() => {
  unsubscribeCloud?.()
  clearReplyTimers()
  desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
})
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col overflow-hidden">
    <div class="flex items-center border-b border-[var(--desktop-border)] px-3 py-2">
      <div class="min-w-0 flex-1">
        <div class="flex items-center gap-1.5">
          <span class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">Remote Chat</span>
          <span class="truncate text-[12px] font-semibold text-[var(--desktop-text)]">{{ workspace.shellName || workspace.name }}</span>
          <NTag size="small" :type="streamStatus === 'error' ? 'error' : streamStatus === 'connected' ? 'success' : 'default'" :bordered="false">
            {{ streamStatus }}
          </NTag>
          <NTag v-if="currentModelBinding" size="small" :bordered="false" type="info">
            {{ currentModelBinding.displayName }}
          </NTag>
        </div>
      </div>
      <div class="flex shrink-0 gap-1">
        <NButton size="small" tertiary @click="refresh">刷新</NButton>
        <NButton size="small" tertiary :disabled="!currentSessionKey" @click="exportHandoff">
          导出交接
        </NButton>
      </div>
    </div>

    <NAlert v-if="!cloudSession?.loggedIn" type="warning" class="m-4 mb-0">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>当前未登录云端账号，请先前往登录页完成连接。</span>
        <NButton
          size="small"
          tertiary
          @click="router.push({ path: '/desktop/login', query: { redirect: `/desktop/workspaces/${props.workspace.workspaceId}` } })"
        >
          去登录页
        </NButton>
      </div>
    </NAlert>

    <div class="flex min-h-0 flex-1 overflow-hidden">
      <div class="flex w-[220px] shrink-0 flex-col border-r border-[var(--desktop-border)] bg-[rgba(246,241,234,0.65)]">
        <div class="flex items-center justify-between px-3 py-3">
          <div class="text-xs font-medium uppercase tracking-[0.22em] text-[var(--desktop-soft)]">会话</div>
          <NButton size="tiny" tertiary :disabled="!cloudSession?.loggedIn" @click="startNewSession">新建</NButton>
        </div>
        <div class="flex-1 overflow-auto px-2 pb-2">
          <div
            v-for="session in remoteSessions"
            :key="session.sessionKey"
            class="mb-2 cursor-pointer rounded-2xl border px-3 py-2 text-sm transition"
            :class="
              session.sessionKey === currentSessionKey
                ? 'border-[var(--desktop-border-strong)] bg-white shadow-[0_8px_20px_rgba(39,30,23,0.08)]'
                : 'border-transparent bg-transparent hover:border-[var(--desktop-border)] hover:bg-white/80'
            "
            @click="currentSessionKey = session.sessionKey"
          >
            <div class="truncate font-medium text-[var(--desktop-text)]">
              {{ session.title || session.firstMessage || session.sessionKey }}
            </div>
            <div class="mt-1 text-xs text-[var(--desktop-soft)]">
              {{ session.messageCount }} 条 · {{ formatTime(session.lastMessageAt) }}
            </div>
          </div>
          <NEmpty v-if="!remoteSessions.length && !loading" size="small" description="暂无远程会话" />
        </div>
        <div class="border-t border-[var(--desktop-border)] px-3 py-3">
          <div class="flex gap-2">
            <NButton size="small" tertiary class="flex-1" :disabled="!currentSessionKey" @click="openRenameSession">
              改标题
            </NButton>
            <NButton size="small" tertiary class="flex-1" :disabled="!currentSessionKey" @click="deleteSessionVisible = true">
              删除
            </NButton>
          </div>
          <div class="mt-3">
            <div class="text-xs font-medium uppercase tracking-[0.22em] text-[var(--desktop-soft)]">日志摘要</div>
            <div class="mt-2 max-h-40 overflow-auto rounded-2xl bg-white/75 p-3 text-xs leading-6 text-[var(--desktop-muted)]">
              {{ logSummary || '暂无日志摘要' }}
            </div>
          </div>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col overflow-hidden">
        <div class="border-b border-[var(--desktop-border)] px-4 py-3">
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="text-sm text-[var(--desktop-muted)]">
              远程侧只展示消息流、连接状态和附件，不伪造本地任务步骤。
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <NSelect
                v-model:value="currentModelFullName"
                :options="modelOptions"
                :loading="loadingModels"
                :disabled="!modelOptions.length"
                size="small"
                filterable
                class="min-w-[240px] flex-1 sm:flex-none"
                placeholder="选择聊天模型"
              />
              <NButton size="small" tertiary :disabled="!currentEntry || currentEntry.isDir" @click="attachCurrentRemoteFile">
                附加当前文件
              </NButton>
              <NButton size="small" tertiary :loading="uploading" :disabled="!cloudSession?.loggedIn" @click="uploadLocalFiles">
                上传本地文件
              </NButton>
            </div>
          </div>
          <NAlert v-if="remoteModelError" type="warning" class="mt-3">
            {{ remoteModelError }}
          </NAlert>
          <NAlert
            v-else-if="cloudSession?.loggedIn && !loadingModels && !modelOptions.length"
            type="warning"
            class="mt-3"
          >
            这台远程实例还没有绑定模型，当前聊天将回退到服务端默认模型。
          </NAlert>
          <div v-if="pendingAttachments.length" class="mt-3 flex flex-wrap gap-2">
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

        <NScrollbar ref="scrollbarRef" class="flex-1 px-4 py-4">
          <NSpin :show="loading">
            <NEmpty
              v-if="!chatMessages.length && !liveRemoteReply"
              description="发送一条消息开始远程协作"
              class="mt-10"
            />
            <div
              v-for="item in chatMessages"
              :key="item.messageId"
              class="mb-4"
              :class="item.role === 'user' ? 'flex justify-end' : ''"
            >
              <div
                class="max-w-[88%] rounded-2xl px-3 py-3 text-sm sm:max-w-[78%]"
                :class="
                  item.role === 'user'
                    ? 'bg-[var(--desktop-brand)] text-white'
                    : 'border border-[var(--desktop-border)] bg-[var(--desktop-panel)] text-[var(--desktop-text)]'
                "
              >
                <div
                  class="prose prose-sm max-w-none"
                  :class="item.role === 'user' ? 'prose-invert' : ''"
                  v-html="renderMarkdown(item.content)"
                />
                <div
                  v-if="item.attachments?.length"
                  class="mt-3 flex flex-col gap-2"
                >
                  <button
                    v-for="attachment in item.attachments"
                    :key="`${item.messageId}:${attachment.path}`"
                    type="button"
                    class="rounded-xl border border-current/10 px-3 py-2 text-left text-xs opacity-90 transition hover:opacity-100"
                    @click="downloadAttachment(attachment)"
                  >
                    <div class="font-medium">{{ attachment.name }}</div>
                    <div class="mt-1 opacity-70">{{ attachment.path }}</div>
                  </button>
                </div>
                <div class="mt-2 text-xs opacity-60">{{ formatTime(item.createdAt) }}</div>
              </div>
            </div>
            <div v-if="liveRemoteReply" class="mb-4">
              <div class="max-w-[88%] rounded-2xl border border-emerald-200 bg-emerald-50 px-3 py-3 text-sm text-[var(--desktop-text)] sm:max-w-[78%]">
                <div class="prose prose-sm max-w-none" v-html="renderMarkdown(liveRemoteReply)" />
              </div>
            </div>
            <div ref="messageEndRef" class="h-px w-full" />
          </NSpin>
        </NScrollbar>

        <div class="border-t border-[var(--desktop-border)] px-4 py-3">
          <NInput
            v-model:value="composer"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 5 }"
            placeholder="输入消息。支持附加当前远程文件或上传本地文件。"
            @keydown.enter.prevent="($event.shiftKey ? null : sendMessage())"
          />
            <div class="mt-3 flex items-center justify-between gap-3">
              <div class="text-xs text-[var(--desktop-soft)]">
                {{ composerStatusText }}
              </div>
              <NTag v-if="pendingReplyNotice" size="small" :bordered="false" type="warning">
                {{ pendingReplyNotice }}
              </NTag>
              <NButton
                type="primary"
                strong
                :loading="sending"
                :disabled="
                  !cloudSession?.loggedIn ||
                  awaitingRemoteReply ||
                  (!composer.trim() && pendingAttachments.length === 0)
                "
                @click="sendMessage"
              >
                {{ awaitingRemoteReply ? '等待回复' : '发送' }}
              </NButton>
            </div>
        </div>
      </div>
    </div>

    <NModal
      v-model:show="renameSessionVisible"
      preset="card"
      :style="{ width: '440px', maxWidth: 'calc(100vw - 32px)' }"
      title="重命名远程会话"
    >
      <NInput v-model:value="renameSessionTitle" placeholder="输入会话标题" />
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="renameSessionVisible = false">取消</NButton>
          <NButton type="primary" strong :loading="renamingSession" @click="submitRenameSession">
            保存
          </NButton>
        </div>
      </template>
    </NModal>

    <DesktopConfirmModal
      v-model:show="deleteSessionVisible"
      title="删除远程会话"
      message="删除后将移除当前远程会话索引，无法在桌面端继续恢复。"
      confirm-text="确认删除"
      danger
      @confirm="confirmDeleteSession"
    />
  </div>
</template>
