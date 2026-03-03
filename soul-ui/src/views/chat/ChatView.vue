<script setup lang="ts">
import { ref, onMounted, onUnmounted, nextTick, watch, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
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
  useMessage,
} from 'naive-ui'
import { Marked } from 'marked'
import { markedHighlight } from 'marked-highlight'
import hljs from 'highlight.js'
import { sendChatMessage, listChatMessages, listChatSessions, openChatStream } from '../../api/chat'
import { getOpenClawInstance } from '../../api/openclaw'
import type {
  ChatMessageResponse,
  ChatSessionResponse,
  OpenClawInstanceResponse,
} from '../../types'
import { formatDate } from '../../utils/format'
import { useResponsive } from '../../composables/useResponsive'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const { isMobile, isTablet } = useResponsive()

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

const instanceId = route.params.instanceId as string
const instance = ref<OpenClawInstanceResponse | null>(null)
const messages = ref<ChatMessageResponse[]>([])
const sessions = ref<ChatSessionResponse[]>([])
const currentSessionKey = ref<string | null>(null)
const inputText = ref('')
const sending = ref(false)
const loading = ref(true)
const scrollbarRef = ref<InstanceType<typeof NScrollbar> | null>(null)
const waitingReply = ref(false)
const streamingBubble = ref('')

// 响应式 Drawer 控制
const showSessionDrawer = ref(false)

let sseCleanup: (() => void) | null = null

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: 'OpenClaw 实例', path: '/openclaw' },
  { label: instance.value?.name ?? '...', path: `/openclaw/${instanceId}` },
  { label: '聊天' },
])

// 是否显示侧边栏（非窄屏）
const showSidebar = computed(() => !isMobile.value && !isTablet.value)

function renderMarkdown(content: string): string {
  try {
    return marked.parse(content) as string
  } catch {
    return content
  }
}

function scrollToBottom() {
  nextTick(() => {
    scrollbarRef.value?.scrollTo({ top: 999999, behavior: 'smooth' })
  })
}

async function loadInstance() {
  try {
    instance.value = await getOpenClawInstance(instanceId)
  } catch {
    message.error('加载实例信息失败')
  }
}

async function loadSessions() {
  try {
    sessions.value = await listChatSessions({ instance_id: instanceId })
    const first = sessions.value[0]
    if (first && !currentSessionKey.value) {
      currentSessionKey.value = first.session_key
    }
  } catch {
    // ignore
  }
}

async function loadMessages() {
  if (!currentSessionKey.value) return
  try {
    messages.value = await listChatMessages({
      instance_id: instanceId,
      session_key: currentSessionKey.value,
      limit: 100,
    })
    scrollToBottom()
  } catch {
    // ignore
  }
}

function startSSE(sessionKey: string) {
  if (sseCleanup) {
    sseCleanup()
    sseCleanup = null
  }
  streamingBubble.value = ''
  sseCleanup = openChatStream(instanceId, sessionKey, {
    onConnected() {
      streamingBubble.value = ''
      // Load full history on (re)connect
      loadMessages()
    },
    onToken(delta) {
      streamingBubble.value += delta
      scrollToBottom()
    },
    onMessage(content) {
      messages.value.push({
        id: `sse-${Date.now()}`,
        instance_id: instanceId,
        session_key: sessionKey,
        role: 'assistant',
        content,
        metadata_json: null,
        run_id: null,
        parent_message_id: null,
        created_at: new Date().toISOString(),
      })
      streamingBubble.value = ''
      waitingReply.value = false
      scrollToBottom()
    },
    onError(msg) {
      // Only show non-abort errors
      if (msg && msg !== 'AbortError') {
        message.warning(`SSE: ${msg}`)
      }
      waitingReply.value = false
      streamingBubble.value = ''
    },
  })
}

async function handleSend() {
  const text = inputText.value.trim()
  if (!text) return

  sending.value = true
  try {
    const result = await sendChatMessage({
      instance_id: instanceId,
      message: text,
      session_key: currentSessionKey.value || undefined,
    })
    inputText.value = ''

    if (!currentSessionKey.value) {
      currentSessionKey.value = result.session_key
      const newSession: ChatSessionResponse = {
        session_key: result.session_key,
        instance_id: instanceId,
        message_count: 1,
        last_message_at: new Date().toISOString(),
      }
      sessions.value = [newSession, ...sessions.value]
      startSSE(result.session_key)
    }

    messages.value.push({
      id: result.message_id,
      instance_id: instanceId,
      session_key: result.session_key,
      role: 'user',
      content: text,
      metadata_json: null,
      run_id: null,
      parent_message_id: null,
      created_at: new Date().toISOString(),
    })
    scrollToBottom()
    waitingReply.value = true
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '发送失败')
  } finally {
    sending.value = false
  }
}

function handleNewSession() {
  currentSessionKey.value = null
  messages.value = []
  if (sseCleanup) {
    sseCleanup()
    sseCleanup = null
  }
  streamingBubble.value = ''
  showSessionDrawer.value = false
}

function selectSession(key: string) {
  currentSessionKey.value = key
  showSessionDrawer.value = false
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}

onMounted(async () => {
  loading.value = true
  await loadInstance()
  await loadSessions()
  if (currentSessionKey.value) {
    await loadMessages()
    startSSE(currentSessionKey.value)
  }
  loading.value = false
})

onUnmounted(() => {
  if (sseCleanup) sseCleanup()
})

watch(currentSessionKey, (key) => {
  if (key) {
    loadMessages()
    startSSE(key)
  }
})
</script>

<template>
  <div class="flex h-full flex-col space-y-3">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div class="flex flex-1 gap-4 overflow-hidden" style="min-height: 0">
      <!-- Session sidebar - 桌面端显示 -->
      <div v-if="showSidebar" class="flex w-56 shrink-0 flex-col rounded-lg border bg-white">
        <div class="flex items-center justify-between border-b px-3 py-2">
          <span class="text-sm font-medium text-gray-600">会话</span>
          <NButton size="tiny" @click="handleNewSession">新建</NButton>
        </div>
        <div class="flex-1 overflow-auto">
          <div
            v-for="s in sessions"
            :key="s.session_key"
            class="cursor-pointer border-b px-3 py-2 text-sm transition hover:bg-gray-50"
            :class="{ 'bg-blue-50': s.session_key === currentSessionKey }"
            @click="selectSession(s.session_key)"
          >
            <div class="truncate font-medium text-gray-700">
              {{ s.session_key }}
            </div>
            <div class="mt-0.5 text-xs text-gray-400">
              {{ s.message_count }} 条 · {{ s.last_message_at ? formatDate(s.last_message_at) : '' }}
            </div>
          </div>
          <NEmpty
            v-if="sessions.length === 0 && !loading"
            size="small"
            description="暂无会话"
            class="mt-8"
          />
        </div>
      </div>

      <!-- Chat panel -->
      <div class="flex flex-1 flex-col rounded-lg border bg-white">
        <!-- Header -->
        <div class="flex items-center justify-between border-b px-4 py-2">
          <NSpace align="center" :size="8">
            <!-- 移动端会话列表按钮 -->
            <NButton v-if="!showSidebar" size="small" @click="showSessionDrawer = true">
              会话列表
            </NButton>
            <span class="font-medium">{{ instance?.name ?? '...' }}</span>
            <NTag
              v-if="instance"
              :type="instance.bridge_connected ? 'success' : 'default'"
              size="small"
            >
              {{ instance.bridge_connected ? '在线' : '离线' }}
            </NTag>
          </NSpace>
          <NButton
            size="small"
            text
            @click="router.push(`/openclaw/${instanceId}`)"
          >
            实例详情
          </NButton>
        </div>

        <!-- Offline banner -->
        <div
          v-if="instance && !instance.bridge_connected"
          class="border-b border-yellow-200 bg-yellow-50 px-4 py-2 text-sm text-yellow-800"
        >
          实例离线，无法发送消息。请前往
          <router-link :to="`/openclaw/${instanceId}`" class="font-medium underline">
            实例详情
          </router-link>
          检查部署状态。
        </div>

        <!-- Messages -->
        <NScrollbar ref="scrollbarRef" class="flex-1 px-4 py-3" style="min-height: 0">
          <NSpin v-if="loading" class="flex h-full items-center justify-center" />
          <template v-else>
            <NEmpty
              v-if="messages.length === 0"
              description="发送一条消息开始聊天"
              class="mt-12"
            />
            <div
              v-for="msg in messages"
              :key="msg.id"
              class="mb-4"
              :class="msg.role === 'user' ? 'flex justify-end' : ''"
            >
              <div
                class="max-w-[85%] rounded-lg px-3 py-2 text-sm sm:max-w-[75%]"
                :class="
                  msg.role === 'user'
                    ? 'bg-blue-500 text-white'
                    : 'bg-gray-100 text-gray-800'
                "
              >
                <div
                  v-if="msg.role !== 'user' && msg.content"
                  class="prose prose-sm max-w-none"
                  v-html="renderMarkdown(msg.content)"
                />
                <template v-else>{{ msg.content }}</template>
                <div
                  class="mt-1 text-xs opacity-60"
                  :class="msg.role === 'user' ? 'text-right' : ''"
                >
                  {{ formatDate(msg.created_at) }}
                </div>
              </div>
            </div>
            <!-- Streaming bubble / waiting indicator -->
            <div v-if="streamingBubble || waitingReply" class="mb-4">
              <div class="max-w-[85%] rounded-lg px-3 py-2 text-sm bg-gray-100 text-gray-800 sm:max-w-[75%]">
                <span
                  v-if="streamingBubble"
                  class="prose prose-sm max-w-none"
                  v-html="renderMarkdown(streamingBubble + '▋')"
                />
                <span v-else class="inline-flex items-center gap-2 text-gray-400">
                  <span class="inline-block h-2 w-2 animate-pulse rounded-full bg-gray-400"></span>
                  等待回复…
                </span>
              </div>
            </div>
          </template>
        </NScrollbar>

        <!-- Input -->
        <div class="border-t px-4 py-3">
          <div class="flex items-end gap-2">
            <NInput
              v-model:value="inputText"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 4 }"
              placeholder="输入消息... (Enter 发送, Shift+Enter 换行)"
              :disabled="sending || (instance !== null && !instance.bridge_connected)"
              @keydown="handleKeydown"
            />
            <NButton
              type="primary"
              :loading="sending"
              :disabled="!inputText.trim() || (instance !== null && !instance.bridge_connected)"
              @click="handleSend"
            >
              发送
            </NButton>
          </div>
        </div>
      </div>
    </div>

    <!-- 移动端会话列表面板 -->
    <NDrawer v-model:show="showSessionDrawer" placement="left" :width="280">
      <NDrawerContent title="会话列表">
        <div class="flex flex-col h-full">
          <div class="flex items-center justify-between mb-4">
            <span class="text-sm font-medium text-gray-600">会话</span>
            <NButton size="tiny" @click="handleNewSession">新建</NButton>
          </div>
          <div class="flex-1 overflow-auto">
            <div
              v-for="s in sessions"
              :key="s.session_key"
              class="cursor-pointer border-b px-3 py-3 text-sm transition hover:bg-gray-50 rounded"
              :class="{ 'bg-blue-50': s.session_key === currentSessionKey }"
              @click="selectSession(s.session_key)"
            >
              <div class="truncate font-medium text-gray-700">
                {{ s.session_key }}
              </div>
              <div class="mt-0.5 text-xs text-gray-400">
                {{ s.message_count }} 条 · {{ s.last_message_at ? formatDate(s.last_message_at) : '' }}
              </div>
            </div>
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
</style>
