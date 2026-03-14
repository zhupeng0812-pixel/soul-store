/**
 * @param {string} value
 */
function base64EncodeUtf8(value) {
  if (typeof btoa === 'function' && typeof TextEncoder !== 'undefined') {
    const bytes = new TextEncoder().encode(value)
    let binary = ''
    for (const byte of bytes) {
      binary += String.fromCharCode(byte)
    }
    return btoa(binary)
  }
  return Buffer.from(value, 'utf-8').toString('base64')
}

/**
 * @param {string} value
 */
function base64DecodeUtf8(value) {
  if (typeof atob === 'function' && typeof TextDecoder !== 'undefined') {
    const binary = atob(value)
    const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0))
    return new TextDecoder().decode(bytes)
  }
  return Buffer.from(value, 'base64').toString('utf-8')
}

/**
 * @param {string} value
 * @returns {string}
 */
export function encodeStateSegment(value) {
  return base64EncodeUtf8(value).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '')
}

/**
 * @param {string} value
 * @returns {string}
 */
export function decodeStateSegment(value) {
  const normalized = String(value || '').replace(/-/g, '+').replace(/_/g, '/')
  const padded = normalized + '='.repeat((4 - (normalized.length % 4 || 4)) % 4)
  return base64DecodeUtf8(padded)
}

/**
 * @param {{ orgId?: string | null, redirect?: string }=} payload
 * @returns {string}
 */
export function buildDingtalkState({ orgId = null, redirect = '/' } = {}) {
  return `soulstore:${encodeStateSegment(JSON.stringify({ orgId, redirect }))}`
}

/**
 * @param {{ appKey: string, redirectUri: string, state: string }} payload
 * @returns {string}
 */
export function buildDingtalkAuthorizeUrl({ appKey, redirectUri, state }) {
  const params = new URLSearchParams({
    redirect_uri: String(redirectUri || ''),
    client_id: String(appKey || ''),
    scope: 'openid',
    response_type: 'code',
    state: String(state || ''),
    prompt: 'consent',
  })
  return `https://login.dingtalk.com/oauth2/auth?${params.toString()}`
}

/**
 * @param {unknown} raw
 * @returns {{ orgId: string | null, redirect: string } | null}
 */
export function parseDingtalkState(raw) {
  if (typeof raw !== 'string' || !raw.startsWith('soulstore:')) return null
  try {
    const decoded = JSON.parse(decodeStateSegment(raw.slice('soulstore:'.length)))
    return {
      orgId: decoded?.orgId || null,
      redirect: decoded?.redirect || '/',
    }
  } catch {
    return null
  }
}

/**
 * @param {unknown} messageText
 * @returns {boolean}
 */
export function isLikelyQrExpiredMessage(messageText) {
  const normalized = String(messageText || '').toLowerCase()
  return /澶辨晥|expired|expire|timeout|timed out|refresh/.test(normalized)
}
