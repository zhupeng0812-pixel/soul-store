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
  NTag,
  useMessage,
} from 'naive-ui'

import { desktopApi } from '../api/desktop'
import type {
  DesktopRemoteCatalogModel,
  DesktopRemoteInstanceRequest,
  DesktopRemoteSoulSummary,
} from '../types'

const props = defineProps<{
  show: boolean
}>()

const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
  (e: 'created', request: DesktopRemoteInstanceRequest): void
}>()

const message = useMessage()
const form = reactive({
  name: '',
  reason: '',
  soulId: null as string | null,
  modelIds: [] as string[],
  defaultModelId: null as string | null,
  submitting: false,
})
const loadingOptions = ref(false)
const optionError = ref('')
const remoteModels = ref<DesktopRemoteCatalogModel[]>([])
const remoteSouls = ref<DesktopRemoteSoulSummary[]>([])

const modelOptions = computed(() =>
  remoteModels.value.map((model) => ({
    label: model.providerDisplayName
      ? `${model.displayName} · ${model.providerDisplayName}`
      : model.displayName,
    value: model.id,
  })),
)

const selectedModels = computed(() => {
  const selectedIds = new Set(form.modelIds)
  return remoteModels.value.filter((model) => selectedIds.has(model.id))
})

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

async function loadOptions() {
  loadingOptions.value = true
  optionError.value = ''
  try {
    const [models, souls] = await Promise.all([
      desktopApi.cloud.listRemoteModels(),
      desktopApi.cloud.listRemoteSouls(200),
    ])
    remoteModels.value = models
    remoteSouls.value = souls
    const firstModel = models[0] ?? null
    if (!form.modelIds.length && firstModel) {
      form.modelIds = [firstModel.id]
      form.defaultModelId = firstModel.id
    }
  } catch (error) {
    optionError.value = error instanceof Error ? error.message : '加载模型和灵魂配置失败'
  } finally {
    loadingOptions.value = false
  }
}

async function submit() {
  if (!form.name.trim()) {
    message.error('请先填写实例名称')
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
    const request = await desktopApi.cloud.requestRemoteInstance({
      name: form.name.trim(),
      reason: form.reason.trim() || null,
      soulId: form.soulId,
      models: form.modelIds,
      defaultModelId: form.defaultModelId,
    })
    emit('created', request)
    emit('update:show', false)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '提交远程实例申请失败')
  } finally {
    form.submitting = false
  }
}

watch(
  () => props.show,
  (visible) => {
    if (visible) {
      form.name = ''
      form.reason = ''
      form.soulId = null
      form.modelIds = []
      form.defaultModelId = null
      form.submitting = false
      loadOptions().catch(() => {})
      return
    }
    form.name = ''
    form.reason = ''
    form.soulId = null
    form.modelIds = []
    form.defaultModelId = null
    form.submitting = false
    loadingOptions.value = false
    optionError.value = ''
  },
)

watch(
  () => [...form.modelIds],
  (modelIds) => {
    if (!modelIds.length) {
      form.defaultModelId = null
      return
    }
    const fallbackModelId = modelIds[0] ?? null
    if (!form.defaultModelId || !modelIds.includes(form.defaultModelId)) {
      form.defaultModelId = fallbackModelId
    }
  },
)
</script>

<template>
  <NModal
    :show="show"
    preset="card"
    :style="{ width: '560px', maxWidth: 'calc(100vw - 32px)' }"
    title="申请远程 Claw 实例"
    @update:show="emit('update:show', $event)"
  >
    <NSpin :show="loadingOptions">
      <NForm label-placement="top">
        <NAlert v-if="optionError" type="error" class="mb-4">
          {{ optionError }}
        </NAlert>
        <NAlert
          v-else-if="!loadingOptions && !remoteModels.length"
          type="warning"
          class="mb-4"
        >
          当前云端还没有可选模型，请先在 Web 管理端配置模型后再申请远程实例。
        </NAlert>
        <NFormItem label="实例名称">
          <NInput v-model:value="form.name" placeholder="例如：Electron Phase 1 远程实例" />
        </NFormItem>
        <NFormItem label="申请说明">
          <NInput
            v-model:value="form.reason"
            type="textarea"
            :autosize="{ minRows: 3, maxRows: 5 }"
            placeholder="可选，记录这台远程实例的用途"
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
            placeholder="至少选择一个模型，聊天窗口可随时切换"
          />
        </NFormItem>
        <NFormItem label="默认模型">
          <NSelect
            v-model:value="form.defaultModelId"
            :options="defaultModelOptions"
            :disabled="!form.modelIds.length"
            placeholder="选择聊天窗口默认使用的模型"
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
            placeholder="可选，为这台远程实例绑定一个灵魂"
          />
        </NFormItem>
        <div class="desktop-panel-muted space-y-2 px-4 py-3 text-sm leading-7 text-[var(--desktop-muted)]">
          <div>申请提交后，soul-core 会按当前 Phase 1 策略默认同意，并自动为当前账号创建和部署远程实例。</div>
          <div>模型支持复数选择，聊天窗口里可以在这些已绑定模型之间切换。</div>
        </div>
      </NForm>
    </NSpin>
    <template #footer>
      <div class="flex justify-end gap-2">
        <NButton @click="emit('update:show', false)">取消</NButton>
        <NButton
          type="primary"
          strong
          :loading="form.submitting"
          :disabled="loadingOptions || !!optionError || !remoteModels.length"
          @click="submit"
        >
          提交申请
        </NButton>
      </div>
    </template>
  </NModal>
</template>
