<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  NButton,
  NCheckbox,
  NForm,
  NFormItem,
  NInput,
  NInputNumber,
  NSelect,
  NSpin,
  NTag,
  useMessage,
} from 'naive-ui'

import { desktopApi } from '../api/desktop'
import type {
  DesktopRemoteChannelSettings,
  DesktopRemoteChannelSettingsResponse,
} from '../types'
import {
  buildRemoteChannelConsoleLinks,
  channelListToText,
  channelTextToList,
  createDefaultRemoteChannelSettings,
  normalizeRemoteChannelSettingsResponse,
} from '../utils/remote-channel.mjs'
import { normalizeDesktopErrorMessage } from '../utils/remote-workspace.mjs'

type ChannelKey = 'dingtalk' | 'feishu' | 'discord'
type ConfigState = 'configured' | 'partial' | 'empty'
type TagType = 'success' | 'warning' | 'default' | 'info'

const props = defineProps<{
  instanceId: string
  serverUrl?: string | null
}>()

const emit = defineEmits<{
  (e: 'saved'): void
  (e: 'close'): void
}>()

const message = useMessage()
const loading = ref(false)
const saving = ref(false)
const configMode = ref<'generated' | 'manual'>('generated')
const activeChannel = ref<ChannelKey>('dingtalk')
const form = ref<DesktopRemoteChannelSettings>(
  createDefaultRemoteChannelSettings() as DesktopRemoteChannelSettings,
)
const savedSnapshot = ref<DesktopRemoteChannelSettings>(
  createDefaultRemoteChannelSettings() as DesktopRemoteChannelSettings,
)
const syncResult = ref<Pick<
  DesktopRemoteChannelSettingsResponse,
  | 'remote_synced'
  | 'remote_sync_error'
  | 'remote_path'
  | 'runtime_applied'
  | 'runtime_apply_action'
  | 'runtime_apply_error'
> | null>(null)

const channelDefinitions = [
  {
    key: 'dingtalk',
    label: '钉钉',
    description: '适合企业内工作流场景，支持会话隔离、媒体上传和异步回执等 connector 参数。',
    docUrl: 'https://github.com/DingTalk-Real-AI/dingtalk-openclaw-connector',
  },
  {
    key: 'feishu',
    label: '飞书',
    description: '支持 websocket 和 webhook，适合企业内部 IM 接入。',
    docUrl: 'https://docs.openclaw.ai/zh-CN/channels/feishu',
  },
  {
    key: 'discord',
    label: 'Discord',
    description: '适合公开社区机器人场景，常用控制项是私聊策略、群聊模式和 mention 规则。',
    docUrl: 'https://docs.openclaw.ai/zh-CN/channels/discord',
  },
] as const satisfies ReadonlyArray<{
  key: ChannelKey
  label: string
  description: string
  docUrl: string
}>

const consoleLinks = computed(() =>
  buildRemoteChannelConsoleLinks(props.serverUrl || '', props.instanceId),
)
const isManualMode = computed(() => configMode.value === 'manual')
const formDisabled = computed(() => loading.value || saving.value || isManualMode.value)

const feishuDmPolicyOptions = [
  { label: 'pairing', value: 'pairing' },
  { label: 'allowlist', value: 'allowlist' },
  { label: 'open', value: 'open' },
  { label: 'disabled', value: 'disabled' },
]

const feishuGroupPolicyOptions = [
  { label: 'open', value: 'open' },
  { label: 'allowlist', value: 'allowlist' },
  { label: 'disabled', value: 'disabled' },
]

const discordDmPolicyOptions = [
  { label: 'open', value: 'open' },
  { label: 'allowlist', value: 'allowlist' },
  { label: 'disabled', value: 'disabled' },
]

const discordGroupModeOptions = [
  { label: 'open', value: 'open' },
  { label: 'disabled', value: 'disabled' },
]

const dingtalkDmPolicyOptions = [
  { label: 'open', value: 'open' },
  { label: 'pairing', value: 'pairing' },
  { label: 'allowlist', value: 'allowlist' },
]

const dingtalkGroupPolicyOptions = [
  { label: 'open', value: 'open' },
  { label: 'allowlist', value: 'allowlist' },
]

function cloneSettings(settings: DesktopRemoteChannelSettings): DesktopRemoteChannelSettings {
  return {
    feishu: {
      ...settings.feishu,
      allow_from: [...settings.feishu.allow_from],
      group_allow_from: [...settings.feishu.group_allow_from],
    },
    discord: {
      ...settings.discord,
      allow_from: [...settings.discord.allow_from],
    },
    dingtalk: {
      ...settings.dingtalk,
      allow_from: [...settings.dingtalk.allow_from],
    },
  }
}

function getConfigState(key: ChannelKey, settings: DesktopRemoteChannelSettings): ConfigState {
  if (key === 'dingtalk') {
    const hasClientId = Boolean(settings.dingtalk.client_id.trim())
    const hasClientSecret = Boolean(settings.dingtalk.client_secret.trim())
    if (hasClientId && hasClientSecret) return 'configured'
    if (hasClientId || hasClientSecret) return 'partial'
    return 'empty'
  }

  if (key === 'feishu') {
    const hasAppId = Boolean(settings.feishu.app_id.trim())
    const hasSecret = Boolean(settings.feishu.app_secret.trim())
    if (hasAppId && hasSecret) return 'configured'
    if (hasAppId || hasSecret) return 'partial'
    return 'empty'
  }

  const hasToken = Boolean(settings.discord.token.trim())
  return hasToken ? 'configured' : 'empty'
}

function getConfigStateLabel(state: ConfigState) {
  if (state === 'configured') return '已配置'
  if (state === 'partial') return '配置不完整'
  return '待配置'
}

function getConfigStateType(state: ConfigState): TagType {
  if (state === 'configured') return 'success'
  if (state === 'partial') return 'warning'
  return 'default'
}

function isChannelEnabled(key: ChannelKey, settings: DesktopRemoteChannelSettings) {
  if (key === 'feishu') return settings.feishu.enabled
  if (key === 'discord') return settings.discord.enabled
  return settings.dingtalk.enabled
}

function getChannelSignature(key: ChannelKey, settings: DesktopRemoteChannelSettings) {
  if (key === 'feishu') return JSON.stringify(settings.feishu)
  if (key === 'discord') return JSON.stringify(settings.discord)
  return JSON.stringify(settings.dingtalk)
}

const activeChannelMeta = computed(
  () => channelDefinitions.find((item) => item.key === activeChannel.value) || channelDefinitions[0],
)

const currentChannelEnabled = computed({
  get: () => isChannelEnabled(activeChannel.value, form.value),
  set: (value: boolean) => {
    if (activeChannel.value === 'feishu') {
      form.value.feishu.enabled = value
      return
    }
    if (activeChannel.value === 'discord') {
      form.value.discord.enabled = value
      return
    }
    form.value.dingtalk.enabled = value
  },
})

const feishuAllowFromText = computed({
  get: () => channelListToText(form.value.feishu.allow_from),
  set: (value: string) => {
    form.value.feishu.allow_from = channelTextToList(value)
  },
})

const feishuGroupAllowFromText = computed({
  get: () => channelListToText(form.value.feishu.group_allow_from),
  set: (value: string) => {
    form.value.feishu.group_allow_from = channelTextToList(value)
  },
})

const discordAllowFromText = computed({
  get: () => channelListToText(form.value.discord.allow_from),
  set: (value: string) => {
    form.value.discord.allow_from = channelTextToList(value)
  },
})

const dingtalkAllowFromText = computed({
  get: () => channelListToText(form.value.dingtalk.allow_from),
  set: (value: string) => {
    form.value.dingtalk.allow_from = channelTextToList(value)
  },
})

const channelDirtyMap = computed(() => ({
  dingtalk:
    getChannelSignature('dingtalk', form.value) !== getChannelSignature('dingtalk', savedSnapshot.value),
  feishu:
    getChannelSignature('feishu', form.value) !== getChannelSignature('feishu', savedSnapshot.value),
  discord:
    getChannelSignature('discord', form.value) !== getChannelSignature('discord', savedSnapshot.value),
}))

const channelCards = computed(() =>
  channelDefinitions.map((item) => {
    const state = getConfigState(item.key, form.value)
    const enabled = isChannelEnabled(item.key, form.value)
    return {
      ...item,
      state,
      stateLabel: getConfigStateLabel(state),
      stateType: getConfigStateType(state),
      enabled,
      enabledLabel: enabled ? '启用中' : '未启用',
      enabledType: (enabled ? 'info' : 'default') as TagType,
      dirty: channelDirtyMap.value[item.key],
      active: activeChannel.value === item.key,
    }
  }),
)

const enabledChannelCount = computed(() =>
  channelDefinitions.filter((item) => isChannelEnabled(item.key, form.value)).length,
)

const configuredChannelCount = computed(() =>
  channelDefinitions.filter((item) => getConfigState(item.key, form.value) === 'configured').length,
)

const activeChannelConfigState = computed(() => getConfigState(activeChannel.value, form.value))
const activeChannelConfigLabel = computed(() => getConfigStateLabel(activeChannelConfigState.value))
const activeChannelConfigType = computed(() => getConfigStateType(activeChannelConfigState.value))
const feishuUsesWebhook = computed(() => form.value.feishu.connection_mode === 'webhook')

const syncStatusLabel = computed(() => {
  const data = syncResult.value
  if (!data?.remote_path) return '未同步'
  if (data.remote_sync_error) return '同步失败'
  if (data.runtime_apply_error) return '已同步，自动应用失败'
  if (data.runtime_applied) return '已同步，实例已生效'
  return '已同步，等待实例重启'
})

const syncStatusType = computed(() => {
  const data = syncResult.value
  if (!data?.remote_path) return 'default'
  if (data.remote_sync_error || data.runtime_apply_error) return 'warning'
  if (data.runtime_applied) return 'success'
  return 'info'
})

const statusTitle = computed(() => {
  if (isManualMode.value) {
    return '当前实例由 manual openclaw.json 接管，结构化渠道表单不会修改最终生效配置。'
  }
  return '当前实例使用平台生成配置，结构化渠道表单会进入最终生效配置。'
})

const statusDescription = computed(() => {
  const data = syncResult.value
  if (!data?.remote_path) {
    return '当前尚未同步到远端 openclaw.json。复杂字段、多账号和高级路由规则请转到 Web 端 openclaw.json。'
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
    return `远端配置已同步，实例已自动${action}。复杂字段仍建议通过 Web 端 openclaw.json 管理。`
  }
  return '远端配置已同步，但实例当前未运行；下次启动或部署时生效。复杂字段仍建议通过 Web 端 openclaw.json 管理。'
})

function resetState() {
  const next = createDefaultRemoteChannelSettings() as DesktopRemoteChannelSettings
  activeChannel.value = 'dingtalk'
  configMode.value = 'generated'
  form.value = cloneSettings(next)
  savedSnapshot.value = cloneSettings(next)
  syncResult.value = null
}

function hydrate(data: DesktopRemoteChannelSettingsResponse) {
  const normalized = normalizeRemoteChannelSettingsResponse(
    data,
  ) as DesktopRemoteChannelSettingsResponse
  const next = cloneSettings({
    feishu: { ...normalized.feishu },
    discord: { ...normalized.discord },
    dingtalk: { ...normalized.dingtalk },
  } as DesktopRemoteChannelSettings)
  configMode.value = normalized.config_mode as 'generated' | 'manual'
  form.value = next
  savedSnapshot.value = cloneSettings(next)
  syncResult.value = {
    remote_synced: normalized.remote_synced,
    remote_sync_error: normalized.remote_sync_error,
    remote_path: normalized.remote_path,
    runtime_applied: normalized.runtime_applied,
    runtime_apply_action: normalized.runtime_apply_action,
    runtime_apply_error: normalized.runtime_apply_error,
  }
}

async function load() {
  if (!props.instanceId) {
    resetState()
    return
  }

  loading.value = true
  try {
    hydrate(await desktopApi.cloud.getRemoteChannelSettings(props.instanceId))
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error) || '渠道配置加载失败')
  } finally {
    loading.value = false
  }
}

async function openExternalUrl(url: string, fallbackMessage: string) {
  if (!url) {
    message.error(fallbackMessage)
    return
  }
  try {
    await desktopApi.app.openExternal(url)
  } catch (error) {
    message.error(normalizeDesktopErrorMessage(error) || fallbackMessage)
  }
}

async function openChannelsPage() {
  await openExternalUrl(consoleLinks.value.channelsUrl, '无法打开 Web 渠道页')
}

async function openOpenclawJsonPage() {
  await openExternalUrl(consoleLinks.value.openclawJsonUrl, '无法打开 openclaw.json 页面')
}

async function openActiveChannelDocs() {
  await openExternalUrl(activeChannelMeta.value.docUrl, '无法打开渠道文档')
}

async function save() {
  if (!props.instanceId || isManualMode.value) return

  saving.value = true
  try {
    const data = await desktopApi.cloud.updateRemoteChannelSettings(props.instanceId, form.value)
    hydrate(data)
    if (data.remote_sync_error) {
      message.warning('渠道配置已保存，但远端 openclaw.json 同步失败')
    } else if (data.runtime_apply_error) {
      message.warning('渠道配置已同步到远端，但自动重启失败')
    } else if (data.runtime_applied) {
      message.success('渠道配置已同步并自动重启实例')
    } else {
      message.success('渠道配置已保存到远端，等待下次启动生效')
    }
    emit('saved')
  } catch (error) {
    const detail = normalizeDesktopErrorMessage(error) || '渠道配置保存失败'
    message.error(detail)
    if (detail.includes('manual')) {
      await load()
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
        <section
          class="rounded-xl border px-4 py-3"
          :class="
            isManualMode
              ? 'border-amber-200 bg-amber-50'
              : 'border-[var(--desktop-border)] bg-[var(--desktop-card)]'
          "
        >
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div class="min-w-0 flex-1 space-y-2">
              <div class="flex flex-wrap gap-2">
                <NTag size="small" :bordered="false" :type="isManualMode ? 'warning' : 'info'">
                  模式 · {{ configMode }}
                </NTag>
                <NTag size="small" :bordered="false" :type="syncStatusType">
                  同步 · {{ syncStatusLabel }}
                </NTag>
                <NTag size="small" :bordered="false" type="default">
                  启用渠道 · {{ enabledChannelCount }}
                </NTag>
                <NTag size="small" :bordered="false" type="default">
                  已配置渠道 · {{ configuredChannelCount }}
                </NTag>
              </div>
              <div class="text-sm font-medium text-[var(--desktop-text)]">
                {{ statusTitle }}
              </div>
              <div class="text-xs leading-5 text-[var(--desktop-text-muted)]">
                {{ statusDescription }}
              </div>
              <div class="text-xs text-[var(--desktop-text-muted)]">
                远端路径：{{ syncResult?.remote_path || '尚未写入远端 openclaw.json' }}
              </div>
            </div>

            <div class="flex flex-wrap items-center gap-2">
              <NButton
                secondary
                size="small"
                :disabled="!consoleLinks.channelsUrl"
                @click="openChannelsPage"
              >
                Web 渠道页
              </NButton>
              <NButton
                tertiary
                size="small"
                :disabled="!consoleLinks.openclawJsonUrl"
                @click="openOpenclawJsonPage"
              >
                openclaw.json
              </NButton>
            </div>
          </div>
        </section>

        <section class="rounded-xl border border-[var(--desktop-border)] bg-[var(--desktop-card)] p-3">
          <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <div class="text-sm font-medium text-[var(--desktop-text)]">渠道</div>
              <div class="text-xs text-[var(--desktop-text-muted)]">
                渠道可扩展，点击卡片切换当前编辑目标。
              </div>
            </div>
            <div class="text-xs text-[var(--desktop-text-muted)]">
              当前编辑：{{ activeChannelMeta.label }}
            </div>
          </div>

          <div class="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            <button
              v-for="item in channelCards"
              :key="item.key"
              type="button"
              class="relative rounded-lg border px-3 py-3 text-left transition-colors"
              :class="
                item.active
                  ? 'border-[var(--desktop-primary)] bg-[var(--desktop-primary-soft)]'
                  : 'border-[var(--desktop-border)] bg-white hover:border-[var(--desktop-primary)]/50'
              "
              @click="activeChannel = item.key"
            >
              <span
                v-if="item.dirty && !isManualMode"
                class="absolute right-2 top-2 h-2 w-2 rounded-full bg-[var(--desktop-primary)]"
              />
              <div class="text-sm font-medium text-[var(--desktop-text)]">
                {{ item.label }}
              </div>
              <div class="mt-2 flex flex-wrap gap-1">
                <NTag size="small" :bordered="false" :type="item.enabledType">
                  {{ item.enabledLabel }}
                </NTag>
                <NTag size="small" :bordered="false" :type="item.stateType">
                  {{ item.stateLabel }}
                </NTag>
              </div>
            </button>
          </div>
        </section>

        <section class="rounded-xl border border-[var(--desktop-border)] bg-[var(--desktop-card)] p-4">
          <div class="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--desktop-border)] pb-4">
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-2">
                <h3 class="text-base font-semibold text-[var(--desktop-text)]">
                  {{ activeChannelMeta.label }}
                </h3>
                <NTag size="small" :bordered="false" :type="activeChannelConfigType">
                  {{ activeChannelConfigLabel }}
                </NTag>
              </div>
              <p class="mt-1 text-xs leading-5 text-[var(--desktop-text-muted)]">
                {{ activeChannelMeta.description }}
              </p>
            </div>

            <div class="flex flex-wrap items-center gap-2">
              <NCheckbox
                v-model:checked="currentChannelEnabled"
                size="small"
                :disabled="formDisabled"
              >
                启用
              </NCheckbox>
              <NButton
                v-if="activeChannelMeta.docUrl"
                quaternary
                size="small"
                @click="openActiveChannelDocs"
              >
                文档
              </NButton>
            </div>
          </div>

          <NForm label-placement="top" size="small" class="mt-4 space-y-5">
            <template v-if="activeChannel === 'feishu'">
              <section class="space-y-3">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">基础凭据</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    先配置 App ID 与 Secret，Bot 名称用于覆盖默认显示名称。
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  <NFormItem label="App ID">
                    <NInput
                      v-model:value="form.feishu.app_id"
                      :disabled="formDisabled"
                      placeholder="cli_xxx"
                    />
                  </NFormItem>
                  <NFormItem label="App Secret">
                    <NInput
                      v-model:value="form.feishu.app_secret"
                      :disabled="formDisabled"
                      type="password"
                      show-password-on="click"
                      placeholder="飞书应用密钥"
                    />
                  </NFormItem>
                  <NFormItem label="Bot 名称">
                    <NInput
                      v-model:value="form.feishu.bot_name"
                      :disabled="formDisabled"
                      placeholder="可选，显示名称覆盖"
                    />
                  </NFormItem>
                </div>
              </section>

              <section class="space-y-3 border-t border-[var(--desktop-border)] pt-4">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">接入方式</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    根据接入模式决定是否需要 webhook 验证字段。
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  <NFormItem label="连接模式">
                    <NSelect
                      v-model:value="form.feishu.connection_mode"
                      :disabled="formDisabled"
                      :options="[
                        { label: 'websocket', value: 'websocket' },
                        { label: 'webhook', value: 'webhook' },
                      ]"
                    />
                  </NFormItem>
                  <NFormItem label="自定义 Domain">
                    <NInput
                      v-model:value="form.feishu.domain"
                      :disabled="formDisabled"
                      placeholder="可选，自定义飞书 OpenAPI 域名"
                    />
                  </NFormItem>
                  <template v-if="feishuUsesWebhook">
                    <NFormItem label="Verification Token">
                      <NInput
                        v-model:value="form.feishu.verification_token"
                        :disabled="formDisabled"
                        placeholder="Webhook 模式必填"
                      />
                    </NFormItem>
                    <NFormItem label="Encrypt Key">
                      <NInput
                        v-model:value="form.feishu.encrypt_key"
                        :disabled="formDisabled"
                        placeholder="可选，用于加密事件回调"
                      />
                    </NFormItem>
                  </template>
                </div>
              </section>

              <section class="space-y-3 border-t border-[var(--desktop-border)] pt-4">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">访问策略</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    定义私聊和群聊的默认放行策略。
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  <NFormItem label="私聊策略">
                    <NSelect
                      v-model:value="form.feishu.dm_policy"
                      :disabled="formDisabled"
                      :options="feishuDmPolicyOptions"
                    />
                  </NFormItem>
                  <NFormItem label="群聊策略">
                    <NSelect
                      v-model:value="form.feishu.group_policy"
                      :disabled="formDisabled"
                      :options="feishuGroupPolicyOptions"
                    />
                  </NFormItem>
                </div>
              </section>

              <section class="space-y-3 border-t border-[var(--desktop-border)] pt-4">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">名单与群组</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    文本域使用逐行输入；更复杂规则请转到 openclaw.json。
                  </div>
                </div>
                <div class="grid gap-3">
                  <NFormItem label="私聊 allowFrom">
                    <NInput
                      v-model:value="feishuAllowFromText"
                      :disabled="formDisabled"
                      type="textarea"
                      :autosize="{ minRows: 3, maxRows: 6 }"
                      placeholder="每行一个 ID 或名称"
                    />
                  </NFormItem>
                  <NFormItem label="群聊 groupAllowFrom">
                    <NInput
                      v-model:value="feishuGroupAllowFromText"
                      :disabled="formDisabled"
                      type="textarea"
                      :autosize="{ minRows: 2, maxRows: 5 }"
                      placeholder="每行一个群 ID；更复杂规则请用 openclaw.json 编辑器"
                    />
                  </NFormItem>
                </div>
              </section>
            </template>

            <template v-else-if="activeChannel === 'discord'">
              <section class="space-y-3">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">基础凭据</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    Discord 只需要 Bot Token，配置完成后再补充访问策略。
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  <NFormItem label="Bot Token">
                    <NInput
                      v-model:value="form.discord.token"
                      :disabled="formDisabled"
                      type="password"
                      show-password-on="click"
                      placeholder="Discord Bot Token"
                    />
                  </NFormItem>
                </div>
              </section>

              <section class="space-y-3 border-t border-[var(--desktop-border)] pt-4">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">访问策略</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    控制私聊策略、群聊模式与 mention 触发规则。
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  <NFormItem label="私聊策略">
                    <NSelect
                      v-model:value="form.discord.dm_policy"
                      :disabled="formDisabled"
                      :options="discordDmPolicyOptions"
                    />
                  </NFormItem>
                  <NFormItem label="群聊模式">
                    <NSelect
                      v-model:value="form.discord.group_mode"
                      :disabled="formDisabled"
                      :options="discordGroupModeOptions"
                    />
                  </NFormItem>
                  <NFormItem label="提及要求">
                    <NCheckbox v-model:checked="form.discord.require_mention" :disabled="formDisabled">
                      群聊默认要求 @ 机器人
                    </NCheckbox>
                  </NFormItem>
                </div>
              </section>

              <section class="space-y-3 border-t border-[var(--desktop-border)] pt-4">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">名单与群组</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    allowlist 以逐行文本维护；高级规则请转 openclaw.json。
                  </div>
                </div>
                <div class="grid gap-3">
                  <NFormItem label="私聊 allowFrom">
                    <NInput
                      v-model:value="discordAllowFromText"
                      :disabled="formDisabled"
                      type="textarea"
                      :autosize="{ minRows: 2, maxRows: 5 }"
                      placeholder="每行一个用户 ID；更复杂 allowlist 请用 openclaw.json 编辑器"
                    />
                  </NFormItem>
                </div>
              </section>
            </template>

            <template v-else>
              <section class="space-y-3">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">基础凭据</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    钉钉 connector 的插件安装信息由平台注入，这里只维护应用凭据。
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  <NFormItem label="Client ID">
                    <NInput
                      v-model:value="form.dingtalk.client_id"
                      :disabled="formDisabled"
                      placeholder="钉钉应用 clientId"
                    />
                  </NFormItem>
                  <NFormItem label="Client Secret">
                    <NInput
                      v-model:value="form.dingtalk.client_secret"
                      :disabled="formDisabled"
                      type="password"
                      show-password-on="click"
                      placeholder="钉钉应用 clientSecret"
                    />
                  </NFormItem>
                </div>
              </section>

              <section class="space-y-3 border-t border-[var(--desktop-border)] pt-4">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">访问策略</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    控制私聊/群聊放行规则，allowlist 通过逐行文本维护。
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  <NFormItem label="私聊策略">
                    <NSelect
                      v-model:value="form.dingtalk.dm_policy"
                      :disabled="formDisabled"
                      :options="dingtalkDmPolicyOptions"
                    />
                  </NFormItem>
                  <NFormItem label="群聊策略">
                    <NSelect
                      v-model:value="form.dingtalk.group_policy"
                      :disabled="formDisabled"
                      :options="dingtalkGroupPolicyOptions"
                    />
                  </NFormItem>
                </div>
                <div class="grid gap-3">
                  <NFormItem label="私聊 allowFrom">
                    <NInput
                      v-model:value="dingtalkAllowFromText"
                      :disabled="formDisabled"
                      type="textarea"
                      :autosize="{ minRows: 3, maxRows: 6 }"
                      placeholder="每行一个 senderId；allowlist 模式下生效"
                    />
                  </NFormItem>
                </div>
              </section>

              <section class="space-y-3 border-t border-[var(--desktop-border)] pt-4">
                <div>
                  <div class="text-sm font-medium text-[var(--desktop-text)]">运行说明</div>
                  <div class="text-xs text-[var(--desktop-text-muted)]">
                    会话超时时间控制单轮会话保持时长，connector token 由平台在运行时自动注入。
                  </div>
                </div>
                <div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                  <NFormItem label="Session Timeout (ms)">
                    <NInputNumber
                      v-model:value="form.dingtalk.session_timeout_ms"
                      :disabled="formDisabled"
                      :min="1000"
                      :step="60000"
                      class="w-full"
                    />
                  </NFormItem>
                  <NFormItem label="异步回执文本" class="md:col-span-2 xl:col-span-1">
                    <NInput
                      v-model:value="form.dingtalk.ack_text"
                      :disabled="formDisabled"
                      placeholder="异步模式下给用户的即时回执，留空使用插件默认值"
                    />
                  </NFormItem>
                  <NFormItem label="系统提示词" class="md:col-span-2 xl:col-span-3">
                    <NInput
                      v-model:value="form.dingtalk.system_prompt"
                      :disabled="formDisabled"
                      type="textarea"
                      :autosize="{ minRows: 3, maxRows: 6 }"
                      placeholder="可选，附加到钉钉渠道请求前的系统提示词"
                    />
                  </NFormItem>
                </div>
                <div class="grid gap-3 pt-1 md:grid-cols-2">
                  <NCheckbox
                    v-model:checked="form.dingtalk.separate_session_by_conversation"
                    :disabled="formDisabled"
                  >
                    单聊/群聊/不同群拆分独立会话
                  </NCheckbox>
                  <NCheckbox
                    v-model:checked="form.dingtalk.shared_memory_across_conversations"
                    :disabled="formDisabled"
                  >
                    跨会话共享记忆
                  </NCheckbox>
                  <NCheckbox
                    v-model:checked="form.dingtalk.enable_media_upload"
                    :disabled="formDisabled"
                  >
                    启用媒体上传与附件处理
                  </NCheckbox>
                  <NCheckbox
                    v-model:checked="form.dingtalk.async_mode"
                    :disabled="formDisabled"
                  >
                    启用异步模式
                  </NCheckbox>
                </div>
                <div class="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-6 text-amber-900">
                  平台会自动把实例的 gateway token 注入钉钉 connector。私聊/群聊放行策略和会话隔离参数会直接写入
                  <strong>channels.dingtalk-connector</strong>。
                </div>
              </section>
            </template>
          </NForm>
        </section>
      </div>

      <div class="mt-4 flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-[var(--desktop-border)] bg-white/95 pt-3 backdrop-blur">
        <div class="flex flex-wrap items-center gap-2">
          <NButton :disabled="saving" size="small" @click="load">刷新</NButton>
          <NButton
            secondary
            size="small"
            :disabled="!consoleLinks.channelsUrl"
            @click="openChannelsPage"
          >
            Web 渠道页
          </NButton>
          <NButton
            tertiary
            size="small"
            :disabled="!consoleLinks.openclawJsonUrl"
            @click="openOpenclawJsonPage"
          >
            openclaw.json
          </NButton>
          <NButton
            v-if="activeChannelMeta.docUrl"
            quaternary
            size="small"
            @click="openActiveChannelDocs"
          >
            文档
          </NButton>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <NButton @click="emit('close')">关闭</NButton>
          <NButton
            v-if="isManualMode"
            type="primary"
            @click="openOpenclawJsonPage"
          >
            打开 openclaw.json
          </NButton>
          <NButton
            v-else
            type="primary"
            :loading="saving"
            @click="save"
          >
            保存
          </NButton>
        </div>
      </div>
    </div>
  </NSpin>
</template>
