<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCheckbox,
  NCollapse,
  NCollapseItem,
  NForm,
  NFormItem,
  NInput,
  NInputNumber,
  NSelect,
  NSpin,
  NSpace,
  NTag,
  useMessage,
} from 'naive-ui'
import {
  getOpenClawChannelSettings,
  updateOpenClawChannelSettings,
} from '../api/openclaw'
import type {
  OpenClawChannelSettings,
  OpenClawChannelSettingsResponse,
} from '../types'

const props = defineProps<{ instanceId: string }>()
const emit = defineEmits<{ updated: [message: string] }>()

const message = useMessage()
const loading = ref(true)
const saving = ref(false)
const expandedPanels = ref<string[]>(['feishu'])
const syncResult = ref<Pick<OpenClawChannelSettingsResponse, 'remote_synced' | 'remote_sync_error' | 'remote_path' | 'runtime_applied' | 'runtime_apply_action' | 'runtime_apply_error'> | null>(null)

function createDefaultSettings(): OpenClawChannelSettings {
  return {
    feishu: {
      enabled: false,
      app_id: '',
      app_secret: '',
      bot_name: null,
      domain: null,
      connection_mode: 'websocket',
      verification_token: null,
      encrypt_key: null,
      dm_policy: 'pairing',
      allow_from: [],
      group_policy: 'open',
      group_allow_from: [],
    },
    discord: {
      enabled: false,
      token: '',
      dm_policy: 'open',
      allow_from: [],
      group_mode: 'open',
      require_mention: true,
    },
    dingtalk: {
      enabled: false,
      client_id: '',
      client_secret: '',
      dm_policy: 'open',
      allow_from: [],
      group_policy: 'open',
      separate_session_by_conversation: true,
      shared_memory_across_conversations: false,
      enable_media_upload: true,
      system_prompt: '',
      async_mode: false,
      ack_text: '',
      session_timeout_ms: 1800000,
    },
  }
}

const form = ref<OpenClawChannelSettings>(createDefaultSettings())

function hydrateForm(data: OpenClawChannelSettingsResponse) {
  form.value = {
    feishu: { ...createDefaultSettings().feishu, ...data.feishu },
    discord: { ...createDefaultSettings().discord, ...data.discord },
    dingtalk: { ...createDefaultSettings().dingtalk, ...data.dingtalk },
  }
  const enabledPanels = ['feishu', 'discord', 'dingtalk'].filter((key) => {
    if (key === 'feishu') return form.value.feishu.enabled
    if (key === 'discord') return form.value.discord.enabled
    return form.value.dingtalk.enabled
  })
  expandedPanels.value = enabledPanels.length ? enabledPanels : ['feishu']
  syncResult.value = {
    remote_synced: data.remote_synced,
    remote_sync_error: data.remote_sync_error,
    remote_path: data.remote_path,
    runtime_applied: data.runtime_applied,
    runtime_apply_action: data.runtime_apply_action,
    runtime_apply_error: data.runtime_apply_error,
  }
}

function syncResultType(data: typeof syncResult.value) {
  if (!data) return 'info' as const
  if (data.remote_sync_error || data.runtime_apply_error) return 'warning' as const
  if (data.runtime_applied) return 'success' as const
  return 'info' as const
}

function syncResultText(data: typeof syncResult.value) {
  if (!data?.remote_path) return ''
  if (data.remote_sync_error) return `远端同步失败：${data.remote_sync_error}`
  if (data.runtime_apply_error) return `远端配置已同步：${data.remote_path}；但自动${data.runtime_apply_action === 'restart' ? '重启' : '生效'}失败：${data.runtime_apply_error}`
  if (data.runtime_applied) return `远端配置已同步：${data.remote_path}；实例已自动${data.runtime_apply_action === 'restart' ? '重启' : '生效'}`
  return `远端配置已同步：${data.remote_path}；实例当前未运行，配置将在下次启动或部署时生效`
}

function listToText(items: string[]) {
  return items.join('\n')
}

function textToList(value: string) {
  return value
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
}

const feishuAllowFromText = computed({
  get: () => listToText(form.value.feishu.allow_from),
  set: (value: string) => { form.value.feishu.allow_from = textToList(value) },
})

const feishuGroupAllowFromText = computed({
  get: () => listToText(form.value.feishu.group_allow_from),
  set: (value: string) => { form.value.feishu.group_allow_from = textToList(value) },
})

const discordAllowFromText = computed({
  get: () => listToText(form.value.discord.allow_from),
  set: (value: string) => { form.value.discord.allow_from = textToList(value) },
})

const dingtalkAllowFromText = computed({
  get: () => listToText(form.value.dingtalk.allow_from),
  set: (value: string) => { form.value.dingtalk.allow_from = textToList(value) },
})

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

function channelTagType(enabled: boolean) {
  return enabled ? 'success' as const : 'default' as const
}

async function load() {
  loading.value = true
  try {
    hydrateForm(await getOpenClawChannelSettings(props.instanceId))
  } catch {
    message.error('渠道配置加载失败')
  } finally {
    loading.value = false
  }
}

async function save() {
  saving.value = true
  try {
    const data = await updateOpenClawChannelSettings(props.instanceId, form.value)
    hydrateForm(data)
    if (data.remote_sync_error) {
      message.warning('渠道配置已保存，但远端 openclaw.json 同步失败')
    } else if (data.runtime_apply_error) {
      message.warning('渠道配置已同步到远端，但自动重启失败')
    } else if (data.runtime_applied) {
      message.success('渠道配置已同步并自动重启实例')
    } else {
      message.success('渠道配置已保存到远端，等待下次启动生效')
    }
    if (data.remote_sync_error) {
      emit('updated', '渠道配置已保存到数据库，但远端 openclaw.json 同步失败。')
    } else if (data.runtime_apply_error) {
      emit('updated', '渠道配置已同步到远端，但自动重启失败；请手动重启或重新部署实例。')
    } else if (data.runtime_applied) {
      emit('updated', '渠道配置已同步到远端，并已自动重启实例。')
    } else {
      emit('updated', '渠道配置已同步到远端；实例当前未运行，配置将在下次启动或重新部署时生效。')
    }
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail || '渠道配置保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <NSpin :show="loading">
    <div class="space-y-4">
      <NAlert type="info" size="small">
        这里提供飞书、钉钉、Discord 的常用字段配置。群组细粒度规则、特殊插件参数等高级场景，建议切到下一个
        <strong>openclaw.json</strong>
        标签直接编辑。
      </NAlert>

      <NAlert
        v-if="syncResult?.remote_path"
        :type="syncResultType(syncResult)"
        size="small"
      >
        {{ syncResultText(syncResult) }}
      </NAlert>

      <NCollapse v-model:expanded-names="expandedPanels">
        <NCollapseItem name="feishu">
          <template #header>
            <div class="flex min-w-0 flex-wrap items-center gap-3 py-1" @click.stop>
              <NCheckbox v-model:checked="form.feishu.enabled" @click.stop>
                启用飞书
              </NCheckbox>
              <span class="font-medium">飞书</span>
              <NTag size="small" :type="channelTagType(form.feishu.enabled)">
                {{ form.feishu.enabled ? '已启用' : '未启用' }}
              </NTag>
            </div>
          </template>
          <template #header-extra>
            <a href="https://docs.openclaw.ai/zh-CN/channels/feishu" target="_blank" rel="noreferrer" class="text-sm text-blue-600 hover:underline">
              官方文档
            </a>
          </template>
          <NForm label-placement="top" size="small" class="pt-2">
            <div class="grid gap-4 md:grid-cols-2">
              <NFormItem label="App ID">
                <NInput v-model:value="form.feishu.app_id" placeholder="cli_xxx" />
              </NFormItem>
              <NFormItem label="App Secret">
                <NInput v-model:value="form.feishu.app_secret" type="password" show-password-on="click" placeholder="飞书应用密钥" />
              </NFormItem>
              <NFormItem label="Bot 名称">
                <NInput v-model:value="form.feishu.bot_name" placeholder="可选，显示名称覆盖" />
              </NFormItem>
              <NFormItem label="自定义 Domain">
                <NInput v-model:value="form.feishu.domain" placeholder="可选，自定义飞书 OpenAPI 域名" />
              </NFormItem>
              <NFormItem label="连接模式">
                <NSelect v-model:value="form.feishu.connection_mode" :options="[{ label: 'websocket', value: 'websocket' }, { label: 'webhook', value: 'webhook' }]" />
              </NFormItem>
              <NFormItem label="Verification Token">
                <NInput v-model:value="form.feishu.verification_token" placeholder="Webhook 模式必填" />
              </NFormItem>
              <NFormItem label="Encrypt Key">
                <NInput v-model:value="form.feishu.encrypt_key" placeholder="可选，用于加密事件回调" />
              </NFormItem>
              <NFormItem label="私聊策略">
                <NSelect v-model:value="form.feishu.dm_policy" :options="feishuDmPolicyOptions" />
              </NFormItem>
              <NFormItem label="私聊 allowFrom">
                <NInput
                  v-model:value="feishuAllowFromText"
                  type="textarea"
                  :autosize="{ minRows: 3, maxRows: 6 }"
                  placeholder="每行一个 ID 或名称"
                />
              </NFormItem>
              <NFormItem label="群聊策略">
                <NSelect v-model:value="form.feishu.group_policy" :options="feishuGroupPolicyOptions" />
              </NFormItem>
              <NFormItem label="群聊 groupAllowFrom" class="md:col-span-2">
                <NInput
                  v-model:value="feishuGroupAllowFromText"
                  type="textarea"
                  :autosize="{ minRows: 3, maxRows: 6 }"
                  placeholder="每行一个群 ID；更复杂规则请用 openclaw.json 编辑器"
                />
              </NFormItem>
            </div>
          </NForm>
        </NCollapseItem>

        <NCollapseItem name="discord">
          <template #header>
            <div class="flex min-w-0 flex-wrap items-center gap-3 py-1" @click.stop>
              <NCheckbox v-model:checked="form.discord.enabled" @click.stop>
                启用 Discord
              </NCheckbox>
              <span class="font-medium">Discord</span>
              <NTag size="small" :type="channelTagType(form.discord.enabled)">
                {{ form.discord.enabled ? '已启用' : '未启用' }}
              </NTag>
            </div>
          </template>
          <template #header-extra>
            <a href="https://docs.openclaw.ai/zh-CN/channels/discord" target="_blank" rel="noreferrer" class="text-sm text-blue-600 hover:underline">
              官方文档
            </a>
          </template>
          <NForm label-placement="top" size="small" class="pt-2">
            <div class="grid gap-4 md:grid-cols-2">
              <NFormItem label="Bot Token">
                <NInput v-model:value="form.discord.token" type="password" show-password-on="click" placeholder="Discord Bot Token" />
              </NFormItem>
              <NFormItem label="私聊策略">
                <NSelect v-model:value="form.discord.dm_policy" :options="discordDmPolicyOptions" />
              </NFormItem>
              <NFormItem label="私聊 allowFrom">
                <NInput
                  v-model:value="discordAllowFromText"
                  type="textarea"
                  :autosize="{ minRows: 3, maxRows: 6 }"
                  placeholder="每行一个用户 ID；更复杂 allowlist 请用 openclaw.json 编辑器"
                />
              </NFormItem>
              <NFormItem label="群聊模式">
                <NSelect v-model:value="form.discord.group_mode" :options="discordGroupModeOptions" />
              </NFormItem>
            </div>
            <NFormItem>
              <NCheckbox v-model:checked="form.discord.require_mention">
                群聊默认要求 @ 提及机器人
              </NCheckbox>
            </NFormItem>
          </NForm>
        </NCollapseItem>

        <NCollapseItem name="dingtalk">
          <template #header>
            <div class="flex min-w-0 flex-wrap items-center gap-3 py-1" @click.stop>
              <NCheckbox v-model:checked="form.dingtalk.enabled" @click.stop>
                启用钉钉
              </NCheckbox>
              <span class="font-medium">钉钉</span>
              <NTag size="small" :type="channelTagType(form.dingtalk.enabled)">
                {{ form.dingtalk.enabled ? '已启用' : '未启用' }}
              </NTag>
            </div>
          </template>
          <template #header-extra>
            <a href="https://github.com/DingTalk-Real-AI/dingtalk-openclaw-connector" target="_blank" rel="noreferrer" class="text-sm text-blue-600 hover:underline">
              插件说明
            </a>
          </template>
          <NForm label-placement="top" size="small" class="pt-2">
            <div class="grid gap-4 md:grid-cols-2">
              <NFormItem label="Client ID">
                <NInput v-model:value="form.dingtalk.client_id" placeholder="钉钉应用 clientId" />
              </NFormItem>
              <NFormItem label="Client Secret">
                <NInput v-model:value="form.dingtalk.client_secret" type="password" show-password-on="click" placeholder="钉钉应用 clientSecret" />
              </NFormItem>
              <NFormItem label="私聊策略">
                <NSelect v-model:value="form.dingtalk.dm_policy" :options="dingtalkDmPolicyOptions" />
              </NFormItem>
              <NFormItem label="私聊 allowFrom">
                <NInput
                  v-model:value="dingtalkAllowFromText"
                  type="textarea"
                  :autosize="{ minRows: 3, maxRows: 6 }"
                  placeholder="每行一个 senderId；allowlist 模式下生效"
                />
              </NFormItem>
              <NFormItem label="群聊策略">
                <NSelect v-model:value="form.dingtalk.group_policy" :options="dingtalkGroupPolicyOptions" />
              </NFormItem>
              <NFormItem label="Session Timeout (ms)">
                <NInputNumber v-model:value="form.dingtalk.session_timeout_ms" :min="1000" :step="60000" class="w-full" />
              </NFormItem>
              <NFormItem label="异步回执文本">
                <NInput
                  v-model:value="form.dingtalk.ack_text"
                  placeholder="异步模式下给用户的即时回执，留空使用插件默认值"
                />
              </NFormItem>
              <NFormItem label="系统提示词" class="md:col-span-2">
                <NInput
                  v-model:value="form.dingtalk.system_prompt"
                  type="textarea"
                  :autosize="{ minRows: 3, maxRows: 6 }"
                  placeholder="可选，附加到钉钉渠道请求前的系统提示词"
                />
              </NFormItem>
            </div>
            <div class="grid gap-3 pt-2 md:grid-cols-2">
              <NCheckbox v-model:checked="form.dingtalk.separate_session_by_conversation">
                单聊/群聊/不同群拆分独立会话
              </NCheckbox>
              <NCheckbox v-model:checked="form.dingtalk.shared_memory_across_conversations">
                跨会话共享记忆
              </NCheckbox>
              <NCheckbox v-model:checked="form.dingtalk.enable_media_upload">
                启用媒体上传与附件处理
              </NCheckbox>
              <NCheckbox v-model:checked="form.dingtalk.async_mode">
                启用异步模式
              </NCheckbox>
            </div>
            <NAlert type="warning" size="small">
              平台会自动把实例的 gateway token 注入钉钉 connector。私聊/群聊放行策略和会话隔离参数会直接写入
              <strong>channels.dingtalk-connector</strong>。
            </NAlert>
          </NForm>
        </NCollapseItem>
      </NCollapse>

      <NSpace justify="end">
        <NButton @click="load">重新加载</NButton>
        <NButton type="primary" :loading="saving" @click="save">保存渠道配置</NButton>
      </NSpace>
    </div>
  </NSpin>
</template>
