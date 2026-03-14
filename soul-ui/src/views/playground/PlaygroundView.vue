<script setup lang="ts">
import { ref, onMounted, onUnmounted, nextTick, computed } from 'vue'
import {
  NButton, NInput, NInputNumber, NSlider, NSelect, NModal, NForm, NFormItem,
  NCard, NSpace, NTag, NScrollbar, NEmpty, NSpin, NPopconfirm, NSwitch,
  useMessage,
} from 'naive-ui'
import { Marked } from 'marked'
import { markedHighlight } from 'marked-highlight'
import hljs from 'highlight.js'
import {
  createPlaygroundSession, listPlaygroundSessions, deletePlaygroundSession,
  getPlaygroundMessages, sendPlaygroundMessage,
} from '../../api/playground'
import { listModels } from '../../api/models'
import { listProviders } from '../../api/modelProviders'
import { listSystemPromptTemplates } from '../../api/systemPrompts'
import { apiClient, getAccessToken } from '../../api/client'
import type {
  PlaygroundSessionResponse, PlaygroundMessageResponse,
  ModelResponse, ModelProviderResponse, SystemPromptTemplate,
} from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()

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

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '模型测试' },
]

// Data
const sessions = ref<PlaygroundSessionResponse[]>([])
const currentSession = ref<PlaygroundSessionResponse | null>(null)
const messages_ = ref<PlaygroundMessageResponse[]>([])
const models = ref<ModelResponse[]>([])
const providers = ref<ModelProviderResponse[]>([])
const promptTemplates = ref<SystemPromptTemplate[]>([])
const loading = ref(true)
const messagesLoading = ref(false)

// Input
const inputText = ref('')
const sending = ref(false)
const streamingContent = ref('')
const isStreaming = ref(false)

// SSE
let abortController: AbortController | null = null

// Params
const params = ref({
  system_prompt: '',
  temperature: 0.7,
  max_tokens: 4096,
  top_p: 0.9,
})

// New session modal
const showNewSession = ref(false)
const newSessionModel = ref<string>('')
const newSessionTitle = ref('')
const newSessionLoading = ref(false)

// Scroll ref
const scrollbarRef = ref<InstanceType<typeof NScrollbar> | null>(null)

// ── Comparison mode ──────────────────────────────────────
const compareMode = ref(false)
const compareSession = ref<PlaygroundSessionResponse | null>(null)
const compareMessages = ref<PlaygroundMessageResponse[]>([])
const compareStreamingContent = ref('')
const compareIsStreaming = ref(false)
const compareSending = ref(false)
let compareAbortController: AbortController | null = null
const compareScrollbarRef = ref<InstanceType<typeof NScrollbar> | null>(null)
const showNewCompareSession = ref(false)
const newCompareSessionModel = ref<string>('')
const newCompareSessionLoading = ref(false)

// Session cost summary
const sessionCostTotal = computed(() => {
  const msgs = messages_.value.filter((m) => m.role === 'assistant' && m.cost_usd != null)
  if (!msgs.length) return null
  return msgs.reduce((acc, m) => acc + (m.cost_usd ?? 0), 0)
})

const compareCostTotal = computed(() => {
  const msgs = compareMessages.value.filter((m) => m.role === 'assistant' && m.cost_usd != null)
  if (!msgs.length) return null
  return msgs.reduce((acc, m) => acc + (m.cost_usd ?? 0), 0)
})

// Grouped model options
const modelOptions = computed(() => {
  const provMap = new Map<string, string>()
  for (const p of providers.value) {
    provMap.set(p.id, p.display_name)
  }
  const groups: { type: 'group'; label: string; key: string; children: { label: string; value: string }[] }[] = []
  const byProvider = new Map<string, ModelResponse[]>()
  for (const m of models.value) {
    if (!m.enabled) continue
    const pid = m.provider_id
    if (!byProvider.has(pid)) byProvider.set(pid, [])
    byProvider.get(pid)!.push(m)
  }
  for (const [pid, modelList] of byProvider) {
    groups.push({
      type: 'group',
      label: provMap.get(pid) || pid,
      key: pid,
      children: modelList.map((m) => ({
        label: `${m.display_name} (${m.model_id})`,
        value: m.id,
      })),
    })
  }
  return groups
})

const templateOptions = computed(() =>
  promptTemplates.value.map((t) => ({ label: t.name, value: t.id })),
)

function applyTemplate(id: string | null) {
  if (!id) return
  const tmpl = promptTemplates.value.find((t) => t.id === id)
  if (tmpl) params.value.system_prompt = tmpl.content
}

function scrollToBottom(ref_?: InstanceType<typeof NScrollbar> | null) {
  const r = ref_ ?? scrollbarRef.value
  nextTick(() => { r?.scrollTo({ top: 999999, behavior: 'smooth' }) })
}

// Load
async function load() {
  loading.value = true
  try {
    const [sessionList, modelList, providerList, templateList] = await Promise.all([
      listPlaygroundSessions(),
      listModels({ enabled: true }),
      listProviders({ enabled: true }),
      listSystemPromptTemplates().catch(() => []),
    ])
    sessions.value = sessionList
    models.value = modelList
    providers.value = providerList
    promptTemplates.value = templateList
    const firstSession = sessionList[0]
    if (firstSession && !currentSession.value) {
      await selectSession(firstSession)
    }
  } catch {
    message.error('加载数据失败')
  } finally {
    loading.value = false
  }
}

async function selectSession(session: PlaygroundSessionResponse) {
  cleanupSSE()
  currentSession.value = session
  messagesLoading.value = true
  streamingContent.value = ''
  isStreaming.value = false
  try {
    messages_.value = await getPlaygroundMessages(session.id, { limit: 100 })
    if (session.params) {
      params.value.system_prompt = session.params.system_prompt || ''
      params.value.temperature = session.params.temperature ?? 0.7
      params.value.max_tokens = session.params.max_tokens ?? 4096
      params.value.top_p = session.params.top_p ?? 0.9
    }
    scrollToBottom()
  } catch {
    message.error('加载消息失败')
  } finally {
    messagesLoading.value = false
  }
}

async function selectCompareSession(session: PlaygroundSessionResponse) {
  cleanupCompareSSE()
  compareSession.value = session
  compareMessages.value = await getPlaygroundMessages(session.id, { limit: 100 })
  scrollToBottom(compareScrollbarRef.value)
}

// New session
function openNewSession() {
  newSessionModel.value = ''
  newSessionTitle.value = ''
  showNewSession.value = true
}

async function handleCreateSession() {
  if (!newSessionModel.value) {
    message.warning('请选择模型')
    return
  }
  newSessionLoading.value = true
  try {
    const session = await createPlaygroundSession({
      model_id: newSessionModel.value,
      title: newSessionTitle.value || undefined,
      params: { ...params.value },
    })
    sessions.value.unshift(session)
    await selectSession(session)
    showNewSession.value = false
    message.success('会话已创建')
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '创建失败')
  } finally {
    newSessionLoading.value = false
  }
}

async function handleCreateCompareSession() {
  if (!newCompareSessionModel.value) {
    message.warning('请选择模型')
    return
  }
  newCompareSessionLoading.value = true
  try {
    const session = await createPlaygroundSession({
      model_id: newCompareSessionModel.value,
      title: '对比会话',
      params: { ...params.value },
    })
    sessions.value.unshift(session)
    await selectCompareSession(session)
    showNewCompareSession.value = false
    message.success('对比会话已创建')
  } catch {
    message.error('创建失败')
  } finally {
    newCompareSessionLoading.value = false
  }
}

// Delete session
async function handleDeleteSession(id: string) {
  try {
    await deletePlaygroundSession(id)
    sessions.value = sessions.value.filter((s) => s.id !== id)
    if (currentSession.value?.id === id) {
      currentSession.value = sessions.value[0] || null
      if (currentSession.value) {
        await selectSession(currentSession.value)
      } else {
        messages_.value = []
      }
    }
    message.success('已删除')
  } catch {
    message.error('删除失败')
  }
}

// Send to one session
async function streamSession(
  sessionId: string,
  text: string,
  msgsList: typeof messages_.value,
  streamingRef: typeof streamingContent,
  isStreamingRef: typeof isStreaming,
  scrollbarInst: InstanceType<typeof NScrollbar> | null,
  sendingRef: typeof sending,
): Promise<AbortController> {
  const baseURL = (apiClient.defaults.baseURL as string | undefined) ?? ''
  const token = getAccessToken()
  const controller = new AbortController()

  try {
    const sentMsg = await sendPlaygroundMessage(sessionId, {
      message: text,
      params_override: { ...params.value },
    })
    const idx = msgsList.findIndex((m) => m.id.startsWith('temp-'))
    if (idx >= 0) {
      const currentMsg = msgsList[idx]
      if (currentMsg) {
        msgsList[idx] = { ...currentMsg, id: sentMsg.id }
      }
    }

    const streamUrl = `${baseURL}/api/v1/playground/sessions/${sessionId}/stream`
    const resp = await fetch(streamUrl, {
      signal: controller.signal,
      headers: { Authorization: token ? `Bearer ${token}` : '' },
    })

    if (!resp.ok || !resp.body) throw new Error(`HTTP ${resp.status}`)

    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let currentEvent = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() ?? ''

      for (const line of lines) {
        if (line.startsWith('event:')) {
          currentEvent = line.slice(6).trim()
        } else if (line.startsWith('data:')) {
          const rawData = line.slice(5).trim()
          if (currentEvent === 'token') {
            try { streamingRef.value += JSON.parse(rawData).delta ?? '' } catch { streamingRef.value += rawData }
            scrollToBottom(scrollbarInst)
          } else if (currentEvent === 'message') {
            try {
              msgsList.push(JSON.parse(rawData) as PlaygroundMessageResponse)
              streamingRef.value = ''
              isStreamingRef.value = false
            } catch {
              msgsList.push({
                id: `stream-${Date.now()}`,
                session_id: sessionId,
                role: 'assistant',
                content: streamingRef.value || rawData,
                token_input: null, token_output: null,
                latency_ms: null, first_token_ms: null, error: null, cost_usd: null,
                created_at: new Date().toISOString(),
              })
              streamingRef.value = ''
              isStreamingRef.value = false
            }
            scrollToBottom(scrollbarInst)
          } else if (currentEvent === 'error') {
            let errText = '流式响应错误'
            try { errText = JSON.parse(rawData).error || errText } catch { errText = rawData || errText }
            message.error(errText)
            msgsList.push({
              id: `stream-error-${Date.now()}`,
              session_id: sessionId,
              role: 'assistant',
              content: null,
              token_input: null, token_output: null,
              latency_ms: null, first_token_ms: null,
              error: errText,
              cost_usd: null,
              created_at: new Date().toISOString(),
            })
            isStreamingRef.value = false
            streamingRef.value = ''
          } else if (currentEvent === 'done') {
            let doneData: { error?: string; latency_ms?: number | null; first_token_ms?: number | null; usage?: { input_tokens?: number; output_tokens?: number } | null } = {}
            try { doneData = JSON.parse(rawData) } catch { /* ignore */ }
            if (streamingRef.value) {
              msgsList.push({
                id: `stream-done-${Date.now()}`,
                session_id: sessionId,
                role: 'assistant',
                content: streamingRef.value,
                token_input: doneData.usage?.input_tokens ?? null,
                token_output: doneData.usage?.output_tokens ?? null,
                latency_ms: doneData.latency_ms ?? null,
                first_token_ms: doneData.first_token_ms ?? null,
                error: null,
                cost_usd: null,
                created_at: new Date().toISOString(),
              })
              streamingRef.value = ''
            } else if (doneData.error && !msgsList.some((m) => m.id.startsWith('stream-error-'))) {
              msgsList.push({
                id: `stream-done-err-${Date.now()}`,
                session_id: sessionId,
                role: 'assistant',
                content: null,
                token_input: null, token_output: null,
                latency_ms: null, first_token_ms: null,
                error: doneData.error,
                cost_usd: null,
                created_at: new Date().toISOString(),
              })
            }
            isStreamingRef.value = false
            scrollToBottom(scrollbarInst)
          }
          currentEvent = ''
        }
      }
    }
    if (streamingRef.value) {
      msgsList.push({
        id: `stream-end-${Date.now()}`,
        session_id: sessionId,
        role: 'assistant',
        content: streamingRef.value,
        token_input: null, token_output: null,
        latency_ms: null, first_token_ms: null, error: null, cost_usd: null,
        created_at: new Date().toISOString(),
      })
      streamingRef.value = ''
    }
    isStreamingRef.value = false
  } catch (e) {
    if ((e as Error).name === 'AbortError') { isStreamingRef.value = false; return controller }
    message.error((e as Error).message || '发送失败')
    isStreamingRef.value = false
    streamingRef.value = ''
  } finally {
    sendingRef.value = false
    scrollToBottom(scrollbarInst)
  }
  return controller
}

// Send message
async function handleSend() {
  if (!inputText.value.trim() || !currentSession.value || sending.value) return

  const text = inputText.value.trim()
  inputText.value = ''
  sending.value = true

  const userMsg: PlaygroundMessageResponse = {
    id: `temp-${Date.now()}`,
    session_id: currentSession.value.id,
    role: 'user', content: text,
    token_input: null, token_output: null,
    latency_ms: null, first_token_ms: null, error: null, cost_usd: null,
    created_at: new Date().toISOString(),
  }
  messages_.value.push(userMsg)
  scrollToBottom()

  streamingContent.value = ''
  isStreaming.value = true

  const sessionId = currentSession.value.id

  if (compareMode.value && compareSession.value) {
    // Also send to compare session
    compareSending.value = true
    const cUserMsg: PlaygroundMessageResponse = {
      id: `temp-c-${Date.now()}`,
      session_id: compareSession.value.id,
      role: 'user', content: text,
      token_input: null, token_output: null,
      latency_ms: null, first_token_ms: null, error: null, cost_usd: null,
      created_at: new Date().toISOString(),
    }
    compareMessages.value.push(cUserMsg)
    compareStreamingContent.value = ''
    compareIsStreaming.value = true

    const [c1, c2] = await Promise.all([
      streamSession(
        sessionId, text, messages_.value,
        streamingContent, isStreaming,
        scrollbarRef.value, sending,
      ),
      streamSession(
        compareSession.value.id, text, compareMessages.value,
        compareStreamingContent, compareIsStreaming,
        compareScrollbarRef.value, compareSending,
      ),
    ])
    abortController = c1
    compareAbortController = c2
  } else {
    const c = await streamSession(
      sessionId, text, messages_.value,
      streamingContent, isStreaming,
      scrollbarRef.value, sending,
    )
    abortController = c
  }
}

function cleanupSSE() {
  if (abortController) { abortController.abort(); abortController = null }
  isStreaming.value = false
  streamingContent.value = ''
}

function cleanupCompareSSE() {
  if (compareAbortController) { compareAbortController.abort(); compareAbortController = null }
  compareIsStreaming.value = false
  compareStreamingContent.value = ''
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    handleSend()
  }
}

function renderMarkdown(content: string): string {
  try { return marked.parse(content) as string } catch { return content }
}

function getModelName(session: PlaygroundSessionResponse): string {
  return session.model?.display_name ?? '未知模型'
}

function formatCost(val: number | null | undefined): string {
  if (val == null) return ''
  if (val < 0.01) return `$${val.toFixed(6)}`
  return `$${val.toFixed(4)}`
}

// ── Export conversation ──────────────────────────────────
function exportSession(sess: PlaygroundSessionResponse | null, msgs: PlaygroundMessageResponse[]) {
  if (!sess) return
  const lines: string[] = [
    `# Playground 会话导出`,
    ``,
    `**模型**: ${getModelName(sess)}`,
    `**时间**: ${formatDate(sess.created_at)}`,
    `**会话 ID**: ${sess.id}`,
    ``,
  ]
  if (sess.params?.system_prompt) {
    lines.push(`## System Prompt`, ``, `\`\`\``, sess.params.system_prompt, `\`\`\``, ``)
  }
  lines.push(`## 对话记录`, ``)
  for (const m of msgs) {
    const role = m.role === 'user' ? '**用户**' : '**助手**'
    lines.push(`### ${role}`, ``, m.content ?? '(空)', ``)
    if (m.role === 'assistant') {
      const stats: string[] = []
      if (m.first_token_ms != null) stats.push(`TTFT: ${m.first_token_ms}ms`)
      if (m.latency_ms != null) stats.push(`Latency: ${m.latency_ms}ms`)
      if (m.token_input != null) stats.push(`In: ${m.token_input}`)
      if (m.token_output != null) stats.push(`Out: ${m.token_output}`)
      if (m.cost_usd != null) stats.push(`Cost: ${formatCost(m.cost_usd)}`)
      if (stats.length) lines.push(`*${stats.join(' | ')}*`, ``)
    }
  }
  const blob = new Blob([lines.join('\n')], { type: 'text/markdown' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `playground-${sess.id.slice(0, 8)}.md`
  a.click()
  URL.revokeObjectURL(url)
}

onMounted(load)
onUnmounted(() => { cleanupSSE(); cleanupCompareSSE() })
</script>

<template>
  <div class="flex h-full min-h-0 flex-col">
    <div class="flex items-center justify-between">
      <BreadcrumbNav :items="breadcrumbItems" />
      <NSpace>
        <span class="text-sm text-gray-500">对比模式</span>
        <NSwitch v-model:value="compareMode" />
      </NSpace>
    </div>

    <div class="flex flex-1 min-h-0 gap-3 overflow-hidden">
      <!-- Left panel: sessions + params -->
      <div class="flex w-72 shrink-0 flex-col gap-3 overflow-hidden">
        <!-- Session list -->
        <NCard size="small" class="flex-1 overflow-hidden">
          <template #header>
            <div class="flex items-center justify-between">
              <span class="text-sm font-medium">会话列表</span>
              <NButton size="tiny" type="primary" @click="openNewSession">新建</NButton>
            </div>
          </template>

          <NSpin :show="loading" class="h-full">
            <NScrollbar style="max-height: calc(100vh - 440px)">
              <div v-if="sessions.length === 0" class="py-8">
                <NEmpty description="暂无会话" />
              </div>
              <div
                v-for="s in sessions"
                :key="s.id"
                class="group flex cursor-pointer items-center justify-between rounded px-3 py-2 transition-colors"
                :class="currentSession?.id === s.id ? 'bg-blue-50 text-blue-700' : 'hover:bg-gray-50'"
                @click="selectSession(s)"
              >
                <div class="min-w-0 flex-1">
                  <div class="truncate text-sm font-medium">
                    {{ s.title || getModelName(s) }}
                  </div>
                  <div class="flex items-center gap-2 text-xs text-gray-400">
                    <span>{{ getModelName(s) }}</span>
                    <span>{{ s.message_count }} 条</span>
                  </div>
                </div>
                <NPopconfirm @positive-click="handleDeleteSession(s.id)">
                  <template #trigger>
                    <NButton
                      size="tiny" quaternary type="error"
                      class="opacity-0 group-hover:opacity-100"
                      @click.stop
                    >✕</NButton>
                  </template>
                  确认删除此会话？
                </NPopconfirm>
              </div>
            </NScrollbar>
          </NSpin>
        </NCard>

        <!-- Params panel -->
        <NCard size="small" title="参数" class="shrink-0">
          <div class="space-y-2">
            <div v-if="templateOptions.length">
              <label class="mb-1 block text-xs text-gray-500">System Prompt 模板</label>
              <NSelect
                :options="templateOptions"
                placeholder="从模板填入…"
                clearable
                size="small"
                @update:value="applyTemplate"
              />
            </div>
            <div>
              <label class="mb-1 block text-xs text-gray-500">System Prompt</label>
              <NInput
                v-model:value="params.system_prompt"
                type="textarea"
                :rows="3"
                placeholder="系统提示词（可选）"
                size="small"
              />
            </div>
            <div>
              <div class="flex items-center justify-between">
                <label class="text-xs text-gray-500">Temperature</label>
                <span class="text-xs text-gray-400">{{ params.temperature }}</span>
              </div>
              <NSlider v-model:value="params.temperature" :min="0" :max="2" :step="0.1" :tooltip="false" />
            </div>
            <div>
              <label class="mb-1 block text-xs text-gray-500">Max Tokens</label>
              <NInputNumber v-model:value="params.max_tokens" :min="1" :max="1000000" size="small" class="w-full" />
            </div>
            <div>
              <div class="flex items-center justify-between">
                <label class="text-xs text-gray-500">Top P</label>
                <span class="text-xs text-gray-400">{{ params.top_p }}</span>
              </div>
              <NSlider v-model:value="params.top_p" :min="0" :max="1" :step="0.05" :tooltip="false" />
            </div>
          </div>
        </NCard>
      </div>

      <!-- Main session panel -->
      <div class="flex flex-1 flex-col overflow-hidden rounded-lg border border-gray-200 bg-white">
        <!-- Header -->
        <div class="flex items-center justify-between border-b border-gray-100 px-4 py-2">
          <div v-if="currentSession" class="flex items-center gap-2">
            <span class="font-medium">{{ currentSession.title || '模型测试' }}</span>
            <NTag size="small" :bordered="false" type="info">
              {{ getModelName(currentSession) }}
            </NTag>
            <NTag v-if="sessionCostTotal != null" size="small" type="success" :bordered="false">
              {{ formatCost(sessionCostTotal) }}
            </NTag>
          </div>
          <span v-else class="text-gray-400">请选择或创建会话</span>
          <NButton
            v-if="currentSession && messages_.length"
            size="small"
            @click="exportSession(currentSession, messages_)"
          >
            导出 MD
          </NButton>
        </div>

        <!-- Messages -->
        <div class="flex-1 overflow-hidden">
          <NScrollbar ref="scrollbarRef" class="h-full">
            <div class="space-y-4 p-4">
              <NSpin v-if="messagesLoading" :show="true" class="py-8" />
              <template v-else>
                <div v-if="messages_.length === 0 && !isStreaming">
                  <NEmpty description="发送消息开始测试" class="py-12" />
                </div>

                <div
                  v-for="msg in messages_"
                  :key="msg.id"
                  class="flex gap-3"
                  :class="msg.role === 'user' ? 'justify-end' : 'justify-start'"
                >
                  <div
                    class="max-w-[80%] rounded-lg px-4 py-3"
                    :class="msg.role === 'user' ? 'bg-blue-500 text-white' : 'bg-gray-100 text-gray-800'"
                  >
                    <div
                      v-if="msg.role === 'assistant' && msg.content"
                      class="prose prose-sm max-w-none"
                      v-html="renderMarkdown(msg.content)"
                    />
                    <div v-else-if="msg.content" class="whitespace-pre-wrap text-sm">{{ msg.content }}</div>
                    <div v-if="msg.error" class="mt-1 text-xs text-red-400">{{ msg.error }}</div>
                    <div
                      v-if="msg.role === 'assistant' && (msg.latency_ms || msg.token_input || msg.cost_usd)"
                      class="mt-2 flex flex-wrap gap-2 border-t border-gray-200 pt-1 text-xs text-gray-400"
                    >
                      <span v-if="msg.first_token_ms != null">TTFT: {{ msg.first_token_ms }}ms</span>
                      <span v-if="msg.latency_ms != null">Latency: {{ msg.latency_ms }}ms</span>
                      <span v-if="msg.token_input != null">In: {{ msg.token_input }}</span>
                      <span v-if="msg.token_output != null">Out: {{ msg.token_output }}</span>
                      <span v-if="msg.cost_usd != null" class="text-green-600">
                        {{ formatCost(msg.cost_usd) }}
                      </span>
                    </div>
                  </div>
                </div>

                <!-- Streaming bubble -->
                <div v-if="isStreaming && streamingContent" class="flex justify-start gap-3">
                  <div class="max-w-[80%] rounded-lg bg-gray-100 px-4 py-3 text-gray-800">
                    <div class="prose prose-sm max-w-none" v-html="renderMarkdown(streamingContent)" />
                    <span class="inline-block h-4 w-1 animate-pulse bg-gray-400" />
                  </div>
                </div>
                <div v-if="isStreaming && !streamingContent" class="flex justify-start gap-3">
                  <div class="rounded-lg bg-gray-100 px-4 py-3 text-gray-400">
                    <span class="inline-flex gap-1">
                      <span class="h-2 w-2 animate-bounce rounded-full bg-gray-400" style="animation-delay: 0s" />
                      <span class="h-2 w-2 animate-bounce rounded-full bg-gray-400" style="animation-delay: 0.15s" />
                      <span class="h-2 w-2 animate-bounce rounded-full bg-gray-400" style="animation-delay: 0.3s" />
                    </span>
                  </div>
                </div>
              </template>
            </div>
          </NScrollbar>
        </div>

        <!-- Input area -->
        <div class="border-t border-gray-100 px-4 py-3">
          <div class="flex gap-2">
            <NInput
              v-model:value="inputText"
              type="textarea"
              :rows="2"
              :autosize="{ minRows: 1, maxRows: 6 }"
              placeholder="输入消息，Enter 发送，Shift+Enter 换行"
              :disabled="!currentSession || sending"
              @keydown="handleKeydown"
            />
            <NButton
              type="primary"
              :loading="sending"
              :disabled="!currentSession || !inputText.trim()"
              style="align-self: flex-end"
              @click="handleSend"
            >
              {{ compareMode ? '并发送' : '发送' }}
            </NButton>
          </div>
        </div>
      </div>

      <!-- Compare panel (only visible in compare mode) -->
      <div
        v-if="compareMode"
        class="flex flex-1 flex-col overflow-hidden rounded-lg border border-purple-200 bg-white"
      >
        <!-- Header -->
        <div class="flex items-center justify-between border-b border-purple-100 bg-purple-50 px-4 py-2">
          <div v-if="compareSession" class="flex items-center gap-2">
            <NTag size="small" type="warning" :bordered="false">对比</NTag>
            <span class="font-medium">{{ compareSession.title || getModelName(compareSession) }}</span>
            <NTag size="small" :bordered="false" type="info">{{ getModelName(compareSession) }}</NTag>
            <NTag v-if="compareCostTotal != null" size="small" type="success" :bordered="false">
              {{ formatCost(compareCostTotal) }}
            </NTag>
          </div>
          <span v-else class="text-gray-400">选择对比会话</span>
          <NSpace>
            <NButton
              v-if="compareSession && compareMessages.length"
              size="small"
              @click="exportSession(compareSession, compareMessages)"
            >
              导出 MD
            </NButton>
            <NButton size="small" type="primary" @click="showNewCompareSession = true">
              新建会话
            </NButton>
            <NSelect
              :options="sessions.map(s => ({ label: (s.title || getModelName(s)), value: s.id }))"
              placeholder="选择已有会话"
              size="small"
              style="width: 160px"
              clearable
              filterable
              @update:value="(id: string) => { const s = sessions.find(x => x.id === id); if (s) selectCompareSession(s) }"
            />
          </NSpace>
        </div>

        <!-- Compare Messages -->
        <div class="flex-1 overflow-hidden">
          <NScrollbar ref="compareScrollbarRef" class="h-full">
            <div class="space-y-4 p-4">
              <div v-if="!compareSession" class="py-12">
                <NEmpty description="选择或创建对比会话" />
              </div>
              <template v-else>
                <div
                  v-for="msg in compareMessages"
                  :key="msg.id"
                  class="flex gap-3"
                  :class="msg.role === 'user' ? 'justify-end' : 'justify-start'"
                >
                  <div
                    class="max-w-[80%] rounded-lg px-4 py-3"
                    :class="msg.role === 'user' ? 'bg-purple-500 text-white' : 'bg-purple-50 text-gray-800'"
                  >
                    <div
                      v-if="msg.role === 'assistant' && msg.content"
                      class="prose prose-sm max-w-none"
                      v-html="renderMarkdown(msg.content)"
                    />
                    <div v-else-if="msg.content" class="whitespace-pre-wrap text-sm">{{ msg.content }}</div>
                    <div
                      v-if="msg.role === 'assistant' && (msg.latency_ms || msg.token_input || msg.cost_usd)"
                      class="mt-2 flex flex-wrap gap-2 border-t border-purple-200 pt-1 text-xs text-gray-400"
                    >
                      <span v-if="msg.first_token_ms != null">TTFT: {{ msg.first_token_ms }}ms</span>
                      <span v-if="msg.latency_ms != null">Latency: {{ msg.latency_ms }}ms</span>
                      <span v-if="msg.token_input != null">In: {{ msg.token_input }}</span>
                      <span v-if="msg.token_output != null">Out: {{ msg.token_output }}</span>
                      <span v-if="msg.cost_usd != null" class="text-green-600">
                        {{ formatCost(msg.cost_usd) }}
                      </span>
                    </div>
                  </div>
                </div>

                <div v-if="compareIsStreaming && compareStreamingContent" class="flex justify-start gap-3">
                  <div class="max-w-[80%] rounded-lg bg-purple-50 px-4 py-3 text-gray-800">
                    <div class="prose prose-sm max-w-none" v-html="renderMarkdown(compareStreamingContent)" />
                    <span class="inline-block h-4 w-1 animate-pulse bg-purple-400" />
                  </div>
                </div>
                <div v-if="compareIsStreaming && !compareStreamingContent" class="flex justify-start gap-3">
                  <div class="rounded-lg bg-purple-50 px-4 py-3 text-purple-400">
                    <span class="inline-flex gap-1">
                      <span class="h-2 w-2 animate-bounce rounded-full bg-purple-400" style="animation-delay: 0s" />
                      <span class="h-2 w-2 animate-bounce rounded-full bg-purple-400" style="animation-delay: 0.15s" />
                      <span class="h-2 w-2 animate-bounce rounded-full bg-purple-400" style="animation-delay: 0.3s" />
                    </span>
                  </div>
                </div>
              </template>
            </div>
          </NScrollbar>
        </div>
      </div>
    </div>

    <!-- New Session Modal -->
    <NModal :show="showNewSession" title="新建测试会话" preset="card" style="width: 480px" :mask-closable="false" @update:show="(v: boolean) => { showNewSession = v }">
      <NForm label-placement="top">
        <NFormItem label="选择模型" required>
          <NSelect v-model:value="newSessionModel" :options="(modelOptions as any)" placeholder="选择要测试的模型" filterable />
        </NFormItem>
        <NFormItem label="会话标题">
          <NInput v-model:value="newSessionTitle" placeholder="可选，留空使用模型名称" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="newSessionLoading" :disabled="!newSessionModel" @click="handleCreateSession">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <!-- New Compare Session Modal -->
    <NModal :show="showNewCompareSession" title="新建对比会话" preset="card" style="width: 480px" :mask-closable="false" @update:show="(v: boolean) => { showNewCompareSession = v }">
      <NForm label-placement="top">
        <NFormItem label="选择模型" required>
          <NSelect v-model:value="newCompareSessionModel" :options="(modelOptions as any)" placeholder="选择对比模型" filterable />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="newCompareSessionLoading" :disabled="!newCompareSessionModel" @click="handleCreateCompareSession">创建对比会话</NButton>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>

<style scoped>
.prose :deep(pre) {
  background-color: #1e1e2e;
  color: #cdd6f4;
  border-radius: 0.5rem;
  padding: 1rem;
  overflow-x: auto;
}
.prose :deep(code) {
  font-size: 0.85em;
}
.prose :deep(p) {
  margin: 0.5em 0;
}
.prose :deep(ul),
.prose :deep(ol) {
  margin: 0.5em 0;
  padding-left: 1.5em;
}
</style>
