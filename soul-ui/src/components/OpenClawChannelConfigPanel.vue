<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NCheckbox,
  NForm,
  NFormItem,
  NInput,
  NInputNumber,
  NSelect,
  NSpin,
  NSpace,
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
const syncResult = ref<Pick<OpenClawChannelSettingsResponse, 'remote_synced' | 'remote_sync_error' | 'remote_path'> | null>(null)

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
  syncResult.value = {
    remote_synced: data.remote_synced,
    remote_sync_error: data.remote_sync_error,
    remote_path: data.remote_path,
  }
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
    } else {
      message.success('渠道配置已保存')
    }
    emit('updated', '渠道配置已更新，建议重启或重新部署实例使其生效。')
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
        :type="syncResult.remote_sync_error ? 'warning' : 'success'"
        size="small"
      >
        {{ syncResult.remote_sync_error ? `远端同步失败：${syncResult.remote_sync_error}` : `远端配置已同步：${syncResult.remote_path}` }}
      </NAlert>

      <NCard title="飞书">
        <template #header-extra>
          <a href="https://docs.openclaw.ai/zh-CN/channels/feishu" target="_blank" rel="noreferrer" class="text-sm text-blue-600 hover:underline">
            官方文档
          </a>
        </template>
        <NForm label-placement="top">
          <NFormItem>
            <NCheckbox v-model:checked="form.feishu.enabled">启用飞书渠道</NCheckbox>
          </NFormItem>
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
          </div>
          <div class="grid gap-4 md:grid-cols-2">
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
      </NCard>

      <NCard title="Discord">
        <template #header-extra>
          <a href="https://docs.openclaw.ai/zh-CN/channels/discord" target="_blank" rel="noreferrer" class="text-sm text-blue-600 hover:underline">
            官方文档
          </a>
        </template>
        <NForm label-placement="top">
          <NFormItem>
            <NCheckbox v-model:checked="form.discord.enabled">启用 Discord 渠道</NCheckbox>
          </NFormItem>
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
      </NCard>

      <NCard title="钉钉">
        <template #header-extra>
          <span class="text-sm text-gray-500">基于仓库现有 connector 模板实现</span>
        </template>
        <NForm label-placement="top">
          <NFormItem>
            <NCheckbox v-model:checked="form.dingtalk.enabled">启用钉钉渠道</NCheckbox>
          </NFormItem>
          <div class="grid gap-4 md:grid-cols-2">
            <NFormItem label="Client ID">
              <NInput v-model:value="form.dingtalk.client_id" placeholder="钉钉应用 clientId" />
            </NFormItem>
            <NFormItem label="Client Secret">
              <NInput v-model:value="form.dingtalk.client_secret" type="password" show-password-on="click" placeholder="钉钉应用 clientSecret" />
            </NFormItem>
            <NFormItem label="Session Timeout (ms)">
              <NInputNumber v-model:value="form.dingtalk.session_timeout_ms" :min="1000" :step="60000" class="w-full" />
            </NFormItem>
          </div>
          <NAlert type="warning" size="small">
            平台会自动把实例的 gateway token 注入钉钉 connector，并在部署配置里补齐 dingtalk connector 的插件安装信息。
          </NAlert>
        </NForm>
      </NCard>

      <NSpace justify="end">
        <NButton @click="load">重新加载</NButton>
        <NButton type="primary" :loading="saving" @click="save">保存渠道配置</NButton>
      </NSpace>
    </div>
  </NSpin>
</template>
