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
  NTag,
  useMessage,
} from 'naive-ui'
import { Marked } from 'marked'
import { desktopApi } from '../api/desktop'
import type {
  DesktopFileEntry,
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
const localSessions = ref<DesktopSession[]>([])
const currentSessionKey = ref('')
const chatMessages = ref<DesktopMessage[]>([])
const logSummary = ref('')
const liveRemoteReply = ref('')
const loading = ref(false)
const sending = ref(false)
const uploading = ref(false)
const streamStatus = ref<'idle' | 'connecting' | 'connected' | 'error'>('idle')
const composer = ref('')
const renameSessionVisible = ref(false)
const deleteSessionVisible = ref(false)
const renamingSession = ref(false)
const deletingSession = ref(false)
const renameSessionTitle = ref('')
const scrollbarRef = ref<InstanceType<typeof NScrollbar> | null>(null)
const messageEndRef = ref<HTMLElement | null>(null)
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

const currentLocalSession = computed(
  () =>
    localSessions.value.find((item) => item.backendSessionKey === currentSessionKey.value) || null,
)

const currentRemoteSession = computed(
  () => remoteSessions.value.find((item) => item.sessionKey === currentSessionKey.value) || null,
)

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
      } else {
        chatMessages.value = []
      }
    } else {
      remoteSessions.value = []
      localSessions.value = []
      chatMessages.value = []
      currentSessionKey.value = ''
      logSummary.value = ''
      syncSelectedSession()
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
  if (!props.workspace.remoteInstanceId) return
  const content = composer.value.trim()
  if (!content && pendingAttachments.value.length === 0) return
  sending.value = true
  try {
    const result = await desktopApi.cloud.sendChatMessage({
      instanceId: props.workspace.remoteInstanceId,
      sessionKey: currentSessionKey.value || undefined,
      message: content || '（发送了附件）',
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

function startNewSession() {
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
    syncSelectedSession()
    if (!sessionKey) {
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
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col overflow-hidden">
    <div class="flex items-center justify-between border-b border-[var(--desktop-border)] px-4 py-3">
      <div class="min-w-0">
        <div class="desktop-kicker">Remote Chat</div>
        <div class="mt-1 text-sm font-semibold text-[var(--desktop-text)]">
          {{ workspace.shellName || workspace.name }}
        </div>
        <div class="mt-1 flex flex-wrap items-center gap-2 text-xs text-[var(--desktop-soft)]">
          <span>{{ workspace.remoteInstanceId }}</span>
          <NTag size="small" :type="streamStatus === 'error' ? 'error' : streamStatus === 'connected' ? 'success' : 'default'" :bordered="false">
            {{ streamStatus }}
          </NTag>
        </div>
      </div>
      <div class="flex gap-2">
        <NButton size="small" tertiary @click="refresh">刷新</NButton>
        <NButton size="small" tertiary :disabled="!currentSessionKey" @click="exportHandoff">
          导出交接
        </NButton>
      </div>
    </div>

    <NAlert v-if="!cloudSession?.loggedIn" type="warning" class="m-4 mb-0">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>当前未登录云端账号，请先去设置页完成登录。</span>
        <NButton size="small" tertiary @click="router.push('/desktop/settings')">去设置页</NButton>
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
            <div class="flex flex-wrap gap-2">
              <NButton size="small" tertiary :disabled="!currentEntry || currentEntry.isDir" @click="attachCurrentRemoteFile">
                附加当前文件
              </NButton>
              <NButton size="small" tertiary :loading="uploading" :disabled="!cloudSession?.loggedIn" @click="uploadLocalFiles">
                上传本地文件
              </NButton>
            </div>
          </div>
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
              {{
                currentEntry && !currentEntry.isDir
                  ? `当前远程文件：${currentEntry.relativePath}`
                  : '未附加当前文件'
              }}
            </div>
            <NButton
              type="primary"
              strong
              :loading="sending"
              :disabled="!cloudSession?.loggedIn || (!composer.trim() && pendingAttachments.length === 0)"
              @click="sendMessage"
            >
              发送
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
