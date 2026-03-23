<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { NButton, NSpin, NTag } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import type { DesktopFileEntry, DesktopRemoteOfficeForceSaveResult } from '../types'
import {
  isFatalRemoteWorkspaceError,
  normalizeDesktopErrorMessage,
} from '../utils/remote-workspace.mjs'

const props = defineProps<{
  instanceId: string
  entry: DesktopFileEntry | null
  officeSyncState?: {
    phase: string
    localPath?: string
    syncedAt?: string | null
    error?: string
  } | null
  onOpenDesktopDocument?: () => void
}>()

type OfficeEditorHandle = {
  destroyEditor?: () => void
}

type OfficeEditorEvent = {
  data?: {
    errorCode?: number
    errorDescription?: string
  }
}

type OfficeDocsApi = {
  DocEditor: new (targetId: string, config: Record<string, unknown>) => OfficeEditorHandle
}

type OfficeLoadTrace = {
  startedAt: number
  relativePath: string
  configReadyAt?: number
  apiReadyAt?: number
  mountStartedAt?: number
}

const editorHostId = `desktop-remote-office-${Math.random().toString(36).slice(2, 10)}`
const REMOTE_OFFICE_RETRY_ATTEMPTS = 2
const REMOTE_OFFICE_RETRY_DELAY_MS = 450
const loading = ref(false)
const editorReady = ref(false)
const editorSurfaceVisible = ref(false)
const fallbackReason = ref<string | null>(null)
const docsBaseUrl = ref<string | null>(null)
const editorConfig = ref<Record<string, unknown> | null>(null)
let editorHandle: OfficeEditorHandle | null = null
let loadSequence = 0
let readyTimeoutId: ReturnType<typeof setTimeout> | null = null
const officeLoadTraces = new Map<number, OfficeLoadTrace>()

const statusLabel = computed(() => props.officeSyncState?.phase || 'opened')
const hasSelectedFile = computed(() => Boolean(props.entry && !props.entry.isDir))
const editorModeTag = computed(() => {
  if (editorReady.value) return 'online'
  if (editorSurfaceVisible.value || loading.value) return 'loading'
  return 'fallback'
})
const isCsvDocument = computed(() => {
  const config = editorConfig.value
  if (!config || typeof config !== 'object') return false
  const documentConfig =
    'document' in config && config.document && typeof config.document === 'object'
      ? (config.document as Record<string, unknown>)
      : null
  return String(documentConfig?.fileType || '').trim().toLowerCase() === 'csv'
})

const officeScriptCache = new Map<string, Promise<OfficeDocsApi>>()

function wait(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function getDocsApiFromWindow(): OfficeDocsApi | null {
  const docsApi = (window as typeof window & { DocsAPI?: OfficeDocsApi }).DocsAPI
  return docsApi && typeof docsApi.DocEditor === 'function' ? docsApi : null
}

function destroyEditor() {
  clearReadyTimeout()
  if (editorHandle?.destroyEditor) {
    editorHandle.destroyEditor()
  }
  editorHandle = null
  editorReady.value = false
}

function clearReadyTimeout() {
  if (!readyTimeoutId) return
  clearTimeout(readyTimeoutId)
  readyTimeoutId = null
}

function resolveOnlyOfficeErrorMessage(event: OfficeEditorEvent | undefined) {
  const errorCode = event?.data?.errorCode
  const errorDescription = String(event?.data?.errorDescription || '').trim()
  if (errorDescription) {
    return errorCode != null
      ? `ONLYOFFICE 初始化失败（${errorCode}）：${errorDescription}`
      : `ONLYOFFICE 初始化失败：${errorDescription}`
  }
  if (errorCode != null) {
    return `ONLYOFFICE 初始化失败，错误码 ${errorCode}`
  }
  return 'ONLYOFFICE 在线编辑器初始化失败'
}

function loadDocsApi(baseUrl: string): Promise<OfficeDocsApi> {
  const scriptUrl = `${baseUrl.replace(/\/+$/, '')}/web-apps/apps/api/documents/api.js`
  const existing = officeScriptCache.get(scriptUrl)
  if (existing) return existing

  const task = new Promise<OfficeDocsApi>((resolve, reject) => {
    const immediate = getDocsApiFromWindow()
    if (immediate) {
      resolve(immediate)
      return
    }

    const script = document.createElement('script')
    script.src = scriptUrl
    script.async = true
    script.onload = () => {
      const docsApi = getDocsApiFromWindow()
      if (docsApi) {
        resolve(docsApi)
        return
      }
      reject(new Error('ONLYOFFICE Docs API 未正确加载'))
    }
    script.onerror = () => reject(new Error('加载 ONLYOFFICE Docs API 失败'))
    document.head.appendChild(script)
  })

  officeScriptCache.set(scriptUrl, task)
  return task
}

function roundElapsedMs(value: number | undefined) {
  return value == null ? undefined : Math.max(0, Math.round(value))
}

function startOfficeLoadTrace(loadToken: number) {
  for (const token of Array.from(officeLoadTraces.keys())) {
    if (token < loadToken) {
      officeLoadTraces.delete(token)
    }
  }
  const trace: OfficeLoadTrace = {
    startedAt: performance.now(),
    relativePath: props.entry?.relativePath || '',
  }
  officeLoadTraces.set(loadToken, trace)
  console.info('[desktop-onlyoffice] load.start', {
    instanceId: props.instanceId,
    relativePath: trace.relativePath,
  })
}

function markOfficeLoadTrace(
  loadToken: number,
  stage: 'configReadyAt' | 'apiReadyAt' | 'mountStartedAt',
  label: string,
) {
  const trace = officeLoadTraces.get(loadToken)
  if (!trace) return
  const now = performance.now()
  trace[stage] = now
  console.info(`[desktop-onlyoffice] ${label}`, {
    instanceId: props.instanceId,
    relativePath: trace.relativePath,
    elapsedMs: roundElapsedMs(now - trace.startedAt),
  })
}

function finishOfficeLoadTrace(
  loadToken: number,
  outcome: 'ready' | 'fallback' | 'error' | 'timeout',
  extra: Record<string, unknown> = {},
) {
  const trace = officeLoadTraces.get(loadToken)
  if (!trace) return
  const finishedAt = performance.now()
  console.info('[desktop-onlyoffice] load.finish', {
    instanceId: props.instanceId,
    relativePath: trace.relativePath,
    outcome,
    totalMs: roundElapsedMs(finishedAt - trace.startedAt),
    configMs:
      trace.configReadyAt != null
        ? roundElapsedMs(trace.configReadyAt - trace.startedAt)
        : undefined,
    apiMs:
      trace.apiReadyAt != null
        ? roundElapsedMs(trace.apiReadyAt - trace.startedAt)
        : undefined,
    editorReadyMs:
      outcome === 'ready'
        ? roundElapsedMs(finishedAt - trace.startedAt)
        : undefined,
    ...extra,
  })
  officeLoadTraces.delete(loadToken)
}

function markEditorReady(
  loadToken: number,
  stage: 'app' | 'document',
) {
  if (loadToken !== loadSequence || editorReady.value) return
  clearReadyTimeout()
  editorReady.value = true
  loading.value = false
  fallbackReason.value = null
  finishOfficeLoadTrace(loadToken, 'ready', { readyStage: stage })
}

function createEditorConfig(loadToken: number) {
  const baseConfig = editorConfig.value && typeof editorConfig.value === 'object'
    ? editorConfig.value
    : {}
  const existingEvents =
    baseConfig.events && typeof baseConfig.events === 'object'
      ? (baseConfig.events as Record<string, (...args: unknown[]) => void>)
      : {}

  return {
    ...baseConfig,
    events: {
      ...existingEvents,
      onAppReady: (event: unknown) => {
        console.info('[desktop-onlyoffice] app.ready', {
          instanceId: props.instanceId,
          relativePath: props.entry?.relativePath || '',
        })
        if (isCsvDocument.value) {
          markEditorReady(loadToken, 'app')
        }
        existingEvents.onAppReady?.(event)
      },
      onDocumentReady: (event: unknown) => {
        if (loadToken !== loadSequence) return
        markEditorReady(loadToken, 'document')
        console.info('[desktop-onlyoffice] document.ready', {
          instanceId: props.instanceId,
          relativePath: props.entry?.relativePath || '',
        })
        existingEvents.onDocumentReady?.(event)
      },
      onError: (event: unknown) => {
        console.error('[desktop-onlyoffice] editor.error', event)
        existingEvents.onError?.(event)
        if (loadToken !== loadSequence) return
        destroyEditor()
        editorSurfaceVisible.value = false
        fallbackReason.value = resolveOnlyOfficeErrorMessage(event as OfficeEditorEvent)
        loading.value = false
        finishOfficeLoadTrace(loadToken, 'error', {
          message: fallbackReason.value,
        })
      },
    },
  }
}

function resolveCurrentDocumentKey() {
  const config = editorConfig.value
  if (!config || typeof config !== 'object') return null
  const documentConfig =
    'document' in config && config.document && typeof config.document === 'object'
      ? (config.document as Record<string, unknown>)
      : null
  const documentKey = typeof documentConfig?.key === 'string' ? documentConfig.key.trim() : ''
  return documentKey || null
}

function handleFatalRemoteOfficeSaveError(errorLike: unknown) {
  const detail = normalizeDesktopErrorMessage(errorLike)
  destroyEditor()
  editorSurfaceVisible.value = false
  loading.value = false
  fallbackReason.value = detail
    ? `${detail}，已退出在线编辑。请刷新文件列表或切换到对应账号后重试。`
    : '当前文档已不可用，已退出在线编辑。请刷新文件列表或切换到对应账号后重试。'
}

async function runRemoteOfficeRequestWithRetry<T>(
  kind: 'config' | 'save',
  relativePath: string,
  request: () => Promise<T>,
  options?: { loadToken?: number },
): Promise<T | null> {
  for (let attempt = 0; attempt <= REMOTE_OFFICE_RETRY_ATTEMPTS; attempt += 1) {
    if (options?.loadToken != null && options.loadToken !== loadSequence) {
      return null
    }
    try {
      return await request()
    } catch (error) {
      if (!isFatalRemoteWorkspaceError(error) || attempt >= REMOTE_OFFICE_RETRY_ATTEMPTS) {
        throw error
      }
      console.warn('[desktop-onlyoffice] remote.retry', {
        kind,
        instanceId: props.instanceId,
        relativePath,
        attempt: attempt + 1,
        delayMs: REMOTE_OFFICE_RETRY_DELAY_MS,
        message: normalizeDesktopErrorMessage(error),
      })
      await wait(REMOTE_OFFICE_RETRY_DELAY_MS)
    }
  }
  return null
}

async function mountEditor(loadToken: number) {
  destroyEditor()
  if (!docsBaseUrl.value || !editorConfig.value) return
  const docsApi = await loadDocsApi(docsBaseUrl.value)
  if (loadToken !== loadSequence) return
  markOfficeLoadTrace(loadToken, 'apiReadyAt', 'api.ready')
  await nextTick()
  const host = document.getElementById(editorHostId)
  if (!host) {
    throw new Error('ONLYOFFICE 编辑器容器未就绪')
  }
  markOfficeLoadTrace(loadToken, 'mountStartedAt', 'editor.mount')
  readyTimeoutId = setTimeout(() => {
    if (loadToken !== loadSequence || editorReady.value) return
    console.error('[desktop-onlyoffice] editor.timeout', {
      instanceId: props.instanceId,
      relativePath: props.entry?.relativePath || '',
    })
    destroyEditor()
    editorSurfaceVisible.value = false
    fallbackReason.value = 'ONLYOFFICE 在线编辑器初始化超时，请改用桌面版打开或稍后重试。'
    loading.value = false
    finishOfficeLoadTrace(loadToken, 'timeout', {
      message: fallbackReason.value,
    })
  }, 15000)
  editorHandle = new docsApi.DocEditor(editorHostId, createEditorConfig(loadToken))
}

async function loadEditor() {
  loadSequence += 1
  const currentLoadToken = loadSequence
  startOfficeLoadTrace(currentLoadToken)
  destroyEditor()
  editorSurfaceVisible.value = false
  fallbackReason.value = null
  docsBaseUrl.value = null
  editorConfig.value = null

  if (!props.entry || props.entry.isDir) {
    officeLoadTraces.delete(currentLoadToken)
    return
  }

  loading.value = true
  try {
    const response = await runRemoteOfficeRequestWithRetry(
      'config',
      props.entry.relativePath,
      () =>
        desktopApi.cloud.getRemoteOfficeConfig(
          props.instanceId,
          props.entry!.relativePath,
        ),
      { loadToken: currentLoadToken },
    )
    if (!response || currentLoadToken !== loadSequence) return
    markOfficeLoadTrace(currentLoadToken, 'configReadyAt', 'config.ready')
    if (response.mode !== 'online' || !response.docsBaseUrl || !response.config) {
      fallbackReason.value = response.fallbackReason || '当前文档已回退到桌面版 ONLYOFFICE 打开。'
      finishOfficeLoadTrace(currentLoadToken, 'fallback', {
        message: fallbackReason.value,
      })
      return
    }
    docsBaseUrl.value = response.docsBaseUrl
    editorConfig.value = response.config
    editorSurfaceVisible.value = true
    await nextTick()
    await mountEditor(currentLoadToken)
  } catch (error) {
    editorSurfaceVisible.value = false
    fallbackReason.value = error instanceof Error ? error.message : '加载 ONLYOFFICE 在线编辑器失败'
    loading.value = false
    finishOfficeLoadTrace(currentLoadToken, 'error', {
      message: fallbackReason.value,
    })
  } finally {
    if (!editorSurfaceVisible.value || editorReady.value || fallbackReason.value) {
      loading.value = false
    }
  }
}

async function save(): Promise<DesktopRemoteOfficeForceSaveResult | null> {
  if (!props.entry || props.entry.isDir) return null
  if (!docsBaseUrl.value || !editorConfig.value || !editorReady.value) return null
  try {
    return await runRemoteOfficeRequestWithRetry(
      'save',
      props.entry.relativePath,
      () =>
        desktopApi.cloud.forceSaveOfficeDocument(
          props.instanceId,
          props.entry!.relativePath,
          {
            documentKey: resolveCurrentDocumentKey(),
          },
        ),
    )
  } catch (error) {
    if (isFatalRemoteWorkspaceError(error)) {
      handleFatalRemoteOfficeSaveError(error)
      return null
    }
    throw error
  }
}

async function triggerSaveShortcut(): Promise<boolean> {
  if (!props.entry || props.entry.isDir || !editorReady.value || !editorSurfaceVisible.value) {
    return false
  }
  await nextTick()
  const iframe = document.querySelector(`#${editorHostId} iframe`) as HTMLIFrameElement | null
  iframe?.focus()
  const result = await desktopApi.app.sendSaveShortcut()
  return Boolean(result?.ok)
}

watch(
  () => `${props.instanceId}::${props.entry?.relativePath || ''}`,
  () => {
    void loadEditor()
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  destroyEditor()
  officeLoadTraces.clear()
})

defineExpose({
  save,
  triggerSaveShortcut,
})
</script>

<template>
  <div class="desktop-panel-muted flex h-full min-h-0 flex-col overflow-hidden">
 

    <NSpin :show="loading" class="h-full min-h-0">
      <div v-if="editorSurfaceVisible" class="flex h-full min-h-0 flex-1 flex-col">
        <div :id="editorHostId" class="desktop-remote-office-surface flex-1 min-h-0" />
      </div>
      <div
        v-else
        class="flex h-full min-h-0 flex-col justify-center gap-3 px-4 py-4"
      >
        <div class="text-sm font-semibold text-[var(--desktop-text)]">
          {{ fallbackReason || '正在准备 ONLYOFFICE 在线编辑器…' }}
        </div>
        <div class="rounded-[12px] border border-[var(--desktop-border)] bg-[var(--desktop-panel)] px-3 py-2 text-xs leading-5 text-[var(--desktop-muted)]">
          <div>状态：{{ statusLabel }}</div>
          <div v-if="props.officeSyncState?.syncedAt">最近同步：{{ props.officeSyncState.syncedAt }}</div>
          <div v-if="props.officeSyncState?.localPath" class="break-all">本地副本：{{ props.officeSyncState.localPath }}</div>
          <div v-if="props.officeSyncState?.error" class="text-rose-600">同步失败：{{ props.officeSyncState.error }}</div>
        </div>
        <div class="flex gap-2">
          <NButton type="primary" :disabled="!hasSelectedFile" @click="onOpenDesktopDocument?.()">用桌面版打开</NButton>
          <NButton tertiary :disabled="!hasSelectedFile" @click="void loadEditor()">重试在线编辑</NButton>
        </div>
      </div>
    </NSpin>
  </div>
</template>

<style scoped>
:deep(.n-spin-container) {
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
  overflow: hidden;
}

:deep(.n-spin-content) {
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
  overflow: hidden;
}

.desktop-remote-office-surface {
  width: 100%;
  height: 100%;
  min-height: 0;
  background: var(--desktop-panel-strong);
}

.desktop-remote-office-surface:deep(iframe),
.desktop-remote-office-surface:deep(.doceditor) {
  width: 100%;
  height: 100%;
  border: 0;
}
</style>
