<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NCode,
  NInput,
  NTabPane,
  NTabs,
  NRadioButton,
  NRadioGroup,
  NSpin,
  NSpace,
  useMessage,
} from 'naive-ui'
import {
  getOpenClawJsonConfig,
  updateOpenClawJsonConfig,
} from '../api/openclaw'
import type {
  OpenClawJsonConfigMode,
  OpenClawJsonConfigResponse,
} from '../types'

const props = defineProps<{ instanceId: string }>()
const emit = defineEmits<{ updated: [message: string] }>()

const message = useMessage()
const loading = ref(true)
const saving = ref(false)
const mode = ref<OpenClawJsonConfigMode>('generated')
const activeTab = ref<'generated' | 'effective' | 'manual'>('generated')
const manualText = ref('{}')
const configState = ref<OpenClawJsonConfigResponse | null>(null)

function stringifyJson(value: Record<string, unknown> | null | undefined) {
  return JSON.stringify(value ?? {}, null, 2)
}

function applyState(data: OpenClawJsonConfigResponse) {
  configState.value = data
  mode.value = data.mode
  manualText.value = stringifyJson(data.manual_config ?? data.effective_config)
}

const generatedText = computed(() => stringifyJson(configState.value?.generated_config))
const effectiveText = computed(() => stringifyJson(configState.value?.effective_config))

async function load() {
  loading.value = true
  try {
    applyState(await getOpenClawJsonConfig(props.instanceId))
  } catch {
    message.error('openclaw.json 加载失败')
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
  saving.value = true
  try {
    let config: Record<string, unknown> | null = null
    if (mode.value === 'manual') {
      config = JSON.parse(manualText.value) as Record<string, unknown>
      manualText.value = stringifyJson(config)
    }
    const data = await updateOpenClawJsonConfig(props.instanceId, {
      mode: mode.value,
      config,
    })
    applyState(data)
    if (data.remote_sync_error) {
      message.warning('配置已保存，但远端 openclaw.json 同步失败')
    } else {
      message.success('openclaw.json 已保存')
    }
    emit(
      'updated',
      mode.value === 'manual'
        ? '实例已切换到手工维护 openclaw.json，建议重启或重新部署后生效。'
        : '实例已恢复平台生成 openclaw.json，建议重启或重新部署后生效。',
    )
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    if (error instanceof SyntaxError) {
      message.error('JSON 解析失败，请先修正格式')
    } else {
      message.error(err.response?.data?.detail || '配置保存失败')
    }
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <NSpin :show="loading">
    <div class="flex flex-col gap-4">
      <NAlert type="warning" size="small">
        三个 JSON 的关系：
        <strong>平台生成预览</strong>
        是系统根据模型、渠道等结构化配置生成的候选结果；
        <strong>当前生效配置预览</strong>
        是最终会被同步和部署的配置；
        <strong>手工 openclaw.json 编辑器</strong>
        只在
        <strong>manual</strong>
        模式下接管最终结果。也就是说：
        <strong>generated = 生效配置跟随平台生成</strong>
        ，
        <strong>manual = 生效配置跟随手工 JSON</strong>
        。
      </NAlert>

      <NAlert
        v-if="configState?.remote_path"
        :type="configState.remote_sync_error ? 'warning' : 'success'"
        size="small"
      >
        {{ configState.remote_sync_error ? `远端同步失败：${configState.remote_sync_error}` : `远端配置已同步：${configState.remote_path}` }}
      </NAlert>

      <NCard title="配置模式" size="small">
        <NRadioGroup v-model:value="mode">
          <NRadioButton value="generated">平台生成</NRadioButton>
          <NRadioButton value="manual">手工维护</NRadioButton>
        </NRadioGroup>
      </NCard>

      <NCard title="openclaw.json 工作区" size="small" class="json-workspace-card">
        <template #header-extra>
          <NSpace>
            <NButton size="small" @click="load">刷新预览</NButton>
            <NButton
              v-if="activeTab === 'generated' || activeTab === 'manual'"
              size="small"
              @click="useGeneratedAsBase"
            >
              {{ activeTab === 'manual' ? '载入生成配置' : '复制到手工编辑区' }}
            </NButton>
            <NButton v-if="activeTab === 'manual'" size="small" @click="formatManualText">格式化</NButton>
          </NSpace>
        </template>
        <NTabs v-model:value="activeTab" type="line" animated class="json-workspace-tabs">
          <NTabPane name="generated" tab="平台生成预览" display-directive="show">
            <div class="json-pane-scroll">
              <NCode
                :code="generatedText"
                language="json"
                class="json-code-block"
              />
            </div>
          </NTabPane>

          <NTabPane name="effective" tab="当前生效配置预览" display-directive="show">
            <div class="json-pane-scroll">
              <NCode
                :code="effectiveText"
                language="json"
                class="json-code-block"
              />
            </div>
          </NTabPane>

          <NTabPane name="manual" tab="手工 openclaw.json 编辑器" display-directive="show">
            <div class="json-pane-scroll">
              <NInput
                v-model:value="manualText"
                type="textarea"
                :disabled="mode !== 'manual'"
                placeholder="切换到手工维护后可直接编辑 JSON"
                class="json-textarea"
              />
            </div>
          </NTabPane>
        </NTabs>
      </NCard>

      <NSpace justify="end">
        <NButton @click="load">重新加载</NButton>
        <NButton v-if="mode === 'manual'" @click="formatManualText">格式化 JSON</NButton>
        <NButton type="primary" :loading="saving" @click="save">
          {{ mode === 'manual' ? '保存手工配置' : '恢复平台生成配置' }}
        </NButton>
      </NSpace>
    </div>
  </NSpin>
</template>

<style scoped>
.json-workspace-card {
  height: calc(100vh - 19rem);
  min-height: 560px;
}

:deep(.json-workspace-card .n-card__content) {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

:deep(.json-workspace-tabs) {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

:deep(.json-workspace-tabs .n-tabs-pane-wrapper) {
  flex: 1;
  min-height: 0;
}

:deep(.json-workspace-tabs .n-tab-pane) {
  height: 100%;
}

.json-pane-scroll {
  height: 100%;
  overflow: auto;
}

.json-code-block {
  display: block;
  height: 100%;
  overflow: auto;
  white-space: pre-wrap;
}

.json-textarea {
  height: 100%;
}

:deep(.json-textarea .n-input-wrapper) {
  height: 100%;
  align-items: stretch;
}

:deep(.json-textarea textarea) {
  height: 100%;
  min-height: 100%;
  overflow: auto;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}

@media (max-width: 768px) {
  .json-workspace-card {
    height: calc(100vh - 16rem);
    min-height: 460px;
  }
}
</style>
