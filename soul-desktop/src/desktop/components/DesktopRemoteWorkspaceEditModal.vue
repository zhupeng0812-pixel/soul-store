<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NSelect,
  NSpin,
  NTabPane,
  NTabs,
  NTag,
  useMessage,
} from 'naive-ui'

import { desktopApi } from '../api/desktop'
import DesktopRemoteChannelConfigPanel from './DesktopRemoteChannelConfigPanel.vue'
import DesktopRemoteOpenClawJsonEditor from './DesktopRemoteOpenClawJsonEditor.vue'
import type {
  DesktopRemoteCatalogModel,
  DesktopRemoteInstanceModelBinding,
  DesktopRemoteSoulSummary,
  DesktopRemoteWorkspaceSummary,
} from '../types'
import { normalizeDesktopErrorMessage, normalizeRemoteInstanceId } from '../utils/remote-workspace.mjs'

const props = defineProps<{
  show: boolean
  summary: DesktopRemoteWorkspaceSummary | null
}>()

const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
  (e: 'updated', summary: DesktopRemoteWorkspaceSummary): void
  (e: 'refreshed', summary: DesktopRemoteWorkspaceSummary): void
}>()

const message = useMessage()
const activeTab = ref<'workspace' | 'channels' | 'openclaw-json'>('workspace')
const form = reactive({
  name: '',
  soulId: null as string | null,
  modelIds: [] as string[],
  defaultModelId: null as string | null,
  submitting: false,
})
const loadingOptions = ref(false)
const optionError = ref('')
const remoteModels = ref<DesktopRemoteCatalogModel[]>([])
const remoteSouls = ref<DesktopRemoteSoulSummary[]>([])
const remoteBindings = ref<DesktopRemoteInstanceModelBinding[]>([])

const instanceId = computed(() => props.summary?.workspace.remoteInstanceId || '')
const serverUrl = computed(() => props.summary?.workspace.serverOrigin || '')

const selectedModels = computed(() => {
  const selectedIds = new Set(form.modelIds)
  return remoteModels.value.filter((model) => selectedIds.has(model.id))
})

const modelOptions = computed(() =>
  remoteModels.value.map((model) => ({
    label: model.providerDisplayName
      ? `${model.displayName} · ${model.providerDisplayName}`
      : model.displayName,
    value: model.id,
  })),
)

const defaultModelOptions = computed(() =>
  selectedModels.value.map((model) => ({
    label: model.providerDisplayName
      ? `${model.displayName} · ${model.providerDisplayName}`
      : model.displayName,
    value: model.id,
  })),
)

const soulOptions = computed(() =>
  remoteSouls.value.map((soul) => ({
    label: soul.name,
    value: soul.id,
  })),
)

function resetForm() {
  activeTab.value = 'workspace'
  form.name = ''
  form.soulId = null
  form.modelIds = []
  form.defaultModelId = null
  form.submitting = false
  loadingOptions.value = false
  optionError.value = ''
  remoteModels.value = []
  remoteSouls.value = []
  remoteBindings.value = []
}

async function loadOptions() {
  if (!instanceId.value) {
    resetForm()
    return
  }

  loadingOptions.value = true
  optionError.value = ''
  try {
    const [models, souls, bindings] = await Promise.all([
      desktopApi.cloud.listRemoteModels(),
      desktopApi.cloud.listRemoteSouls(200),
      desktopApi.cloud.listRemoteInstanceModels(instanceId.value),
    ])
    remoteModels.value = models
    remoteSouls.value = souls
    remoteBindings.value = bindings
    form.name = props.summary?.workspace.name || ''
    form.soulId = props.summary?.soulId || null

    if (bindings.length) {
      form.modelIds = bindings.map((item) => item.modelId).filter(Boolean)
      form.defaultModelId =
        bindings.find((item) => item.isDefault)?.modelId ||
        form.modelIds[0] ||
        null
    } else {
      const firstModel = models[0] ?? null
      form.modelIds = firstModel ? [firstModel.id] : []
      form.defaultModelId = firstModel?.id || null
    }
  } catch (error) {
    optionError.value = normalizeDesktopErrorMessage(error) || '加载远程实例配置失败'
  } finally {
    loadingOptions.value = false
  }
}

async function submit() {
  if (!instanceId.value) return
  const trimmedName = form.name.trim()
  if (!trimmedName) {
    message.error('请输入工作区名称')
    return
  }
  if (!form.modelIds.length) {
    message.error('请至少选择一个模型')
    return
  }
  if (!form.defaultModelId || !form.modelIds.includes(form.defaultModelId)) {
    message.error('请为远程实例选择一个默认模型')
    return
  }

  form.submitting = true
  try {
    const summary = await desktopApi.cloud.updateRemoteWorkspace(instanceId.value, {
      name: trimmedName,
      soulId: form.soulId,
      modelIds: form.modelIds,
      defaultModelId: form.defaultModelId,
    })
    message.success('远程实例配置已更新，正在重新部署')
    emit('updated', summary)
    emit('update:show', false)
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error) || '更新远程实例配置失败')
  } finally {
    form.submitting = false
  }
}

async function refreshSummary() {
  const normalizedInstanceId = normalizeRemoteInstanceId(instanceId.value)
  if (!normalizedInstanceId) return null
  const summaries = await desktopApi.cloud.listRemoteWorkspaces()
  return (
    summaries.find(
      (item) =>
        normalizeRemoteInstanceId(item.workspace.remoteInstanceId) === normalizedInstanceId,
    ) || null
  )
}

async function handleRemoteConfigSaved() {
  try {
    const summary = await refreshSummary()
    if (summary) {
      emit('refreshed', summary)
    }
  } catch (error) {
    message.warning(
      normalizeDesktopErrorMessage(error) || '远程配置已保存，远程实例状态将在下次刷新后更新',
    )
  }
}

watch(
  () => props.show,
  (visible) => {
    if (visible) {
      loadOptions().catch(() => {})
      return
    }
    resetForm()
  },
)

watch(
  () => props.summary?.workspace.remoteInstanceId,
  (nextInstanceId, previousInstanceId) => {
    if (!props.show) return
    if (nextInstanceId && nextInstanceId !== previousInstanceId) {
      loadOptions().catch(() => {})
    }
  },
)

watch(
  () => [...form.modelIds],
  (modelIds) => {
    if (!modelIds.length) {
      form.defaultModelId = null
      return
    }
    if (!form.defaultModelId || !modelIds.includes(form.defaultModelId)) {
      form.defaultModelId = modelIds[0] || null
    }
  },
)
</script>

<template>
  <NModal
    :show="show"
    preset="card"
    :style="{
      width: '920px',
      maxWidth: 'calc(100vw - 32px)',
      maxHeight: 'calc(100vh - 32px)',
    }"
    title="修改远程实例配置"
    @update:show="emit('update:show', $event)"
  >
    <NTabs v-model:value="activeTab" type="line" animated>
      <NTabPane name="workspace" tab="基础配置">
        <div class="max-h-[calc(100vh-260px)] overflow-y-auto pr-1">
          <NSpin :show="loadingOptions">
            <NForm label-placement="top">
              <NAlert v-if="optionError" type="error" class="mb-4">
                {{ optionError }}
              </NAlert>
              <NAlert v-else type="info" class="mb-4">
                保存后会重新部署这台远程实例的配置，bridge 可能会短暂离线。
              </NAlert>
              <NFormItem label="当前实例">
                <div class="desktop-panel-muted flex min-h-[44px] items-center px-4 text-sm text-[var(--desktop-text)]">
                  {{ summary?.workspace.name || '未选择实例' }}
                </div>
              </NFormItem>
              <NFormItem label="工作区名称">
                <NInput
                  v-model:value="form.name"
                  maxlength="255"
                  show-count
                  placeholder="输入远程工作区名称"
                />
              </NFormItem>
              <NFormItem label="模型选择">
                <NSelect
                  v-model:value="form.modelIds"
                  multiple
                  filterable
                  clearable
                  max-tag-count="responsive"
                  :options="modelOptions"
                  placeholder="至少选择一个模型"
                />
              </NFormItem>
              <NFormItem label="默认模型">
                <NSelect
                  v-model:value="form.defaultModelId"
                  :options="defaultModelOptions"
                  :disabled="!form.modelIds.length"
                  placeholder="选择默认模型"
                />
              </NFormItem>
              <div v-if="selectedModels.length" class="mb-4 flex flex-wrap gap-2">
                <NTag
                  v-for="model in selectedModels"
                  :key="model.id"
                  size="small"
                  :type="form.defaultModelId === model.id ? 'primary' : 'default'"
                  :bordered="false"
                >
                  {{ form.defaultModelId === model.id ? `默认 · ${model.displayName}` : model.displayName }}
                </NTag>
              </div>
              <NFormItem label="绑定灵魂">
                <NSelect
                  v-model:value="form.soulId"
                  filterable
                  clearable
                  :options="soulOptions"
                  placeholder="可选，重新绑定或解绑灵魂"
                />
              </NFormItem>
            </NForm>
          </NSpin>
        </div>
      </NTabPane>

      <NTabPane name="channels" tab="渠道配置">
        <DesktopRemoteChannelConfigPanel
          v-if="instanceId"
          :instance-id="instanceId"
          :server-url="serverUrl"
          @saved="handleRemoteConfigSaved"
          @close="emit('update:show', false)"
        />
        <NAlert v-else type="warning">
          当前没有可编辑的远程实例。
        </NAlert>
      </NTabPane>

      <NTabPane name="openclaw-json" tab="openclaw.json">
        <DesktopRemoteOpenClawJsonEditor
          v-if="instanceId"
          :instance-id="instanceId"
          @saved="handleRemoteConfigSaved"
          @close="emit('update:show', false)"
        />
        <NAlert v-else type="warning">
          当前没有可编辑的远程实例。
        </NAlert>
      </NTabPane>
    </NTabs>

    <template v-if="activeTab === 'workspace'" #footer>
      <div class="flex justify-end gap-2">
        <NButton @click="emit('update:show', false)">
          {{ activeTab === 'workspace' ? '取消' : '关闭' }}
        </NButton>
        <NButton
          v-if="activeTab === 'workspace'"
          type="primary"
          strong
          :loading="form.submitting"
          @click="submit"
        >
          保存并重新部署
        </NButton>
      </div>
    </template>
  </NModal>
</template>
