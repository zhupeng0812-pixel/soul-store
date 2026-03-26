import { getApiBaseUrl } from '../../api/client'
import type {
  OpenClawInstanceCreate,
  OpenClawInstanceListResponse,
  OpenClawInstanceResponse,
} from '../../types'

export type OpenClawCreateMode = 'platform' | 'local_manual'

export interface BuildOpenClawCreatePayloadInput {
  createMode: OpenClawCreateMode
  name: string
  soulId?: string | null
  ecsId?: string | null
  imageId?: string | null
  browserEnabled?: boolean
  kimiWebSearchEnabled?: boolean
  llmAccessMode?: 'gateway' | 'direct'
  modelProvider?: string | null
  modelName?: string | null
  apiKey?: string
}

type OpenClawChatStatusShape = Pick<
  OpenClawInstanceResponse | OpenClawInstanceListResponse,
  'bridge_connected' | 'chat_ready' | 'chat_ready_blockers'
> & {
  source?: string | null
  ecs_id?: string | null
}

const CHAT_READY_BLOCKER_LABELS: Record<string, string> = {
  bridge_offline: 'Bridge 未连接',
  missing_soul_binding: '未绑定 Soul',
  missing_instance_owner: '实例尚未绑定用户',
  soul_not_found: '绑定的 Soul 不存在',
  missing_soul_owner: 'Soul 尚未绑定用户',
  owner_mismatch: '实例用户与 Soul 用户不一致',
  soul_agent_offline: 'soul-agent 未在线',
  soul_not_synced: 'Soul 尚未完成首次同步',
}

export function isLocalManualSource(source: string | null | undefined, ecsId?: string | null): boolean {
  if (typeof source === 'string' && source.trim()) return source === 'local_manual'
  return ecsId === null
}

export function isLocalManualInstance(instance: {
  source?: string | null
  ecs_id?: string | null
} | null | undefined): boolean {
  return isLocalManualSource(instance?.source, instance?.ecs_id)
}

export function getOpenClawSourceLabel(source: string | null | undefined, ecsId?: string | null): string {
  return isLocalManualSource(source, ecsId) ? '本地手动' : '平台托管'
}

export function formatChatReadyBlocker(blocker: string): string {
  return CHAT_READY_BLOCKER_LABELS[blocker] || blocker
}

export function formatChatReadyBlockers(blockers: string[] | null | undefined): string[] {
  return (blockers || []).map(formatChatReadyBlocker)
}

export function getOpenClawPrimaryBlocker(blockers: string[] | null | undefined): string | null {
  return formatChatReadyBlockers(blockers)[0] || null
}

export function canChatWithOpenClawInstance(instance: OpenClawChatStatusShape | null | undefined): boolean {
  if (!instance) return false
  if (isLocalManualInstance(instance)) {
    return Boolean(instance.chat_ready)
  }
  return Boolean(instance.bridge_connected)
}

export function getOpenClawChatStatusLabel(instance: OpenClawChatStatusShape | null | undefined): string {
  if (!instance) return '未知'
  if (canChatWithOpenClawInstance(instance)) return '可聊天'
  if (isLocalManualInstance(instance)) {
    return getOpenClawPrimaryBlocker(instance.chat_ready_blockers) || '待接入'
  }
  return instance.bridge_connected ? '待接入' : '离线'
}

export function buildOpenClawCreatePayload(
  input: BuildOpenClawCreatePayloadInput,
): OpenClawInstanceCreate {
  const payload: OpenClawInstanceCreate = {
    name: input.name.trim(),
    source: input.createMode,
    soul_id: input.soulId || null,
  }

  if (input.createMode === 'platform') {
    if (input.ecsId) payload.ecs_id = input.ecsId
    if (input.imageId) payload.image_id = input.imageId
    if (typeof input.browserEnabled === 'boolean') payload.browser_enabled = input.browserEnabled
    if (typeof input.kimiWebSearchEnabled === 'boolean') {
      payload.kimi_web_search_enabled = input.kimiWebSearchEnabled
    }
    if (input.llmAccessMode) payload.llm_access_mode = input.llmAccessMode
    if (input.modelProvider) payload.model_provider = input.modelProvider
    if (input.modelName) payload.model_name = input.modelName
    if (input.apiKey) payload.api_key = input.apiKey
    return payload
  }

  if (input.llmAccessMode) payload.llm_access_mode = input.llmAccessMode
  if (input.modelProvider) payload.model_provider = input.modelProvider
  if (input.modelName) payload.model_name = input.modelName
  if (input.apiKey) payload.api_key = input.apiKey
  return payload
}

function resolveBridgeBaseUrl(): string {
  const apiBaseUrl = getApiBaseUrl()
  if (apiBaseUrl) {
    return apiBaseUrl.replace(/^http/i, 'ws')
  }
  if (typeof window !== 'undefined' && window.location.origin) {
    return window.location.origin.replace(/^http/i, 'ws')
  }
  return 'ws://<core-host>'
}

export function buildLocalManualBridgeWsUrl(): string {
  return `${resolveBridgeBaseUrl()}/api/v1/bridge/ws`
}

export function buildSoulAgentLoginCommand(): string {
  const apiBaseUrl = getApiBaseUrl() || (typeof window !== 'undefined' ? window.location.origin : '')
  return apiBaseUrl
    ? `soul-agent login --server ${apiBaseUrl}`
    : 'soul-agent login --server <core-url>'
}

export function buildLocalManualAttachCommand(instanceId: string): string {
  return `soul-agent attach --instance-id ${instanceId}`
}

export function buildLocalManualSyncCommand(instanceId: string, soulId?: string | null): string {
  return soulId
    ? `soul-agent sync --daemon --instance-id ${instanceId} --soul-id ${soulId}`
    : `soul-agent sync --daemon --instance-id ${instanceId}`
}

export function buildLocalManualBridgeSnippet(
  instanceId: string,
  bridgeToken: string | null | undefined,
): string {
  return JSON.stringify(
    {
      bridge: {
        url: buildLocalManualBridgeWsUrl(),
        token: bridgeToken || '<bridge-token>',
        userId: instanceId,
      },
    },
    null,
    2,
  )
}
