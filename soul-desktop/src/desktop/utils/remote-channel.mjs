import { resolveDesktopCloudServerUrl } from '../../shared/cloud-config.mjs'

function normalizeInstanceId(instanceId) {
  return String(instanceId || '')
    .trim()
    .replace(/^urn:uuid:/i, '')
    .replace(/^\$+/, '')
}

function toObject(value) {
  return value && typeof value === 'object' && !Array.isArray(value) ? value : {}
}

function toStringValue(value, fallback = '') {
  return typeof value === 'string' ? value : String(value ?? fallback)
}

function toNullableString(value) {
  if (value == null) return null
  const normalized = String(value).trim()
  return normalized || null
}

function toStringList(value) {
  if (!Array.isArray(value)) return []
  return value
    .map((item) => String(item || '').trim())
    .filter(Boolean)
}

function toPositiveInteger(value, fallback) {
  const normalized = Number(value)
  if (!Number.isFinite(normalized) || normalized <= 0) {
    return fallback
  }
  return Math.trunc(normalized)
}

function normalizeBaseServerUrl(serverUrl = '') {
  return String(resolveDesktopCloudServerUrl(serverUrl) || '')
    .trim()
    .replace(/\/+$/, '')
}

export function createDefaultRemoteChannelSettings() {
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
      session_timeout_ms: 1_800_000,
    },
  }
}

export function normalizeRemoteChannelSettingsResponse(payload = {}) {
  const defaults = createDefaultRemoteChannelSettings()
  const feishu = toObject(payload.feishu)
  const discord = toObject(payload.discord)
  const dingtalk = toObject(payload.dingtalk)

  return {
    config_mode: payload?.config_mode === 'manual' ? 'manual' : 'generated',
    feishu: {
      ...defaults.feishu,
      ...feishu,
      enabled: Boolean(feishu.enabled),
      app_id: toStringValue(feishu.app_id),
      app_secret: toStringValue(feishu.app_secret),
      bot_name: toNullableString(feishu.bot_name),
      domain: toNullableString(feishu.domain),
      connection_mode: feishu.connection_mode === 'webhook' ? 'webhook' : 'websocket',
      verification_token: toNullableString(feishu.verification_token),
      encrypt_key: toNullableString(feishu.encrypt_key),
      dm_policy:
        feishu.dm_policy === 'allowlist' ||
        feishu.dm_policy === 'open' ||
        feishu.dm_policy === 'disabled'
          ? feishu.dm_policy
          : 'pairing',
      allow_from: toStringList(feishu.allow_from),
      group_policy:
        feishu.group_policy === 'allowlist' || feishu.group_policy === 'disabled'
          ? feishu.group_policy
          : 'open',
      group_allow_from: toStringList(feishu.group_allow_from),
    },
    discord: {
      ...defaults.discord,
      ...discord,
      enabled: Boolean(discord.enabled),
      token: toStringValue(discord.token),
      dm_policy:
        discord.dm_policy === 'allowlist' || discord.dm_policy === 'disabled'
          ? discord.dm_policy
          : 'open',
      allow_from: toStringList(discord.allow_from),
      group_mode: discord.group_mode === 'disabled' ? 'disabled' : 'open',
      require_mention:
        typeof discord.require_mention === 'boolean'
          ? discord.require_mention
          : defaults.discord.require_mention,
    },
    dingtalk: {
      ...defaults.dingtalk,
      ...dingtalk,
      enabled: Boolean(dingtalk.enabled),
      client_id: toStringValue(dingtalk.client_id),
      client_secret: toStringValue(dingtalk.client_secret),
      dm_policy:
        dingtalk.dm_policy === 'pairing' || dingtalk.dm_policy === 'allowlist'
          ? dingtalk.dm_policy
          : 'open',
      allow_from: toStringList(dingtalk.allow_from),
      group_policy: dingtalk.group_policy === 'allowlist' ? 'allowlist' : 'open',
      separate_session_by_conversation:
        typeof dingtalk.separate_session_by_conversation === 'boolean'
          ? dingtalk.separate_session_by_conversation
          : defaults.dingtalk.separate_session_by_conversation,
      shared_memory_across_conversations:
        typeof dingtalk.shared_memory_across_conversations === 'boolean'
          ? dingtalk.shared_memory_across_conversations
          : defaults.dingtalk.shared_memory_across_conversations,
      enable_media_upload:
        typeof dingtalk.enable_media_upload === 'boolean'
          ? dingtalk.enable_media_upload
          : defaults.dingtalk.enable_media_upload,
      system_prompt: toStringValue(dingtalk.system_prompt),
      async_mode:
        typeof dingtalk.async_mode === 'boolean'
          ? dingtalk.async_mode
          : defaults.dingtalk.async_mode,
      ack_text: toStringValue(dingtalk.ack_text),
      session_timeout_ms: toPositiveInteger(
        dingtalk.session_timeout_ms,
        defaults.dingtalk.session_timeout_ms,
      ),
    },
    remote_synced: Boolean(payload?.remote_synced),
    remote_sync_error: toNullableString(payload?.remote_sync_error),
    remote_path: toNullableString(payload?.remote_path),
    runtime_applied: Boolean(payload?.runtime_applied),
    runtime_apply_action: toNullableString(payload?.runtime_apply_action),
    runtime_apply_error: toNullableString(payload?.runtime_apply_error),
  }
}

export function channelListToText(items) {
  return toStringList(items).join('\n')
}

export function channelTextToList(value) {
  return String(value || '')
    .split('\n')
    .map((item) => item.trim())
    .filter(Boolean)
}

export function buildDesktopOpenClawDetailUrl(serverUrl = '', instanceId, tab = 'channels') {
  const normalizedInstanceId = normalizeInstanceId(instanceId)
  if (!normalizedInstanceId) return ''
  const baseUrl = normalizeBaseServerUrl(serverUrl)
  if (!baseUrl) return ''
  return `${baseUrl}/openclaw/${encodeURIComponent(normalizedInstanceId)}?tab=${encodeURIComponent(tab)}`
}

export function buildRemoteChannelConsoleLinks(serverUrl = '', instanceId) {
  return {
    channelsUrl: buildDesktopOpenClawDetailUrl(serverUrl, instanceId, 'channels'),
    openclawJsonUrl: buildDesktopOpenClawDetailUrl(serverUrl, instanceId, 'openclaw-json'),
  }
}
