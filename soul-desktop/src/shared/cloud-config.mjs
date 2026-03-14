export const DEFAULT_CLOUD_SERVER_URL = 'https://soulstore.ciqtek.com'

export function resolveDesktopCloudServerUrl(serverUrl = '') {
  const normalized = String(serverUrl || '').trim()
  return normalized || DEFAULT_CLOUD_SERVER_URL
}
