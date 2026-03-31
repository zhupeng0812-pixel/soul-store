<script setup lang="ts">
import { computed, inject, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NDropdown,
  NEmpty,
  NInput,
  NModal,
  NPopover,
  NSpin,
  NTag,
  NTooltip,
  useMessage,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type {
  DesktopFileEntry,
  DesktopFileContent,
  DesktopRemoteRuntimeModel,
  DesktopMessage,
  DesktopSession,
  DesktopWorkspaceBrowserQuoteRequest,
  DesktopWorkspaceFileQuoteRequest,
  DesktopWorkspace,
} from '../types'
import DesktopConfirmModal from './DesktopConfirmModal.vue'
import DesktopOverflowTooltip from './DesktopOverflowTooltip.vue'
import DesktopImageViewer from './DesktopImageViewer.vue'
import DesktopIcon from './DesktopIcon.vue'
import { isDesktopUploadAbortError, useDesktopInlineUploadBar } from '../composables/useDesktopInlineUploadBar'
import { useDesktopUploadDisplaySource } from '../composables/useDesktopUploadDisplaySource'
import {
  deriveRemoteUploadDir,
  resolveRemoteSessionId,
  resolveRemoteSessionKey,
} from '../utils/remote-workspace.mjs'
import {
  isRemoteChatViewportNearBottom,
  resolveRemoteChatMessagesForSession,
  resolveRemoteSessionKeyAfterRefresh,
  shouldRefreshRemoteSessionAfterSwitch,
} from '../utils/remote-chat.mjs'
import {
  buildRemoteTraceMarkdown,
  formatRemoteChatMessageForCopy,
  formatRemoteChatMessageForQuote,
  formatRemoteStatusPhase,
  formatRemoteToolPhase,
  getRemoteTraceDetail,
  getRemoteTraceTitle,
  isRemoteTraceMessage,
  REMOTE_TRACE_MESSAGE_PREFIX,
} from '../utils/remote-chat-format.mjs'
import {
  isRemoteTraceCollapsedState,
  toggleRemoteTraceCollapseState,
} from '../utils/remote-trace-collapse.mjs'
import {
  extractDroppedFilesFromTransfer,
  extractDroppedLocalPathsFromTransfer,
} from '../utils/remote-chat-drop-upload.mjs'
import {
  buildRemoteChatExportFilename,
  exportRemoteChatAsJson,
  exportRemoteChatAsMarkdown,
} from '../utils/remote-chat-export.mjs'
import { buildRemoteSessionSummaryFingerprint } from '../utils/remote-chat-cache.mjs'
import {
  findRemoteModelBindingByTarget,
  formatRemoteModelLabel,
  resolveRemoteModelBadge,
  resolveRemoteModelBadgeRank,
  resolveRemoteModelIndicator,
  resolveRemoteModelSlashSelection,
  resolveRemoteModelSwitchTarget,
  rewriteRemoteModelSlashCommand,
} from '../utils/remote-model.mjs'
import {
  normalizeSafeEmbeddedBrowserUrl,
  normalizeSafeExternalUrl,
} from '../../../shared/external-links.mjs'
import { getHiddenWorkspaceRootKey } from '../utils/file-tree.mjs'
import {
  toActualRemoteWorkspacePath,
  toDisplayRemoteWorkspacePath,
} from '../utils/remote-files.mjs'
import {
  formatWorkspaceFileQuote,
  formatWorkspaceFileQuotePreview,
} from '../utils/workspace-file-quote'
import {
  buildWorkspaceBrowserContinuationPrompt,
  formatWorkspaceBrowserQuote,
  formatWorkspaceBrowserQuotePreview,
} from '../utils/workspace-browser-quote'
import { createObjectUrlFromDataUrl, revokeObjectUrl } from '../utils/blob-url.mjs'
import { renderMarkdownPreview } from '../utils/markdown-preview.ts'
import { useDesktopWorkspaceContext } from '../workspace/context'
import {
  DesktopLayoutChromeContextKey,
  type DesktopLayoutChromeContextValue,
  type DesktopTitlebarWorkspaceSummary,
} from '../layout/context'
import {
  DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST,
  dispatchDesktopCommandEvent,
} from '../commands/command-events'

const props = withDefaults(defineProps<{
  workspace: DesktopWorkspace
  currentEntry?: DesktopFileEntry | null
  initialSessionId?: string | null
  showSessionPicker?: boolean
}>(), {
  currentEntry: null,
  initialSessionId: null,
  showSessionPicker: true,
})

interface MentionSuggestionOption {
  key: string
  name: string
  path: string
  actualPath: string
  isDir: boolean
}

interface ComposerMentionContext {
  replaceStart: number
  replaceEnd: number
  directory: string
  search: string
}

interface HashSuggestionOption {
  key: string
  name: string
  path: string
  actualPath: string
  isDir: boolean
  braceWrapped: boolean
}

interface ComposerHashContext {
  replaceStart: number
  replaceEnd: number
  directory: string
  search: string
  braceWrapped: boolean
}

type SlashCommandScope = 'root' | 'model'

interface SlashSuggestionOption {
  key: string
  command: string
  label: string
  description: string
  insertText: string
  scope: SlashCommandScope
  hasChildren?: boolean
  badge?: string | null
}

interface ComposerSlashContext {
  replaceStart: number
  replaceEnd: number
  scope: SlashCommandScope
  search: string
}

interface ComposerAttachment {
  type: 'image' | 'file'
  name: string
  path: string
  size: number
  mimeType?: string | null
}

interface PendingWorkspaceQuote {
  key: string
  request: DesktopWorkspaceFileQuoteRequest
  title: string
  detail: string
}

interface PendingBrowserQuote {
  key: string
  request: DesktopWorkspaceBrowserQuoteRequest
  title: string
  detail: string
}

interface AssistantBrowserOpenAction {
  type: 'browser.open'
  url: string
  title: string | null
  reason: string | null
  rawBlock: string
}

const DESKTOP_CHAT_BROWSER_OPEN_ENABLED = false

interface FailedRemoteMessage {
  content: string
  attachments: ComposerAttachment[]
}

interface RemoteTraceToolState {
  key: string
  toolName: string
  phase: string
  phaseLabel: string
  argsSummary: string
  resultSummary: string
  isError: boolean
}

interface RemoteTraceSnapshot {
  messageId: string
  scope: string
  statusLabel: string
  statusDetail: string
  reasoning: string
  tools: Map<string, RemoteTraceToolState>
}

type AttachmentPreviewKind = 'image' | 'pdf'
type ChatExportFormat = 'markdown' | 'json'
type RemoteCloudEvent = Parameters<Parameters<typeof desktopApi.cloud.onEvent>[0]>[0]
type RemoteSessionSummary = {
  sessionKey: string
  title: string | null
  model: string | null
  messageCount: number
  lastMessageAt: string | null
  firstMessage: string | null
  totalTokens: number
  summaryFingerprint: string
}

interface RemoteAssistantWorkspaceCache {
  remoteSessions: RemoteSessionSummary[]
  remoteInstanceModels: DesktopRemoteRuntimeModel[]
  localSessions: DesktopSession[]
  sessionModelFullNames: Record<string, string>
  currentSessionKey: string
  loadedMessageSessionKey: string
  messagesBySessionKey: Map<string, DesktopMessage[]>
}

const remoteAssistantWorkspaceCache = new Map<string, RemoteAssistantWorkspaceCache>()
const INTERNAL_HEARTBEAT_WHITESPACE_RE = /\s+/g
const INTERNAL_HEARTBEAT_PROCESS_MARKERS = [
  '我需要先处理heartbeat检查',
  '根据之前的记录',
  '根据指令',
  'read工具被全局断路器阻止了',
  '全局断路器',
  'i need to handle heartbeat',
  "i'll read the heartbeat.md file",
  'i will read the heartbeat.md file',
  'see if there are any tasks that need attention',
  'based on the previous record',
  'according to the instruction',
  'global circuit breaker',
  'read tool',
] as const
const INTERNAL_HEARTBEAT_CONTEXT_MARKERS = [
  'heartbeat.md',
  'heartbeat检查',
  '心跳检查',
  'heartbeat poll',
  '心跳轮询',
  'heartbeat check',
] as const
const INTERNAL_HEARTBEAT_RESPONSE_MARKERS = [
  'heartbeat_ok',
  '回复heartbeat_ok',
  'reply heartbeat_ok',
  '只包含注释',
  'only contains comments',
  'essentially empty',
  'template with instructions to keep it empty',
  'skip heartbeat api calls',
  '没有需要处理的任务',
  'nothing needs attention',
  'no actual tasks listed that need attention',
] as const
const INTERNAL_HEARTBEAT_PARTIAL_MARKERS = [
  '我需要先处理heartbeat检查',
  'read工具被全局断路器阻止了',
  '根据指令，当文件只包含注释时',
  'i need to handle heartbeat',
  "i'll read the heartbeat.md file",
  'the heartbeat.md file is essentially empty',
  'skip heartbeat api calls',
  'no actual tasks listed that need attention',
  'read tool was blocked by the global circuit breaker',
  'when the file only contains comments',
] as const
const REMOTE_WORKSPACE_MUTATION_TOOL_NAMES = new Set([
  'write',
  'write_file',
  'edit',
  'multi_edit',
  'str_replace',
  'apply_patch',
  'delete',
  'delete_file',
  'remove',
  'remove_file',
  'rename',
  'rename_file',
  'move',
  'move_file',
  'copy',
  'copy_file',
  'mkdir',
  'mkdirp',
  'create_file',
  'create_directory',
  'create_dir',
])

function clonePlain<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

function normalizeRemoteModelFullName(value: string | null | undefined) {
  const normalized = String(value || '').trim()
  return normalized || null
}

function resolveStoredRemoteModelFullName(value: string | null | undefined) {
  const normalized = normalizeRemoteModelFullName(value)
  if (!normalized) return null
  return findRemoteModelBindingByTarget(remoteInstanceModels.value, normalized)?.fullName || normalized
}

const layoutChrome = inject<DesktopLayoutChromeContextValue | null>(DesktopLayoutChromeContextKey, null)
const emit = defineEmits<{
  (e: 'session-changed', sessionId: string | null): void
  (e: 'files-changed'): void
  (e: 'open-file', relativePath: string): void
}>()

const route = useRoute()
const router = useRouter()
const workspaceContext = useDesktopWorkspaceContext()
const message = useMessage()
const sidebarCollapsed = computed(() => layoutChrome?.sidebarCollapsed.value ?? false)
const DEFAULT_REMOTE_REASONING_LEVEL = 'stream'
const DEFAULT_REMOTE_VERBOSE_LEVEL = 'full'
const cloudSession = ref<Awaited<ReturnType<typeof desktopApi.cloud.getSession>> | null>(null)
const remoteSessions = ref<RemoteSessionSummary[]>([])
const remoteInstanceModels = ref<DesktopRemoteRuntimeModel[]>([])
const localSessions = ref<DesktopSession[]>([])
const sessionModelFullNames = ref<Record<string, string>>({})
const pendingSessionModelOverrides = ref<Record<string, string>>({})
const sessionsPendingRemoteRefresh = ref<Record<string, boolean>>({})
const currentSessionKey = ref('')
const draftingNewSession = ref(false)
const loadedMessageSessionKey = ref('')
const currentModelFullName = ref<string | null>(null)
const chatMessages = ref<DesktopMessage[]>([])
const liveRemoteReply = ref('')
const liveRemoteReplyScope = ref('')
const shareMode = ref(false)
const selectedMessageIds = ref<string[]>([])
const loading = ref(false)
const refreshingSessionList = ref(false)
const refreshingCurrentChat = ref(false)
const loadingModels = ref(false)
const sending = ref(false)
const uploadBar = useDesktopInlineUploadBar()
useDesktopUploadDisplaySource(uploadBar)
const uploading = computed(() => uploadBar.state.value.active)
const streamStatus = ref<'idle' | 'connecting' | 'connected' | 'error'>('idle')
const activeStreamSessionKey = ref('')
interface RemoteReplyPerfTrace {
  traceId: string
  sessionKey: string
  messageId: string | null
  promptChars: number
  attachmentCount: number
  streamWarm: boolean
  requestedAt: number
  dispatchedAt: number | null
  connectedAt: number | null
  firstTokenAt: number | null
  completedAt: number | null
}
let remoteReplyPerfTrace: RemoteReplyPerfTrace | null = null
const remoteReasoningBuffers = new Map<string, string>()
const remoteTraceSnapshots = new Map<string, RemoteTraceSnapshot>()
const remoteTokenBuffers = new Map<string, string>()
const ignoredInternalHeartbeatTraceScopes = new Set<string>()
const pendingRemoteTraceEvents: RemoteCloudEvent[] = []
let suppressNextComposerSuggestionRefresh = false
const awaitingRemoteReply = ref(false)
const stoppingRemoteReply = ref(false)
const slowRemoteReply = ref(false)
const pendingReplyMessageId = ref<string | null>(null)
const pendingReplySessionKey = ref<string | null>(null)
const composer = ref(String(workspaceContext.workspaceState.value?.chatComposerDraft || ''))
const pendingWorkspaceQuotes = ref<PendingWorkspaceQuote[]>([])
const pendingBrowserQuotes = ref<PendingBrowserQuote[]>([])
const renameSessionVisible = ref(false)
const renameSessionTitle = ref('')
const deleteSessionVisible = ref(false)
const renamingSession = ref(false)
const deletingSession = ref(false)
const loadingMore = ref(false)
const hasMoreMessages = ref(true)
const messageViewportRef = ref<HTMLElement | null>(null)
const messageEndRef = ref<HTMLElement | null>(null)
const shouldAutoScrollMessageViewport = ref(true)
const composerFieldRef = ref<HTMLElement | null>(null)
const mentionListRef = ref<HTMLElement | null>(null)
const hashListRef = ref<HTMLElement | null>(null)
const sessionPickerVisible = ref(false)
const modelPickerVisible = ref(false)
const remoteModelError = ref('')
const hashOpen = ref(false)
const hashLoading = ref(false)
const hashError = ref('')
const hashDirectory = ref('')
const hashSearch = ref('')
const hashReplaceStart = ref(-1)
const hashReplaceEnd = ref(-1)
const hashBraceWrapped = ref(false)
const hashSuggestions = ref<HashSuggestionOption[]>([])
const hashHighlightedIndex = ref(0)
const mentionOpen = ref(false)
const mentionLoading = ref(false)
const mentionError = ref('')
const mentionDirectory = ref('')
const mentionSearch = ref('')
const mentionReplaceStart = ref(-1)
const mentionReplaceEnd = ref(-1)
const mentionSuggestions = ref<MentionSuggestionOption[]>([])
const mentionHighlightedIndex = ref(0)
const slashListRef = ref<HTMLElement | null>(null)
const slashOpen = ref(false)
const slashScope = ref<SlashCommandScope>('root')
const slashSearch = ref('')
const slashReplaceStart = ref(-1)
const slashReplaceEnd = ref(-1)
const slashHighlightedIndex = ref(0)
const slashSuggestions = ref<SlashSuggestionOption[]>([])
const dropzoneActive = ref(false)
const pendingAttachments = ref<ComposerAttachment[]>([])
const failedMessages = ref<Map<string, FailedRemoteMessage>>(new Map())
const attachmentPreview = ref<{
  visible: boolean
  loading: boolean
  error: string
  attachment: ComposerAttachment | null
  content: DesktopFileContent | null
  kind: AttachmentPreviewKind | null
}>({
  visible: false,
  loading: false,
  error: '',
  attachment: null,
  content: null,
  kind: null,
})
const attachmentPdfPreviewUrl = ref<string | null>(null)
const streamChannelId = crypto.randomUUID()
const chatExportOptions = [
  { label: '导出 Markdown', key: 'markdown' },
  { label: '导出 JSON', key: 'json' },
]
const PAGE_SIZE = 50
const AUTO_SCROLL_BOTTOM_THRESHOLD_PX = 96
const IMAGE_ATTACHMENT_EXTENSIONS = new Set(['.png', '.jpg', '.jpeg', '.webp', '.gif', '.svg'])
const PDF_ATTACHMENT_EXTENSIONS = new Set(['.pdf'])
const IMAGE_ATTACHMENT_MIME_TYPES: Record<string, string> = {
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml',
}

let unsubscribeCloud: (() => void) | null = null
let slowReplyTimer: number | null = null
let replyPollTimer: number | null = null
let remoteWorkspaceFilesChangedTimer: number | null = null
let ignoreNextSessionWatch = false
let mentionLoadToken = 0
let hashLoadToken = 0
let skipNextMentionCursorSync = false
let dropzoneDepth = 0

const mentionDirectoryCache = new Map<string, DesktopFileEntry[]>()
const hiddenMentionRootKey = ref<string | null | undefined>(undefined)

function getDisplayRemoteSuggestionPath(path: string | null | undefined) {
  return toDisplayRemoteWorkspacePath(path, hiddenMentionRootKey.value ?? null)
}

function getActualRemoteSuggestionPath(path: string | null | undefined, options?: { allowRoot?: boolean }) {
  return toActualRemoteWorkspacePath(path, hiddenMentionRootKey.value ?? null, options)
}

async function ensureMentionDirectoryEntriesRaw(directory = '') {
  const cacheKey = directory || ''
  const cached = mentionDirectoryCache.get(cacheKey)
  if (cached) return cached
  const entries = await desktopApi.cloud.listFiles(props.workspace.remoteInstanceId || '', cacheKey)
  mentionDirectoryCache.set(cacheKey, entries)
  return entries
}

async function ensureHiddenMentionRootKey() {
  if (hiddenMentionRootKey.value !== undefined) {
    return hiddenMentionRootKey.value
  }
  const rootEntries = await ensureMentionDirectoryEntriesRaw('')
  hiddenMentionRootKey.value = getHiddenWorkspaceRootKey(rootEntries)
  return hiddenMentionRootKey.value
}

function buildMentionSuggestionOption(entry: DesktopFileEntry) {
  return {
    key: entry.relativePath,
    name: entry.name,
    path: getDisplayRemoteSuggestionPath(entry.relativePath) || entry.name,
    actualPath: entry.relativePath,
    isDir: entry.isDir,
  }
}

const currentLocalSession = computed(
  () =>
    localSessions.value.find((item) => item.backendSessionKey === currentSessionKey.value) || null,
)

const currentRemoteSession = computed(
  () => remoteSessions.value.find((item) => item.sessionKey === currentSessionKey.value) || null,
)
const currentSessionDisplayTitle = computed(() => {
  if (currentRemoteSession.value) {
    return getSessionDisplayTitle(currentRemoteSession.value)
  }
  return currentSessionKey.value || ''
})
const orderedRemoteSessions = computed(() =>
  remoteSessions.value.map((session) => ({
    ...session,
    displayTitle: getSessionDisplayTitle(session),
    isCurrent: session.sessionKey === currentSessionKey.value,
  })),
)
const selectedMessages = computed(() =>
  chatMessages.value.filter((item) => selectedMessageIds.value.includes(item.messageId)),
)
const shareSelectionCount = computed(() => selectedMessageIds.value.length)
const expandedRemoteTraceIds = ref<string[]>([])
const collapsedRemoteTraceIds = ref<string[]>([])
const settledRemoteTraceIds = computed(() => {
  const ids = new Set<string>()
  let assistantSeen = Boolean(String(liveRemoteReply.value || '').trim())
  for (let index = chatMessages.value.length - 1; index >= 0; index -= 1) {
    const item = chatMessages.value[index]
    if (!item) continue
    if (item.role === 'assistant') {
      assistantSeen = true
      continue
    }
    if (assistantSeen && isRemoteTraceMessage(item)) {
      ids.add(item.messageId)
    }
  }
  return ids
})

const currentModelBinding = computed<DesktopRemoteRuntimeModel | null>(() => {
  if (!remoteInstanceModels.value.length) return null
  const matchedModel = findRemoteModelBindingByTarget(
    remoteInstanceModels.value,
    currentModelFullName.value,
  ) as DesktopRemoteRuntimeModel | null
  return (
    matchedModel ||
    remoteInstanceModels.value.find((item) => item.isDefault) ||
    remoteInstanceModels.value[0] ||
    null
  )
})

const titlebarConnectionStatus = computed(() => {
  if (streamStatus.value === 'error') return 'error'
  if (streamStatus.value === 'connected') return 'connected'
  if (streamStatus.value === 'connecting') return 'connecting'
  return 'idle'
})
const titlebarWorkspaceSummary = computed<DesktopTitlebarWorkspaceSummary>(() => ({
  workspaceName: props.workspace.shellName || props.workspace.name || '远程工作区',
  connectionStatus: titlebarConnectionStatus.value,
  connectionStatusType:
    streamStatus.value === 'error'
      ? 'error'
      : streamStatus.value === 'connected'
        ? 'success'
        : 'default',
}))

function syncTitlebarWorkspaceSummary() {
  layoutChrome?.setTitlebarWorkspaceSummary(titlebarWorkspaceSummary.value)
}

function isCurrentRemoteModel(model: DesktopRemoteRuntimeModel | null | undefined) {
  if (!model || !currentModelBinding.value) return false
  return String(model.fullName || '').trim() === String(currentModelBinding.value.fullName || '').trim()
}

function modelSupportsImageInput(model: DesktopRemoteRuntimeModel | null | undefined) {
  const inputModalities = model?.inputModalities
  if (!inputModalities?.length) {
    return true
  }
  return inputModalities.some((modality) => String(modality).trim().toLowerCase() === 'image')
}

const currentModelSupportsImageInput = computed(() => {
  return modelSupportsImageInput(currentModelBinding.value)
})

const currentModelIndicator = computed(() => {
  return resolveRemoteModelIndicator({
    currentModelFullName: currentModelFullName.value,
    remoteInstanceModels: remoteInstanceModels.value,
    loadingModels: loadingModels.value,
    remoteModelError: remoteModelError.value,
    loggedIn: Boolean(cloudSession.value?.loggedIn),
  })
})

const sortedRemoteInstanceModels = computed(() =>
  [...remoteInstanceModels.value].sort((left, right) => {
    const leftBadge = getRemoteModelBadgeLabel(left)
    const rightBadge = getRemoteModelBadgeLabel(right)
    const badgeRankDiff =
      resolveRemoteModelBadgeRank(leftBadge) - resolveRemoteModelBadgeRank(rightBadge)
    if (badgeRankDiff !== 0) return badgeRankDiff
    const sortOrderDiff = left.sortOrder - right.sortOrder
    if (sortOrderDiff !== 0) return sortOrderDiff
    return formatRemoteModelLabel(left).localeCompare(formatRemoteModelLabel(right), 'zh-Hans-CN')
  }),
)

function getRemoteModelBadgeLabel(model: DesktopRemoteRuntimeModel) {
  const baseBadge = resolveRemoteModelBadge(model, currentModelFullName.value)
  if (!isCurrentRemoteModel(model)) {
    return baseBadge
  }
  if (!baseBadge) {
    return '当前'
  }
  return baseBadge.includes('当前') ? baseBadge : `当前 / ${baseBadge}`
}

function getRemoteModelDisplayName(model: DesktopRemoteRuntimeModel | null | undefined) {
  const rawLabel = String(model?.displayName || model?.modelName || '').trim()
  if (!rawLabel) {
    return String(model?.modelName || '').trim()
  }
  return rawLabel.split('·')[0]?.trim() || rawLabel
}

const currentModelTriggerLabel = computed(() => {
  if (currentModelBinding.value) {
    return getRemoteModelDisplayName(currentModelBinding.value)
  }
  const rawIndicatorLabel = String(currentModelIndicator.value?.label || '').trim()
  if (!rawIndicatorLabel) {
    return cloudSession.value?.loggedIn ? '服务端默认' : '登录后选择'
  }
  return rawIndicatorLabel.split('·')[0]?.trim() || rawIndicatorLabel
})

const shouldRefreshRemoteConnectionState = computed(() => {
  return (
    streamStatus.value === 'error'
    || workspaceContext.remoteBridgeOffline.value
    || Boolean(workspaceContext.remoteWarning.value)
    || Boolean(workspaceContext.remoteFatalError.value)
  )
})

const pendingQuoteCount = computed(
  () => pendingWorkspaceQuotes.value.length + pendingBrowserQuotes.value.length,
)
const pendingBrowserSnapshotAttachmentCount = computed(() => {
  const uniquePaths = new Set<string>()
  for (const item of pendingBrowserQuotes.value) {
    const jsonPath = String(item.request.structureJsonPath || '').trim()
    if (jsonPath) uniquePaths.add(jsonPath)
  }
  return uniquePaths.size
})

async function selectRemoteModel(modelFullName: string) {
  if (!props.workspace.remoteInstanceId) return
  const normalizedModelFullName = String(modelFullName || '').trim()
  if (!normalizedModelFullName) return
  if (pendingQuoteCount.value) {
    message.warning('Slash 命令不能和引用一起发送，请先移除当前引用')
    return
  }
  if (pendingAttachments.value.length) {
    message.warning('Slash 命令不能和附件一起发送，请先移除附件')
    return
  }
  const selectedModel =
    remoteInstanceModels.value.find((item) => item.fullName === normalizedModelFullName) || null
  const resolvedModelFullName =
    resolveStoredRemoteModelFullName(normalizedModelFullName) || normalizedModelFullName
  const changed =
    resolveStoredRemoteModelFullName(currentModelFullName.value) !== resolvedModelFullName
  modelPickerVisible.value = false
  if (!changed) {
    nextTick(() => focusComposer())
    return
  }
  const targetSessionKey = currentSessionKey.value || `session-${crypto.randomUUID().slice(0, 12)}`
  try {
    const result = await desktopApi.cloud.updateChatSession(
      props.workspace.remoteInstanceId,
      targetSessionKey,
      { model: resolvedModelFullName },
    )
    draftingNewSession.value = false
    setCurrentSessionKeySilently(result.sessionKey || targetSessionKey)
    currentModelFullName.value = resolveStoredRemoteModelFullName(
      result.model || resolvedModelFullName,
    )
    rememberSessionModel(result.sessionKey || targetSessionKey, currentModelFullName.value, {
      preserveUntilRemoteSync: true,
    })
    void loadRemoteSessions().catch(() => {})
    message.success(`已切换到 ${getRemoteModelDisplayName(selectedModel) || normalizedModelFullName}`)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '切换远程模型失败')
  }
  nextTick(() => focusComposer())
}

const composerStatusText = computed(() => {
  const parts = []
  if (pendingAttachments.value.length) {
    parts.push(`已附加 ${pendingAttachments.value.length} 项`)
  }
  if (pendingQuoteCount.value) {
    parts.push(`已引用 ${pendingQuoteCount.value} 项`)
  }
  if (pendingBrowserSnapshotAttachmentCount.value) {
    parts.push(`页面快照 ${pendingBrowserSnapshotAttachmentCount.value} 个文件将随消息发送`)
  }
  const mentionedPaths = extractMentionedRemotePaths(composer.value)
  if (mentionedPaths.length) {
    parts.push(`@文件 ${mentionedPaths.length} 项`)
  }
  return parts.join(' · ')
})



const hashDirectoryLabel = computed(() => {
  const displayDirectory = getDisplayRemoteSuggestionPath(hashDirectory.value)
  return displayDirectory ? `/${displayDirectory}` : '/'
})

const highlightedHash = computed(
  () => hashSuggestions.value[hashHighlightedIndex.value] || null,
)

const mentionDirectoryLabel = computed(() => {
  const displayDirectory = getDisplayRemoteSuggestionPath(mentionDirectory.value)
  return displayDirectory ? `/${displayDirectory}` : '/'
})

const highlightedMention = computed(
  () => mentionSuggestions.value[mentionHighlightedIndex.value] || null,
)

const slashCommandCatalog = computed<SlashSuggestionOption[]>(() => {
  const builtins: SlashSuggestionOption[] = [
    {
      key: 'slash-commands',
      command: '/commands',
      label: '/commands',
      description: '让当前远程实例列出可用 slash 命令',
      insertText: '/commands',
      scope: 'root',
      badge: '实例',
    },
    {
      key: 'slash-help',
      command: '/help',
      label: '/help',
      description: '查看当前远程实例的帮助信息',
      insertText: '/help',
      scope: 'root',
      badge: '实例',
    },
    {
      key: 'slash-agents',
      command: '/agents',
      label: '/agents',
      description: '查看当前远程实例可用的 agents',
      insertText: '/agents',
      scope: 'root',
      badge: '实例',
    },
    {
      key: 'slash-model',
      command: '/model',
      label: '/model',
      description: '切换当前远程实例的模型，候选项来自这台实例',
      insertText: '/model ',
      scope: 'root',
      hasChildren: true,
      badge: remoteInstanceModels.value.length ? `${remoteInstanceModels.value.length} 模型` : '模型',
    },
  ]

  const modelCommands = remoteInstanceModels.value.map((item) => ({
    key: `slash-model-${item.fullName}`,
    command: '/model',
    label: item.displayName,
    description: item.providerDisplayName
      ? `${item.fullName} · ${item.providerDisplayName}`
      : item.fullName,
    insertText: `/model ${resolveRemoteModelSwitchTarget(item)}`,
    scope: 'model' as const,
    badge: item.isDefault ? '默认' : null,
  }))

  return [...builtins, ...modelCommands]
})

const highlightedSlash = computed(
  () => slashSuggestions.value[slashHighlightedIndex.value] || null,
)

function toCachedRemoteSession(session: DesktopSession) {
  return {
    sessionKey: session.backendSessionKey || session.sessionId,
    title: session.title || null,
    model: session.modelId || null,
    messageCount: 0,
    lastMessageAt: session.updatedAt || session.createdAt || null,
    firstMessage: null,
    totalTokens: 0,
    summaryFingerprint:
      session.remoteSummaryFingerprint ||
      buildRemoteSessionSummaryFingerprint({
        title: session.title || null,
        model: session.modelId || null,
        messageCount: 0,
        lastMessageAt: session.updatedAt || session.createdAt || null,
        totalTokens: 0,
      }),
  }
}

function findLocalSessionByKey(sessionKey: string | null | undefined) {
  const normalizedSessionKey = String(sessionKey || '').trim()
  if (!normalizedSessionKey) return null
  return localSessions.value.find((item) => item.backendSessionKey === normalizedSessionKey) || null
}

function getRemoteSessionSummary(sessionKey: string | null | undefined) {
  const normalizedSessionKey = String(sessionKey || '').trim()
  if (!normalizedSessionKey) return null
  return remoteSessions.value.find((item) => item.sessionKey === normalizedSessionKey) || null
}

function shouldRefreshMessagesForSession(
  sessionKey: string | null | undefined,
  options: { localMessageCount?: number } = {},
) {
  const normalizedSessionKey = String(sessionKey || '').trim()
  if (!normalizedSessionKey) return false
  if (hasSessionPendingRemoteRefresh(normalizedSessionKey)) {
    return true
  }
  const localSession = findLocalSessionByKey(normalizedSessionKey)
  if (!localSession) {
    return true
  }
  const remoteSummary = getRemoteSessionSummary(normalizedSessionKey)
  const localMessageCount = Number.isFinite(Number(options.localMessageCount))
    ? Number(options.localMessageCount)
    : 0
  if (!localMessageCount && Number(remoteSummary?.messageCount || 0) > 0) {
    return true
  }
  if (!remoteSummary?.summaryFingerprint) {
    return !localSession.remoteSummaryFingerprint && !localSession.lastRemoteMessagesSyncedAt
  }
  if (!localSession.remoteSummaryFingerprint) {
    return true
  }
  return remoteSummary.summaryFingerprint !== localSession.remoteSummaryFingerprint
}

function shouldResumeStreamForSession(sessionKey: string | null | undefined) {
  const normalizedSessionKey = String(sessionKey || '').trim()
  if (!normalizedSessionKey) return false
  return pendingReplySessionKey.value === normalizedSessionKey || awaitingRemoteReply.value
}

async function revalidateActiveSessionFromRemote(options: { forceScrollToBottom?: boolean } = {}) {
  const sessionKey = currentSessionKey.value
  if (!sessionKey) return
  if (
    shouldRefreshMessagesForSession(sessionKey, {
      localMessageCount:
        loadedMessageSessionKey.value === sessionKey ? chatMessages.value.length : 0,
    })
  ) {
    await loadRemoteMessages({
      forceScrollToBottom: options.forceScrollToBottom,
      summaryFingerprint: getRemoteSessionSummary(sessionKey)?.summaryFingerprint || null,
    })
    return
  }
  if (shouldResumeStreamForSession(sessionKey)) {
    await startStream(sessionKey)
  }
}

function readWorkspaceCache(workspaceId = props.workspace.workspaceId) {
  const cached = remoteAssistantWorkspaceCache.get(workspaceId)
  if (!cached) return null
  return {
    remoteSessions: clonePlain(cached.remoteSessions),
    remoteInstanceModels: clonePlain(cached.remoteInstanceModels),
    localSessions: clonePlain(cached.localSessions),
    sessionModelFullNames: clonePlain(cached.sessionModelFullNames),
    currentSessionKey: cached.currentSessionKey,
    loadedMessageSessionKey: cached.loadedMessageSessionKey,
    messagesBySessionKey: new Map(
      Array.from(cached.messagesBySessionKey.entries(), ([sessionKey, messages]) => [
        sessionKey,
        clonePlain(messages),
      ]),
    ),
  } satisfies RemoteAssistantWorkspaceCache
}

function writeWorkspaceCacheSnapshot(options: {
  workspaceId?: string
  currentSessionKey?: string
  loadedMessageSessionKey?: string
} = {}) {
  const workspaceId = options.workspaceId || props.workspace.workspaceId
  if (!workspaceId) return
  const cached = remoteAssistantWorkspaceCache.get(workspaceId) || {
    remoteSessions: [],
    remoteInstanceModels: [],
    localSessions: [],
    sessionModelFullNames: {},
    currentSessionKey: '',
    loadedMessageSessionKey: '',
    messagesBySessionKey: new Map<string, DesktopMessage[]>(),
  }
  cached.remoteSessions = clonePlain(remoteSessions.value)
  cached.remoteInstanceModels = clonePlain(remoteInstanceModels.value)
  cached.localSessions = clonePlain(localSessions.value)
  cached.sessionModelFullNames = clonePlain(sessionModelFullNames.value)
  cached.currentSessionKey = options.currentSessionKey ?? currentSessionKey.value
  cached.loadedMessageSessionKey = options.loadedMessageSessionKey ?? loadedMessageSessionKey.value
  const messageSessionKey = options.loadedMessageSessionKey ?? loadedMessageSessionKey.value
  if (messageSessionKey) {
    cached.messagesBySessionKey.set(messageSessionKey, clonePlain(chatMessages.value))
  }
  remoteAssistantWorkspaceCache.set(workspaceId, cached)
}

function restoreMessagesFromWorkspaceCache(sessionKey: string) {
  const cached = readWorkspaceCache()
  if (!cached) return false
  const messages = cached.messagesBySessionKey.get(sessionKey)
  if (!messages) return false
  const visibleMessages = filterVisibleRemoteChatMessages(messages)
  clearRemoteTraceState()
  chatMessages.value = visibleMessages
  loadedMessageSessionKey.value = sessionKey
  hasMoreMessages.value = visibleMessages.length >= PAGE_SIZE
  syncSelectedSession()
  scrollToBottom(true)
  return true
}

function markSessionPendingRemoteRefresh(sessionKey: string | null | undefined) {
  const normalizedSessionKey = String(sessionKey || '').trim()
  if (!normalizedSessionKey) return
  sessionsPendingRemoteRefresh.value = {
    ...sessionsPendingRemoteRefresh.value,
    [normalizedSessionKey]: true,
  }
}

function clearSessionPendingRemoteRefresh(sessionKey: string | null | undefined) {
  const normalizedSessionKey = String(sessionKey || '').trim()
  if (!normalizedSessionKey || !sessionsPendingRemoteRefresh.value[normalizedSessionKey]) return
  const next = { ...sessionsPendingRemoteRefresh.value }
  delete next[normalizedSessionKey]
  sessionsPendingRemoteRefresh.value = next
}

function hasSessionPendingRemoteRefresh(sessionKey: string | null | undefined) {
  const normalizedSessionKey = String(sessionKey || '').trim()
  return Boolean(normalizedSessionKey && sessionsPendingRemoteRefresh.value[normalizedSessionKey])
}

function getRememberedSessionModel(sessionKey: string | null | undefined) {
  const normalizedSessionKey = String(sessionKey || '').trim()
  if (!normalizedSessionKey) return null
  return normalizeRemoteModelFullName(sessionModelFullNames.value[normalizedSessionKey])
}

function buildSessionModelMap(sessions: RemoteSessionSummary[]) {
  const next: Record<string, string> = {}
  for (const session of sessions) {
    const normalizedSessionKey = String(session.sessionKey || '').trim()
    const normalizedModel = resolveStoredRemoteModelFullName(session.model)
    if (!normalizedSessionKey || !normalizedModel) continue
    next[normalizedSessionKey] = normalizedModel
  }
  return next
}

function rememberSessionModel(
  sessionKey: string | null | undefined,
  modelFullName: string | null | undefined,
  options?: { preserveUntilRemoteSync?: boolean },
) {
  const normalizedSessionKey = String(sessionKey || '').trim()
  if (!normalizedSessionKey) return
  const normalizedModelFullName = resolveStoredRemoteModelFullName(modelFullName)
  const next = { ...sessionModelFullNames.value }
  const nextOverrides = { ...pendingSessionModelOverrides.value }
  if (normalizedModelFullName) {
    next[normalizedSessionKey] = normalizedModelFullName
    if (options?.preserveUntilRemoteSync) {
      nextOverrides[normalizedSessionKey] = normalizedModelFullName
    } else if (nextOverrides[normalizedSessionKey] === normalizedModelFullName) {
      delete nextOverrides[normalizedSessionKey]
    }
  } else {
    delete next[normalizedSessionKey]
    delete nextOverrides[normalizedSessionKey]
  }
  sessionModelFullNames.value = next
  pendingSessionModelOverrides.value = nextOverrides
  writeWorkspaceCacheSnapshot()
}

function syncCurrentModelForSession(sessionKey: string | null | undefined) {
  currentModelFullName.value = resolveStoredRemoteModelFullName(getRememberedSessionModel(sessionKey))
}

async function hydrateMessagesFromLocalSession(sessionKey: string) {
  const localSession = localSessions.value.find((item) => item.backendSessionKey === sessionKey) || null
  if (!localSession) return false
  const messages = filterVisibleRemoteChatMessages(
    await desktopApi.sessions.listMessages(localSession.sessionId),
  )
  if (currentSessionKey.value !== sessionKey) {
    return false
  }
  clearRemoteTraceState()
  chatMessages.value = messages
  loadedMessageSessionKey.value = sessionKey
  hasMoreMessages.value = messages.length >= PAGE_SIZE
  syncSelectedSession()
  writeWorkspaceCacheSnapshot()
  scrollToBottom(true)
  return true
}

function hydrateFromWorkspaceCache() {
  const cached = readWorkspaceCache()
  if (!cached) return false
  clearFailedMessages()
  clearShareSelection()
  resetChatPaginationState()
  remoteSessions.value = cached.remoteSessions
  remoteInstanceModels.value = cached.remoteInstanceModels
  localSessions.value = cached.localSessions
  sessionModelFullNames.value = cached.sessionModelFullNames

  const restoredKey = resolveRemoteSessionKey(props.initialSessionId || null, cached.localSessions)
  const currentExists =
    Boolean(cached.currentSessionKey)
    && (
      cached.remoteSessions.some((item) => item.sessionKey === cached.currentSessionKey)
      || cached.localSessions.some((item) => item.backendSessionKey === cached.currentSessionKey)
    )
  const nextSessionKey = draftingNewSession.value
    ? ''
    : currentExists
      ? cached.currentSessionKey
      : restoredKey || cached.localSessions[0]?.backendSessionKey || cached.remoteSessions[0]?.sessionKey || ''

  setCurrentSessionKeySilently(nextSessionKey)
  syncCurrentModelForSession(nextSessionKey)

  if (nextSessionKey && cached.messagesBySessionKey.has(nextSessionKey)) {
    chatMessages.value = filterVisibleRemoteChatMessages(
      cached.messagesBySessionKey.get(nextSessionKey) || [],
    )
    loadedMessageSessionKey.value = nextSessionKey
    hasMoreMessages.value = chatMessages.value.length >= PAGE_SIZE
    scrollToBottom(true)
  } else {
    chatMessages.value = []
    loadedMessageSessionKey.value = ''
  }

  syncSelectedSession()
  return true
}

function setCurrentSessionKeySilently(sessionKey: string) {
  if (currentSessionKey.value === sessionKey) {
    if (sessionKey) {
      draftingNewSession.value = false
    }
    return
  }
  expandedRemoteTraceIds.value = []
  collapsedRemoteTraceIds.value = []
  if (sessionKey) {
    draftingNewSession.value = false
  }
  ignoreNextSessionWatch = true
  currentSessionKey.value = sessionKey
}

async function hydrateFromLocalCache() {
  const cachedSessions = (await desktopApi.sessions.list(props.workspace.workspaceId)).filter(
    (item) => item.backendSessionKey,
  )
  clearFailedMessages()
  clearShareSelection()
  resetChatPaginationState()
  localSessions.value = cachedSessions
  remoteSessions.value = cachedSessions.map((item) => toCachedRemoteSession(item))

  const restoredKey = resolveRemoteSessionKey(props.initialSessionId || null, cachedSessions)
  const currentExists = cachedSessions.some((item) => item.backendSessionKey === currentSessionKey.value)
  const nextSessionKey = draftingNewSession.value
    ? ''
    : currentExists
      ? currentSessionKey.value
      : restoredKey || cachedSessions[0]?.backendSessionKey || ''

  setCurrentSessionKeySilently(nextSessionKey)
  syncCurrentModelForSession(nextSessionKey)

  if (nextSessionKey) {
    const cachedSession = cachedSessions.find((item) => item.backendSessionKey === nextSessionKey) || null
    chatMessages.value = cachedSession
      ? filterVisibleRemoteChatMessages(await desktopApi.sessions.listMessages(cachedSession.sessionId))
      : []
    loadedMessageSessionKey.value = chatMessages.value.length ? nextSessionKey : ''
    if (chatMessages.value.length) {
      scrollToBottom(true)
    }
  } else {
    chatMessages.value = []
    loadedMessageSessionKey.value = ''
  }

  syncSelectedSession()
  writeWorkspaceCacheSnapshot()
  return cachedSessions.length > 0
}

function clearRemoteWorkspaceHydratedState() {
  clearRemoteTraceState()
  setCurrentSessionKeySilently('')
  remoteSessions.value = []
  localSessions.value = []
  sessionModelFullNames.value = {}
  pendingSessionModelOverrides.value = {}
  sessionsPendingRemoteRefresh.value = {}
  chatMessages.value = []
  loadedMessageSessionKey.value = ''
  currentModelFullName.value = null
  remoteInstanceModels.value = []
  remoteModelError.value = ''
  clearFailedMessages()
  clearShareSelection()
  resetChatPaginationState()
  liveRemoteReply.value = ''
  streamStatus.value = 'idle'
  shouldAutoScrollMessageViewport.value = true
  writeWorkspaceCacheSnapshot({
    currentSessionKey: '',
    loadedMessageSessionKey: '',
  })
}

function syncSelectedSession() {
  emit('session-changed', resolveRemoteSessionId(currentSessionKey.value, localSessions.value))
}

function formatTime(iso: string | null) {
  if (!iso) return ''
  return new Date(iso).toLocaleString()
}

function getSessionDisplayTitle(session: {
  title: string | null
  firstMessage: string | null
  sessionKey: string
}) {
  return session.title || session.firstMessage || session.sessionKey
}

function renderMarkdown(content: string) {
  try {
    return renderMarkdownPreview(content || '', { enableCodeCopyButtons: true }).html
  } catch {
    return content
  }
}

function parseAssistantBrowserOpenActionCandidate(rawBlock: string) {
  const candidate = String(rawBlock || '').trim()
  if (!candidate) return null
  try {
    const parsed = JSON.parse(candidate)
    if (!parsed || typeof parsed !== 'object') return null
    const type = String((parsed as Record<string, unknown>).type || '').trim()
    const isBrowserOpenAction = type === 'browser.open'
    if (!isBrowserOpenAction) return null
    const safeUrl = normalizeSafeEmbeddedBrowserUrl((parsed as Record<string, unknown>).url)
    if (!safeUrl || safeUrl === 'about:blank') return null
    return {
      type: 'browser.open',
      url: safeUrl,
      title: String((parsed as Record<string, unknown>).title || '').trim() || null,
      reason: String((parsed as Record<string, unknown>).reason || '').trim() || null,
      rawBlock: candidate,
    } satisfies AssistantBrowserOpenAction
  } catch {
    return null
  }
}

function extractAssistantBrowserOpenAction(content: string) {
  if (!DESKTOP_CHAT_BROWSER_OPEN_ENABLED) return null
  const rawContent = String(content || '').trim()
  if (!rawContent) return null

  const fencedPattern = /```(?:json)?\s*([\s\S]*?)```/gi
  let match = fencedPattern.exec(rawContent)
  while (match) {
    const action = parseAssistantBrowserOpenActionCandidate(match[1] || '')
    if (action) {
      return {
        ...action,
        rawBlock: match[0],
      }
    }
    match = fencedPattern.exec(rawContent)
  }

  const wholeContentAction = parseAssistantBrowserOpenActionCandidate(rawContent)
  if (wholeContentAction) {
    return {
      ...wholeContentAction,
      rawBlock: rawContent,
    }
  }
  return null
}

function stripAssistantBrowserOpenAction(content: string, action: AssistantBrowserOpenAction | null) {
  if (!action?.rawBlock) return String(content || '')
  return String(content || '').replace(action.rawBlock, '').trim()
}

function getAssistantBrowserOpenAction(item: DesktopMessage) {
  if (item.role !== 'assistant') return null
  return extractAssistantBrowserOpenAction(item.content)
}

function renderRemoteMessageMarkdown(item: DesktopMessage) {
  const assistantBrowserAction = getAssistantBrowserOpenAction(item)
  return renderMarkdown(stripAssistantBrowserOpenAction(item.content, assistantBrowserAction))
}

function openAssistantBrowserAction(action: AssistantBrowserOpenAction) {
  dispatchDesktopCommandEvent(DESKTOP_WORKSPACE_BROWSER_OPEN_REQUEST, {
    workspaceId: props.workspace.workspaceId,
    url: action.url,
    title: action.title,
    reason: action.reason,
    source: 'assistant',
  })
}

async function copyAssistantBrowserActionUrl(action: AssistantBrowserOpenAction) {
  if (!window.navigator?.clipboard?.writeText) {
    message.error('当前环境不支持复制链接')
    return
  }
  try {
    await window.navigator.clipboard.writeText(action.url)
    message.success('已复制链接')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '复制链接失败')
  }
}

function canToggleRemoteTrace(message: DesktopMessage) {
  return isRemoteTraceMessage(message)
}

function isCollapsedRemoteTrace(message: DesktopMessage) {
  return canToggleRemoteTrace(message) && isRemoteTraceCollapsedState({
    messageId: message.messageId,
    settledIds: settledRemoteTraceIds.value,
    expandedIds: expandedRemoteTraceIds.value,
    collapsedIds: collapsedRemoteTraceIds.value,
  })
}

function toggleRemoteTrace(messageId: string) {
  const nextState = toggleRemoteTraceCollapseState({
    messageId,
    settledIds: settledRemoteTraceIds.value,
    expandedIds: expandedRemoteTraceIds.value,
    collapsedIds: collapsedRemoteTraceIds.value,
  })
  expandedRemoteTraceIds.value = nextState.expandedIds
  collapsedRemoteTraceIds.value = nextState.collapsedIds
}

function scrollToBottom(force = false) {
  nextTick(() => {
    const viewport = messageViewportRef.value
    const shouldScroll =
      force
      || shouldAutoScrollMessageViewport.value
      || isRemoteChatViewportNearBottom({
        scrollTop: viewport?.scrollTop ?? 0,
        clientHeight: viewport?.clientHeight ?? 0,
        scrollHeight: viewport?.scrollHeight ?? 0,
        thresholdPx: AUTO_SCROLL_BOTTOM_THRESHOLD_PX,
      })
    if (!shouldScroll) {
      return
    }
    shouldAutoScrollMessageViewport.value = true
    messageEndRef.value?.scrollIntoView({ block: 'end', behavior: force ? 'auto' : 'smooth' })
    if (viewport) {
      viewport.scrollTo({
        top: viewport.scrollHeight,
        behavior: force ? 'auto' : 'smooth',
      })
    }
  })
}

function getComposerTextarea() {
  return composerFieldRef.value?.querySelector('textarea') || null
}

function focusComposer() {
  nextTick(() => {
    const textarea = getComposerTextarea()
    textarea?.focus()
    if (textarea) {
      const offset = textarea.value.length
      textarea.setSelectionRange(offset, offset)
    }
  })
}

async function handleMessageViewportClick(event: MouseEvent) {
  const target = event.target as HTMLElement | null
  const copyButton = target?.closest<HTMLButtonElement>('[data-copy-code="true"]')
  if (copyButton) {
    event.preventDefault()
    event.stopPropagation()
    const code = copyButton.parentElement?.querySelector('code')?.textContent || ''
    if (!code) return
    if (!window.navigator?.clipboard?.writeText) {
      message.error('当前环境不支持复制代码')
      return
    }
    try {
      await window.navigator.clipboard.writeText(code)
      const originalLabel = copyButton.dataset.originalLabel || copyButton.textContent || '复制'
      copyButton.dataset.originalLabel = originalLabel
      copyButton.textContent = '已复制'
      window.setTimeout(() => {
        copyButton.textContent = copyButton.dataset.originalLabel || originalLabel
      }, 1500)
    } catch (error) {
      message.error(error instanceof Error ? error.message : '复制代码失败')
    }
    return
  }

  const anchor = target?.closest<HTMLAnchorElement>('a[href]')
  if (!anchor) return

  event.preventDefault()
  event.stopPropagation()
  const targetUrl = normalizeSafeExternalUrl(anchor.getAttribute('href'), window.location.href)
  if (!targetUrl) {
    message.warning('只允许打开 http / https 外部链接')
    return
  }

  try {
    workspaceContext.updatePreviewState({
      filePreviewMode: 'browser',
      lastBrowserUrl: targetUrl,
      lastBrowserTitle: null,
    })
    if (!(route.name === 'DesktopWorkspace' && String(route.query.mode || '').trim() === 'split')) {
      await router.push({
        path: `/desktop/workspaces/${props.workspace.workspaceId}`,
        query: { mode: 'split' },
      })
    }
  } catch (error) {
    message.error(error instanceof Error ? error.message : '打开内嵌浏览器失败')
  }
}

async function handleCopyMessage(item: DesktopMessage) {
  if (!window.navigator?.clipboard?.writeText) {
    message.error('当前环境不支持复制消息')
    return
  }
  try {
    await window.navigator.clipboard.writeText(formatRemoteChatMessageForCopy(item))
    message.success('已复制消息')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '复制消息失败')
  }
}

function handleQuoteMessage(item: DesktopMessage) {
  const quoteText = formatRemoteChatMessageForQuote(item)
  composer.value = composer.value.trim()
    ? `${composer.value.trimEnd()}\n\n${quoteText}`
    : quoteText
  closeSlashSuggestions()
  closeHashSuggestions()
  closeMentionSuggestions()
  nextTick(() => {
    const textarea = getComposerTextarea()
    if (!textarea) return
    textarea.focus()
    const cursor = textarea.value.length
    textarea.setSelectionRange(cursor, cursor)
    scheduleComposerSuggestionRefresh(cursor)
  })
  message.success('已插入引用')
}

function insertWorkspaceQuote(request: DesktopWorkspaceFileQuoteRequest) {
  const normalizedText = String(request.selectionText || '').trimEnd()
  const normalizedRequest: DesktopWorkspaceFileQuoteRequest = {
    ...request,
    selectionText: normalizedText,
  }
  const key = [
    normalizedRequest.filePath,
    normalizedRequest.lineStart ?? '',
    normalizedRequest.columnStart ?? '',
    normalizedRequest.lineEnd ?? '',
    normalizedRequest.columnEnd ?? '',
    normalizedText,
  ].join('::')
  if (pendingWorkspaceQuotes.value.some((item) => item.key === key)) {
    focusComposer()
    message.info('该文件引用已在输入框中')
    return
  }
  const preview = formatWorkspaceFileQuotePreview(normalizedRequest)
  pendingWorkspaceQuotes.value = [
    ...pendingWorkspaceQuotes.value,
    {
      key,
      request: normalizedRequest,
      title: preview.title,
      detail: preview.detail,
    },
  ]
  closeSlashSuggestions()
  closeHashSuggestions()
  closeMentionSuggestions()
  nextTick(() => {
    const textarea = getComposerTextarea()
    if (!textarea) return
    textarea.focus()
    const cursor = textarea.value.length
    textarea.setSelectionRange(cursor, cursor)
    scheduleComposerSuggestionRefresh(cursor)
  })
  message.success('已添加文件引用')
}

function removeWorkspaceQuote(targetKey: string) {
  pendingWorkspaceQuotes.value = pendingWorkspaceQuotes.value.filter((item) => item.key !== targetKey)
}

function insertBrowserQuote(
  request: DesktopWorkspaceBrowserQuoteRequest,
  options?: { silent?: boolean },
) {
  const normalizedRequest: DesktopWorkspaceBrowserQuoteRequest = {
    ...request,
    pageUrl: String(request.pageUrl || '').trim(),
    pageTitle: String(request.pageTitle || '').trim(),
    selectionText: String(request.selectionText || '').trimEnd(),
    linkUrl: request.linkUrl ? String(request.linkUrl).trim() : null,
    linkText: request.linkText ? String(request.linkText).trim() : null,
    contextText: request.contextText ? String(request.contextText).trim() : null,
    summaryText: request.summaryText ? String(request.summaryText).trim() : null,
    structureMarkdownPath: request.structureMarkdownPath ? String(request.structureMarkdownPath).trim() : null,
    structureJsonPath: request.structureJsonPath ? String(request.structureJsonPath).trim() : null,
  }
  const key = [
    normalizedRequest.kind,
    normalizedRequest.pageUrl,
    normalizedRequest.selectionText ?? '',
    normalizedRequest.linkUrl ?? '',
    normalizedRequest.summaryText ?? '',
    normalizedRequest.structureMarkdownPath ?? '',
    normalizedRequest.structureJsonPath ?? '',
  ].join('::')
  if (pendingBrowserQuotes.value.some((item) => item.key === key)) {
    focusComposer()
    if (!options?.silent) {
      message.info('该页面引用已在输入框中')
    }
    return false
  }
  const preview = formatWorkspaceBrowserQuotePreview(normalizedRequest)
  pendingBrowserQuotes.value = [
    ...pendingBrowserQuotes.value,
    {
      key,
      request: normalizedRequest,
      title: preview.title,
      detail: preview.detail,
    },
  ]
  closeSlashSuggestions()
  closeHashSuggestions()
  closeMentionSuggestions()
  nextTick(() => {
    const textarea = getComposerTextarea()
    if (!textarea) return
    textarea.focus()
    const cursor = textarea.value.length
    textarea.setSelectionRange(cursor, cursor)
    scheduleComposerSuggestionRefresh(cursor)
  })
  if (!options?.silent) {
    message.success('已添加页面引用')
  }
  return true
}

function removeBrowserQuote(targetKey: string) {
  pendingBrowserQuotes.value = pendingBrowserQuotes.value.filter((item) => item.key !== targetKey)
}

function buildBrowserQuoteAttachments() {
  const attachments: ComposerAttachment[] = []
  for (const item of pendingBrowserQuotes.value) {
    const snapshotPaths = [
      item.request.structureJsonPath,
    ]
    for (const rawPath of snapshotPaths) {
      const path = String(rawPath || '').trim()
      if (!path) continue
      const ext = getPathExtension(path)
      attachments.push({
        type: 'file',
        name: getPathBasename(path),
        path,
        size: 0,
        mimeType: ext === '.json'
          ? 'application/json'
          : 'text/plain',
      })
    }
  }
  return attachments
}

function continueFromBrowserRequest(request: DesktopWorkspaceBrowserQuoteRequest) {
  insertBrowserQuote(request, { silent: true })
  if (!composer.value.trim()) {
    composer.value = buildWorkspaceBrowserContinuationPrompt(request)
  }
  closeSlashSuggestions()
  closeHashSuggestions()
  closeMentionSuggestions()
  nextTick(() => {
    const textarea = getComposerTextarea()
    if (!textarea) return
    textarea.focus()
    const cursor = textarea.value.length
    textarea.setSelectionRange(cursor, cursor)
    scheduleComposerSuggestionRefresh(cursor)
  })
  message.success('已把当前页面带入对话')
}

function buildComposerPayload(base: string) {
  const fileQuoteText = pendingWorkspaceQuotes.value
    .map((item) => formatWorkspaceFileQuote(item.request))
    .filter(Boolean)
    .join('\n\n')
  const browserQuoteText = pendingBrowserQuotes.value
    .map((item) => formatWorkspaceBrowserQuote(item.request))
    .filter(Boolean)
    .join('\n\n')
  return [base, fileQuoteText, browserQuoteText].filter(Boolean).join('\n\n').trim()
}

function clearShareSelection() {
  shareMode.value = false
  selectedMessageIds.value = []
}

function toggleShareMode() {
  if (shareMode.value) {
    clearShareSelection()
    return
  }
  shareMode.value = true
  selectedMessageIds.value = []
}

function isMessageSelected(messageId: string) {
  return selectedMessageIds.value.includes(messageId)
}

function toggleMessageSelection(messageId: string) {
  if (!shareMode.value) return
  if (selectedMessageIds.value.includes(messageId)) {
    selectedMessageIds.value = selectedMessageIds.value.filter((item) => item !== messageId)
    return
  }
  selectedMessageIds.value = [...selectedMessageIds.value, messageId]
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

function closeSlashSuggestions() {
  slashOpen.value = false
  slashScope.value = 'root'
  slashSearch.value = ''
  slashReplaceStart.value = -1
  slashReplaceEnd.value = -1
  slashHighlightedIndex.value = 0
  slashSuggestions.value = []
}

function closeMentionSuggestions() {
  mentionLoadToken += 1
  mentionOpen.value = false
  mentionLoading.value = false
  mentionError.value = ''
  mentionDirectory.value = ''
  mentionSearch.value = ''
  mentionReplaceStart.value = -1
  mentionReplaceEnd.value = -1
  mentionSuggestions.value = []
  mentionHighlightedIndex.value = 0
}

function closeHashSuggestions() {
  hashLoadToken += 1
  hashOpen.value = false
  hashLoading.value = false
  hashError.value = ''
  hashDirectory.value = ''
  hashSearch.value = ''
  hashReplaceStart.value = -1
  hashReplaceEnd.value = -1
  hashBraceWrapped.value = false
  hashSuggestions.value = []
  hashHighlightedIndex.value = 0
}

function parseComposerSlashContext(text: string, caret: number): ComposerSlashContext | null {
  const leadingWhitespaceLength = text.match(/^\s*/)?.[0].length || 0
  const trimmedStart = text.slice(leadingWhitespaceLength)

  if (!trimmedStart.startsWith('/')) return null
  if (trimmedStart.includes('\n')) return null
  if (caret < leadingWhitespaceLength + 1) return null

  const commandText = text.slice(leadingWhitespaceLength, caret)
  if (!commandText.startsWith('/')) return null

  const content = commandText.slice(1)
  const spaceIndex = content.indexOf(' ')

  if (spaceIndex < 0) {
    return {
      replaceStart: leadingWhitespaceLength,
      replaceEnd: text.length,
      scope: 'root',
      search: content.trim(),
    }
  }

  const commandName = content.slice(0, spaceIndex).trim().toLowerCase()
  const remainder = content.slice(spaceIndex + 1)

  if (commandName === 'model') {
    return {
      replaceStart: leadingWhitespaceLength,
      replaceEnd: text.length,
      scope: 'model',
      search: remainder.trim(),
    }
  }

  return null
}

function resolveSlashModelSelection(text: string) {
  return resolveRemoteModelSlashSelection(text, remoteInstanceModels.value)
}

function parseComposerMentionContext(text: string, caret: number): ComposerMentionContext | null {
  if (caret < 0 || caret > text.length) return null
  const prefix = text.slice(0, caret)
  const atIndex = prefix.lastIndexOf('@')
  if (atIndex < 0) return null

  const beforeChar = atIndex > 0 ? text[atIndex - 1] || '' : ''
  if (beforeChar && !/[\s([{<"'`，。！？、：；（）【】]/.test(beforeChar)) {
    return null
  }

  const query = text.slice(atIndex + 1, caret)
  if (/[\s]/.test(query)) return null

  let replaceEnd = caret
  while (replaceEnd < text.length && !/\s/.test(text[replaceEnd] || '')) {
    replaceEnd += 1
  }

  const normalizedQuery = query.replace(/^\/+/, '')
  const slashIndex = normalizedQuery.lastIndexOf('/')
  const directory =
    slashIndex >= 0 ? normalizedQuery.slice(0, slashIndex).replace(/\/+$/g, '') : ''
  const search = slashIndex >= 0 ? normalizedQuery.slice(slashIndex + 1) : normalizedQuery

  return {
    replaceStart: atIndex,
    replaceEnd,
    directory,
    search,
  }
}

function parseComposerHashContext(text: string, caret: number): ComposerHashContext | null {
  if (caret < 0 || caret > text.length) return null
  const prefix = text.slice(0, caret)
  const hashIndex = prefix.lastIndexOf('#')
  if (hashIndex < 0) return null

  const beforeChar = hashIndex > 0 ? text[hashIndex - 1] || '' : ''
  if (beforeChar && !/[\s([{<"'`，。！？、：；（）【】]/.test(beforeChar)) {
    return null
  }

  const nextChar = text[hashIndex + 1] || ''
  const braceWrapped = nextChar === '{'
  const queryStart = braceWrapped ? hashIndex + 2 : hashIndex + 1
  if (caret < queryStart) return null

  let replaceEnd = caret
  if (braceWrapped) {
    const closingIndex = text.indexOf('}', queryStart)
    replaceEnd = closingIndex >= 0 ? closingIndex + 1 : caret
  } else {
    while (replaceEnd < text.length && !/\s/.test(text[replaceEnd] || '')) {
      replaceEnd += 1
    }
  }

  const rawQuery = text.slice(queryStart, caret)
  if (/[\s}]/.test(rawQuery)) return null

  const normalizedQuery = rawQuery.replace(/^\/+/, '')
  const slashIndex = normalizedQuery.lastIndexOf('/')
  const directory =
    slashIndex >= 0 ? normalizedQuery.slice(0, slashIndex).replace(/\/+$/g, '') : ''
  const search = slashIndex >= 0 ? normalizedQuery.slice(slashIndex + 1) : normalizedQuery

  return {
    replaceStart: hashIndex,
    replaceEnd,
    directory,
    search,
    braceWrapped,
  }
}

function rankMentionEntry(entry: DesktopFileEntry, search: string) {
  const normalizedSearch = search.trim().toLowerCase()
  if (!normalizedSearch) {
    return entry.isDir ? 0 : 10
  }

  const name = entry.name.toLowerCase()
  const displayPath = getDisplayRemoteSuggestionPath(entry.relativePath).toLowerCase()
  const actualPath = entry.relativePath.toLowerCase()
  const matchRank = name.startsWith(normalizedSearch)
    ? 0
    : name.includes(normalizedSearch)
      ? 1
      : displayPath.includes(normalizedSearch)
        ? 2
        : actualPath.includes(normalizedSearch)
          ? 3
          : 99

  return (entry.isDir ? 0 : 10) + matchRank
}

function extractMentionedRemotePaths(text: string) {
  const matches = text.matchAll(/(^|[\s([{<"'`，。！？、：；（）【】])@([^\s]+)/g)
  const unique = new Set<string>()
  for (const match of matches) {
    const rawPath = String(match[2] || '')
      .replace(/^\/+/, '')
      .replace(/[，。！？、；：,.;!?]+$/g, '')
      .trim()
    if (!rawPath || rawPath.endsWith('/')) continue
    unique.add(rawPath)
  }
  return [...unique]
}

function toMentionSuggestions(entries: DesktopFileEntry[], search: string) {
  const normalizedSearch = search.trim().toLowerCase()
  return entries
    .filter((entry) => {
      if (!normalizedSearch) return true
      const displayPath = getDisplayRemoteSuggestionPath(entry.relativePath)
      return (
        entry.name.toLowerCase().includes(normalizedSearch) ||
        displayPath.toLowerCase().includes(normalizedSearch) ||
        entry.relativePath.toLowerCase().includes(normalizedSearch)
      )
    })
    .sort((left, right) => {
      const rankDiff = rankMentionEntry(left, normalizedSearch) - rankMentionEntry(right, normalizedSearch)
      if (rankDiff !== 0) return rankDiff
      return left.name.localeCompare(right.name, 'zh-Hans-CN')
    })
    .slice(0, 12)
    .map((entry) => buildMentionSuggestionOption(entry))
}

function toHashSuggestions(entries: DesktopFileEntry[], search: string, braceWrapped: boolean) {
  return toMentionSuggestions(entries, search).map((entry) => ({
    ...entry,
    braceWrapped,
  }))
}

function toSlashSuggestions(scope: SlashCommandScope, search: string) {
  const normalizedSearch = search.trim().toLowerCase()
  return slashCommandCatalog.value
    .filter((item) => item.scope === scope)
    .filter((item) => {
      if (!normalizedSearch) return true
      return (
        item.label.toLowerCase().includes(normalizedSearch) ||
        item.command.toLowerCase().includes(normalizedSearch) ||
        item.description.toLowerCase().includes(normalizedSearch)
      )
    })
    .sort((left, right) => {
      if (scope === 'model' && left.badge === '默认' && right.badge !== '默认') return -1
      if (scope === 'model' && left.badge !== '默认' && right.badge === '默认') return 1
      return left.label.localeCompare(right.label, 'zh-Hans-CN')
    })
}

async function ensureMentionDirectoryEntries(directory = '') {
  await ensureHiddenMentionRootKey()
  const actualDirectory = getActualRemoteSuggestionPath(directory, { allowRoot: true })
  return ensureMentionDirectoryEntriesRaw(actualDirectory)
}

function scrollSlashOptionIntoView(index: number) {
  nextTick(() => {
    const target = slashListRef.value?.querySelector<HTMLElement>(
      `[data-slash-option-index="${index}"]`,
    )
    target?.scrollIntoView({ block: 'nearest' })
  })
}

function refreshSlashSuggestions(selectionStart?: number | null) {
  const textarea = getComposerTextarea()
  const caret = selectionStart ?? textarea?.selectionStart ?? composer.value.length
  const context = parseComposerSlashContext(composer.value, caret)
  if (!context) {
    closeSlashSuggestions()
    return false
  }

  slashOpen.value = true
  slashScope.value = context.scope
  slashSearch.value = context.search
  slashReplaceStart.value = context.replaceStart
  slashReplaceEnd.value = context.replaceEnd
  slashSuggestions.value = toSlashSuggestions(context.scope, context.search)
  slashHighlightedIndex.value = 0
  closeMentionSuggestions()
  return true
}

function scrollMentionOptionIntoView(index: number) {
  nextTick(() => {
    const target = mentionListRef.value?.querySelector<HTMLElement>(
      `[data-mention-option-index="${index}"]`,
    )
    target?.scrollIntoView({ block: 'nearest' })
  })
}

function scrollHashOptionIntoView(index: number) {
  nextTick(() => {
    const target = hashListRef.value?.querySelector<HTMLElement>(
      `[data-hash-option-index="${index}"]`,
    )
    target?.scrollIntoView({ block: 'nearest' })
  })
}

async function refreshHashSuggestions(selectionStart?: number | null) {
  if (!props.workspace.remoteInstanceId || !cloudSession.value?.loggedIn) {
    closeHashSuggestions()
    return
  }

  const textarea = getComposerTextarea()
  const caret = selectionStart ?? textarea?.selectionStart ?? composer.value.length
  const context = parseComposerHashContext(composer.value, caret)
  if (!context) {
    closeHashSuggestions()
    return
  }

  hashOpen.value = true
  hashLoading.value = true
  hashError.value = ''
  hashDirectory.value = context.directory
  hashSearch.value = context.search
  hashReplaceStart.value = context.replaceStart
  hashReplaceEnd.value = context.replaceEnd
  hashBraceWrapped.value = context.braceWrapped
  hashHighlightedIndex.value = 0

  const currentToken = ++hashLoadToken
  try {
    const entries = await ensureMentionDirectoryEntries(context.directory)
    if (currentToken !== hashLoadToken) return
    hashSuggestions.value = toHashSuggestions(entries, context.search, context.braceWrapped)
    closeMentionSuggestions()
  } catch (error) {
    completeRemoteReplyPerf('reply.error', {
      source: 'send',
      error: error instanceof Error ? error.message : 'send_failed',
    })
    if (currentToken !== hashLoadToken) return
    hashSuggestions.value = []
    hashError.value = error instanceof Error ? error.message : '加载可编辑文件建议失败'
  } finally {
    if (currentToken === hashLoadToken) {
      hashLoading.value = false
    }
  }
}

async function refreshMentionSuggestions(selectionStart?: number | null) {
  if (!props.workspace.remoteInstanceId || !cloudSession.value?.loggedIn) {
    closeMentionSuggestions()
    return
  }

  const textarea = getComposerTextarea()
  const caret = selectionStart ?? textarea?.selectionStart ?? composer.value.length
  const context = parseComposerMentionContext(composer.value, caret)
  if (!context) {
    closeMentionSuggestions()
    return
  }

  mentionOpen.value = true
  mentionLoading.value = true
  mentionError.value = ''
  mentionDirectory.value = context.directory
  mentionSearch.value = context.search
  mentionReplaceStart.value = context.replaceStart
  mentionReplaceEnd.value = context.replaceEnd
  mentionHighlightedIndex.value = 0

  const currentToken = ++mentionLoadToken
  try {
    const entries = await ensureMentionDirectoryEntries(context.directory)
    if (currentToken !== mentionLoadToken) return
    mentionSuggestions.value = toMentionSuggestions(entries, context.search)
  } catch (error) {
    if (currentToken !== mentionLoadToken) return
    mentionSuggestions.value = []
    mentionError.value = error instanceof Error ? error.message : '加载工作区文件建议失败'
  } finally {
    if (currentToken === mentionLoadToken) {
      mentionLoading.value = false
    }
  }
}

function scheduleMentionRefresh(selectionStart?: number | null) {
  window.requestAnimationFrame(() => {
    refreshMentionSuggestions(selectionStart).catch(() => {})
  })
}

function scheduleHashRefresh(selectionStart?: number | null) {
  window.requestAnimationFrame(() => {
    refreshHashSuggestions(selectionStart).catch(() => {})
  })
}

function scheduleComposerSuggestionRefresh(selectionStart?: number | null) {
  window.requestAnimationFrame(() => {
    if (suppressNextComposerSuggestionRefresh) {
      suppressNextComposerSuggestionRefresh = false
      closeSlashSuggestions()
      return
    }
    if (refreshSlashSuggestions(selectionStart)) return
    refreshHashSuggestions(selectionStart)
      .then(() => {
        if (hashOpen.value) return
        refreshMentionSuggestions(selectionStart).catch(() => {})
      })
      .catch(() => {
        refreshMentionSuggestions(selectionStart).catch(() => {})
      })
  })
}

function updateComposerSelection(position: number) {
  nextTick(() => {
    const textarea = getComposerTextarea()
    if (!textarea) return
    textarea.focus()
    textarea.setSelectionRange(position, position)
  })
}

function applyMentionSuggestion(
  suggestion: MentionSuggestionOption,
  options?: { browseChildren?: boolean },
) {
  const browseChildren = Boolean(options?.browseChildren && suggestion.isDir)
  const token = suggestion.isDir ? `@${suggestion.path}/` : `@${suggestion.path}`
  const before = composer.value.slice(0, mentionReplaceStart.value)
  const after = composer.value.slice(mentionReplaceEnd.value)
  const spacer =
    browseChildren || after.startsWith(' ') || after.startsWith('\n') || after.startsWith('\t')
      ? ''
      : ' '
  composer.value = `${before}${token}${spacer}${after}`
  const nextCursor = `${before}${token}${spacer}`.length
  updateComposerSelection(nextCursor)

  if (browseChildren) {
    scheduleMentionRefresh(nextCursor)
    return
  }

  closeMentionSuggestions()
}

function applyHashSuggestion(
  suggestion: HashSuggestionOption,
  options?: { browseChildren?: boolean },
) {
  const browseChildren = Boolean(options?.browseChildren && suggestion.isDir)
  const token = suggestion.braceWrapped
    ? `#{${suggestion.path}${suggestion.isDir ? '/' : ''}}`
    : `#${suggestion.path}${suggestion.isDir ? '/' : ''}`
  const before = composer.value.slice(0, hashReplaceStart.value)
  const after = browseChildren ? '' : composer.value.slice(hashReplaceEnd.value)
  composer.value = `${before}${token}${after}`
  const nextCursor = `${before}${token}`.length
  updateComposerSelection(nextCursor)

  if (browseChildren) {
    scheduleHashRefresh(nextCursor)
    return
  }

  if (!suggestion.isDir) {
    composer.value = `${composer.value.slice(0, hashReplaceStart.value)}${composer.value.slice(nextCursor)}`
    closeHashSuggestions()
    emit('open-file', suggestion.actualPath)
    return
  }

  closeHashSuggestions()
}

function applySlashSuggestion(
  suggestion: SlashSuggestionOption,
  options?: { browseChildren?: boolean },
) {
  const browseChildren = Boolean(options?.browseChildren && suggestion.hasChildren)
  const before = composer.value.slice(0, slashReplaceStart.value)
  const after = browseChildren ? '' : composer.value.slice(slashReplaceEnd.value)
  const nextComposerValue = `${before}${suggestion.insertText}${after}`
  composer.value = nextComposerValue
  const nextCursor = `${before}${suggestion.insertText}`.length
  updateComposerSelection(nextCursor)

  if (browseChildren) {
    window.requestAnimationFrame(() => {
      refreshSlashSuggestions(nextCursor)
    })
    return { browseChildren, nextComposerValue }
  }

  closeSlashSuggestions()
  return { browseChildren, nextComposerValue }
}

async function submitSlashSuggestion(suggestion: SlashSuggestionOption) {
  suppressNextComposerSuggestionRefresh = true
  const result = applySlashSuggestion(suggestion)
  if (!result || result.browseChildren) return
  await sendMessage({
    retryContent: result.nextComposerValue,
    retryAttachments: [],
  })
}

function handleSlashSuggestionClick(suggestion: SlashSuggestionOption) {
  if (suggestion.hasChildren) {
    applySlashSuggestion(suggestion, { browseChildren: true })
    return
  }
  void submitSlashSuggestion(suggestion)
}

function moveMentionHighlight(offset: number) {
  if (!mentionSuggestions.value.length) return
  const nextIndex =
    (mentionHighlightedIndex.value + offset + mentionSuggestions.value.length) %
    mentionSuggestions.value.length
  mentionHighlightedIndex.value = nextIndex
  scrollMentionOptionIntoView(nextIndex)
}

function moveHashHighlight(offset: number) {
  if (!hashSuggestions.value.length) return
  const nextIndex =
    (hashHighlightedIndex.value + offset + hashSuggestions.value.length) %
    hashSuggestions.value.length
  hashHighlightedIndex.value = nextIndex
  scrollHashOptionIntoView(nextIndex)
}

function moveSlashHighlight(offset: number) {
  if (!slashSuggestions.value.length) return
  const nextIndex =
    (slashHighlightedIndex.value + offset + slashSuggestions.value.length) %
    slashSuggestions.value.length
  slashHighlightedIndex.value = nextIndex
  scrollSlashOptionIntoView(nextIndex)
}

function handleComposerKeydown(event: KeyboardEvent) {
  if (event.isComposing) {
    return
  }
  if (slashOpen.value) {
    if (event.key === 'ArrowDown' && slashSuggestions.value.length) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      moveSlashHighlight(1)
      return
    }
    if (event.key === 'ArrowUp' && slashSuggestions.value.length) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      moveSlashHighlight(-1)
      return
    }
    if (event.key === 'ArrowRight' && highlightedSlash.value?.hasChildren) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      applySlashSuggestion(highlightedSlash.value, { browseChildren: true })
      return
    }
    if (event.key === 'Tab' && highlightedSlash.value) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      applySlashSuggestion(highlightedSlash.value, {
        browseChildren: highlightedSlash.value.hasChildren,
      })
      return
    }
    if (event.key === 'Enter' && !event.shiftKey && highlightedSlash.value) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      if (highlightedSlash.value.hasChildren) {
        applySlashSuggestion(highlightedSlash.value, { browseChildren: true })
        return
      }
      void submitSlashSuggestion(highlightedSlash.value)
      return
    }
    if (event.key === 'Escape') {
      skipNextMentionCursorSync = true
      event.preventDefault()
      closeSlashSuggestions()
      return
    }
  }

  if (hashOpen.value) {
    if (event.key === 'ArrowDown' && hashSuggestions.value.length) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      moveHashHighlight(1)
      return
    }
    if (event.key === 'ArrowUp' && hashSuggestions.value.length) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      moveHashHighlight(-1)
      return
    }
    if (event.key === 'ArrowRight' && highlightedHash.value?.isDir) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      applyHashSuggestion(highlightedHash.value, { browseChildren: true })
      return
    }
    if ((event.key === 'Tab' || (event.key === 'Enter' && !event.shiftKey)) && highlightedHash.value) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      applyHashSuggestion(highlightedHash.value)
      return
    }
    if (event.key === 'Escape') {
      skipNextMentionCursorSync = true
      event.preventDefault()
      closeHashSuggestions()
      return
    }
  }

  if (mentionOpen.value) {
    if (event.key === 'ArrowDown' && mentionSuggestions.value.length) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      moveMentionHighlight(1)
      return
    }
    if (event.key === 'ArrowUp' && mentionSuggestions.value.length) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      moveMentionHighlight(-1)
      return
    }
    if (event.key === 'ArrowRight' && highlightedMention.value?.isDir) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      applyMentionSuggestion(highlightedMention.value, { browseChildren: true })
      return
    }
    if ((event.key === 'Tab' || (event.key === 'Enter' && !event.shiftKey)) && highlightedMention.value) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      applyMentionSuggestion(highlightedMention.value)
      return
    }
    if (event.key === 'Escape') {
      skipNextMentionCursorSync = true
      event.preventDefault()
      closeMentionSuggestions()
      return
    }
  }

  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    void sendMessage()
  }
}

function handleComposerCursorChange(event?: Event) {
  if (skipNextMentionCursorSync) {
    skipNextMentionCursorSync = false
    return
  }
  const target = event?.target as HTMLTextAreaElement | null
  scheduleComposerSuggestionRefresh(target?.selectionStart ?? null)
}

function invalidateMentionDirectoryCache() {
  mentionDirectoryCache.clear()
  hiddenMentionRootKey.value = undefined
  if (hashOpen.value) {
    scheduleHashRefresh()
  }
  if (mentionOpen.value) {
    scheduleMentionRefresh()
  }
}

function isFileDrag(event: DragEvent) {
  const types = Array.from(event.dataTransfer?.types || [])
  return types.includes('Files')
}

function getPathBasename(targetPath: string) {
  const normalized = String(targetPath || '').replace(/\\/g, '/')
  const segments = normalized.split('/').filter(Boolean)
  return segments[segments.length - 1] || normalized
}

function getPathExtension(targetPath: string) {
  const basename = getPathBasename(targetPath)
  const dotIndex = basename.lastIndexOf('.')
  return dotIndex >= 0 ? basename.slice(dotIndex).toLowerCase() : ''
}

function inferAttachmentTypeFromPath(targetPath: string): ComposerAttachment['type'] {
  return IMAGE_ATTACHMENT_EXTENSIONS.has(getPathExtension(targetPath)) ? 'image' : 'file'
}

function inferAttachmentMimeTypeFromPath(targetPath: string) {
  return IMAGE_ATTACHMENT_MIME_TYPES[getPathExtension(targetPath)] || null
}

function buildRemoteEntryAttachment(entry: DesktopFileEntry | null | undefined) {
  if (!entry || entry.isDir || !entry.relativePath) return null
  const type = entry.previewKind === 'image' ? 'image' : inferAttachmentTypeFromPath(entry.name)
  return {
    type,
    name: entry.name,
    path: entry.relativePath,
    size: Number.isFinite(entry.size) ? entry.size : 0,
    mimeType: type === 'image' ? inferAttachmentMimeTypeFromPath(entry.name) : null,
  } satisfies ComposerAttachment
}

function inferAttachmentPreviewKind(attachment: Pick<ComposerAttachment, 'type' | 'path' | 'mimeType'>) {
  const extension = getPathExtension(attachment.path)
  const mimeType = String(attachment.mimeType || '').toLowerCase()
  if (
    attachment.type === 'image' ||
    IMAGE_ATTACHMENT_EXTENSIONS.has(extension) ||
    mimeType.startsWith('image/')
  ) {
    return 'image' satisfies AttachmentPreviewKind
  }
  if (PDF_ATTACHMENT_EXTENSIONS.has(extension) || mimeType.includes('pdf')) {
    return 'pdf' satisfies AttachmentPreviewKind
  }
  return null
}

function getAttachmentActionLabel(attachment: Pick<ComposerAttachment, 'type' | 'path' | 'mimeType'>) {
  const kind = inferAttachmentPreviewKind(attachment)
  if (kind === 'image') return '点击预览图片'
  if (kind === 'pdf') return '点击打开 PDF 阅读器'
  return '点击下载附件'
}

/* function summarizeImageFileNames(names: string[]) {
  if (!names.length) return ''
  if (names.length <= 2) {
    return names.join('、')
  }
  return `${names.slice(0, 2).join('、')} 等 ${names.length} 个图片文件`
}

*/

function summarizeImageFileNames(names: string[]) {
  if (!names.length) return ''
  if (names.length <= 2) {
    return names.join(', ')
  }
  return `${names.slice(0, 2).join(', ')} and ${names.length - 2} more image files`
}

function filterUploadableLocalPaths(localPaths: string[]) {
  const uploadablePaths: string[] = []
  const skippedImageNames: string[] = []

  for (const localPath of localPaths) {
    if (inferAttachmentTypeFromPath(localPath) === 'image' && !currentModelSupportsImageInput.value) {
      skippedImageNames.push(getPathBasename(localPath))
      continue
    }
    uploadablePaths.push(localPath)
  }

  return { uploadablePaths, skippedImageNames }
}

function buildComposerAttachment(localPath: string, remotePath: string): ComposerAttachment {
  return {
    type: inferAttachmentTypeFromPath(localPath),
    name: getPathBasename(remotePath),
    path: remotePath,
    size: 0,
    mimeType: inferAttachmentMimeTypeFromPath(localPath),
  }
}

function notifySkippedImageUploads(skippedImageNames: string[]) {
  if (!skippedImageNames.length) return
  const modelLabel = currentModelBinding.value?.displayName || '当前模型'
  message.warning(`${modelLabel} 不支持图片输入，已跳过 ${summarizeImageFileNames(skippedImageNames)}`)
}

function findUnsupportedAttachments(attachments: ComposerAttachment[]) {
  if (currentModelSupportsImageInput.value) {
    return []
  }
  return attachments.filter((attachment) => attachment.type === 'image')
}

async function extractDroppedLocalPaths(event: DragEvent) {
  return extractDroppedLocalPathsFromTransfer(event.dataTransfer || null)
}

async function materializeDroppedFiles(event: DragEvent) {
  const files = await extractDroppedFilesFromTransfer(event.dataTransfer || null)
  if (!files.length) return []

  const payload = await Promise.all(files.map(async (file: File) => ({
    name: String(file.name || ''),
    bytes: new Uint8Array(await file.arrayBuffer()),
  })))

  return desktopApi.app.materializeDroppedFiles(payload)
}

async function uploadLocalPaths(localPaths: string[]) {
  if (!props.workspace.remoteInstanceId || !localPaths.length) return
  const { uploadablePaths, skippedImageNames } = filterUploadableLocalPaths(localPaths)
  notifySkippedImageUploads(skippedImageNames)
  if (!uploadablePaths.length) return
  try {
    const targetDir = deriveRemoteUploadDir(
      props.currentEntry || null,
      props.workspace.remoteRootPath || '',
    )
    const result = await uploadBar.runUpload(() =>
      desktopApi.cloud.startUploadFiles(
        props.workspace.remoteInstanceId!,
        uploadablePaths,
        targetDir,
      ),
    )
    pendingAttachments.value = [
      ...pendingAttachments.value,
      ...result.uploaded.map((item, index) => buildComposerAttachment(uploadablePaths[index] || item, item)),
    ]
    invalidateMentionDirectoryCache()
    emit('files-changed')
    message.success(`已上传 ${result.uploaded.length} 个文件`)
  } catch (error) {
    if (isDesktopUploadAbortError(error)) return
    message.error(error instanceof Error ? error.message : '上传失败')
  }
}

function resetDropzone() {
  dropzoneDepth = 0
  dropzoneActive.value = false
}

function clipboardIncludesImageData(event: ClipboardEvent) {
  const items = Array.from(event.clipboardData?.items || [])
  return items.some((item) => item.kind === 'file' && item.type.toLowerCase().startsWith('image/'))
}

async function handleComposerPaste(event: ClipboardEvent) {
  if (!clipboardIncludesImageData(event)) return
  if (!cloudSession.value?.loggedIn) {
    event.preventDefault()
    message.warning('请先登录云端后再粘贴图片')
    return
  }
  if (!props.workspace.remoteInstanceId) {
    event.preventDefault()
    message.warning('当前工作区还没有绑定远程实例')
    return
  }
  if (uploading.value) {
    event.preventDefault()
    message.warning('文件上传中，请稍后再试')
    return
  }

  event.preventDefault()
  try {
    const localPath = await desktopApi.app.saveClipboardImage()
    if (!localPath) {
      message.warning('剪贴板里没有可上传的图片')
      return
    }
    await uploadLocalPaths([localPath])
  } catch (error) {
    message.error(error instanceof Error ? error.message : '粘贴图片失败')
  }
}

function handleComposerDragEnter(event: DragEvent) {
  if (!isFileDrag(event) || !cloudSession.value?.loggedIn || uploading.value) return
  event.preventDefault()
  dropzoneDepth += 1
  dropzoneActive.value = true
}

function handleComposerDragOver(event: DragEvent) {
  if (!isFileDrag(event) || !cloudSession.value?.loggedIn || uploading.value) return
  event.preventDefault()
  if (event.dataTransfer) {
    event.dataTransfer.dropEffect = 'copy'
  }
  dropzoneActive.value = true
}

function handleComposerDragLeave(event: DragEvent) {
  if (!isFileDrag(event)) return
  event.preventDefault()
  dropzoneDepth = Math.max(0, dropzoneDepth - 1)
  if (dropzoneDepth === 0) {
    dropzoneActive.value = false
  }
}

async function handleComposerDrop(event: DragEvent) {
  if (!isFileDrag(event) || !cloudSession.value?.loggedIn || uploading.value) return
  event.preventDefault()
  resetDropzone()
  let localPaths = await extractDroppedLocalPaths(event)
  if (!localPaths.length) {
    localPaths = await materializeDroppedFiles(event)
  }
  if (!localPaths.length) {
    message.warning('当前只支持拖入本地文件，文件夹请先展开后拖入具体文件')
    return
  }
  await uploadLocalPaths(localPaths)
}

async function resolveMentionAttachments(text: string) {
  const paths = extractMentionedRemotePaths(text)
  if (!paths.length || !props.workspace.remoteInstanceId) return []

  await ensureHiddenMentionRootKey()
  const attachments: ComposerAttachment[] = []

  for (const path of paths) {
    const actualPath = getActualRemoteSuggestionPath(path)
    if (!actualPath) continue
    const slashIndex = actualPath.lastIndexOf('/')
    const directory = slashIndex >= 0 ? actualPath.slice(0, slashIndex) : ''
    const targetName = slashIndex >= 0 ? actualPath.slice(slashIndex + 1) : actualPath
    if (!targetName) continue

    try {
      const entries = await ensureMentionDirectoryEntriesRaw(directory)
      const entry = entries.find((item) => item.relativePath === actualPath || item.name === targetName)
      const attachment = buildRemoteEntryAttachment(entry)
      if (!attachment) continue
      attachments.push(attachment)
    } catch {
      // Ignore unresolved mention paths so free text remains usable.
    }
  }

  return attachments
}

function shouldPreserveCurrentSessionOnRefresh(remoteSessionKeys: string[]) {
  if (!currentSessionKey.value || remoteSessionKeys.includes(currentSessionKey.value)) {
    return false
  }
  return (
    sending.value ||
    awaitingRemoteReply.value ||
    Boolean(liveRemoteReply.value) ||
    chatMessages.value.length > 0
  )
}

async function loadRemoteSessions() {
  remoteSessions.value = await desktopApi.cloud.listChatSessions(
    props.workspace.remoteInstanceId || '',
  )
  const nextSessionModelFullNames = buildSessionModelMap(remoteSessions.value)
  const nextPendingOverrides = { ...pendingSessionModelOverrides.value }
  for (const [sessionKey, overrideModel] of Object.entries(nextPendingOverrides)) {
    const remoteModel = resolveStoredRemoteModelFullName(nextSessionModelFullNames[sessionKey])
    if (remoteModel === overrideModel) {
      delete nextPendingOverrides[sessionKey]
      continue
    }
    nextSessionModelFullNames[sessionKey] = overrideModel
  }
  sessionModelFullNames.value = nextSessionModelFullNames
  pendingSessionModelOverrides.value = nextPendingOverrides
  syncCurrentModelForSession(currentSessionKey.value)
  localSessions.value = (await desktopApi.sessions.list(props.workspace.workspaceId)).filter(
    (item) => item.backendSessionKey,
  )

  const restoredKey = resolveRemoteSessionKey(props.initialSessionId || null, localSessions.value)
  const remoteSessionKeys = remoteSessions.value.map((item) => item.sessionKey)
  const nextSessionKey = draftingNewSession.value
    ? ''
    : resolveRemoteSessionKeyAfterRefresh({
        currentSessionKey: currentSessionKey.value,
        restoredSessionKey: restoredKey,
        remoteSessionKeys,
        preserveMissingCurrentSession: shouldPreserveCurrentSessionOnRefresh(remoteSessionKeys),
      })
  if (nextSessionKey !== currentSessionKey.value) {
    setCurrentSessionKeySilently(nextSessionKey)
  }
  syncSelectedSession()
  writeWorkspaceCacheSnapshot()
}

async function loadRemoteInstanceModels() {
  if (!props.workspace.remoteInstanceId) {
    modelPickerVisible.value = false
    remoteInstanceModels.value = []
    currentModelFullName.value = null
    remoteModelError.value = ''
    return
  }
  loadingModels.value = true
  remoteModelError.value = ''
  try {
    const runtimeCatalog = await desktopApi.cloud.listRemoteRuntimeModels(
      props.workspace.remoteInstanceId,
    )
    remoteInstanceModels.value = runtimeCatalog.models.filter((item) => item.fullName)
    const rememberedModel = getRememberedSessionModel(currentSessionKey.value)
    currentModelFullName.value = resolveStoredRemoteModelFullName(rememberedModel)
    writeWorkspaceCacheSnapshot()
  } catch (error) {
    modelPickerVisible.value = false
    remoteInstanceModels.value = []
    currentModelFullName.value = null
    remoteModelError.value =
      error instanceof Error ? error.message : '加载远程实例模型失败'
  } finally {
    loadingModels.value = false
  }
}

async function loadRemoteMessages(options?: {
  beforeMessageId?: string | null
  afterMessageId?: string | null
  preserveScroll?: boolean
  forceScrollToBottom?: boolean
  summaryFingerprint?: string | null
}) {
  if (!props.workspace.remoteInstanceId || !currentSessionKey.value) {
    clearRemoteTraceState()
    chatMessages.value = []
    loadedMessageSessionKey.value = ''
    resetChatPaginationState()
    shouldAutoScrollMessageViewport.value = true
    syncSelectedSession()
    return
  }
  const instanceId = props.workspace.remoteInstanceId
  const sessionKey = currentSessionKey.value
  const beforeMessageId = options?.beforeMessageId || null
  const afterMessageId = options?.afterMessageId || null
  const loadingOlder = Boolean(beforeMessageId)
  const viewport = messageViewportRef.value
  const previousScrollHeight = loadingOlder ? viewport?.scrollHeight || 0 : 0
  const previousScrollTop = loadingOlder ? viewport?.scrollTop || 0 : 0
  const messages = filterVisibleRemoteChatMessages(await desktopApi.cloud.listChatMessages(instanceId, sessionKey, {
    limit: PAGE_SIZE,
    beforeMessageId,
    afterMessageId,
    summaryFingerprint: options?.summaryFingerprint || null,
  }))
  if (props.workspace.remoteInstanceId !== instanceId || currentSessionKey.value !== sessionKey) {
    return
  }
  const sessions = await desktopApi.sessions.list(props.workspace.workspaceId)

  if (loadingOlder) {
    const existingIds = new Set(chatMessages.value.map((item) => item.messageId))
    chatMessages.value = [
      ...messages.filter((item) => !existingIds.has(item.messageId)),
      ...chatMessages.value,
    ]
    hasMoreMessages.value = messages.length === PAGE_SIZE
    loadedMessageSessionKey.value = sessionKey
    localSessions.value = sessions
    syncSelectedSession()
    writeWorkspaceCacheSnapshot()
    await nextTick()
    if (viewport) {
      viewport.scrollTop = viewport.scrollHeight - previousScrollHeight + previousScrollTop
    }
    return
  }

  chatMessages.value = resolveRemoteChatMessagesForSession({
    incomingSessionKey: sessionKey,
    loadedSessionKey: loadedMessageSessionKey.value,
    fetchedMessages: messages,
    localMessages: chatMessages.value,
  })
  hasMoreMessages.value = messages.length === PAGE_SIZE
  loadedMessageSessionKey.value = sessionKey
  clearSessionPendingRemoteRefresh(sessionKey)
  localSessions.value = sessions
  syncSelectedSession()
  writeWorkspaceCacheSnapshot()
  void startStream(sessionKey).catch(() => {})
  scrollToBottom(Boolean(options?.forceScrollToBottom))
}

async function loadOlderMessages() {
  if (loadingMore.value || !hasMoreMessages.value) return
  const firstMessageId = chatMessages.value[0]?.messageId
  if (!firstMessageId) return
  loadingMore.value = true
  try {
    await loadRemoteMessages({
      beforeMessageId: firstMessageId,
      preserveScroll: true,
    })
  } finally {
    loadingMore.value = false
  }
}

function handleMessageViewportScroll(event: Event) {
  const target = event.target as HTMLElement | null
  if (!target) return
  shouldAutoScrollMessageViewport.value = isRemoteChatViewportNearBottom({
    scrollTop: target.scrollTop,
    clientHeight: target.clientHeight,
    scrollHeight: target.scrollHeight,
    thresholdPx: AUTO_SCROLL_BOTTOM_THRESHOLD_PX,
  })
  if (loading.value || loadingMore.value || !hasMoreMessages.value) return
  if (target.scrollTop < 60) {
    void loadOlderMessages()
  }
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
  stoppingRemoteReply.value = false
  slowRemoteReply.value = false
  pendingReplyMessageId.value = null
  pendingReplySessionKey.value = null
}

function roundPerfMs(value: number | null) {
  return value == null ? null : Math.round(value)
}

function logRemoteReplyPerf(phase: string, extra: Record<string, unknown> = {}) {
  const trace = remoteReplyPerfTrace
  if (!trace) return
  const elapsedMs = performance.now() - trace.requestedAt
  console.info('[remote-chat-perf]', {
    phase,
    traceId: trace.traceId,
    sessionKey: trace.sessionKey,
    messageId: trace.messageId,
    promptChars: trace.promptChars,
    attachmentCount: trace.attachmentCount,
    streamWarm: trace.streamWarm,
    elapsedMs: roundPerfMs(elapsedMs),
    dispatchMs:
      trace.dispatchedAt == null ? null : roundPerfMs(trace.dispatchedAt - trace.requestedAt),
    streamConnectedMs:
      trace.connectedAt == null ? null : roundPerfMs(trace.connectedAt - trace.requestedAt),
    firstTokenMs:
      trace.firstTokenAt == null ? null : roundPerfMs(trace.firstTokenAt - trace.requestedAt),
    completedMs:
      trace.completedAt == null ? null : roundPerfMs(trace.completedAt - trace.requestedAt),
    ...extra,
  })
}

function beginRemoteReplyPerf(sessionKey: string, promptChars: number) {
  remoteReplyPerfTrace = {
    traceId: crypto.randomUUID().slice(0, 8),
    sessionKey,
    messageId: null,
    promptChars,
    attachmentCount: 0,
    streamWarm: false,
    requestedAt: performance.now(),
    dispatchedAt: null,
    connectedAt: null,
    firstTokenAt: null,
    completedAt: null,
  }
  logRemoteReplyPerf('send.requested')
}

function markRemoteReplyDispatched(params: {
  sessionKey: string
  attachmentCount: number
  streamWarm: boolean
}) {
  const trace = remoteReplyPerfTrace
  if (!trace) return
  trace.sessionKey = params.sessionKey
  trace.attachmentCount = params.attachmentCount
  trace.streamWarm = params.streamWarm
  if (trace.dispatchedAt == null) {
    trace.dispatchedAt = performance.now()
  }
  if (params.streamWarm && trace.connectedAt == null) {
    trace.connectedAt = trace.dispatchedAt
  }
  logRemoteReplyPerf('send.dispatched')
}

function attachRemoteReplyPerfMessage(messageId: string) {
  const trace = remoteReplyPerfTrace
  if (!trace) return
  trace.messageId = messageId
  logRemoteReplyPerf('send.ack')
}

function markRemoteReplyConnected(source: 'stream' | 'reused' = 'stream') {
  const trace = remoteReplyPerfTrace
  if (!trace) return
  if (trace.connectedAt == null) {
    trace.connectedAt = performance.now()
  }
  logRemoteReplyPerf('stream.connected', { source })
}

function markRemoteReplyFirstToken() {
  const trace = remoteReplyPerfTrace
  if (!trace) return
  if (trace.connectedAt == null) {
    trace.connectedAt = performance.now()
  }
  if (trace.firstTokenAt != null) return
  trace.firstTokenAt = performance.now()
  logRemoteReplyPerf('stream.first_token')
}

function completeRemoteReplyPerf(
  phase: 'reply.completed' | 'reply.error',
  extra: Record<string, unknown> = {},
) {
  const trace = remoteReplyPerfTrace
  if (!trace) return
  trace.completedAt = performance.now()
  logRemoteReplyPerf(phase, extra)
  remoteReplyPerfTrace = null
}

function appendOptimisticRemoteMessage(message: DesktopMessage) {
  if (shouldHideRemoteChatMessage(message)) {
    return
  }
  if (currentSessionKey.value) {
    loadedMessageSessionKey.value = currentSessionKey.value
  }
  const index = chatMessages.value.findIndex((item) => item.messageId === message.messageId)
  if (index >= 0) {
    chatMessages.value.splice(index, 1, {
      ...chatMessages.value[index],
      ...message,
    })
  } else {
    chatMessages.value = [...chatMessages.value, message]
  }
  syncSelectedSession()
  writeWorkspaceCacheSnapshot()
  scrollToBottom(true)
}

function buildOptimisticRemoteMessage(params: {
  messageId: string
  role: DesktopMessage['role']
  content: string
  attachments?: DesktopMessage['attachments']
  status?: DesktopMessage['status']
  createdAt?: string
  updatedAt?: string
}): DesktopMessage {
  const sessionId =
    currentLocalSession.value?.sessionId ||
    chatMessages.value[chatMessages.value.length - 1]?.sessionId ||
    ''
  const now = params.updatedAt || params.createdAt || new Date().toISOString()
  return {
    messageId: params.messageId,
    sessionId,
    runId: null,
    role: params.role,
    origin: 'remote',
    content: params.content,
    status: params.status || 'completed',
    attachments: params.attachments || [],
    createdAt: params.createdAt || now,
    updatedAt: params.updatedAt || now,
  }
}

function removeChatMessageById(messageId: string) {
  chatMessages.value = chatMessages.value.filter((item) => item.messageId !== messageId)
}

function buildRemoteTraceMessageId(
  kind: 'trace' | 'status' | 'tool' | 'reasoning',
  scope: string,
  extra?: string | null,
) {
  const parts = [
    REMOTE_TRACE_MESSAGE_PREFIX,
    currentSessionKey.value || 'session',
    kind,
    scope || 'active',
    extra || null,
  ].filter((item) => typeof item === 'string' && item)
  return parts.join(':')
}

function normalizeInternalHeartbeatText(value: unknown) {
  return String(value || '')
    .replace(/`/g, '')
    .replace(INTERNAL_HEARTBEAT_WHITESPACE_RE, ' ')
    .trim()
    .toLowerCase()
}

function isInternalHeartbeatLeakText(value: unknown) {
  const normalized = normalizeInternalHeartbeatText(value)
  if (!normalized) return false
  if (normalized === 'heartbeat_ok') return true
  const hasContext = INTERNAL_HEARTBEAT_CONTEXT_MARKERS.some((marker) => normalized.includes(marker))
  const hasResponse = INTERNAL_HEARTBEAT_RESPONSE_MARKERS.some((marker) => normalized.includes(marker))
  if (!hasContext || !hasResponse) return false
  return INTERNAL_HEARTBEAT_PROCESS_MARKERS.some((marker) => normalized.includes(marker))
}

function isPotentialInternalHeartbeatLeakText(value: unknown) {
  if (isInternalHeartbeatLeakText(value)) return true
  const normalized = normalizeInternalHeartbeatText(value)
  if (!normalized) return false
  return INTERNAL_HEARTBEAT_PARTIAL_MARKERS.some((marker) => normalized.includes(marker))
}

function normalizeRemoteTraceText(value: unknown) {
  const text = String(value || '').trim()
  return text || ''
}

function normalizeRemoteToolEventToken(value: unknown) {
  return normalizeRemoteTraceText(value)
    .toLowerCase()
    .replace(/[\s-]+/g, '_')
}

function scheduleRemoteWorkspaceFilesChanged() {
  if (remoteWorkspaceFilesChangedTimer != null) return
  remoteWorkspaceFilesChangedTimer = window.setTimeout(() => {
    remoteWorkspaceFilesChangedTimer = null
    emit('files-changed')
  }, 120)
}

function shouldRefreshRemoteWorkspaceFilesFromToolPayload(payload: Record<string, unknown>) {
  const phase = normalizeRemoteToolEventToken(payload.phase)
  if (phase !== 'result') return false
  if (Boolean(payload.isError)) return false

  const toolName = normalizeRemoteToolEventToken(payload.toolName)
  if (!toolName) return false
  if (REMOTE_WORKSPACE_MUTATION_TOOL_NAMES.has(toolName)) return true
  return /(write|edit|patch|delete|remove|rename|move|copy|mkdir|create)/.test(toolName)
}

function shouldHideRemoteChatMessage(message: Pick<DesktopMessage, 'role' | 'content'>) {
  if (message.role === 'assistant') {
    return isInternalHeartbeatLeakText(message.content)
  }
  if (message.role === 'system') {
    return isPotentialInternalHeartbeatLeakText(message.content)
  }
  return false
}

function filterVisibleRemoteChatMessages(messages: DesktopMessage[]) {
  return messages.filter((item) => !shouldHideRemoteChatMessage(item))
}

function getRemoteTraceTimestamp(payload: Record<string, unknown>) {
  const ts = Number(payload.ts)
  if (Number.isFinite(ts) && ts > 0) {
    return new Date(ts).toISOString()
  }
  return new Date().toISOString()
}

function upsertRemoteTraceMessage(params: {
  messageId: string
  content: string
  updatedAt?: string
}) {
  const existing = chatMessages.value.find((item) => item.messageId === params.messageId)
  if (existing && existing.content === params.content) {
    return
  }
  appendOptimisticRemoteMessage(
    buildOptimisticRemoteMessage({
      messageId: params.messageId,
      role: 'system',
      content: params.content,
      createdAt: existing?.createdAt || params.updatedAt,
      updatedAt: params.updatedAt,
    }),
  )
}

function getRemoteTraceScope(payload: Record<string, unknown>) {
  return normalizeRemoteTraceText(payload.runId) || 'active'
}

function getRemoteTraceScopeFromMessageId(messageId: string) {
  return String(messageId || '').split(':')[3] || ''
}

function clearPendingRemoteTraceEventsForScope(scope: string) {
  for (let index = pendingRemoteTraceEvents.length - 1; index >= 0; index -= 1) {
    const event = pendingRemoteTraceEvents[index]
    if (!event) continue
    if (getRemoteTraceScope(event.payload) === scope) {
      pendingRemoteTraceEvents.splice(index, 1)
    }
  }
}

function isIgnoredInternalHeartbeatScope(scope: string) {
  return ignoredInternalHeartbeatTraceScopes.has(scope || 'active')
}

function suppressInternalHeartbeatScope(
  scope: string,
  options: {
    completeReply?: boolean
  } = {},
) {
  const normalizedScope = scope || 'active'
  ignoredInternalHeartbeatTraceScopes.add(normalizedScope)
  remoteTokenBuffers.delete(normalizedScope)
  clearPendingRemoteTraceEventsForScope(normalizedScope)
  const traceMessageId = buildRemoteTraceMessageId('trace', normalizedScope)
  remoteTraceSnapshots.delete(traceMessageId)
  remoteReasoningBuffers.delete(traceMessageId)
  removeRemoteTraceMessagesForScope(normalizedScope, '')
  const filteredMessages = filterVisibleRemoteChatMessages(chatMessages.value)
  if (filteredMessages.length !== chatMessages.value.length) {
    chatMessages.value = filteredMessages
  }
  if (!liveRemoteReplyScope.value || liveRemoteReplyScope.value === normalizedScope) {
    liveRemoteReply.value = ''
    liveRemoteReplyScope.value = ''
  }
  if (options.completeReply && awaitingRemoteReply.value) {
    completeRemoteReplyPerf('reply.completed', { source: 'heartbeat.filtered' })
    finishReplyWait()
  }
  writeWorkspaceCacheSnapshot()
}

function getRemoteTraceEventLeakCandidate(event: RemoteCloudEvent) {
  if (event.type === 'reasoning') {
    return String(event.payload.delta || event.payload.text || '')
  }
  if (event.type === 'status') {
    return String(event.payload.message || event.payload.phase || event.payload.rawPhase || '')
  }
  if (event.type === 'tool') {
    return [
      event.payload.toolName,
      event.payload.argsSummary,
      event.payload.resultSummary,
    ].filter(Boolean).join(' ')
  }
  return ''
}

function ensureRemoteTraceSnapshot(scope: string) {
  const messageId = buildRemoteTraceMessageId('trace', scope)
  const existing = remoteTraceSnapshots.get(messageId)
  if (existing) {
    return existing
  }
  const snapshot: RemoteTraceSnapshot = {
    messageId,
    scope,
    statusLabel: '',
    statusDetail: '',
    reasoning: '',
    tools: new Map<string, RemoteTraceToolState>(),
  }
  remoteTraceSnapshots.set(messageId, snapshot)
  return snapshot
}

function removeRemoteTraceMessagesForScope(scope: string, keepMessageId: string) {
  const nextMessages = chatMessages.value.filter((item) => {
    if (!isRemoteTraceMessage(item)) return true
    if (item.messageId === keepMessageId) return true
    return getRemoteTraceScopeFromMessageId(item.messageId) !== scope
  })
  if (nextMessages.length !== chatMessages.value.length) {
    chatMessages.value = nextMessages
  }
}

function syncRemoteTraceSnapshot(snapshot: RemoteTraceSnapshot, updatedAt: string) {
  const content = buildRemoteTraceMarkdown({
    statusLabel: snapshot.statusLabel,
    statusDetail: snapshot.statusDetail,
    reasoning: snapshot.reasoning,
    tools: [...snapshot.tools.values()],
  })
  if (isPotentialInternalHeartbeatLeakText(content)) {
    suppressInternalHeartbeatScope(snapshot.scope)
    return
  }
  removeRemoteTraceMessagesForScope(snapshot.scope, snapshot.messageId)
  upsertRemoteTraceMessage({
    messageId: snapshot.messageId,
    content,
    updatedAt,
  })
}

function handleRemoteStatusTrace(payload: Record<string, unknown>) {
  const phase = normalizeRemoteTraceText(payload.phase)
  if (phase === 'tool') return

  const snapshot = ensureRemoteTraceSnapshot(getRemoteTraceScope(payload))
  snapshot.statusLabel = formatRemoteStatusPhase(phase)
  snapshot.statusDetail = normalizeRemoteTraceText(payload.message)
  syncRemoteTraceSnapshot(snapshot, getRemoteTraceTimestamp(payload))
}

function handleRemoteToolTrace(payload: Record<string, unknown>) {
  const snapshot = ensureRemoteTraceSnapshot(getRemoteTraceScope(payload))
  const toolName = normalizeRemoteTraceText(payload.toolName) || 'tool'
  const toolCallId = normalizeRemoteTraceText(payload.toolCallId) || toolName
  const phase = normalizeRemoteTraceText(payload.phase)
  const phaseLabel = formatRemoteToolPhase(phase)
  const argsSummary = normalizeRemoteTraceText(payload.argsSummary)
  const resultSummary = normalizeRemoteTraceText(payload.resultSummary)
  const isError = Boolean(payload.isError)
  const previous = snapshot.tools.get(toolCallId)
  snapshot.tools.set(toolCallId, {
    key: toolCallId,
    toolName,
    phase,
    phaseLabel: isError && phase !== 'error' ? `${phaseLabel}（异常）` : phaseLabel,
    argsSummary: argsSummary || previous?.argsSummary || '',
    resultSummary: resultSummary || previous?.resultSummary || '',
    isError: isError || previous?.isError || false,
  })
  syncRemoteTraceSnapshot(snapshot, getRemoteTraceTimestamp(payload))
}

function handleRemoteReasoningTrace(payload: Record<string, unknown>) {
  const snapshot = ensureRemoteTraceSnapshot(getRemoteTraceScope(payload))
  const messageId = snapshot.messageId
  const phase = normalizeRemoteTraceText(payload.phase)
  const delta = normalizeRemoteTraceText(payload.delta)
  const text = normalizeRemoteTraceText(payload.text)
  const previous = remoteReasoningBuffers.get(messageId) || ''
  let next = previous

  if (delta) {
    next = `${previous}${delta}`
  } else if (text && (phase === 'final' || phase === 'end' || !previous)) {
    next = text
  } else if (text && text.length > previous.length) {
    next = text
  }

  remoteReasoningBuffers.set(messageId, next)
  snapshot.reasoning = next
  syncRemoteTraceSnapshot(snapshot, getRemoteTraceTimestamp(payload))
}

function applyRemoteTraceEvent(event: RemoteCloudEvent) {
  if (event.type === 'status') {
    handleRemoteStatusTrace(event.payload)
    return
  }
  if (event.type === 'tool') {
    handleRemoteToolTrace(event.payload)
    return
  }
  if (event.type === 'reasoning') {
    handleRemoteReasoningTrace(event.payload)
  }
}

function flushPendingRemoteTraceEvents() {
  if (!pendingRemoteTraceEvents.length) return
  const events = pendingRemoteTraceEvents.splice(0, pendingRemoteTraceEvents.length)
  for (const event of events) {
    applyRemoteTraceEvent(event)
  }
}

function clearRemoteTraceState() {
  remoteTokenBuffers.clear()
  remoteReasoningBuffers.clear()
  remoteTraceSnapshots.clear()
  ignoredInternalHeartbeatTraceScopes.clear()
  pendingRemoteTraceEvents.length = 0
  liveRemoteReplyScope.value = ''
  expandedRemoteTraceIds.value = []
  collapsedRemoteTraceIds.value = []
}

function resetChatPaginationState() {
  loadingMore.value = false
  hasMoreMessages.value = true
}

function clearFailedMessages() {
  failedMessages.value.clear()
}

function retryFailedMessage(messageId: string) {
  const failed = failedMessages.value.get(messageId)
  if (!failed) return
  void sendMessage({
    retryMessageId: messageId,
    retryContent: failed.content,
    retryAttachments: failed.attachments,
  })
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
        completeRemoteReplyPerf('reply.completed', { source: 'poll' })
        finishReplyWait()
        await loadRemoteSessions()
      }
    } catch {
      // Keep polling until the remote reply lands or the workspace changes.
    }
  }, 4000)
}

function shouldUseBlockingRefreshState() {
  return !remoteSessions.value.length && !chatMessages.value.length && !liveRemoteReply.value
}

async function refreshSessionList() {
  if (refreshingSessionList.value) return
  const shouldBlock = shouldUseBlockingRefreshState()
  if (shouldBlock) {
    loading.value = true
  } else {
    refreshingSessionList.value = true
  }
  try {
    cloudSession.value = await desktopApi.cloud.getSession()
    if (cloudSession.value.loggedIn && props.workspace.remoteInstanceId) {
      const shouldSyncConnectionState = shouldRefreshRemoteConnectionState.value
      if (shouldSyncConnectionState) {
        await workspaceContext.refreshRemoteWorkspace()
        const connectionRecovered =
          !workspaceContext.remoteFatalError.value
          && !workspaceContext.remoteWarning.value
          && workspaceContext.remoteWorkspaceSummary.value?.bridgeConnected !== false
        if (connectionRecovered && streamStatus.value === 'error') {
          streamStatus.value = 'idle'
          activeStreamSessionKey.value = ''
          liveRemoteReply.value = ''
          finishReplyWait()
        }
      }
      await Promise.all([
        loadRemoteSessions(),
        loadRemoteInstanceModels(),
      ])
      if (currentSessionKey.value) {
        await revalidateActiveSessionFromRemote({ forceScrollToBottom: true })
      } else {
        chatMessages.value = []
        resetChatPaginationState()
      }
    } else {
      modelPickerVisible.value = false
      remoteInstanceModels.value = []
      currentModelFullName.value = null
      remoteModelError.value = ''
      resetChatPaginationState()
      syncSelectedSession()
    }
  } finally {
    loading.value = false
    refreshingSessionList.value = false
  }
}

async function refreshCurrentChat(options?: { forceScrollToBottom?: boolean }) {
  if (refreshingCurrentChat.value) return
  const shouldBlock = shouldUseBlockingRefreshState()
  if (shouldBlock) {
    loading.value = true
  } else {
    refreshingCurrentChat.value = true
  }
  try {
    cloudSession.value = await desktopApi.cloud.getSession()
    if (cloudSession.value.loggedIn && props.workspace.remoteInstanceId) {
      if (shouldRefreshRemoteConnectionState.value) {
        await workspaceContext.refreshRemoteWorkspace()
        const connectionRecovered =
          !workspaceContext.remoteFatalError.value
          && !workspaceContext.remoteWarning.value
          && workspaceContext.remoteWorkspaceSummary.value?.bridgeConnected !== false
        if (connectionRecovered && streamStatus.value === 'error') {
          streamStatus.value = 'idle'
          activeStreamSessionKey.value = ''
          liveRemoteReply.value = ''
          finishReplyWait()
        }
      }
      await loadRemoteMessages({
        forceScrollToBottom: options?.forceScrollToBottom ?? true,
      })
      return
    }
    if (!currentSessionKey.value) {
      chatMessages.value = []
      loadedMessageSessionKey.value = ''
      resetChatPaginationState()
      shouldAutoScrollMessageViewport.value = true
    } else {
      resetChatPaginationState()
    }
    syncSelectedSession()
  } finally {
    loading.value = false
    refreshingCurrentChat.value = false
  }
}

async function startStream(sessionKey = currentSessionKey.value) {
  if (!props.workspace.remoteInstanceId || !sessionKey) return
  const streamActive =
    streamStatus.value === 'connecting' || streamStatus.value === 'connected'
  if (activeStreamSessionKey.value === sessionKey && streamActive) {
    return
  }
  await desktopApi.cloud.stopChatStream(streamChannelId)
  activeStreamSessionKey.value = sessionKey
  streamStatus.value = 'connecting'
  liveRemoteReply.value = ''
  liveRemoteReplyScope.value = ''
  remoteTokenBuffers.clear()
  await desktopApi.cloud.startChatStream(
    props.workspace.remoteInstanceId,
    sessionKey,
    streamChannelId,
  )
}

async function sendMessage(options?: {
  retryMessageId?: string
  retryContent?: string
  retryAttachments?: ComposerAttachment[]
  preserveComposerState?: boolean
}) {
  if (!props.workspace.remoteInstanceId) return false
  if (awaitingRemoteReply.value) {
    message.warning('上一条远程消息还在处理中，请等待当前回复返回')
    return false
  }
  const baseContent = options?.retryContent ?? composer.value.trim()
  const content = buildComposerPayload(baseContent)
  const hasPendingQuotes = !options?.retryContent && pendingQuoteCount.value > 0
  const slashMode = content.startsWith('/')
  const slashSelectedModel = slashMode ? resolveSlashModelSelection(content) : null
  const slashSelectedModelBinding = slashSelectedModel
    ? remoteInstanceModels.value.find((item) => item.fullName === slashSelectedModel) || {
        fullName: slashSelectedModel,
      }
    : null
  const outboundContent = slashSelectedModel
    ? rewriteRemoteModelSlashCommand(content, slashSelectedModelBinding)
    : content
  const requestedSessionModel = normalizeRemoteModelFullName(slashSelectedModel)
  const pendingRetryAttachments = options?.retryAttachments ?? pendingAttachments.value
  if (slashMode && hasPendingQuotes) {
    message.warning('Slash 命令不能和引用一起发送，请先移除当前引用')
    return false
  }
  if (slashMode && pendingRetryAttachments.length) {
    message.warning('Slash 命令不能和附件一起发送，请先移除附件')
    return false
  }
  const sessionKey = currentSessionKey.value || `session-${crypto.randomUUID().slice(0, 12)}`
  const autoMentionAttachments = slashMode ? [] : await resolveMentionAttachments(content)
  const browserQuoteAttachments = slashMode ? [] : buildBrowserQuoteAttachments()
  const attachments = [
    ...pendingRetryAttachments,
    ...browserQuoteAttachments,
    ...autoMentionAttachments,
  ].filter(
    (attachment, index, list) => list.findIndex((item) => item.path === attachment.path) === index,
  )
  const unsupportedAttachments = findUnsupportedAttachments(attachments)
  if (unsupportedAttachments.length) {
    const modelLabel = currentModelBinding.value?.displayName || '当前模型'
    message.warning(`${modelLabel} 不支持图片输入，请移除图片附件或切换到支持图片的模型`)
    return false
  }
  if (!outboundContent && attachments.length === 0) return false
  beginRemoteReplyPerf(sessionKey, outboundContent.length)
  sending.value = true
  closeSlashSuggestions()
  closeHashSuggestions()
  closeMentionSuggestions()
  try {
    const creatingSession = !currentSessionKey.value
    if (creatingSession) {
      setCurrentSessionKeySilently(sessionKey)
    }
    const streamWarm =
      activeStreamSessionKey.value === sessionKey && streamStatus.value === 'connected'
    markRemoteReplyDispatched({
      sessionKey,
      attachmentCount: attachments.length,
      streamWarm,
    })
    if (streamWarm) {
      markRemoteReplyConnected('reused')
    }
    const streamTask = startStream(sessionKey).catch(() => {})
    const result = await desktopApi.cloud.sendChatMessage({
      instanceId: props.workspace.remoteInstanceId,
      sessionKey,
      message: outboundContent || '（发送了附件）',
      model: requestedSessionModel,
      reasoningLevel: DEFAULT_REMOTE_REASONING_LEVEL,
      verboseLevel: DEFAULT_REMOTE_VERBOSE_LEVEL,
      attachments,
    })
    if (options?.retryMessageId) {
      failedMessages.value.delete(options.retryMessageId)
      removeChatMessageById(options.retryMessageId)
    } else if (!options?.preserveComposerState) {
      composer.value = ''
      pendingAttachments.value = []
      pendingWorkspaceQuotes.value = []
      pendingBrowserQuotes.value = []
    }
    if (slashSelectedModel) {
      currentModelFullName.value = resolveStoredRemoteModelFullName(slashSelectedModel)
    }
    draftingNewSession.value = false
    setCurrentSessionKeySilently(result.sessionKey)
    if (requestedSessionModel) {
      rememberSessionModel(result.sessionKey, requestedSessionModel, {
        preserveUntilRemoteSync: true,
      })
    } else {
      writeWorkspaceCacheSnapshot({ currentSessionKey: result.sessionKey })
    }
    attachRemoteReplyPerfMessage(result.messageId)
    if (result.sessionKey !== sessionKey) {
      void startStream(result.sessionKey).catch(() => {})
    } else {
      void streamTask
    }
    appendOptimisticRemoteMessage(
      buildOptimisticRemoteMessage({
        messageId: result.messageId,
        role: 'user',
        content: outboundContent || '（发送了附件）',
        attachments,
      }),
    )
    beginReplyWait(result.messageId)
    flushPendingRemoteTraceEvents()
    void loadRemoteSessions().catch(() => {})
    if (hasReplyAfterPending()) {
      finishReplyWait()
    }
    return true
  } catch (error) {
    clearRemoteTraceState()
    finishReplyWait()
    if (!options?.retryMessageId) {
      const failedMessageId = `failed-${Date.now()}`
      failedMessages.value.set(failedMessageId, {
        content: outboundContent || '（发送了附件）',
        attachments,
      })
      appendOptimisticRemoteMessage(
        buildOptimisticRemoteMessage({
          messageId: failedMessageId,
          role: 'user',
          content: outboundContent || '（发送了附件）',
          attachments,
          status: 'failed',
        }),
      )
    }
    message.error(error instanceof Error ? error.message : '发送失败')
    return false
  } finally {
    sending.value = false
  }
}

async function requestStopCurrentReply() {
  if (!props.workspace.remoteInstanceId || !currentSessionKey.value || !awaitingRemoteReply.value) return
  if (stoppingRemoteReply.value) return
  const stoppingSessionKey = currentSessionKey.value
  stoppingRemoteReply.value = true
  try {
    await desktopApi.cloud.sendChatMessage({
      instanceId: props.workspace.remoteInstanceId,
      sessionKey: stoppingSessionKey,
      message: '/stop',
      model: null,
      attachments: [],
    })
    if (
      currentSessionKey.value === stoppingSessionKey
      && pendingReplySessionKey.value === stoppingSessionKey
      && awaitingRemoteReply.value
    ) {
      completeRemoteReplyPerf('reply.completed', { source: 'stop' })
      finishReplyWait()
    }
    void loadRemoteMessages().catch(() => {})
    void loadRemoteSessions().catch(() => {})
    message.info('已向当前远程任务发送停止指令')
  } catch (error) {
    stoppingRemoteReply.value = false
    message.error(error instanceof Error ? error.message : '停止失败')
  }
}

async function handleComposerPrimaryAction() {
  if (awaitingRemoteReply.value) {
    await requestStopCurrentReply()
    return
  }
  await sendMessage()
}

function startNewSession() {
  draftingNewSession.value = true
  finishReplyWait()
  remoteReplyPerfTrace = null
  clearRemoteTraceState()
  setCurrentSessionKeySilently('')
  currentModelFullName.value = null
  chatMessages.value = []
  loadedMessageSessionKey.value = ''
  resetChatPaginationState()
  clearFailedMessages()
  clearShareSelection()
  liveRemoteReply.value = ''
  activeStreamSessionKey.value = ''
  streamStatus.value = 'idle'
  desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
  syncSelectedSession()
  writeWorkspaceCacheSnapshot({
    currentSessionKey: '',
    loadedMessageSessionKey: '',
  })
}

async function submitCurrentMessage() {
  if (sending.value || awaitingRemoteReply.value) return
  if (!composer.value.trim() && pendingAttachments.value.length === 0 && pendingQuoteCount.value === 0) return
  await sendMessage()
}

async function openSession(sessionRef: string | null) {
  if (!sessionRef) {
    startNewSession()
    focusComposer()
    return
  }

  let nextSessionKey =
    resolveRemoteSessionKey(sessionRef, localSessions.value)
    || (remoteSessions.value.some((item) => item.sessionKey === sessionRef) ? sessionRef : '')

  if (!nextSessionKey) {
    hydrateFromWorkspaceCache()
    nextSessionKey =
      resolveRemoteSessionKey(sessionRef, localSessions.value)
      || (remoteSessions.value.some((item) => item.sessionKey === sessionRef) ? sessionRef : '')
  }

  if (!nextSessionKey) {
    await hydrateFromLocalCache().catch(() => {})
    nextSessionKey =
      resolveRemoteSessionKey(sessionRef, localSessions.value)
      || (remoteSessions.value.some((item) => item.sessionKey === sessionRef) ? sessionRef : '')
  }

  if (!nextSessionKey) return
  draftingNewSession.value = false
  currentSessionKey.value = nextSessionKey
}

async function uploadLocalFiles() {
  if (!props.workspace.remoteInstanceId) return
  const localPaths = await desktopApi.app.selectFiles()
  if (!localPaths.length) return
  await uploadLocalPaths(localPaths)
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

function closeAttachmentPreview() {
  revokeObjectUrl(attachmentPdfPreviewUrl.value)
  attachmentPdfPreviewUrl.value = null
  attachmentPreview.value = {
    visible: false,
    loading: false,
    error: '',
    attachment: null,
    content: null,
    kind: null,
  }
}

watch(
  () => (
    attachmentPreview.value.kind === 'pdf'
      ? attachmentPreview.value.content?.dataUrl || ''
      : ''
  ),
  (dataUrl) => {
    revokeObjectUrl(attachmentPdfPreviewUrl.value)
    attachmentPdfPreviewUrl.value = null
    if (!dataUrl) return
    attachmentPdfPreviewUrl.value = createObjectUrlFromDataUrl(dataUrl)
  },
  { immediate: true },
)

async function openAttachmentPreview(attachment: ComposerAttachment) {
  if (!props.workspace.remoteInstanceId) return
  const previewKind = inferAttachmentPreviewKind(attachment)
  if (!previewKind) {
    await downloadAttachment(attachment)
    return
  }

  attachmentPreview.value = {
    visible: true,
    loading: true,
    error: '',
    attachment,
    content: null,
    kind: previewKind,
  }

  try {
    const content = await desktopApi.cloud.readFile(props.workspace.remoteInstanceId, attachment.path)
    const resolvedKind = content.kind === 'image' || content.kind === 'pdf' ? content.kind : previewKind
    if (!content.dataUrl || (resolvedKind !== 'image' && resolvedKind !== 'pdf')) {
      attachmentPreview.value = {
        ...attachmentPreview.value,
        loading: false,
        content: null,
        kind: previewKind,
        error: '该附件暂不支持应用内预览，请直接下载查看。',
      }
      return
    }
    attachmentPreview.value = {
      ...attachmentPreview.value,
      loading: false,
      error: '',
      content,
      kind: resolvedKind,
    }
  } catch (error) {
    attachmentPreview.value = {
      ...attachmentPreview.value,
      loading: false,
      content: null,
      error: error instanceof Error ? error.message : '打开附件预览失败',
    }
  }
}

async function handleAttachmentClick(attachment: ComposerAttachment) {
  const previewKind = inferAttachmentPreviewKind(attachment)
  if (previewKind) {
    await openAttachmentPreview(attachment)
    return
  }
  await downloadAttachment(attachment)
}

function removeAttachment(targetPath: string) {
  pendingAttachments.value = pendingAttachments.value.filter((item) => item.path !== targetPath)
}

function openDeleteSession(sessionKey: string) {
  sessionPickerVisible.value = false
  currentSessionKey.value = sessionKey
  deleteSessionVisible.value = true
}

function openRenameSessionFor(sessionKey: string) {
  const session = remoteSessions.value.find((item) => item.sessionKey === sessionKey) || null
  if (!session) return
  sessionPickerVisible.value = false
  const openModal = () => {
    renameSessionTitle.value = getSessionDisplayTitle(session)
    renameSessionVisible.value = true
  }
  if (currentSessionKey.value === sessionKey) {
    openModal()
    return
  }
  currentSessionKey.value = sessionKey
  nextTick(openModal)
}

async function submitRenameSession() {
  if (!props.workspace.remoteInstanceId || !currentRemoteSession.value) return
  const title = renameSessionTitle.value.trim()
  if (!title || title === getSessionDisplayTitle(currentRemoteSession.value)) {
    renameSessionVisible.value = false
    return
  }
  renamingSession.value = true
  try {
    await desktopApi.cloud.renameChatSession(
      props.workspace.remoteInstanceId,
      currentRemoteSession.value.sessionKey,
      title,
    )
    await loadRemoteSessions()
    renameSessionVisible.value = false
    message.success('远程任务标题已更新')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '更新远程任务标题失败')
  } finally {
    renamingSession.value = false
  }
}

function stopSessionOptionAction(event: MouseEvent) {
  event.preventDefault()
  event.stopPropagation()
}

function selectRemoteSession(sessionKey: string) {
  if (!sessionKey) return
  currentSessionKey.value = sessionKey
  sessionPickerVisible.value = false
}

function handleSessionPickerRefresh(event: MouseEvent) {
  stopSessionOptionAction(event)
  sessionPickerVisible.value = false
  void refreshSessionList()
}

function handleSessionDeleteClick(event: MouseEvent, sessionKey: string) {
  stopSessionOptionAction(event)
  openDeleteSession(sessionKey)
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
    draftingNewSession.value = false
    await refreshSessionList()
    await refreshCurrentChat({ forceScrollToBottom: true })
    message.success('远程任务已删除')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '删除远程任务失败')
  } finally {
    deletingSession.value = false
  }
}

async function exportChatTranscript(format: ChatExportFormat) {
  if (!chatMessages.value.length) {
    message.error('当前没有可导出的聊天记录')
    return
  }

  const targetDir = await desktopApi.app.selectDirectory()
  if (!targetDir) return

  const exportedAt = new Date()
  const workspaceName = props.workspace.shellName || props.workspace.name || '远程工作区'
  const sessionKey = currentSessionKey.value || 'session'
  const filename = buildRemoteChatExportFilename({
    sessionKey,
    exportedAt,
    extension: format === 'markdown' ? 'md' : 'json',
  })
  const content =
    format === 'markdown'
      ? exportRemoteChatAsMarkdown(chatMessages.value, {
          workspaceName,
          sessionKey,
          exportedAt,
        })
      : exportRemoteChatAsJson(chatMessages.value, {
          workspaceId: props.workspace.workspaceId,
          workspaceName,
          remoteInstanceId: props.workspace.remoteInstanceId,
          sessionKey,
        })

  try {
    const result = await desktopApi.app.writeTextFile(targetDir, filename, content)
    message.success(`任务记录已导出到 ${result.savedTo}`)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '导出任务记录失败')
  }
}

function handleChatExportSelect(key: string | number) {
  if (key === 'markdown' || key === 'json') {
    void exportChatTranscript(key)
  }
}

function buildSelectedMessagesMarkdown() {
  const workspaceName = props.workspace.shellName || props.workspace.name || '远程工作区'
  const sessionKey = currentSessionKey.value || 'session'
  return exportRemoteChatAsMarkdown(selectedMessages.value, {
    workspaceName,
    sessionKey,
    title: `任务分享：${workspaceName}`,
  })
}

async function copySelectedMessages() {
  if (!selectedMessages.value.length) return
  if (!window.navigator?.clipboard?.writeText) {
    message.error('当前环境不支持复制消息')
    return
  }
  try {
    await window.navigator.clipboard.writeText(
      selectedMessages.value
        .map((message) => formatRemoteChatMessageForCopy(message))
        .filter(Boolean)
        .join('\n\n'),
    )
    message.success('已复制所选消息')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '复制所选消息失败')
  }
}

async function downloadSelectedMessages() {
  if (!selectedMessages.value.length) return
  const targetDir = await desktopApi.app.selectDirectory()
  if (!targetDir) return
  const exportedAt = new Date()
  const filename = buildRemoteChatExportFilename({
    sessionKey: currentSessionKey.value || 'session',
    exportedAt,
    extension: 'md',
  }).replace(/^task-/, 'task-share-')

  try {
    const result = await desktopApi.app.writeTextFile(
      targetDir,
      filename,
      buildSelectedMessagesMarkdown(),
    )
    message.success(`所选消息已导出到 ${result.savedTo}`)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '导出所选消息失败')
  }
}

async function exportHandoff() {
  if (!currentLocalSession.value) {
    message.error('当前远程任务尚未同步到本地索引，先刷新一次消息')
    return
  }
  const summary =
    chatMessages.value
      .filter((item) => item.role === 'assistant')
      .slice(-1)[0]?.content || '远程任务交接摘要'
  const result = await desktopApi.handoff.export({
    workspaceId: props.workspace.workspaceId,
    sessionId: currentLocalSession.value.sessionId,
    title: currentLocalSession.value.title || '远程任务交接',
    summary,
    nextSteps: [
      '确认远程实例当前状态是否稳定。',
      '检查本次任务涉及的远程文件是否已保存。',
      '如需继续执行，请在同一远程任务中继续。',
    ],
    messageIds: chatMessages.value.map((item) => item.messageId),
    artifactIds: [],
  })
  message.success(`交接包已导出到 ${result.outputDir}`)
}

function handleCloudEvent(event: Parameters<Parameters<typeof desktopApi.cloud.onEvent>[0]>[0]) {
  if (event.channelId !== streamChannelId) return
  if (event.sessionKey && currentSessionKey.value && event.sessionKey !== currentSessionKey.value) {
    return
  }
  if (event.type === 'connected') {
    streamStatus.value = 'connected'
    activeStreamSessionKey.value = event.sessionKey || activeStreamSessionKey.value
    markRemoteReplyConnected()
    return
  }
  if (event.type === 'token') {
    const scope = getRemoteTraceScope(event.payload)
    if (isIgnoredInternalHeartbeatScope(scope)) {
      return
    }
    const delta = String(event.payload.delta || event.payload.content || event.payload.text || '')
    const nextBuffer = `${remoteTokenBuffers.get(scope) || ''}${delta}`
    if (isPotentialInternalHeartbeatLeakText(nextBuffer)) {
      suppressInternalHeartbeatScope(scope)
      streamStatus.value = 'connected'
      return
    }
    streamStatus.value = 'connected'
    markRemoteReplyFirstToken()
    remoteTokenBuffers.set(scope, nextBuffer)
    if (liveRemoteReplyScope.value && liveRemoteReplyScope.value !== scope) {
      liveRemoteReply.value = ''
    }
    liveRemoteReplyScope.value = scope
    liveRemoteReply.value += delta
    scrollToBottom()
    return
  }
  if (event.type === 'message') {
    const scope = getRemoteTraceScope(event.payload)
    remoteTokenBuffers.delete(scope)
    if (isIgnoredInternalHeartbeatScope(scope)) {
      suppressInternalHeartbeatScope(scope, { completeReply: true })
      streamStatus.value = 'connected'
      return
    }
    const attachments = Array.isArray(event.payload.attachments)
      ? event.payload.attachments.map((attachment) => ({
          type: attachment.type,
          name: attachment.name,
          path: attachment.path,
          size: attachment.size,
          mimeType: attachment.mime_type || attachment.mimeType || null,
        }))
      : []
    const content = String(event.payload.content || event.payload.text || '')
    if (content && isInternalHeartbeatLeakText(content)) {
      suppressInternalHeartbeatScope(scope, { completeReply: true })
      streamStatus.value = 'connected'
      return
    }
    if (content || attachments.length) {
      appendOptimisticRemoteMessage(
        buildOptimisticRemoteMessage({
          messageId: String(event.payload.id || `remote-assistant-${Date.now()}`),
          role: 'assistant',
          content,
          attachments,
        }),
      )
    }
    if (attachments.some((attachment) => String(attachment.path || '').trim())) {
      scheduleRemoteWorkspaceFilesChanged()
    }
    completeRemoteReplyPerf('reply.completed', {
      source: 'stream',
      assistantChars: content.length,
      assistantAttachmentCount: attachments.length,
    })
    pendingRemoteTraceEvents.length = 0
    liveRemoteReply.value = ''
    liveRemoteReplyScope.value = ''
    streamStatus.value = 'connected'
    if (hasReplyAfterPending()) {
      finishReplyWait()
    }
    void loadRemoteMessages().catch(() => {})
    void loadRemoteSessions().catch(() => {})
    return
  }
  if (event.type === 'tool' && shouldRefreshRemoteWorkspaceFilesFromToolPayload(event.payload)) {
    scheduleRemoteWorkspaceFilesChanged()
  }
  if (event.type === 'status' || event.type === 'tool' || event.type === 'reasoning') {
    const scope = getRemoteTraceScope(event.payload)
    const terminalIgnoredStatus =
      event.type === 'status' && ['end', 'error'].includes(normalizeRemoteTraceText(event.payload.phase))
    if (isIgnoredInternalHeartbeatScope(scope)) {
      if (terminalIgnoredStatus) {
        suppressInternalHeartbeatScope(scope, { completeReply: true })
      }
      return
    }
    const leakCandidate = getRemoteTraceEventLeakCandidate(event)
    if (leakCandidate && isPotentialInternalHeartbeatLeakText(leakCandidate)) {
      suppressInternalHeartbeatScope(scope)
      return
    }
    if (!pendingReplyMessageId.value && sending.value) {
      pendingRemoteTraceEvents.push({
        ...event,
        payload: { ...event.payload },
      })
      return
    }
    applyRemoteTraceEvent(event)
    return
  }
  if (event.type === 'error') {
    streamStatus.value = 'error'
    clearRemoteTraceState()
    completeRemoteReplyPerf('reply.error', {
      source: 'stream',
      error: String(event.payload.message || 'remote_stream_error'),
    })
    finishReplyWait()
    liveRemoteReplyScope.value = ''
    message.error(String(event.payload.message || '远程消息流异常'))
  }
}

watch(
  () => composer.value,
  () => {
    scheduleComposerSuggestionRefresh()
  },
)

watch(
  () => currentSessionKey.value,
  async (sessionKey, previousSessionKey) => {
    if (shouldRefreshRemoteSessionAfterSwitch({
      previousSessionKey,
      nextSessionKey: sessionKey,
      pendingReplySessionKey: pendingReplySessionKey.value,
      activeStreamSessionKey: activeStreamSessionKey.value,
      awaitingRemoteReply: awaitingRemoteReply.value,
      sending: sending.value,
      liveRemoteReply: liveRemoteReply.value,
      streamStatus: streamStatus.value,
    })) {
      markSessionPendingRemoteRefresh(previousSessionKey)
    }
    if (loadedMessageSessionKey.value && loadedMessageSessionKey.value !== sessionKey) {
      writeWorkspaceCacheSnapshot({
        currentSessionKey: previousSessionKey || '',
        loadedMessageSessionKey: loadedMessageSessionKey.value,
      })
    }
    if (ignoreNextSessionWatch) {
      ignoreNextSessionWatch = false
      if (sessionKey) {
        draftingNewSession.value = false
      }
      syncCurrentModelForSession(sessionKey)
      syncSelectedSession()
      if (!sessionKey) {
        finishReplyWait()
        clearRemoteTraceState()
        chatMessages.value = []
        loadedMessageSessionKey.value = ''
        resetChatPaginationState()
        clearFailedMessages()
        clearShareSelection()
        liveRemoteReply.value = ''
        streamStatus.value = 'idle'
        shouldAutoScrollMessageViewport.value = true
        desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
        writeWorkspaceCacheSnapshot({
          currentSessionKey: '',
          loadedMessageSessionKey: '',
        })
      }
      return
    }
    if (sessionKey) {
      draftingNewSession.value = false
    }
    syncCurrentModelForSession(sessionKey)
    syncSelectedSession()
    renameSessionVisible.value = false
    if (pendingReplySessionKey.value && sessionKey !== pendingReplySessionKey.value) {
      finishReplyWait()
    }
    if (!sessionKey) {
      finishReplyWait()
      clearRemoteTraceState()
      chatMessages.value = []
      loadedMessageSessionKey.value = ''
      resetChatPaginationState()
      clearFailedMessages()
      clearShareSelection()
      liveRemoteReply.value = ''
      streamStatus.value = 'idle'
      shouldAutoScrollMessageViewport.value = true
      desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
      writeWorkspaceCacheSnapshot({
        currentSessionKey: '',
        loadedMessageSessionKey: '',
      })
      return
    }
    liveRemoteReply.value = ''
    desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
    streamStatus.value = 'idle'
    if (restoreMessagesFromWorkspaceCache(sessionKey)) {
      void revalidateActiveSessionFromRemote({ forceScrollToBottom: true }).catch(() => {})
      return
    }
    if (await hydrateMessagesFromLocalSession(sessionKey).catch(() => false)) {
      void revalidateActiveSessionFromRemote({ forceScrollToBottom: true }).catch(() => {})
      return
    }
    clearRemoteTraceState()
    chatMessages.value = []
    loadedMessageSessionKey.value = ''
    resetChatPaginationState()
    clearFailedMessages()
    clearShareSelection()
    loadRemoteMessages({
      forceScrollToBottom: true,
      summaryFingerprint: getRemoteSessionSummary(sessionKey)?.summaryFingerprint || null,
    }).catch(() => {})
  },
)

watch(
  () => props.workspace.workspaceId,
  (_workspaceId, previousWorkspaceId) => {
    if (previousWorkspaceId) {
      writeWorkspaceCacheSnapshot({
        workspaceId: previousWorkspaceId,
        currentSessionKey: currentSessionKey.value,
        loadedMessageSessionKey: loadedMessageSessionKey.value,
      })
    }
    modelPickerVisible.value = false
    draftingNewSession.value = false
    renameSessionVisible.value = false
    renameSessionTitle.value = ''
    pendingSessionModelOverrides.value = {}
    sessionsPendingRemoteRefresh.value = {}
    remoteModelError.value = ''
    pendingAttachments.value = []
    resetDropzone()
    mentionDirectoryCache.clear()
    hiddenMentionRootKey.value = undefined
    closeSlashSuggestions()
    closeHashSuggestions()
    closeMentionSuggestions()
    composer.value = String(workspaceContext.workspaceState.value?.chatComposerDraft || '')
    finishReplyWait()
    desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
    void desktopApi.cloud.getSession()
      .then((session) => {
        cloudSession.value = session
      })
      .catch(() => {
        cloudSession.value = null
      })
    if (hydrateFromWorkspaceCache()) {
      if (
        currentSessionKey.value &&
        shouldResumeStreamForSession(currentSessionKey.value) &&
        !shouldRefreshMessagesForSession(currentSessionKey.value, {
          localMessageCount:
            loadedMessageSessionKey.value === currentSessionKey.value ? chatMessages.value.length : 0,
        })
      ) {
        void startStream(currentSessionKey.value).catch(() => {})
      }
      void refreshSessionList()
        .then(() => refreshCurrentChat({ forceScrollToBottom: true }))
        .catch(() => {})
      return
    }
    hydrateFromLocalCache()
      .then((hydrated) => {
        if (!hydrated) {
          clearRemoteWorkspaceHydratedState()
        }
      })
      .catch(() => {
        clearRemoteWorkspaceHydratedState()
      })
      .finally(() => {
        refreshSessionList()
          .then(() => refreshCurrentChat({ forceScrollToBottom: true }))
          .catch(() => {})
      })
  },
  { immediate: true },
)

watch(
  titlebarWorkspaceSummary,
  () => {
    syncTitlebarWorkspaceSummary()
  },
  { immediate: true },
)

watch(
  () => composer.value,
  (value) => {
    if (workspaceContext.workspaceState.value?.chatComposerDraft === value) return
    workspaceContext.persistWorkspaceState({ chatComposerDraft: value || null })
  },
)

onMounted(() => {
  unsubscribeCloud = desktopApi.cloud.onEvent(handleCloudEvent)
})

onBeforeUnmount(() => {
  if (remoteWorkspaceFilesChangedTimer != null) {
    window.clearTimeout(remoteWorkspaceFilesChangedTimer)
    remoteWorkspaceFilesChangedTimer = null
  }
  revokeObjectUrl(attachmentPdfPreviewUrl.value)
  layoutChrome?.setTitlebarWorkspaceSummary(null)
  writeWorkspaceCacheSnapshot()
  unsubscribeCloud?.()
  clearReplyTimers()
  clearRemoteTraceState()
  resetDropzone()
  mentionDirectoryCache.clear()
  hiddenMentionRootKey.value = undefined
  closeHashSuggestions()
  desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
})

defineExpose({
  focusComposer,
  submitCurrentMessage,
  startNewSession,
  refreshSessionList,
  refreshCurrentChat,
  refresh: async () => {
    await refreshSessionList()
    await refreshCurrentChat({ forceScrollToBottom: true })
  },
  openSession,
  insertWorkspaceQuote,
  insertBrowserQuote,
  continueFromBrowserRequest,
})
</script>

<template>
  <div class="desktop-panel-strong flex h-full min-h-0 flex-col overflow-hidden">
      <div class="desktop-remote-chat-toolbar desktop-pane-toolbar flex items-center border-b border-[var(--desktop-border)] px-2.5 py-2">
        <div class="flex min-w-0 flex-1 items-center gap-1.5">
          <button
            v-if="layoutChrome"
            type="button"
            class="desktop-workspace-toolbar-button inline-flex items-center justify-center"
            :aria-label="sidebarCollapsed ? '展开工作区侧栏' : '收起工作区侧栏'"
            @click="layoutChrome.toggleSidebar()"
          >
            <DesktopIcon :name="sidebarCollapsed ? 'sidebar-open' : 'sidebar-close'" :size="16" />
          </button>
          <div v-if="props.showSessionPicker" class="desktop-remote-session-picker">
            <NPopover
              v-model:show="sessionPickerVisible"
              trigger="click"
              placement="bottom-start"
              :show-arrow="false"
              content-style="padding: 3px 0; border-radius: 12px; overflow: hidden"
              raw
            >
              <template #trigger>
                <div
                  class="desktop-remote-session-trigger group inline-flex w-full min-w-0 items-center gap-2 px-3 py-2 text-left transition"
                  role="button"
                  tabindex="0"
                  :aria-expanded="sessionPickerVisible"
                  aria-haspopup="listbox"
                  @keydown.enter.prevent="sessionPickerVisible = !sessionPickerVisible"
                  @keydown.space.prevent="sessionPickerVisible = !sessionPickerVisible"
                >
                  <DesktopOverflowTooltip
                    class="desktop-remote-session-trigger-label min-w-0 flex-1 truncate text-[12px] font-medium"
                    :content="currentSessionDisplayTitle || '选择任务'"
                  >
                    {{ currentSessionDisplayTitle || '选择任务' }}
                  </DesktopOverflowTooltip>
                  <span
                    v-if="currentSessionKey"
                    role="button"
                    class="desktop-remote-session-trigger-action inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-0 bg-transparent text-[var(--desktop-soft)] opacity-0 pointer-events-none transition-all duration-150 group-hover:opacity-100 group-hover:pointer-events-auto group-focus-within:opacity-100 group-focus-within:pointer-events-auto hover:bg-[var(--desktop-highlight)] hover:text-[var(--desktop-text)]"
                    aria-label="刷新任务列表"
                    title="刷新任务列表"
                    @mousedown="stopSessionOptionAction"
                    @click="handleSessionPickerRefresh"
                  >
                    <DesktopIcon name="refresh" :size="12" />
                  </span>
                </div>
              </template>

              <div class="desktop-remote-session-popover">
                <div
                  v-if="!orderedRemoteSessions.length"
                  class="desktop-remote-session-empty  px-3 py-3 text-sm text-[var(--desktop-soft)]"
                >
                  暂无远程任务
                </div>
                <div v-else class="desktop-scrollbar max-h-72 space-y-1 overflow-y-auto" role="listbox">
                  <div
                    v-for="session in orderedRemoteSessions"
                    :key="session.sessionKey"
                    class="desktop-remote-session-option group flex w-full min-w-0 items-center justify-between gap-3 px-3 py-2 text-left transition"
                    :data-state="session.isCurrent ? 'current' : 'idle'"
                    role="option"
                    tabindex="0"
                    :aria-selected="session.isCurrent"
                    @click="selectRemoteSession(session.sessionKey)"
                    @dblclick.stop="openRenameSessionFor(session.sessionKey)"
                    @keydown.enter.prevent="selectRemoteSession(session.sessionKey)"
                    @keydown.space.prevent="selectRemoteSession(session.sessionKey)"
                  >
                    <DesktopOverflowTooltip
                      class="desktop-remote-session-option-label min-w-0 flex-1 truncate text-[12px] font-medium"
                      :content="session.displayTitle"
                    >
                      {{ session.displayTitle }}
                    </DesktopOverflowTooltip>
                    <span class="desktop-remote-session-option-icon-shell inline-flex h-5 w-5 shrink-0 items-center justify-center">
                      <span
                        role="button"
                        class="desktop-remote-session-option-icon inline-flex h-5 w-5 items-center justify-center rounded-full border-0 bg-transparent text-[var(--desktop-soft)] opacity-0 transition-all duration-150 hover:bg-rose-500/10 hover:text-rose-700 group-hover:opacity-100"
                        aria-label="删除任务"
                        title="删除任务"
                        @mousedown="stopSessionOptionAction"
                        @click="(event) => handleSessionDeleteClick(event, session.sessionKey)"
                      >
                        <DesktopIcon name="trash" :size="12" />
                      </span>
                    </span>
                  </div>
                </div>
              </div>
            </NPopover>
          </div>
        </div>
        <div class="flex shrink-0 items-center gap-1">
        <NTooltip v-if="chatMessages.length > 0" trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              class="desktop-workspace-toolbar-button"
              :class="{ 'desktop-workspace-toolbar-button-active': shareMode }"
              :aria-label="shareMode ? '退出分享' : '分享'"
              @click="toggleShareMode"
            >
              <DesktopIcon name="share" :size="14" />
            </NButton>
          </template>
          {{ shareMode ? '退出分享' : '分享' }}
        </NTooltip>
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              class="desktop-workspace-toolbar-button"
              :loading="refreshingCurrentChat"
              :disabled="!cloudSession?.loggedIn || !currentSessionKey"
              aria-label="刷新当前聊天"
              @click="void refreshCurrentChat({ forceScrollToBottom: true })"
            >
              <template #icon>
                <DesktopIcon name="refresh" :size="14" />
              </template>
            </NButton>
          </template>
          刷新当前聊天
        </NTooltip>
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              class="desktop-workspace-toolbar-button"
              :disabled="!cloudSession?.loggedIn"
              aria-label="新建会话"
              @click="startNewSession"
            >
              <template #icon>
                <DesktopIcon name="plus" :size="14" />
              </template>
            </NButton>
          </template>
          新建会话
        </NTooltip>

        <NDropdown trigger="click" :options="chatExportOptions" @select="handleChatExportSelect">
          <NButton
            size="small"
            quaternary
            circle
            class="desktop-workspace-toolbar-button"
            :disabled="chatMessages.length === 0"
            aria-label="导出任务记录"
          >
            <template #icon> <NTooltip trigger="hover">
              <template #trigger>
                <DesktopIcon name="download" :size="14" />
              </template>
              导出任务记录
            </NTooltip>
            </template>
          </NButton>
        </NDropdown>
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              class="desktop-workspace-toolbar-button"
              :disabled="!currentSessionKey"
              aria-label="导出交接"
              @click="exportHandoff"
            >
              <template #icon>
                <DesktopIcon name="handoff" :size="14" />
              </template>
            </NButton>
          </template>
          导出交接
        </NTooltip>
        </div>
      </div>

    <div
      v-if="shareMode"
      class="desktop-remote-chat-sharebar flex flex-wrap items-center justify-between gap-2 border-b border-[var(--desktop-border)] px-2.5 py-1.5"
    >
      <span>已选择 {{ shareSelectionCount }} 条消息</span>
      <div class="flex items-center gap-2">
        <NButton size="small" :disabled="shareSelectionCount === 0" @click="void copySelectedMessages()">
          复制到剪贴板
        </NButton>
        <NButton size="small" :disabled="shareSelectionCount === 0" @click="void downloadSelectedMessages()">
          下载 Markdown
        </NButton>
        <NButton size="small" quaternary @click="clearShareSelection">
          取消
        </NButton>
      </div>
    </div>

    <NAlert v-if="!cloudSession?.loggedIn" type="warning" class="m-2.5 mb-0">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <span>当前未登录云端账号，请先完成云端登录后再继续远程协作。</span>
        <NButton
          size="small"
          tertiary
          @click="router.push({ path: '/desktop/login', query: { redirect: `/desktop/workspaces/${props.workspace.workspaceId}` } })"
        >
          去登录页
        </NButton>
      </div>
    </NAlert>

    <div class="flex min-h-0 flex-1 flex-col overflow-hidden">
        <div
          ref="messageViewportRef"
          class="desktop-scrollbar desktop-remote-chat-messages flex-1 overflow-y-auto px-2.5 py-2.5"
          @scroll="handleMessageViewportScroll"
          @click="handleMessageViewportClick"
        >
          <NSpin :show="loading">
            <div v-if="loadingMore" class="mb-3 flex justify-center">
              <NSpin size="small" />
            </div>
            <div
              v-else-if="hasMoreMessages && chatMessages.length >= PAGE_SIZE"
              class="mb-3 flex justify-center"
            >
              <NButton text size="small" @click="void loadOlderMessages()">
                加载更早消息
              </NButton>
            </div>
            <NEmpty
              v-if="!chatMessages.length && !liveRemoteReply"
              :description="currentSessionKey ? '继续当前任务' : '发送一条消息开始新任务'"
              class="mt-10"
            />
            <div
              v-for="item in chatMessages"
              :key="item.messageId"
               class="mb-2"
              :class="item.role === 'user' ? 'flex justify-end' : ''"
            >
              <div
                class="desktop-remote-chat-bubble relative max-w-full rounded-[14px] px-3 py-2 text-[14px] leading-[1.6]"
                :class="
                  item.role === 'user'
                    ? item.status === 'failed'
                      ? 'desktop-remote-chat-bubble-failed'
                      : 'desktop-remote-chat-bubble-user'
                    : item.role === 'system'
                      ? 'desktop-remote-chat-bubble-system'
                      : 'desktop-remote-chat-bubble-assistant'
                "
                :data-selected="shareMode ? isMessageSelected(item.messageId) : false"
                :tabindex="shareMode ? 0 : undefined"
                @click="handleShareCardClick(item.messageId)"
                @keydown="handleShareCardKeydown(item.messageId, $event)"
              >
                <button
                  v-if="shareMode"
                  type="button"
                  class="absolute right-2.5 top-2.5 flex h-5 w-5 items-center justify-center rounded-full border text-[10px] font-semibold"
                  :class="
                    isMessageSelected(item.messageId)
                      ? 'border-[var(--desktop-brand)] bg-[var(--desktop-brand)] text-white'
                      : item.role === 'user'
                        ? 'border-white/30 bg-white/10 text-white/90'
                        : 'border-[var(--desktop-border)] bg-[var(--desktop-panel-strong)] text-[var(--desktop-soft)]'
                  "
                  :aria-pressed="isMessageSelected(item.messageId)"
                  @click.stop="toggleMessageSelection(item.messageId)"
                >
                  {{ isMessageSelected(item.messageId) ? '✓' : '' }}
                </button>
                <button
                  v-if="isCollapsedRemoteTrace(item)"
                  type="button"
                  class="desktop-remote-chat-trace-toggle flex w-full items-center justify-between gap-3 text-left"
                  @click.stop="toggleRemoteTrace(item.messageId)"
                >
                  <div class="min-w-0 flex-1">
                    <DesktopOverflowTooltip
                      class="truncate text-[11px] font-semibold text-[var(--desktop-text)]"
                      :content="getRemoteTraceTitle(item)"
                    >
                      {{ getRemoteTraceTitle(item) }}
                    </DesktopOverflowTooltip>
                    <DesktopOverflowTooltip
                      v-if="getRemoteTraceDetail(item)"
                      class="mt-0.5 truncate text-[10px] text-[var(--desktop-soft)]"
                      :content="getRemoteTraceDetail(item)"
                    >
                      {{ getRemoteTraceDetail(item) }}
                    </DesktopOverflowTooltip>
                  </div>
                  <span class="desktop-remote-chat-trace-action shrink-0">
                    展开
                  </span>
                </button>
                <template v-else>
                  <div
                    v-if="canToggleRemoteTrace(item)"
                    class="mb-1 flex justify-end"
                  >
                    <button
                      type="button"
                      class="desktop-remote-chat-trace-action desktop-remote-chat-trace-link"
                      @click.stop="toggleRemoteTrace(item.messageId)"
                    >
                      收起
                    </button>
                  </div>
                  <template v-for="assistantBrowserAction in [getAssistantBrowserOpenAction(item)]" :key="`browser-open:${item.messageId}`">
                    <div
                      class="prose prose-sm max-w-none"
                      :class="item.role === 'user' && item.status !== 'failed' ? 'prose-invert prose-user' : ''"
                      v-html="renderRemoteMessageMarkdown(item)"
                    />
                    <div
                      v-if="assistantBrowserAction"
                      class="mt-2 rounded-[12px] border border-[var(--desktop-border)] bg-[var(--desktop-panel-muted-bg)] px-3 py-2"
                    >
                      <div class="flex items-start justify-between gap-3">
                        <div class="min-w-0 flex-1">
                          <div class="text-[12px] font-semibold text-[var(--desktop-text)]">
                            在内置浏览器打开
                          </div>
                          <div
                            v-if="assistantBrowserAction.reason"
                            class="mt-1 text-[12px] leading-[1.6] text-[var(--desktop-soft)]"
                          >
                            {{ assistantBrowserAction.reason }}
                          </div>
                          <DesktopOverflowTooltip
                            tag="div"
                            class="mt-1 block truncate text-[11px] text-[var(--desktop-brand-strong)]"
                            :content="assistantBrowserAction.title || assistantBrowserAction.url"
                          >
                            {{ assistantBrowserAction.title || assistantBrowserAction.url }}
                          </DesktopOverflowTooltip>
                          <DesktopOverflowTooltip
                            tag="div"
                            class="mt-1 block truncate text-[10px] text-[var(--desktop-soft)]"
                            :content="assistantBrowserAction.url"
                          >
                            {{ assistantBrowserAction.url }}
                          </DesktopOverflowTooltip>
                        </div>
                        <div class="flex shrink-0 items-center gap-1.5">
                          <NButton
                            size="tiny"
                            quaternary
                            @click="openAssistantBrowserAction(assistantBrowserAction)"
                          >
                            在内置浏览器打开
                          </NButton>
                          <NButton
                            size="tiny"
                            quaternary
                            @click="void copyAssistantBrowserActionUrl(assistantBrowserAction)"
                          >
                            复制链接
                          </NButton>
                        </div>
                      </div>
                    </div>
                  </template>
                </template>
                <div
                  v-if="item.attachments?.length"
                  class="mt-1.5 flex flex-col gap-1"
                >
                  <button
                    v-for="attachment in item.attachments"
                    :key="`${item.messageId}:${attachment.path}`"
                    type="button"
                    class="rounded-[10px] border border-current/10 px-2.5 py-1.5 text-left text-[11px] opacity-90 transition hover:opacity-100"
                    @click="shareMode ? toggleMessageSelection(item.messageId) : void handleAttachmentClick(attachment)"
                  >
                    <div class="flex items-center justify-between gap-3">
                      <div class="min-w-0 flex-1 overflow-hidden">
                        <DesktopOverflowTooltip
                          tag="div"
                          class="block w-full truncate font-medium"
                          :content="attachment.name"
                        >
                          {{ attachment.name }}
                        </DesktopOverflowTooltip>
                        <DesktopOverflowTooltip
                          tag="div"
                          class="mt-1 block w-full truncate opacity-70"
                          :content="attachment.path"
                        >
                          {{ attachment.path }}
                        </DesktopOverflowTooltip>
                      </div>
                      <NTag
                        size="small"
                        :bordered="false"
                        :type="inferAttachmentPreviewKind(attachment) ? 'info' : 'default'"
                      >
                        {{ inferAttachmentPreviewKind(attachment) === 'pdf' ? 'PDF' : inferAttachmentPreviewKind(attachment) === 'image' ? '图片' : '文件' }}
                      </NTag>
                    </div>
                    <div class="mt-1.5 opacity-60">{{ getAttachmentActionLabel(attachment) }}</div>
                  </button>
                </div>
                <div class="mt-1 flex items-center justify-between gap-2 text-[10px]">
                  <div class="opacity-60">{{ formatTime(item.createdAt) }}</div>
                  <div v-if="!shareMode" class="inline-flex items-center gap-1.5">
                    <NTooltip trigger="hover">
                      <template #trigger>
                        <button
                          type="button"
                          class="inline-flex h-6 w-6 items-center justify-center rounded-full border transition"
                          :class="
                            item.role === 'user'
                              ? 'border-white/20 text-white/85 hover:bg-white/10 hover:text-white'
                              : 'border-[var(--desktop-border)] text-[var(--desktop-soft)] hover:border-[var(--desktop-border-strong)] hover:text-[var(--desktop-text)]'
                          "
                          aria-label="复制"
                          @click="void handleCopyMessage(item)"
                        >
                          <DesktopIcon name="copy" :size="12" />
                        </button>
                      </template>
                      复制
                    </NTooltip>
                    <NTooltip trigger="hover">
                      <template #trigger>
                        <button
                          type="button"
                          class="inline-flex h-6 w-6 items-center justify-center rounded-full border transition"
                          :class="
                            item.role === 'user'
                              ? 'border-white/20 text-white/85 hover:bg-white/10 hover:text-white'
                              : 'border-[var(--desktop-border)] text-[var(--desktop-soft)] hover:border-[var(--desktop-border-strong)] hover:text-[var(--desktop-text)]'
                          "
                          aria-label="引用"
                          @click="handleQuoteMessage(item)"
                        >
                          <DesktopIcon name="quote" :size="12" />
                        </button>
                      </template>
                      引用
                    </NTooltip>
                  </div>
                </div>
                <div v-if="item.status === 'failed' && !shareMode" class="mt-1 flex items-center gap-2 text-[11px]">
                  <span class="text-rose-600">发送失败</span>
                  <NButton size="tiny" type="error" ghost @click="retryFailedMessage(item.messageId)">
                    重试
                  </NButton>
                </div>
              </div>
            </div>
            <div v-if="liveRemoteReply" class="mb-4">
              <div class="desktop-remote-chat-bubble desktop-remote-chat-bubble-stream max-w-full rounded-[14px] px-3 py-2 text-[14px] leading-[1.6] text-[var(--desktop-text)]">
                <div class="prose prose-sm max-w-none" v-html="renderMarkdown(liveRemoteReply)" />
              </div>
            </div>
            <div ref="messageEndRef" class="h-px w-full" />
          </NSpin>
        </div>

        <div
          class="desktop-remote-chat-composer relative border-t border-[var(--desktop-border)] px-2.5 py-2"
          @dragenter="handleComposerDragEnter"
          @dragover="handleComposerDragOver"
          @dragleave="handleComposerDragLeave"
          @drop="handleComposerDrop"
        >
          <div
            v-if="dropzoneActive"
            class="desktop-remote-chat-dropzone pointer-events-none absolute inset-2.5 z-20 flex items-center justify-center rounded-[14px] border-2 border-dashed text-sm font-medium text-[var(--desktop-text)]"
          >
            拖动到这里即可上传本地文件
          </div>
          <NAlert v-if="remoteModelError" type="warning" class="mb-2">
            {{ remoteModelError }}
          </NAlert>
          <NAlert
            v-else-if="cloudSession?.loggedIn && !loadingModels && !remoteInstanceModels.length"
            type="warning"
            class="mb-2"
          >
            这台远程实例还没有绑定模型，当前聊天将回退到服务端默认模型。
          </NAlert>
          <div v-if="pendingWorkspaceQuotes.length || pendingBrowserQuotes.length" class="mb-2 flex flex-col gap-1.5">
            <div
              v-for="quote in pendingWorkspaceQuotes"
              :key="quote.key"
              class="desktop-remote-chat-quote-item flex items-start gap-2 rounded-[12px] px-2.5 py-2"
            >
              <div class="desktop-remote-chat-quote-icon mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full">
                <DesktopIcon name="quote" :size="12" />
              </div>
              <div class="min-w-0 flex-1">
                <DesktopOverflowTooltip
                  class="truncate text-[12px] font-semibold text-[var(--desktop-text)]"
                  :content="quote.title"
                >
                  {{ quote.title }}
                </DesktopOverflowTooltip>
                <DesktopOverflowTooltip
                  v-if="quote.detail"
                  class="mt-0.5 truncate text-[11px] text-[var(--desktop-soft)]"
                  :content="quote.detail"
                >
                  {{ quote.detail }}
                </DesktopOverflowTooltip>
              </div>
              <button
                type="button"
                class="desktop-remote-chat-quote-remove inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full"
                aria-label="移除引用"
                @click="removeWorkspaceQuote(quote.key)"
              >
                <DesktopIcon name="close" :size="11" />
              </button>
            </div>
            <div
              v-for="quote in pendingBrowserQuotes"
              :key="quote.key"
              class="desktop-remote-chat-quote-item flex items-start gap-2 rounded-[12px] px-2.5 py-2"
            >
              <div class="desktop-remote-chat-quote-icon mt-0.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full">
                <DesktopIcon :name="quote.request.kind === 'link' ? 'link' : 'layout-browser'" :size="12" />
              </div>
              <div class="min-w-0 flex-1">
                <DesktopOverflowTooltip
                  class="truncate text-[12px] font-semibold text-[var(--desktop-text)]"
                  :content="quote.title"
                >
                  {{ quote.title }}
                </DesktopOverflowTooltip>
                <DesktopOverflowTooltip
                  v-if="quote.detail"
                  class="mt-0.5 truncate text-[11px] text-[var(--desktop-soft)]"
                  :content="quote.detail"
                >
                  {{ quote.detail }}
                </DesktopOverflowTooltip>
              </div>
              <button
                type="button"
                class="desktop-remote-chat-quote-remove inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full"
                aria-label="移除页面引用"
                @click="removeBrowserQuote(quote.key)"
              >
                <DesktopIcon name="close" :size="11" />
              </button>
            </div>
          </div>
          <div v-if="pendingAttachments.length" class="mb-2 flex flex-wrap gap-1">
            <NTag
              v-for="attachment in pendingAttachments"
              :key="attachment.path"
              closable
              @close="removeAttachment(attachment.path)"
            >
              {{ attachment.name }}
            </NTag>
          </div>
          <div ref="composerFieldRef" class="relative" @paste.capture="handleComposerPaste">
            <div
              v-if="slashOpen"
              class="desktop-remote-chat-popover absolute bottom-[calc(100%+8px)] left-0 right-0 z-20 overflow-hidden rounded-[12px] border border-[var(--desktop-border)]"
            >
              <div class="flex items-center justify-between border-b border-[var(--desktop-border)] px-2.5 py-1.5">
                <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                  Task Commands
                </div>
                <div class="text-xs text-[var(--desktop-soft)]">
                  {{ slashScope === 'model' ? '当前实例模型' : '当前远程实例' }}
                </div>
              </div>

              <div
                v-if="slashSuggestions.length"
                ref="slashListRef"
                class="desktop-scrollbar max-h-64 overflow-y-auto p-1.5"
              >
                <button
                  v-for="(suggestion, index) in slashSuggestions"
                  :key="suggestion.key"
                  type="button"
                  class="desktop-remote-chat-popover-option flex w-full items-start gap-2.5 rounded-[10px] px-2.5 py-1.5 text-left transition"
                  :class="
                    index === slashHighlightedIndex
                      ? 'desktop-remote-chat-popover-option-active'
                      : 'text-[var(--desktop-text)]'
                  "
                  :data-slash-option-index="index"
                  @mousedown.prevent
                  @click="handleSlashSuggestionClick(suggestion)"
                >
                  <div class="min-w-0 flex-1">
                    <div class="flex items-center gap-2">
                      <div class="truncate text-[12px] font-medium">
                        {{ suggestion.label }}
                      </div>
                      <NTag v-if="suggestion.badge" size="small" :bordered="false" type="info">
                        {{ suggestion.badge }}
                      </NTag>
                    </div>
                    <div class="mt-0.5 text-[11px] text-[var(--desktop-soft)]">
                      {{ suggestion.description }}
                    </div>
                  </div>
                  <div
                    v-if="suggestion.hasChildren"
                    class="text-xs font-medium text-[var(--desktop-soft)]"
                  >
                    ->
                  </div>
                </button>
              </div>
              <div v-else class="px-3 py-3 text-sm text-[var(--desktop-muted)]">
                没有匹配的 slash 命令，可以继续直接输入完整命令。
              </div>

              <div class="border-t border-[var(--desktop-border)] px-2.5 py-1.5 text-[11px] text-[var(--desktop-soft)]">
                命令会直接发送到当前远程实例。上下键选择，Enter 发送，Tab 插入，右方向键可展开模型命令。
              </div>
            </div>

            <div
              v-if="hashOpen"
              class="desktop-remote-chat-popover absolute bottom-[calc(100%+8px)] left-0 right-0 z-20 overflow-hidden rounded-[12px] border border-[var(--desktop-border)]"
            >
              <div class="flex items-center justify-between border-b border-[var(--desktop-border)] px-2.5 py-1.5">
                <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                  Open Workspace File
                </div>
                <div class="text-xs text-[var(--desktop-soft)]">{{ hashDirectoryLabel }}</div>
              </div>

              <div v-if="hashLoading" class="px-2.5 py-2.5 text-sm text-[var(--desktop-muted)]">
                正在加载可编辑文件...
              </div>
              <div v-else-if="hashError" class="px-2.5 py-2.5 text-sm text-rose-600">
                {{ hashError }}
              </div>
              <div
                v-else-if="hashSuggestions.length"
                ref="hashListRef"
                class="desktop-scrollbar max-h-64 overflow-y-auto p-1.5"
              >
                <button
                  v-for="(suggestion, index) in hashSuggestions"
                  :key="suggestion.key"
                  type="button"
                  class="desktop-remote-chat-popover-option flex w-full items-start gap-2.5 rounded-[10px] px-2.5 py-1.5 text-left transition"
                  :class="
                    index === hashHighlightedIndex
                      ? 'desktop-remote-chat-popover-option-active'
                      : 'text-[var(--desktop-text)]'
                  "
                  :data-hash-option-index="index"
                  @mousedown.prevent
                  @click="applyHashSuggestion(suggestion)"
                  @contextmenu.prevent="suggestion.isDir ? applyHashSuggestion(suggestion, { browseChildren: true }) : null"
                >
                  <div
                    class="mt-0.5 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.16em]"
                    :class="
                      suggestion.isDir
                        ? 'desktop-remote-chat-badge-dir'
                        : 'desktop-remote-chat-badge-edit'
                    "
                  >
                    {{ suggestion.isDir ? '目录' : '编辑' }}
                  </div>
                  <div class="min-w-0 flex-1">
                    <div class="truncate text-[12px] font-medium">
                      {{ suggestion.isDir ? `${suggestion.name}/` : suggestion.name }}
                    </div>
                    <div class="truncate text-[11px] text-[var(--desktop-soft)]">
                      {{ suggestion.path }}
                    </div>
                  </div>
                </button>
              </div>
              <div v-else class="px-2.5 py-2.5 text-sm text-[var(--desktop-muted)]">
                当前目录下没有匹配项
              </div>

              <div class="border-t border-[var(--desktop-border)] px-2.5 py-1.5 text-[11px] text-[var(--desktop-soft)]">
                输入 # 或 #{} 打开文件。上下键选择，Enter 或 Tab 打开，目录支持右键继续展开下一级
              </div>
            </div>

            <div
              v-if="mentionOpen"
              class="desktop-remote-chat-popover absolute bottom-[calc(100%+8px)] left-0 right-0 z-20 overflow-hidden rounded-[12px] border border-[var(--desktop-border)]"
            >
              <div class="flex items-center justify-between border-b border-[var(--desktop-border)] px-2.5 py-1.5">
                <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                  Workspace Files
                </div>
                <div class="text-xs text-[var(--desktop-soft)]">{{ mentionDirectoryLabel }}</div>
              </div>

              <div v-if="mentionLoading" class="px-2.5 py-2.5 text-sm text-[var(--desktop-muted)]">
                正在加载文件建议...
              </div>
              <div v-else-if="mentionError" class="px-2.5 py-2.5 text-sm text-rose-600">
                {{ mentionError }}
              </div>
              <div
                v-else-if="mentionSuggestions.length"
                ref="mentionListRef"
                class="desktop-scrollbar max-h-64 overflow-y-auto p-1.5"
              >
                <button
                  v-for="(suggestion, index) in mentionSuggestions"
                  :key="suggestion.key"
                  type="button"
                  class="desktop-remote-chat-popover-option flex w-full items-start gap-2.5 rounded-[10px] px-2.5 py-1.5 text-left transition"
                  :class="
                    index === mentionHighlightedIndex
                      ? 'desktop-remote-chat-popover-option-active'
                      : 'text-[var(--desktop-text)]'
                  "
                  :data-mention-option-index="index"
                  @mousedown.prevent
                  @click="applyMentionSuggestion(suggestion)"
                  @contextmenu.prevent="suggestion.isDir ? applyMentionSuggestion(suggestion, { browseChildren: true }) : null"
                >
                  <div
                    class="mt-0.5 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.16em]"
                    :class="
                      suggestion.isDir
                        ? 'desktop-remote-chat-badge-dir'
                        : 'desktop-remote-chat-badge-file'
                    "
                  >
                    {{ suggestion.isDir ? '目录' : '文件' }}
                  </div>
                  <div class="min-w-0 flex-1">
                    <div class="truncate text-[12px] font-medium">
                      {{ suggestion.isDir ? `${suggestion.name}/` : suggestion.name }}
                    </div>
                    <div class="truncate text-[11px] text-[var(--desktop-soft)]">
                      {{ suggestion.path }}
                    </div>
                  </div>
                </button>
              </div>
              <div v-else class="px-2.5 py-2.5 text-sm text-[var(--desktop-muted)]">
                当前目录下没有匹配项
              </div>

              <div class="border-t border-[var(--desktop-border)] px-2.5 py-1.5 text-[11px] text-[var(--desktop-soft)]">
                上下键选择，Enter 或 Tab 插入，目录支持右键继续展开下一级
              </div>
            </div>

            <NInput
              v-model:value="composer"
              class="desktop-remote-chat-composer-input"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 6 }"
              placeholder="输入消息..."
              @keydown="handleComposerKeydown"
              @keyup="handleComposerCursorChange"
              @click="handleComposerCursorChange"
              @mouseup="handleComposerCursorChange"
              @focus="handleComposerCursorChange"
            />
          </div>
          <div class="mt-1.5 flex flex-wrap items-center gap-1.5">
            <NTooltip trigger="hover">
              <template #trigger>
                <NButton
                  size="small"
                  quaternary
                  circle
                  :loading="uploading"
                  :disabled="!cloudSession?.loggedIn"
                  aria-label="上传本地文件"
                  @click="uploadLocalFiles"
                >
                  <template #icon>
                    <DesktopIcon name="paperclip" :size="15" />
                  </template>
                </NButton>
              </template>
              上传本地文件
            </NTooltip>
            <NPopover
              v-model:show="modelPickerVisible"
              trigger="click"
              placement="top-start"
              :show-arrow="false"
              raw
            >
              <template #trigger>
                <button
                  type="button"
                  class="desktop-chip desktop-remote-chat-model-trigger inline-flex w-[270px] max-w-[270px] shrink-0 items-center px-2.5 py-1 text-[12px] font-medium transition"
                  :disabled="!cloudSession?.loggedIn"
                  :aria-expanded="modelPickerVisible"
                  aria-haspopup="dialog"
                >
                  <DesktopOverflowTooltip class="truncate" :content="currentModelTriggerLabel">
                    {{ currentModelTriggerLabel }}
                  </DesktopOverflowTooltip>
                </button>
              </template>

              <div class="desktop-panel desktop-remote-chat-model-popover">
                <div
                  v-if="loadingModels"
                  class="desktop-remote-chat-model-empty flex items-center justify-center gap-2 rounded-[10px] px-2.5 py-3 text-sm text-[var(--desktop-soft)]"
                >
                  <NSpin size="small" />
                  <span>正在加载模型列表...</span>
                </div>
                <div
                  v-else-if="remoteModelError"
                  class="desktop-remote-chat-model-empty rounded-[10px] px-2.5 py-2.5 text-sm text-amber-700"
                >
                  {{ remoteModelError }}
                </div>
                <div
                  v-else-if="!sortedRemoteInstanceModels.length"
                  class="desktop-remote-chat-model-empty rounded-[10px] px-2.5 py-2.5 text-sm text-[var(--desktop-soft)]"
                >
                  当前实例还没有绑定模型，将回退到服务端默认模型。
                </div>
                <div v-else class="desktop-scrollbar max-h-72 space-y-1 overflow-y-auto">
                  <button
                    v-for="model in sortedRemoteInstanceModels"
                    :key="model.id"
                    type="button"
                    class="desktop-remote-chat-model-option flex w-full items-center justify-between gap-2 rounded-[10px] border px-2.5 py-1.5 text-left transition"
                    :class="
                      isCurrentRemoteModel(model)
                        ? 'desktop-remote-chat-model-option-active'
                        : 'desktop-remote-chat-model-option-idle'
                    "
                    @click="selectRemoteModel(model.fullName)"
                  >
                    <span class="truncate text-[12px] font-medium text-[var(--desktop-text)]">
                      {{ getRemoteModelDisplayName(model) }}
                    </span>
                    <span
                      v-if="isCurrentRemoteModel(model)"
                      class="desktop-remote-chat-model-current"
                    >
                      {{ getRemoteModelBadgeLabel(model) || '当前' }}
                    </span>
                  </button>
                </div>
              </div>
            </NPopover>
            <div v-if="composerStatusText" class="min-w-[140px] flex-1 text-xs text-[var(--desktop-soft)]">
              {{ composerStatusText }}
            </div>
            <div v-else class="flex-1" />

            <NButton
              type="primary"
              strong
              :loading="sending || stoppingRemoteReply"
              :disabled="
                !cloudSession?.loggedIn ||
                (awaitingRemoteReply
                  ? stoppingRemoteReply
                  : (!composer.trim() && pendingAttachments.length === 0 && pendingQuoteCount === 0))
              "
              @click="void handleComposerPrimaryAction()"
            >
              {{ awaitingRemoteReply ? (stoppingRemoteReply ? '停止中' : '停止') : '发送' }}
            </NButton>
          </div>
        </div>
      </div>

    <NModal
      v-model:show="renameSessionVisible"
      preset="card"
      :style="{ width: '440px', maxWidth: 'calc(100vw - 32px)' }"
      title="重命名远程任务"
    >
      <NInput
        v-model:value="renameSessionTitle"
        placeholder="输入新的任务名称"
        :disabled="renamingSession"
      />
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="renameSessionVisible = false">取消</NButton>
          <NButton
            type="primary"
            strong
            :loading="renamingSession"
            @click="submitRenameSession"
          >
            保存
          </NButton>
        </div>
      </template>
    </NModal>

    <DesktopConfirmModal
      v-model:show="deleteSessionVisible"
      title="删除远程任务"
      message="删除后将移除当前远程任务索引，无法在桌面端继续恢复。"
      confirm-text="确认删除"
      danger
      @confirm="confirmDeleteSession"
    />

    <NModal
      :show="attachmentPreview.visible"
      preset="card"
      :style="{ width: 'min(1120px, calc(100vw - 48px))' }"
      :mask-closable="true"
      :bordered="false"
      @update:show="(value) => { if (!value) closeAttachmentPreview() }"
    >
      <template #header>
        <div class="flex min-w-0 items-center gap-2">
          <DesktopOverflowTooltip
            class="truncate text-sm font-semibold text-[var(--desktop-text)]"
            :content="attachmentPreview.attachment?.name || '附件预览'"
          >
            {{ attachmentPreview.attachment?.name || '附件预览' }}
          </DesktopOverflowTooltip>
          <NTag v-if="attachmentPreview.kind" size="small" :bordered="false" type="info">
            {{ attachmentPreview.kind === 'pdf' ? 'PDF 阅读器' : '图片预览' }}
          </NTag>
        </div>
      </template>

      <div class="desktop-collab-preview-shell">
        <div class="mb-3 flex items-center justify-between gap-3 text-xs text-[var(--desktop-soft)]">
          <DesktopOverflowTooltip class="truncate" :content="attachmentPreview.attachment?.path || ''">
            {{ attachmentPreview.attachment?.path || '' }}
          </DesktopOverflowTooltip>
          <NButton
            v-if="attachmentPreview.attachment"
            size="small"
            secondary
            @click="void downloadAttachment(attachmentPreview.attachment)"
          >
            下载
          </NButton>
        </div>

        <NSpin :show="attachmentPreview.loading" class="desktop-collab-preview-spin">
          <div
            v-if="attachmentPreview.error"
            class="desktop-panel-muted flex min-h-[420px] items-center justify-center rounded-[24px] border-dashed px-6 text-center text-sm text-[var(--desktop-muted)]"
          >
            {{ attachmentPreview.error }}
          </div>
          <div
            v-else-if="attachmentPreview.kind === 'image' && attachmentPreview.content?.dataUrl"
            class="min-h-[420px] h-[72vh]"
          >
            <DesktopImageViewer
              :src="attachmentPreview.content.dataUrl"
              :alt="attachmentPreview.attachment?.name || '附件图片'"
            />
          </div>
          <div
            v-else-if="attachmentPreview.kind === 'pdf' && attachmentPdfPreviewUrl"
            class="desktop-remote-chat-preview-pdf overflow-hidden rounded-[24px] border border-[var(--desktop-border)]"
          >
            <iframe
              :src="attachmentPdfPreviewUrl"
              class="desktop-collab-preview-frame"
              title="PDF 阅读器"
            />
          </div>
          <div
            v-else
            class="desktop-panel-muted flex min-h-[420px] items-center justify-center rounded-[24px] border-dashed px-6 text-center text-sm text-[var(--desktop-muted)]"
          >
            该附件暂不支持应用内预览，请直接下载查看。
          </div>
        </NSpin>
      </div>
    </NModal>
  </div>
</template>

<style scoped>

.desktop-remote-chat-toolbar {
  background: var(--desktop-panel);
}

.desktop-remote-chat-sharebar {
  background: color-mix(in srgb, var(--desktop-brand-soft) 72%, var(--desktop-panel));
  color: var(--desktop-brand-strong);
}

.desktop-remote-session-picker {
  width: 300px;
  height: 32px;
  max-width: min(300px, calc(100vw - 260px));
  flex: 0 0 300px;
  min-width: 0;
}

.desktop-remote-chat-messages {
  background: color-mix(in srgb, var(--desktop-panel) 92%, transparent);
}

.desktop-remote-session-trigger   {
  min-height: 32px;
  padding: 0 10px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: color-mix(in srgb, var(--desktop-panel-muted-bg) 84%, var(--desktop-border-strong) 16%);
  color: var(--desktop-text);
  outline: none;
}

.desktop-remote-session-trigger:hover,
.desktop-remote-session-trigger[aria-expanded='true'],
.desktop-remote-session-trigger:focus-visible {
  box-shadow:
    0 0 0 1px color-mix(in srgb, var(--desktop-brand) 76%, white 24%),
    0 0 0 4px color-mix(in srgb, var(--desktop-brand) 16%, transparent);
}

.desktop-remote-session-popover {
  overflow: hidden;
  width: min(300px, calc(100vw - 48px));
  border: 1px solid var(--desktop-border);
  border-radius: 0;
  background: var(--desktop-panel);
  box-shadow: var(--desktop-shadow-strong);
}

.desktop-remote-session-empty {
  background: var(--desktop-panel-muted-bg);
}

.desktop-remote-session-option {
  background: color-mix(in srgb, var(--desktop-panel) 94%, white 6%);
  color: var(--desktop-text);
  outline: none;
}

.desktop-remote-session-option[data-state='current'] {
  background: color-mix(in srgb, var(--desktop-brand-soft) 74%, var(--desktop-panel));
  color: var(--desktop-brand-strong);
}

.desktop-remote-session-option:hover,
.desktop-remote-session-option:focus-visible {
  background: color-mix(in srgb, var(--desktop-highlight) 88%, var(--desktop-panel));
}

.desktop-remote-session-option-icon {
  pointer-events: none;
}

.desktop-remote-session-option:hover .desktop-remote-session-option-icon,
.desktop-remote-session-option:focus-visible .desktop-remote-session-option-icon {
  pointer-events: auto;
}

@media (max-width: 900px) {
  .desktop-remote-session-picker {
    width: 100%;
    max-width: 100%;
    flex: 1 1 auto;
  }
}

.desktop-remote-chat-bubble-user {
  background: color-mix(in srgb, var(--desktop-brand) 92%, black 8%);
  color: #fff;
  --desktop-chat-selection-bg: rgba(255, 255, 255, 0.34);
  --desktop-chat-selection-color: #fff;
}

.desktop-remote-chat-bubble-assistant {
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel-muted-bg);
  color: var(--desktop-text);
  --desktop-chat-selection-bg: color-mix(in srgb, var(--desktop-brand) 42%, white 10%);
  --desktop-chat-selection-color: var(--desktop-text);
}

.desktop-remote-chat-bubble-system {
  border: 1px solid color-mix(in srgb, var(--desktop-brand) 16%, var(--desktop-border));
  background: color-mix(in srgb, var(--desktop-brand-soft) 70%, var(--desktop-panel));
  color: var(--desktop-text);
  --desktop-chat-selection-bg: color-mix(in srgb, var(--desktop-brand) 38%, white 12%);
  --desktop-chat-selection-color: var(--desktop-text);
}

.desktop-remote-chat-trace-toggle {
  padding: 2px 0;
  color: inherit;
}

.desktop-remote-chat-trace-action {
  font-size: 10px;
  font-weight: 500;
  color: var(--desktop-brand-strong);
}

.desktop-remote-chat-trace-link {
  line-height: 1;
}

.desktop-remote-chat-trace-toggle:hover .desktop-remote-chat-trace-action,
.desktop-remote-chat-trace-toggle:focus-visible .desktop-remote-chat-trace-action,
.desktop-remote-chat-trace-link:hover,
.desktop-remote-chat-trace-link:focus-visible {
  color: var(--desktop-text);
}

.desktop-remote-chat-bubble-failed {
  border: 1px solid rgba(244, 63, 94, 0.24);
  background: rgba(244, 63, 94, 0.08);
  color: rgb(190, 24, 93);
  --desktop-chat-selection-bg: rgba(244, 63, 94, 0.22);
  --desktop-chat-selection-color: rgb(136, 19, 55);
}

.desktop-remote-chat-bubble-stream {
  border: 1px solid color-mix(in srgb, var(--desktop-brand) 16%, var(--desktop-border));
  background: color-mix(in srgb, var(--desktop-brand-soft) 70%, var(--desktop-panel));
  --desktop-chat-selection-bg: color-mix(in srgb, var(--desktop-brand) 38%, white 12%);
  --desktop-chat-selection-color: var(--desktop-text);
}

:deep(.desktop-remote-chat-bubble::selection),
:deep(.desktop-remote-chat-bubble *::selection) {
  color: var(--desktop-chat-selection-color, #fff);
  background: var(--desktop-chat-selection-bg, var(--desktop-selection-bg));
}

.desktop-remote-chat-composer {
  background: var(--desktop-panel);
}

.desktop-remote-chat-quote-item {
  border: 1px solid color-mix(in srgb, var(--desktop-brand) 16%, var(--desktop-border));
  background: color-mix(in srgb, var(--desktop-brand-soft) 74%, var(--desktop-panel));
}

.desktop-remote-chat-quote-icon {
  background: color-mix(in srgb, var(--desktop-brand) 12%, white);
  color: var(--desktop-brand-strong);
}

.desktop-remote-chat-quote-remove {
  color: var(--desktop-soft);
  transition: background-color 140ms ease, color 140ms ease;
}

.desktop-remote-chat-quote-remove:hover {
  background: var(--desktop-highlight);
  color: var(--desktop-text);
}

.desktop-remote-chat-composer-input:deep(.n-input),
.desktop-remote-chat-composer-input:deep(.n-input-wrapper),
.desktop-remote-chat-composer-input:deep(.n-input__textarea),
.desktop-remote-chat-composer-input:deep(.n-input__textarea-el) {
  overflow: hidden;
}

.desktop-remote-chat-composer-input:deep(textarea) {
  overflow-x: hidden !important;
  overflow-y: auto !important;
  overscroll-behavior: contain;
  scrollbar-gutter: stable;
  resize: none;
}

.desktop-remote-chat-model-trigger {
  min-height: 32px;
  color: var(--desktop-text);
}

.desktop-remote-chat-model-trigger[aria-expanded='true'] {
  border-color: var(--desktop-chip-hover-border);
  background: var(--desktop-chip-hover-bg);
  color: var(--desktop-brand-strong);
}

.desktop-remote-chat-model-trigger:focus-visible {
  outline: none;
  border-color: var(--desktop-chip-hover-border);
  box-shadow:
    0 0 0 3px color-mix(in srgb, var(--desktop-brand) 14%, transparent),
    inset 0 1px 0 rgba(255, 255, 255, 0.32);
}

.desktop-remote-chat-model-trigger:disabled {
  cursor: not-allowed;
  opacity: 0.62;
}

.desktop-remote-chat-model-popover {
  width: min(280px, calc(100vw - 48px));
  padding: 4px;
  box-shadow: var(--desktop-shadow-strong);
}

.desktop-remote-chat-model-empty {
  border: 1px solid var(--desktop-muted-border);
  background: var(--desktop-panel-muted-bg);
}

.desktop-remote-chat-model-option {
  min-height: 34px;
}

.desktop-remote-chat-model-option-idle {
  border-color: var(--desktop-border);
  background: var(--desktop-panel-muted-bg);
}

.desktop-remote-chat-model-option-idle:hover {
  border-color: var(--desktop-chip-hover-border);
  background: var(--desktop-highlight);
}

.desktop-remote-chat-model-option-active {
  border-color: color-mix(in srgb, var(--desktop-brand) 34%, var(--desktop-chip-hover-border));
  background: color-mix(in srgb, var(--desktop-brand-soft) 88%, white 12%);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--desktop-brand) 14%, transparent);
}

.desktop-remote-chat-model-current {
  flex-shrink: 0;
  padding: 2px 8px;
  border: 1px solid color-mix(in srgb, var(--desktop-brand) 18%, var(--desktop-border));
  border-radius: 999px;
  background: var(--desktop-brand-soft);
  color: var(--desktop-brand-strong);
  font-size: 11px;
  font-weight: 600;
  line-height: 1.35;
}

.desktop-remote-chat-dropzone {
  border-color: color-mix(in srgb, var(--desktop-brand) 32%, var(--desktop-border));
  background: color-mix(in srgb, var(--desktop-brand-soft) 72%, var(--desktop-panel));
}

.desktop-remote-chat-popover {
  background: var(--desktop-panel-strong);
  box-shadow: var(--desktop-shadow-strong);
}

.desktop-remote-chat-popover-option:hover {
  background: var(--desktop-highlight);
}

.desktop-remote-chat-popover-option-active {
  background: color-mix(in srgb, var(--desktop-brand-soft) 68%, var(--desktop-panel));
}

.desktop-remote-chat-badge-dir {
  background: rgba(59, 130, 246, 0.12);
  color: rgb(29, 78, 216);
}

.desktop-remote-chat-badge-edit {
  background: rgba(245, 158, 11, 0.14);
  color: rgb(180, 83, 9);
}

.desktop-remote-chat-badge-file {
  background: rgba(24, 155, 87, 0.14);
  color: var(--desktop-brand-strong);
}

.desktop-remote-chat-preview-pdf {
  background: var(--desktop-panel-strong);
}

.desktop-collab-preview-shell {
  min-height: 0;
}

:deep(.desktop-collab-preview-spin > .n-spin-container) {
  min-height: 420px;
}

:deep(.desktop-collab-preview-spin > .n-spin-container > .n-spin-content) {
  min-height: 420px;
}

.desktop-collab-preview-frame {
  display: block;
  width: 100%;
  height: min(72vh, 860px);
  border: 0;
}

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
  overflow-wrap: normal;
  word-break: normal;
  white-space: pre;
}

.prose :deep(code) {
  font-size: 0.85em;
  background: rgba(0, 0, 0, 0.06);
  padding: 2px 5px;
  border-radius: 4px;
  overflow-wrap: anywhere;
  word-break: break-word;
  white-space: break-spaces;
}

.prose :deep(p),
.prose :deep(li),
.prose :deep(a) {
  overflow-wrap: anywhere;
  word-break: break-word;
}

.prose :deep(table) {
  display: table;
  width: 100%;
  min-width: 100%;
  max-width: 100%;
  margin: 10px 0;
  table-layout: fixed;
  border-collapse: separate;
  border-spacing: 0;
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
  background: color-mix(in srgb, var(--desktop-panel-strong) 96%, white 4%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.45),
    0 10px 24px rgba(15, 23, 42, 0.06);
  font-size: 0.92em;
  line-height: 1.55;
}

.prose :deep(thead) {
  background: color-mix(in srgb, var(--desktop-border) 38%, white 62%);
}

.prose :deep(th),
.prose :deep(td) {
  padding: 10px 12px;
  text-align: left;
  vertical-align: top;
  border-bottom: 1px solid var(--desktop-border);
  overflow-wrap: anywhere;
  word-break: break-word;
  white-space: normal;
}

.prose :deep(th) {
  font-weight: 600;
  color: var(--desktop-text);
}

.prose :deep(th + th),
.prose :deep(td + td) {
  border-left: 1px solid var(--desktop-border);
}

.prose :deep(tbody tr:nth-child(2n) td) {
  background: color-mix(in srgb, var(--desktop-highlight) 72%, white 28%);
}

.prose :deep(tbody tr:hover td) {
  background: color-mix(in srgb, var(--desktop-brand-soft) 30%, white 70%);
}

.prose :deep(tbody tr:last-child td) {
  border-bottom: 0;
}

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
</style>
