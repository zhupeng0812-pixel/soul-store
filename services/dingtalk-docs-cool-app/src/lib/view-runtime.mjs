import { createHandoffClient } from './handoff-client.mjs'
import { normalizeHandoff } from './handoff-client.mjs'

const DEFAULT_LAUNCH_EXCHANGE_PATH = '/api/v1/dingtalk/docs/cool-app/launches/exchange'
const DEFAULT_SCRIPT_RUNNER_TIMEOUT_MS = 1500
const SCRIPT_FUNCTIONS = {
  ping: 'openclawPing',
  inspectWorkbookRuntime: 'openclawInspectWorkbookRuntime',
  prepareExecution: 'openclawPrepareExecution',
  runWorkbookExecution: 'openclawRunWorkbookExecution',
}

function toUrl(urlLike) {
  if (urlLike instanceof URL) {
    return urlLike
  }
  if (typeof urlLike === 'string') {
    return new URL(urlLike, 'https://cool-app.local')
  }
  if (urlLike && typeof urlLike === 'object' && typeof urlLike.href === 'string') {
    return new URL(urlLike.href, 'https://cool-app.local')
  }
  return new URL(String(urlLike || ''), 'https://cool-app.local')
}

function decodeBase64ToUtf8(value) {
  if (typeof globalThis.atob === 'function') {
    const binary = globalThis.atob(value)
    const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0))
    return new TextDecoder().decode(bytes)
  }
  if (typeof Buffer !== 'undefined') {
    return Buffer.from(value, 'base64').toString('utf8')
  }
  throw new Error('base64 decoder is not available')
}

function decodeBase64Url(value) {
  const normalized = String(value || '').replace(/-/g, '+').replace(/_/g, '/')
  const padding = normalized.length % 4 === 0 ? '' : '='.repeat(4 - (normalized.length % 4))
  return JSON.parse(decodeBase64ToUtf8(`${normalized}${padding}`))
}

function buildLaunchExchangeUrl(urlLike) {
  const source = toUrl(urlLike)
  return new URL(DEFAULT_LAUNCH_EXCHANGE_PATH, source).toString()
}

export function readHandoffFromUrl(urlLike) {
  const source = toUrl(urlLike)
  const params = source.searchParams
  const encoded = params.get('handoff')
  if (encoded) {
    return decodeBase64Url(encoded)
  }
  return {
    token: params.get('token'),
    fetchUrl: params.get('fetch_url'),
    appendEventUrl: params.get('append_event_url'),
    finishUrl: params.get('finish_url'),
  }
}

export function readExecutorBootstrapFromUrl(urlLike) {
  const source = toUrl(urlLike)
  const launchToken = String(source.searchParams.get('launch_token') || '').trim()
  if (launchToken) {
    return {
      launchToken,
      exchangeUrl: buildLaunchExchangeUrl(source),
      handoff: null,
    }
  }
  return {
    launchToken: null,
    exchangeUrl: null,
    handoff: readHandoffFromUrl(source),
  }
}

export function readExecutorBootstrapFromInput(inputValue, urlLike = globalThis.location) {
  const rawValue = String(inputValue || '').trim()
  if (!rawValue) {
    return {
      launchToken: null,
      exchangeUrl: null,
      handoff: null,
    }
  }
  if (/^[a-z][a-z0-9+.-]*:\/\//i.test(rawValue)) {
    const bootstrap = readExecutorBootstrapFromUrl(rawValue)
    if (bootstrap.launchToken || String(bootstrap.handoff?.token || '').trim()) {
      return bootstrap
    }
  }
  const queryParams = new URLSearchParams(rawValue.startsWith('?') ? rawValue : `?${rawValue}`)
  const queryLaunchToken = String(queryParams.get('launch_token') || '').trim()
  if (queryLaunchToken) {
    return {
      launchToken: queryLaunchToken,
      exchangeUrl: buildLaunchExchangeUrl(urlLike),
      handoff: null,
    }
  }
  return {
    launchToken: rawValue,
    exchangeUrl: buildLaunchExchangeUrl(urlLike),
    handoff: null,
  }
}

export function resolveLaunchNavigationTarget(inputValue, urlLike = globalThis.location) {
  const rawValue = String(inputValue || '').trim()
  if (!rawValue || !/^[a-z][a-z0-9+.-]*:\/\//i.test(rawValue)) {
    return null
  }
  const target = toUrl(rawValue).toString()
  const current = toUrl(urlLike).toString()
  return target === current ? null : target
}

async function requestJson(fetchImpl, url, options) {
  const response = await fetchImpl(url, options)
  if (typeof response?.json !== 'function') {
    throw new Error('executor gateway response is missing json()')
  }
  return response.json()
}

function describeInvalidLaunchExchangePayload(payload) {
  if (typeof payload?.detail === 'string' && payload.detail.trim()) {
    return payload.detail.trim()
  }
  if (typeof payload?.error_message === 'string' && payload.error_message.trim()) {
    return payload.error_message.trim()
  }
  return JSON.stringify(payload)
}

export async function exchangeLaunchToken({
  launchToken,
  exchangeUrl,
  fetchImpl = globalThis.fetch,
} = {}) {
  if (typeof fetchImpl !== 'function') {
    throw new Error('fetch implementation is required')
  }
  const payload = await requestJson(fetchImpl, exchangeUrl, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      launch_token: String(launchToken || '').trim(),
    }),
  })
  const handoff = payload?.data || payload
  if (!handoff || typeof handoff !== 'object') {
    throw new Error('launch exchange response is invalid')
  }
  try {
    normalizeHandoff(handoff)
  } catch {
    throw new Error(
      `launch exchange returned an invalid handoff payload: ${describeInvalidLaunchExchangePayload(payload)}`,
    )
  }
  return handoff
}

export async function resolveExecutorHandoff({
  handoff,
  urlLike = globalThis.location,
  fetchImpl = globalThis.fetch,
  bootstrapInput,
} = {}) {
  if (handoff) {
    return handoff
  }
  const bootstrap = readExecutorBootstrapFromUrl(urlLike)
  if (bootstrap.handoff && String(bootstrap.handoff.token || '').trim()) {
    return bootstrap.handoff
  }
  if (bootstrap.launchToken) {
    return exchangeLaunchToken({
      launchToken: bootstrap.launchToken,
      exchangeUrl: bootstrap.exchangeUrl,
      fetchImpl,
    })
  }
  const manualBootstrap = readExecutorBootstrapFromInput(bootstrapInput, urlLike)
  if (manualBootstrap.handoff && String(manualBootstrap.handoff.token || '').trim()) {
    return manualBootstrap.handoff
  }
  if (manualBootstrap.launchToken) {
    return exchangeLaunchToken({
      launchToken: manualBootstrap.launchToken,
      exchangeUrl: manualBootstrap.exchangeUrl,
      fetchImpl,
    })
  }
  throw new Error('docs execution bootstrap is missing handoff or launch_token')
}

function setStatus(container, message) {
  const status = container.querySelector('[data-role="status"]')
  if (status) {
    status.textContent = message
  }
}

function setOutput(container, payload) {
  const output = container.querySelector('[data-role="output"]')
  if (output) {
    output.textContent = JSON.stringify(payload, null, 2)
  }
}

async function callScriptRunner(dingdocs, name, payload) {
  const runner = dingdocs?.script?.run
  if (typeof runner !== 'function') {
    return null
  }
  return runner(name, payload)
}

function delayReject(timeoutMs, message) {
  return new Promise((_, reject) => {
    const timer = globalThis.setTimeout(() => {
      reject(new Error(message))
    }, timeoutMs)
    if (typeof timer?.unref === 'function') {
      timer.unref()
    }
  })
}

export async function callScriptRunnerBestEffort(
  dingdocs,
  name,
  payload,
  { timeoutMs = DEFAULT_SCRIPT_RUNNER_TIMEOUT_MS } = {},
) {
  const runner = dingdocs?.script?.run
  if (typeof runner !== 'function') {
    return null
  }
  try {
    return await Promise.race([
      Promise.resolve(runner(name, payload)),
      delayReject(timeoutMs, `script runner timeout for ${name}`),
    ])
  } catch {
    return null
  }
}

function resolveRuntimeDingdocs(dingdocs) {
  return globalThis.Dingdocs || dingdocs || null
}

export function getExecutorRuntimeDiagnostics({
  dingdocs = globalThis.Dingdocs,
  locationLike = globalThis.location,
  windowName = globalThis.window?.name,
  webkitHandlersPresent = Boolean(globalThis.window?.webkit?.messageHandlers),
} = {}) {
  const dingdocsKeys =
    dingdocs && typeof dingdocs === 'object'
      ? Object.keys(dingdocs)
          .filter((key) => typeof key === 'string')
          .sort()
      : []
  return {
    window_name: String(windowName || ''),
    location_href: String(locationLike?.href || ''),
    dingdocs_available: Boolean(dingdocs),
    script_runner_available: typeof dingdocs?.script?.run === 'function',
    workbook_available: Boolean(dingdocs?.workbook),
    webkit_message_handlers_present: Boolean(webkitHandlersPresent),
    dingdocs_keys: dingdocsKeys,
  }
}

export async function runWorkbookExecutionViaScriptRunner({ dingdocs, handoff, diagnostics } = {}) {
  const runtimeDingdocs = resolveRuntimeDingdocs(dingdocs)
  const payload = await callScriptRunner(runtimeDingdocs, SCRIPT_FUNCTIONS.runWorkbookExecution, {
    handoff,
  })
  if (payload == null) {
    const snapshot = diagnostics || getExecutorRuntimeDiagnostics({ dingdocs: runtimeDingdocs })
    throw new Error(
      `DingTalk script runner is unavailable for workbook execution: ${JSON.stringify(snapshot)}`,
    )
  }
  return payload
}

export async function prepareExecutionViaScriptRunner({
  dingdocs,
  handoff,
  diagnostics,
  minimalMode = false,
} = {}) {
  const runtimeDingdocs = resolveRuntimeDingdocs(dingdocs)
  const scriptName = minimalMode ? SCRIPT_FUNCTIONS.ping : SCRIPT_FUNCTIONS.prepareExecution
  const payload = await callScriptRunnerBestEffort(
    runtimeDingdocs,
    scriptName,
    minimalMode ? undefined : { handoff },
  )
  if (payload != null) {
    return payload
  }
  const inspected = await callScriptRunnerBestEffort(
    runtimeDingdocs,
    SCRIPT_FUNCTIONS.inspectWorkbookRuntime,
    {},
  )
  const snapshot = {
    ...(diagnostics || getExecutorRuntimeDiagnostics({ dingdocs: runtimeDingdocs })),
    script_service_diagnostics: inspected?.diagnostics || null,
  }
  const label = minimalMode ? 'ping' : 'prepareExecution'
  throw new Error(
    `DingTalk script-service ${label} is unavailable: ${JSON.stringify(snapshot)}`,
  )
}

export async function runWorkbookExecutionWithFallback({
  dingdocs,
  handoff,
  diagnostics,
} = {}) {
  const runtimeDingdocs = resolveRuntimeDingdocs(dingdocs)
  const payload = await callScriptRunnerBestEffort(runtimeDingdocs, SCRIPT_FUNCTIONS.runWorkbookExecution, {
    handoff,
  })
  if (payload != null) {
    return payload
  }

  const inspected = await callScriptRunnerBestEffort(
    runtimeDingdocs,
    SCRIPT_FUNCTIONS.inspectWorkbookRuntime,
    {},
  )
  const snapshot = {
    ...(diagnostics || getExecutorRuntimeDiagnostics({ dingdocs: runtimeDingdocs })),
    script_service_diagnostics: inspected?.diagnostics || null,
  }
  throw new Error(
    `DingTalk script-service workbook execution is unavailable: ${JSON.stringify(snapshot)}`,
  )
}

export function mountExecutorView(container, { handoff, dingdocs, fetchImpl = globalThis.fetch } = {}) {
  let resolvedHandoffPromise = null
  let manualBootstrapInput = ''

  async function getResolvedHandoff() {
    if (!resolvedHandoffPromise) {
      resolvedHandoffPromise = resolveExecutorHandoff({
        handoff,
        urlLike: globalThis.location,
        fetchImpl,
        bootstrapInput: manualBootstrapInput,
      })
    }
    return resolvedHandoffPromise
  }

  function resetResolvedHandoff() {
    resolvedHandoffPromise = null
  }

  async function runAction(startMessage, successMessage, action) {
    setStatus(container, startMessage)
    try {
      const payload = await action()
      setOutput(container, payload)
      setStatus(container, successMessage)
      return payload
    } catch (error) {
      setStatus(container, error instanceof Error ? error.message : String(error))
      throw error
    }
  }

  async function getDirectClient() {
    return createHandoffClient({
      handoff: await getResolvedHandoff(),
      fetchImpl,
    })
  }

  container.innerHTML = `
    <section class="executor-shell">
      <header>
        <h1>OpenClaw DingTalk Docs Executor</h1>
        <p data-role="status">Ready</p>
      </header>
      <div class="bootstrap">
        <label>
          Launch URL / Launch Token
          <textarea data-role="bootstrap-input" rows="3" placeholder="Paste launch_url or launch_token here"></textarea>
        </label>
        <button data-action="apply-bootstrap" type="button">Apply Launch Bootstrap</button>
      </div>
      <div class="actions">
        <button data-action="load-context" type="button">Load Context</button>
        <button data-action="prepare-execution" type="button">Prepare Execution</button>
        <button data-action="run-workbook-execution" type="button">Run Workbook Execution</button>
      </div>
      <pre data-role="output">{}</pre>
    </section>
  `

  container.querySelector('[data-action="apply-bootstrap"]')?.addEventListener('click', () => {
    manualBootstrapInput = String(container.querySelector('[data-role="bootstrap-input"]')?.value || '').trim()
    const navigationTarget = resolveLaunchNavigationTarget(manualBootstrapInput, globalThis.location)
    if (navigationTarget) {
      globalThis.location.href = navigationTarget
      setStatus(container, 'Navigating to the requested launch URL...')
      return
    }
    resetResolvedHandoff()
    setStatus(container, manualBootstrapInput ? 'Launch bootstrap updated' : 'Launch bootstrap cleared')
  })

  container.querySelector('[data-action="load-context"]')?.addEventListener('click', async () => {
    await runAction('Loading execution context...', 'Execution context loaded', async () => {
      const directClient = await getDirectClient()
      return directClient.fetchExecutionContext()
    })
  })

  container.querySelector('[data-action="prepare-execution"]')?.addEventListener('click', async () => {
    await runAction('Preparing execution...', 'Executor prepared', async () => {
      const resolvedHandoff = await getResolvedHandoff()
      const runtimeDingdocs = resolveRuntimeDingdocs(dingdocs)
      const diagnostics = getExecutorRuntimeDiagnostics({ dingdocs: runtimeDingdocs })
      return prepareExecutionViaScriptRunner({
        dingdocs: runtimeDingdocs,
        handoff: resolvedHandoff,
        diagnostics,
        minimalMode: true,
      })
    })
  })

  container.querySelector('[data-action="run-workbook-execution"]')?.addEventListener('click', async () => {
    await runAction('Running workbook execution...', 'Workbook execution finished', async () => {
      const resolvedHandoff = await getResolvedHandoff()
      const runtimeDingdocs = resolveRuntimeDingdocs(dingdocs)
      const diagnostics = getExecutorRuntimeDiagnostics({ dingdocs: runtimeDingdocs })
      return runWorkbookExecutionWithFallback({
        dingdocs: runtimeDingdocs,
        handoff: resolvedHandoff,
        fetchImpl,
        diagnostics,
      })
    })
  })
}
