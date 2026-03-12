<<<<<<< HEAD
﻿<script setup lang="ts">
=======
<script setup lang="ts">
>>>>>>> main
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NEmpty,
  NInput,
<<<<<<< HEAD
  NModal,
=======
  NSelect,
>>>>>>> main
  NSpin,
  NTag,
  NTooltip,
  useMessage,
} from 'naive-ui'
import { Marked } from 'marked'
import { desktopApi } from '../api/desktop'
import type {
  DesktopFileEntry,
<<<<<<< HEAD
  DesktopFileContent,
=======
>>>>>>> main
  DesktopRemoteInstanceModelBinding,
  DesktopMessage,
  DesktopSession,
  DesktopWorkspace,
} from '../types'
import { useDesktopWorkspaceContext } from '../workspace/context'
import DesktopConfirmModal from './DesktopConfirmModal.vue'
<<<<<<< HEAD
import DesktopImageViewer from './DesktopImageViewer.vue'
=======
>>>>>>> main
import DesktopIcon from './DesktopIcon.vue'
import {
  deriveRemoteUploadDir,
  resolveRemoteSessionId,
  resolveRemoteSessionKey,
} from '../utils/remote-workspace.mjs'
<<<<<<< HEAD
import {
  resolveRemoteChatMessagesForSession,
  resolveRemoteSessionKeyAfterRefresh,
} from '../utils/remote-chat.mjs'
import {
  findRemoteModelBinding,
  formatRemoteModelLabel,
  resolveDefaultRemoteModelBinding,
  resolveRemoteModelBadge,
  resolveRemoteModelBadgeRank,
  resolveRemoteModelIndicator,
} from '../utils/remote-model.mjs'

=======

>>>>>>> main
const props = defineProps<{
  workspace: DesktopWorkspace
  currentEntry?: DesktopFileEntry | null
  initialSessionId?: string | null
  initialModelFullName?: string | null
}>()

interface MentionSuggestionOption {
  key: string
  name: string
  path: string
  isDir: boolean
}

interface ComposerMentionContext {
  replaceStart: number
  replaceEnd: number
  directory: string
  search: string
}

<<<<<<< HEAD
interface HashSuggestionOption {
  key: string
  name: string
  path: string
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

=======
>>>>>>> main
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

<<<<<<< HEAD
interface ComposerAttachment {
  type: 'image' | 'file'
  name: string
  path: string
  size: number
  mimeType?: string | null
}

type AttachmentPreviewKind = 'image' | 'pdf'

=======
>>>>>>> main
const emit = defineEmits<{
  (e: 'session-changed', sessionId: string | null): void
  (e: 'model-changed', modelFullName: string | null): void
  (e: 'files-changed'): void
  (e: 'open-file', relativePath: string): void
}>()
<<<<<<< HEAD

const context = useDesktopWorkspaceContext()
const router = useRouter()
const message = useMessage()
const marked = new Marked()
const DEFAULT_COLLABORATE_SIDEBAR_WIDTH = 220
const MIN_COLLABORATE_SIDEBAR_WIDTH = 168
const MIN_COLLABORATE_MAIN_WIDTH = 560
const cloudSession = ref<Awaited<ReturnType<typeof desktopApi.cloud.getSession>> | null>(null)
=======

const router = useRouter()
const message = useMessage()
const marked = new Marked()
const cloudSession = ref<Awaited<ReturnType<typeof desktopApi.cloud.getSession>> | null>(null)
>>>>>>> main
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
<<<<<<< HEAD
const loadedMessageSessionKey = ref('')
=======
>>>>>>> main
const currentModelFullName = ref<string | null>(null)
const chatMessages = ref<DesktopMessage[]>([])
const liveRemoteReply = ref('')
const loading = ref(false)
const refreshing = ref(false)
const loadingModels = ref(false)
const sending = ref(false)
const uploading = ref(false)
const streamStatus = ref<'idle' | 'connecting' | 'connected' | 'error'>('idle')
<<<<<<< HEAD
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
=======
>>>>>>> main
const awaitingRemoteReply = ref(false)
const slowRemoteReply = ref(false)
const pendingReplyMessageId = ref<string | null>(null)
const pendingReplySessionKey = ref<string | null>(null)
const composer = ref('')
const deleteSessionVisible = ref(false)
const renamingSession = ref(false)
const deletingSession = ref(false)
const editingSessionKey = ref('')
const editingSessionTitle = ref('')
const messageViewportRef = ref<HTMLElement | null>(null)
const messageEndRef = ref<HTMLElement | null>(null)
const composerFieldRef = ref<HTMLElement | null>(null)
<<<<<<< HEAD
const collaborateSplitRef = ref<HTMLElement | null>(null)
const collaborateSidebarWidth = ref(DEFAULT_COLLABORATE_SIDEBAR_WIDTH)
const resizingCollaborateSidebar = ref(false)
const mentionListRef = ref<HTMLElement | null>(null)
const hashListRef = ref<HTMLElement | null>(null)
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
=======
const mentionListRef = ref<HTMLElement | null>(null)
const remoteModelError = ref('')
>>>>>>> main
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
<<<<<<< HEAD
const pendingAttachments = ref<ComposerAttachment[]>([])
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
const streamChannelId = crypto.randomUUID()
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

=======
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

>>>>>>> main
let unsubscribeCloud: (() => void) | null = null
let slowReplyTimer: number | null = null
let replyPollTimer: number | null = null
let ignoreNextSessionWatch = false
let mentionLoadToken = 0
<<<<<<< HEAD
let hashLoadToken = 0
let skipNextMentionCursorSync = false
let dropzoneDepth = 0

const mentionDirectoryCache = new Map<string, DesktopFileEntry[]>()
=======
let skipNextMentionCursorSync = false
let dropzoneDepth = 0
>>>>>>> main

const mentionDirectoryCache = new Map<string, DesktopFileEntry[]>()

const currentLocalSession = computed(
  () =>
    localSessions.value.find((item) => item.backendSessionKey === currentSessionKey.value) || null,
)

const modelOptions = computed(() =>
  remoteInstanceModels.value.map((item) => ({
    label: item.providerDisplayName
      ? `${item.displayName} · ${item.providerDisplayName}`
      : item.displayName,
    value: item.fullName,
  })),
)

<<<<<<< HEAD
const modelOptions = computed(() =>
  remoteInstanceModels.value.map((item) => ({
    label: formatRemoteModelLabel(item),
    value: item.fullName,
  })),
)

const selectedModelBinding = computed(() =>
  findRemoteModelBinding(remoteInstanceModels.value, currentModelFullName.value),
)

const currentModelBinding = computed(() => {
  return selectedModelBinding.value || resolveDefaultRemoteModelBinding(remoteInstanceModels.value)
})

const currentModelSupportsImageInput = computed(() => {
  const inputModalities = currentModelBinding.value?.inputModalities
  if (!inputModalities?.length) {
    return true
  }
  return inputModalities.some((modality) => String(modality).trim().toLowerCase() === 'image')
})

// TODO(desktop-state): unify renderer workspace/chat/model state into a single source of truth
// before restoring the current-model pill in the composer footer.
const currentModelIndicator = computed(() => {
  return resolveRemoteModelIndicator({
    currentModelFullName: currentModelFullName.value,
    remoteInstanceModels: remoteInstanceModels.value,
    loadingModels: loadingModels.value,
    remoteModelError: remoteModelError.value,
    loggedIn: Boolean(cloudSession.value?.loggedIn),
  })
})

/* const attachmentUploadTitle = computed(() => {
  if (!currentModelBinding.value) {
    return '附加本地文件'
  }
  return currentModelSupportsImageInput.value
    ? `附加本地文件或图片 · 当前模型 ${currentModelBinding.value.displayName} 支持图片输入`
    : `附加本地文件 · 当前模型 ${currentModelBinding.value.displayName} 不支持图片输入`
})

*/

const composerStatusText = computed(() => {
  const parts = []
  if (pendingAttachments.value.length) {
    parts.push(`已附加 ${pendingAttachments.value.length} 项`)
  }
  const mentionedPaths = extractMentionedRemotePaths(composer.value)
  if (mentionedPaths.length) {
    parts.push(`@文件 ${mentionedPaths.length} 项`)
  }
  if (props.currentEntry && !props.currentEntry.isDir) {
    parts.push(`当前文件：${props.currentEntry.name}`)
  }
  return parts.join(' · ')
})

const pendingReplyNotice = computed(() => {
  if (!awaitingRemoteReply.value) return ''
  return slowRemoteReply.value
    ? '远程实例已经收到消息，Gemini 这次响应较慢，我会继续自动刷新结果。'
    : '远程实例已经收到消息，正在等待模型回复。'
})

const hashDirectoryLabel = computed(() => (hashDirectory.value ? `/${hashDirectory.value}` : '/'))

const highlightedHash = computed(
  () => hashSuggestions.value[hashHighlightedIndex.value] || null,
)

const mentionDirectoryLabel = computed(() => (mentionDirectory.value ? `/${mentionDirectory.value}` : '/'))

const highlightedMention = computed(
  () => mentionSuggestions.value[mentionHighlightedIndex.value] || null,
)

=======
const composerStatusText = computed(() => {
  const parts = []
  if (pendingAttachments.value.length) {
    parts.push(`已附加 ${pendingAttachments.value.length} 项`)
  }
  const mentionedPaths = extractMentionedRemotePaths(composer.value)
  if (mentionedPaths.length) {
    parts.push(`@文件 ${mentionedPaths.length} 项`)
  }
  if (props.currentEntry && !props.currentEntry.isDir) {
    parts.push(`当前文件：${props.currentEntry.name}`)
  }
  return parts.join(' · ')
})

const pendingReplyNotice = computed(() => {
  if (!awaitingRemoteReply.value) return ''
  return slowRemoteReply.value
    ? '远程实例已经收到消息，Gemini 这次响应较慢，我会继续自动刷新结果。'
    : '远程实例已经收到消息，正在等待模型回复。'
})

const mentionDirectoryLabel = computed(() => (mentionDirectory.value ? `/${mentionDirectory.value}` : '/'))

const highlightedMention = computed(
  () => mentionSuggestions.value[mentionHighlightedIndex.value] || null,
)

>>>>>>> main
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
    insertText: `/model ${item.fullName}`,
    scope: 'model' as const,
<<<<<<< HEAD
    badge: resolveRemoteModelBadge(item, currentModelFullName.value),
=======
    badge: item.isDefault ? '默认' : null,
>>>>>>> main
  }))

  return [...builtins, ...modelCommands]
})

const highlightedSlash = computed(
  () => slashSuggestions.value[slashHighlightedIndex.value] || null,
)

const isSlashCommandMode = computed(() => composer.value.trimStart().startsWith('/'))

const slashCommandNotice = computed(() => {
  if (!isSlashCommandMode.value) return ''
  if (pendingAttachments.value.length) {
    return 'Slash 命令会直接发送到当前远程实例，请先移除附件后再发送。'
  }
  return 'Slash 命令会原样发送到当前远程实例，由 OpenClaw 在实例侧执行。'
})

<<<<<<< HEAD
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

function persistPreferredRemoteModel(modelFullName: string | null) {
  const normalizedModelFullName = modelFullName || null
  if (context.workspaceState.value?.preferredRemoteModel === normalizedModelFullName) {
    return
  }
  context.persistWorkspaceState({ preferredRemoteModel: normalizedModelFullName })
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

=======
>>>>>>> main
function toCachedRemoteSession(session: DesktopSession) {
  return {
    sessionKey: session.backendSessionKey || session.sessionId,
    title: session.title || null,
    messageCount: 0,
    lastMessageAt: session.updatedAt || session.createdAt || null,
    firstMessage: null,
  }
}

function setCurrentSessionKeySilently(sessionKey: string) {
  if (currentSessionKey.value === sessionKey) return
  ignoreNextSessionWatch = true
  currentSessionKey.value = sessionKey
}

async function hydrateFromLocalCache() {
  const cachedSessions = (await desktopApi.sessions.list(props.workspace.workspaceId)).filter(
    (item) => item.backendSessionKey,
  )
  localSessions.value = cachedSessions
  remoteSessions.value = cachedSessions.map((item) => toCachedRemoteSession(item))

  const restoredKey = resolveRemoteSessionKey(props.initialSessionId || null, cachedSessions)
  const currentExists = cachedSessions.some((item) => item.backendSessionKey === currentSessionKey.value)
  const nextSessionKey =
    (currentExists ? currentSessionKey.value : restoredKey || cachedSessions[0]?.backendSessionKey || '') ||
    ''

  setCurrentSessionKeySilently(nextSessionKey)

  if (nextSessionKey) {
    const cachedSession = cachedSessions.find((item) => item.backendSessionKey === nextSessionKey) || null
    chatMessages.value = cachedSession
      ? await desktopApi.sessions.listMessages(cachedSession.sessionId)
      : []
<<<<<<< HEAD
    loadedMessageSessionKey.value = chatMessages.value.length ? nextSessionKey : ''
=======
>>>>>>> main
    if (chatMessages.value.length) {
      scrollToBottom(true)
    }
  } else {
    chatMessages.value = []
<<<<<<< HEAD
    loadedMessageSessionKey.value = ''
=======
>>>>>>> main
  }

  syncSelectedSession()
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
    return marked.parse(content || '') as string
  } catch {
    return content
  }
}

function scrollToBottom(force = false) {
  nextTick(() => {
    messageEndRef.value?.scrollIntoView({ block: 'end', behavior: force ? 'auto' : 'smooth' })
    const viewport = messageViewportRef.value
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

<<<<<<< HEAD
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

=======
>>>>>>> main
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
  const normalized = String(text || '').trim()
  if (!normalized.startsWith('/')) return null

  const withoutSlash = normalized.slice(1).trim()
  const spaceIndex = withoutSlash.indexOf(' ')
  if (spaceIndex < 0) return null

  const commandName = withoutSlash.slice(0, spaceIndex).trim().toLowerCase()
  if (commandName !== 'model') return null

  const rawTarget = withoutSlash.slice(spaceIndex + 1).trim().toLowerCase()
  if (!rawTarget) return null

  const exactMatch =
    remoteInstanceModels.value.find((item) => item.fullName.toLowerCase() === rawTarget) ||
    remoteInstanceModels.value.find((item) => item.modelName.toLowerCase() === rawTarget) ||
    remoteInstanceModels.value.find((item) => item.displayName.toLowerCase() === rawTarget)

  return exactMatch?.fullName || null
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

<<<<<<< HEAD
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
  const path = entry.relativePath.toLowerCase()
  const matchRank = name.startsWith(normalizedSearch)
    ? 0
    : name.includes(normalizedSearch)
      ? 1
      : path.includes(normalizedSearch)
        ? 2
        : 99

  return (entry.isDir ? 0 : 10) + matchRank
}

=======
function rankMentionEntry(entry: DesktopFileEntry, search: string) {
  const normalizedSearch = search.trim().toLowerCase()
  if (!normalizedSearch) {
    return entry.isDir ? 0 : 10
  }

  const name = entry.name.toLowerCase()
  const path = entry.relativePath.toLowerCase()
  const matchRank = name.startsWith(normalizedSearch)
    ? 0
    : name.includes(normalizedSearch)
      ? 1
      : path.includes(normalizedSearch)
        ? 2
        : 99

  return (entry.isDir ? 0 : 10) + matchRank
}

>>>>>>> main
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
      return (
        entry.name.toLowerCase().includes(normalizedSearch) ||
        entry.relativePath.toLowerCase().includes(normalizedSearch)
      )
    })
    .sort((left, right) => {
      const rankDiff = rankMentionEntry(left, normalizedSearch) - rankMentionEntry(right, normalizedSearch)
      if (rankDiff !== 0) return rankDiff
      return left.name.localeCompare(right.name, 'zh-Hans-CN')
    })
    .slice(0, 12)
    .map((entry) => ({
      key: entry.relativePath,
      name: entry.name,
      path: entry.relativePath,
      isDir: entry.isDir,
    }))
}

<<<<<<< HEAD
function toHashSuggestions(entries: DesktopFileEntry[], search: string, braceWrapped: boolean) {
  return toMentionSuggestions(entries, search).map((entry) => ({
    ...entry,
    braceWrapped,
  }))
}

=======
>>>>>>> main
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
<<<<<<< HEAD
      if (scope === 'model') {
        const rankDiff =
          resolveRemoteModelBadgeRank(left.badge) - resolveRemoteModelBadgeRank(right.badge)
        if (rankDiff !== 0) return rankDiff
      }
=======
      if (scope === 'model' && left.badge === '默认' && right.badge !== '默认') return -1
      if (scope === 'model' && left.badge !== '默认' && right.badge === '默认') return 1
>>>>>>> main
      return left.label.localeCompare(right.label, 'zh-Hans-CN')
    })
}

async function ensureMentionDirectoryEntries(directory = '') {
  const cacheKey = directory || ''
  const cached = mentionDirectoryCache.get(cacheKey)
  if (cached) return cached
  const entries = await desktopApi.cloud.listFiles(props.workspace.remoteInstanceId || '', cacheKey)
  mentionDirectoryCache.set(cacheKey, entries)
  return entries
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

<<<<<<< HEAD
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

=======
>>>>>>> main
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

<<<<<<< HEAD
function scheduleHashRefresh(selectionStart?: number | null) {
  window.requestAnimationFrame(() => {
    refreshHashSuggestions(selectionStart).catch(() => {})
  })
}

function scheduleComposerSuggestionRefresh(selectionStart?: number | null) {
  window.requestAnimationFrame(() => {
    if (refreshSlashSuggestions(selectionStart)) return
    refreshHashSuggestions(selectionStart)
      .then(() => {
        if (hashOpen.value) return
        refreshMentionSuggestions(selectionStart).catch(() => {})
      })
      .catch(() => {
        refreshMentionSuggestions(selectionStart).catch(() => {})
      })
=======
function scheduleComposerSuggestionRefresh(selectionStart?: number | null) {
  window.requestAnimationFrame(() => {
    if (refreshSlashSuggestions(selectionStart)) return
    refreshMentionSuggestions(selectionStart).catch(() => {})
>>>>>>> main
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

<<<<<<< HEAD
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
    emit('open-file', suggestion.path)
    return
  }

  closeHashSuggestions()
}

=======
>>>>>>> main
function applySlashSuggestion(
  suggestion: SlashSuggestionOption,
  options?: { browseChildren?: boolean },
) {
  const browseChildren = Boolean(options?.browseChildren && suggestion.hasChildren)
  const before = composer.value.slice(0, slashReplaceStart.value)
  const after = browseChildren ? '' : composer.value.slice(slashReplaceEnd.value)
  composer.value = `${before}${suggestion.insertText}${after}`
  const nextCursor = `${before}${suggestion.insertText}`.length
  updateComposerSelection(nextCursor)

  if (browseChildren) {
    window.requestAnimationFrame(() => {
      refreshSlashSuggestions(nextCursor)
    })
    return
  }

  closeSlashSuggestions()
}

function moveMentionHighlight(offset: number) {
  if (!mentionSuggestions.value.length) return
  const nextIndex =
    (mentionHighlightedIndex.value + offset + mentionSuggestions.value.length) %
    mentionSuggestions.value.length
  mentionHighlightedIndex.value = nextIndex
  scrollMentionOptionIntoView(nextIndex)
}

<<<<<<< HEAD
function moveHashHighlight(offset: number) {
  if (!hashSuggestions.value.length) return
  const nextIndex =
    (hashHighlightedIndex.value + offset + hashSuggestions.value.length) %
    hashSuggestions.value.length
  hashHighlightedIndex.value = nextIndex
  scrollHashOptionIntoView(nextIndex)
}

=======
>>>>>>> main
function moveSlashHighlight(offset: number) {
  if (!slashSuggestions.value.length) return
  const nextIndex =
    (slashHighlightedIndex.value + offset + slashSuggestions.value.length) %
    slashSuggestions.value.length
  slashHighlightedIndex.value = nextIndex
  scrollSlashOptionIntoView(nextIndex)
}

function handleComposerKeydown(event: KeyboardEvent) {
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
    if ((event.key === 'Tab' || (event.key === 'Enter' && !event.shiftKey)) && highlightedSlash.value) {
      skipNextMentionCursorSync = true
      event.preventDefault()
      applySlashSuggestion(highlightedSlash.value, {
        browseChildren: highlightedSlash.value.hasChildren,
      })
      return
    }
    if (event.key === 'Escape') {
      skipNextMentionCursorSync = true
      event.preventDefault()
      closeSlashSuggestions()
      return
    }
  }

<<<<<<< HEAD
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

=======
>>>>>>> main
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
<<<<<<< HEAD
  if (hashOpen.value) {
    scheduleHashRefresh()
  }
=======
>>>>>>> main
  if (mentionOpen.value) {
    scheduleMentionRefresh()
  }
}

function isFileDrag(event: DragEvent) {
  const types = Array.from(event.dataTransfer?.types || [])
  return types.includes('Files')
}

<<<<<<< HEAD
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

=======
>>>>>>> main
async function extractDroppedLocalPaths(event: DragEvent) {
  const items = Array.from(event.dataTransfer?.items || [])
  const directoryKeys = new Set<string>()
  for (const item of items) {
    const entry =
      typeof item.webkitGetAsEntry === 'function' ? item.webkitGetAsEntry() : null
    if (entry?.isDirectory) {
      directoryKeys.add(entry.name)
    }
  }

  const files = Array.from(event.dataTransfer?.files || [])
  return files
    .map((file) => ({
      path: String((file as File & { path?: string }).path || ''),
      name: file.name,
    }))
    .filter((item) => item.path && !directoryKeys.has(item.name))
    .map((item) => item.path)
}

async function uploadLocalPaths(localPaths: string[]) {
  if (!props.workspace.remoteInstanceId || !localPaths.length) return
<<<<<<< HEAD
  const { uploadablePaths, skippedImageNames } = filterUploadableLocalPaths(localPaths)
  notifySkippedImageUploads(skippedImageNames)
  if (!uploadablePaths.length) return
=======
>>>>>>> main
  uploading.value = true
  try {
    const targetDir = deriveRemoteUploadDir(
      props.currentEntry || null,
      props.workspace.remoteRootPath || '',
    )
    const result = await desktopApi.cloud.uploadFiles(
      props.workspace.remoteInstanceId,
      uploadablePaths,
      targetDir,
    )
    pendingAttachments.value = [
      ...pendingAttachments.value,
      ...result.uploaded.map((item, index) => buildComposerAttachment(uploadablePaths[index] || item, item)),
    ]
    invalidateMentionDirectoryCache()
    emit('files-changed')
    message.success(`已上传 ${result.uploaded.length} 个文件`)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '上传失败')
  } finally {
    uploading.value = false
  }
}

function resetDropzone() {
  dropzoneDepth = 0
  dropzoneActive.value = false
<<<<<<< HEAD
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
  const localPaths = await extractDroppedLocalPaths(event)
  if (!localPaths.length) {
    message.warning('当前只支持拖入本地文件，文件夹请先展开后拖入具体文件')
    return
  }
  await uploadLocalPaths(localPaths)
}

async function resolveMentionAttachments(text: string) {
  const paths = extractMentionedRemotePaths(text)
  if (!paths.length || !props.workspace.remoteInstanceId) return []

  const attachments: ComposerAttachment[] = []

  for (const path of paths) {
    const slashIndex = path.lastIndexOf('/')
    const directory = slashIndex >= 0 ? path.slice(0, slashIndex) : ''
    const targetName = slashIndex >= 0 ? path.slice(slashIndex + 1) : path
    if (!targetName) continue

    try {
      const entries = await ensureMentionDirectoryEntries(directory)
      const entry = entries.find((item) => item.relativePath === path || item.name === targetName)
      if (!entry || entry.isDir) continue
      attachments.push({
        type: entry.previewKind === 'image' ? 'image' : 'file',
        name: entry.name,
        path: entry.relativePath,
        size: entry.size,
        mimeType: entry.previewKind === 'image' ? inferAttachmentMimeTypeFromPath(entry.name) : null,
      })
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
  localSessions.value = (await desktopApi.sessions.list(props.workspace.workspaceId)).filter(
    (item) => item.backendSessionKey,
  )

  const restoredKey = resolveRemoteSessionKey(props.initialSessionId || null, localSessions.value)
  const remoteSessionKeys = remoteSessions.value.map((item) => item.sessionKey)
  const nextSessionKey = resolveRemoteSessionKeyAfterRefresh({
    currentSessionKey: currentSessionKey.value,
    restoredSessionKey: restoredKey,
    remoteSessionKeys,
    preserveMissingCurrentSession: shouldPreserveCurrentSessionOnRefresh(remoteSessionKeys),
  })
  if (nextSessionKey !== currentSessionKey.value) {
    setCurrentSessionKeySilently(nextSessionKey)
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
    const rememberedModel =
      props.initialModelFullName &&
      remoteInstanceModels.value.some((item) => item.fullName === props.initialModelFullName)
        ? props.initialModelFullName
        : null
    const fallbackModel =
      rememberedModel ||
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
    loadedMessageSessionKey.value = ''
    syncSelectedSession()
    return
  }
  const instanceId = props.workspace.remoteInstanceId
  const sessionKey = currentSessionKey.value
  const [messages, sessions] = await Promise.all([
    desktopApi.cloud.listChatMessages(instanceId, sessionKey),
    desktopApi.sessions.list(props.workspace.workspaceId),
  ])
  if (props.workspace.remoteInstanceId !== instanceId || currentSessionKey.value !== sessionKey) {
    return
  }
  chatMessages.value = resolveRemoteChatMessagesForSession({
    incomingSessionKey: sessionKey,
    loadedSessionKey: loadedMessageSessionKey.value,
    fetchedMessages: messages,
    localMessages: chatMessages.value,
  })
  loadedMessageSessionKey.value = sessionKey
  localSessions.value = sessions
  syncSelectedSession()
  void startStream(sessionKey).catch(() => {})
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
  scrollToBottom(true)
}

function buildOptimisticRemoteMessage(params: {
  messageId: string
  role: DesktopMessage['role']
  content: string
  attachments?: DesktopMessage['attachments']
}): DesktopMessage {
  const lastMessage = chatMessages.value[chatMessages.value.length - 1]
  const now = new Date().toISOString()
  return {
    messageId: params.messageId,
    sessionId: lastMessage?.sessionId || '',
    runId: null,
    role: params.role,
    origin: 'remote',
    content: params.content,
    status: 'completed',
    attachments: params.attachments || [],
    createdAt: now,
    updatedAt: now,
  }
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

async function refresh() {
  const shouldBlock = !remoteSessions.value.length && !chatMessages.value.length && !liveRemoteReply.value
  if (shouldBlock) {
    loading.value = true
  } else {
    refreshing.value = true
  }
  try {
    cloudSession.value = await desktopApi.cloud.getSession()
    if (cloudSession.value.loggedIn && props.workspace.remoteInstanceId) {
      await Promise.all([
        loadRemoteSessions(),
        loadRemoteInstanceModels(),
      ])
      if (currentSessionKey.value) {
        await loadRemoteMessages()
      } else {
        chatMessages.value = []
      }
    } else {
      remoteInstanceModels.value = []
      currentModelFullName.value = null
      remoteModelError.value = ''
      syncSelectedSession()
    }
  } finally {
    loading.value = false
    refreshing.value = false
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
  const slashMode = content.startsWith('/')
  const slashSelectedModel = slashMode ? resolveSlashModelSelection(content) : null
  if (slashMode && pendingAttachments.value.length) {
    message.warning('Slash 命令不能和附件一起发送，请先移除附件')
    return
  }
  const sessionKey = currentSessionKey.value || `session-${crypto.randomUUID().slice(0, 12)}`
  const autoMentionAttachments = slashMode ? [] : await resolveMentionAttachments(content)
  const attachments = [...pendingAttachments.value, ...autoMentionAttachments].filter(
    (attachment, index, list) => list.findIndex((item) => item.path === attachment.path) === index,
  )
  const unsupportedAttachments = findUnsupportedAttachments(attachments)
  if (unsupportedAttachments.length) {
    const modelLabel = currentModelBinding.value?.displayName || '当前模型'
    message.warning(`${modelLabel} 不支持图片输入，请移除图片附件或切换到支持图片的模型`)
    return
  }
  if (!content && attachments.length === 0) return
  beginRemoteReplyPerf(sessionKey, content.length)
  sending.value = true
  closeSlashSuggestions()
  closeHashSuggestions()
  closeMentionSuggestions()
  const previousModelFullName = currentModelFullName.value
  try {
    if (slashSelectedModel) {
      // Persist the selection before awaiting the slash command response so quick route switches
      // cannot remount the collaborate panel with a stale workspace-level model preference.
      currentModelFullName.value = slashSelectedModel
      persistPreferredRemoteModel(slashSelectedModel)
    }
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
      message: content || '（发送了附件）',
      model: slashMode ? null : currentModelFullName.value,
      attachments,
    })
    composer.value = ''
    pendingAttachments.value = []
    setCurrentSessionKeySilently(result.sessionKey)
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
        content: content || '（发送了附件）',
        attachments,
      }),
    )
    beginReplyWait(result.messageId)
    void loadRemoteSessions().catch(() => {})
    if (hasReplyAfterPending()) {
      finishReplyWait()
    }
  } catch (error) {
    if (slashSelectedModel) {
      currentModelFullName.value = previousModelFullName
      persistPreferredRemoteModel(previousModelFullName)
    }
    finishReplyWait()
    message.error(error instanceof Error ? error.message : '发送失败')
  } finally {
    sending.value = false
  }
}

function startNewSession() {
  finishReplyWait()
  remoteReplyPerfTrace = null
  setCurrentSessionKeySilently('')
  chatMessages.value = []
  loadedMessageSessionKey.value = ''
  liveRemoteReply.value = ''
  activeStreamSessionKey.value = ''
  streamStatus.value = 'idle'
  desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
  syncSelectedSession()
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
  attachmentPreview.value = {
    visible: false,
    loading: false,
    error: '',
    attachment: null,
    content: null,
    kind: null,
  }
}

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

=======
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
  const localPaths = await extractDroppedLocalPaths(event)
  if (!localPaths.length) {
    message.warning('当前只支持拖入本地文件，文件夹请先展开后拖入具体文件')
    return
  }
  await uploadLocalPaths(localPaths)
}

async function resolveMentionAttachments(text: string) {
  const paths = extractMentionedRemotePaths(text)
  if (!paths.length || !props.workspace.remoteInstanceId) return []

  const attachments: Array<{
    type: 'image' | 'file'
    name: string
    path: string
    size: number
    mimeType?: string | null
  }> = []

  for (const path of paths) {
    const slashIndex = path.lastIndexOf('/')
    const directory = slashIndex >= 0 ? path.slice(0, slashIndex) : ''
    const targetName = slashIndex >= 0 ? path.slice(slashIndex + 1) : path
    if (!targetName) continue

    try {
      const entries = await ensureMentionDirectoryEntries(directory)
      const entry = entries.find((item) => item.relativePath === path || item.name === targetName)
      if (!entry || entry.isDir) continue
      attachments.push({
        type: 'file',
        name: entry.name,
        path: entry.relativePath,
        size: entry.size,
      })
    } catch {
      // Ignore unresolved mention paths so free text remains usable.
    }
  }

  return attachments
}

async function loadRemoteSessions() {
  remoteSessions.value = await desktopApi.cloud.listChatSessions(
    props.workspace.remoteInstanceId || '',
  )
  localSessions.value = (await desktopApi.sessions.list(props.workspace.workspaceId)).filter(
    (item) => item.backendSessionKey,
  )

  const restoredKey = resolveRemoteSessionKey(props.initialSessionId || null, localSessions.value)
  const currentExists = remoteSessions.value.some((item) => item.sessionKey === currentSessionKey.value)
  if (!currentExists) {
    setCurrentSessionKeySilently(
      (restoredKey && remoteSessions.value.some((item) => item.sessionKey === restoredKey)
        ? restoredKey
        : remoteSessions.value[0]?.sessionKey) || '',
    )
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
    const rememberedModel =
      props.initialModelFullName &&
      remoteInstanceModels.value.some((item) => item.fullName === props.initialModelFullName)
        ? props.initialModelFullName
        : null
    const fallbackModel =
      rememberedModel ||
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

async function refresh() {
  const shouldBlock = !remoteSessions.value.length && !chatMessages.value.length && !liveRemoteReply.value
  if (shouldBlock) {
    loading.value = true
  } else {
    refreshing.value = true
  }
  try {
    cloudSession.value = await desktopApi.cloud.getSession()
    if (cloudSession.value.loggedIn && props.workspace.remoteInstanceId) {
      await Promise.all([
        loadRemoteSessions(),
        loadRemoteInstanceModels(),
      ])
      if (currentSessionKey.value) {
        await loadRemoteMessages()
      } else {
        chatMessages.value = []
      }
    } else {
      remoteInstanceModels.value = []
      currentModelFullName.value = null
      remoteModelError.value = ''
      syncSelectedSession()
    }
  } finally {
    loading.value = false
    refreshing.value = false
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
  const slashMode = content.startsWith('/')
  const slashSelectedModel = slashMode ? resolveSlashModelSelection(content) : null
  if (slashMode && pendingAttachments.value.length) {
    message.warning('Slash 命令不能和附件一起发送，请先移除附件')
    return
  }
  const autoMentionAttachments = slashMode ? [] : await resolveMentionAttachments(content)
  const attachments = [...pendingAttachments.value, ...autoMentionAttachments].filter(
    (attachment, index, list) => list.findIndex((item) => item.path === attachment.path) === index,
  )
  if (!content && attachments.length === 0) return
  sending.value = true
  closeSlashSuggestions()
  closeMentionSuggestions()
  try {
    const sessionKey = currentSessionKey.value || `session-${crypto.randomUUID().slice(0, 12)}`
    if (!currentSessionKey.value) {
      setCurrentSessionKeySilently(sessionKey)
    }
    await startStream(sessionKey)
    const result = await desktopApi.cloud.sendChatMessage({
      instanceId: props.workspace.remoteInstanceId,
      sessionKey,
      message: content || '（发送了附件）',
      model: slashMode ? null : currentModelFullName.value,
      attachments,
    })
    composer.value = ''
    pendingAttachments.value = []
    if (slashSelectedModel) {
      currentModelFullName.value = slashSelectedModel
    }
    setCurrentSessionKeySilently(result.sessionKey)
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
  setCurrentSessionKeySilently('')
  chatMessages.value = []
  liveRemoteReply.value = ''
  streamStatus.value = 'idle'
  syncSelectedSession()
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

>>>>>>> main
function removeAttachment(targetPath: string) {
  pendingAttachments.value = pendingAttachments.value.filter((item) => item.path !== targetPath)
}

function cancelInlineRename() {
  editingSessionKey.value = ''
  editingSessionTitle.value = ''
}

function openDeleteSession(sessionKey: string) {
  currentSessionKey.value = sessionKey
  deleteSessionVisible.value = true
}

function startInlineRename(session: {
  sessionKey: string
  title: string | null
  firstMessage: string | null
}) {
  if (session.sessionKey !== currentSessionKey.value) return
  editingSessionKey.value = session.sessionKey
  editingSessionTitle.value = getSessionDisplayTitle(session)
  nextTick(() => {
    const input = document.querySelector<HTMLInputElement>('[data-inline-session-rename="true"]')
    input?.focus()
    input?.select()
  })
}

async function submitInlineRename() {
  if (!props.workspace.remoteInstanceId || !editingSessionKey.value) return
  const sessionKey = editingSessionKey.value
  const title = editingSessionTitle.value.trim()
  const session = remoteSessions.value.find((item) => item.sessionKey === sessionKey)
  if (!session) {
    cancelInlineRename()
    return
  }
  if (!title || title === getSessionDisplayTitle(session)) {
    cancelInlineRename()
    return
  }
  renamingSession.value = true
  try {
    await desktopApi.cloud.renameChatSession(
      props.workspace.remoteInstanceId,
      sessionKey,
      title,
    )
    await loadRemoteSessions()
    cancelInlineRename()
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
<<<<<<< HEAD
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
    streamStatus.value = 'connected'
    markRemoteReplyFirstToken()
    liveRemoteReply.value += String(
      event.payload.delta || event.payload.content || event.payload.text || '',
    )
    scrollToBottom()
    return
  }
=======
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
>>>>>>> main
  if (event.type === 'message') {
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
    completeRemoteReplyPerf('reply.completed', {
      source: 'stream',
      assistantChars: content.length,
      assistantAttachmentCount: attachments.length,
    })
    liveRemoteReply.value = ''
<<<<<<< HEAD
    streamStatus.value = 'connected'
    if (hasReplyAfterPending()) {
      finishReplyWait()
    }
    void loadRemoteMessages().catch(() => {})
    void loadRemoteSessions().catch(() => {})
=======
    streamStatus.value = 'idle'
    loadRemoteMessages()
      .then(() => {
        if (hasReplyAfterPending()) {
          finishReplyWait()
        }
      })
      .catch(() => {})
    loadRemoteSessions().catch(() => {})
>>>>>>> main
    return
  }
  if (event.type === 'error') {
    streamStatus.value = 'error'
<<<<<<< HEAD
    completeRemoteReplyPerf('reply.error', {
      source: 'stream',
      error: String(event.payload.message || 'remote_stream_error'),
    })
=======
>>>>>>> main
    finishReplyWait()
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
  () => composer.value,
  () => {
    scheduleComposerSuggestionRefresh()
  },
)

watch(
  () => currentSessionKey.value,
  (sessionKey) => {
    if (ignoreNextSessionWatch) {
      ignoreNextSessionWatch = false
      syncSelectedSession()
      if (!sessionKey) {
        finishReplyWait()
        chatMessages.value = []
<<<<<<< HEAD
        loadedMessageSessionKey.value = ''
=======
>>>>>>> main
        liveRemoteReply.value = ''
        streamStatus.value = 'idle'
        desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
      }
      return
    }
    syncSelectedSession()
    if (editingSessionKey.value && editingSessionKey.value !== sessionKey) {
      cancelInlineRename()
    }
    if (pendingReplySessionKey.value && sessionKey !== pendingReplySessionKey.value) {
      finishReplyWait()
    }
    if (!sessionKey) {
      finishReplyWait()
      chatMessages.value = []
      loadedMessageSessionKey.value = ''
      liveRemoteReply.value = ''
      streamStatus.value = 'idle'
      desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
      return
    }
<<<<<<< HEAD
    if (loadedMessageSessionKey.value && loadedMessageSessionKey.value !== sessionKey) {
      chatMessages.value = []
      loadedMessageSessionKey.value = ''
    }
    liveRemoteReply.value = ''
=======
>>>>>>> main
    desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
    streamStatus.value = 'idle'
    loadRemoteMessages().catch(() => {})
  },
)

watch(
  () => currentModelFullName.value,
  (modelFullName) => {
    emit('model-changed', modelFullName || null)
  },
)

watch(
  () => props.workspace.workspaceId,
  () => {
    setCurrentSessionKeySilently('')
    remoteSessions.value = []
    localSessions.value = []
    chatMessages.value = []
<<<<<<< HEAD
    loadedMessageSessionKey.value = ''
=======
>>>>>>> main
    currentModelFullName.value = null
    remoteInstanceModels.value = []
    remoteModelError.value = ''
    pendingAttachments.value = []
    resetDropzone()
    mentionDirectoryCache.clear()
    closeSlashSuggestions()
<<<<<<< HEAD
    closeHashSuggestions()
=======
>>>>>>> main
    closeMentionSuggestions()
    liveRemoteReply.value = ''
    composer.value = ''
    finishReplyWait()
    streamStatus.value = 'idle'
    desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
    hydrateFromLocalCache()
      .catch(() => {})
      .finally(() => {
        refresh().catch(() => {})
      })
<<<<<<< HEAD
  },
  { immediate: true },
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
  unsubscribeCloud = desktopApi.cloud.onEvent(handleCloudEvent)
  window.addEventListener('pointermove', handleCollaborateResizeMove)
  window.addEventListener('pointerup', finishCollaborateResize)
  window.addEventListener('pointercancel', finishCollaborateResize)
  window.addEventListener('blur', finishCollaborateResize)
  window.addEventListener('resize', handleCollaborateViewportResize)
  syncCollaborateSidebarWidth(context.workspaceState.value?.collaborateSidebarWidth)
})

=======
  },
  { immediate: true },
)

onMounted(() => {
  unsubscribeCloud = desktopApi.cloud.onEvent(handleCloudEvent)
})

>>>>>>> main
onBeforeUnmount(() => {
  unsubscribeCloud?.()
  clearReplyTimers()
  resetDropzone()
  mentionDirectoryCache.clear()
<<<<<<< HEAD
  closeHashSuggestions()
=======
>>>>>>> main
  desktopApi.cloud.stopChatStream(streamChannelId).catch(() => {})
  window.removeEventListener('pointermove', handleCollaborateResizeMove)
  window.removeEventListener('pointerup', finishCollaborateResize)
  window.removeEventListener('pointercancel', finishCollaborateResize)
  window.removeEventListener('blur', finishCollaborateResize)
  window.removeEventListener('resize', handleCollaborateViewportResize)
  setResizeCursor(false)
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
        </div>
      </div>
      <div class="flex shrink-0 items-center">
        <NTooltip trigger="hover">
          <template #trigger>
            <NButton
              size="small"
              quaternary
              circle
              :disabled="!currentSessionKey"
              title="导出交接"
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

    <NAlert v-if="!cloudSession?.loggedIn" type="warning" class="m-4 mb-0">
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
<<<<<<< HEAD

    <div
      ref="collaborateSplitRef"
      class="flex min-h-0 flex-1 overflow-hidden"
    >
      <div
        class="flex shrink-0 flex-col bg-[rgba(246,241,234,0.65)]"
        :style="{ width: `${collaborateSidebarWidth}px` }"
      >
=======

    <div class="flex min-h-0 flex-1 overflow-hidden">
      <div class="flex w-[220px] shrink-0 flex-col border-r border-[var(--desktop-border)] bg-[rgba(246,241,234,0.65)]">
>>>>>>> main
        <div class="flex items-center justify-between px-3 py-3">
          <div class="text-xs font-medium uppercase tracking-[0.22em] text-[var(--desktop-soft)]">会话</div>
        </div>
        <div class="desktop-scrollbar flex-1 overflow-y-auto px-2 pb-2">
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
            @dblclick="startInlineRename(session)"
          >
            <div class="flex items-start gap-2">
              <input
                v-if="editingSessionKey === session.sessionKey"
                v-model="editingSessionTitle"
                type="text"
                data-inline-session-rename="true"
                class="min-w-0 flex-1 rounded-lg border border-[var(--desktop-border-strong)] bg-white px-2 py-1 text-[13px] font-medium text-[var(--desktop-text)] outline-none"
                :disabled="renamingSession"
                @click.stop
                @dblclick.stop
                @keydown.enter.prevent="submitInlineRename"
                @keydown.esc.prevent="cancelInlineRename"
                @blur="submitInlineRename"
              />
              <div
                v-else
                class="min-w-0 flex-1 truncate font-medium text-[var(--desktop-text)]"
              >
                {{ getSessionDisplayTitle(session) }}
              </div>
              <button
                v-if="session.sessionKey === currentSessionKey"
                type="button"
                class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-[var(--desktop-soft)] transition hover:bg-rose-50 hover:text-rose-600"
                title="删除会话"
                @click.stop="openDeleteSession(session.sessionKey)"
              >
                <DesktopIcon name="trash" :size="14" />
              </button>
            </div>
            <div class="mt-1 text-xs text-[var(--desktop-soft)]">
              {{ session.messageCount }} 条 · {{ formatTime(session.lastMessageAt) }}
            </div>
          </div>
          <NEmpty v-if="!remoteSessions.length && !loading" size="small" description="暂无远程会话" />
        </div>
        <div class="flex items-center gap-1 border-t border-[var(--desktop-border)] px-3 py-2">
          <NTooltip trigger="hover">
            <template #trigger>
              <NButton
                size="small"
                quaternary
                circle
                :disabled="!cloudSession?.loggedIn"
                title="新建会话"
                @click="startNewSession"
              >
                <template #icon>
                  <DesktopIcon name="plus" :size="14" />
                </template>
              </NButton>
            </template>
            新建会话
          </NTooltip>
          <NTooltip trigger="hover">
            <template #trigger>
              <NButton
                size="small"
                quaternary
                circle
                :disabled="!cloudSession?.loggedIn"
                :loading="refreshing || loading"
                title="刷新会话"
                @click="refresh"
              >
                <template #icon>
                  <DesktopIcon name="refresh" :size="14" />
                </template>
              </NButton>
            </template>
            刷新会话
          </NTooltip>
        </div>
      </div>

<<<<<<< HEAD
      <div
        class="group relative w-3 shrink-0 cursor-col-resize touch-none select-none"
        :class="resizingCollaborateSidebar ? 'bg-[rgba(36,31,28,0.04)]' : ''"
        role="separator"
        aria-orientation="vertical"
        tabindex="0"
        @pointerdown="startCollaborateResize"
        @dblclick="resetCollaborateSidebarWidth"
        @keydown.left.prevent="nudgeCollaborateSidebarWidth(-16)"
        @keydown.right.prevent="nudgeCollaborateSidebarWidth(16)"
      >
        <div
          class="absolute inset-y-0 left-1/2 w-px -translate-x-1/2 rounded-full transition"
          :class="
            resizingCollaborateSidebar
              ? 'bg-[rgba(36,31,28,0.4)]'
              : 'bg-[var(--desktop-border)] group-hover:bg-[rgba(36,31,28,0.32)]'
          "
        />
      </div>

=======
>>>>>>> main
      <div class="flex min-h-0 flex-1 flex-col overflow-hidden">
        <div ref="messageViewportRef" class="desktop-scrollbar flex-1 overflow-y-auto px-4 py-4">
          <NSpin :show="loading">
            <NEmpty
              v-if="!chatMessages.length && !liveRemoteReply"
<<<<<<< HEAD
              description="发送一条消息开始远程协作"
              class="mt-10"
            />
=======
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
        </div>

        <div
          class="relative border-t border-[var(--desktop-border)] px-4 py-3"
          @dragenter="handleComposerDragEnter"
          @dragover="handleComposerDragOver"
          @dragleave="handleComposerDragLeave"
          @drop="handleComposerDrop"
        >
          <div
            v-if="dropzoneActive"
            class="pointer-events-none absolute inset-3 z-20 flex items-center justify-center rounded-[24px] border-2 border-dashed border-[rgba(90,164,105,0.55)] bg-[rgba(90,164,105,0.12)] text-sm font-medium text-[var(--desktop-text)] backdrop-blur-sm"
          >
            拖动到这里即可上传本地文件
          </div>
          <NAlert v-if="remoteModelError" type="warning" class="mb-3">
            {{ remoteModelError }}
          </NAlert>
          <NAlert
            v-else-if="cloudSession?.loggedIn && !loadingModels && !modelOptions.length"
            type="warning"
            class="mb-3"
          >
            这台远程实例还没有绑定模型，当前聊天将回退到服务端默认模型。
          </NAlert>
          <div v-if="pendingAttachments.length" class="mb-3 flex flex-wrap gap-2">
            <NTag
              v-for="attachment in pendingAttachments"
              :key="attachment.path"
              closable
              @close="removeAttachment(attachment.path)"
            >
              {{ attachment.name }}
            </NTag>
          </div>
          <div ref="composerFieldRef" class="relative">
>>>>>>> main
            <div
              v-if="slashOpen"
              class="absolute bottom-[calc(100%+10px)] left-0 right-0 z-20 overflow-hidden rounded-[20px] border border-[var(--desktop-border)] bg-white/95 shadow-[0_18px_48px_rgba(25,29,35,0.16)] backdrop-blur"
            >
<<<<<<< HEAD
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
                    @click="void handleAttachmentClick(attachment)"
                  >
                    <div class="flex items-center justify-between gap-3">
                      <div class="min-w-0 flex-1">
                        <div class="truncate font-medium">{{ attachment.name }}</div>
                        <div class="mt-1 truncate opacity-70">{{ attachment.path }}</div>
                      </div>
                      <NTag
                        size="small"
                        :bordered="false"
                        :type="inferAttachmentPreviewKind(attachment) ? 'info' : 'default'"
                      >
                        {{ inferAttachmentPreviewKind(attachment) === 'pdf' ? 'PDF' : inferAttachmentPreviewKind(attachment) === 'image' ? '图片' : '文件' }}
                      </NTag>
                    </div>
                    <div class="mt-2 opacity-60">{{ getAttachmentActionLabel(attachment) }}</div>
                  </button>
=======
              <div class="flex items-center justify-between border-b border-[var(--desktop-border)] px-3 py-2">
                <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                  Slash Commands
                </div>
                <div class="text-xs text-[var(--desktop-soft)]">
                  {{ slashScope === 'model' ? '当前实例模型' : '当前远程实例' }}
>>>>>>> main
                </div>
              </div>
<<<<<<< HEAD
            </div>
            <div v-if="liveRemoteReply" class="mb-4">
              <div class="max-w-[88%] rounded-2xl border border-emerald-200 bg-emerald-50 px-3 py-3 text-sm text-[var(--desktop-text)] sm:max-w-[78%]">
                <div class="prose prose-sm max-w-none" v-html="renderMarkdown(liveRemoteReply)" />
              </div>
            </div>
            <div ref="messageEndRef" class="h-px w-full" />
          </NSpin>
        </div>

        <div
          class="relative border-t border-[var(--desktop-border)] px-4 py-3"
          @dragenter="handleComposerDragEnter"
          @dragover="handleComposerDragOver"
          @dragleave="handleComposerDragLeave"
          @drop="handleComposerDrop"
        >
          <div
            v-if="dropzoneActive"
            class="pointer-events-none absolute inset-3 z-20 flex items-center justify-center rounded-[24px] border-2 border-dashed border-[rgba(90,164,105,0.55)] bg-[rgba(90,164,105,0.12)] text-sm font-medium text-[var(--desktop-text)] backdrop-blur-sm"
          >
            拖动到这里即可上传本地文件
          </div>
          <NAlert v-if="remoteModelError" type="warning" class="mb-3">
            {{ remoteModelError }}
          </NAlert>
          <NAlert
            v-else-if="cloudSession?.loggedIn && !loadingModels && !modelOptions.length"
            type="warning"
            class="mb-3"
          >
            这台远程实例还没有绑定模型，当前聊天将回退到服务端默认模型。
          </NAlert>
          <div v-if="pendingAttachments.length" class="mb-3 flex flex-wrap gap-2">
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
              class="absolute bottom-[calc(100%+10px)] left-0 right-0 z-20 overflow-hidden rounded-[20px] border border-[var(--desktop-border)] bg-white/95 shadow-[0_18px_48px_rgba(25,29,35,0.16)] backdrop-blur"
            >
              <div class="flex items-center justify-between border-b border-[var(--desktop-border)] px-3 py-2">
                <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                  Slash Commands
                </div>
                <div class="text-xs text-[var(--desktop-soft)]">
                  {{ slashScope === 'model' ? '当前实例模型' : '当前远程实例' }}
                </div>
              </div>

=======

>>>>>>> main
              <div
                v-if="slashSuggestions.length"
                ref="slashListRef"
                class="desktop-scrollbar max-h-64 overflow-y-auto p-2"
              >
                <button
                  v-for="(suggestion, index) in slashSuggestions"
                  :key="suggestion.key"
                  type="button"
                  class="flex w-full items-start gap-3 rounded-2xl px-3 py-2 text-left transition"
                  :class="
                    index === slashHighlightedIndex
                      ? 'bg-[rgba(90,164,105,0.12)] text-[var(--desktop-text)]'
                      : 'text-[var(--desktop-text)] hover:bg-[rgba(36,31,28,0.05)]'
                  "
                  :data-slash-option-index="index"
                  @mousedown.prevent
                  @click="
                    applySlashSuggestion(suggestion, {
                      browseChildren: Boolean(suggestion.hasChildren),
                    })
                  "
                >
                  <div class="min-w-0 flex-1">
                    <div class="flex items-center gap-2">
                      <div class="truncate text-sm font-medium">
                        {{ suggestion.label }}
                      </div>
                      <NTag v-if="suggestion.badge" size="small" :bordered="false" type="info">
                        {{ suggestion.badge }}
                      </NTag>
                    </div>
                    <div class="mt-1 text-xs text-[var(--desktop-soft)]">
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

              <div class="border-t border-[var(--desktop-border)] px-3 py-2 text-[11px] text-[var(--desktop-soft)]">
                命令会直接发送到当前远程实例。上下键选择，Enter 或 Tab 插入，右方向键可展开模型命令。
              </div>
            </div>

            <div
<<<<<<< HEAD
              v-if="hashOpen"
              class="absolute bottom-[calc(100%+10px)] left-0 right-0 z-20 overflow-hidden rounded-[20px] border border-[var(--desktop-border)] bg-white/95 shadow-[0_18px_48px_rgba(25,29,35,0.16)] backdrop-blur"
            >
              <div class="flex items-center justify-between border-b border-[var(--desktop-border)] px-3 py-2">
                <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                  Open Workspace File
                </div>
                <div class="text-xs text-[var(--desktop-soft)]">{{ hashDirectoryLabel }}</div>
              </div>

              <div v-if="hashLoading" class="px-3 py-3 text-sm text-[var(--desktop-muted)]">
                正在加载可编辑文件...
              </div>
              <div v-else-if="hashError" class="px-3 py-3 text-sm text-rose-600">
                {{ hashError }}
              </div>
              <div
                v-else-if="hashSuggestions.length"
                ref="hashListRef"
                class="desktop-scrollbar max-h-64 overflow-y-auto p-2"
              >
                <button
                  v-for="(suggestion, index) in hashSuggestions"
                  :key="suggestion.key"
                  type="button"
                  class="flex w-full items-start gap-3 rounded-2xl px-3 py-2 text-left transition"
                  :class="
                    index === hashHighlightedIndex
                      ? 'bg-[rgba(90,164,105,0.12)] text-[var(--desktop-text)]'
                      : 'text-[var(--desktop-text)] hover:bg-[rgba(36,31,28,0.05)]'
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
                        ? 'bg-sky-100 text-sky-700'
                        : 'bg-amber-100 text-amber-700'
                    "
                  >
                    {{ suggestion.isDir ? '目录' : '编辑' }}
                  </div>
                  <div class="min-w-0 flex-1">
                    <div class="truncate text-sm font-medium">
                      {{ suggestion.isDir ? `${suggestion.name}/` : suggestion.name }}
                    </div>
                    <div class="truncate text-xs text-[var(--desktop-soft)]">
                      {{ suggestion.path }}
                    </div>
                  </div>
                </button>
              </div>
              <div v-else class="px-3 py-3 text-sm text-[var(--desktop-muted)]">
                当前目录下没有匹配项
              </div>

              <div class="border-t border-[var(--desktop-border)] px-3 py-2 text-[11px] text-[var(--desktop-soft)]">
                输入 # 或 #{} 打开文件。上下键选择，Enter 或 Tab 打开，目录支持右键继续展开下一级
              </div>
            </div>

            <div
=======
>>>>>>> main
              v-if="mentionOpen"
              class="absolute bottom-[calc(100%+10px)] left-0 right-0 z-20 overflow-hidden rounded-[20px] border border-[var(--desktop-border)] bg-white/95 shadow-[0_18px_48px_rgba(25,29,35,0.16)] backdrop-blur"
            >
              <div class="flex items-center justify-between border-b border-[var(--desktop-border)] px-3 py-2">
                <div class="text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-soft)]">
                  Workspace Files
                </div>
                <div class="text-xs text-[var(--desktop-soft)]">{{ mentionDirectoryLabel }}</div>
              </div>

              <div v-if="mentionLoading" class="px-3 py-3 text-sm text-[var(--desktop-muted)]">
                正在加载文件建议...
              </div>
              <div v-else-if="mentionError" class="px-3 py-3 text-sm text-rose-600">
                {{ mentionError }}
              </div>
              <div
                v-else-if="mentionSuggestions.length"
                ref="mentionListRef"
                class="desktop-scrollbar max-h-64 overflow-y-auto p-2"
              >
                <button
                  v-for="(suggestion, index) in mentionSuggestions"
                  :key="suggestion.key"
                  type="button"
                  class="flex w-full items-start gap-3 rounded-2xl px-3 py-2 text-left transition"
                  :class="
                    index === mentionHighlightedIndex
                      ? 'bg-[rgba(90,164,105,0.12)] text-[var(--desktop-text)]'
                      : 'text-[var(--desktop-text)] hover:bg-[rgba(36,31,28,0.05)]'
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
                        ? 'bg-sky-100 text-sky-700'
                        : 'bg-emerald-100 text-emerald-700'
                    "
                  >
                    {{ suggestion.isDir ? '目录' : '文件' }}
                  </div>
                  <div class="min-w-0 flex-1">
                    <div class="truncate text-sm font-medium">
                      {{ suggestion.isDir ? `${suggestion.name}/` : suggestion.name }}
                    </div>
                    <div class="truncate text-xs text-[var(--desktop-soft)]">
                      {{ suggestion.path }}
                    </div>
                  </div>
                </button>
              </div>
              <div v-else class="px-3 py-3 text-sm text-[var(--desktop-muted)]">
                当前目录下没有匹配项
              </div>

              <div class="border-t border-[var(--desktop-border)] px-3 py-2 text-[11px] text-[var(--desktop-soft)]">
                上下键选择，Enter 或 Tab 插入，目录支持右键继续展开下一级
              </div>
            </div>

            <NInput
              v-model:value="composer"
              type="textarea"
              :autosize="{ minRows: 2, maxRows: 5 }"
<<<<<<< HEAD
              placeholder="输入消息。支持 / OpenClaw 命令、# 打开工作区文件、@ 工作区文件、上传本地文件、直接粘贴图片，或拖入文件。"
=======
              placeholder="输入消息。支持 / OpenClaw 命令、@ 工作区文件、上传本地文件，或直接拖入文件。"
>>>>>>> main
              @keydown="handleComposerKeydown"
              @keyup="handleComposerCursorChange"
              @click="handleComposerCursorChange"
              @mouseup="handleComposerCursorChange"
              @focus="handleComposerCursorChange"
            />
          </div>
          <div class="mt-3 flex flex-wrap items-center gap-2">
<<<<<<< HEAD
=======
            <NSelect
              v-model:value="currentModelFullName"
              :options="modelOptions"
              :loading="loadingModels"
              :disabled="!modelOptions.length"
              size="small"
              filterable
              class="min-w-[220px] flex-1 sm:max-w-[320px] sm:flex-none"
              placeholder="选择聊天模型"
            />
>>>>>>> main
            <NButton
              size="small"
              quaternary
              circle
              :loading="uploading"
              :disabled="!cloudSession?.loggedIn"
              title="上传本地文件"
              @click="uploadLocalFiles"
            >
              <template #icon>
<<<<<<< HEAD
                <DesktopIcon name="paperclip" :size="15" />
=======
                <DesktopIcon name="upload" :size="15" />
>>>>>>> main
              </template>
            </NButton>
            <div v-if="composerStatusText" class="min-w-[160px] flex-1 text-xs text-[var(--desktop-soft)]">
              {{ composerStatusText }}
            </div>
            <div v-else class="flex-1" />
            <NTag v-if="slashCommandNotice" size="small" :bordered="false" type="info">
              {{ slashCommandNotice }}
            </NTag>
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
<<<<<<< HEAD

    <DesktopConfirmModal
      v-model:show="deleteSessionVisible"
      title="删除远程会话"
      message="删除后将移除当前远程会话索引，无法在桌面端继续恢复。"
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
          <span class="truncate text-sm font-semibold text-[var(--desktop-text)]">
            {{ attachmentPreview.attachment?.name || '附件预览' }}
          </span>
          <NTag v-if="attachmentPreview.kind" size="small" :bordered="false" type="info">
            {{ attachmentPreview.kind === 'pdf' ? 'PDF 阅读器' : '图片预览' }}
          </NTag>
        </div>
      </template>

      <div class="desktop-collab-preview-shell">
        <div class="mb-3 flex items-center justify-between gap-3 text-xs text-[var(--desktop-soft)]">
          <span class="truncate">{{ attachmentPreview.attachment?.path || '' }}</span>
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
            v-else-if="attachmentPreview.kind === 'pdf' && attachmentPreview.content?.dataUrl"
            class="overflow-hidden rounded-[24px] border border-[var(--desktop-border)] bg-white"
          >
            <iframe
              :src="attachmentPreview.content.dataUrl"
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
</style>
=======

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
>>>>>>> main
