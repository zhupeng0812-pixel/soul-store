<script setup lang="ts">
import { ref, onMounted, onUnmounted, nextTick, watch, computed } from 'vue'
import { useRoute } from 'vue-router'
import {
  NButton,
  NInput,
  NSpace,
  NSpin,
  NTag,
  NScrollbar,
  NEmpty,
  NDrawer,
  NDrawerContent,
  NDropdown,
  NPopconfirm,
  NTooltip,
  useMessage,
} from 'naive-ui'
import { Marked } from 'marked'
import { markedHighlight } from 'marked-highlight'
import hljs from 'highlight.js'
import {
  sendChatMessage,
  listChatMessages,
  listChatSessions,
  openChatStream,
  deleteChatSession,
  updateChatSessionTitle,
} from '../../api/chat'
import { uploadOpenClawFile } from '../../api/openclaw'
import { getOpenClawInstance } from '../../api/openclaw'
import type {
  ChatAttachment,
  ChatMessageResponse,
  ChatReasoningEventPayload,
  ChatSessionResponse,
  ChatStatusEventPayload,
  ChatToolEventPayload,
  OpenClawInstanceResponse,
} from '../../types'
import { formatDate } from '../../utils/format'
import { exportChatAsMarkdown, exportChatAsJson, triggerBrowserDownload } from '../../utils/chatExport'
import { useResponsive } from '../../composables/useResponsive'
import { useAuthStore } from '../../stores/auth'
import { isAdmin } from '../../utils/permission'
import { buildSessionListItems, formatMessageForCopy, formatMessageForQuote } from './chatViewHelpers'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import ChatFileCard from '../../components/chat/ChatFileCard.vue'
import FileTreeToggleIcon from '../../components/FileTreeToggleIcon.vue'
import OpenClawFileManager from '../../components/OpenClawFileManager.vue'
import {
  canChatWithOpenClawInstance,
  formatChatReadyBlockers,
  isLocalManualInstance,
} from '../openclaw/openclawLocalManual'

const route = useRoute()
const auth = useAuthStore()
const message = useMessage()
const { isMobile, isTablet, width: windowWidth } = useResponsive()
const fileManagerDrawerWidth = computed(() => windowWidth.value < 1024 ? windowWidth.value : 1024)

const marked = new Marked(
  markedHighlight({
    emptyLangClass: 'hljs',
    langPrefix: 'hljs language-',
    highlight(code, lang) {
      if (lang && hljs.getLanguage(lang)) {
        return hljs.highlight(code, { language: lang }).value
      }
      return hljs.highlightAuto(code).value
    },
  }),
)

const instanceId = computed(() => String(route.params.instanceId ?? ''))
const instance = ref<OpenClawInstanceResponse | null>(null)
const messages = ref<ChatMessageResponse[]>([])
const sessions = ref<ChatSessionResponse[]>([])
const currentSessionKey = ref<string | null>(null)
const inputText = ref('')
const sending = ref(false)
const loading = ref(true)
const scrollbarRef = ref<InstanceType<typeof NScrollbar> | null>(null)
const messageEndRef = ref<HTMLElement | null>(null)
const inputRef = ref<InstanceType<typeof NInput> | null>(null)
const chatViewportRef = ref<HTMLElement | null>(null)
const waitingReply = ref(false)
const streamingBubble = ref('')
const sseReconnecting = ref(false)
const isComposing = ref(false)
const shareMode = ref(false)
const selectedMessageIds = ref<string[]>([])
const thinkingInput = ref('')
const reasoningLevel = ref('')
const verboseLevel = ref('')

interface RuntimeToolEntry {
  key: string
  runId: string | null
  toolCallId: string
  toolName: string
  phase: string
  isError: boolean
  argsSummary: string | null
  resultSummary: string | null
  startedAt: number | null
  updatedAt: number | null
  durationMs: number | null
  expanded: boolean
}

const runtimeStatus = ref<ChatStatusEventPayload | null>(null)
const runtimeTools = ref<RuntimeToolEntry[]>([])
const runtimeReasoning = ref('')
const runtimeReasoningPhase = ref<string | null>(null)
const runtimePanelEnabled = ref(true)
const runtimeViewportWidth = ref(0)

// C11: 失败消息重试
interface FailedMessage {
  text: string
  attachments: ChatAttachment[]
}
const failedMessages = ref<Map<string, FailedMessage>>(new Map())

// 响应式 Drawer 控制
const showSessionDrawer = ref(false)
const showFileManagerDrawer = ref(false)

// 分栏布局
const splitLayout = ref(!isMobile.value && !isTablet.value)
const splitLayoutRef = ref<HTMLElement | null>(null)
const isMainFullscreen = ref(false)
const inlineFileTreeCollapsed = ref(false)
const drawerFileTreeCollapsed = ref(false)
const MAIN_CONTENT_ID = 'app-main-content'
const DRAWER_TELEPORT_TARGET = `#${MAIN_CONTENT_ID}`
const CHAT_FILE_SPLIT_LAYOUT_CHAT_RATIO = 33.333
const MIN_CHAT_FILE_SPLIT_PERCENT = 20
const MAX_CHAT_FILE_SPLIT_PERCENT = 68
const SPLIT_LAYOUT_HANDLE_PX = 8
const SPLIT_LAYOUT_CHAT_WIDTH_KEY = 'soul-chat-split-chat-width-percent'
const splitChatWidthPercent = ref(
  splitLayout.value ? getSavedSplitChatWidthPercent() : CHAT_FILE_SPLIT_LAYOUT_CHAT_RATIO,
)
const isResizingSplitLayout = ref(false)
type FileManagerRef = {
  agentOnline: boolean | null
  loadingFiles: boolean
  loadRoots: () => void
  refresh: () => void
  startCreateDir: () => void
  triggerUpload: () => void
  toggleFileTree: () => void
}
const fileManagerRef = ref<FileManagerRef | null>(null)
const inlineFileManagerRef = ref<FileManagerRef | null>(null)
const inlineFileTreeToggleLabel = computed(() => inlineFileTreeCollapsed.value ? '展开文件树' : '收起文件树')
const drawerFileTreeToggleLabel = computed(() => drawerFileTreeCollapsed.value ? '展开文件树' : '收起文件树')
const splitLayoutStyle = computed(() => splitLayout.value ? {
  '--chat-split-width': `${splitChatWidthPercent.value}%`,
  '--chat-split-handle': `${SPLIT_LAYOUT_HANDLE_PX}px`,
} : {})
function getSavedSplitChatWidthPercent(): number {
  try {
    const raw = window.localStorage.getItem(SPLIT_LAYOUT_CHAT_WIDTH_KEY)
    if (!raw) return CHAT_FILE_SPLIT_LAYOUT_CHAT_RATIO
    const parsed = Number(raw)
    if (!Number.isFinite(parsed)) return CHAT_FILE_SPLIT_LAYOUT_CHAT_RATIO
    return Math.max(MIN_CHAT_FILE_SPLIT_PERCENT, Math.min(MAX_CHAT_FILE_SPLIT_PERCENT, parsed))
  } catch {
    return CHAT_FILE_SPLIT_LAYOUT_CHAT_RATIO
  }
}

function setSplitChatWidthPercent(nextPercent: number) {
  const next = Math.max(MIN_CHAT_FILE_SPLIT_PERCENT, Math.min(MAX_CHAT_FILE_SPLIT_PERCENT, nextPercent))
  splitChatWidthPercent.value = Number(next.toFixed(3))
  if (splitLayout.value) {
    try {
      if (typeof window !== 'undefined' && 'localStorage' in window && window.localStorage) {
        window.localStorage.setItem(SPLIT_LAYOUT_CHAT_WIDTH_KEY, String(splitChatWidthPercent.value))
      }
    } catch {
      // Ignore storage errors in restricted environments.
    }
  }
}

function resetSplitChatWidth() {
  setSplitChatWidthPercent(CHAT_FILE_SPLIT_LAYOUT_CHAT_RATIO)
}

function updateSplitChatWidthFromPointer(clientX: number) {
  const container = splitLayoutRef.value
  if (!container) return
  const rect = container.getBoundingClientRect()
  const available = Math.max(1, rect.width - SPLIT_LAYOUT_HANDLE_PX)
  const next = ((clientX - rect.left) / available) * 100
  setSplitChatWidthPercent(next)
}

function onSplitLayoutPointerMove(e: PointerEvent) {
  if (!isResizingSplitLayout.value) return
  e.preventDefault()
  updateSplitChatWidthFromPointer(e.clientX)
}

function endSplitLayoutResize() {
  if (!isResizingSplitLayout.value) return
  isResizingSplitLayout.value = false
  document.body.style.removeProperty('cursor')
  document.body.style.removeProperty('user-select')
  window.removeEventListener('pointermove', onSplitLayoutPointerMove)
  window.removeEventListener('pointerup', endSplitLayoutResize)
  window.removeEventListener('pointercancel', endSplitLayoutResize)
}

function startSplitLayoutResize(event: PointerEvent) {
  if (!splitLayout.value) return
  isResizingSplitLayout.value = true
  event.preventDefault()
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
  window.addEventListener('pointermove', onSplitLayoutPointerMove)
  window.addEventListener('pointerup', endSplitLayoutResize)
  window.addEventListener('pointercancel', endSplitLayoutResize)
}

function adjustSplitLayoutByStep(delta: number) {
  setSplitChatWidthPercent(splitChatWidthPercent.value + delta)
}

function toggleSplitLayout() {
  splitLayout.value = !splitLayout.value
  if (splitLayout.value) {
    showFileManagerDrawer.value = false
    setSplitChatWidthPercent(getSavedSplitChatWidthPercent())
  }
}

function toggleInlineFileTree() {
  inlineFileManagerRef.value?.toggleFileTree()
  inlineFileTreeCollapsed.value = !inlineFileTreeCollapsed.value
}

function toggleDrawerFileTree() {
  fileManagerRef.value?.toggleFileTree()
  drawerFileTreeCollapsed.value = !drawerFileTreeCollapsed.value
}

function getMainContainer(): HTMLElement | null {
  if (typeof document === 'undefined') return null
  return document.getElementById(MAIN_CONTENT_ID)
}

function syncMainFullscreenState() {
  if (typeof document === 'undefined') return
  isMainFullscreen.value = document.fullscreenElement?.id === MAIN_CONTENT_ID
}

async function toggleMainFullscreen() {
  if (typeof document === 'undefined') return
  const mainEl = getMainContainer()
  if (!mainEl) return

  if (document.fullscreenElement) {
    try {
      await document.exitFullscreen()
    } catch {
      // Ignore fullscreen exit errors.
    }
    return
  }

  try {
    await mainEl.requestFullscreen()
  } catch {
    // Ignore fullscreen request errors.
  }
}

// C14: 会话标题编辑
const editingSessionKey = ref<string | null>(null)
const editingTitle = ref('')

// 附件
const pendingAttachments = ref<ChatAttachment[]>([])
const uploadingFile = ref(false)
const fileInputRef = ref<HTMLInputElement | null>(null)

// 分页加载
const loadingMore = ref(false)
const hasMoreMessages = ref(true)
const PAGE_SIZE = 50

let sseCleanup: (() => void) | null = null
let chatContextToken = 0
let skipNextSessionReloadKey: string | null = null
let streamBuffer = ''
let streamFlushTimer: ReturnType<typeof setTimeout> | null = null
let runtimeViewportObserver: ResizeObserver | null = null
const RUNTIME_PANEL_MIN_WIDTH = 360

const breadcrumbItems = computed(() => [
  isAdmin(auth.user)
    ? [
        { label: '总览', path: '/' },
        { label: 'OpenClaw 实例', path: '/openclaw' },
        { label: instance.value?.name ?? '...', path: `/openclaw/${instanceId.value}` },
        { label: '聊天' },
      ]
    : [
        { label: '聊天', path: '/chat' },
        { label: instance.value?.name ?? '...' },
      ],
].flat())

const showSidebar = computed(() => !isMobile.value && !isTablet.value)
const localManualInstance = computed(() => isLocalManualInstance(instance.value))
const chatReadyBlockerLabels = computed(() => formatChatReadyBlockers(instance.value?.chat_ready_blockers))
const canSendMessages = computed(() => {
  if (!instance.value) return true
  return canChatWithOpenClawInstance(instance.value)
})
const sessionListItems = computed(() => buildSessionListItems(sessions.value))
const selectedMessages = computed(() =>
  messages.value.filter((msg) => selectedMessageIds.value.includes(msg.id)),
)
const shareSelectionCount = computed(() => selectedMessageIds.value.length)
const runtimeTraceAvailable = computed(() =>
  Boolean(runtimeStatus.value) || runtimeTools.value.length > 0 || runtimeReasoning.value.trim().length > 0,
)
const runtimeViewportHostWidth = computed(() => runtimeViewportWidth.value || windowWidth.value)
const runtimePanelMode = computed<'side' | 'full'>(() =>
  runtimeViewportHostWidth.value < RUNTIME_PANEL_MIN_WIDTH ? 'full' : 'side',
)
const runtimePanelVisible = computed(() =>
  runtimeTraceAvailable.value && runtimePanelEnabled.value,
)
const runtimeStatusLabel = computed(() => {
  const phase = runtimeStatus.value?.phase
  switch (phase) {
    case 'sent':
      return '已发送'
    case 'start':
      return '正在思考'
    case 'tool':
      return '工具处理中'
    case 'answering':
      return '答案输出中'
    case 'end':
      return '运行结束'
    case 'error':
      return '运行失败'
    default:
      return phase ? `状态: ${phase}` : ''
  }
})
const runtimeReasoningLabel = computed(() =>
  runtimeReasoningPhase.value === 'final' ? '显式思考输出' : '显式思考流',
)
const streamStatusText = computed(() => {
  if (sseReconnecting.value) return '重连中…'
  if (streamingBubble.value) return '正在回复…'
  if (runtimeStatusLabel.value) return runtimeStatusLabel.value
  if (waitingReply.value) return '等待回复…'
  return ''
})

function syncRuntimeViewportWidth() {
  runtimeViewportWidth.value = chatViewportRef.value?.clientWidth ?? 0
}

// ===== Markdown 渲染（C5 代码复制 + C12 用户消息也渲染） =====
function renderMarkdown(content: string): string {
  try {
    const html = marked.parse(content) as string
    return html.replace(
      /<pre><code([^>]*)>([\s\S]*?)<\/code><\/pre>/g,
      (_match, attrs, code) =>
        `<pre class="code-block-wrapper"><button class="code-copy-btn" onclick="(function(btn){var code=btn.parentElement.querySelector('code');navigator.clipboard.writeText(code.textContent||'');btn.textContent='已复制';setTimeout(function(){btn.textContent='复制'},1500)})(this)">复制</button><code${attrs}>${code}</code></pre>`,
    )
  } catch {
    return content
  }
}

// C12: 用户消息是否包含 Markdown（代码块或链接等）
function hasMarkdownSyntax(text: string): boolean {
  return /```|`[^`]+`|\[.+\]\(.+\)|^#{1,6}\s|^\*\*|^\- /m.test(text)
}

function appendUniqueText(base: string, nextChunk: string): string {
  if (!nextChunk) return base
  if (!base) return nextChunk
  if (base.endsWith(nextChunk)) return base
  const maxOverlap = Math.min(base.length, nextChunk.length)
  for (let overlap = maxOverlap; overlap > 0; overlap -= 1) {
    if (base.slice(-overlap) === nextChunk.slice(0, overlap)) {
      return base + nextChunk.slice(overlap)
    }
  }
  return base + nextChunk
}

function formatRuntimeToolPhase(phase: string, isError: boolean): string {
  if (isError) return '失败'
  switch (phase) {
    case 'start':
      return '开始'
    case 'update':
      return '进行中'
    case 'result':
      return '完成'
    default:
      return phase || '进行中'
  }
}

function formatRuntimeToolDuration(durationMs: number | null): string {
  if (durationMs === null || durationMs < 0) return ''
  if (durationMs < 1000) return `${durationMs} ms`
  return `${(durationMs / 1000).toFixed(1)} s`
}

function runtimeToolTextIsLong(text: string | null): boolean {
  if (!text) return false
  return text.length > 180 || text.split('\n').length > 4
}

function runtimeToolNeedsExpansion(tool: RuntimeToolEntry): boolean {
  return runtimeToolTextIsLong(tool.argsSummary) || runtimeToolTextIsLong(tool.resultSummary)
}

function toggleRuntimeToolExpanded(key: string) {
  const entryIndex = runtimeTools.value.findIndex((item) => item.key === key)
  if (entryIndex === -1) return
  const existing = runtimeTools.value[entryIndex]!
  runtimeTools.value[entryIndex] = {
    ...existing,
    expanded: !existing.expanded,
  }
  runtimeTools.value = [...runtimeTools.value]
}

function clearStreamFlushTimer() {
  if (streamFlushTimer) {
    clearTimeout(streamFlushTimer)
    streamFlushTimer = null
  }
}

function flushStreamBuffer() {
  if (!streamBuffer) {
    clearStreamFlushTimer()
    return
  }

  const chunkSize = Math.max(1, Math.min(24, Math.ceil(streamBuffer.length / 6)))
  streamingBubble.value += streamBuffer.slice(0, chunkSize)
  streamBuffer = streamBuffer.slice(chunkSize)
  scrollToBottom()

  if (streamBuffer) {
    streamFlushTimer = setTimeout(flushStreamBuffer, 24)
  } else {
    clearStreamFlushTimer()
  }
}

function queueStreamDelta(delta: string) {
  if (!delta) return
  streamBuffer += delta
  if (!streamFlushTimer) {
    streamFlushTimer = setTimeout(flushStreamBuffer, 16)
  }
}

function clearShareSelection() {
  shareMode.value = false
  selectedMessageIds.value = []
}

function resetRuntimeTrace() {
  runtimeStatus.value = null
  runtimeTools.value = []
  runtimeReasoning.value = ''
  runtimeReasoningPhase.value = null
}

function setRuntimeStatus(payload: ChatStatusEventPayload) {
  runtimeStatus.value = payload
}

function setLocalRuntimeStatus(phase: ChatStatusEventPayload['phase'], messageText?: string) {
  runtimeStatus.value = {
    phase,
    source: 'local',
    message: messageText ?? null,
  }
}

function handleRuntimeToolEvent(payload: ChatToolEventPayload) {
  const key = `${payload.runId ?? 'run'}:${payload.toolCallId}`
  const ts = typeof payload.ts === 'number' ? payload.ts : Date.now()
  const entryIndex = runtimeTools.value.findIndex((item) => item.key === key)
  const nextToolName = payload.toolName?.trim() || 'tool'
  const nextArgsSummary = payload.argsSummary?.trim() || null
  const nextResultSummary = payload.resultSummary?.trim() || null
  const nextPhase = payload.phase || 'update'
  const nextIsError = Boolean(payload.isError)

  if (entryIndex === -1) {
    runtimeTools.value = [
      ...runtimeTools.value,
      {
        key,
        runId: payload.runId ?? null,
        toolCallId: payload.toolCallId,
        toolName: nextToolName,
        phase: nextPhase,
        isError: nextIsError,
        argsSummary: nextArgsSummary,
        resultSummary: nextResultSummary,
        startedAt: ts,
        updatedAt: ts,
        durationMs: null,
        expanded: false,
      },
    ]
    return
  }

  const existing = runtimeTools.value[entryIndex]!
  const startedAt = existing.startedAt ?? ts
  const durationMs =
    nextPhase === 'result' || nextIsError
      ? Math.max(0, ts - startedAt)
      : existing.durationMs

  runtimeTools.value[entryIndex] = {
    ...existing,
    toolName: nextToolName || existing.toolName,
    phase: nextPhase,
    isError: nextIsError,
    argsSummary: nextArgsSummary ?? existing.argsSummary,
    resultSummary:
      nextResultSummary ??
      (nextPhase === 'result' && !nextIsError ? '工具调用完成' : existing.resultSummary),
    startedAt,
    updatedAt: ts,
    durationMs,
    expanded: existing.expanded,
  }
  runtimeTools.value = [...runtimeTools.value]
}

function handleRuntimeReasoningEvent(payload: ChatReasoningEventPayload) {
  runtimeReasoningPhase.value = payload.phase
  const chunk = (payload.delta ?? payload.text ?? '').trim()
  if (!chunk) return
  runtimeReasoning.value = appendUniqueText(runtimeReasoning.value, chunk)
}

function toggleShareMode() {
  if (shareMode.value) {
    clearShareSelection()
  } else {
    shareMode.value = true
    selectedMessageIds.value = []
  }
}

function toggleRuntimePanel() {
  runtimePanelEnabled.value = !runtimePanelEnabled.value
}

function toggleMessageSelection(messageId: string) {
  if (!shareMode.value) return
  if (selectedMessageIds.value.includes(messageId)) {
    selectedMessageIds.value = selectedMessageIds.value.filter((id) => id !== messageId)
  } else {
    selectedMessageIds.value = [...selectedMessageIds.value, messageId]
  }
}

function isMessageSelected(messageId: string): boolean {
  return selectedMessageIds.value.includes(messageId)
}

function handleShareCardClick(messageId: string) {
  if (!shareMode.value) return
  toggleMessageSelection(messageId)
}

function handleShareCardKeydown(messageId: string, event: KeyboardEvent) {
  if (!shareMode.value) return
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    toggleMessageSelection(messageId)
  }
}

async function copyToClipboard(content: string, successText: string, failureText: string) {
  try {
    await window.navigator.clipboard.writeText(content)
    message.success(successText)
  } catch {
    message.error(failureText)
  }
}

async function handleCopyMessage(msg: ChatMessageResponse) {
  await copyToClipboard(formatMessageForCopy(msg), '已复制消息', '复制失败')
}

function handleQuoteMessage(msg: ChatMessageResponse) {
  const quoteText = formatMessageForQuote(msg)
  inputText.value = inputText.value.trim()
    ? `${inputText.value.trimEnd()}\n\n${quoteText}`
    : quoteText
  nextTick(() => inputRef.value?.focus())
  message.success('已插入引用')
}

function buildShareMarkdown(): string {
  const currentInstanceId = instanceId.value
  const sessionKey = currentSessionKey.value ?? 'unknown'
  return exportChatAsMarkdown(selectedMessages.value, {
    instanceName: instance.value?.name ?? currentInstanceId,
    sessionKey,
    includeHeader: true,
    title: `聊天分享：${instance.value?.name ?? currentInstanceId}`,
  })
}

async function copySelectedMessages() {
  if (selectedMessages.value.length === 0) return
  await copyToClipboard(
    selectedMessages.value
      .map((message) => formatMessageForCopy(message))
      .filter(Boolean)
      .join('\n\n'),
    '已复制所选消息',
    '复制失败',
  )
}

function downloadSelectedMessages() {
  if (selectedMessages.value.length === 0) return
  const sessionKey = currentSessionKey.value ?? 'session'
  triggerBrowserDownload(
    buildShareMarkdown(),
    `chat-share-${sessionKey}-${Date.now()}.md`,
    'text/markdown',
  )
}

// ===== C8: scrollToBottom 节流 =====
let scrollThrottleTimer: ReturnType<typeof setTimeout> | null = null
function scrollToBottom(force = false) {
  if (!force && scrollThrottleTimer) return
  const doScroll = () => {
    nextTick(() => {
      messageEndRef.value?.scrollIntoView({
        block: 'end',
        behavior: force ? 'auto' : 'smooth',
      })
      scrollbarRef.value?.scrollTo({
        top: Number.MAX_SAFE_INTEGER,
        behavior: force ? 'auto' : 'smooth',
      })
    })
    scrollThrottleTimer = null
  }
  if (force) {
    doScroll()
  } else {
    scrollThrottleTimer = setTimeout(doScroll, 80)
  }
}

function invalidateChatContext(): number {
  chatContextToken += 1
  return chatContextToken
}

function isActiveChatContext(token: number, sessionKey?: string | null, id = instanceId.value): boolean {
  if (token !== chatContextToken || id !== instanceId.value) return false
  if (sessionKey === undefined) return true
  return sessionKey === currentSessionKey.value
}

function stopSSE() {
  if (sseCleanup) {
    sseCleanup()
    sseCleanup = null
  }
}

function resetStreamingState(options?: { preserveWaitingReply?: boolean }) {
  if (!options?.preserveWaitingReply) {
    waitingReply.value = false
  }
  clearStreamFlushTimer()
  streamBuffer = ''
  streamingBubble.value = ''
  sseReconnecting.value = false
}

async function loadInstance(token = chatContextToken) {
  const id = instanceId.value
  if (!id) return
  try {
    const result = await getOpenClawInstance(id)
    if (!isActiveChatContext(token, undefined, id)) return
    instance.value = result
  } catch {
    if (isActiveChatContext(token, undefined, id)) {
      message.error('加载实例信息失败')
    }
  }
}

async function loadSessions(token = chatContextToken) {
  const id = instanceId.value
  if (!auth.user || !id) return
  try {
    const result = await listChatSessions({ instance_id: id })
    if (!isActiveChatContext(token, undefined, id)) return

    sessions.value = result
    const activeSessionExists = !!currentSessionKey.value && result.some((s) => s.session_key === currentSessionKey.value)
    if (!activeSessionExists) {
      currentSessionKey.value = result[0]?.session_key ?? null
    }
    if (result.length === 0) {
      loading.value = false
    }
  } catch (err: unknown) {
    const ax = err as { response?: { status?: number; data?: { detail?: string } } }
    if (isActiveChatContext(token, undefined, id) && ax.response?.status === 500 && ax.response?.data?.detail) {
      message.error(`加载会话列表失败: ${ax.response.data.detail}`)
    }
    if (isActiveChatContext(token, undefined, id)) {
      loading.value = false
    }
  }
}

async function loadMessages(sessionKey = currentSessionKey.value, token = chatContextToken) {
  const id = instanceId.value
  if (!sessionKey) return
  try {
    const result = await listChatMessages({
      instance_id: id,
      session_key: sessionKey,
      limit: PAGE_SIZE,
    })
    if (!isActiveChatContext(token, sessionKey, id)) return
    messages.value = result
    hasMoreMessages.value = result.length === PAGE_SIZE
    scrollToBottom(true)
  } catch {
    // ignore
  }
}

async function syncLatestMessages(sessionKey = currentSessionKey.value, token = chatContextToken) {
  const id = instanceId.value
  const lastMessageId = messages.value[messages.value.length - 1]?.id
  if (!sessionKey) return
  if (!lastMessageId) {
    await loadMessages(sessionKey, token)
    return
  }

  try {
    const result = await listChatMessages({
      instance_id: id,
      session_key: sessionKey,
      limit: PAGE_SIZE,
      after_id: lastMessageId,
    })
    if (!isActiveChatContext(token, sessionKey, id) || result.length === 0) return

    const existingIds = new Set(messages.value.map((msg) => msg.id))
    messages.value = [
      ...messages.value,
      ...result.filter((msg) => !existingIds.has(msg.id)),
    ]
    scrollToBottom(true)
  } catch {
    // ignore
  }
}

// C2: 加载更早消息
async function loadOlderMessages() {
  const id = instanceId.value
  const sessionKey = currentSessionKey.value
  const token = chatContextToken
  const firstMessageId = messages.value[0]?.id
  if (!sessionKey || !firstMessageId || loadingMore.value || !hasMoreMessages.value) return

  loadingMore.value = true
  try {
    const older = await listChatMessages({
      instance_id: id,
      session_key: sessionKey,
      limit: PAGE_SIZE,
      before_id: firstMessageId,
    })
    if (!isActiveChatContext(token, sessionKey, id)) return

    if (older.length > 0) {
      const existingIds = new Set(messages.value.map((msg) => msg.id))
      messages.value = [
        ...older.filter((msg) => !existingIds.has(msg.id)),
        ...messages.value,
      ]
    }
    hasMoreMessages.value = older.length === PAGE_SIZE
  } catch {
    // ignore
  } finally {
    if (isActiveChatContext(token, sessionKey, id)) {
      loadingMore.value = false
    }
  }
}

function handleScroll(e: Event) {
  const target = e.target as HTMLElement
  if (target.scrollTop < 60 && hasMoreMessages.value && !loadingMore.value) {
    loadOlderMessages()
  }
}

function startSSE(sessionKey: string, token = chatContextToken, preserveWaitingReply = false) {
  const id = instanceId.value
  stopSSE()
  resetStreamingState({ preserveWaitingReply })
  sseCleanup = openChatStream(id, sessionKey, {
    onConnected() {
      if (!isActiveChatContext(token, sessionKey, id)) return
      resetStreamingState({ preserveWaitingReply })
      if (messages.value.length === 0) {
        void loadMessages(sessionKey, token)
        return
      }
      void syncLatestMessages(sessionKey, token)
    },
    onToken(delta) {
      if (!isActiveChatContext(token, sessionKey, id)) return
      if (runtimeStatus.value?.phase !== 'answering') {
        setRuntimeStatus({
          phase: 'answering',
          source: 'chat',
          rawPhase: 'delta',
        })
      }
      queueStreamDelta(delta)
    },
    onMessage(content, payload) {
      if (!isActiveChatContext(token, sessionKey, id)) return
      if (streamBuffer) {
        streamingBubble.value += streamBuffer
      }
      clearStreamFlushTimer()
      streamBuffer = ''
      const last = messages.value[messages.value.length - 1]
      if (!(last && last.role === 'assistant' && last.content === content)) {
        messages.value.push({
          id: `sse-${Date.now()}`,
          instance_id: id,
          session_key: sessionKey,
          role: 'assistant',
          content,
          metadata_json: null,
          run_id: payload?.runId ?? null,
          parent_message_id: null,
          created_at: new Date().toISOString(),
        })
      }
      streamingBubble.value = ''
      waitingReply.value = false
      if (!runtimeStatus.value || runtimeStatus.value.phase === 'sent') {
        setRuntimeStatus({
          phase: 'answering',
          source: 'chat',
          runId: payload?.runId ?? null,
        })
      }

      const session = sessions.value.find((s) => s.session_key === sessionKey)
      if (session) {
        session.message_count += 1
        session.last_message_at = new Date().toISOString()
      }

      scrollToBottom(true)
    },
    onError(msg) {
      if (!isActiveChatContext(token, sessionKey, id)) return
      if (msg && msg !== 'AbortError') {
        message.warning(`SSE: ${msg}`)
        setRuntimeStatus({
          phase: 'error',
          source: 'chat',
          message: msg,
          isError: true,
        })
      }
      resetStreamingState()
    },
    onStatus(payload) {
      if (!isActiveChatContext(token, sessionKey, id)) return
      setRuntimeStatus(payload)
      if (payload.phase === 'end' || payload.phase === 'error') {
        waitingReply.value = false
      }
    },
    onTool(payload) {
      if (!isActiveChatContext(token, sessionKey, id)) return
      if (!runtimeStatus.value || runtimeStatus.value.phase === 'sent' || runtimeStatus.value.phase === 'start') {
        setRuntimeStatus({
          phase: 'tool',
          source: 'tool',
          rawPhase: payload.phase,
          runId: payload.runId ?? null,
          toolName: payload.toolName ?? null,
          isError: Boolean(payload.isError),
        })
      }
      handleRuntimeToolEvent(payload)
    },
    onReasoning(payload) {
      if (!isActiveChatContext(token, sessionKey, id)) return
      if (!runtimeStatus.value || runtimeStatus.value.phase === 'sent') {
        setRuntimeStatus({
          phase: 'start',
          source: 'reasoning',
          runId: payload.runId ?? null,
        })
      }
      handleRuntimeReasoningEvent(payload)
    },
    onReconnecting(attempt) {
      if (!isActiveChatContext(token, sessionKey, id)) return
      sseReconnecting.value = true
      if (attempt >= 3) {
        message.warning(`SSE 正在重连… (第 ${attempt} 次)`)
      }
    },
  })
}

async function handleSend(retryText?: string, retryAttachments?: ChatAttachment[], retryMsgId?: string) {
  const id = instanceId.value
  const activeSessionKey = currentSessionKey.value
  const text = retryText ?? inputText.value.trim()
  const attachments = retryAttachments ?? [...pendingAttachments.value]
  if (!text && attachments.length === 0) return

  resetRuntimeTrace()
  setLocalRuntimeStatus('sent')
  sending.value = true
  try {
    const result = await sendChatMessage({
      instance_id: id,
      message: text || '（发送了附件）',
      session_key: activeSessionKey || undefined,
      thinking: thinkingInput.value.trim() || undefined,
      reasoning_level: reasoningLevel.value
        ? (reasoningLevel.value as 'on' | 'off' | 'stream')
        : undefined,
      verbose_level: verboseLevel.value
        ? (verboseLevel.value as 'off' | 'on' | 'full')
        : undefined,
      attachments: attachments,
    })

    // 清除重试状态或输入
    if (retryMsgId) {
      failedMessages.value.delete(retryMsgId)
      // 移除旧的失败消息气泡
      const idx = messages.value.findIndex((m) => m.id === retryMsgId)
      if (idx >= 0) messages.value.splice(idx, 1)
    } else {
      inputText.value = ''
      pendingAttachments.value = []
    }

    const userMessage: ChatMessageResponse = {
      id: result.message_id,
      instance_id: id,
      session_key: result.session_key,
      role: 'user',
      content: text || '（发送了附件）',
      metadata_json: attachments.length > 0 ? { attachments } : null,
      run_id: null,
      parent_message_id: null,
      created_at: new Date().toISOString(),
      attachments: attachments,
    }

    if (!activeSessionKey) {
      const newSession: ChatSessionResponse = {
        session_key: result.session_key,
        instance_id: id,
        model: null,
        message_count: 1,
        last_message_at: new Date().toISOString(),
        first_message: text?.slice(0, 60) || null,
        title: null,
        total_tokens: 0,
      }
      sessions.value = [newSession, ...sessions.value]
      messages.value.push(userMessage)
      waitingReply.value = true
      scrollToBottom(true)

      const token = invalidateChatContext()
      skipNextSessionReloadKey = result.session_key
      currentSessionKey.value = result.session_key
      startSSE(result.session_key, token, true)
    } else {
      const session = sessions.value.find((s) => s.session_key === result.session_key)
      if (session) {
        session.message_count += 1
        session.last_message_at = new Date().toISOString()
      }
      messages.value.push(userMessage)
      scrollToBottom(true)
      waitingReply.value = true
    }

    nextTick(() => {
      inputRef.value?.focus()
    })
  } catch (e: unknown) {
    const err = e as { response?: { status?: number; data?: { detail?: string; message?: string; blockers?: string[] } } }
    const blockers = Array.isArray(err.response?.data?.blockers) ? err.response?.data?.blockers : []
    if (blockers.length > 0 && instance.value) {
      instance.value = {
        ...instance.value,
        chat_ready: false,
        chat_ready_blockers: blockers,
      }
    }
    const blockerMessage = blockers.length > 0 ? formatChatReadyBlockers(blockers).join('、') : ''
    const errorMsg = blockerMessage
      ? `${err.response?.data?.message ?? '实例尚未就绪'}：${blockerMessage}`
      : err.response?.data?.detail ?? err.response?.data?.message ?? '发送失败'
    message.error(errorMsg)
    setLocalRuntimeStatus('error', typeof errorMsg === 'string' ? errorMsg : '发送失败')

    // C11: 记录失败消息，在气泡上显示重试
    if (!retryMsgId && ![409, 503].includes(err.response?.status ?? 0)) {
      const failId = `fail-${Date.now()}`
      failedMessages.value.set(failId, { text, attachments })
      messages.value.push({
        id: failId,
        instance_id: id,
        session_key: currentSessionKey.value || '',
        role: 'user',
        content: text || '（发送了附件）',
        metadata_json: attachments.length > 0 ? { attachments } : null,
        run_id: null,
        parent_message_id: null,
        created_at: new Date().toISOString(),
        attachments: attachments,
      })
      scrollToBottom(true)
    }
  } finally {
    sending.value = false
  }
}

function retryMessage(msgId: string) {
  const failed = failedMessages.value.get(msgId)
  if (!failed) return
  handleSend(failed.text, failed.attachments, msgId)
}

function handleNewSession() {
  invalidateChatContext()
  skipNextSessionReloadKey = null
  currentSessionKey.value = null
  messages.value = []
  hasMoreMessages.value = true
  failedMessages.value.clear()
  loadingMore.value = false
  loading.value = false
  clearShareSelection()
  resetRuntimeTrace()
  stopSSE()
  resetStreamingState()
  showSessionDrawer.value = false
  nextTick(() => inputRef.value?.focus())
}

function selectSession(key: string) {
  if (key === currentSessionKey.value) {
    showSessionDrawer.value = false
    return
  }
  currentSessionKey.value = key
  failedMessages.value.clear()
  clearShareSelection()
  showSessionDrawer.value = false
}

function isSessionActionTarget(target: EventTarget | null): boolean {
  return target instanceof Element && Boolean(target.closest('[data-chat-session-action]'))
}

function handleSessionItemClick(sessionKey: string, event: MouseEvent) {
  if (isSessionActionTarget(event.target)) return
  selectSession(sessionKey)
}

function handleKeydown(e: KeyboardEvent) {
  if (isComposing.value || e.isComposing || e.keyCode === 229) return
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}

function handleCompositionStart() {
  isComposing.value = true
}

function handleCompositionEnd() {
  isComposing.value = false
}

// ===== C13: 会话删除 =====
async function handleDeleteSession(sessionKey: string) {
  const id = instanceId.value
  try {
    await deleteChatSession({ instance_id: id, session_key: sessionKey })
    sessions.value = sessions.value.filter((s) => s.session_key !== sessionKey)
    if (currentSessionKey.value === sessionKey) {
      handleNewSession()
      // 自动切到第一个会话
      const first = sessions.value[0]
      if (first) {
        currentSessionKey.value = first.session_key
      }
    }
    message.success('会话已删除')
  } catch {
    message.error('删除会话失败')
  }
}

// ===== C14: 会话标题编辑 =====
function startEditTitle(s: ChatSessionResponse) {
  editingSessionKey.value = s.session_key
  editingTitle.value = s.title || s.first_message || ''
}

async function saveTitle(sessionKey: string) {
  const id = instanceId.value
  const title = editingTitle.value.trim()
  if (!title) {
    editingSessionKey.value = null
    return
  }
  try {
    await updateChatSessionTitle({ instance_id: id, session_key: sessionKey, title })
    const session = sessions.value.find((s) => s.session_key === sessionKey)
    if (session) session.title = title
  } catch {
    message.error('更新标题失败')
  }
  editingSessionKey.value = null
}

function cancelEditTitle() {
  editingSessionKey.value = null
}

// ===== 附件上传 =====

async function uploadFileAsAttachment(file: File) {
  const id = instanceId.value
  const MAX_IMAGE = 5 * 1024 * 1024
  const MAX_FILE = 20 * 1024 * 1024
  const isImage = file.type.startsWith('image/')

  if (isImage && file.size > MAX_IMAGE) {
    message.error(`图片大小不能超过 5MB`)
    return
  }
  if (!isImage && file.size > MAX_FILE) {
    message.error(`文件大小不能超过 20MB`)
    return
  }

  const ext = file.name.split('.').pop() || ''
  const uniqueName = `${Date.now()}-${Math.random().toString(36).slice(2)}.${ext}`
  const uploadPath = `uploads/${uniqueName}`
  await uploadOpenClawFile(id, uploadPath, file)
  pendingAttachments.value.push({
    type: isImage ? 'image' : 'file',
    path: uploadPath,
    name: file.name,
    size: file.size,
    mime_type: file.type || null,
  })
}

function triggerFileInput(type: 'image' | 'any') {
  if (!fileInputRef.value) return
  fileInputRef.value.accept = type === 'image' ? 'image/*' : '*'
  fileInputRef.value.click()
}

async function handleFileInputChange(e: Event) {
  const files = (e.target as HTMLInputElement).files
  if (!files) return
  uploadingFile.value = true
  try {
    await Promise.all(Array.from(files).map((f) => uploadFileAsAttachment(f)))
  } catch {
    message.error('部分文件上传失败')
  } finally {
    uploadingFile.value = false
    ;(e.target as HTMLInputElement).value = ''
  }
}

function handleDragOver(e: DragEvent) {
  e.preventDefault()
}

async function handleDrop(e: DragEvent) {
  e.preventDefault()
  const files = e.dataTransfer?.files
  if (!files) return
  uploadingFile.value = true
  try {
    await Promise.all(Array.from(files).map((f) => uploadFileAsAttachment(f)))
  } catch {
    message.error('部分文件上传失败')
  } finally {
    uploadingFile.value = false
  }
}

async function handlePaste(e: ClipboardEvent) {
  const items = e.clipboardData?.items
  if (!items) return
  const imageFiles: File[] = []
  for (const item of Array.from(items)) {
    if (item.type.startsWith('image/')) {
      const file = item.getAsFile()
      if (file) imageFiles.push(file)
    }
  }
  if (imageFiles.length > 0) {
    uploadingFile.value = true
    try {
      await Promise.all(imageFiles.map((f) => uploadFileAsAttachment(f)))
    } catch {
      message.error('粘贴图片上传失败')
    } finally {
      uploadingFile.value = false
    }
  }
}

function removeAttachment(index: number) {
  pendingAttachments.value.splice(index, 1)
}

// ===== 聊天记录导出 =====

const exportOptions = [
  { label: '导出为 Markdown', key: 'markdown' },
  { label: '导出为 JSON', key: 'json' },
]

function handleExport(key: string) {
  if (key === 'markdown') exportAsMarkdown()
  else exportAsJson()
}

function exportAsMarkdown() {
  const currentInstanceId = instanceId.value
  const instanceName = instance.value?.name ?? currentInstanceId
  const sessionKey = currentSessionKey.value ?? 'unknown'
  const content = exportChatAsMarkdown(messages.value, { instanceName, sessionKey })
  triggerBrowserDownload(content, `chat-${sessionKey}-${Date.now()}.md`, 'text/markdown')
}

function exportAsJson() {
  const currentInstanceId = instanceId.value
  const content = exportChatAsJson(messages.value, {
    instanceId: currentInstanceId,
    instanceName: instance.value?.name ?? currentInstanceId,
    sessionKey: currentSessionKey.value,
  })
  triggerBrowserDownload(
    content,
    `chat-${currentSessionKey.value ?? 'session'}-${Date.now()}.json`,
    'application/json',
  )
}

// 格式化 token 数量（超过 1000 显示 k）
function fmtTokens(n: number): string {
  return n >= 1000 ? `${(n / 1000).toFixed(1)}k` : String(n)
}

// C3: 会话标题（优先自定义标题 > 首条消息 > session_key）
function sessionTitle(s: ChatSessionResponse): string {
  if (s.title) return s.title
  if (s.first_message) return s.first_message
  return s.session_key
}

async function resetAndLoadChat() {
  const token = invalidateChatContext()
  stopSSE()
  skipNextSessionReloadKey = null
  instance.value = null
  messages.value = []
  sessions.value = []
  currentSessionKey.value = null
  resetStreamingState()
  resetRuntimeTrace()
  clearShareSelection()
  pendingAttachments.value = []
  failedMessages.value.clear()
  loadingMore.value = false
  hasMoreMessages.value = true
  loading.value = true
  await loadInstance(token)
  if (auth.user) {
    await loadSessions(token)
  } else {
    loading.value = false
  }
  nextTick(() => inputRef.value?.focus())
}

onMounted(() => {
  syncRuntimeViewportWidth()
  document.addEventListener('fullscreenchange', syncMainFullscreenState)
  if (typeof ResizeObserver !== 'undefined') {
    runtimeViewportObserver = new ResizeObserver(() => {
      syncRuntimeViewportWidth()
    })
    if (chatViewportRef.value) {
      runtimeViewportObserver.observe(chatViewportRef.value)
    }
  }
  syncMainFullscreenState()
  resetAndLoadChat()
})

onUnmounted(() => {
  document.removeEventListener('fullscreenchange', syncMainFullscreenState)
  endSplitLayoutResize()
  stopSSE()
  runtimeViewportObserver?.disconnect()
  runtimeViewportObserver = null
  if (scrollThrottleTimer) clearTimeout(scrollThrottleTimer)
  clearStreamFlushTimer()
})

watch(instanceId, (nextId, prevId) => {
  if (nextId && nextId !== prevId) {
    resetAndLoadChat()
  }
})

watch(
  () => auth.user,
  (user) => {
    if (user && instanceId.value) {
      resetAndLoadChat()
    }
  },
  { immediate: false },
)

watch(currentSessionKey, (key, prevKey) => {
  if (!key || key === prevKey) return
  if (skipNextSessionReloadKey === key) {
    skipNextSessionReloadKey = null
    return
  }

  const token = invalidateChatContext()
  failedMessages.value.clear()
  clearShareSelection()
  loadingMore.value = false
  hasMoreMessages.value = true
  resetStreamingState()
  resetRuntimeTrace()
  loading.value = true
  stopSSE()

  void (async () => {
    await loadMessages(key, token)
    if (!isActiveChatContext(token, key)) return
    startSSE(key, token)
    if (isActiveChatContext(token, key)) {
      loading.value = false
    }
  })()
})
</script>

<template>
  <div class="flex h-full flex-col space-y-1">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div
      ref="splitLayoutRef"
      class="flex flex-1 overflow-hidden"
      :class="splitLayout ? 'chat-split-row' : 'gap-2'"
      :style="splitLayoutStyle"
      style="min-height: 0"
    >
      <!-- Session sidebar - 桌面端显示，分栏模式下隐藏 -->
      <div v-if="showSidebar && !splitLayout" class="flex w-48 shrink-0 flex-col rounded-lg border bg-white">
        <div class="flex items-center justify-between border-b px-2.5 py-1.5">
          <span class="text-sm font-medium text-gray-600">会话</span>
          <NButton size="tiny" @click="handleNewSession">新建</NButton>
        </div>
        <div class="flex-1 overflow-auto">
          <template v-for="item in sessionListItems" :key="item.key">
            <div
              v-if="item.type === 'divider'"
              class="sticky top-0 z-10 border-b border-gray-200 bg-gray-50 px-2.5 py-1 text-center text-[11px] font-medium text-gray-400"
            >
              {{ item.label }}
            </div>
            <div
              v-else
              class="group cursor-pointer border-b px-2.5 py-1.5 text-sm transition hover:bg-gray-50"
              :class="{ 'bg-blue-50': item.session.session_key === currentSessionKey }"
              @click="handleSessionItemClick(item.session.session_key, $event)"
            >
            <!-- C14: 编辑标题模式 -->
            <template v-if="editingSessionKey === item.session.session_key">
              <NInput
                v-model:value="editingTitle"
                size="tiny"
                placeholder="输入会话标题"
                @keydown.enter="saveTitle(item.session.session_key)"
                @keydown.escape="cancelEditTitle"
                @click.stop
              />
              <div class="mt-1 flex gap-1">
                <NButton size="tiny" type="primary" @click.stop="saveTitle(item.session.session_key)">保存</NButton>
                <NButton size="tiny" @click.stop="cancelEditTitle">取消</NButton>
              </div>
            </template>
            <template v-else>
              <div class="flex items-center justify-between">
                <div class="truncate font-medium text-gray-700 flex-1" :title="sessionTitle(item.session)">
                  {{ sessionTitle(item.session) }}
                </div>
                <!-- Keep actions mounted to avoid hover/click race conditions in drawers/fullscreen. -->
                <div
                  class="ml-1 flex shrink-0 items-center gap-0.5 opacity-0 pointer-events-none transition-opacity group-hover:opacity-100 group-hover:pointer-events-auto group-focus-within:opacity-100 group-focus-within:pointer-events-auto"
                  data-chat-session-action
                  @click.stop
                >
                    <button
                        type="button"
                        class="rounded px-1 py-0 text-xs text-gray-500 hover:text-blue-700"
                        title="编辑标题"
                        @mousedown.stop.prevent
                        @click.stop="startEditTitle(item.session)"
                        data-chat-session-action
                      >
                        ✎
                      </button>
                  <NPopconfirm
                    @positive-click="handleDeleteSession(item.session.session_key)"
                  >
                    <template #trigger>
                      <button
                        class="text-gray-400 hover:text-red-500 text-xs px-1"
                        title="删除会话"
                        @click.stop
                        data-chat-session-action
                      >🗑️</button>
                    </template>
                    确定删除此会话？
                  </NPopconfirm>
                </div>
              </div>
              <div class="text-xs text-gray-400">
                {{ item.session.message_count }} 条 · {{ item.session.last_message_at ? formatDate(item.session.last_message_at) : '' }}
                <span v-if="item.session.total_tokens > 0" class="ml-1" title="基于消息字符数估算的 context 用量（实际 token 数以模型计费为准）">~{{ fmtTokens(item.session.total_tokens) }} ctx</span>
              </div>
            </template>
            </div>
          </template>
          <NEmpty
            v-if="sessions.length === 0 && !loading"
            size="small"
            description="暂无会话"
            class="mt-4"
          />
        </div>
      </div>

      <!-- Chat panel -->
      <div :class="splitLayout ? 'chat-split-chat' : 'flex-1'" class="flex flex-col rounded-lg border bg-white">
        <!-- Header -->
        <div class="flex items-center justify-between border-b px-2 py-1">
          <NSpace align="center" :size="8">
            <NTooltip v-if="!showSidebar || splitLayout" trigger="hover">
              <template #trigger>
                <NButton size="small" @click="showSessionDrawer = true">
                  <span aria-hidden="true">📋</span>
                  <span class="sr-only">会话列表</span>
                </NButton>
              </template>
              会话列表
            </NTooltip>
            <span class="font-medium">{{ instance?.name ?? '...' }}</span>
            <NTag
              v-if="instance"
              :type="instance.bridge_connected ? 'success' : 'default'"
              size="small"
            >
              {{ instance.bridge_connected ? '在线' : '离线' }}
            </NTag>
            <NTag
              v-if="instance && localManualInstance"
              :type="canSendMessages ? 'success' : 'warning'"
              size="small"
            >
              {{ canSendMessages ? '可聊天' : '待就绪' }}
            </NTag>
            <NTag v-if="sseReconnecting" type="warning" size="small">
              重连中…
            </NTag>
          </NSpace>
          <NSpace :size="8">
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" @click="handleNewSession">
                  <span aria-hidden="true">＋</span>
                  <span class="sr-only">新建会话</span>
                </NButton>
              </template>
              新建会话
            </NTooltip>
            <button
              type="button"
              data-testid="chat-runtime-toggle"
              class="inline-flex items-center rounded-md border px-3 py-1 text-sm transition"
              :class="runtimePanelVisible
                ? 'border-blue-500 bg-blue-50 text-blue-700'
                : 'border-gray-200 bg-white text-gray-600 hover:border-gray-300 hover:text-gray-900'"
              @click="toggleRuntimePanel"
              :title="runtimePanelVisible ? '关闭运行过程' : '打开运行过程'"
            >
              <span aria-hidden="true">{{ runtimePanelVisible ? '⛭' : '⚙️' }}</span>
              <span class="sr-only">{{ runtimePanelVisible ? '关闭运行过程' : '打开运行过程' }}</span>
            </button>
            <NTooltip v-if="messages.length > 0" trigger="hover">
              <template #trigger>
                <NButton
                  size="small"
                  :type="shareMode ? 'primary' : 'default'"
                  @click="toggleShareMode"
                >
                  <span aria-hidden="true">{{ shareMode ? '✕' : '🔗' }}</span>
                  <span class="sr-only">{{ shareMode ? '退出分享' : '开启分享' }}</span>
                </NButton>
              </template>
              {{ shareMode ? '退出分享' : '分享' }}
            </NTooltip>
            <NTooltip v-if="messages.length > 0" trigger="hover">
              <template #trigger>
                <NDropdown :options="exportOptions" @select="handleExport">
                  <NButton size="small">
                    <span aria-hidden="true">⤓</span>
                    <span class="sr-only">导出</span>
                  </NButton>
                </NDropdown>
              </template>
              导出
            </NTooltip>
            <NTooltip v-if="!splitLayout" trigger="hover">
              <template #trigger>
                <NButton size="small" @click="showFileManagerDrawer = true">
                  <span aria-hidden="true">📂</span>
                  <span class="sr-only">文件管理</span>
                </NButton>
              </template>
              文件管理
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" @click="toggleSplitLayout">
                  <span aria-hidden="true">{{ splitLayout ? '🗗' : '🗖' }}</span>
                  <span class="sr-only">{{ splitLayout ? '退出分栏' : '切换布局' }}</span>
                </NButton>
              </template>
              {{ splitLayout ? '退出分栏' : '切换布局' }}
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" @click="toggleMainFullscreen">
                  <span aria-hidden="true">{{ isMainFullscreen ? '⤢' : '⛶' }}</span>
                  <span class="sr-only">{{ isMainFullscreen ? '退出全屏' : '全屏' }}</span>
                </NButton>
              </template>
              {{ isMainFullscreen ? '退出全屏' : '全屏' }}
            </NTooltip>
          </NSpace>
        </div>

        <div
          v-if="shareMode"
          class="flex flex-wrap items-center justify-between gap-2 border-b border-blue-100 bg-blue-50 px-2 py-1.5 text-sm text-blue-900"
        >
          <span>已选择 {{ shareSelectionCount }} 条消息</span>
          <div class="flex items-center gap-2">
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" :disabled="shareSelectionCount === 0" @click="copySelectedMessages">
                  <span aria-hidden="true">⎘</span>
                  <span class="sr-only">复制到剪贴板</span>
                </NButton>
              </template>
              复制到剪贴板
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" :disabled="shareSelectionCount === 0" @click="downloadSelectedMessages">
                  <span aria-hidden="true">⬇</span>
                  <span class="sr-only">下载 Markdown</span>
                </NButton>
              </template>
              下载 Markdown
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" quaternary @click="clearShareSelection">
                  <span aria-hidden="true">✕</span>
                  <span class="sr-only">取消</span>
                </NButton>
              </template>
              取消
            </NTooltip>
          </div>
        </div>

        <!-- Offline banner -->
        <div
          v-if="instance && localManualInstance && !canSendMessages"
          class="border-b border-yellow-200 bg-yellow-50 px-3 py-2 text-sm text-yellow-800"
        >
          本地实例尚未进入聊天就绪状态：
          <span class="font-medium">{{ chatReadyBlockerLabels.join('、') || '请先完成 attach / sync / bridge 连接' }}</span>
          。请前往
          <router-link :to="`/openclaw/${instanceId}`" class="font-medium underline">
            实例详情
          </router-link>
          完成本机接入。
        </div>

        <div
          v-else-if="instance && !instance.bridge_connected"
          class="border-b border-yellow-200 bg-yellow-50 px-3 py-1.5 text-sm text-yellow-800"
        >
          实例离线，无法发送消息。请前往
          <router-link :to="`/openclaw/${instanceId}`" class="font-medium underline">
            实例详情
          </router-link>
          检查部署状态。
        </div>

        <div ref="chatViewportRef" class="chat-stage">
          <!-- Messages -->
          <NScrollbar
            ref="scrollbarRef"
            class="h-full px-2 py-1.5"
            style="min-height: 0; height: 100%;"
            @scroll="handleScroll"
          >
            <NSpin v-if="loading" class="flex h-full items-center justify-center" />
            <template v-else>
              <div v-if="loadingMore" class="mb-3 flex justify-center">
                <NSpin size="small" />
              </div>
              <div
                v-else-if="hasMoreMessages && messages.length >= PAGE_SIZE"
                class="mb-3 flex justify-center"
              >
                <NButton text size="small" @click="loadOlderMessages">
                  加载更早消息
                </NButton>
              </div>

              <NEmpty
                v-if="messages.length === 0 && !waitingReply"
                description="发送一条消息开始聊天"
                class="mt-8"
              />
              <div
                v-for="msg in messages"
                :key="msg.id"
                class="mb-2 flex gap-2"
              >
                <button
                  v-if="shareMode"
                  type="button"
                  class="share-select-indicator mt-1 shrink-0"
                  :aria-pressed="isMessageSelected(msg.id)"
                  @click="toggleMessageSelection(msg.id)"
                >
                  <span
                    class="share-select-mark"
                    :class="isMessageSelected(msg.id) ? 'is-selected' : ''"
                  />
                </button>
                <div
                  class="message-card min-w-0 overflow-hidden rounded-lg px-2.5 py-1.5 text-sm"
                  :class="[
                    msg.role === 'user'
                      ? failedMessages.has(msg.id) ? 'border border-red-300 bg-red-100 text-red-800' : 'bg-green-500 text-white'
                      : 'bg-gray-100 text-gray-800',
                    'w-full',
                  ]"
                  :data-share-mode="shareMode"
                  :data-role="msg.role"
                  :data-selected="shareMode ? isMessageSelected(msg.id) : false"
                  :tabindex="shareMode ? 0 : undefined"
                  @click="handleShareCardClick(msg.id)"
                  @keydown="handleShareCardKeydown(msg.id, $event)"
                >
                  <!-- C12: assistant 和包含 Markdown 的 user 消息都渲染 Markdown -->
                  <div
                    v-if="msg.content && (msg.role !== 'user' || hasMarkdownSyntax(msg.content))"
                    class="prose prose-sm max-w-none"
                    :class="msg.role === 'user' ? 'prose-user' : ''"
                    v-html="renderMarkdown(msg.content)"
                  />
                  <div
                    v-else
                    class="whitespace-pre-wrap break-words"
                    style="overflow-wrap: anywhere; word-break: break-word"
                  >
                    {{ msg.content }}
                  </div>
                  <!-- 附件展示 -->
                  <template v-if="msg.attachments && msg.attachments.length > 0">
                    <ChatFileCard
                      v-for="(att, idx) in msg.attachments"
                      :key="idx"
                      :attachment="att"
                      :instance-id="instanceId"
                      :role="msg.role as 'user' | 'assistant'"
                    />
                  </template>
                  <div class="mt-2 flex items-center gap-2 text-xs">
                    <div class="opacity-60">
                      {{ formatDate(msg.created_at) }}
                    </div>
                    <div v-if="!shareMode" class="message-actions inline-flex items-center gap-2">
                      <button
                        type="button"
                        class="message-text-btn"
                        title="复制"
                        aria-label="复制"
                        @click="handleCopyMessage(msg)"
                      >
                        复制
                      </button>
                      <button
                        type="button"
                        class="message-text-btn"
                        title="引用"
                        aria-label="引用"
                        @click="handleQuoteMessage(msg)"
                      >
                        引用
                      </button>
                    </div>
                  </div>
                  <!-- C11: 发送失败重试按钮 -->
                  <div v-if="failedMessages.has(msg.id)" class="mt-1 flex items-center gap-2">
                    <span class="text-xs text-red-600">发送失败</span>
                    <NButton size="tiny" type="error" ghost @click="retryMessage(msg.id)">
                      重试
                    </NButton>
                  </div>
                </div>
              </div>
              <!-- Streaming bubble / waiting indicator -->
              <div v-if="streamingBubble || waitingReply" class="mb-2 flex">
                <div class="message-card inline-block max-w-full overflow-hidden rounded-lg bg-gray-100 px-2.5 py-1.5 text-sm text-gray-800 md:max-w-[85%]">
                  <div
                    v-if="streamingBubble"
                    class="prose prose-sm max-w-none"
                    v-html="renderMarkdown(streamingBubble + '▋')"
                  />
                  <span v-else class="inline-flex items-center gap-2 text-gray-400">
                    <span class="typing-dots">
                      <span></span><span></span><span></span>
                    </span>
                    {{ streamStatusText }}
                  </span>
                </div>
              </div>
              <div ref="messageEndRef" class="h-px w-full" />
            </template>
          </NScrollbar>

          <Transition name="runtime-panel">
            <aside
              v-if="runtimePanelVisible"
              data-testid="chat-runtime-panel"
              class="runtime-floating-panel"
              :class="runtimePanelMode === 'full' ? 'runtime-floating-panel--full' : ''"
            >
              <div class="runtime-floating-shell">
                <div class="runtime-floating-header">
                  <div class="flex flex-wrap items-center gap-2">
                    <span class="font-medium text-slate-900">运行过程</span>
                    <span
                      v-if="runtimeStatusLabel"
                      class="rounded-full bg-white px-2 py-0.5 text-xs font-medium text-slate-700"
                      :data-runtime-phase="runtimeStatus?.phase ?? 'idle'"
                    >
                      {{ runtimeStatusLabel }}
                    </span>
                    <span v-if="runtimeStatus?.toolName" class="text-xs text-slate-500">
                      {{ runtimeStatus.toolName }}
                    </span>
                    <span v-if="runtimeStatus?.message" class="text-xs text-slate-500">
                      {{ runtimeStatus.message }}
                    </span>
                  </div>
                </div>

                <div class="runtime-floating-body">
                  <div
                    v-if="runtimeReasoning"
                    class="rounded-md border border-amber-200 bg-amber-50 px-2.5 py-2 text-xs text-amber-900"
                  >
                    <div class="mb-1 font-medium">{{ runtimeReasoningLabel }}</div>
                    <div class="whitespace-pre-wrap break-words">{{ runtimeReasoning }}</div>
                  </div>

                  <div v-if="runtimeTools.length > 0" class="space-y-2">
                    <div class="text-xs font-medium text-slate-600">工具调用</div>
                  <div
                    v-for="tool in runtimeTools"
                    :key="tool.key"
                    data-testid="chat-runtime-tool"
                    class="rounded-md border border-slate-200 bg-white px-2.5 py-2"
                    >
                      <div class="flex flex-wrap items-center gap-2">
                        <span class="font-medium text-slate-800">{{ tool.toolName }}</span>
                        <span
                          class="rounded-full px-2 py-0.5 text-[11px]"
                          :class="tool.isError ? 'bg-red-100 text-red-700' : 'bg-slate-100 text-slate-600'"
                        >
                          {{ formatRuntimeToolPhase(tool.phase, tool.isError) }}
                        </span>
                        <span v-if="tool.durationMs !== null" class="text-[11px] text-slate-400">
                          {{ formatRuntimeToolDuration(tool.durationMs) }}
                        </span>
                      </div>
                      <div v-if="tool.argsSummary" class="mt-2">
                        <div class="mb-1 text-[11px] font-medium uppercase tracking-[0.08em] text-slate-400">
                          参数
                        </div>
                        <div
                          class="runtime-tool-text text-slate-600"
                          :class="{
                            'is-collapsed': runtimeToolNeedsExpansion(tool) && !tool.expanded,
                            'is-scrollable': runtimeToolNeedsExpansion(tool) && tool.expanded,
                          }"
                        >
                          {{ tool.argsSummary }}
                        </div>
                      </div>
                      <div v-if="tool.resultSummary" class="mt-2">
                        <div class="mb-1 text-[11px] font-medium uppercase tracking-[0.08em] text-slate-400">
                          {{ tool.isError ? '错误' : '结果' }}
                        </div>
                        <div
                          class="runtime-tool-text"
                          :class="[
                            tool.isError ? 'text-red-600 runtime-tool-text--error' : 'text-slate-700',
                            {
                              'is-collapsed': runtimeToolNeedsExpansion(tool) && !tool.expanded,
                              'is-scrollable': runtimeToolNeedsExpansion(tool) && tool.expanded,
                            },
                          ]"
                        >
                          {{ tool.resultSummary }}
                        </div>
                      </div>
                      <div v-if="runtimeToolNeedsExpansion(tool)" class="mt-2 flex justify-end">
                        <button
                          type="button"
                          class="runtime-tool-toggle"
                          @click="toggleRuntimeToolExpanded(tool.key)"
                        >
                          {{ tool.expanded ? '收起' : '展开' }}
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </aside>
          </Transition>
        </div>

        <!-- Input -->
        <div
          class="border-t px-2 py-1.5"
          @dragover="handleDragOver"
          @drop="handleDrop"
        >
          <div class="mb-2 grid gap-2 md:grid-cols-3">
            <label class="flex flex-col gap-1 text-xs text-gray-500">
              <span>思考覆盖</span>
              <input
                v-model="thinkingInput"
                data-testid="chat-thinking-input"
                type="text"
                placeholder="如 low / high / xhigh"
                class="rounded-md border border-gray-200 px-2 py-1 text-sm text-gray-700 outline-none transition focus:border-blue-400"
              />
            </label>
            <label class="flex flex-col gap-1 text-xs text-gray-500">
              <span>Reasoning</span>
              <select
                v-model="reasoningLevel"
                data-testid="chat-reasoning-select"
                class="rounded-md border border-gray-200 bg-white px-2 py-1 text-sm text-gray-700 outline-none transition focus:border-blue-400"
              >
                <option value="">跟随默认</option>
                <option value="off">off</option>
                <option value="on">on</option>
                <option value="stream">stream</option>
              </select>
            </label>
            <label class="flex flex-col gap-1 text-xs text-gray-500">
              <span>Verbose</span>
              <select
                v-model="verboseLevel"
                data-testid="chat-verbose-select"
                class="rounded-md border border-gray-200 bg-white px-2 py-1 text-sm text-gray-700 outline-none transition focus:border-blue-400"
              >
                <option value="">跟随默认</option>
                <option value="off">off</option>
                <option value="on">on</option>
                <option value="full">full</option>
              </select>
            </label>
          </div>

          <div v-if="pendingAttachments.length > 0" class="mb-2 flex flex-wrap gap-2">
            <div
              v-for="(att, idx) in pendingAttachments"
              :key="idx"
              class="flex items-center gap-1 rounded-md border bg-gray-50 px-2 py-1 text-sm"
            >
              <span>{{ att.type === 'image' ? '🖼️' : '📎' }}</span>
              <span class="max-w-[120px] truncate text-gray-700">{{ att.name }}</span>
              <button class="text-gray-400 hover:text-red-500" @click="removeAttachment(idx)">✕</button>
            </div>
          </div>

          <div class="flex items-end gap-2">
            <input
              ref="fileInputRef"
              type="file"
              multiple
              class="hidden"
              style="display: none"
              tabindex="-1"
              aria-hidden="true"
              @change="handleFileInputChange"
            />
            <NButton
              :loading="uploadingFile"
              :disabled="!canSendMessages"
              title="上传图片或文件（支持粘贴和拖拽）"
              @click="triggerFileInput('any')"
            >
              📎
            </NButton>

            <NInput
              ref="inputRef"
              v-model:value="inputText"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 4 }"
              placeholder="输入消息..."
              :disabled="sending || !canSendMessages"
              @keydown="handleKeydown"
              @paste="handlePaste"
              @compositionstart="handleCompositionStart"
              @compositionend="handleCompositionEnd"
            />
            <NButton
              type="primary"
              :loading="sending"
              :disabled="(!inputText.trim() && pendingAttachments.length === 0) || !canSendMessages"
              @click="handleSend()"
            >
              发送
            </NButton>
          </div>
        </div>
      </div>

      <div
        v-if="splitLayout"
        class="chat-split-resizer"
        :class="{ 'chat-split-resizer--active': isResizingSplitLayout }"
        role="separator"
        aria-label="调整聊天与文件管理宽度"
        aria-orientation="vertical"
        tabindex="0"
        @pointerdown="startSplitLayoutResize"
        @keydown.left.prevent="adjustSplitLayoutByStep(-2)"
        @keydown.right.prevent="adjustSplitLayoutByStep(2)"
        @dblclick="resetSplitChatWidth"
      />

      <!-- 分栏布局：内联文件管理面板 -->
      <Transition name="split-panel">
      <div
        v-show="splitLayout"
        class="chat-split-file flex min-w-0 flex-col rounded-lg border bg-white"
      >
        <div class="flex shrink-0 items-center justify-between border-b px-2 py-1">
          <div class="flex items-center gap-2">
            <span class="font-medium text-gray-700">文件管理</span>
            <template v-if="inlineFileManagerRef?.agentOnline === null">
              <NSpin size="small" />
            </template>
            <template v-else-if="inlineFileManagerRef?.agentOnline">
              <NTag type="success" size="small">在线</NTag>
            </template>
            <template v-else-if="inlineFileManagerRef?.agentOnline === false">
              <NTag type="error" size="small">离线</NTag>
            </template>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" @click="toggleInlineFileTree">
                  <FileTreeToggleIcon :collapsed="inlineFileTreeCollapsed" />
                  <span class="sr-only">{{ inlineFileTreeToggleLabel }}</span>
                </NButton>
              </template>
              {{ inlineFileTreeToggleLabel }}
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" :loading="inlineFileManagerRef?.loadingFiles" @click="inlineFileManagerRef?.refresh()">↺</NButton>
              </template>
              刷新
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" :disabled="!inlineFileManagerRef?.agentOnline" @click="inlineFileManagerRef?.startCreateDir()">⊕</NButton>
              </template>
              新建目录
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" :disabled="!inlineFileManagerRef?.agentOnline" @click="inlineFileManagerRef?.triggerUpload()">⬆</NButton>
              </template>
              上传文件
            </NTooltip>
          </div>
          <NTooltip trigger="hover">
            <template #trigger>
              <NButton text size="small" @click="toggleSplitLayout">×</NButton>
            </template>
            退出分栏
          </NTooltip>
        </div>
        <div class="flex-1 overflow-hidden p-2" style="min-height: 0">
          <OpenClawFileManager
            ref="inlineFileManagerRef"
            :instance-id="instanceId"
            :initial-file-tree-collapsed="true"
            :show-toolbar="false"
          />
        </div>
      </div>
      </Transition>
    </div>

    <!-- 移动端会话列表面板 -->
<NDrawer
      v-model:show="showSessionDrawer"
      placement="left"
      :width="280"
      :to="DRAWER_TELEPORT_TARGET"
    >
      <NDrawerContent title="会话列表">
        <div class="flex flex-col h-full">
          <div class="flex items-center justify-between mb-4">
            <span class="text-sm font-medium text-gray-600">会话</span>
            <NButton size="tiny" @click="handleNewSession">新建</NButton>
          </div>
          <div class="flex-1 overflow-auto">
            <template v-for="item in sessionListItems" :key="item.key">
              <div
                v-if="item.type === 'divider'"
                class="sticky top-0 z-10 border-b border-gray-200 bg-gray-50 px-3 py-1 text-center text-[11px] font-medium text-gray-400"
              >
                {{ item.label }}
              </div>
              <div
                v-else
                class="group cursor-pointer rounded border-b px-3 py-3 text-sm transition hover:bg-gray-50"
                :class="{ 'bg-blue-50': item.session.session_key === currentSessionKey }"
                @click="handleSessionItemClick(item.session.session_key, $event)"
              >
                <template v-if="editingSessionKey === item.session.session_key">
                  <NInput
                    v-model:value="editingTitle"
                    size="tiny"
                    placeholder="输入会话标题"
                    @keydown.enter="saveTitle(item.session.session_key)"
                    @keydown.escape="cancelEditTitle"
                    @click.stop
                  />
                  <div class="mt-1 flex gap-1">
                    <NButton size="tiny" type="primary" @click.stop="saveTitle(item.session.session_key)">保存</NButton>
                    <NButton size="tiny" @click.stop="cancelEditTitle">取消</NButton>
                  </div>
                </template>
                <template v-else>
                  <div class="flex items-center justify-between">
                    <div class="truncate font-medium text-gray-700 flex-1" :title="sessionTitle(item.session)">
                      {{ sessionTitle(item.session) }}
                    </div>
                    <div
                      class="ml-1 flex shrink-0 items-center gap-0.5 opacity-0 pointer-events-none transition-opacity group-hover:opacity-100 group-hover:pointer-events-auto group-focus-within:opacity-100 group-focus-within:pointer-events-auto"
                      data-chat-session-action
                      @click.stop
                    >
                    <button
                        type="button"
                        class="rounded px-1 py-0 text-xs text-gray-500 hover:text-blue-700"
                        title="编辑标题"
                        @mousedown.stop.prevent
                        @click.stop="startEditTitle(item.session)"
                        data-chat-session-action
                      >
                        ✎
                      </button>
                      <NPopconfirm
                        @positive-click="handleDeleteSession(item.session.session_key)"
                      >
                        <template #trigger>
                          <button
                            class="text-gray-400 hover:text-red-500 text-xs px-1"
                            title="删除会话"
                            @click.stop
                            data-chat-session-action
                          >🗑️</button>
                        </template>
                        确定删除此会话？
                      </NPopconfirm>
                    </div>
                  </div>
                </template>
                <div class="mt-0.5 text-xs text-gray-400">
                  {{ item.session.message_count }} 条 · {{ item.session.last_message_at ? formatDate(item.session.last_message_at) : '' }}
                  <span v-if="item.session.total_tokens > 0" class="ml-1" title="基于消息字符数估算的 context 用量（实际 token 数以模型计费为准）">~{{ fmtTokens(item.session.total_tokens) }} ctx</span>
                </div>
              </div>
            </template>
            <NEmpty
              v-if="sessions.length === 0 && !loading"
              size="small"
              description="暂无会话"
              class="mt-8"
            />
          </div>
        </div>
      </NDrawerContent>
    </NDrawer>

    <!-- File Manager Drawer -->
<NDrawer
      v-model:show="showFileManagerDrawer"
      :width="fileManagerDrawerWidth"
      placement="right"
      :to="DRAWER_TELEPORT_TARGET"
    >
      <div class="flex h-full w-full flex-col bg-white">
        <!-- 自定义标题栏 -->
        <div class="flex shrink-0 items-center justify-between border-b px-3 py-1.5">
          <div class="flex items-center gap-2">
            <span class="font-medium">文件管理</span>
            <template v-if="fileManagerRef?.agentOnline === null">
              <NSpin size="small" />
            </template>
            <template v-else-if="fileManagerRef?.agentOnline">
              <NTag type="success" size="small">在线</NTag>
            </template>
            <template v-else-if="fileManagerRef?.agentOnline === false">
              <NTag type="error" size="small">离线</NTag>
            </template>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" @click="toggleDrawerFileTree">
                  <FileTreeToggleIcon :collapsed="drawerFileTreeCollapsed" />
                  <span class="sr-only">{{ drawerFileTreeToggleLabel }}</span>
                </NButton>
              </template>
              {{ drawerFileTreeToggleLabel }}
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" :loading="fileManagerRef?.loadingFiles" @click="fileManagerRef?.refresh()">↺</NButton>
              </template>
              刷新
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" :disabled="!fileManagerRef?.agentOnline" @click="fileManagerRef?.startCreateDir()">⊕</NButton>
              </template>
              新建目录
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton size="small" :disabled="!fileManagerRef?.agentOnline" @click="fileManagerRef?.triggerUpload()">⬆</NButton>
              </template>
              上传文件
            </NTooltip>
          </div>
          <NButton text size="small" @click="showFileManagerDrawer = false">×</NButton>
        </div>
        <!-- 内容区 -->
        <div class="flex-1 overflow-hidden p-2">
          <OpenClawFileManager
            ref="fileManagerRef"
            :instance-id="instanceId"
            :initial-file-tree-collapsed="true"
            :show-toolbar="false"
          />
        </div>
      </div>
    </NDrawer>
  </div>
</template>

<style scoped>
.prose :deep(pre) {
  background: #1e1e1e;
  color: #d4d4d4;
  border-radius: 8px;
  padding: 14px 16px;
  overflow-x: auto;
  margin: 8px 0;
  font-size: 0.85em;
  line-height: 1.6;
}
.prose :deep(pre code) {
  background: transparent;
  padding: 0;
  font-size: inherit;
}
.prose :deep(code) {
  font-size: 0.85em;
  background: rgba(0, 0, 0, 0.06);
  padding: 2px 5px;
  border-radius: 4px;
}
.prose :deep(p) {
  margin: 4px 0;
  overflow-wrap: anywhere;
  word-break: break-word;
}
.prose :deep(li),
.prose :deep(a) {
  overflow-wrap: anywhere;
  word-break: break-word;
}

.prose :deep(table) {
  display: block;
  width: max-content;
  min-width: 100%;
  max-width: 100%;
  margin: 10px 0;
  overflow-x: auto;
  overflow-y: hidden;
  border-collapse: separate;
  border-spacing: 0;
  border: 1px solid rgba(15, 23, 42, 0.1);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.94);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 10px 24px rgba(15, 23, 42, 0.06);
  font-size: 0.92em;
  line-height: 1.55;
}

.prose :deep(thead) {
  background: rgba(15, 23, 42, 0.06);
}

.prose :deep(th),
.prose :deep(td) {
  padding: 10px 12px;
  text-align: left;
  vertical-align: top;
  border-bottom: 1px solid rgba(15, 23, 42, 0.08);
}

.prose :deep(th) {
  font-weight: 600;
  white-space: nowrap;
}

.prose :deep(th + th),
.prose :deep(td + td) {
  border-left: 1px solid rgba(15, 23, 42, 0.08);
}

.prose :deep(tbody tr:nth-child(2n) td) {
  background: rgba(15, 23, 42, 0.03);
}

.prose :deep(tbody tr:hover td) {
  background: rgba(59, 130, 246, 0.08);
}

.prose :deep(tbody tr:last-child td) {
  border-bottom: 0;
}

/* C12: 用户消息中的 Markdown 样式 */
.prose-user :deep(pre) {
  background: rgba(255, 255, 255, 0.15);
  color: #fff;
}
.prose-user :deep(code) {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}

.prose-user :deep(table) {
  border-color: rgba(191, 219, 254, 0.26);
  background: linear-gradient(180deg, rgba(30, 64, 175, 0.34), rgba(30, 41, 59, 0.26));
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.08),
    0 8px 20px rgba(15, 23, 42, 0.16);
}

.prose-user :deep(thead) {
  background: rgba(15, 23, 42, 0.24);
}

.prose-user :deep(th),
.prose-user :deep(td) {
  color: #fff;
  border-bottom-color: rgba(191, 219, 254, 0.18);
}

.prose-user :deep(th + th),
.prose-user :deep(td + td) {
  border-left-color: rgba(191, 219, 254, 0.16);
}

.prose-user :deep(tbody tr:nth-child(2n) td) {
  background: rgba(15, 23, 42, 0.14);
}

.prose-user :deep(tbody tr:hover td) {
  background: rgba(59, 130, 246, 0.18);
}
.prose-user :deep(.code-copy-btn) {
  color: rgba(255, 255, 255, 0.7);
  background: rgba(255, 255, 255, 0.15);
  border-color: rgba(255, 255, 255, 0.2);
}
.prose-user :deep(.code-copy-btn:hover) {
  background: rgba(255, 255, 255, 0.25);
  color: #fff;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

/* C5: 代码块复制按钮 */
.prose :deep(.code-block-wrapper) {
  position: relative;
}
.prose :deep(.code-copy-btn) {
  position: absolute;
  top: 8px;
  right: 8px;
  padding: 2px 10px;
  font-size: 12px;
  color: #aaa;
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 4px;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.2s;
}
.prose :deep(.code-block-wrapper:hover .code-copy-btn) {
  opacity: 1;
}
.prose :deep(.code-copy-btn:hover) {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}

/* 等待回复三点动画 */
.typing-dots {
  display: inline-flex;
  gap: 3px;
  align-items: center;
}
.typing-dots span {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #9ca3af;
  animation: typing-bounce 1.2s ease-in-out infinite;
}
.typing-dots span:nth-child(2) {
  animation-delay: 0.2s;
}
.typing-dots span:nth-child(3) {
  animation-delay: 0.4s;
}
@keyframes typing-bounce {
  0%, 60%, 100% { transform: translateY(0); }
  30% { transform: translateY(-4px); }
}

/* highlight.js token colors (VS Code Dark+ inspired) */
.prose :deep(.hljs-keyword) { color: #569cd6; }
.prose :deep(.hljs-string) { color: #ce9178; }
.prose :deep(.hljs-number) { color: #b5cea8; }
.prose :deep(.hljs-comment) { color: #6a9955; font-style: italic; }
.prose :deep(.hljs-function) { color: #dcdcaa; }
.prose :deep(.hljs-title) { color: #dcdcaa; }
.prose :deep(.hljs-params) { color: #9cdcfe; }
.prose :deep(.hljs-built_in) { color: #4ec9b0; }
.prose :deep(.hljs-type) { color: #4ec9b0; }
.prose :deep(.hljs-attr) { color: #9cdcfe; }
.prose :deep(.hljs-variable) { color: #9cdcfe; }
.prose :deep(.hljs-literal) { color: #569cd6; }
.prose :deep(.hljs-meta) { color: #c586c0; }
.prose :deep(.hljs-selector-tag) { color: #d7ba7d; }
.prose :deep(.hljs-selector-class) { color: #d7ba7d; }
.prose :deep(.hljs-selector-id) { color: #d7ba7d; }
.prose :deep(.hljs-name) { color: #569cd6; }

/* 分栏面板滑入/滑出动画 */
.split-panel-enter-active,
.split-panel-leave-active {
  transition: opacity 0.25s ease, transform 0.25s ease;
}
.split-panel-enter-from,
.split-panel-leave-to {
  opacity: 0;
  transform: translateX(20px);
}

.runtime-panel-enter-active,
.runtime-panel-leave-active {
  transition: opacity 0.2s ease, transform 0.2s ease;
}

.runtime-panel-enter-from,
.runtime-panel-leave-to {
  opacity: 0;
  transform: translateX(12px);
}

.chat-stage {
  position: relative;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.chat-split-row {
  --chat-split-handle: 8px;
  display: grid;
  align-items: stretch;
  min-height: 0;
  height: 100%;
  grid-template-columns: minmax(500px, var(--chat-split-width)) var(--chat-split-handle) minmax(22rem, 1fr);
}

.chat-split-chat,
.chat-split-file {
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  height: 100%;
}

.chat-split-chat {
  min-width: 500px;
}

.chat-split-resizer {
  position: relative;
  width: var(--chat-split-handle);
  min-width: var(--chat-split-handle);
  cursor: col-resize;
  touch-action: none;
}

.chat-split-resizer::before {
  content: '';
  position: absolute;
  top: 0;
  left: 50%;
  width: 2px;
  height: 100%;
  transform: translateX(-50%);
  background: transparent;
}

.chat-split-resizer:hover::before,
.chat-split-resizer--active::before {
  background: transparent;
}

.chat-split-resizer:focus-visible {
  outline: none;
}

.chat-split-resizer:focus-visible::before {
  box-shadow: none;
}

.runtime-floating-panel {
  position: absolute;
  top: 0.5rem;
  right: 0.75rem;
  bottom: 0.5rem;
  width: 360px;
  z-index: 10;
  pointer-events: none;
}

.runtime-floating-panel--full {
  top: 0;
  right: 0;
  bottom: 0;
  left: 0;
  width: auto;
}

.runtime-floating-shell {
  display: flex;
  height: 100%;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid #e2e8f0;
  border-radius: 1rem;
  background: rgba(248, 250, 252, 0.96);
  box-shadow: 0 18px 48px rgba(15, 23, 42, 0.12);
  backdrop-filter: blur(10px);
  pointer-events: auto;
}

.runtime-floating-panel--full .runtime-floating-shell {
  border-radius: 0;
  border-right: 0;
  border-left: 0;
}

.runtime-floating-header {
  border-bottom: 1px solid rgba(226, 232, 240, 0.9);
  padding: 0.85rem 1rem 0.75rem;
}

.runtime-floating-body {
  display: flex;
  flex: 1;
  min-height: 0;
  flex-direction: column;
  gap: 0.75rem;
  overflow: auto;
  padding: 0.9rem 1rem 1rem;
}

.runtime-tool-text {
  overflow-wrap: anywhere;
  word-break: break-word;
  white-space: pre-wrap;
  border-radius: 0.75rem;
  background: #f8fafc;
  padding: 0.55rem 0.7rem;
  font-size: 0.75rem;
  line-height: 1.55;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, Liberation Mono, monospace;
}

.runtime-tool-text.is-collapsed {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 4;
}

.runtime-tool-text.is-scrollable {
  max-height: 9rem;
  overflow: auto;
}

.runtime-tool-text--error {
  background: #fef2f2;
}

.runtime-tool-toggle {
  border: 0;
  background: transparent;
  padding: 0;
  color: #475569;
  cursor: pointer;
  font-size: 0.75rem;
  line-height: 1;
}

.runtime-tool-toggle:hover {
  color: #0f172a;
}

.message-card {
  min-width: 0;
}

.message-card[data-share-mode='true'] {
  cursor: pointer;
  transition: box-shadow 0.18s ease, transform 0.18s ease;
}

.message-card[data-share-mode='true']:hover {
  box-shadow: inset 0 0 0 9999px rgba(59, 130, 246, 0.08);
}

.message-card[data-share-mode='true']:active {
  box-shadow: inset 0 0 0 9999px rgba(59, 130, 246, 0.14);
  transform: translateY(1px);
}

.message-card[data-share-mode='true'][data-selected='true'] {
  box-shadow:
    inset 0 0 0 9999px rgba(59, 130, 246, 0.14),
    0 0 0 1px rgba(59, 130, 246, 0.35);
}

.message-actions {
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.2s ease;
}

.message-card:hover .message-actions,
.message-card:focus-within .message-actions {
  opacity: 1;
  pointer-events: auto;
}

.message-text-btn {
  background: transparent;
  border: 0;
  padding: 0;
  color: #64748b;
  cursor: pointer;
  line-height: 1;
  transition: color 0.2s ease;
}

.message-text-btn:hover {
  color: #111827;
}

.message-card[data-role='user'] .message-text-btn {
  color: rgba(255, 255, 255, 0.85);
}

.message-card[data-role='user'] .message-text-btn:hover {
  color: #fff;
}

.share-select-indicator {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.25rem;
  height: 1.25rem;
  padding: 0;
  border: 0;
  background: transparent;
  cursor: pointer;
}

.share-select-mark {
  width: 0.9rem;
  height: 0.9rem;
  border-radius: 0.28rem;
  border: 1px solid #bfdbfe;
  background: #fff;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.6);
  transition: background-color 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
}

.share-select-mark.is-selected {
  border-color: #2563eb;
  background: #2563eb;
  box-shadow: inset 0 0 0 2px rgba(255, 255, 255, 0.92);
}
</style>
