function requireString(value, fieldName) {
  const normalized = String(value || '').trim()
  if (!normalized) {
    throw new Error(`${fieldName} is required`)
  }
  return normalized
}

export function normalizeHandoff(handoff) {
  return {
    token: requireString(handoff?.token, 'handoff.token'),
    fetchUrl: requireString(handoff?.fetchUrl || handoff?.fetch_url, 'handoff.fetchUrl'),
    appendEventUrl: requireString(handoff?.appendEventUrl || handoff?.append_event_url, 'handoff.appendEventUrl'),
    finishUrl: requireString(handoff?.finishUrl || handoff?.finish_url, 'handoff.finishUrl'),
    runUrl: String(handoff?.runUrl || handoff?.run_url || '').trim() || null,
  }
}

async function requestJson(fetchImpl, url, options) {
  const response = await fetchImpl(url, options)
  if (typeof response?.json !== 'function') {
    throw new Error('executor gateway response is missing json()')
  }
  return response.json()
}

export function createHandoffClient({ handoff, fetchImpl = globalThis.fetch } = {}) {
  const normalized = normalizeHandoff(handoff)
  if (typeof fetchImpl !== 'function') {
    throw new Error('fetch implementation is required')
  }
  const authHeaders = {
    Accept: 'application/json',
    Authorization: `Bearer ${normalized.token}`,
  }

  return {
    fetchExecutionContext() {
      return requestJson(fetchImpl, normalized.fetchUrl, {
        method: 'GET',
        headers: authHeaders,
      })
    },
    appendExecutionEvent(payload) {
      return requestJson(fetchImpl, normalized.appendEventUrl, {
        method: 'POST',
        headers: {
          ...authHeaders,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload || {}),
      })
    },
    finishExecution(payload) {
      return requestJson(fetchImpl, normalized.finishUrl, {
        method: 'POST',
        headers: {
          ...authHeaders,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload || {}),
      })
    },
    runWorkbookExecution() {
      if (!normalized.runUrl) {
        throw new Error('handoff.runUrl is required')
      }
      return requestJson(fetchImpl, normalized.runUrl, {
        method: 'POST',
        headers: authHeaders,
      })
    },
  }
}
