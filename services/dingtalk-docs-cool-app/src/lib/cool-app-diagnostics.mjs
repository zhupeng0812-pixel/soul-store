const DEFAULT_DIAGNOSTIC_PATH = '/api/v1/dingtalk/docs/cool-app/diagnostics'

function resolveDiagnosticUrl(urlLike = globalThis.location) {
  const base = urlLike && typeof urlLike === 'object' && typeof urlLike.href === 'string'
    ? urlLike.href
    : String(urlLike || 'https://cool-app.local')
  return new URL(DEFAULT_DIAGNOSTIC_PATH, base).toString()
}

function normalizeError(error) {
  if (!error) {
    return null
  }
  if (error instanceof Error) {
    return {
      name: error.name,
      message: error.message,
      stack: error.stack || null,
    }
  }
  return {
    name: 'NonError',
    message: String(error),
    stack: null,
  }
}

export async function sendCoolAppDiagnostic({
  stage,
  details = {},
  fetchImpl = globalThis.fetch,
  urlLike = globalThis.location,
} = {}) {
  if (typeof fetchImpl !== 'function') {
    return false
  }
  const payload = {
    stage: String(stage || '').trim() || 'unknown',
    window_name: String(globalThis.window?.name || ''),
    location_href: String(urlLike?.href || ''),
    details,
    occurred_at: new Date().toISOString(),
  }
  try {
    await fetchImpl(resolveDiagnosticUrl(urlLike), {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(payload),
      keepalive: true,
    })
    return true
  } catch {
    return false
  }
}

export function diagnosticDetailsFromError(error, extra = {}) {
  return {
    ...extra,
    error: normalizeError(error),
  }
}
