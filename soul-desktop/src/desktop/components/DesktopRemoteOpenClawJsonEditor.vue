<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
  NCode,
  NInput,
  NRadioButton,
  NRadioGroup,
  NSpin,
  NTabPane,
  NTabs,
  NTag,
  useMessage,
} from 'naive-ui'

import { desktopApi } from '../api/desktop'
import type {
  DesktopOpenClawConfigMode,
  DesktopOpenClawJsonConfigResponse,
} from '../types'
import { normalizeRemoteOpenClawConfigResponse } from '../utils/remote-openclaw-config.mjs'
import { normalizeDesktopErrorMessage } from '../utils/remote-workspace.mjs'

const props = defineProps<{
  instanceId: string
}>()

const emit = defineEmits<{
  (e: 'saved'): void
  (e: 'close'): void
}>()

const message = useMessage()
const loading = ref(false)
const saving = ref(false)
const mode = ref<DesktopOpenClawConfigMode>('generated')
const activeTab = ref<'generated' | 'effective' | 'manual'>('generated')
const manualText = ref('{}')
const configState = ref<DesktopOpenClawJsonConfigResponse | null>(null)

function stringifyJson(value: Record<string, unknown> | null | undefined) {
  return JSON.stringify(value ?? {}, null, 2)
}

function resetState() {
  mode.value = 'generated'
  activeTab.value = 'generated'
  manualText.value = '{}'
  configState.value = null
}

function applyState(data: DesktopOpenClawJsonConfigResponse) {
  configState.value = normalizeRemoteOpenClawConfigResponse(data) as DesktopOpenClawJsonConfigResponse
  mode.value = configState.value.mode
  manualText.value = stringifyJson(configState.value.manual_config ?? configState.value.effective_config)
}

const generatedText = computed(() => stringifyJson(configState.value?.generated_config))
const effectiveText = computed(() => stringifyJson(configState.value?.effective_config))

const syncStatusLabel = computed(() => {
  const data = configState.value
  if (!data?.remote_path) return '未同步'
  if (data.remote_sync_error) return '同步失败'
  if (data.runtime_apply_error) return '已同步，自动应用失败'
  if (data.runtime_applied) return '已同步，实例已生效'
  return '已同步，等待实例重启'
})

const syncStatusType = computed(() => {
  const data = configState.value
  if (!data?.remote_path) return 'default'
  if (data.remote_sync_error || data.runtime_apply_error) return 'warning'
  if (data.runtime_applied) return 'success'
  return 'info'
})

const statusDescription = computed(() => {
  const data = configState.value
  if (!data?.remote_path) {
    return '当前仅加载数据库中的配置视图，尚未同步到远端 openclaw.json。'
  }
  if (data.remote_sync_error) {
    return `远端同步失败：${data.remote_sync_error}`
  }
  if (data.runtime_apply_error) {
    const action = data.runtime_apply_action === 'restart' ? '重启' : '生效'
    return `远端配置已同步，但自动${action}失败：${data.runtime_apply_error}`
  }
  if (data.runtime_applied) {
    const action = data.runtime_apply_action === 'restart' ? '重启' : '生效'
    return `远端配置已同步，实例已自动${action}。`
  }
  return '远端配置已同步，但实例当前未运行；下次启动或部署时生效。'
})

const saveButtonLabel = computed(() =>
  mode.value === 'manual' ? '保存手工配置' : '恢复平台生成配置',
)

const canFormatManual = computed(() => activeTab.value === 'manual' || mode.value === 'manual')

async function load() {
  if (!props.instanceId) {
    resetState()
    return
  }

  loading.value = true
  try {
    applyState(await desktopApi.cloud.getRemoteOpenClawConfig(props.instanceId))
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error) || 'openclaw.json 加载失败')
  } finally {
    loading.value = false
  }
}

function formatManualText() {
  try {
    manualText.value = stringifyJson(JSON.parse(manualText.value) as Record<string, unknown>)
  } catch {
    message.error('当前 JSON 格式不合法，无法格式化')
  }
}

function useGeneratedAsBase() {
  mode.value = 'manual'
  activeTab.value = 'manual'
  manualText.value = generatedText.value
}

async function save() {
  if (!props.instanceId) return

  saving.value = true
  try {
    let config: Record<string, unknown> | null = null
    if (mode.value === 'manual') {
      config = JSON.parse(manualText.value) as Record<string, unknown>
      manualText.value = stringifyJson(config)
    }

    const data = await desktopApi.cloud.updateRemoteOpenClawConfig(props.instanceId, {
      mode: mode.value,
      config,
    })
    applyState(data)
    if (data.remote_sync_error) {
      message.warning('openclaw.json 已保存，但远端同步失败')
    } else if (data.runtime_apply_error) {
      message.warning('openclaw.json 已同步到远端，但自动重启失败')
    } else if (data.runtime_applied) {
      message.success('openclaw.json 已同步并自动重启实例')
    } else {
      message.success('openclaw.json 已同步到远端，等待下次启动生效')
    }
    emit('saved')
  } catch (error) {
    if (error instanceof SyntaxError) {
      message.error('JSON 解析失败，请先修正格式')
    } else {
      message.error(normalizeDesktopErrorMessage(error) || 'openclaw.json 保存失败')
    }
  } finally {
    saving.value = false
  }
}

watch(
  () => props.instanceId,
  () => {
    load().catch(() => {})
  },
  { immediate: true },
)
</script>

<template>
  <NSpin :show="loading">
    <div class="flex max-h-[calc(100vh-260px)] flex-col overflow-hidden">
      <div class="min-h-0 flex-1 space-y-4 overflow-y-auto pr-1">
        <section class="rounded-xl border border-[var(--desktop-border)] bg-[var(--desktop-card)] px-4 py-3">
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div class="min-w-0 flex-1 space-y-2">
              <div class="flex flex-wrap gap-2">
                <NTag size="small" :bordered="false" :type="mode === 'manual' ? 'warning' : 'info'">
                  模式 · {{ mode }}
                </NTag>
                <NTag size="small" :bordered="false" :type="syncStatusType">
                  同步 · {{ syncStatusLabel }}
                </NTag>
              </div>
              <div class="text-sm font-medium text-[var(--desktop-text)]">
                openclaw.json 工作区
              </div>
              <div class="text-xs leading-5 text-[var(--desktop-text-muted)]">
                {{ statusDescription }}
              </div>
              <div class="text-xs text-[var(--desktop-text-muted)]">
                远端路径：{{ configState?.remote_path || '尚未写入远端 openclaw.json' }}
              </div>
            </div>

            <NButton size="small" :disabled="saving" @click="load">
              刷新预览
            </NButton>
          </div>
        </section>

        <NAlert type="warning" size="small">
          三个 JSON 的关系：
          <strong>平台生成预览</strong>
          是系统根据模型、渠道等结构化配置生成的候选结果；
          <strong>当前生效配置预览</strong>
          是最终会被同步和部署的配置；
          <strong>手工 openclaw.json 编辑器</strong>
          只在
          <strong>manual</strong>
          模式下接管最终结果。
        </NAlert>

        <section class="rounded-xl border border-[var(--desktop-border)] bg-[var(--desktop-card)] p-4">
          <div class="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--desktop-border)] pb-4">
            <div class="min-w-0 flex-1">
              <div class="text-base font-semibold text-[var(--desktop-text)]">
                配置模式
              </div>
              <p class="mt-1 text-xs leading-5 text-[var(--desktop-text-muted)]">
                `generated` 会使用平台生成配置，`manual` 会让手工 JSON 接管最终生效配置。
              </p>
            </div>

            <NRadioGroup v-model:value="mode" size="small">
              <NRadioButton value="generated">平台生成</NRadioButton>
              <NRadioButton value="manual">手工维护</NRadioButton>
            </NRadioGroup>
          </div>

          <div class="mt-4 flex min-h-[520px] min-w-0 flex-col overflow-hidden">
            <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div class="text-xs text-[var(--desktop-text-muted)]">
                当前 Tab：{{ activeTab }}
              </div>

              <div class="flex flex-wrap items-center gap-2">
                <NButton
                  v-if="activeTab === 'generated' || activeTab === 'manual'"
                  size="small"
                  :disabled="saving"
                  @click="useGeneratedAsBase"
                >
                  {{ activeTab === 'manual' ? '载入生成配置' : '复制到手工编辑区' }}
                </NButton>
                <NButton
                  v-if="canFormatManual"
                  size="small"
                  :disabled="saving"
                  @click="formatManualText"
                >
                  格式化 JSON
                </NButton>
              </div>
            </div>

            <NTabs v-model:value="activeTab" type="line" animated class="desktop-openclaw-json-tabs">
              <NTabPane name="generated" tab="平台生成预览" display-directive="show">
                <div class="desktop-openclaw-json-pane">
                  <NCode
                    :code="generatedText"
                    language="json"
                    class="desktop-openclaw-json-code"
                  />
                </div>
              </NTabPane>

              <NTabPane name="effective" tab="当前生效配置预览" display-directive="show">
                <div class="desktop-openclaw-json-pane">
                  <NCode
                    :code="effectiveText"
                    language="json"
                    class="desktop-openclaw-json-code"
                  />
                </div>
              </NTabPane>

              <NTabPane name="manual" tab="手工 openclaw.json 编辑器" display-directive="show">
                <div class="desktop-openclaw-json-pane">
                  <NInput
                    v-model:value="manualText"
                    type="textarea"
                    :disabled="mode !== 'manual' || saving"
                    placeholder="切换到手工维护后可直接编辑 JSON"
                    class="desktop-openclaw-json-textarea"
                  />
                </div>
              </NTabPane>
            </NTabs>
          </div>
        </section>
      </div>

      <div class="mt-4 flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-[var(--desktop-border)] bg-white/95 pt-3 backdrop-blur">
        <div class="text-xs text-[var(--desktop-text-muted)]">
          保存后会同步远端配置；运行中的实例可能会自动重启。
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <NButton @click="emit('close')">关闭</NButton>
          <NButton v-if="mode === 'manual'" :disabled="saving" @click="formatManualText">
            格式化 JSON
          </NButton>
          <NButton type="primary" :loading="saving" @click="save">
            {{ saveButtonLabel }}
          </NButton>
        </div>
      </div>
    </div>
  </NSpin>
</template>

<style scoped>
:deep(.desktop-openclaw-json-tabs) {
  display: flex;
  flex: 1;
  min-height: 0;
  flex-direction: column;
}

:deep(.desktop-openclaw-json-tabs .n-tabs-pane-wrapper) {
  flex: 1;
  min-height: 0;
}

:deep(.desktop-openclaw-json-tabs .n-tab-pane) {
  height: 100%;
}

.desktop-openclaw-json-pane {
  height: 100%;
  min-height: 0;
  overflow: auto;
  border-radius: 18px;
  border: 1px solid var(--desktop-border);
  background: color-mix(in srgb, var(--desktop-card) 85%, white 15%);
}

:deep(.desktop-openclaw-json-code) {
  display: block;
  min-height: 100%;
}

:deep(.desktop-openclaw-json-code pre) {
  margin: 0;
  min-height: 100%;
  white-space: pre-wrap;
  word-break: break-word;
}

:deep(.desktop-openclaw-json-textarea),
:deep(.desktop-openclaw-json-textarea .n-input-wrapper),
:deep(.desktop-openclaw-json-textarea textarea) {
  height: 100%;
  min-height: 420px;
}

:deep(.desktop-openclaw-json-textarea textarea) {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  line-height: 1.6;
}
</style>
