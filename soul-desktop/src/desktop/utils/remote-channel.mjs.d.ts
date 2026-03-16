import type {
  DesktopRemoteChannelSettings,
  DesktopRemoteChannelSettingsResponse,
} from '../types'

export function createDefaultRemoteChannelSettings(): DesktopRemoteChannelSettings
export function normalizeRemoteChannelSettingsResponse(
  payload?: unknown,
): DesktopRemoteChannelSettingsResponse
export function channelListToText(items: string[]): string
export function channelTextToList(value: string): string[]
export function buildDesktopOpenClawDetailUrl(
  serverUrl: string,
  instanceId: string,
  tab?: string,
): string
export function buildRemoteChannelConsoleLinks(
  serverUrl: string,
  instanceId: string,
): {
  channelsUrl: string
  openclawJsonUrl: string
}
