const SAFE_EXTERNAL_PROTOCOLS = new Set(['http:', 'https:'])
const SAFE_EMBEDDED_BROWSER_PROTOCOLS = new Set(['http:', 'https:'])
const EMBEDDED_BROWSER_BLANK_URL = 'about:blank'

/**
 * @param {unknown} value
 * @param {string | undefined} [baseUrl]
 */
function parseUrl(value, baseUrl) {
  const rawValue = String(value || '').trim()
  if (!rawValue) return null
  try {
    return baseUrl ? new URL(rawValue, baseUrl) : new URL(rawValue)
  } catch {
    return null
  }
}

/**
 * @param {string} pathname
 */
function normalizePathname(pathname) {
  const rawPath = String(pathname || '').trim() || '/'
  if (rawPath.length <= 1) return rawPath
  return rawPath.replace(/\/+$/, '') || '/'
}

/**
 * @param {unknown} value
 * @param {string | undefined} [baseUrl]
 * @returns {string | null}
 */
export function normalizeSafeExternalUrl(value, baseUrl = undefined) {
  const parsed = parseUrl(value, baseUrl)
  if (!parsed || !SAFE_EXTERNAL_PROTOCOLS.has(parsed.protocol)) {
    return null
  }
  return parsed.toString()
}

/**
 * @param {unknown} value
 * @param {string | undefined} [baseUrl]
 * @returns {string | null}
 */
export function normalizeSafeEmbeddedBrowserUrl(value, baseUrl = undefined) {
  const rawValue = String(value || '').trim()
  if (!rawValue) return EMBEDDED_BROWSER_BLANK_URL
  if (rawValue === EMBEDDED_BROWSER_BLANK_URL) return EMBEDDED_BROWSER_BLANK_URL
  const parsed = parseUrl(rawValue, baseUrl)
  if (!parsed || !SAFE_EMBEDDED_BROWSER_PROTOCOLS.has(parsed.protocol)) {
    return null
  }
  return parsed.toString()
}

/**
 * @param {unknown} value
 * @returns {boolean}
 */
export function isEmbeddedBrowserBlankUrl(value) {
  return String(value || '').trim() === EMBEDDED_BROWSER_BLANK_URL
}

/**
 * @param {unknown} targetUrl
 * @param {unknown} appEntryUrl
 * @returns {boolean}
 */
export function isAllowedInAppNavigation(targetUrl, appEntryUrl) {
  const target = parseUrl(targetUrl)
  const entry = parseUrl(appEntryUrl)
  if (!target || !entry) {
    return false
  }

  if (entry.protocol === 'file:') {
    return (
      target.protocol === 'file:' &&
      normalizePathname(target.pathname) === normalizePathname(entry.pathname)
    )
  }

  return (
    target.origin === entry.origin &&
    normalizePathname(target.pathname) === normalizePathname(entry.pathname)
  )
}
